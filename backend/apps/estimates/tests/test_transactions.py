"""Concurrent provider waits, draft authorization and atomic publication."""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connections
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.foods.models import FoodItem, FoodItemVersion, FoodVersionEvidence
from apps.foods.services import create_food_item

from ..models import MealProposal
from ..provider import EstimationProviderError
from ..services import _catalog_food, create_proposal, save_draft, save_meal_draft


class EstimationTransactionTests(TransactionTestCase):
    def _draft(self):
        owner = get_user_model().objects.create_user(
            username="draft-owner", email="draft-owner@example.com"
        )
        food = create_food_item(
            name="Toast",
            visibility=FoodItem.Visibility.PRIVATE,
            owner=owner,
            origin="homemade",
            producer="",
            definition={
                "serving_quantity": Decimal("1"),
                "serving_unit": FoodItemVersion.ServingUnit.ITEM,
                "serving_label": "1 toast",
                "holistic_provenance": FoodVersionEvidence.Provenance.USER_ENTERED,
                "confidence_score": None,
                "nutrients": {"calories": Decimal("100")},
                "sources": [],
                "ingredients": [],
            },
            created_by=owner,
        )
        return (
            owner,
            food,
            {
                "owner": owner,
                "meal": None,
                "entry_date": "2026-10-11",
                "title": "",
                "notes": "",
                "meal_items": [
                    _catalog_food(food.current_version, servings=Decimal("1"))
                ],
            },
        )

    def test_blank_name_draft_rechecks_catalog_availability(self):
        owner, food, draft = self._draft()
        FoodItem.objects.filter(pk=food.pk).update(archived_at=timezone.now())
        data = {
            key: value for key, value in draft.items() if key not in {"owner", "meal"}
        }

        with self.assertRaises(ValidationError):
            save_draft(owner, data)

        self.assertFalse(owner.meal_entries.exists())

    def test_actor_draft_save_rechecks_live_owner_before_mutating(self):
        owner, _, draft = self._draft()
        draft["title"] = "Reviewed toast"
        meal = save_meal_draft(**draft)
        other = get_user_model().objects.create_user(username="other-draft-owner")
        data = {
            key: value for key, value in draft.items() if key not in {"owner", "meal"}
        }
        data["title"] = "Changed toast"
        with self.assertRaises(PermissionDenied):
            save_draft(other, data, meal)
        # The caller's stale instance must not authorize a former owner either.
        type(meal).objects.filter(pk=meal.pk).update(owner=other)
        with self.assertRaises(PermissionDenied):
            save_draft(owner, data, meal)
        meal.refresh_from_db()
        self.assertEqual(meal.title, "Reviewed toast")
        self.assertEqual(meal.meal_items.count(), 1)
        saved = save_draft(other, data, meal)
        self.assertEqual(saved.title, "Changed toast")
        self.assertEqual(saved.meal_items.count(), 1)

    def test_publication_and_proposal_roll_back_if_revision_fails(self):
        owner = get_user_model().objects.create_user(
            username="rollback-owner", email="rollback@example.com"
        )
        provider = Mock()
        provider.extract_intents.return_value = None
        provider.estimate.return_value = {
            "title": "Synthetic meal",
            "confidence_score": 0.8,
            "estimation_provider": "fake",
            "estimation_model": "fake",
            "estimation_response_id": "fake",
        }

        def publish(estimate):
            FoodItem.objects.create(
                name="Synthetic published food", visibility="public"
            )
            return []

        with (
            patch(
                "apps.estimates.services.get_estimation_provider", return_value=provider
            ),
            patch(
                "apps.estimates.services._public_estimate_items", side_effect=publish
            ),
            patch(
                "apps.estimates.services.create_proposal_revision",
                side_effect=RuntimeError("Synthetic revision failure"),
            ),
        ):
            with self.assertRaisesRegex(RuntimeError, "revision failure"):
                create_proposal(
                    owner=owner,
                    original_description="Unknown meal",
                    entry_date="2026-10-11",
                )
        self.assertFalse(FoodItem.objects.exists())
        self.assertFalse(MealProposal.objects.exists())

    def test_provider_wait_does_not_hold_a_sqlite_read_transaction(self):
        owner = get_user_model().objects.create_user(
            username="estimate-owner", email="estimate-owner@example.com"
        )

        def ordinary_write():
            try:
                get_user_model().objects.create_user(
                    username="concurrent-request", email="concurrent@example.com"
                )
            finally:
                connections.close_all()

        def estimate(description):
            self.assertFalse(connections["default"].in_atomic_block)
            with ThreadPoolExecutor(max_workers=1) as executor:
                executor.submit(ordinary_write).result(timeout=2)
            raise EstimationProviderError("Synthetic provider failure")

        provider = Mock()
        provider.extract_intents.return_value = None
        provider.estimate.side_effect = estimate
        with patch(
            "apps.estimates.services.get_estimation_provider", return_value=provider
        ):
            with self.assertRaises(EstimationProviderError):
                create_proposal(
                    owner=owner,
                    original_description="Unknown mixed meal",
                    entry_date="2026-10-11",
                )
        self.assertTrue(
            get_user_model().objects.filter(username="concurrent-request").exists()
        )
        self.assertFalse(MealProposal.objects.exists())
