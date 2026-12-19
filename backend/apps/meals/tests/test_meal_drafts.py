"""AI-assisted adjustments and reviewed meal drafts without premature diary writes."""

from decimal import Decimal
from unittest.mock import Mock, patch

from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from apps.estimates.models import MealProposal
from apps.estimates.provider import EstimationProviderError
from apps.estimates.services import _catalog_food
from apps.foods.models import FoodItem
from apps.foods.services import (
    create_food_item,
)

from ..models import MealEntry, MealItem
from .helpers import MealEntryFixtures, definition


class MealDraftTests(MealEntryFixtures, APITestCase):
    @patch("apps.meals.views.get_estimation_provider")
    def test_ai_adjustment_returns_an_editable_draft_without_changing_meal(
        self, get_provider
    ):
        created = self.create_meal(
            meal_items=[{"food_item_id": self.apple.id, "servings": "1", "position": 0}]
        )
        item = _catalog_food(
            self.apple.current_version,
            servings=Decimal("1"),
            key="saved-apple",
        )
        provider = Mock()
        provider.follow_up.return_value = {
            "title": "Breakfast",
            "change_summary": "Changed the apple to two servings.",
            "confidence_score": Decimal("0.9"),
            "remove_keys": [],
            "serving_updates": [{"key": "saved-apple", "servings": Decimal("2")}],
            "items_to_add": [],
            "estimation_provider": "OpenAI",
            "estimation_model": "gpt-test",
            "estimation_response_id": "resp-edit-meal",
        }
        get_provider.return_value = provider

        response = self.client.post(
            f"/api/meal-entries/{created.data['id']}/adjustments/",
            {
                "change_request": "Make that two apples",
                "entry_date": "2026-08-16",
                "title": "Breakfast",
                "notes": "Before work",
                "meal_items": [item],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertTrue(response.data["applied"])
        self.assertEqual(
            Decimal(response.data["proposal"]["meal_items"][0]["servings"]),
            Decimal("2"),
        )
        self.assertEqual(MealProposal.objects.count(), 0)
        saved_item = MealItem.objects.get(meal_entry_id=created.data["id"])
        self.assertEqual(saved_item.servings, Decimal("1"))

    @patch("apps.meals.views.get_estimation_provider")
    def test_ai_adjustment_preserves_an_archived_version_pinned_to_the_meal(
        self, get_provider
    ):
        created = self.create_meal(
            meal_items=[{"food_item_id": self.apple.id, "servings": "1", "position": 0}]
        )
        saved_version_id = created.data["meal_items"][0]["food_version_id"]
        item = _catalog_food(
            self.apple.current_version,
            servings=Decimal("1"),
            key="saved-apple",
        )
        archive_response = self.client.delete(f"/api/food-items/{self.apple.id}/")
        self.assertEqual(archive_response.status_code, status.HTTP_204_NO_CONTENT)
        provider = Mock()
        provider.follow_up.return_value = {
            "title": "Breakfast",
            "change_summary": "Changed the apple to two servings.",
            "confidence_score": Decimal("0.9"),
            "remove_keys": [],
            "serving_updates": [{"key": "saved-apple", "servings": Decimal("2")}],
            "items_to_add": [],
            "estimation_provider": "OpenAI",
            "estimation_model": "gpt-test",
            "estimation_response_id": "resp-archived-edit-meal",
        }
        get_provider.return_value = provider

        response = self.client.post(
            f"/api/meal-entries/{created.data['id']}/adjustments/",
            {
                "change_request": "Make that two apples",
                "entry_date": "2026-08-16",
                "title": "Breakfast",
                "notes": "Before work",
                "meal_items": [item],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        adjusted_item = response.data["proposal"]["meal_items"][0]
        self.assertEqual(adjusted_item["food_version_id"], saved_version_id)
        self.assertEqual(Decimal(adjusted_item["servings"]), Decimal("2"))
        self.assertEqual(MealProposal.objects.count(), 0)
        saved_item = MealItem.objects.get(meal_entry_id=created.data["id"])
        self.assertEqual(saved_item.food_version_id, saved_version_id)
        self.assertEqual(saved_item.servings, Decimal("1"))

    @patch("apps.meals.views.get_estimation_provider")
    def test_ai_adjustment_deletes_temporary_proposal_on_provider_error(
        self, get_provider
    ):
        created = self.create_meal(
            meal_items=[{"food_item_id": self.apple.id, "servings": "1", "position": 0}]
        )
        item = _catalog_food(
            self.apple.current_version,
            servings=Decimal("1"),
            key="saved-apple",
        )
        provider = Mock()
        provider.follow_up.side_effect = EstimationProviderError("Provider unavailable")
        get_provider.return_value = provider

        response = self.client.post(
            f"/api/meal-entries/{created.data['id']}/adjustments/",
            {
                "change_request": "Make that two apples",
                "entry_date": "2026-08-16",
                "title": "Breakfast",
                "notes": "Before work",
                "meal_items": [item],
            },
            format="json",
        )

        self.assertEqual(
            response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE, response.data
        )
        self.assertEqual(MealProposal.objects.count(), 0)

    @patch("apps.meals.views.get_estimation_provider")
    def test_ai_adjustment_deletes_temporary_proposal_on_unexpected_exception(
        self, get_provider
    ):
        created = self.create_meal(
            meal_items=[{"food_item_id": self.apple.id, "servings": "1", "position": 0}]
        )
        item = _catalog_food(
            self.apple.current_version,
            servings=Decimal("1"),
            key="saved-apple",
        )
        provider = Mock()
        provider.follow_up.side_effect = RuntimeError("Unexpected internal failure")
        get_provider.return_value = provider

        with self.assertRaises(RuntimeError):
            self.client.post(
                f"/api/meal-entries/{created.data['id']}/adjustments/",
                {
                    "change_request": "Make that two apples",
                    "entry_date": "2026-08-16",
                    "title": "Breakfast",
                    "notes": "Before work",
                    "meal_items": [item],
                },
                format="json",
            )

        self.assertEqual(MealProposal.objects.count(), 0)

    @override_settings(OPENAI_API_KEY="test-key")
    @patch("apps.estimates.provider.OpenAI", side_effect=AssertionError("AI called"))
    def test_new_draft_defaults_blank_or_missing_names_without_ai(self, openai_client):
        ordinary_meal = self.create_meal(title="")
        item = _catalog_food(self.apple.current_version, key="manual-apple")
        payload = {"entry_date": "2026-08-16", "meal_items": [item]}

        unnamed_draft = self.client.post(
            "/api/meal-entries/drafts/", payload, format="json"
        )
        blank_name_draft = self.client.post(
            "/api/meal-entries/drafts/", {**payload, "title": ""}, format="json"
        )

        self.assertEqual(ordinary_meal.data["title"], "Meal-00")
        self.assertEqual(
            unnamed_draft.status_code, status.HTTP_201_CREATED, unnamed_draft.data
        )
        self.assertEqual(
            blank_name_draft.status_code, status.HTTP_201_CREATED, blank_name_draft.data
        )
        self.assertEqual(unnamed_draft.data["title"], "Meal-01")
        self.assertEqual(blank_name_draft.data["title"], "Meal-02")
        openai_client.assert_not_called()

    def test_reviewed_snack_notes_replace_and_stale_writes_preserve_new_foods(self):
        self.client.force_authenticate(user=self.owner)
        draft = {
            "entry_date": "2026-08-16",
            "category": "snack",
            "title": "Afternoon",
            "notes": "Morning",
            "meal_items": [_catalog_food(self.apple.current_version, key="apple")],
        }
        url = "/api/meal-entries/drafts/"
        first = self.client.post(url, draft, format="json")
        edit_url = f"/api/meal-entries/{first.data['id']}/draft/"
        self.assertEqual(
            self.client.put(edit_url, draft, format="json").status_code, 400
        )
        reviewed = {
            **draft,
            "expected_snacks_updated_at": first.data["updated_at"],
            "notes": "x" * 2000,
        }
        added = self.client.post(url, reviewed, format="json")
        self.assertEqual(added.status_code, 201, added.data)
        self.assertEqual(added.data["notes"], "x" * 2000)
        self.assertEqual(self.client.post(url, draft, format="json").status_code, 400)
        self.assertEqual(
            self.client.post(url, reviewed, format="json").status_code, 409
        )
        stale = {**draft, "expected_updated_at": first.data["updated_at"]}
        self.assertEqual(
            self.client.put(edit_url, stale, format="json").status_code, 409
        )
        saved = MealEntry.objects.get(pk=first.data["id"])
        self.assertEqual(saved.meal_items.count(), 2)
        self.assertEqual(saved.notes, "x" * 2000)
        reviewed.update(notes="", expected_snacks_updated_at=added.data["updated_at"])
        cleared = self.client.post(url, reviewed, format="json")
        self.assertEqual(cleared.data["notes"], "")
        self.assertEqual(len(cleared.data["meal_items"]), 3)

    def test_snack_category_survives_a_full_draft_save_when_omitted(self):
        apple = _catalog_food(
            self.apple.current_version, servings=Decimal("1"), key="apple"
        )
        draft = {
            "entry_date": "2026-08-16",
            "title": "Afternoon apple",
            "notes": "",
            "meal_items": [apple],
        }
        self.client.force_authenticate(user=self.owner)
        snack = self.client.post(
            "/api/meal-entries/drafts/", {**draft, "category": "snack"}, format="json"
        )
        self.assertEqual(snack.status_code, 201, snack.data)
        self.assertEqual(snack.data["category"], "snack")
        url = f"/api/meal-entries/{snack.data['id']}/draft/"
        draft["expected_updated_at"] = snack.data["updated_at"]
        still_snack = self.client.put(url, draft, format="json")
        self.assertEqual(still_snack.status_code, 200, still_snack.data)
        self.assertEqual(still_snack.data["category"], "snack")

        draft["expected_updated_at"] = still_snack.data["updated_at"]
        now_meal = self.client.put(url, {**draft, "category": "meal"}, format="json")
        self.assertEqual(now_meal.status_code, 200, now_meal.data)
        self.assertEqual(now_meal.data["category"], "meal")
        original_item = snack.data["meal_items"][0]
        moved_item = now_meal.data["meal_items"][0]
        for field in (
            "food_version_id",
            "nutrients",
            "ingredient_snapshot",
            "servings",
        ):
            self.assertEqual(moved_item[field], original_item[field])

    def test_full_draft_create_keeps_reviewed_nutrition_on_the_meal(self):
        self.client.force_authenticate(user=self.owner)
        item = _catalog_food(
            self.apple.current_version,
            servings=Decimal("1"),
            key="manual-apple",
        )
        item["nutrients"]["calories"] = "120"

        response = self.client.post(
            "/api/meal-entries/drafts/",
            {
                "entry_date": "2026-08-16",
                "title": "Reviewed apple",
                "notes": "Adjusted before saving.",
                "meal_items": [item],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        saved_item = MealItem.objects.get(meal_entry_id=response.data["id"])
        self.assertEqual(saved_item.calories, Decimal("120"))
        self.assertTrue(saved_item.is_user_modified)
        self.assertEqual(saved_item.food_version_id, self.apple.current_version_id)
        self.assertEqual(
            response.data["meal_items"][0]["holistic_provenance"],
            "user_modified_estimate",
        )
        self.assertIsNone(response.data["meal_items"][0]["confidence_score"])

        resized = self.client.patch(
            f"/api/meal-entries/{response.data['id']}/",
            {
                "meal_items": [
                    {
                        "food_item_id": self.apple.pk,
                        "food_version_id": saved_item.food_version_id,
                        "servings": "2",
                        "position": 0,
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(resized.status_code, 200, resized.data)
        self.assertEqual(
            resized.data["meal_items"][0]["nutrients"][0]["amount"], "240.0000"
        )
        self.assertEqual(
            resized.data["meal_items"][0]["holistic_provenance"],
            "user_modified_estimate",
        )
        self.assertEqual(self.apple.current_version.calories, Decimal("95"))

    def test_removing_all_ingredients_stays_empty_and_rejects_private_injection(self):
        self.client.force_authenticate(user=self.owner)
        burger = create_food_item(
            name="Test burger",
            origin=FoodItem.Origin.RESTAURANT,
            producer="Example diner",
            visibility=FoodItem.Visibility.PUBLIC,
            owner=None,
            definition={
                **definition(
                    ingredients=[
                        {
                            "food_item": self.toast,
                            "servings": Decimal("1"),
                            "position": 0,
                        }
                    ]
                ),
                "holistic_provenance": "official",
                "confidence_score": Decimal("1"),
            },
            created_by=self.owner,
        )
        item = _catalog_food(burger.current_version)
        item["ingredients"] = []
        data = {
            "entry_date": "2026-08-16",
            "title": "My burger",
            "notes": "",
            "meal_items": [item],
        }
        response = self.client.post("/api/meal-entries/drafts/", data, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        saved = response.data["meal_items"][0]
        self.assertEqual(saved["ingredient_snapshot"], [])
        self.assertEqual(saved["nutrients"], [])
        self.assertEqual(saved["food_version_id"], burger.current_version_id)
        self.assertEqual(saved["holistic_provenance"], "user_modified_estimate")
        self.assertEqual(burger.current_version.ingredients.count(), 1)
        item["ingredients"] = [_catalog_food(self.other_food.current_version)]
        path = f"/api/meal-entries/{response.data['id']}/"
        rejected = self.client.put(path + "draft/", data, format="json")
        self.assertEqual(rejected.status_code, 400, rejected.data)
        self.assertEqual(self.client.get(path).data["meal_items"][0], saved)
        self.assertEqual(FoodItem.objects.filter(name="Test burger").count(), 1)

    def test_full_draft_update_keeps_ingredient_edit_on_meal(self):
        composite = create_food_item(
            name="Apple toast",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.owner,
            definition=definition(
                ingredients=[
                    {"food_item": self.apple, "servings": Decimal("1"), "position": 0},
                    {"food_item": self.toast, "servings": Decimal("1"), "position": 1},
                ],
            ),
            created_by=self.owner,
        )
        created = self.create_meal(
            meal_items=[
                {"food_item_id": self.apple.id, "servings": "1", "position": 0},
                {"food_item_id": composite.id, "servings": "1", "position": 1},
            ]
        )
        apple_version_id = created.data["meal_items"][0]["food_version_id"]
        composite_version_id = created.data["meal_items"][1]["food_version_id"]
        apple_item = _catalog_food(
            self.apple.current_version,
            servings=Decimal("2"),
            key="saved-apple",
        )
        composite_item = _catalog_food(
            composite.current_version,
            servings=Decimal("1"),
            key="saved-composite",
        )
        composite_item["ingredients"][0]["servings"] = "3"

        response = self.client.put(
            f"/api/meal-entries/{created.data['id']}/draft/",
            {
                "expected_updated_at": created.data["updated_at"],
                "entry_date": "2026-08-17",
                "title": "Updated breakfast",
                "notes": "Same meal, richer draft.",
                "meal_items": [apple_item, composite_item],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["id"], created.data["id"])
        self.assertEqual(MealEntry.objects.count(), 1)
        saved_items = list(MealItem.objects.filter(meal_entry_id=created.data["id"]))
        self.assertEqual(saved_items[0].food_version_id, apple_version_id)
        self.assertEqual(saved_items[0].servings, Decimal("2"))
        self.assertFalse(saved_items[0].is_user_modified)
        self.assertTrue(saved_items[1].is_user_modified)
        self.assertEqual(saved_items[1].food_version_id, composite_version_id)
        self.assertEqual(
            Decimal(saved_items[1].ingredient_snapshot[0]["servings"]), Decimal("3")
        )
        self.assertEqual(
            composite.current_version.ingredients.get(position=0).servings, Decimal("1")
        )

    def test_full_draft_update_can_modify_a_version_pinned_before_archiving(self):
        created = self.create_meal(
            meal_items=[{"food_item_id": self.apple.id, "servings": "1", "position": 0}]
        )
        saved_version_id = created.data["meal_items"][0]["food_version_id"]
        archive_response = self.client.delete(f"/api/food-items/{self.apple.id}/")
        self.assertEqual(archive_response.status_code, status.HTTP_204_NO_CONTENT)
        item = _catalog_food(
            self.apple.current_version,
            servings=Decimal("1"),
            key="archived-apple",
        )
        item["nutrients"]["calories"] = "120"

        response = self.client.put(
            f"/api/meal-entries/{created.data['id']}/draft/",
            {
                "expected_updated_at": created.data["updated_at"],
                "entry_date": "2026-08-17",
                "title": "Updated archived apple",
                "notes": "",
                "meal_items": [item],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        saved_item = MealItem.objects.get(meal_entry_id=created.data["id"])
        self.assertEqual(saved_item.calories, Decimal("120"))
        self.assertTrue(saved_item.is_user_modified)
        self.assertEqual(saved_item.food_version_id, saved_version_id)

    def test_ingredient_adjustment_distinguishes_zero_unknown_and_unchanged(self):
        self.client.force_authenticate(user=self.owner)
        recipe = create_food_item(
            name="Apple plate",
            origin="homemade",
            producer="",
            visibility=FoodItem.Visibility.PRIVATE,
            owner=self.owner,
            definition=definition(
                ingredients=[
                    {"food_item": self.apple, "servings": Decimal("2"), "position": 0},
                    {"food_item": self.toast, "servings": Decimal("1"), "position": 1},
                ]
            ),
            created_by=self.owner,
        )
        item = _catalog_food(recipe.current_version)
        item["ingredients"][0]["nutrients"].update(calories="0", protein=None)
        draft = {
            "title": "Apple plate",
            "entry_date": "2026-08-16",
            "meal_items": [item],
        }
        response = self.client.post("/api/meal-entries/drafts/", draft, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        saved = MealItem.objects.get()
        apple, toast = saved.ingredients.all()
        self.assertEqual(
            apple.nutrient_overrides, {"calories": "0.0000", "protein": None}
        )
        self.assertTrue(apple.is_user_modified)
        self.assertFalse(toast.is_user_modified)
        self.assertEqual(toast.nutrient_overrides, {})
        self.assertEqual(saved.calories, Decimal("80"))
        self.assertEqual(saved.protein, Decimal("3"))
        self.assertEqual(self.apple.current_version.calories, Decimal("95"))
        path = f"/api/meal-entries/{response.data['id']}/"
        self.client.force_authenticate(user=self.other_user)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.client.force_authenticate(user=self.owner)
        resized = self.client.patch(
            path,
            {
                "meal_items": [
                    {
                        "food_item_id": recipe.pk,
                        "food_version_id": recipe.current_version_id,
                        "servings": "2",
                        "position": 0,
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(resized.status_code, 200, resized.data)
        self.assertEqual(
            resized.data["meal_items"][0]["ingredient_snapshot"],
            response.data["meal_items"][0]["ingredient_snapshot"],
        )
        self.assertEqual(
            resized.data["meal_items"][0]["nutrients"][0]["amount"], "160.0000"
        )
