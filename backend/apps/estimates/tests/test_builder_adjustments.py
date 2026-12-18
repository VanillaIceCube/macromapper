"""Manual and AI-assisted meal builder adjustments."""

from copy import deepcopy
from decimal import Decimal
from unittest.mock import Mock, patch

from django.test import TestCase

from ..models import MealProposal
from .helpers import ProposalFixtures, public_food, simple_ai_estimate


class BuilderAdjustmentTests(ProposalFixtures, TestCase):
    def test_builder_adjustment_can_create_a_meal_from_no_foods(self):
        addition = simple_ai_estimate(name="Apple", calories="95")["meal_items"][0]
        provider = Mock()
        provider.follow_up.return_value = {
            "title": "Apple Snack",
            "change_summary": "Added an apple.",
            "confidence_score": Decimal("0.9"),
            "remove_keys": [],
            "serving_updates": [],
            "items_to_add": [addition],
            "estimation_provider": "OpenAI",
            "estimation_model": "gpt-test",
            "estimation_response_id": "resp_empty_builder_adjustment",
        }

        with patch(
            "apps.estimates.views.get_estimation_provider", return_value=provider
        ):
            response = self.client.post(
                "/api/meal-proposals/adjustments/",
                {
                    "change_request": "Add an apple",
                    "entry_date": "2026-08-16",
                    "title": "",
                    "notes": "",
                    "meal_items": [],
                },
                format="json",
            )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["applied"])
        self.assertEqual(response.data["proposal"]["title"], "Apple Snack")
        self.assertEqual(response.data["proposal"]["meal_items"][0]["name"], "Apple")
        history = response.data["proposal"]["revisions"]
        self.assertEqual(
            [row["revision_type"] for row in history], ["generated", "ai_follow_up"]
        )
        self.assertEqual(history[0]["meal_items"], [])
        self.assertEqual(
            history[1]["meal_items"], response.data["proposal"]["meal_items"]
        )
        provider.follow_up.assert_called_once_with(
            original_description="",
            meal_title="Meal",
            meal_items=[],
            change_request="Add an apple",
        )

        accepted = self.client.post(
            f"/api/meal-proposals/{response.data['proposal']['id']}/accept/"
        )

        self.assertEqual(accepted.status_code, 201, accepted.data)
        self.assertEqual(accepted.data["title"], "Apple Snack")
        self.assertIn("AI adjustments:\n- Add an apple", accepted.data["notes"])
        self.assertNotIn("Estimated from:", accepted.data["notes"])

    def test_builder_adjustment_preserves_catalog_foods_and_applies_quantity_changes(
        self,
    ):
        apple = public_food(name="Apple")
        proposal_response = self.client.post(
            "/api/meal-proposals/",
            {"original_description": "Apple", "entry_date": "2026-08-16"},
            format="json",
        )
        item = proposal_response.data["meal_items"][0]
        provider = Mock()
        provider.follow_up.return_value = {
            "title": "Two Apples",
            "change_summary": "Changed the apple quantity to two.",
            "confidence_score": Decimal("0.95"),
            "remove_keys": [],
            "serving_updates": [{"key": item["key"], "servings": 2}],
            "items_to_add": [],
            "estimation_provider": "OpenAI",
            "estimation_model": "gpt-test",
            "estimation_response_id": "resp_builder_quantity_adjustment",
        }

        with patch(
            "apps.estimates.views.get_estimation_provider", return_value=provider
        ):
            response = self.client.post(
                "/api/meal-proposals/adjustments/",
                {
                    "change_request": "Make that two apples",
                    "entry_date": "2026-08-16",
                    "title": "Apple",
                    "notes": "",
                    "meal_items": [item],
                },
                format="json",
            )

        self.assertEqual(response.status_code, 200, response.data)
        adjusted_item = response.data["proposal"]["meal_items"][0]
        self.assertEqual(adjusted_item["food_item_id"], apple.pk)
        self.assertEqual(Decimal(adjusted_item["servings"]), Decimal("2"))
        self.assertEqual(response.data["proposal"]["title"], "Two Apples")

    def test_builder_adjustment_accepts_removed_catalog_ingredients(self):
        tortilla = public_food(name="Flour tortilla")
        filling = public_food(name="Egg and potato filling")
        burrito = public_food(
            name="Breakfast burrito",
            ingredients=[
                {"food_item": tortilla, "servings": Decimal("1"), "position": 0},
                {"food_item": filling, "servings": Decimal("1"), "position": 1},
            ],
        )
        proposal_response = self.client.post(
            "/api/meal-proposals/",
            {"original_description": "Breakfast burrito", "entry_date": "2026-08-16"},
            format="json",
        )
        item = deepcopy(proposal_response.data["meal_items"][0])
        item["ingredients"] = [item["ingredients"][1]]
        provider = Mock()
        provider.follow_up.return_value = {
            "title": "Double filling bowl",
            "change_summary": "Removed the tortilla and doubled the remaining filling.",
            "confidence_score": Decimal("0.9"),
            "remove_keys": [],
            "serving_updates": [{"key": item["key"], "servings": 2}],
            "items_to_add": [],
            "estimation_provider": "OpenAI",
            "estimation_model": "gpt-test",
            "estimation_response_id": "resp_removed_ingredient",
        }

        with patch(
            "apps.estimates.views.get_estimation_provider", return_value=provider
        ):
            response = self.client.post(
                "/api/meal-proposals/adjustments/",
                {
                    "change_request": "Remove the tortilla and make it two servings",
                    "entry_date": "2026-08-16",
                    "title": "Breakfast burrito",
                    "notes": "",
                    "meal_items": [item],
                },
                format="json",
            )

        self.assertEqual(response.status_code, 200, response.data)
        adjusted_item = response.data["proposal"]["meal_items"][0]
        self.assertEqual(adjusted_item["food_item_id"], burrito.pk)
        self.assertEqual(
            [ingredient["food_item_id"] for ingredient in adjusted_item["ingredients"]],
            [filling.pk],
        )
        self.assertEqual(adjusted_item["source_kind"], "user_modified_estimate")

    def test_builder_adjustment_cleans_up_proposal_on_unexpected_exception(self):
        public_food(name="Apple")
        proposal_response = self.client.post(
            "/api/meal-proposals/",
            {"original_description": "Apple", "entry_date": "2026-08-16"},
            format="json",
        )
        item = proposal_response.data["meal_items"][0]
        initial_count = MealProposal.objects.count()
        provider = Mock()
        provider.follow_up.side_effect = RuntimeError("Unexpected provider error")

        with patch(
            "apps.estimates.views.get_estimation_provider", return_value=provider
        ):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    "/api/meal-proposals/adjustments/",
                    {
                        "change_request": "Make that two apples",
                        "entry_date": "2026-08-16",
                        "title": "Apple",
                        "notes": "",
                        "meal_items": [item],
                    },
                    format="json",
                )

        self.assertEqual(MealProposal.objects.count(), initial_count)
