"""Owner-scoped proposal review, acceptance, revisions and immutable snapshots."""

from copy import deepcopy
from datetime import date
from decimal import Decimal
from unittest.mock import Mock, patch

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.foods.models import FoodItem, FoodVersionEvidence
from apps.meals.models import MealEntry

from ..models import MealProposal, MealProposalRevision
from ..provider import EstimationProviderError
from ..services import accept_reviewed_proposal, start_proposal
from .helpers import ProposalFixtures, ai_estimate, public_food, simple_ai_estimate


class ProposalReviewTests(ProposalFixtures, TestCase):
    def test_retired_inputs_fail_before_estimation_review_or_acceptance(self):
        public_food(name="Apple")
        url = "/api/meal-proposals/"
        fields = {"entry_date": "2026-08-16", "original_description": "Apple"}
        with patch("apps.estimates.services.get_estimation_provider") as provider:
            for extra in (
                {"description": "Apple"},
                {"items": []},
                {"generator": "openai"},
                {"provider_name": "Other"},
            ):
                self.assertEqual(
                    self.client.post(
                        url, {**fields, **extra}, format="json"
                    ).status_code,
                    400,
                )
            created = self.client.post(url, fields, format="json")
            self.assertEqual(created.status_code, 201, created.data)
            detail = f"{url}{created.data['id']}/"
            item = created.data["meal_items"][0]
            for extra in (
                {"components": []},
                {"selected_portion_key": "base"},
                {"evidence": {}},
                {"provenance": "official"},
                {"holistic_provenance": "ai_estimate"},
                {"holistic_provenance": "community_estimate"},
                {"source_kind": "ai_estimate"},
                {"nutrient_provenance": {"status": "ai_estimate"}},
                {
                    "nutrient_provenance": {
                        "nutrients": {"calories": {"status": "community_estimate"}}
                    }
                },
                {"nutrient_provenance": {"observation_id": 1}},
                {"sources": [{**item["sources"][0], "provider": "Retired"}]},
            ):
                response = self.client.patch(
                    detail, {"meal_items": [{**item, **extra}]}, format="json"
                )
                self.assertEqual(response.status_code, 400, response.data)
            for action, old in (("follow-up", "follow_up"), ("accept", "items")):
                result = self.client.post(
                    f"{detail}{action}/", {old: "ignored"}, format="json"
                )
                self.assertEqual(result.status_code, 400, result.data)
            provider.assert_not_called()
        self.assertEqual(MealProposalRevision.objects.count(), 1)
        self.assertFalse(MealEntry.objects.exists())

    def test_accept_snack_uses_reviewed_note_and_checks_for_changes_before_linking(
        self,
    ):
        public_food(name="Apple")
        timestamp = None
        for index in range(2):
            created = self.client.post(
                "/api/meal-proposals/",
                {"entry_date": "2026-08-16", "original_description": "Apple"},
                format="json",
            )
            detail = f"/api/meal-proposals/{created.data['id']}/"
            note = "x" * 2000 if index == 0 else "After lunch"
            self.client.patch(
                detail, {"category": "snack", "notes": note}, format="json"
            )
            url = f"{detail}accept/"
            if index:
                rejected = self.client.post(
                    url, {"expected_snacks_updated_at": None}, format="json"
                )
                self.assertEqual(rejected.status_code, 409)
                self.assertEqual(MealEntry.objects.get().meal_items.count(), 1)
            accepted = self.client.post(
                url, {"expected_snacks_updated_at": timestamp}, format="json"
            )
            self.assertEqual(accepted.status_code, 201, accepted.data)
            self.assertEqual(accepted.data["notes"], note)
            timestamp = accepted.data["updated_at"]
        self.assertEqual(MealEntry.objects.get().meal_items.count(), 2)

    def test_two_accepted_snack_estimates_share_one_entry_and_keep_both_histories(self):
        public_food(name="Apple")
        for _ in range(2):
            created = self.client.post(
                "/api/meal-proposals/",
                {"entry_date": "2026-08-16", "original_description": "Apple"},
                format="json",
            )
            detail = f"/api/meal-proposals/{created.data['id']}/"
            reviewed = self.client.patch(detail, {"category": "snack"}, format="json")
            self.assertEqual(reviewed.status_code, 200, reviewed.data)
            accepted = self.client.post(f"{detail}accept/")
            self.assertEqual(accepted.status_code, 201, accepted.data)
        entry = MealEntry.objects.get(owner=self.user)
        self.assertEqual(entry.meal_items.count(), 2)
        self.assertEqual(entry.accepted_proposals.count(), 2)
        self.assertIsNone(accepted.data["estimate_source"])
        self.assertIsNone(accepted.data["confidence_score"])
        self.assertEqual(self.client.post(f"{detail}accept/").status_code, 400)
        self.assertEqual(entry.meal_items.count(), 2)

    def test_catalog_proposal_keys_include_the_full_ingredient_path(self):
        leaf = public_food(name="Shared garnish")
        reused = public_food(
            name="Reused filling",
            ingredients=[{"food_item": leaf, "servings": Decimal("1"), "position": 0}],
        )
        left = public_food(
            name="Left layer",
            ingredients=[
                {"food_item": reused, "servings": Decimal("1"), "position": 0}
            ],
        )
        right = public_food(
            name="Right layer",
            ingredients=[
                {"food_item": reused, "servings": Decimal("1"), "position": 0}
            ],
        )
        public_food(
            name="Layered plate",
            ingredients=[
                {"food_item": left, "servings": Decimal("1"), "position": 0},
                {"food_item": right, "servings": Decimal("1"), "position": 1},
            ],
        )

        created = self.client.post(
            "/api/meal-proposals/",
            {"original_description": "Layered plate", "entry_date": "2026-08-16"},
            format="json",
        )

        self.assertEqual(created.status_code, 201)

        def collect_keys(items):
            return [
                key
                for item in items
                for key in [item["key"], *collect_keys(item.get("ingredients", []))]
            ]

        keys = collect_keys(created.data["meal_items"])
        self.assertEqual(len(keys), len(set(keys)))
        updated = self.client.patch(
            f"/api/meal-proposals/{created.data['id']}/",
            {"meal_items": created.data["meal_items"]},
            format="json",
        )
        self.assertEqual(updated.status_code, 200)

    def test_ai_proposal_can_be_edited_and_accepted_as_private_snapshot(self):
        provider = Mock()
        provider.estimate.return_value = ai_estimate()
        provider.estimate.return_value["meal_items"][0]["sources"][0][
            "retrieved_facts"
        ] = {
            "retrieved": True,
            "nutrients": {"calories": "400"},
        }
        with patch(
            "apps.estimates.services.get_estimation_provider", return_value=provider
        ):
            created = self.client.post(
                "/api/meal-proposals/",
                {
                    "original_description": "A restaurant burger without cheese",
                    "entry_date": "2026-08-16",
                },
                format="json",
            )

        self.assertEqual(created.status_code, 201)
        self.assertEqual(
            created.data["original_description"], "A restaurant burger without cheese"
        )
        self.assertNotIn("description", created.data)
        self.assertEqual(created.data["category"], "meal")
        proposal_id = created.data["id"]
        rejected = self.client.patch(
            f"/api/meal-proposals/{proposal_id}/",
            {"category": "dessert"},
            format="json",
        )
        self.assertEqual(rejected.status_code, 400)
        item = created.data["meal_items"][0]
        shared_parent = FoodItem.objects.get(pk=item["food_item_id"])
        shared_child = FoodItem.objects.get(pk=item["ingredients"][0]["food_item_id"])
        self.assertEqual(shared_parent.visibility, FoodItem.Visibility.PUBLIC)
        self.assertEqual(shared_child.visibility, FoodItem.Visibility.PUBLIC)
        self.assertEqual(
            shared_parent.current_version.ingredients.get().ingredient_id,
            shared_child.current_version_id,
        )
        self.assertEqual(created.data["meal_items"][0]["nutrients"]["calories"], "400")
        item["ingredients"][0]["servings"] = "1"
        item["source_kind"] = "official_verified"
        item["holistic_provenance"] = "official"
        item["nutrients"]["calories"] = "1"
        updated = self.client.patch(
            f"/api/meal-proposals/{proposal_id}/",
            {
                "title": "Cheese-free burger",
                "category": "snack",
                "notes": "Extra crispy, please.",
                "entry_date": "2026-08-17",
                "meal_items": [item],
            },
            format="json",
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(str(updated.data["entry_date"]), "2026-08-17")
        self.assertEqual(updated.data["title"], "Cheese-free burger")
        self.assertEqual(
            [revision["category"] for revision in updated.data["revisions"]],
            ["meal", "snack"],
        )
        self.assertEqual(
            [revision["title"] for revision in updated.data["revisions"]],
            [created.data["title"], "Cheese-free burger"],
        )
        self.assertEqual(updated.data["notes"], "Extra crispy, please.")
        self.assertEqual(updated.data["meal_items"][0]["nutrients"]["calories"], "200")
        self.assertEqual(
            updated.data["meal_items"][0]["source_kind"], "user_modified_estimate"
        )
        self.assertEqual(
            updated.data["meal_items"][0]["holistic_provenance"],
            "user_modified_estimate",
        )

        accepted = self.client.post(f"/api/meal-proposals/{proposal_id}/accept/")

        self.assertEqual(accepted.status_code, 201)
        proposal = MealProposal.objects.get(pk=proposal_id)
        self.assertEqual(accepted.data["confidence_score"], "0.800")
        self.assertEqual(
            accepted.data["estimate_source"],
            {"estimation_method": "ai", "estimation_provider": "OpenAI"},
        )
        self.assertEqual(proposal.estimation_method, MealProposal.EstimationMethod.AI)
        self.assertEqual(proposal.estimation_provider, "OpenAI")
        self.assertEqual(proposal.estimation_model, "gpt-test")
        self.assertEqual(proposal.estimation_response_id, "resp_test")
        self.assertEqual(proposal.status, MealProposal.Status.ACCEPTED)
        meal = MealEntry.objects.get(pk=accepted.data["id"])
        self.assertEqual(meal.owner, self.user)
        self.assertEqual(str(meal.entry_date), "2026-08-17")
        self.assertEqual(meal.title, "Cheese-free burger")
        self.assertEqual(accepted.data["category"], "snack")
        self.assertEqual(proposal.current_revision.category, "snack")
        self.assertEqual(accepted.data["title"], meal.title)
        self.assertEqual(proposal.title, meal.title)
        self.assertEqual(
            list(proposal.revisions.values_list("revision_type", "title")),
            [
                ("generated", created.data["title"]),
                ("user_reviewed", meal.title),
                ("accepted", meal.title),
            ],
        )
        self.assertEqual(
            meal.notes,
            "Extra crispy, please.\n\n"
            "Estimated from: A restaurant burger without cheese",
        )
        saved_item = meal.meal_items.get()
        self.assertEqual(saved_item.calories, Decimal("200"))
        self.assertEqual(saved_item.ingredient_snapshot[0]["name"], "Burger patty")
        self.assertEqual(saved_item.ingredient_snapshot[0]["servings"], "1.0000")
        self.assertEqual(saved_item.food_version_id, shared_parent.current_version_id)
        self.assertTrue(saved_item.is_user_modified)
        self.assertEqual(
            accepted.data["meal_items"][0]["holistic_provenance"],
            FoodVersionEvidence.Provenance.USER_MODIFIED_ESTIMATE,
        )
        self.assertIsNone(accepted.data["meal_items"][0]["confidence_score"])
        self.assertEqual(
            accepted.data["meal_items"][0]["nutrient_provenance"]["nutrients"], {}
        )
        self.assertFalse(FoodItem.objects.filter(visibility="private").exists())
        self.assertEqual(
            saved_item.food_version_evidence.sources.get().url,
            "https://example.com/nutrition",
        )

        second_accept = self.client.post(f"/api/meal-proposals/{proposal_id}/accept/")
        self.assertEqual(second_accept.status_code, 400)
        edit_after_accept = self.client.patch(
            f"/api/meal-proposals/{proposal_id}/",
            {"title": "Changed"},
            format="json",
        )
        self.assertEqual(edit_after_accept.status_code, 400)

    def test_ai_proposal_rounds_provider_values_to_storage_precision(self):
        estimate = ai_estimate()
        item = estimate["meal_items"][0]
        ingredient = item["ingredients"][0]
        item["servings"] = "1.23456"
        item["serving_quantity"] = "1.23456"
        item["confidence_score"] = "0.87654"
        ingredient["servings"] = "1.23456"
        ingredient["serving_quantity"] = "0.33333"
        ingredient["confidence_score"] = "0.65432"
        ingredient["nutrients"]["calories"] = "200.123456"
        provider = Mock()
        provider.estimate.return_value = estimate

        with patch(
            "apps.estimates.services.get_estimation_provider", return_value=provider
        ):
            created = self.client.post(
                "/api/meal-proposals/",
                {
                    "original_description": "A precisely estimated restaurant burger",
                    "entry_date": "2026-08-16",
                },
                format="json",
            )

        self.assertEqual(created.status_code, 201)
        accepted = self.client.post(f"/api/meal-proposals/{created.data['id']}/accept/")

        self.assertEqual(accepted.status_code, 201)
        saved_item = MealEntry.objects.get(pk=accepted.data["id"]).meal_items.get()
        self.assertEqual(saved_item.servings, Decimal("1.2346"))
        self.assertEqual(saved_item.food_version.serving_quantity, Decimal("1.235"))
        self.assertEqual(
            saved_item.food_version_evidence.confidence_score, Decimal("0.877")
        )
        saved_ingredient = saved_item.food_version.ingredients.get()
        self.assertEqual(saved_ingredient.servings, Decimal("1.2346"))
        self.assertEqual(saved_ingredient.ingredient.serving_quantity, Decimal("0.333"))
        self.assertEqual(
            saved_ingredient.ingredient.preferred_evidence.confidence_score,
            Decimal("0.654"),
        )
        self.assertEqual(saved_ingredient.ingredient.calories, Decimal("200.1235"))

    def test_ai_proposal_accepts_reviewed_ingredient_nutrients(self):
        provider = Mock()
        provider.estimate.return_value = ai_estimate()
        with patch(
            "apps.estimates.services.get_estimation_provider", return_value=provider
        ):
            created = self.client.post(
                "/api/meal-proposals/",
                {
                    "original_description": "A restaurant burger with adjusted nutrition",
                    "entry_date": "2026-08-16",
                },
                format="json",
            )

        item = created.data["meal_items"][0]
        item["ingredients"][0]["nutrients"]["calories"] = "175"
        item["ingredients"][0]["nutrients"]["protein"] = "10"
        updated = self.client.patch(
            f"/api/meal-proposals/{created.data['id']}/",
            {"meal_items": [item]},
            format="json",
        )

        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["meal_items"][0]["nutrients"]["calories"], "350")
        self.assertEqual(updated.data["meal_items"][0]["nutrients"]["protein"], "20")
        accepted = self.client.post(f"/api/meal-proposals/{created.data['id']}/accept/")
        self.assertEqual(accepted.status_code, 201)
        saved_item = MealEntry.objects.get(pk=accepted.data["id"]).meal_items.get()
        self.assertEqual(saved_item.calories, Decimal("350"))
        ingredient = saved_item.ingredient_snapshot[0]
        values = {row["key"]: Decimal(row["amount"]) for row in ingredient["nutrients"]}
        self.assertEqual(values["calories"], Decimal("175"))
        self.assertEqual(values["protein"], Decimal("10"))
        self.assertEqual(ingredient["holistic_provenance"], "user_modified_estimate")
        self.assertIsNone(ingredient["confidence_score"])
        catalog = saved_item.food_version.ingredients.get().ingredient
        self.assertEqual(catalog.calories, Decimal("200"))
        self.assertEqual(catalog.pk, ingredient["food_version_id"])
        self.assertFalse(FoodItem.objects.filter(visibility="private").exists())

    def test_ai_proposal_rolls_up_known_nutrients_when_a_ingredient_is_unknown(self):
        estimate = ai_estimate()
        first_ingredient = estimate["meal_items"][0]["ingredients"][0]
        first_ingredient["nutrients"]["carbohydrates"] = None
        second_ingredient = deepcopy(first_ingredient)
        second_ingredient["key"] = "ai-0.1"
        second_ingredient["name"] = "Burger bun"
        second_ingredient["servings"] = "1"
        second_ingredient["nutrients"]["protein"] = None
        second_ingredient["nutrients"]["carbohydrates"] = "30"
        estimate["meal_items"][0]["ingredients"].append(second_ingredient)
        provider = Mock()
        provider.estimate.return_value = estimate

        with patch(
            "apps.estimates.services.get_estimation_provider", return_value=provider
        ):
            created = self.client.post(
                "/api/meal-proposals/",
                {
                    "original_description": "A burger with a bun",
                    "entry_date": "2026-08-16",
                },
                format="json",
            )

        self.assertEqual(created.status_code, 201)
        nutrients = created.data["meal_items"][0]["nutrients"]
        self.assertEqual(nutrients["protein"], "24")
        self.assertEqual(nutrients["carbohydrates"], "30")

    def test_proposal_keeps_the_original_food_version_after_a_catalog_merge(self):
        alias = public_food(name="Hash browns")
        proposal = self.client.post(
            "/api/meal-proposals/",
            {"original_description": alias.name, "entry_date": "2026-08-16"},
            format="json",
        )
        self.assertEqual(proposal.status_code, 201, proposal.data)
        original = alias.current_version
        self.assertEqual(proposal.data["meal_items"][0]["food_version_id"], original.pk)

        canonical = public_food(name="Hash brown")
        FoodItem.objects.filter(pk=alias.pk).update(
            merged_into=canonical, archived_at=timezone.now()
        )
        listing = self.client.get("/api/food-items/", {"search": "Hash brown"})
        self.assertEqual(listing.status_code, 200)
        self.assertEqual([item["id"] for item in listing.data], [canonical.pk])
        detail = self.client.get(f"/api/food-items/{alias.pk}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["merged_into"], canonical.pk)
        self.assertEqual(detail.data["current_version"]["id"], original.pk)

        accepted = self.client.post(
            f"/api/meal-proposals/{proposal.data['id']}/accept/"
        )
        self.assertEqual(accepted.status_code, 201, accepted.data)
        meal = self.client.get(f"/api/meal-entries/{accepted.data['id']}/")
        self.assertEqual(meal.status_code, 200)
        saved = meal.data["meal_items"][0]
        self.assertEqual(saved["food_version_id"], original.pk)
        self.assertEqual(
            saved["sources"][0]["url"], original.preferred_evidence.sources.get().url
        )

    def test_catalog_nutrient_adjustment_stays_on_meal(self):
        catalog_food = public_food(name="Protein bar")
        created = self.client.post(
            "/api/meal-proposals/",
            {"original_description": "Protein bar", "entry_date": "2026-08-16"},
            format="json",
        )
        item = created.data["meal_items"][0]
        item["nutrients"]["calories"] = "125"

        updated = self.client.patch(
            f"/api/meal-proposals/{created.data['id']}/",
            {"meal_items": [item]},
            format="json",
        )
        self.assertEqual(updated.status_code, 200)
        accepted = self.client.post(f"/api/meal-proposals/{created.data['id']}/accept/")

        self.assertEqual(accepted.status_code, 201)
        saved = MealEntry.objects.get(pk=accepted.data["id"]).meal_items.get()
        self.assertEqual(saved.food_version_id, catalog_food.current_version_id)
        self.assertTrue(saved.is_user_modified)
        self.assertEqual(saved.calories, Decimal("125"))
        catalog_food.refresh_from_db()
        self.assertEqual(catalog_food.current_version.calories, Decimal("100"))

    def test_multiple_servings_are_multiplied_exactly_once_when_accepted(self):
        estimate = simple_ai_estimate(name="Hash Browns", calories="140")
        item = estimate["meal_items"][0]
        item.update(
            {
                "servings": "5.5",
                "serving_label": "1 hash brown",
                "serving_weight_grams": "53",
                "nutrients": {
                    "calories": "140",
                    "protein": "1",
                    "carbohydrates": "18",
                    "fat": "8",
                    "fiber": "2",
                    "sugar": "0",
                    "sodium": "310",
                    "cholesterol": "0",
                },
            }
        )
        provider = Mock()
        provider.estimate.return_value = estimate
        with patch(
            "apps.estimates.services.get_estimation_provider", return_value=provider
        ):
            created = self.client.post(
                "/api/meal-proposals/",
                {
                    "original_description": "5.5 McDonald's hash browns",
                    "entry_date": "2026-08-16",
                },
                format="json",
            )

        accepted = self.client.post(f"/api/meal-proposals/{created.data['id']}/accept/")

        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["meal_items"][0]["nutrients"]["calories"], "140")
        self.assertEqual(accepted.status_code, 201)
        saved_item = MealEntry.objects.get(pk=accepted.data["id"]).meal_items.get()
        self.assertEqual(saved_item.servings, Decimal("5.5"))
        self.assertEqual(saved_item.calories, Decimal("770"))
        self.assertEqual(saved_item.carbohydrates, Decimal("99"))
        self.assertEqual(saved_item.fat, Decimal("44"))

    def test_proposal_revisions_preserve_generated_reviewed_and_accepted_values(self):
        provider = Mock()
        provider.estimate.return_value = simple_ai_estimate()
        with patch(
            "apps.estimates.services.get_estimation_provider", return_value=provider
        ):
            created = self.client.post(
                "/api/meal-proposals/",
                {"original_description": "A single apple", "entry_date": "2026-08-16"},
                format="json",
            )

        item = created.data["meal_items"][0]
        item["nutrients"]["calories"] = "250"
        reviewed = self.client.patch(
            f"/api/meal-proposals/{created.data['id']}/",
            {"meal_items": [item]},
            format="json",
        )
        accepted = self.client.post(f"/api/meal-proposals/{created.data['id']}/accept/")

        self.assertEqual(reviewed.status_code, 200)
        self.assertEqual(accepted.status_code, 201)
        revisions = list(
            MealProposalRevision.objects.filter(proposal_id=created.data["id"])
        )
        self.assertEqual(
            [revision.revision_type for revision in revisions],
            [
                MealProposalRevision.RevisionType.GENERATED,
                MealProposalRevision.RevisionType.USER_REVIEWED,
                MealProposalRevision.RevisionType.ACCEPTED,
            ],
        )
        self.assertEqual(revisions[0].meal_items[0]["nutrients"]["calories"], "95")
        self.assertEqual(revisions[1].meal_items[0]["nutrients"]["calories"], "250")
        self.assertEqual(revisions[2].proposal.current_revision_id, revisions[2].pk)
        self.assertIsNone(revisions[0].created_by_id)
        self.assertEqual(revisions[1].created_by_id, self.user.pk)
        self.assertEqual(revisions[2].created_by_id, self.user.pk)
        self.assertEqual(revisions[2].proposal.meal_items, revisions[2].meal_items)
        self.assertNotIn("parent_revision_id", reviewed.data["revisions"][1])
        other = start_proposal(
            owner=self.user,
            title="Separate draft",
            entry_date=date(2026, 8, 17),
            meal_items=[],
            estimation_method="catalog",
        )
        other.current_revision = revisions[2]
        with self.assertRaisesMessage(
            ValidationError, "Choose a revision of this proposal"
        ):
            other.clean()
        saved = MealEntry.objects.get(pk=accepted.data["id"]).meal_items.get()
        self.assertTrue(saved.is_user_modified)
        self.assertEqual(
            saved.food_version_id, revisions[0].meal_items[0]["food_version_id"]
        )
        self.assertEqual(saved.calories, Decimal("250"))
        self.assertEqual(saved.food_version.calories, Decimal("95"))

        # Removing a diary entry must never make an accepted proposal editable.
        proposal = revisions[2].proposal
        accepted_at = proposal.accepted_at
        self.assertIsNotNone(accepted_at)
        proposal.meal_entry.delete()
        proposal.refresh_from_db()
        self.assertIsNone(proposal.meal_entry_id)
        self.assertEqual(proposal.accepted_at, accepted_at)
        self.assertEqual(proposal.status, MealProposal.Status.ACCEPTED)
        self.assertEqual(
            self.client.post(f"/api/meal-proposals/{proposal.pk}/accept/").status_code,
            400,
        )
        self.assertEqual(proposal.revisions.count(), 3)

    def test_edited_draft_can_be_deleted_without_removing_public_base(self):
        provider = Mock()
        provider.estimate.return_value = simple_ai_estimate()
        with patch(
            "apps.estimates.services.get_estimation_provider", return_value=provider
        ):
            created = self.client.post(
                "/api/meal-proposals/",
                {"original_description": "A single apple", "entry_date": "2026-08-16"},
                format="json",
            )

        item = created.data["meal_items"][0]
        item["nutrients"]["calories"] = "100"
        reviewed = self.client.patch(
            f"/api/meal-proposals/{created.data['id']}/",
            {"meal_items": [item]},
            format="json",
        )
        deleted = self.client.delete(f"/api/meal-proposals/{created.data['id']}/")

        self.assertEqual(reviewed.status_code, 200)
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(MealProposal.objects.filter(pk=created.data["id"]).exists())
        self.assertFalse(
            MealProposalRevision.objects.filter(proposal_id=created.data["id"]).exists()
        )
        self.assertTrue(
            FoodItem.objects.filter(
                name="Apple", visibility=FoodItem.Visibility.PUBLIC
            ).exists()
        )

    def test_proposals_are_owner_scoped(self):
        start_proposal(
            owner=self.other_user,
            original_description="Private meal",
            entry_date=date(2026, 8, 16),
            title="Private meal",
            estimation_method=MealProposal.EstimationMethod.CATALOG,
            meal_items=[],
        )
        response = self.client.get("/api/meal-proposals/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_acceptance_rechecks_the_owner_of_a_loaded_proposal(self):
        proposal = start_proposal(
            meal_items=[],
            owner=self.user,
            original_description="Toast",
            title="Toast",
            estimation_method=MealProposal.EstimationMethod.CATALOG,
            entry_date=date(2026, 8, 16),
        )
        MealProposal.objects.filter(pk=proposal.pk).update(owner=self.other_user)

        with self.assertRaises(PermissionDenied):
            accept_reviewed_proposal(self.user, proposal)

        proposal.refresh_from_db()
        self.assertEqual(proposal.status, MealProposal.Status.DRAFT)
        self.assertFalse(MealEntry.objects.exists())

    def test_proposal_edits_reject_non_finite_numbers(self):
        provider = Mock()
        provider.estimate.return_value = ai_estimate()
        with patch(
            "apps.estimates.services.get_estimation_provider", return_value=provider
        ):
            created = self.client.post(
                "/api/meal-proposals/",
                {
                    "original_description": "A burger with invalid numeric edits",
                    "entry_date": "2026-08-16",
                },
                format="json",
            )

        invalid_edits = (
            ("servings", "NaN"),
            ("nutrient", "Infinity"),
            ("confidence", "-Infinity"),
        )
        for field, value in invalid_edits:
            with self.subTest(field=field, value=value):
                item = deepcopy(created.data["meal_items"][0])
                if field == "servings":
                    item["servings"] = value
                elif field == "nutrient":
                    item["nutrients"]["calories"] = value
                else:
                    item["confidence_score"] = value

                response = self.client.patch(
                    f"/api/meal-proposals/{created.data['id']}/",
                    {"meal_items": [item]},
                    format="json",
                )

                self.assertEqual(response.status_code, 400)
                self.assertIn("finite number", str(response.data))

        proposal = MealProposal.objects.get(pk=created.data["id"])
        self.assertEqual(proposal.status, MealProposal.Status.DRAFT)
        self.assertFalse(MealEntry.objects.exists())

    def test_proposal_edits_cannot_inject_untrusted_portion_options(self):
        provider = Mock()
        provider.estimate.return_value = ai_estimate()
        with patch(
            "apps.estimates.services.get_estimation_provider", return_value=provider
        ):
            created = self.client.post(
                "/api/meal-proposals/",
                {
                    "original_description": "A burger with portion choices",
                    "entry_date": "2026-08-16",
                },
                format="json",
            )

        item = deepcopy(created.data["meal_items"][0])
        item["portion_options"].append(
            {
                "key": "triple",
                "label": "Untrusted triple portion",
                "unit_label": "triple",
                "serving_multiplier": "3",
            }
        )
        item["portion_key"] = "triple"

        response = self.client.patch(
            f"/api/meal-proposals/{created.data['id']}/",
            {"meal_items": [item]},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("could not be validated", str(response.data))

    def test_provider_failure_returns_safe_service_unavailable(self):
        provider = Mock()
        provider.estimate.side_effect = EstimationProviderError("Provider unavailable.")
        with patch(
            "apps.estimates.services.get_estimation_provider", return_value=provider
        ):
            response = self.client.post(
                "/api/meal-proposals/",
                {"original_description": "Unknown meal", "entry_date": "2026-08-16"},
                format="json",
            )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.data["detail"],
            "The meal estimation service is temporarily unavailable. "
            "Try again or log the meal manually.",
        )
        self.assertFalse(MealProposal.objects.exists())
