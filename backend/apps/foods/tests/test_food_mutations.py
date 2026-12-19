"""Private food mutation validation, versioning and public-food immutability."""

from decimal import Decimal

from rest_framework import status
from rest_framework.test import APITestCase

from ..models import (
    FoodItem,
)
from .helpers import FoodApiFixtures


class FoodMutationTests(FoodApiFixtures, APITestCase):
    def test_external_estimate_needs_explicit_public_visibility(self):
        self.client.force_authenticate(self.owner)
        payload = self.private_food_payload()
        payload["definition"]["holistic_provenance"] = "external_ai_estimate"
        before = FoodItem.objects.count()
        private = self.client.post("/api/food-items/", payload, format="json")
        self.assertEqual(private.status_code, 400, private.data)
        self.assertIn("visibility", private.data)
        self.assertEqual(FoodItem.objects.count(), before)
        payload["visibility"] = "public"
        public = self.client.post("/api/food-items/", payload, format="json")
        self.assertEqual(public.status_code, 201, public.data)
        version = public.data["current_version"]
        self.assertEqual(version["holistic_provenance"], "external_ai_estimate")
        self.assertEqual(version["nutrient_provenance"]["status"], "unverified")
        self.assertEqual(
            version["nutrient_provenance"]["nutrients"]["calories"]["status"],
            "external_ai_estimate",
        )

    def test_rest_cannot_claim_mcp_attribution(self):
        self.client.force_authenticate(self.owner)
        for field in ("client_reported_provider", "client_reported_model"):
            payload = self.private_food_payload(visibility="public")
            payload["definition"][field] = "Example"
            response = self.client.post("/api/food-items/", payload, format="json")
            self.assertEqual(response.status_code, 400, response.data)
            self.assertIn(field, response.data["definition"])

    def test_food_tree_pins_the_submitted_child_and_only_exposes_public_nodes(self):
        self.client.force_authenticate(self.owner)
        oil = self.private_food_payload(name="Herb oil", visibility="public")
        first = self.client.post("/api/food-items/", oil, format="json")
        oil["definition"]["nutrients"]["calories"] = "40"
        rice = self.private_food_payload(name="Lime rice", visibility="public")
        rice["definition"]["ingredients"] = [{"new_food": oil, "servings": "0.5"}]
        bowl = self.private_food_payload(name="Lunch bowl")
        bowl["definition"]["ingredients"] = [{"new_food": rice, "servings": "2"}]
        result = self.client.post("/api/food-items/", bowl, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        child = result.data["current_version"]["ingredients"][0]
        self.assertEqual(child["name"], "Lime rice")
        leaf = child["ingredients"][0]
        self.assertEqual(leaf["food_item_id"], first.data["id"])
        self.assertNotEqual(
            leaf["food_version_id"], first.data["current_version"]["id"]
        )
        self.assertEqual(leaf["servings"], "0.5000")
        self.client.force_authenticate(self.other_user)
        self.assertEqual(
            self.client.get(f"/api/food-items/{result.data['id']}/").status_code, 404
        )
        self.assertEqual(
            self.client.get(f"/api/food-items/{child['food_item_id']}/").status_code,
            200,
        )

    def test_tree_failures_roll_back_all_contributions(self):
        self.client.force_authenticate(self.owner)
        before = FoodItem.objects.count()
        for invalid in [
            {"new_food": self.private_food_payload(name="Private sauce")},
            {"new_food": {"name": "Missing visibility"}},
            {
                "new_food": self.private_food_payload(),
                "food_item_id": self.private_food.pk,
            },
            {"food_item_id": self.private_food.pk, "food_version_id": 999999},
        ]:
            with self.subTest(ingredient=invalid):
                bowl = self.private_food_payload(name="Bowl", visibility="public")
                bowl["definition"]["ingredients"] = [
                    {
                        "new_food": self.private_food_payload(
                            name="Public rice", visibility="public"
                        ),
                        "servings": "1",
                        "position": 0,
                    },
                    {**invalid, "servings": "1", "position": 1},
                ]
                result = self.client.post("/api/food-items/", bowl, format="json")
                self.assertEqual(result.status_code, 400, result.data)
                self.assertEqual(FoodItem.objects.count(), before)

    def test_create_rejects_omitted_visibility_and_retired_catalog_inputs(self):
        self.client.force_authenticate(self.owner)
        before = FoodItem.objects.count()
        for key, value in (
            ("visibility", None),
            ("visibility", "personal"),
            ("visibility", "shared"),
            ("scope", "private"),
            ("origin_type", "homemade"),
            ("provider_name", "Someone"),
            ("product_identifier", "001"),
            ("market", "US"),
            ("identity_url", "https://example.com"),
        ):
            with self.subTest(key=key, value=value):
                payload = self.private_food_payload()
                if value is None:
                    del payload[key]
                else:
                    payload[key] = value
                result = self.client.post("/api/food-items/", payload, format="json")
                self.assertEqual(result.status_code, 400, result.data)
                self.assertIn(key, result.data)
        for extra in (
            {"provenance": "official"},
            {"holistic_provenance": "ai_estimate"},
            {"holistic_provenance": "community_estimate"},
            {"holistic_provenance": "internal_ai_estimate"},
            {"evidence": {}},
            {"components": []},
            {
                "ingredients": [
                    {"food_item_id": self.private_food.pk, "order": 0, "servings": 1}
                ]
            },
            {
                "sources": [
                    {
                        "title": "Test",
                        "url": "https://example.com",
                        "provider": "Test",
                        "evidence": {},
                    }
                ]
            },
        ):
            with self.subTest(extra=extra):
                payload = self.private_food_payload()
                payload["definition"].update(extra)
                result = self.client.post("/api/food-items/", payload, format="json")
                self.assertEqual(result.status_code, 400, result.data)
                self.assertIn("definition", result.data)
        self.assertEqual(FoodItem.objects.count(), before)
        self.assertEqual(self.client.get("/api/foods/").status_code, 404)
        for query in (
            "scope=shared",
            "provenance=official",
            "origin_type=generic",
            "ordering=provider_name",
        ):
            self.assertEqual(
                self.client.get("/api/food-items/?" + query).status_code, 400
            )

    def test_user_can_create_a_private_food_with_unknown_and_zero_nutrients(self):
        self.client.force_authenticate(user=self.owner)
        payload = self.private_food_payload()
        payload["definition"].update(holistic_provenance="official")
        response = self.client.post(
            "/api/food-items/",
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        created = FoodItem.objects.get(pk=response.data["id"])
        self.assertEqual(created.owner, self.owner)
        self.assertEqual(
            response.data["current_version"]["holistic_provenance"], "user_entered"
        )
        self.assertEqual(created.visibility, FoodItem.Visibility.PRIVATE)
        nutrient_values = {
            item["key"]: item["amount"]
            for item in response.data["current_version"]["nutrients"]
        }
        self.assertEqual(nutrient_values["fiber"], "0.0000")
        self.assertNotIn("sugar", nutrient_values)
        evidence = response.data["current_version"]["nutrient_provenance"]
        self.assertEqual(evidence["status"], "unverified")
        self.assertEqual(set(evidence["nutrients"]), {"calories", "fiber"})
        self.assertEqual(
            evidence["nutrients"]["fiber"],
            {"status": "user_entered", "source_urls": []},
        )

    def test_explicit_public_food_is_searchable_across_accounts_without_author_data(
        self,
    ):
        self.client.force_authenticate(self.owner)
        payload = self.private_food_payload(
            name="Synthetic oat bar", visibility="public", product_code="00127"
        )
        payload["definition"].update(
            holistic_provenance="official", confidence_score="1"
        )
        first = self.client.post("/api/food-items/", payload, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(first.data["product_code"], "00127")
        self.assertEqual(
            first.data["current_version"]["holistic_provenance"], "user_entered"
        )
        self.assertEqual(first.data["current_version"]["confidence_score"], "0.000")
        self.assertEqual(
            first.data["current_version"]["nutrient_provenance"]["nutrients"][
                "calories"
            ],
            {"status": "user_entered", "source_urls": []},
        )
        self.client.force_authenticate(self.other_user)
        other = self.client.get(
            "/api/food-items/", {"visibility": "public", "search": "Synthetic oat bar"}
        )
        self.assertEqual([row["id"] for row in other.data], [first.data["id"]])
        self.assertNotIn("owner", other.data[0])
        self.assertNotIn("created_by", other.data[0]["current_version"])
        again = self.client.post("/api/food-items/", payload, format="json")
        self.assertTrue(first.data["in_my_foods"])
        self.assertFalse(again.data["in_my_foods"])
        self.assertEqual(again.data["id"], first.data["id"])
        self.assertEqual(
            again.data["current_version"]["id"], first.data["current_version"]["id"]
        )

    def test_creation_returns_the_submitted_version_without_replacing_a_preferred_version(
        self,
    ):
        self.client.force_authenticate(self.owner)
        payload = self.private_food_payload(visibility="public", name="Granola")
        first = self.client.post("/api/food-items/", payload, format="json")
        self.assertNotIn("submitted_version", first.data)
        self.client.force_authenticate(self.other_user)
        payload["definition"]["nutrients"]["calories"] = "123"
        second = self.client.post("/api/food-items/", payload, format="json")
        self.assertEqual(second.status_code, 201, second.data)
        self.assertEqual(second.data["id"], first.data["id"])
        self.assertEqual(
            second.data["current_version"]["id"], first.data["current_version"]["id"]
        )
        submitted = second.data["submitted_version"]
        self.assertNotEqual(submitted["id"], first.data["current_version"]["id"])
        self.assertIn(
            {
                "key": "calories",
                "name": "Calories",
                "unit": "kcal",
                "amount": "123.0000",
            },
            submitted["nutrients"],
        )
        mine = self.client.get(
            "/api/food-items/", {"mine": "true", "visibility": "public"}
        )
        self.assertEqual([row["id"] for row in mine.data], [first.data["id"]])
        self.assertNotIn("submitted_version", mine.data[0])

    def test_private_recipe_is_owner_only_and_cannot_be_published_by_patch(self):
        self.client.force_authenticate(self.owner)
        payload = self.private_food_payload(
            visibility="private", origin="homemade", producer="", name="Secret soup"
        )
        created = self.client.post("/api/food-items/", payload, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        url = f"/api/food-items/{created.data['id']}/"
        self.assertEqual(
            self.client.patch(url, {"visibility": "public"}, format="json").status_code,
            400,
        )
        self.client.force_authenticate(self.other_user)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(
            self.client.get("/api/food-items/", {"search": "Secret soup"}).data, []
        )

    def test_only_homemade_can_choose_private_and_public_recipes_require_public_ingredients(
        self,
    ):
        self.client.force_authenticate(self.owner)
        for origin in ("generic", "branded", "restaurant"):
            payload = self.private_food_payload(visibility="private", origin=origin)
            self.assertEqual(
                self.client.post(
                    "/api/food-items/", payload, format="json"
                ).status_code,
                400,
            )
        recipe = self.private_food_payload(
            name="Synthetic toast",
            visibility="public",
            origin="homemade",
            producer="Cook",
        )
        recipe["definition"]["ingredients"] = [
            {"food_item_id": self.private_food.pk, "servings": 1}
        ]
        failed = self.client.post("/api/food-items/", recipe, format="json")
        self.assertEqual(failed.status_code, 400)
        self.assertFalse(FoodItem.objects.filter(name="Synthetic toast").exists())
        recipe["definition"]["ingredients"] = []
        success = self.client.post("/api/food-items/", recipe, format="json")
        self.assertEqual(success.status_code, 201, success.data)
        self.assertEqual(success.data["producer"], "Cook")
        self.assertEqual(success.data["visibility"], "public")

    def test_invalid_nutrients_are_rejected_without_creating_a_food(self):
        self.client.force_authenticate(user=self.owner)
        payload = self.private_food_payload()
        for invalid in (
            {"potassium": "120"},
            {"fiber": "-1"},
            {"fat": "0.00001"},
            42,
            [{}],
        ):
            with self.subTest(nutrients=invalid):
                payload["definition"]["nutrients"] = invalid
                response = self.client.post("/api/food-items/", payload, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("nutrients", response.data["definition"])
        self.assertFalse(FoodItem.objects.filter(name=payload["name"]).exists())

    def test_natural_servings_are_normalized_in_saved_food_and_readback(self):
        self.client.force_authenticate(user=self.owner)
        payload = self.private_food_payload()
        payload["definition"]["natural_servings"] = [
            {"key": "small", "label": "  Small  ", "weight_grams": 40.0},
            {"key": "large", "label": " Large ", "weight_grams": " 80.500 "},
        ]
        expected = [
            {"key": "small", "label": "Small", "weight_grams": "40"},
            {"key": "large", "label": "Large", "weight_grams": "80.5"},
        ]

        created = self.client.post("/api/food-items/", payload, format="json")

        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        self.assertEqual(created.data["current_version"]["natural_servings"], expected)
        food = FoodItem.objects.get(pk=created.data["id"])
        self.assertEqual(food.current_version.natural_servings, expected)
        readback = self.client.get(f"/api/food-items/{food.pk}/")
        self.assertEqual(readback.status_code, status.HTTP_200_OK)
        self.assertEqual(readback.data["current_version"]["natural_servings"], expected)

    def test_natural_servings_reject_unsupported_extra_fields_without_saving(self):
        self.client.force_authenticate(user=self.owner)
        payload = self.private_food_payload()
        payload["definition"]["natural_servings"] = [
            {
                "key": "small",
                "label": "Small",
                "weight_grams": "40",
                "unsupported": "discard me",
            }
        ]
        previous_count = FoodItem.objects.count()

        response = self.client.post("/api/food-items/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("natural_servings", response.data["definition"])
        self.assertEqual(FoodItem.objects.count(), previous_count)

    def test_private_foods_are_private_for_retrieve_update_and_delete(self):
        self.client.force_authenticate(user=self.owner)
        url = f"/api/food-items/{self.other_food.id}/"

        retrieve_response = self.client.get(url)
        update_response = self.client.patch(url, {"name": "Changed"}, format="json")
        delete_response = self.client.delete(url)

        self.assertEqual(retrieve_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(update_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(delete_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_ingredient_requires_the_canonical_food_reference_field(self):
        self.client.force_authenticate(user=self.owner)
        count = FoodItem.objects.count()
        payload = self.private_food_payload()
        payload["definition"]["ingredients"] = [
            {
                "food_item": self.public_food.pk,
                "food_item_id": self.public_food.pk,
                "servings": "1",
                "position": 0,
            }
        ]

        response = self.client.post("/api/food-items/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("food_item_id", response.data["definition"]["ingredients"][0])
        self.assertEqual(FoodItem.objects.count(), count)

    def test_composite_cannot_reference_another_users_private_food(self):
        payload = self.private_food_payload()
        payload["definition"]["ingredients"] = [
            {"food_item_id": self.other_food.id, "servings": "1", "position": 0}
        ]
        self.client.force_authenticate(user=self.owner)

        response = self.client.post("/api/food-items/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("ingredients", response.data["definition"])

    def test_public_foods_are_read_only_for_normal_users(self):
        self.client.force_authenticate(user=self.owner)
        url = f"/api/food-items/{self.public_food.id}/"

        update_response = self.client.patch(url, {"name": "Changed"}, format="json")
        delete_response = self.client.delete(url)

        self.assertEqual(update_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(delete_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_updating_a_definition_creates_a_new_version(self):
        self.client.force_authenticate(user=self.owner)
        old_version = self.private_food.current_version
        payload = self.private_food_payload()["definition"]
        payload["nutrients"] = {"calories": "225"}
        payload["holistic_provenance"] = "official"

        response = self.client.patch(
            f"/api/food-items/{self.private_food.id}/",
            {"definition": payload},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.private_food.refresh_from_db()
        self.assertEqual(self.private_food.current_version.version_number, 2)
        self.assertEqual(
            response.data["current_version"]["holistic_provenance"], "user_entered"
        )
        self.assertEqual(
            response.data["current_version"]["nutrient_provenance"]["status"],
            "unverified",
        )
        self.assertNotEqual(self.private_food.current_version_id, old_version.id)
        self.assertEqual(
            old_version.calories,
            Decimal("210"),
        )

    def test_composite_food_keeps_the_exact_ingredient_version(self):
        self.client.force_authenticate(user=self.owner)
        original_ingredient = self.private_food.current_version
        definition = self.private_food_payload()["definition"]
        definition["ingredients"] = [
            {
                "food_item_id": self.private_food.id,
                "servings": "0.5",
                "position": 3,
            }
        ]
        parent_response = self.client.post(
            "/api/food-items/",
            self.private_food_payload(name="Composite snack", definition=definition),
            format="json",
        )
        self.assertEqual(
            parent_response.status_code,
            status.HTTP_201_CREATED,
            parent_response.data,
        )

        updated_definition = self.private_food_payload()["definition"]
        updated_definition["nutrients"] = {"calories": "250"}
        update_response = self.client.patch(
            f"/api/food-items/{self.private_food.id}/",
            {"definition": updated_definition},
            format="json",
        )
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)

        parent_detail = self.client.get(
            f"/api/food-items/{parent_response.data['id']}/"
        )
        ingredient = parent_detail.data["current_version"]["ingredients"][0]
        self.assertEqual(ingredient["food_version_id"], original_ingredient.id)
        self.assertEqual(ingredient["position"], 3)
        self.assertEqual(Decimal(ingredient["servings"]), Decimal("0.5"))
        self.assertEqual(ingredient["name"], "Owner smoothie")
        self.assertEqual(
            ingredient["holistic_provenance"],
            original_ingredient.preferred_evidence.holistic_provenance,
        )
        self.assertEqual(
            {item["key"]: item["amount"] for item in ingredient["nutrients"]},
            {"calories": "210.0000"},
        )
        self.assertEqual(ingredient["ingredients"], [])

    def test_catalog_serializes_nested_ingredient_nutrition(self):
        self.client.force_authenticate(user=self.owner)
        child_definition = self.private_food_payload()["definition"]
        child_definition["ingredients"] = [
            {"food_item_id": self.private_food.id, "servings": "0.5", "position": 0}
        ]
        child_response = self.client.post(
            "/api/food-items/",
            self.private_food_payload(name="Smoothie cup", definition=child_definition),
            format="json",
        )
        self.assertEqual(child_response.status_code, status.HTTP_201_CREATED)

        parent_definition = self.private_food_payload()["definition"]
        parent_definition["ingredients"] = [
            {"food_item_id": child_response.data["id"], "servings": "1", "position": 0}
        ]
        parent_response = self.client.post(
            "/api/food-items/",
            self.private_food_payload(
                name="Breakfast combo", definition=parent_definition
            ),
            format="json",
        )
        self.assertEqual(parent_response.status_code, status.HTTP_201_CREATED)

        ingredient = parent_response.data["current_version"]["ingredients"][0]
        nested_ingredient = ingredient["ingredients"][0]
        self.assertEqual(ingredient["name"], "Smoothie cup")
        self.assertEqual(ingredient["nutrients"][0]["amount"], "80.0000")
        self.assertEqual(nested_ingredient["name"], "Owner smoothie")
        self.assertEqual(nested_ingredient["nutrients"][0]["amount"], "210.0000")

    def test_delete_archives_an_owned_private_food(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.delete(f"/api/food-items/{self.private_food.id}/")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.private_food.refresh_from_db()
        self.assertIsNotNone(self.private_food.archived_at)
        list_response = self.client.get("/api/food-items/")
        self.assertNotIn(
            self.private_food.id,
            [item["id"] for item in list_response.data],
        )
