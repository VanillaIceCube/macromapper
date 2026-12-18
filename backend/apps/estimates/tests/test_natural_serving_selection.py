"""Natural portion selection, nutrition scaling and persisted display choices."""

from copy import deepcopy
from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.foods.models import FoodItem

from ..provider import EstimatedFood, _serialize_food
from ..services import (
    _catalog_food,
    accept_reviewed_proposal,
    apply_proposal_follow_up,
    secure_review_items,
    start_proposal,
)
from .natural_serving_fixtures import NaturalServingFixtures


class NaturalServingSelectionTests(NaturalServingFixtures, TestCase):
    def test_natural_size_changes_recalculate_once_and_reload_selected_count(self):
        proposal = start_proposal(
            owner=self.user,
            entry_date=date(2026, 11, 11),
            title="Apples",
            original_description="Two small red apples",
            meal_items=[
                _catalog_food(self.apple.current_version, servings="2", key="apple")
            ],
        )
        for key, multiplier in (("medium", "1.2"), ("large", "1.5")):
            proposal.refresh_from_db()
            result = apply_proposal_follow_up(
                proposal=proposal,
                owner=self.user,
                follow_up=f"Make them {key}",
                items=proposal.meal_items,
                result={
                    "portion_updates": [{"key": "apple", "portion_key": f"size:{key}"}]
                },
            )
            proposal = result["proposal"]
            self.assertEqual(
                Decimal(proposal.meal_items[0]["servings"]),
                Decimal("2") * Decimal(multiplier),
            )
            self.assertEqual(proposal.meal_items[0]["food_item_id"], self.apple.pk)
        reviewed = secure_review_items(
            original_items=proposal.meal_items,
            owner=self.user,
            items=deepcopy(proposal.meal_items),
        )
        self.assertFalse(reviewed[0]["is_user_modified"])
        meal = accept_reviewed_proposal(self.user, proposal)
        self.assertEqual(meal.meal_items.get().calories, 240)
        self.assertEqual(FoodItem.objects.filter(visibility="private").count(), 0)
        client = APIClient()
        client.force_authenticate(self.user)
        response = client.get(f"/api/meals/{meal.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["items"][0]["selected_portion_key"], "size:large"
        )
        self.assertEqual(Decimal(response.data["items"][0]["servings"]), 3)

    def test_provider_separates_generic_size_and_preserves_branded_size_name(self):
        generic = EstimatedFood(
            name="Small red apple",
            servings=2,
            serving_unit="item",
            serving_label="1 small apple",
            serving_weight_grams=150,
            natural_servings=self.sizes,
            confidence_score=0.8,
            nutrients={"calories": 80},
        )
        item = _serialize_food(generic, key="apple")
        self.assertEqual(item["name"], "red apple")
        self.assertEqual(item["selected_portion_key"], "size:small")
        branded = generic.model_copy(
            update={
                "name": "Jumbo Apple Snack",
                "producer": "Example",
                "origin": "branded",
            }
        )
        self.assertEqual(
            _serialize_food(branded, key="sku")["name"], "Jumbo Apple Snack"
        )

    def test_custom_grams_to_natural_size_preserves_weight_and_nutrition(self):
        item = _catalog_food(self.apple.current_version, servings="2", key="apple")
        item["selected_portion_key"] = "g"
        proposal = start_proposal(
            owner=self.user,
            entry_date=date(2026, 11, 11),
            title="Apples",
            meal_items=[item],
        )
        result = apply_proposal_follow_up(
            proposal=proposal,
            owner=self.user,
            follow_up="Show large portions",
            items=proposal.meal_items,
            result={"portion_updates": [{"key": "apple", "portion_key": "size:large"}]},
        )
        self.assertEqual(Decimal(result["proposal"].meal_items[0]["servings"]), 2)

    def test_missing_natural_size_metadata_keeps_custom_weight_fallback(self):
        food = EstimatedFood(
            name="Carrot",
            serving_weight_grams=70,
            confidence_score=0.8,
            nutrients={"calories": 30},
        )
        item = _serialize_food(food, key="carrot")
        self.assertIn("g", {option["key"] for option in item["portion_options"]})
        self.assertFalse(
            any(option["key"].startswith("size:") for option in item["portion_options"])
        )

    def test_follow_up_large_apple_stays_separate_from_existing_small_apples(self):
        self.apple.current_version.refresh_from_db()
        small_apples = _catalog_food(
            self.apple.current_version, servings="2", key="small-apples"
        )
        proposal = start_proposal(
            owner=self.user,
            entry_date=date(2026, 11, 11),
            title="Apples",
            original_description="Two small red apples",
            meal_items=[small_apples],
        )
        original_small = deepcopy(small_apples)
        added_large = _serialize_food(
            EstimatedFood(
                name="Red apple",
                servings=1,
                serving_quantity=1,
                serving_unit="item",
                serving_label="1 large apple",
                serving_weight_grams=225,
                natural_servings=self.sizes,
                confidence_score=0.8,
                nutrients={"calories": 120},
            ),
            key="new-large-apple",
        )
        outcome = apply_proposal_follow_up(
            proposal=proposal,
            owner=self.user,
            follow_up="I also ate one large red apple separately",
            items=deepcopy(proposal.meal_items),
            result={"items_to_add": [added_large]},
        )
        self.assertTrue(outcome["applied"])
        proposal.refresh_from_db()
        self.assertEqual(len(proposal.meal_items), 2)
        self.assertEqual(proposal.meal_items[0], original_small)
        large = proposal.meal_items[1]
        self.assertEqual(large["food_item_id"], self.apple.pk)
        self.assertEqual(large["food_version_id"], self.apple.current_version_id)
        self.assertEqual(large["selected_portion_key"], "size:large")
        self.assertEqual(Decimal(large["servings"]), Decimal("1.5"))
        multiplier = next(
            Decimal(option["serving_multiplier"])
            for option in large["portion_options"]
            if option["key"] == "size:large"
        )
        self.assertEqual(Decimal(large["servings"]) / multiplier, Decimal("1"))
        self.assertEqual(
            Decimal(large["servings"]) * Decimal(large["serving_weight_grams"]),
            Decimal("225"),
        )
        meal = accept_reviewed_proposal(self.user, proposal)
        self.assertEqual(meal.meal_items.count(), 2)
        self.assertEqual(
            sum(item.calories for item in meal.meal_items.all()), Decimal("280")
        )
        self.assertEqual(meal.meal_items.get(position=0).calories, Decimal("160"))
        self.assertEqual(meal.meal_items.get(position=1).calories, Decimal("120"))
        self.assertEqual(meal.meal_items.get(position=1).portion_key, "size:large")
        self.assertEqual(self.apple.versions.count(), 1)
        self.assertEqual(FoodItem.objects.filter(visibility="private").count(), 0)

    def test_serialized_size_selection_survives_canonical_name_and_generic_label(self):
        self.apple.current_version.refresh_from_db()
        proposal = start_proposal(
            owner=self.user,
            entry_date=date(2026, 11, 11),
            title="Apples",
            original_description="Two small apples",
            meal_items=[
                _catalog_food(self.apple.current_version, servings="2", key="small")
            ],
        )
        addition = _serialize_food(
            EstimatedFood(
                name="Large red apple",
                serving_unit="item",
                serving_label="1 item",
                serving_weight_grams=225,
                natural_servings=self.sizes,
                servings=1,
                confidence_score=0.8,
                nutrients={"calories": 120},
            ),
            key="serialized-large",
        )
        self.assertEqual(addition["name"].casefold(), "red apple")
        self.assertEqual(addition["serving_label"], "1 item")
        self.assertEqual(addition["selected_portion_key"], "size:large")
        self.assertEqual(
            next(
                Decimal(option["serving_multiplier"])
                for option in addition["portion_options"]
                if option["key"] == "size:large"
            ),
            Decimal("1"),
        )
        outcome = apply_proposal_follow_up(
            proposal=proposal,
            owner=self.user,
            follow_up="I also ate one large apple separately",
            items=deepcopy(proposal.meal_items),
            result={"items_to_add": [addition]},
        )
        self.assertTrue(outcome["applied"])
        proposal.refresh_from_db()
        self.assertEqual(len(proposal.meal_items), 2)
        self.assertEqual(
            [item["food_item_id"] for item in proposal.meal_items],
            [self.apple.pk, self.apple.pk],
        )
        self.assertEqual(
            [item["food_version_id"] for item in proposal.meal_items],
            [self.apple.current_version_id, self.apple.current_version_id],
        )
        self.assertEqual(
            [item["selected_portion_key"] for item in proposal.meal_items],
            ["size:small", "size:large"],
        )
        self.assertEqual(
            [Decimal(item["servings"]) for item in proposal.meal_items],
            [Decimal("2"), Decimal("1.5")],
        )
        meal = accept_reviewed_proposal(self.user, proposal)
        self.assertEqual(
            sum(item.calories for item in meal.meal_items.all()), Decimal("280")
        )
        self.assertEqual(
            sum(
                item.servings * item.food_version.serving_weight_grams
                for item in meal.meal_items.all()
            ),
            Decimal("525"),
        )
        self.assertEqual(meal.meal_items.get(position=1).portion_key, "size:large")
        self.assertEqual(self.apple.versions.count(), 1)
        self.assertEqual(FoodItem.objects.filter(visibility="private").count(), 0)
