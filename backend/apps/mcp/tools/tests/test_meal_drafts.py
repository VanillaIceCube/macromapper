"""MCP draft execution, committed receipts, rollback and stale-state rejection."""

from unittest import skipUnless
from unittest.mock import patch

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.test import TestCase
from rest_framework.exceptions import ValidationError

from apps.estimates.models import MealProposal
from apps.foods.models import FoodItem
from apps.foods.services import create_food_item
from apps.meals.models import MealEntry, MealItem
from apps.meals.serializers import MealEntrySerializer

from .. import queries, results, services
from ..models import Execution
from .helpers import MealToolFixtures, definition


@skipUnless(settings.MCP_ENABLED, "Run the enabled app-owned OAuth profile")
class MCPMealDraftTests(MealToolFixtures, TestCase):
    def test_draft_and_meal_commands_share_the_snack_category(self):
        draft = self.draft_payload([self.food])
        with self.assertRaises(ValidationError):
            self.execute(
                self.request(
                    "meal.draft_create", payload={**draft, "category": "dessert"}
                )
            )

        created = self.execute(
            self.request("meal.draft_create", payload={**draft, "category": "snack"})
        )
        snack = created["result"]["data"]
        self.assertEqual(snack["category"], "snack")
        read = queries.get_meal(self.raw, snack["id"])["data"]
        self.assertEqual(read["category"], "snack")
        for entry in (snack, read):
            self.assertNotIn("estimate_source", entry)
            self.assertNotIn("confidence_score", entry)
            self.assertIn("holistic_provenance", entry["meal_items"][0])
            self.assertIn("confidence_score", entry["meal_items"][0])
        moved = self.execute(
            self.request("meal.update", snack["id"], {"category": "meal"})
        )
        self.assertEqual(moved["result"]["data"]["category"], "meal")
        self.assertEqual(moved["result"]["data"]["meal_items"], snack["meal_items"])

    def test_mcp_append_invalidates_open_diary_draft_and_delete_confirmation(self):
        from rest_framework.test import APIClient

        draft = {
            **self.draft_payload([self.food]),
            "category": "snack",
            "notes": "Morning",
        }
        saved = self.execute(self.request("meal.draft_create", payload=draft))[
            "result"
        ]["data"]
        self.execute(
            self.request("meal.draft_create", payload={**draft, "notes": "Later"})
        )
        client = APIClient()
        client.force_authenticate(user=self.user)
        conflict = client.put(
            f"/api/meal-entries/{saved['id']}/draft/",
            {**draft, "expected_updated_at": saved["updated_at"]},
            format="json",
        )
        self.assertEqual(conflict.status_code, 409, conflict.data)
        deletion = client.delete(
            f"/api/meal-entries/{saved['id']}/?expected_updated_at={saved['updated_at']}"
        )
        self.assertEqual(deletion.status_code, 409, deletion.data)
        combined = MealEntry.objects.get(owner=self.user)
        self.assertEqual(combined.notes, "Morning\n\nLater")
        self.assertEqual(combined.meal_items.count(), 2)

    def test_replaying_a_snack_append_keeps_both_foods_once(self):
        draft = {**self.draft_payload([self.food]), "category": "snack"}
        first = self.execute(self.request("meal.draft_create", payload=draft))
        pending = self.request("meal.draft_create", payload=draft)
        second = self.execute(pending)
        self.assertEqual(first["result"]["data"]["id"], second["result"]["data"]["id"])
        self.assertTrue(self.execute(pending)["replayed"])
        self.assertEqual(MealEntry.objects.get(owner=self.user).meal_items.count(), 2)

    def test_create_and_edit_fifty_foods(self):
        payload = self.meal_payload()
        payload["meal_items"] = [
            {"food_item_id": self.food.pk, "servings": "1", "position": index}
            for index in range(50)
        ]
        outcome = self.execute(self.request("meal.create", payload=payload))
        meal = MealEntry.objects.get(pk=outcome["result"]["data"]["id"])
        self.assertEqual(meal.meal_items.count(), 50)
        self.execute(self.request("meal.update", meal.pk, {"notes": "Updated"}))
        meal.refresh_from_db()
        self.assertEqual(meal.notes, "Updated")

    def test_large_updates_save_once_instead_of_rolling_back_output_budget(self):
        food = self.composite()
        for action in ("meal.update", "meal.draft_update", "meal.draft_create"):
            with self.subTest(action=action):
                meal = self.make_meal() if action != "meal.draft_create" else None
                if action == "meal.update":
                    payload = self.meal_payload()
                    payload["meal_items"] = [
                        {"food_item_id": food.pk, "servings": "1", "position": index}
                        for index in range(5)
                    ]
                else:
                    payload = self.draft_payload([food] * 5)
                    # The meal editor sends the reviewed values, not read-only evidence.
                    for item in payload["meal_items"]:
                        item.pop("nutrient_provenance")
                        for ingredient in item["ingredients"]:
                            ingredient.pop("nutrient_provenance")
                if action == "meal.draft_update":
                    payload["expected_updated_at"] = meal.updated_at.isoformat()
                results.json_value(payload)  # Existing 32-KiB / 2,000-node limit.
                pending = self.request(action, meal.pk if meal else None, payload)
                before = MealEntry.objects.count()
                outcome = self.execute(pending)
                self.assertTrue(outcome["applied"])
                self.assertTrue(outcome["result"]["truncated"])
                saved = MealEntry.objects.get(pk=outcome["result"]["data"]["id"])
                self.assertEqual(saved.meal_items.count(), 5)
                self.assertEqual(MealEntry.objects.count(), before + (meal is None))
                results.json_value(outcome, maximum=65536)
                with self.assertRaises(ValidationError):
                    results.result(MealEntrySerializer(saved).data)
                self.assertTrue(self.execute(pending)["replayed"])
                self.assertEqual(
                    Execution.objects.get(pk=pending["request_id"]).state,
                    Execution.State.COMPLETED,
                )

    def test_unlinked_manual_draft_fails_before_execution_with_catalog_guidance(self):
        payload = self.draft_payload([self.food])
        manual = {
            "key": "manual-bar",
            "name": "Synthetic ice cream bar",
            "holistic_provenance": "user_entered",
            "source_kind": "user_entered",
            "nutrients": {"calories": "180", "fiber": None},
            "sources": [{"title": "Retailer", "url": "https://example.com/bar"}],
        }
        for items in ([manual], payload["meal_items"] + [manual]):
            with self.subTest(mixed=len(items) > 1):
                payload["meal_items"] = items
                with self.assertRaisesMessage(ValidationError, "food.create"):
                    self.execute(self.request("meal.draft_create", payload=payload))
                self.assertFalse(Execution.objects.exists())
                self.assertFalse(MealEntry.objects.exists())
                self.assertFalse(MealProposal.objects.exists())

    def test_manual_food_create_then_mixed_draft_saves_once_without_ai(self):
        with patch(
            "apps.estimates.services.get_estimation_provider",
            side_effect=AssertionError("No paid request"),
        ):
            personal = self.execute(
                self.request(
                    "food.create",
                    payload={
                        "name": "Synthetic manual bar",
                        "origin": "homemade",
                        "visibility": "private",
                        "producer": "",
                        "definition": definition("180"),
                    },
                )
            )
            food = FoodItem.objects.get(pk=personal["result"]["data"]["id"])
            self.assertEqual(food.owner, self.user)
            payload = self.draft_payload([self.food, food])
            payload["meal_items"][0]["servings"] = "0.5"
            pending = self.request("meal.draft_create", payload=payload)
            self.assertFalse(MealEntry.objects.exists())
            outcome = self.execute(pending)
            self.assertFalse(outcome["result"]["truncated"])
            meal_id = outcome["result"]["data"]["id"]
            self.assertEqual(MealEntry.objects.count(), 1)
            self.assertEqual(MealItem.objects.filter(meal_entry_id=meal_id).count(), 2)
            self.assertTrue(self.execute(pending)["replayed"])
            self.assertFalse(MealProposal.objects.exists())

    def test_small_update_and_draft_update_preserve_full_results(self):
        meal = self.make_meal()
        for action, payload in (
            ("meal.update", {"notes": "Small edit"}),
            ("meal.draft_update", self.draft_payload([self.food])),
        ):
            with self.subTest(action=action):
                if action == "meal.draft_update":
                    meal.refresh_from_db()
                    payload["expected_updated_at"] = meal.updated_at.isoformat()
                outcome = self.execute(self.request(action, meal.pk, payload))
                self.assertFalse(outcome["result"]["truncated"])
                self.assertEqual(outcome["result"]["data"]["id"], meal.pk)
                self.assertEqual(len(outcome["result"]["data"]["meal_items"]), 1)

    def test_byte_budget_success_receipt_does_not_mask_business_failure(self):
        meal = self.make_meal()
        original = MealEntrySerializer.to_representation

        def oversized(serializer, instance):
            return original(serializer, instance) | {
                "synthetic_expansion": ["é" * 1900] * 10
            }

        with patch.object(MealEntrySerializer, "to_representation", oversized):
            pending = self.request(
                "meal.update", meal.pk, {"notes": "Saved despite bytes"}
            )
            outcome = self.execute(pending)
        self.assertTrue(outcome["result"]["truncated"])
        self.assertEqual(outcome["result"]["data"]["id"], meal.pk)
        results.json_value(outcome, maximum=65536)
        meal.refresh_from_db()
        self.assertEqual(meal.notes, "Saved despite bytes")
        self.assertTrue(self.execute(pending)["replayed"])

    def test_real_business_failure_rolls_back_meal_items_and_receipt(self):
        meal = self.make_meal()
        before_items = list(meal.meal_items.values_list("pk", flat=True))
        pending = self.request(
            "meal.update",
            meal.pk,
            {
                "title": "Must roll back",
                "meal_items": self.meal_payload()["meal_items"],
            },
        )

        def fail_after_delete(*, meal_entry, item_inputs):
            meal_entry.meal_items.all().delete()
            raise DjangoValidationError("Synthetic business failure")

        with patch("apps.meals.services.replace_meal_items", fail_after_delete):
            with self.assertRaises(DjangoValidationError):
                self.execute(pending)
        meal.refresh_from_db()
        self.assertEqual(meal.title, "Lunch")
        self.assertEqual(
            list(meal.meal_items.values_list("pk", flat=True)), before_items
        )
        self.assertEqual(
            Execution.objects.get(pk=pending["request_id"]).state,
            Execution.State.APPROVED,
        )

    def test_draft_business_failure_rolls_back_new_private_food_and_receipt(self):
        payload = self.draft_payload([self.food])
        payload["meal_items"][0]["nutrients"]["calories"] = "250"
        pending = self.request("meal.draft_create", payload=payload)
        before = FoodItem.objects.count()
        with patch(
            "apps.meals.services.replace_meal_items",
            side_effect=DjangoValidationError("Synthetic business failure"),
        ):
            with self.assertRaises(ValidationError):
                self.execute(pending)
        self.assertEqual(FoodItem.objects.count(), before)
        self.assertFalse(MealEntry.objects.exists())
        self.assertFalse(MealItem.objects.exists())
        self.assertEqual(
            Execution.objects.get(pk=pending["request_id"]).state,
            Execution.State.APPROVED,
        )

    def test_manual_draft_is_validated_before_receipt_or_business_writes(self):
        payload = self.draft_payload([self.food])
        payload["meal_items"][0].update(food_item_id=None, food_version_id=None)
        request = self.request("meal.draft_create", payload=payload)
        with self.assertRaisesMessage(ValidationError, "food.create"):
            self.execute(request)
        self.assertFalse(Execution.objects.filter(pk=request["request_id"]).exists())
        self.assertFalse(MealEntry.objects.exists())

    def test_request_errors_are_actionable_and_replay_preserves_later_draft_edits(self):
        request = self.request(
            "meal.draft_create", payload=self.draft_payload([self.food])
        )
        with self.assertRaisesMessage(ValidationError, "request UUID"):
            self.execute(request | {"request_id": "invalid"})
        created = self.execute(request)
        meal = MealEntry.objects.get(pk=created["result"]["data"]["id"])
        meal.notes = "Website changed"
        meal.save()
        self.assertTrue(self.execute(request)["replayed"])
        with self.assertRaisesMessage(ValidationError, "different arguments"):
            self.execute(
                request | {"payload": request["payload"] | {"notes": "Different"}}
            )
        meal.refresh_from_db()
        self.assertEqual(meal.notes, "Website changed")

    def test_foreign_food_and_changed_ingredients_fail_draft_execution_without_writes(
        self,
    ):
        foreign = create_food_item(
            name="Private food",
            visibility="private",
            origin="homemade",
            producer="",
            owner=self.other,
            definition=definition(),
            created_by=self.other,
        )
        with self.assertRaises(ValidationError):
            self.execute(
                self.request("meal.draft_create", payload=self.draft_payload([foreign]))
            )
        food = self.composite()
        payload = self.draft_payload([food])
        payload["meal_items"][0]["ingredients"][0]["food_version_id"] = (
            self.food.current_version_id
        )
        with self.assertRaisesMessage(ValidationError, "matching ingredients"):
            self.execute(self.request("meal.draft_create", payload=payload))
        self.assertFalse(MealEntry.objects.exists())
        self.assertFalse(Execution.objects.exists())

    def test_changed_meal_ingredient_cancels_approved_update(self):
        payload = self.meal_payload()
        payload["meal_items"][0]["food_item_id"] = self.composite().pk
        result = self.execute(self.request(payload=payload))
        meal = MealEntry.objects.get(pk=result["result"]["data"]["id"])
        snapshot = queries.snapshot(
            "meal.update", meal, meal.owner, {}, [], details=True
        )
        self.assertEqual(
            snapshot["ingredients"][0]["food_version_evidence_id"],
            meal.meal_items.get()
            .ingredients.order_by("pk")
            .first()
            .food_version_evidence_id,
        )
        self.assertNotIn("ingredient_id", snapshot["ingredients"][0])
        request = self.request("meal.update", meal.pk, {"title": "Approved title"})
        arguments = self.prepare_approved(request)
        meal.meal_items.get().ingredients.filter(position=0).update(servings=2)
        self.assertEqual(
            services.confirm_change(self.raw, *arguments)["status"], "cancelled"
        )
        meal.refresh_from_db()
        self.assertEqual(meal.title, "Lunch")
