"""Recipe portions, parent verification and regional publication evidence."""

from copy import deepcopy
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.foods.models import FoodItem, FoodItemVersion

from ..services import (
    _catalog_food,
    _public_estimate_items,
    accept_reviewed_proposal,
    apply_proposal_follow_up,
    start_proposal,
)
from .helpers import estimate as researched_estimate
from .helpers import pizza as researched_pizza
from .helpers import public_food


class RecipeEvidenceIntegrationTests(TestCase):
    """Recipe instance edits retain exact-source nutrition evidence boundaries."""

    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_user(
            username="recipe-evidence-owner", email="recipe-evidence@example.com"
        )

    def verified_recipe(self, *, fraction="1"):
        item = _public_estimate_items(
            researched_estimate(researched_pizza(ingredients=True))
        )[0]
        self.assertEqual(
            item["nutrient_provenance"]["status"], "source_backed_ai_ingredients"
        )
        self.assertEqual(Decimal(item["nutrients"]["calories"]), Decimal("710"))
        self.assertEqual(
            Decimal(item["ingredients"][0]["nutrients"]["calories"]), Decimal("400")
        )
        self.assertTrue(item["sources"][0]["is_official"])
        self.assertTrue(item["sources"][0]["retrieved_facts"]["retrieved"])
        item["servings"] = fraction
        addon = public_food(name="Yogurt side")
        proposal = start_proposal(
            owner=self.owner,
            entry_date=date(2026, 11, 11),
            title="Pizza and yogurt",
            original_description="A prepared recipe with separately consumed yogurt",
            meal_items=[item, _catalog_food(addon.current_version, key="side")],
        )
        return proposal

    def test_fraction_preserves_verified_parent_values_over_inferred_ingredient_sum(
        self,
    ):
        proposal = self.verified_recipe()
        original = deepcopy(proposal.meal_items[0])
        version_id = original["food_version_id"]
        outcome = apply_proposal_follow_up(
            proposal=proposal,
            owner=self.owner,
            change_request="I ate 75% of that recipe but all of the separate yogurt",
            meal_items=deepcopy(proposal.meal_items),
            result={
                "fraction_updates": [
                    {
                        "key": original["key"],
                        "fraction": "0.75",
                        "excluded_keys": ["side"],
                    }
                ]
            },
        )
        self.assertTrue(outcome["applied"])
        proposal.refresh_from_db()
        item = proposal.meal_items[0]
        self.assertEqual(item["ingredients"], original["ingredients"])
        self.assertEqual(item["nutrient_provenance"], original["nutrient_provenance"])
        self.assertEqual(Decimal(item["nutrients"]["calories"]), Decimal("710"))
        self.assertEqual(Decimal(item["servings"]), Decimal("0.75"))
        self.assertEqual(Decimal(proposal.meal_items[1]["servings"]), Decimal("1"))
        meal = accept_reviewed_proposal(self.owner, proposal)
        saved = meal.meal_items.get(position=0)
        self.assertEqual(saved.food_version_id, version_id)
        self.assertEqual(saved.calories, Decimal("532.5"))
        self.assertEqual(
            sum(row.calories for row in meal.meal_items.all()), Decimal("632.5")
        )
        self.assertEqual(
            Decimal(saved.ingredient_snapshot[0]["servings"]), Decimal("1")
        )
        version = FoodItemVersion.objects.get(pk=version_id)
        self.assertEqual(version.calories, Decimal("710"))
        self.assertTrue(version.preferred_evidence.sources.get().is_official)
        self.assertEqual(FoodItem.objects.filter(visibility="private").count(), 0)

    def test_reparenting_invalidates_parent_verification_and_rolls_up_recipe_once(self):
        proposal = self.verified_recipe(fraction="0.75")
        original = deepcopy(proposal.meal_items[0])
        version_id = original["food_version_id"]
        outcome = apply_proposal_follow_up(
            proposal=proposal,
            owner=self.owner,
            change_request="Put the yogurt inside the recipe instead of keeping it separate",
            meal_items=deepcopy(proposal.meal_items),
            result={"reparentings": [{"key": "side", "parent_key": original["key"]}]},
        )
        self.assertTrue(outcome["applied"])
        proposal.refresh_from_db()
        self.assertEqual(len(proposal.meal_items), 1)
        changed = proposal.meal_items[0]
        self.assertEqual(len(changed["ingredients"]), 2)
        self.assertEqual(Decimal(changed["servings"]), Decimal("0.75"))
        self.assertEqual(Decimal(changed["nutrients"]["calories"]), Decimal("500"))
        self.assertEqual(changed["holistic_provenance"], "user_modified_estimate")
        self.assertEqual(
            changed["nutrient_provenance"]["status"], "user_modified_estimate"
        )
        self.assertEqual(changed["nutrient_provenance"]["nutrients"], {})
        self.assertEqual(changed["sources"], original["sources"])
        meal = accept_reviewed_proposal(self.owner, proposal)
        self.assertEqual(meal.meal_items.get().calories, Decimal("375"))
        original_version = FoodItemVersion.objects.get(pk=version_id)
        self.assertEqual(original_version.calories, Decimal("710"))
        self.assertEqual(original_version.ingredients.count(), 1)
        stored = original_version.preferred_evidence.nutrient_provenance
        self.assertTrue(stored["inferred_ingredients"])
        self.assertEqual(stored["combined_confidence"], 0.5)
        self.assertNotIn("confidence", stored)
        self.assertNotIn("status", stored)
        saved = meal.meal_items.get()
        self.assertEqual(saved.food_version_id, version_id)
        self.assertTrue(saved.is_user_modified)
        self.assertEqual(len(saved.ingredient_snapshot), 2)
        self.assertFalse(FoodItem.objects.filter(visibility="private").exists())

    def test_verified_publication_reuses_version_and_preserves_retrievals(self):
        raw = researched_pizza()
        raw["sources"] = []
        unverified = _public_estimate_items(researched_estimate(raw))[0]
        verified = _public_estimate_items(researched_estimate(researched_pizza()))[0]
        self.assertEqual(unverified["food_item_id"], verified["food_item_id"])
        self.assertEqual(unverified["food_version_id"], verified["food_version_id"])
        self.assertEqual(verified["holistic_provenance"], "internal_ai_estimate")
        self.assertEqual(verified["nutrient_provenance"]["status"], "official_verified")
        repeated = researched_pizza()
        repeated["confidence_score"] = "0.7"
        repeated["sources"][0]["retrieved_facts"]["retrieval_response_id"] = (
            "another-retrieval"
        )
        reused = _public_estimate_items(researched_estimate(repeated))[0]
        self.assertEqual(reused["food_version_id"], verified["food_version_id"])
        canonical = FoodItem.objects.get(pk=verified["food_item_id"])
        self.assertEqual(canonical.versions.count(), 1)
        self.assertEqual(canonical.current_version.evidence_records.count(), 3)
        self.assertEqual(canonical.current_version_id, verified["food_version_id"])
        version = FoodItemVersion.objects.get(pk=verified["food_version_id"])
        self.assertTrue(version.preferred_evidence.sources.get().is_official)
        self.assertTrue(
            version.preferred_evidence.sources.get().retrieved_facts["retrieved"]
        )

    def test_same_coverage_keeps_exact_response_and_retrieval_through_acceptance(self):
        first = _public_estimate_items(researched_estimate(researched_pizza()))[0]
        raw = researched_pizza()
        raw["sources"][0]["retrieved_facts"]["retrieval_response_id"] = "new-retrieval"
        estimate = researched_estimate(raw)
        estimate["estimation_response_id"] = "new-response"
        later = _public_estimate_items(estimate)[0]
        self.assertEqual(first["food_version_id"], later["food_version_id"])
        self.assertNotEqual(
            first["nutrient_provenance"]["food_version_evidence_id"],
            later["nutrient_provenance"]["food_version_evidence_id"],
        )
        proposal = start_proposal(
            owner=self.owner,
            entry_date=date(2026, 11, 11),
            title="Pizza",
            original_description="Second estimate",
            meal_items=[later],
        )
        saved = accept_reviewed_proposal(self.owner, proposal).meal_items.get()
        self.assertEqual(
            saved.food_version_evidence.estimation_response_id, "new-response"
        )
        self.assertEqual(
            saved.food_version_evidence.sources.get().retrieved_facts[
                "retrieval_response_id"
            ],
            "new-retrieval",
        )

    def test_region_remains_part_of_evidence_only(self):
        verified = _public_estimate_items(researched_estimate(researched_pizza()))[0]
        self.assertEqual(verified["nutrient_provenance"]["region"], "US")
        self.assertEqual(verified["holistic_provenance"], "internal_ai_estimate")
        self.assertEqual(verified["nutrient_provenance"]["status"], "official_verified")
        raw = researched_pizza()
        raw["region"] = "GB"
        other = _public_estimate_items(researched_estimate(raw))[0]
        self.assertEqual(verified["food_item_id"], other["food_item_id"])
        self.assertEqual(verified["food_version_id"], other["food_version_id"])
        self.assertEqual(other["nutrient_provenance"]["region"], "GB")
        self.assertEqual(other["holistic_provenance"], "internal_ai_estimate")
        self.assertEqual(other["nutrient_provenance"]["status"], "internal_ai_estimate")
        proposal = start_proposal(
            owner=self.owner,
            entry_date=date(2026, 11, 11),
            title="Regional pizza",
            original_description="Regional estimate",
            meal_items=[other],
        )
        meal = accept_reviewed_proposal(self.owner, proposal)
        saved = meal.meal_items.get().food_version_evidence
        self.assertEqual(saved.nutrient_provenance["region"], "GB")
        self.assertNotEqual(saved.holistic_provenance, "official")
        self.assertEqual(
            saved.food_version.preferred_evidence.nutrient_provenance["region"], "US"
        )

    def test_stronger_later_evidence_does_not_relabel_a_logged_meal_or_saved_draft(
        self,
    ):
        from apps.meals.serializers import MealItemSerializer

        raw = researched_pizza()
        raw["sources"] = []
        original = _public_estimate_items(researched_estimate(raw))[0]

        def draft():
            return start_proposal(
                owner=self.owner,
                entry_date=date(2026, 11, 12),
                title="Pizza",
                original_description="Synthetic pizza",
                meal_items=[original],
            )

        before = accept_reviewed_proposal(self.owner, draft()).meal_items.get()
        saved_data = MealItemSerializer(before).data
        waiting = draft()
        verified = _public_estimate_items(researched_estimate(researched_pizza()))[0]
        self.assertEqual(verified["food_version_id"], before.food_version_id)
        self.assertEqual(verified["holistic_provenance"], "internal_ai_estimate")
        self.assertEqual(verified["nutrient_provenance"]["status"], "official_verified")
        before.refresh_from_db()
        self.assertEqual(MealItemSerializer(before).data, saved_data)
        self.assertEqual(
            before.food_version_evidence.holistic_provenance, "internal_ai_estimate"
        )
        self.assertEqual(
            before.food_version.preferred_evidence.holistic_provenance,
            "internal_ai_estimate",
        )
        self.assertNotEqual(
            before.food_version_evidence_id, before.food_version.preferred_evidence.pk
        )
        accepted = accept_reviewed_proposal(self.owner, waiting).meal_items.get()
        self.assertEqual(
            accepted.food_version_evidence_id, before.food_version_evidence_id
        )
        self.assertEqual(accepted.calories, before.calories)
