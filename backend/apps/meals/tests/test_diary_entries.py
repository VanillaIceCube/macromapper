"""Meal snapshots, saved nutrition totals and owner-scoped diary operations."""

from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from apps.foods.models import FoodItem
from apps.foods.services import (
    create_food_item,
    create_food_version,
)

from ..models import MealEntry, MealItem
from ..serializers import MealEntrySerializer
from ..services import meals_for
from .helpers import MealEntryFixtures, definition


class DiaryEntryTests(MealEntryFixtures, APITestCase):
    def test_completion_is_private_explicit_and_independent_of_calories(self):
        url = "/api/meal-entries/daily/completion/"
        day = "/api/meal-entries/daily/?entry_date=2026-08-16"
        payload = {"entry_date": "2026-08-16", "is_complete": True}
        self.assertEqual(self.client.put(url, payload, format="json").status_code, 401)
        self.client.force_authenticate(user=self.owner)
        for invalid in (
            {"entry_date": "2026-08-16"},
            {**payload, "owner": self.other_user.pk},
            {**payload, "entry_date": "2026-02-29"},
            {**payload, "is_complete": "false"},
            {**payload, "is_complete": 1},
        ):
            self.assertEqual(
                self.client.put(url, invalid, format="json").status_code, 400
            )
        self.assertFalse(self.client.get(day).data["is_complete"])
        for _ in range(2):
            self.assertEqual(
                self.client.put(url, payload, format="json").json(), payload
            )
        self.assertTrue(self.client.get(day).data["is_complete"])
        self.assertFalse(MealEntry.objects.exists())
        self.client.force_authenticate(user=self.other_user)
        self.assertFalse(self.client.get(day).data["is_complete"])
        self.client.put(url, {**payload, "is_complete": False}, format="json")
        self.client.force_authenticate(user=self.owner)
        self.assertTrue(self.client.get(day).data["is_complete"])
        self.create_meal(category="snack")
        self.assertFalse(self.client.get(day).data["is_complete"])
        self.client.put(url, payload, format="json")
        self.assertTrue(self.client.get(day).data["is_complete"])
        self.create_meal(category="snack")
        self.assertFalse(self.client.get(day).data["is_complete"])

    def test_moves_reopen_both_days_and_failed_writes_preserve_completion(self):
        meal = self.create_meal()
        url = f"/api/meal-entries/{meal.data['id']}/"
        daily = "/api/meal-entries/daily/"
        first, second = "2026-08-16", "2026-08-17"

        def finish(day):
            response = self.client.put(
                daily + "completion/",
                {"entry_date": day, "is_complete": True},
                format="json",
            )
            self.assertEqual(response.status_code, 200)

        def complete(day):
            return self.client.get(daily, {"entry_date": day}).data["is_complete"]

        finish(first)
        finish(second)
        moved = self.client.patch(url, {"entry_date": second}, format="json")
        self.assertEqual(moved.status_code, 200)
        self.assertFalse(complete(first))
        self.assertFalse(complete(second))
        finish(second)
        stale = self.client.delete(
            url, query_params={"expected_updated_at": meal.data["updated_at"]}
        )
        self.assertEqual(stale.status_code, 409)
        self.assertTrue(complete(second))
        deleted = self.client.delete(
            url, query_params={"expected_updated_at": moved.data["updated_at"]}
        )
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(complete(second))

    def test_invalid_routes_fields_and_dates_cannot_change_the_diary(self):
        created = self.create_meal()
        url = f"/api/meal-entries/{created.data['id']}/"
        self.assertEqual(self.client.get("/api/meals/").status_code, 404)
        self.assertEqual(
            self.client.get("/api/meals/daily/?date=2026-08-16").status_code, 404
        )
        for query in [
            "date=2026-08-16",
            "entry_date=2026-02-30",
            "entry_date=2026-08-16&date=2026-08-16",
        ]:
            self.assertEqual(
                self.client.get("/api/meal-entries/daily/?" + query).status_code, 400
            )
        for extra in (
            {"name": "Renamed"},
            {"items": []},
            {"item_inputs": []},
            {
                "meal_items": [
                    {"food_item_id": self.apple.pk, "order": 0, "servings": 1}
                ]
            },
            {
                "meal_items": [
                    {
                        "food_item_id": self.apple.pk,
                        "position": 0,
                        "servings": 1,
                        "food_version": self.apple.current_version_id,
                    }
                ]
            },
            {"meal_items": [{"position": 0}]},
        ):
            with self.subTest(extra=extra):
                result = self.client.patch(
                    url, {"title": "Changed", **extra}, format="json"
                )
                self.assertEqual(result.status_code, 400, result.data)
        self.assertEqual(self.client.get(url).data, created.data)

    def test_moving_a_snack_preserves_the_diary_totals_and_recorded_foods(self):
        snack = self.create_meal(category="snack", title="")
        meal = self.create_meal(title="")
        self.assertEqual(
            (snack.data["category"], snack.data["title"]), ("snack", "Snacks")
        )
        self.assertEqual(
            (meal.data["category"], meal.data["title"]), ("meal", "Meal-00")
        )
        daily_url = "/api/meal-entries/daily/?entry_date=2026-08-16"
        before = self.client.get(daily_url).data
        self.assertEqual(
            [entry["category"] for entry in before["meal_entries"]], ["snack", "meal"]
        )
        url = f"/api/meal-entries/{snack.data['id']}/"

        rejected = self.client.patch(url, {"category": "dessert"}, format="json")
        self.assertEqual(rejected.status_code, 400)
        self.assertIn("category", rejected.data)
        self.assertEqual(self.client.get(url).data, snack.data)

        moved = self.client.patch(url, {"category": "meal"}, format="json")
        self.assertEqual(moved.status_code, 200, moved.data)
        self.assertEqual(moved.data["category"], "meal")
        for field in ("entry_date", "title", "meal_items"):
            self.assertEqual(moved.data[field], snack.data[field])
        self.assertEqual(self.client.get(daily_url).data["totals"], before["totals"])

    def test_snack_logs_append_to_one_owner_day_and_merge_an_existing_meal(self):
        first = self.create_meal(
            category="snack", title="Throughout the day", notes="Morning"
        )
        second = self.create_meal(category="snack", title="Later", notes="Evening")
        self.assertEqual(second.data["id"], first.data["id"])
        self.assertEqual(second.data["title"], first.data["title"])
        self.assertEqual(second.data["notes"], "Morning\n\nEvening")
        self.assertEqual(second.data["meal_items"][:2], first.data["meal_items"])
        self.assertEqual(
            [item["position"] for item in second.data["meal_items"]], list(range(4))
        )

        other = self.create_meal(title="Extra fruit")
        daily = "/api/meal-entries/daily/?entry_date=2026-08-16"
        totals = self.client.get(daily).data["totals"]
        merged = self.client.patch(
            f"/api/meal-entries/{other.data['id']}/",
            {"category": "snack"},
            format="json",
        )
        self.assertEqual(merged.status_code, 200, merged.data)
        self.assertEqual(merged.data["id"], first.data["id"])
        self.assertEqual(
            [item["id"] for item in merged.data["meal_items"]],
            [
                item["id"]
                for item in second.data["meal_items"] + other.data["meal_items"]
            ],
        )
        day = self.client.get(daily).data
        self.assertEqual(day["totals"], totals)
        self.assertEqual(len(day["meal_entries"]), 1)

        tomorrow = self.create_meal(category="snack", entry_date="2026-08-17")
        self.assertNotEqual(tomorrow.data["id"], first.data["id"])
        self.client.force_authenticate(user=self.other_user)
        theirs = self.client.post(
            "/api/meal-entries/",
            self.payload(
                category="snack",
                meal_items=[
                    {"food_item_id": self.toast.pk, "position": 0, "servings": "1"}
                ],
            ),
            format="json",
        )
        self.assertEqual(theirs.status_code, 201, theirs.data)
        self.assertNotEqual(theirs.data["id"], first.data["id"])
        self.assertEqual(len(theirs.data["meal_items"]), 1)

    def test_meal_allows_fifty_foods_but_rejects_fifty_one(self):
        items = [
            {"food_item_id": self.toast.pk, "servings": "1", "position": index}
            for index in range(51)
        ]
        created = self.create_meal(meal_items=items[:50])
        self.assertEqual(len(created.data["meal_items"]), 50)
        rejected = self.client.post(
            "/api/meal-entries/", self.payload(meal_items=items), format="json"
        )
        self.assertEqual(rejected.status_code, 400)
        self.assertIn("meal_items", rejected.data)

    def test_failed_append_preserves_all_saved_snacks_and_the_source_meal(self):
        full = self.create_meal(
            category="snack",
            meal_items=[
                {"food_item_id": self.toast.pk, "servings": "1", "position": index}
                for index in range(50)
            ],
        )
        extra = self.create_meal(title="Lunch")
        self.client.put(
            "/api/meal-entries/daily/completion/",
            {"entry_date": "2026-08-16", "is_complete": True},
            format="json",
        )
        url = f"/api/meal-entries/{extra.data['id']}/"
        rejected = self.client.patch(url, {"category": "snack"}, format="json")
        self.assertEqual(rejected.status_code, 400)
        day = self.client.get("/api/meal-entries/daily/?entry_date=2026-08-16")
        self.assertTrue(day.data["is_complete"])
        self.assertEqual(self.client.get(url).data, extra.data)
        self.assertEqual(
            self.client.get(f"/api/meal-entries/{full.data['id']}/").data, full.data
        )

    def test_meal_endpoints_require_authentication(self):
        list_response = self.client.get("/api/meal-entries/")
        create_response = self.client.post(
            "/api/meal-entries/", self.payload(), format="json"
        )

        self.assertEqual(list_response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(create_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_meal_item_requires_the_canonical_food_reference_field(self):
        self.client.force_authenticate(user=self.owner)
        for include_current in (False, True):
            with self.subTest(include_current=include_current):
                reference = {"food_item": self.apple.pk, "servings": "1", "position": 0}
                if include_current:
                    reference["food_item_id"] = self.apple.pk
                response = self.client.post(
                    "/api/meal-entries/",
                    self.payload(meal_items=[reference]),
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("food_item_id", response.data["meal_items"][0])
        self.assertFalse(MealEntry.objects.filter(owner=self.owner).exists())

    def test_create_returns_pinned_serving_and_consumed_nutrition(self):
        self.apple.current_version.serving_weight_grams = Decimal("182")
        self.apple.current_version.save(update_fields=["serving_weight_grams"])
        response = self.create_meal()

        self.assertEqual(response.data["title"], "Breakfast")
        self.assertNotIn("estimate_source", response.data)
        self.assertNotIn("confidence_score", response.data)
        self.assertEqual(len(response.data["meal_items"]), 2)
        apple = response.data["meal_items"][0]
        self.assertEqual(apple["name"], "Apple")
        self.assertEqual(apple["food_version_id"], self.apple.current_version_id)
        self.assertEqual(apple["holistic_provenance"], "user_entered")
        self.assertIsNone(apple["confidence_score"])
        self.assertEqual(
            {option["key"] for option in apple["portion_options"]},
            {"base", "g", "oz"},
        )
        toast = response.data["meal_items"][1]
        self.assertEqual(toast["holistic_provenance"], "official")
        self.assertEqual(toast["confidence_score"], "0.990")
        nutrients = {item["key"]: item["amount"] for item in apple["nutrients"]}
        self.assertEqual(nutrients["calories"], "190.0000")
        self.assertEqual(nutrients["protein"], "1.0000")

    @override_settings(OPENAI_API_KEY="test-key")
    @patch("apps.estimates.provider.OpenAI", side_effect=AssertionError("AI called"))
    def test_create_defaults_blank_or_missing_names_without_ai(self, openai_client):
        first = self.create_meal(title=" ")
        payload = self.payload()
        del payload["title"]
        second = self.client.post("/api/meal-entries/", payload, format="json")
        next_day = self.create_meal(title="", entry_date="2026-08-17")

        self.assertEqual(second.status_code, status.HTTP_201_CREATED, second.data)
        self.assertEqual(first.data["title"], "Meal-00")
        self.assertEqual(second.data["title"], "Meal-01")
        self.assertEqual(next_day.data["title"], "Meal-00")
        deleted = self.client.delete(
            f"/api/meal-entries/{first.data['id']}/?expected_updated_at={first.data['updated_at']}"
        )
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)
        replacement = self.create_meal(title="")
        self.assertEqual(replacement.data["title"], "Meal-02")
        openai_client.assert_not_called()

    def test_saved_meal_reflects_food_rename_but_keeps_pinned_serving_and_nutrition(
        self,
    ):
        response = self.create_meal(
            meal_items=[{"food_item_id": self.apple.id, "servings": "1", "position": 0}]
        )
        saved_version = response.data["meal_items"][0]["food_version_id"]

        self.apple.name = "Red apple"
        self.apple.producer = "Example orchard"
        self.apple.save(update_fields=["name", "producer"])
        create_food_version(
            food_item=self.apple,
            definition={
                **definition(calories="120", protein="1"),
                "serving_quantity": Decimal("150"),
                "serving_label": "sliced apple",
                "serving_unit": "g",
            },
            created_by=self.owner,
        )
        detail = self.client.get(f"/api/meal-entries/{response.data['id']}/")

        item = detail.data["meal_items"][0]
        self.assertEqual(item["name"], "Red apple")
        self.assertEqual(item["producer"], "Example orchard")
        self.assertEqual(item["serving_quantity"], "1.000")
        self.assertEqual(item["serving_unit"], "item")
        self.assertEqual(item["serving_label"], "one item")
        self.assertEqual(item["food_version_id"], saved_version)
        self.assertEqual(item["nutrients"][0]["amount"], "95.0000")

        edit_response = self.client.patch(
            f"/api/meal-entries/{response.data['id']}/",
            self.payload(
                meal_items=[
                    {
                        "food_item_id": self.apple.id,
                        "food_version_id": saved_version,
                        "servings": "2",
                        "position": 0,
                    }
                ]
            ),
            format="json",
        )
        edited_item = edit_response.data["meal_items"][0]
        self.assertEqual(edited_item["food_version_id"], saved_version)
        self.assertEqual(edited_item["nutrients"][0]["amount"], "190.0000")

    def test_diary_batches_food_and_serving_reads_for_multiple_portions(self):
        self.create_meal()
        self.create_meal(
            meal_items=[
                {"food_item_id": self.apple.pk, "servings": "1", "position": 5},
                {"food_item_id": self.toast.pk, "servings": "2", "position": 2},
            ]
        )
        with self.assertNumQueries(4):
            meals = MealEntrySerializer(meals_for(self.owner), many=True).data
        self.assertEqual([item["position"] for item in meals[1]["meal_items"]], [2, 5])
        self.assertEqual(meals[1]["meal_items"][0]["producer"], "Example Bakery")

    def test_archived_food_meal_item_can_reuse_its_saved_version(self):
        created = self.create_meal(
            meal_items=[{"food_item_id": self.apple.id, "servings": "1", "position": 0}]
        )
        saved_version = created.data["meal_items"][0]["food_version_id"]
        archive_response = self.client.delete(f"/api/food-items/{self.apple.id}/")
        self.assertEqual(archive_response.status_code, status.HTTP_204_NO_CONTENT)

        edit_response = self.client.patch(
            f"/api/meal-entries/{created.data['id']}/",
            {
                "meal_items": [
                    {
                        "food_item_id": self.apple.id,
                        "food_version_id": saved_version,
                        "servings": "2",
                        "position": 0,
                    }
                ]
            },
            format="json",
        )

        self.assertEqual(edit_response.status_code, status.HTTP_200_OK)
        edited_item = edit_response.data["meal_items"][0]
        self.assertEqual(edited_item["food_version_id"], saved_version)
        self.assertEqual(edited_item["servings"], "2.0000")
        self.assertEqual(edited_item["nutrients"][0]["amount"], "190.0000")

        new_meal_response = self.client.post(
            "/api/meal-entries/",
            self.payload(
                meal_items=[
                    {"food_item_id": self.apple.id, "servings": "1", "position": 0}
                ]
            ),
            format="json",
        )
        self.assertEqual(new_meal_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_composite_ingredient_tree_is_copied_into_meal(self):
        composite = create_food_item(
            name="Apple toast",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.owner,
            definition=definition(
                calories="0",
                protein="0",
                ingredients=[
                    {"food_item": self.apple, "servings": Decimal("2"), "position": 0},
                    {"food_item": self.toast, "servings": Decimal("1"), "position": 1},
                ],
            ),
            created_by=self.owner,
        )

        response = self.create_meal(
            meal_items=[{"food_item_id": composite.id, "servings": "1", "position": 0}]
        )

        ingredient_names = {
            item["name"]
            for item in response.data["meal_items"][0]["ingredient_snapshot"]
        }
        self.assertEqual(ingredient_names, {"Apple", "Toast"})
        nutrients = {
            item["key"]: item["amount"]
            for item in response.data["meal_items"][0]["nutrients"]
        }
        self.assertEqual(nutrients["calories"], "270.0000")
        self.assertEqual(nutrients["protein"], "4.0000")
        ingredients = {
            item["name"]: {
                nutrient["key"]: nutrient["amount"] for nutrient in item["nutrients"]
            }
            for item in response.data["meal_items"][0]["ingredient_snapshot"]
        }
        self.assertEqual(ingredients["Apple"]["calories"], "95.0000")
        self.assertEqual(ingredients["Toast"]["calories"], "80.0000")

    def test_composite_reuses_descendant_across_independent_branches(self):
        branch_definition = {
            **definition(),
            "nutrients": {},
            "ingredients": [
                {"food_item": self.apple, "servings": Decimal("1"), "position": 0}
            ],
        }
        first_branch = create_food_item(
            name="First apple branch",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.owner,
            definition=branch_definition,
            created_by=self.owner,
        )
        second_branch = create_food_item(
            name="Second apple branch",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.owner,
            definition={
                **branch_definition,
                "ingredients": [
                    {
                        "food_item": self.apple,
                        "servings": Decimal("2"),
                        "position": 0,
                    }
                ],
            },
            created_by=self.owner,
        )
        composite = create_food_item(
            name="Shared descendant composite",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.owner,
            definition={
                **definition(),
                "nutrients": {},
                "ingredients": [
                    {
                        "food_item": first_branch,
                        "servings": Decimal("1"),
                        "position": 0,
                    },
                    {
                        "food_item": second_branch,
                        "servings": Decimal("1"),
                        "position": 1,
                    },
                ],
            },
            created_by=self.owner,
        )

        response = self.create_meal(
            meal_items=[{"food_item_id": composite.id, "servings": "1", "position": 0}]
        )

        item = response.data["meal_items"][0]
        nutrients = {value["key"]: value["amount"] for value in item["nutrients"]}
        nested_names = [
            nested["name"]
            for branch in item["ingredient_snapshot"]
            for nested in branch["ingredients"]
        ]
        self.assertEqual(nutrients["calories"], "285.0000")
        self.assertEqual(nutrients["protein"], "1.5000")
        self.assertEqual(nested_names, ["Apple", "Apple"])

    def test_daily_totals_sum_saved_meal_items(self):
        self.create_meal(title="Breakfast")
        self.create_meal(
            title="Snack",
            meal_items=[
                {"food_item_id": self.apple.id, "servings": "0.5", "position": 0}
            ],
        )
        known_sugar = MealItem.objects.order_by("id").first()
        known_sugar.sugar = Decimal("15")
        known_sugar.save(update_fields=["sugar"])

        response = self.client.get("/api/meal-entries/daily/?entry_date=2026-08-16")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["meal_entries"]), 2)
        totals = {item["key"]: item["amount"] for item in response.data["totals"]}
        self.assertEqual(totals["calories"], Decimal("317.5000"))
        self.assertEqual(totals["protein"], Decimal("4.2500"))
        self.assertEqual(totals["sugar"], Decimal("15.0000"))
        self.assertIsNone(totals["fiber"])

    def test_edit_replaces_ingredients_and_updates_daily_totals(self):
        created = self.create_meal()

        response = self.client.patch(
            f"/api/meal-entries/{created.data['id']}/",
            self.payload(
                title="Updated breakfast",
                meal_items=[
                    {"food_item_id": self.toast.id, "servings": "2", "position": 0}
                ],
            ),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["title"], "Updated breakfast")
        self.assertEqual(len(response.data["meal_items"]), 1)
        totals_response = self.client.get(
            "/api/meal-entries/daily/?entry_date=2026-08-16"
        )
        totals = {
            item["key"]: item["amount"] for item in totals_response.data["totals"]
        }
        self.assertEqual(totals["calories"], Decimal("160.0000"))

    def test_partial_edit_preserves_meal_items_when_they_are_omitted(self):
        created = self.create_meal()
        original_items = created.data["meal_items"]

        response = self.client.patch(
            f"/api/meal-entries/{created.data['id']}/",
            {"title": "Renamed breakfast", "notes": "Metadata only"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["title"], "Renamed breakfast")
        self.assertEqual(response.data["notes"], "Metadata only")
        self.assertEqual(response.data["meal_items"], original_items)
        self.assertEqual(
            MealItem.objects.filter(meal_entry_id=created.data["id"]).count(), 2
        )

    def test_users_cannot_read_edit_or_delete_another_users_meal(self):
        created = self.create_meal()
        self.client.force_authenticate(user=self.other_user)
        url = f"/api/meal-entries/{created.data['id']}/"

        retrieve_response = self.client.get(url)
        edit_response = self.client.patch(url, self.payload(), format="json")
        delete_response = self.client.delete(url)
        list_response = self.client.get("/api/meal-entries/?entry_date=2026-08-16")

        self.assertEqual(retrieve_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(edit_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(delete_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(list_response.data, [])
        self.assertTrue(MealEntry.objects.filter(pk=created.data["id"]).exists())

    def test_meal_rejects_another_users_private_food(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            "/api/meal-entries/",
            self.payload(
                meal_items=[
                    {"food_item_id": self.other_food.id, "servings": "1", "position": 0}
                ]
            ),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("meal_items", response.data)

    def test_deleting_snacks_requires_one_reviewed_timestamp(self):
        created = self.create_meal(category="snack")
        url = f"/api/meal-entries/{created.data['id']}/"
        timestamp = created.data["updated_at"]
        for query in (
            "",
            "?expected_updated_at=invalid",
            f"?expected_updated_at={timestamp}&expected_updated_at={timestamp}",
        ):
            with self.subTest(query=query):
                self.assertEqual(self.client.delete(url + query).status_code, 400)
        self.assertEqual(self.client.get(url).data, created.data)

    def test_snack_delete_requires_new_confirmation_after_an_append(self):
        first = self.create_meal(category="snack", notes="Morning")
        url = f"/api/meal-entries/{first.data['id']}/"
        combined = self.create_meal(category="snack", notes="Evening")
        stale = self.client.delete(
            f"{url}?expected_updated_at={first.data['updated_at']}"
        )
        self.assertEqual(stale.status_code, 409, stale.data)
        self.assertEqual(self.client.get(url).data, combined.data)
        reviewed = self.client.delete(
            f"{url}?expected_updated_at={combined.data['updated_at']}"
        )
        self.assertEqual(reviewed.status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_owner_can_delete_a_meal(self):
        created = self.create_meal()

        response = self.client.delete(
            f"/api/meal-entries/{created.data['id']}/?expected_updated_at={created.data['updated_at']}"
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(MealEntry.objects.filter(pk=created.data["id"]).exists())

    def test_daily_endpoint_validates_date(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get("/api/meal-entries/daily/?entry_date=not-a-date")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(date.fromisoformat("2026-08-16").year, 2026)

    def test_collection_endpoint_rejects_an_invalid_date(self):
        self.create_meal()

        for requested_date in ("not-a-date", ""):
            with self.subTest(requested_date=requested_date):
                response = self.client.get(
                    "/api/meal-entries/", {"entry_date": requested_date}
                )

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertEqual(
                    response.data["entry_date"],
                    "Supply a valid date in YYYY-MM-DD format.",
                )
