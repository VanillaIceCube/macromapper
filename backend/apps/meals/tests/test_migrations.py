"""Meal portions keep their identity, adjustments and recorded nutrition."""

from decimal import Decimal

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.utils import timezone


class MealItemMigrationTests(TransactionTestCase):
    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def test_daily_snacks_merge_keeps_portions_and_accepted_proposals(self):
        latest = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.addCleanup(self.migrate, latest)
        old = self.migrate(
            [
                ("meals", "0014_diary_entry_category"),
                ("estimates", "0014_diary_entry_category"),
                ("foods", "0021_ai_provenance"),
            ]
        )
        owner = old.get_model("authentication", "User").objects.create(
            username="snacker"
        )
        food = old.get_model("foods", "FoodItem").objects.create(
            name="Apple", visibility="public"
        )
        version = old.get_model("foods", "FoodItemVersion").objects.create(
            food_item=food,
            version_number=1,
            serving_quantity=1,
            serving_unit="item",
            calories=95,
        )
        evidence = old.get_model("foods", "FoodVersionEvidence").objects.create(
            food_version=version,
            signature="a" * 64,
            holistic_provenance="user_entered",
            nutrient_provenance={"status": "user_entered"},
            is_original=True,
            is_preferred=True,
        )
        item_ids = []
        for index in (1, 2):
            snack = old.get_model("meals", "MealEntry").objects.create(
                owner=owner,
                entry_date="2026-12-01",
                title=f"Snack {index}",
                category="snack",
                notes=f"Note {index}",
            )
            item = old.get_model("meals", "MealItem").objects.create(
                meal_entry=snack,
                food_version_evidence=evidence,
                position=0,
                servings=index,
                calories=index * 95,
            )
            item_ids.append(item.pk)
            old.get_model("estimates", "MealProposal").objects.create(
                owner=owner,
                meal_entry=snack,
                estimation_method="catalog",
                accepted_at=timezone.now(),
            )
        new = self.migrate(latest)
        entry = new.get_model("meals", "MealEntry").objects.get(owner_id=owner.pk)
        self.assertEqual(entry.notes, "Note 1\n\nNote 2")
        self.assertEqual(entry.accepted_proposals.count(), 2)
        self.assertEqual(
            list(entry.meal_items.values_list("pk", "position", "calories")),
            [(item_ids[0], 0, 95), (item_ids[1], 1, 190)],
        )

    def test_position_and_adjustments_survive_both_directions(self):
        before = [
            ("meals", "0008_meal_item_adjustment"),
            ("foods", "0015_nutrition_source_and_recipe"),
        ]
        after = [("meals", "0009_meal_item_position"), before[1]]
        self.addCleanup(
            self.migrate, MigrationExecutor(connection).loader.graph.leaf_nodes()
        )
        old = self.migrate(before)
        user = old.get_model("authentication", "User").objects.create(
            username="demo", email="demo@example.test"
        )
        meal = old.get_model("meals", "MealEntry").objects.create(
            owner=user, entry_date="2026-12-01", name="Lunch"
        )
        food = old.get_model("foods", "FoodItem").objects.create(
            name="Pizza", producer="Cafe", visibility="public"
        )
        version = old.get_model("foods", "FoodItemVersion").objects.create(
            food_item=food,
            version_number=1,
            serving_quantity="0.5",
            serving_unit="item",
            serving_label="Half pizza",
            calories=300,
        )
        observation = old.get_model("foods", "FoodVersionEvidence").objects.create(
            food_version=version,
            signature="a" * 64,
            holistic_provenance="ai_estimate",
            confidence_score="0.8",
            nutrient_provenance={"status": "ai_estimate"},
            is_original=True,
            is_current=True,
        )
        logged = old.get_model("meals", "MealItem").objects.create(
            meal_entry=meal,
            recorded_evidence=observation,
            order=2,
            servings=2,
            food_name="Old name",
            producer="Old cafe",
            serving_quantity="0.5",
            serving_unit="item",
            serving_label="Half pizza",
            calories=540,
            is_user_modified=True,
            selected_portion_key="item",
            component_snapshot=[],
        )
        new = self.migrate(after)
        saved = new.get_model("meals", "MealItem").objects.get(pk=logged.pk)
        self.assertEqual(saved.position, 2)
        self.assertEqual(saved.recorded_evidence_id, observation.pk)
        self.assertEqual(saved.servings, 2)
        self.assertEqual(saved.selected_portion_key, "item")
        self.assertTrue(saved.is_user_modified)
        self.assertEqual(saved.calories, 540)
        self.assertEqual(saved.component_snapshot, logged.component_snapshot)
        restored = (
            self.migrate(before)
            .get_model("meals", "MealItem")
            .objects.get(pk=logged.pk)
        )
        self.assertEqual(restored.order, 2)
        self.assertEqual(restored.food_name, "Pizza")
        self.assertEqual(restored.producer, "Cafe")
        self.assertEqual(restored.serving_quantity, Decimal("0.5"))
        self.assertEqual(restored.serving_unit, "item")
        self.assertEqual(restored.serving_label, "Half pizza")
        self.assertEqual(restored.calories, 540)

    def test_existing_ingredient_table_gets_the_evidence_column(self):
        latest = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.addCleanup(self.migrate, latest)
        old = self.migrate([("meals", "0016_day_completion")])
        ingredient = old.get_model("meals", "MealIngredient")
        # Reproduce the table created by the first release of 0010.
        with connection.schema_editor() as editor:
            editor.remove_field(
                ingredient, ingredient._meta.get_field("evidence_overrides")
            )
        upgraded = self.migrate(latest).get_model("meals", "MealIngredient")
        self.assertFalse(
            upgraded.objects.filter(evidence_overrides__isnull=False).exists()
        )

    def test_legacy_citations_and_adjustments_stay_with_the_ingredient(self):
        before = [
            ("meals", "0009_meal_item_position"),
            ("foods", "0015_nutrition_source_and_recipe"),
        ]
        latest = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.addCleanup(self.migrate, latest)
        old = self.migrate(before)
        owner = old.get_model("authentication", "User").objects.create(
            username="legacy", email="legacy@example.test"
        )
        meal = old.get_model("meals", "MealEntry").objects.create(
            owner=owner, entry_date="2026-12-01", name="Soup"
        )
        legacy = {
            "status": "legacy_unverified",
            "research_status": "not_recorded",
            "nutrients": {},
        }

        def create_evidence(name):
            food = old.get_model("foods", "FoodItem").objects.create(
                name=name, visibility="public"
            )
            version = old.get_model("foods", "FoodItemVersion").objects.create(
                food_item=food,
                version_number=1,
                serving_quantity=1,
                serving_unit="item",
                calories=50,
            )
            return old.get_model("foods", "FoodVersionEvidence").objects.create(
                food_version=version,
                signature="a" * 64,
                holistic_provenance="ai_estimate",
                nutrient_provenance=legacy,
                is_original=True,
                is_current=True,
            )

        soup = create_evidence("Soup")
        stock = create_evidence("Stock")
        source = old.get_model("foods", "NutritionSource").objects.create(
            food_version_evidence=stock,
            url="https://example.test/stock",
            title="Stock",
            publisher="Example",
            is_official=None,
            retrieved_facts={},
        )
        citation = {
            "title": source.title,
            "url": source.url,
            "provider": source.publisher,
            "accessed_on": None,
            "is_official": True,
        }
        part = {"food_version_id": stock.food_version_id, "servings": "0.5"}
        item = old.get_model("meals", "MealItem").objects.create(
            meal_entry=meal,
            recorded_evidence=soup,
            servings=1,
            component_snapshot=[
                {**part, "sources": [citation]},
                {**part, "sources": [{**citation, "is_official": False}]},
                {**part, "provenance": "user_modified_estimate", "evidence": legacy},
            ],
        )
        # Only an unknown classification and empty facts permit the old format.
        for official, facts in [(False, {}), (None, {"retrieved": True})]:
            with self.subTest(official=official, facts=facts):
                source.is_official, source.retrieved_facts = official, facts
                source.save()
                with self.assertRaisesMessage(
                    ValueError, "cannot identify unique evidence"
                ):
                    self.migrate([("meals", "0010_meal_ingredient"), before[1]])
        source.is_official, source.retrieved_facts = None, {}
        source.save()
        self.migrate(latest)
        from apps.foods.models import NutritionSource
        from apps.meals.models import MealItem

        first, second, modified = MealItem.objects.get(pk=item.pk).ingredient_snapshot
        self.assertTrue(first["sources"][0]["is_official"])
        self.assertFalse(second["sources"][0]["is_official"])
        self.assertIsNone(NutritionSource.objects.get(pk=source.pk).is_official)
        self.assertEqual(modified["holistic_provenance"], "user_modified_estimate")
        self.assertEqual(modified["nutrient_provenance"], legacy)
        self.assertIsNone(modified["confidence_score"])
        restored = (
            self.migrate(before).get_model("meals", "MealItem").objects.get(pk=item.pk)
        )
        self.assertTrue(restored.component_snapshot[0]["sources"][0]["is_official"])
        self.assertEqual(
            restored.component_snapshot[2]["evidence"]["status"], "legacy_unverified"
        )
        self.migrate(latest)

    def test_pinned_ingredients_and_adjustments_round_trip_or_fail_closed(self):
        before = [
            ("meals", "0009_meal_item_position"),
            ("foods", "0015_nutrition_source_and_recipe"),
        ]
        after = [("meals", "0010_meal_ingredient"), before[1]]
        self.addCleanup(
            self.migrate, MigrationExecutor(connection).loader.graph.leaf_nodes()
        )
        old = self.migrate(before)
        owner = old.get_model("authentication", "User").objects.create(
            username="meal-example", email="example@example.test"
        )
        meal = old.get_model("meals", "MealEntry").objects.create(
            owner=owner, entry_date="2026-12-01", name="Lunch"
        )
        observations = old.get_model("foods", "FoodVersionEvidence").objects

        def ingredient(name):
            food = old.get_model("foods", "FoodItem").objects.create(
                name=name, visibility="public"
            )
            version = old.get_model("foods", "FoodItemVersion").objects.create(
                food_item=food,
                version_number=1,
                serving_quantity=1,
                serving_unit="item",
                calories=50,
                protein=3,
            )
            return observations.create(
                food_version=version,
                signature="a" * 64,
                holistic_provenance="ai_estimate",
                nutrient_provenance={"status": "ai_estimate"},
                is_original=True,
                is_current=True,
            )

        plate, sandwich, bread = [
            ingredient(name) for name in ("Plate", "Sandwich", "Bread")
        ]
        bread.is_current = False
        bread.save()
        preferred = observations.create(
            food_version=bread.food_version,
            signature="b" * 64,
            holistic_provenance="ai_estimate",
            nutrient_provenance={"status": "ai_estimate"},
            is_current=True,
        )
        saved = old.get_model("meals", "MealItem").objects.create(
            meal_entry=meal,
            recorded_evidence=plate,
            selected_portion_key="g",
            servings=2,
            is_user_modified=True,
            component_snapshot=[
                {
                    "food_version_id": sandwich.food_version_id,
                    "servings": "1",
                    "components": [
                        {
                            "food_version_id": bread.food_version_id,
                            "servings": "0.5",
                            "selected_portion_key": "g",
                            "provenance": "user_modified_estimate",
                            "nutrients": [{"key": "calories", "amount": "0.0000"}],
                        }
                    ],
                }
            ],
        )
        with self.assertRaisesMessage(ValueError, "cannot identify unique evidence"):
            self.migrate(after)
        saved.component_snapshot[0]["components"][0]["evidence"] = {
            "observation_id": bread.pk
        }
        saved.save()
        new = self.migrate(after)
        rows = new.get_model("meals", "MealIngredient").objects.filter(
            meal_item_id=saved.pk
        )
        self.assertEqual(rows.count(), 2)
        parent = rows.get(parent=None)
        self.assertEqual(parent.ingredient_id, sandwich.pk)
        child = rows.get(parent=parent)
        self.assertEqual(child.ingredient_id, bread.pk)
        self.assertEqual(child.servings, Decimal("0.5"))
        self.assertTrue(child.is_user_modified)
        self.assertEqual(
            child.nutrient_overrides, {"calories": "0.0000", "protein": None}
        )
        renamed = self.migrate(
            [
                ("foods", "0017_align_model_fields"),
                ("meals", "0013_align_model_fields"),
            ]
        )
        portion = renamed.get_model("meals", "MealItem").objects.get(pk=saved.pk)
        self.assertEqual(portion.food_version_evidence_id, plate.pk)
        self.assertEqual(portion.portion_key, "g")
        part = portion.ingredients.get(pk=child.pk)
        self.assertEqual(part.portion_key, "g")
        self.assertEqual(portion.meal_entry.meal_items.get(pk=portion.pk).pk, saved.pk)
        self.assertEqual(part.food_version_evidence_id, bread.pk)
        self.assertTrue(part.food_version_evidence.is_original)
        self.assertFalse(part.food_version_evidence.is_preferred)
        records = part.food_version_evidence.food_version.evidence_records
        self.assertEqual(records.get(is_preferred=True).pk, preferred.pk)
        restored = (
            self.migrate(before).get_model("meals", "MealItem").objects.get(pk=saved.pk)
        )
        self.assertEqual(restored.recorded_evidence_id, plate.pk)
        self.assertEqual(restored.selected_portion_key, "g")
        component = restored.component_snapshot[0]["components"][0]
        self.assertEqual(component["selected_portion_key"], "g")
        self.assertEqual(component["food_version_id"], bread.food_version_id)
        self.assertEqual(component["evidence"]["observation_id"], bread.pk)
        self.assertEqual(component["provenance"], "user_modified_estimate")
        self.assertEqual(component["nutrients"][0]["amount"], "0.0000")
        self.assertEqual(component["servings"], "0.5000")
