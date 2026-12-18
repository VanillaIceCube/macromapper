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
            item_inputs=[{"food_item_id": self.apple.id, "servings": "1", "order": 0}]
        )
        item = _catalog_food(
            self.apple.current_version,
            servings=Decimal("1"),
            key="saved-apple",
        )
        provider = Mock()
        provider.follow_up.return_value = {
            "name": "Breakfast",
            "message": "Changed the apple to two servings.",
            "confidence_score": Decimal("0.9"),
            "remove_keys": [],
            "serving_updates": [{"key": "saved-apple", "servings": Decimal("2")}],
            "items_to_add": [],
            "provider_name": "OpenAI",
            "provider_model": "gpt-test",
            "provider_response_id": "resp-edit-meal",
        }
        get_provider.return_value = provider

        response = self.client.post(
            f"/api/meals/{created.data['id']}/adjustments/",
            {
                "adjustment": "Make that two apples",
                "entry_date": "2026-08-16",
                "name": "Breakfast",
                "notes": "Before work",
                "items": [item],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertTrue(response.data["applied"])
        self.assertEqual(
            Decimal(response.data["proposal"]["items"][0]["servings"]),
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
            item_inputs=[{"food_item_id": self.apple.id, "servings": "1", "order": 0}]
        )
        saved_version_id = created.data["items"][0]["food_version_id"]
        item = _catalog_food(
            self.apple.current_version,
            servings=Decimal("1"),
            key="saved-apple",
        )
        archive_response = self.client.delete(f"/api/foods/{self.apple.id}/")
        self.assertEqual(archive_response.status_code, status.HTTP_204_NO_CONTENT)
        provider = Mock()
        provider.follow_up.return_value = {
            "name": "Breakfast",
            "message": "Changed the apple to two servings.",
            "confidence_score": Decimal("0.9"),
            "remove_keys": [],
            "serving_updates": [{"key": "saved-apple", "servings": Decimal("2")}],
            "items_to_add": [],
            "provider_name": "OpenAI",
            "provider_model": "gpt-test",
            "provider_response_id": "resp-archived-edit-meal",
        }
        get_provider.return_value = provider

        response = self.client.post(
            f"/api/meals/{created.data['id']}/adjustments/",
            {
                "adjustment": "Make that two apples",
                "entry_date": "2026-08-16",
                "name": "Breakfast",
                "notes": "Before work",
                "items": [item],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        adjusted_item = response.data["proposal"]["items"][0]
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
            item_inputs=[{"food_item_id": self.apple.id, "servings": "1", "order": 0}]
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
            f"/api/meals/{created.data['id']}/adjustments/",
            {
                "adjustment": "Make that two apples",
                "entry_date": "2026-08-16",
                "name": "Breakfast",
                "notes": "Before work",
                "items": [item],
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
            item_inputs=[{"food_item_id": self.apple.id, "servings": "1", "order": 0}]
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
                f"/api/meals/{created.data['id']}/adjustments/",
                {
                    "adjustment": "Make that two apples",
                    "entry_date": "2026-08-16",
                    "name": "Breakfast",
                    "notes": "Before work",
                    "items": [item],
                },
                format="json",
            )

        self.assertEqual(MealProposal.objects.count(), 0)

    @override_settings(OPENAI_API_KEY="test-key")
    @patch("apps.estimates.provider.OpenAI", side_effect=AssertionError("AI called"))
    def test_new_draft_defaults_blank_or_missing_names_without_ai(self, openai_client):
        ordinary_meal = self.create_meal(name="")
        item = _catalog_food(self.apple.current_version, key="manual-apple")
        payload = {"entry_date": "2026-08-16", "items": [item]}

        unnamed_draft = self.client.post("/api/meals/drafts/", payload, format="json")
        blank_name_draft = self.client.post(
            "/api/meals/drafts/", {**payload, "name": ""}, format="json"
        )

        self.assertEqual(ordinary_meal.data["name"], "Meal-00")
        self.assertEqual(
            unnamed_draft.status_code, status.HTTP_201_CREATED, unnamed_draft.data
        )
        self.assertEqual(
            blank_name_draft.status_code, status.HTTP_201_CREATED, blank_name_draft.data
        )
        self.assertEqual(unnamed_draft.data["name"], "Meal-01")
        self.assertEqual(blank_name_draft.data["name"], "Meal-02")
        openai_client.assert_not_called()

    def test_full_draft_create_keeps_reviewed_nutrition_on_the_meal(self):
        self.client.force_authenticate(user=self.owner)
        item = _catalog_food(
            self.apple.current_version,
            servings=Decimal("1"),
            key="manual-apple",
        )
        item["nutrients"]["calories"] = "120"

        response = self.client.post(
            "/api/meals/drafts/",
            {
                "entry_date": "2026-08-16",
                "name": "Reviewed apple",
                "notes": "Adjusted before saving.",
                "items": [item],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        saved_item = MealItem.objects.get(meal_entry_id=response.data["id"])
        self.assertEqual(saved_item.calories, Decimal("120"))
        self.assertTrue(saved_item.is_user_modified)
        self.assertEqual(saved_item.food_version_id, self.apple.current_version_id)
        self.assertEqual(
            response.data["items"][0]["provenance"], "user_modified_estimate"
        )
        self.assertIsNone(response.data["items"][0]["confidence_score"])

        resized = self.client.patch(
            f"/api/meals/{response.data['id']}/",
            {
                "item_inputs": [
                    {
                        "food_item_id": self.apple.pk,
                        "food_version": saved_item.food_version_id,
                        "servings": "2",
                        "order": 0,
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(resized.status_code, 200, resized.data)
        self.assertEqual(resized.data["items"][0]["nutrients"][0]["amount"], "240.0000")
        self.assertEqual(
            resized.data["items"][0]["provenance"], "user_modified_estimate"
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
                    components=[
                        {"food_item": self.toast, "servings": Decimal("1"), "order": 0}
                    ]
                ),
                "provenance": "official",
                "confidence_score": Decimal("1"),
            },
            created_by=self.owner,
        )
        item = _catalog_food(burger.current_version)
        item["components"] = []
        data = {
            "entry_date": "2026-08-16",
            "name": "My burger",
            "notes": "",
            "items": [item],
        }
        response = self.client.post("/api/meals/drafts/", data, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        saved = response.data["items"][0]
        self.assertEqual(saved["component_snapshot"], [])
        self.assertEqual(saved["nutrients"], [])
        self.assertEqual(saved["food_version_id"], burger.current_version_id)
        self.assertEqual(saved["provenance"], "user_modified_estimate")
        self.assertEqual(burger.current_version.ingredients.count(), 1)
        item["components"] = [_catalog_food(self.other_food.current_version)]
        path = f"/api/meals/{response.data['id']}/"
        rejected = self.client.put(path + "draft/", data, format="json")
        self.assertEqual(rejected.status_code, 400, rejected.data)
        self.assertEqual(self.client.get(path).data["items"][0], saved)
        self.assertEqual(FoodItem.objects.filter(name="Test burger").count(), 1)

    def test_full_draft_update_keeps_component_edit_on_meal(self):
        composite = create_food_item(
            name="Apple toast",
            visibility=FoodItem.Visibility.PRIVATE,
            origin=FoodItem.Origin.GENERIC,
            producer="",
            owner=self.owner,
            definition=definition(
                components=[
                    {"food_item": self.apple, "servings": Decimal("1"), "order": 0},
                    {"food_item": self.toast, "servings": Decimal("1"), "order": 1},
                ],
            ),
            created_by=self.owner,
        )
        created = self.create_meal(
            item_inputs=[
                {"food_item_id": self.apple.id, "servings": "1", "order": 0},
                {"food_item_id": composite.id, "servings": "1", "order": 1},
            ]
        )
        apple_version_id = created.data["items"][0]["food_version_id"]
        composite_version_id = created.data["items"][1]["food_version_id"]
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
        composite_item["components"][0]["servings"] = "3"

        response = self.client.put(
            f"/api/meals/{created.data['id']}/draft/",
            {
                "entry_date": "2026-08-17",
                "name": "Updated breakfast",
                "notes": "Same meal, richer draft.",
                "items": [apple_item, composite_item],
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
            item_inputs=[{"food_item_id": self.apple.id, "servings": "1", "order": 0}]
        )
        saved_version_id = created.data["items"][0]["food_version_id"]
        archive_response = self.client.delete(f"/api/foods/{self.apple.id}/")
        self.assertEqual(archive_response.status_code, status.HTTP_204_NO_CONTENT)
        item = _catalog_food(
            self.apple.current_version,
            servings=Decimal("1"),
            key="archived-apple",
        )
        item["nutrients"]["calories"] = "120"

        response = self.client.put(
            f"/api/meals/{created.data['id']}/draft/",
            {
                "entry_date": "2026-08-17",
                "name": "Updated archived apple",
                "notes": "",
                "items": [item],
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
            origin=FoodItem.Origin.HOMEMADE,
            producer="",
            visibility=FoodItem.Visibility.PRIVATE,
            owner=self.owner,
            definition=definition(
                components=[
                    {"food_item": self.apple, "servings": Decimal("2"), "order": 0},
                    {"food_item": self.toast, "servings": Decimal("1"), "order": 1},
                ]
            ),
            created_by=self.owner,
        )
        item = _catalog_food(recipe.current_version)
        item["components"][0]["nutrients"].update(calories="0", protein=None)
        draft = {"name": "Apple plate", "entry_date": "2026-08-16", "items": [item]}
        response = self.client.post("/api/meals/drafts/", draft, format="json")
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
        path = f"/api/meals/{response.data['id']}/"
        self.client.force_authenticate(user=self.other_user)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.client.force_authenticate(user=self.owner)
        resized = self.client.patch(
            path,
            {
                "item_inputs": [
                    {
                        "food_item_id": recipe.pk,
                        "food_version": recipe.current_version_id,
                        "servings": "2",
                        "order": 0,
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(resized.status_code, 200, resized.data)
        self.assertEqual(
            resized.data["items"][0]["component_snapshot"],
            response.data["items"][0]["component_snapshot"],
        )
        self.assertEqual(resized.data["items"][0]["nutrients"][0]["amount"], "160.0000")
