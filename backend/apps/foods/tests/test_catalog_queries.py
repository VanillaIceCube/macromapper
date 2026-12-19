"""Catalog visibility, search ranking, pagination and ingredient query budgets."""

from datetime import date
from decimal import Decimal

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework import status
from rest_framework.test import APITestCase

from apps.meals.models import MealEntry, MealItem

from ..models import (
    FoodItem,
    FoodItemVersion,
    FoodVersionEvidence,
)
from ..services import (
    create_food_item,
)
from .helpers import FoodApiFixtures, food_definition


class CatalogQueryTests(FoodApiFixtures, APITestCase):
    def test_my_foods_includes_only_owned_foods_and_my_version_contributions(self):
        url = "/api/food-items/"
        self.client.force_authenticate(self.owner)
        results = self.client.get(url, {"mine": "true"})
        self.assertEqual(
            {row["id"] for row in results.data},
            {self.public_food.pk, self.private_food.pk},
        )
        self.client.force_authenticate(self.other_user)
        results = self.client.get(url, {"mine": "true"})
        self.assertEqual([row["id"] for row in results.data], [self.other_food.pk])
        self.assertEqual(
            self.client.get(url, {"mine": "true", "search": "apple"}).data, []
        )
        self.assertEqual(
            self.client.get(url, {"mine": str(self.owner.pk)}).status_code, 400
        )

    def test_food_endpoint_requires_authentication(self):
        food_response = self.client.get("/api/food-items/")

        self.assertEqual(food_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_catalog_lists_public_and_owned_foods_only(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get("/api/food-items/")

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(
            {item["id"] for item in response.data},
            {self.public_food.id, self.private_food.id},
        )
        shared = next(
            item for item in response.data if item["id"] == self.public_food.id
        )
        self.assertEqual(shared["current_version"]["portion_options"][0]["key"], "base")

    def test_catalog_search_matches_name_and_provider(self):
        self.client.force_authenticate(user=self.owner)

        name_response = self.client.get("/api/food-items/?search=apple")
        provider_response = self.client.get("/api/food-items/?search=Orchard")

        self.assertEqual(
            [item["id"] for item in name_response.data],
            [self.public_food.id],
        )
        self.assertEqual(
            [item["id"] for item in provider_response.data],
            [self.public_food.id],
        )

    def test_catalog_relevance_prefers_exact_then_prefix_name_matches(self):
        self.client.force_authenticate(user=self.owner)
        exact_food = create_food_item(
            name="Apple",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.owner,
            definition=food_definition(calories="95", confidence=None),
            created_by=self.owner,
        )
        prefix_food = create_food_item(
            name="Apple slices",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.owner,
            definition=food_definition(calories="80", confidence=None),
            created_by=self.owner,
        )

        response = self.client.get(
            "/api/food-items/?search=apple&ordering=relevance,name,id"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data[:2]],
            [exact_food.id, prefix_food.id],
        )

    def test_catalog_recently_logged_sort_is_user_specific(self):
        owner_shared_meal = MealEntry.objects.create(
            owner=self.owner,
            entry_date=date(2026, 8, 10),
            title="Shared apple meal",
        )
        owner_personal_meal = MealEntry.objects.create(
            owner=self.owner,
            entry_date=date(2026, 8, 12),
            title="Owner smoothie meal",
        )
        other_shared_meal = MealEntry.objects.create(
            owner=self.other_user,
            entry_date=date(2026, 8, 20),
            title="Other user's shared apple meal",
        )
        for meal, food in (
            (owner_shared_meal, self.public_food),
            (owner_personal_meal, self.private_food),
            (other_shared_meal, self.public_food),
        ):
            version = food.current_version
            MealItem.objects.create(
                meal_entry=meal,
                food_version_evidence=version.preferred_evidence,
                servings=Decimal("1"),
            )
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(
            "/api/food-items/?ordering=-has_logged,-last_logged_on,name,id"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data],
            [self.private_food.id, self.public_food.id],
        )

    def test_catalog_filters_combine_with_search(self):
        self.client.force_authenticate(user=self.owner)

        public_response = self.client.get(
            "/api/food-items/?search=apple&visibility=public&origin=branded"
            "&producer=orchard&holistic_provenance=official"
        )
        private_response = self.client.get(
            "/api/food-items/?visibility=private&holistic_provenance=user_entered"
        )
        excluded_response = self.client.get(
            "/api/food-items/?search=apple&visibility=private"
        )

        self.assertEqual(
            [item["id"] for item in public_response.data], [self.public_food.id]
        )
        self.assertEqual(
            [item["id"] for item in private_response.data], [self.private_food.id]
        )
        self.assertEqual(excluded_response.data, [])

    def test_catalog_search_matches_source_metadata(self):
        self.client.force_authenticate(user=self.owner)

        for query in ("Official apple data", "Example source"):
            with self.subTest(search=query):
                response = self.client.get("/api/food-items/", {"search": query})
                self.assertEqual(
                    [item["id"] for item in response.data], [self.public_food.id]
                )

    def test_catalog_rejects_invalid_filter_values(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get("/api/food-items/?visibility=everyone")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("visibility", response.data)

    def test_catalog_limit_applies_after_recent_ordering(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get("/api/food-items/?ordering=-created_at&limit=1")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([item["id"] for item in response.data], [self.private_food.id])

    def test_catalog_offset_returns_the_next_ordered_page(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get("/api/food-items/?ordering=name,id&limit=1&offset=1")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([item["id"] for item in response.data], [self.public_food.id])

    def test_catalog_list_uses_bulk_loaded_top_level_ingredients(self):
        create_food_item(
            name="Apple plate",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.owner,
            definition=food_definition(
                calories="305",
                confidence=None,
                ingredients=[
                    {
                        "food_item": self.public_food,
                        "servings": Decimal("1"),
                        "position": 0,
                    },
                    {
                        "food_item": self.private_food,
                        "servings": Decimal("1"),
                        "position": 1,
                    },
                ],
            ),
            created_by=self.owner,
        )
        self.client.force_authenticate(user=self.owner)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get("/api/food-items/")

        ingredient_queries = [
            query
            for query in captured.captured_queries
            if "foods_foodingredient" in query["sql"].lower()
        ]
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(
            len(ingredient_queries),
            1,
            [query["sql"] for query in ingredient_queries],
        )
        plate = next(item for item in response.data if item["name"] == "Apple plate")
        self.assertEqual(
            plate["current_version"]["ingredients"][0]["name"],
            "Shared apple",
        )

    def test_catalog_retrieve_uses_bulk_loaded_ingredients(self):
        plate = create_food_item(
            name="Apple plate detail",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.owner,
            definition=food_definition(
                calories="305",
                confidence=None,
                ingredients=[
                    {
                        "food_item": self.public_food,
                        "servings": Decimal("1"),
                        "position": 0,
                    },
                    {
                        "food_item": self.private_food,
                        "servings": Decimal("1"),
                        "position": 1,
                    },
                ],
            ),
            created_by=self.owner,
        )
        self.client.force_authenticate(user=self.owner)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(f"/api/food-items/{plate.id}/")

        ingredient_queries = [
            query
            for query in captured.captured_queries
            if "foods_foodingredient" in query["sql"].lower()
        ]
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertLessEqual(
            len(ingredient_queries),
            2,
            [query["sql"] for query in ingredient_queries],
        )
        ingredient_names = {
            item["name"] for item in response.data["current_version"]["ingredients"]
        }
        self.assertEqual(ingredient_names, {"Shared apple", "Owner smoothie"})

    def test_catalog_create_uses_bulk_loaded_ingredients(self):
        self.client.force_authenticate(user=self.owner)
        payload = self.private_food_payload(
            name="Apple toast combo",
            definition={
                "serving_quantity": "1",
                "serving_unit": FoodItemVersion.ServingUnit.ITEM,
                "serving_label": "one combo",
                "holistic_provenance": FoodVersionEvidence.Provenance.USER_ENTERED,
                "confidence_score": None,
                "nutrients": {"calories": "300"},
                "sources": [],
                "ingredients": [
                    {
                        "food_item_id": self.public_food.id,
                        "servings": "1",
                        "position": 0,
                    },
                    {
                        "food_item_id": self.private_food.id,
                        "servings": "1",
                        "position": 1,
                    },
                ],
            },
        )

        with CaptureQueriesContext(connection) as captured:
            response = self.client.post("/api/food-items/", payload, format="json")

        read_ingredient_queries = [
            query
            for query in captured.captured_queries
            if 'WHERE "foods_foodingredient"."recipe_id" IN' in query["sql"]
        ]
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertLessEqual(
            len(read_ingredient_queries),
            2,
            [query["sql"] for query in read_ingredient_queries],
        )
        ingredient_names = {
            item["name"] for item in response.data["current_version"]["ingredients"]
        }
        self.assertEqual(ingredient_names, {"Shared apple", "Owner smoothie"})

    def test_public_detail_retains_provenance_confidence_and_sources(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(f"/api/food-items/{self.public_food.id}/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        definition = response.data["current_version"]
        self.assertEqual(
            definition["holistic_provenance"], FoodVersionEvidence.Provenance.OFFICIAL
        )
        self.assertEqual(definition["confidence_score"], "0.990")
        source = definition["sources"][0]
        self.assertEqual(source["url"], "https://example.com/apple")
        self.assertEqual(source["publisher"], "Example source")
        self.assertEqual(
            source["retrieved_facts"],
            {"retrieved": True, "nutrients": {"calories": "95"}},
        )
        self.assertNotIn("provider", source)
        self.assertNotIn("evidence", source)
