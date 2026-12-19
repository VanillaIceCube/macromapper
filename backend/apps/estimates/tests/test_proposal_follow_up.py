"""Proposal follow-up fields, catalog additions and reviewed metadata."""

from datetime import date
from decimal import Decimal
from unittest.mock import Mock, patch

from django.test import TestCase

from apps.foods.models import FoodItem

from ..models import MealProposal
from .helpers import ProposalFixtures, public_food, simple_ai_estimate


class ProposalFollowUpTests(ProposalFixtures, TestCase):
    def test_follow_up_addition_reuses_a_matching_catalog_food(self):
        public_food(name="Burger")
        kfc_fries = public_food(
            name="KFC Crinkle Cut Fries",
            producer="KFC",
            origin=FoodItem.Origin.RESTAURANT,
        )
        proposal_response = self.client.post(
            "/api/meal-proposals/",
            {"original_description": "Burger", "entry_date": "2026-08-16"},
            format="json",
        )
        addition = simple_ai_estimate(
            name="KFC Secret Recipe Fries",
            calories="320",
        )["meal_items"][0]
        addition.update(
            {
                "producer": "KFC",
                "origin": FoodItem.Origin.RESTAURANT,
                "_catalog_search": {
                    "search_name": "fries",
                    "producer": "KFC",
                    "quantity": 1,
                    "defining_terms": ["fries"],
                    "aliases": ["Crinkle Cut Fries"],
                },
            }
        )
        provider = Mock()
        provider.follow_up.return_value = {
            "title": "Burger & KFC Fries",
            "change_summary": "Added one order of KFC fries.",
            "confidence_score": Decimal("0.8"),
            "remove_keys": [],
            "serving_updates": [],
            "items_to_add": [addition],
            "estimation_provider": "OpenAI",
            "estimation_model": "gpt-test",
            "estimation_response_id": "resp_follow_up",
        }
        food_count = FoodItem.objects.count()

        with patch(
            "apps.estimates.views.get_estimation_provider", return_value=provider
        ):
            response = self.client.post(
                f"/api/meal-proposals/{proposal_response.data['id']}/follow-up/",
                {
                    "change_request": "I also had fries from KFC",
                    "title": proposal_response.data["title"],
                    "meal_items": proposal_response.data["meal_items"],
                },
                format="json",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["proposal"]["title"], "Burger & KFC Fries")
        self.assertEqual(FoodItem.objects.count(), food_count)
        self.assertEqual(
            response.data["proposal"]["meal_items"][1]["food_item_id"],
            kfc_fries.pk,
        )
        self.assertEqual(
            response.data["proposal"]["meal_items"][1]["nutrients"]["calories"],
            "100",
        )

    def test_ai_generated_proposal_round_trips_through_follow_up_validation(self):
        provider = Mock()
        provider.estimate.return_value = simple_ai_estimate(name="Apple", calories="95")

        with patch(
            "apps.estimates.services.get_estimation_provider", return_value=provider
        ):
            proposal_response = self.client.post(
                "/api/meal-proposals/",
                {"original_description": "A single apple", "entry_date": "2026-08-16"},
                format="json",
            )

        self.assertEqual(proposal_response.status_code, 201)
        self.assertNotIn("_catalog_search", proposal_response.data["meal_items"][0])
        provider.follow_up.return_value = {
            "title": "Half Apple",
            "change_summary": "Changed the apple to half a serving.",
            "confidence_score": Decimal("0.9"),
            "remove_keys": [],
            "serving_updates": [
                {"key": proposal_response.data["meal_items"][0]["key"], "servings": 0.5}
            ],
            "items_to_add": [],
            "estimation_provider": "OpenAI",
            "estimation_model": "gpt-test",
            "estimation_response_id": "resp_follow_up_round_trip",
        }

        with patch(
            "apps.estimates.views.get_estimation_provider", return_value=provider
        ):
            response = self.client.post(
                f"/api/meal-proposals/{proposal_response.data['id']}/follow-up/",
                {
                    "change_request": "I only ate half the apple",
                    "title": proposal_response.data["title"],
                    "notes": "Use the homemade version.",
                    "entry_date": "2026-08-18",
                    "meal_items": proposal_response.data["meal_items"],
                },
                format="json",
            )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["applied"])
        self.assertEqual(
            Decimal(response.data["proposal"]["meal_items"][0]["servings"]),
            Decimal("0.5"),
        )
        self.assertEqual(response.data["proposal"]["title"], "Half Apple")
        self.assertEqual(
            response.data["proposal"]["notes"], "Use the homemade version."
        )
        self.assertEqual(str(response.data["proposal"]["entry_date"]), "2026-08-18")
        history = response.data["proposal"]["revisions"]
        self.assertEqual(
            [str(row["entry_date"]) for row in history], ["2026-08-16", "2026-08-18"]
        )
        self.assertNotIn("parent_revision_id", history[1])
        self.assertEqual(
            response.data["proposal"]["revisions"][-1]["change_summary"],
            "Changed the apple to half a serving.",
        )
        self.assertEqual(
            response.data["proposal"]["revisions"][-1]["change_request"],
            "I only ate half the apple",
        )
        self.assertEqual(
            response.data["proposal"]["revisions"][-1]["notes"],
            "Use the homemade version.",
        )

        provider.follow_up.return_value = {
            "title": "Quarter Apple",
            "change_summary": "Changed the apple to a quarter serving.",
            "confidence_score": Decimal("0.85"),
            "remove_keys": [],
            "serving_updates": [
                {
                    "key": response.data["proposal"]["meal_items"][0]["key"],
                    "servings": 0.25,
                }
            ],
            "items_to_add": [],
            "estimation_provider": "OpenAI",
            "estimation_model": "gpt-test",
            "estimation_response_id": "resp_second_follow_up",
        }
        with patch(
            "apps.estimates.views.get_estimation_provider", return_value=provider
        ):
            second_response = self.client.post(
                f"/api/meal-proposals/{proposal_response.data['id']}/follow-up/",
                {
                    "change_request": "Actually, I only ate a quarter",
                    "title": response.data["proposal"]["title"],
                    "meal_items": response.data["proposal"]["meal_items"],
                },
                format="json",
            )

        self.assertEqual(second_response.status_code, 200)
        self.assertEqual(second_response.data["proposal"]["title"], "Quarter Apple")
        accepted = self.client.post(
            f"/api/meal-proposals/{proposal_response.data['id']}/accept/"
        )
        self.assertEqual(accepted.status_code, 201)
        self.assertEqual(str(accepted.data["entry_date"]), "2026-08-18")
        self.assertEqual(accepted.data["title"], "Quarter Apple")
        self.assertEqual(
            accepted.data["notes"],
            "Use the homemade version.\n\n"
            "Estimated from: A single apple\n\n"
            "AI adjustments:\n"
            "- I only ate half the apple\n"
            "- Actually, I only ate a quarter",
        )

    def test_follow_up_persists_reviewed_fields_when_no_food_change_applies(self):
        public_food(name="Apple")
        proposal_response = self.client.post(
            "/api/meal-proposals/",
            {"original_description": "Apple", "entry_date": "2026-08-16"},
            format="json",
        )
        provider = Mock()
        provider.follow_up.return_value = {
            "title": proposal_response.data["title"],
            "change_summary": "No applicable food changes were found.",
            "confidence_score": Decimal("0.9"),
            "remove_keys": [],
            "serving_updates": [],
            "items_to_add": [],
            "estimation_provider": "OpenAI",
            "estimation_model": "gpt-test",
            "estimation_response_id": "resp_no_food_change",
        }

        with patch(
            "apps.estimates.views.get_estimation_provider", return_value=provider
        ):
            response = self.client.post(
                f"/api/meal-proposals/{proposal_response.data['id']}/follow-up/",
                {
                    "change_request": "Move this meal to Monday",
                    "title": proposal_response.data["title"],
                    "notes": "Move this entry, but keep my note.",
                    "entry_date": "2026-08-17",
                    "meal_items": proposal_response.data["meal_items"],
                },
                format="json",
            )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.data["applied"])
        self.assertEqual(
            response.data["proposal"]["notes"],
            "Move this entry, but keep my note.",
        )
        self.assertEqual(str(response.data["proposal"]["entry_date"]), "2026-08-17")
        proposal = MealProposal.objects.get(pk=proposal_response.data["id"])
        self.assertEqual(proposal.entry_date, date(2026, 8, 17))
        self.assertEqual(proposal.notes, "Move this entry, but keep my note.")
        revisions = list(proposal.revisions.all())
        self.assertEqual(len(revisions), 2)
        self.assertEqual(revisions[1].revision_type, "user_reviewed")
        self.assertEqual(revisions[1].entry_date, proposal.entry_date)
        self.assertEqual(revisions[1].notes, proposal.notes)
        self.assertEqual(revisions[1].change_request, "")
        self.assertEqual(revisions[0].meal_items, revisions[1].meal_items)
