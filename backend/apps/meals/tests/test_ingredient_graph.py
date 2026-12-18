"""Bounded ingredient graph queries and resilient saved snapshots."""

from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.estimates.services import _catalog_food, _matches_catalog_tree
from apps.foods.models import (
    FoodIngredient,
    FoodItem,
    FoodItemVersion,
    FoodVersionEvidence,
)
from apps.foods.services import (
    build_ingredient_map,
    create_food_item,
)

from ..models import MealEntry, MealIngredient
from ..serializers import MealItemSerializer
from ..services import _effective_nutrients, diary_items, replace_meal_items
from .helpers import User, definition


class IngredientGraphTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(username="graph-owner")
        cls.root = cls.make_graph(width=3, prefix="saved")
        cls.meal = MealEntry.objects.create(
            owner=cls.owner, entry_date=date(2026, 10, 10), title="Nested meal"
        )
        replace_meal_items(
            meal_entry=cls.meal,
            item_inputs=[
                {"food_item": cls.root, "servings": Decimal("1"), "position": 0}
            ],
        )
        cls.saved_item = cls.meal.meal_items.select_related(
            "food_version_evidence__food_version"
        ).get()

    @classmethod
    def make_food(cls, name, ingredients):
        return create_food_item(
            name=name,
            visibility=FoodItem.Visibility.PUBLIC,
            origin=FoodItem.Origin.GENERIC,
            producer="",
            owner=None,
            definition={
                **definition(ingredients=ingredients),
                "holistic_provenance": FoodVersionEvidence.Provenance.OFFICIAL,
                "confidence_score": Decimal("0.990"),
                "sources": [
                    {
                        "title": name,
                        "publisher": "Example",
                        "url": "https://example.com",
                        "retrieved_facts": {
                            "retrieved": True,
                            "nutrients": {"calories": "100"},
                        },
                        "accessed_on": date(2026, 10, 10),
                    }
                ],
            },
            created_by=cls.owner,
        )

    @classmethod
    def make_graph(cls, *, width, prefix):
        branches = []
        for index in range(width):
            child = cls.make_food(f"{prefix} leaf {index}", [])
            for level in range(3):
                child = cls.make_food(
                    f"{prefix} branch {index} level {level}",
                    [{"food_item": child, "servings": Decimal("2"), "position": 0}],
                )
            branches.append(
                {"food_item": child, "servings": Decimal("2"), "position": index}
            )
        return cls.make_food(f"{prefix} root", branches)

    def test_deep_catalog_query_budget_is_independent_of_branch_count(self):
        for width in (1, 4):
            with self.subTest(width=width):
                food = self.make_graph(width=width, prefix=f"catalog-{width}")
                version = (
                    FoodItemVersion.objects.select_related("food_item")
                    .prefetch_related("evidence_records__sources")
                    .get(pk=food.current_version_id)
                )
                # Four nonempty ingredient levels (ingredients + evidence records + sources), then leaves.
                with self.assertNumQueries(13):
                    item = _catalog_food(version)
                self.assertEqual(item["nutrients"]["calories"], str(1600 * width))
                self.assertEqual(len(item["ingredients"]), width)
                for branch in item["ingredients"]:
                    for _ in range(3):
                        branch = branch["ingredients"][0]
                    self.assertEqual(branch["nutrients"]["calories"], "100")
                    self.assertEqual(branch["sources"][0]["accessed_on"], "2026-10-10")
                    self.assertEqual(branch["ingredients"], [])

    def test_snapshot_and_nutrients_reuse_the_loaded_graph_without_queries(self):
        version = FoodItemVersion.objects.prefetch_related("evidence_records").get(
            pk=self.root.current_version_id
        )
        with self.assertNumQueries(13):
            ingredient_map = build_ingredient_map([version.pk])
        nutrient_cache = {}
        with self.assertNumQueries(0):
            totals = _effective_nutrients(
                version,
                ingredient_map=ingredient_map,
                nutrient_cache=nutrient_cache,
            )
        self.assertEqual(totals["calories"], Decimal("4800"))
        snapshot = self.saved_item.ingredient_snapshot
        self.assertEqual(len(snapshot), 3)
        self.assertEqual(snapshot[0]["nutrients"][0]["amount"], "800.0000")

    def test_meal_creation_batches_ingredient_loading_across_items(self):
        other_root = self.make_graph(width=4, prefix="other")
        with CaptureQueriesContext(connection) as queries:
            replace_meal_items(
                meal_entry=self.meal,
                item_inputs=[
                    {"food_item": self.root, "servings": Decimal("2"), "position": 0},
                    {"food_item": other_root, "servings": Decimal("1"), "position": 1},
                ],
            )
        graph_queries = [
            query
            for query in queries
            if 'FROM "foods_foodingredient"' in query["sql"]
            or 'FROM "foods_nutritionsource"' in query["sql"]
        ]
        self.assertEqual(len(graph_queries), 9)
        first, second = self.meal.meal_items.all()
        self.assertEqual(first.calories, Decimal("9600"))
        self.assertEqual(second.calories, Decimal("6400"))
        self.assertEqual(len(first.ingredient_snapshot), 3)
        self.assertEqual(len(second.ingredient_snapshot), 4)

    def test_catalog_matching_reuses_the_complete_graph(self):
        version = (
            FoodItemVersion.objects.select_related("food_item")
            .prefetch_related("evidence_records__sources")
            .get(pk=self.root.current_version_id)
        )
        ingredient_map = build_ingredient_map([version.pk])
        with self.assertNumQueries(0):
            item = _catalog_food(version, ingredient_map=ingredient_map)
            self.assertTrue(
                _matches_catalog_tree(item, version, ingredient_map=ingredient_map)
            )
        item["ingredients"][0]["ingredients"][0]["nutrients"]["calories"] = "1"
        with self.assertNumQueries(0):
            self.assertFalse(
                _matches_catalog_tree(item, version, ingredient_map=ingredient_map)
            )

    def test_read_batches_all_levels_and_never_reloads_the_catalog_tree(self):
        with self.assertNumQueries(4):
            saved = diary_items().get(pk=self.saved_item.pk)
        with self.assertNumQueries(0):
            result = MealItemSerializer(saved).data["ingredient_snapshot"]
        self.assertEqual(len(result), 3)
        self.assertEqual(result[0]["nutrients"][0]["amount"], "800.0000")
        self.assertEqual(
            result[1]["ingredients"][0]["sources"][0]["title"], "saved branch 1 level 1"
        )

    def test_ingredient_constraints_preserve_the_saved_tree(self):
        root = self.saved_item.ingredients.get(parent=None, position=0)
        child = root.children.get()
        for parent in (None, root):
            with self.assertRaises(IntegrityError), transaction.atomic():
                MealIngredient.objects.create(
                    meal_item=self.saved_item,
                    food_version_evidence=root.food_version_evidence,
                    position=0,
                    parent=parent,
                    servings=1,
                )
        with self.assertRaises(ProtectedError):
            child.food_version_evidence.delete()
        root.parent = child
        with self.assertRaisesMessage(ValidationError, "cycle"):
            root.full_clean()
        root.refresh_from_db()
        second = self.meal.meal_items.create(
            food_version_evidence=root.food_version_evidence, position=1, servings=1
        )
        child.meal_item = second
        with self.assertRaisesMessage(ValidationError, "parent in this meal item"):
            child.full_clean()

    def test_corrupt_cycle_terminates_without_hiding_sibling_branches(self):
        branch = self.root.current_version.ingredients.first().ingredient
        FoodIngredient.objects.create(
            recipe=branch,
            ingredient=self.root.current_version,
            servings=Decimal("1"),
            position=1,
        )
        ingredient_map = build_ingredient_map([self.root.current_version_id])
        root = (
            FoodItemVersion.objects.select_related("food_item")
            .prefetch_related("evidence_records__sources")
            .get(pk=self.root.current_version_id)
        )
        with self.assertNumQueries(0):
            item = _catalog_food(root, ingredient_map=ingredient_map)
        self.assertEqual(len(item["ingredients"]), 3)
        self.assertEqual(len(item["ingredients"][0]["ingredients"]), 1)
        self.assertEqual(item["nutrients"]["calories"], "4800")
