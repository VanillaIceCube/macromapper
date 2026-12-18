"""Historical nutrition and canonical identity schema migration compatibility."""

from decimal import Decimal

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class NutrientColumnMigrationTests(TransactionTestCase):
    migrate_from = [("foods", "0002_seed_core_nutrients")]
    migrate_to = [("foods", "0003_fooditemversion_calories_and_more")]

    def setUp(self):
        super().setUp()
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old_apps = executor.loader.project_state(self.migrate_from).apps
        FoodItem = old_apps.get_model("foods", "FoodItem")
        FoodItemVersion = old_apps.get_model("foods", "FoodItemVersion")
        NutrientAmount = old_apps.get_model("foods", "NutrientAmount")
        NutrientDefinition = old_apps.get_model("foods", "NutrientDefinition")

        food = FoodItem.objects.create(
            name="Migration apple",
            scope="shared",
            origin_type="generic",
            provider_name="",
        )
        version = FoodItemVersion.objects.create(
            food_item=food,
            version_number=1,
            serving_quantity=Decimal("1"),
            serving_unit="item",
            serving_label="one item",
            provenance="official",
            confidence_score=Decimal("1"),
        )
        food.current_version = version
        food.save(update_fields=["current_version"])
        NutrientAmount.objects.create(
            food_version=version,
            nutrient=NutrientDefinition.objects.get(key="calories"),
            amount=Decimal("95"),
        )
        self.version_id = version.pk

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_nutrient_data_survives_forward_and_reverse_migration(self):
        forward_executor = MigrationExecutor(connection)
        forward_executor.migrate(self.migrate_to)
        migrated_apps = forward_executor.loader.project_state(self.migrate_to).apps
        migrated_version = migrated_apps.get_model(
            "foods", "FoodItemVersion"
        ).objects.get(pk=self.version_id)
        self.assertEqual(migrated_version.calories, Decimal("95"))

        reverse_executor = MigrationExecutor(connection)
        reverse_executor.migrate(self.migrate_from)
        reversed_apps = reverse_executor.loader.project_state(self.migrate_from).apps
        NutrientDefinition = reversed_apps.get_model("foods", "NutrientDefinition")
        NutrientAmount = reversed_apps.get_model("foods", "NutrientAmount")

        self.assertEqual(NutrientDefinition.objects.count(), 8)
        calorie_definition = NutrientDefinition.objects.get(key="calories")
        self.assertEqual(calorie_definition.name, "Calories")
        self.assertEqual(calorie_definition.unit, "kcal")
        self.assertEqual(calorie_definition.display_order, 10)
        restored = NutrientAmount.objects.get(
            food_version_id=self.version_id,
            nutrient=calorie_definition,
        )
        self.assertEqual(restored.amount, Decimal("95"))


class CanonicalIdentitySchemaMigrationTests(TransactionTestCase):
    migrate_from = [
        ("foods", "0005_fooditemversion_evidence_sourcereference_evidence_and_more"),
        ("meals", "0004_rename_mealitemsnapshot_mealitem"),
    ]
    migrate_to = [
        ("foods", "0006_canonical_food_identity"),
        ("meals", "0004_rename_mealitemsnapshot_mealitem"),
    ]

    def test_schema_addition_preserves_legacy_duplicate_versions_and_sources(self):
        executor = MigrationExecutor(connection)
        try:
            executor.migrate(self.migrate_from)
            old_apps = executor.loader.project_state(self.migrate_from).apps
            Food = old_apps.get_model("foods", "FoodItem")
            Version = old_apps.get_model("foods", "FoodItemVersion")
            Source = old_apps.get_model("foods", "SourceReference")
            food_ids = []
            version_ids = []
            for calories in ("140", "145"):
                food = Food.objects.create(
                    name="Hash Browns",
                    scope="shared",
                    provider_name="McDonald's",
                    origin_type="restaurant",
                )
                version = Version.objects.create(
                    food_item=food,
                    version_number=1,
                    serving_quantity="1",
                    serving_unit="item",
                    serving_label="1 hash brown",
                    provenance="ai_estimate",
                    confidence_score="0.9",
                    calories=calories,
                    evidence={
                        "status": "partially_source_backed",
                        "research_status": "found",
                    },
                )
                food.current_version_id = version.pk
                food.save(update_fields=["current_version"])
                Source.objects.create(
                    food_version=version,
                    title="Product information",
                    provider="McDonald's",
                    url="https://www.mcdonalds.com/us/en-us/product/hash-browns.html",
                    is_official=True,
                    evidence={
                        "retrieved": True,
                        "retrieval_response_id": "historical-response",
                    },
                )
                food_ids.append(food.pk)
                version_ids.append(version.pk)
            User = old_apps.get_model("authentication", "User")
            owner = User.objects.create(
                username="migration-history-owner",
                email="migration-history@example.com",
                password="not-a-real-password",
            )
            Meal = old_apps.get_model("meals", "MealEntry")
            meal = Meal.objects.create(
                owner=owner, name="Historical breakfast", entry_date="2026-11-11"
            )
            snapshot = old_apps.get_model("meals", "MealItem").objects.create(
                meal_entry=meal,
                food_version_id=version_ids[1],
                servings="2",
                order=0,
                food_name="Hash Browns",
                serving_quantity="1",
                serving_unit="item",
                serving_label="1 hash brown",
                calories="290",
                component_snapshot=[
                    {
                        "food_version_id": version_ids[0],
                        "nutrients": {"calories": "140"},
                    }
                ],
            )
            component = old_apps.get_model("foods", "FoodComponent").objects.create(
                parent_version_id=version_ids[0],
                child_version_id=version_ids[1],
                servings="1",
                order=0,
            )
            forward = MigrationExecutor(connection)
            forward.migrate(self.migrate_to)
            new_apps = forward.loader.project_state(self.migrate_to).apps
            NewFood = new_apps.get_model("foods", "FoodItem")
            NewVersion = new_apps.get_model("foods", "FoodItemVersion")
            self.assertEqual(
                list(
                    NewVersion.objects.filter(pk__in=version_ids)
                    .order_by("pk")
                    .values_list("calories", flat=True)
                ),
                [Decimal("140"), Decimal("145")],
            )
            self.assertEqual(
                NewFood.objects.filter(
                    pk__in=food_ids,
                    archived_at=None,
                    canonical_identity=None,
                    merged_into=None,
                ).count(),
                2,
            )
            self.assertEqual(
                new_apps.get_model("foods", "SourceReference")
                .objects.filter(food_version_id__in=version_ids)
                .count(),
                2,
            )
            self.assertTrue(
                all(
                    not version.natural_servings and not version.content_fingerprint
                    for version in NewVersion.objects.filter(pk__in=version_ids)
                )
            )
            self.assertTrue(
                all(
                    version.evidence
                    == {"status": "partially_source_backed", "research_status": "found"}
                    for version in NewVersion.objects.filter(pk__in=version_ids)
                )
            )
            for reference in new_apps.get_model(
                "foods", "SourceReference"
            ).objects.filter(food_version_id__in=version_ids):
                self.assertIs(reference.is_official, True)
                self.assertEqual(
                    reference.evidence,
                    {"retrieved": True, "retrieval_response_id": "historical-response"},
                )
            preserved_snapshot = new_apps.get_model("meals", "MealItem").objects.get(
                pk=snapshot.pk
            )
            self.assertEqual(preserved_snapshot.food_version_id, version_ids[1])
            self.assertEqual(preserved_snapshot.calories, Decimal("290"))
            self.assertEqual(
                preserved_snapshot.component_snapshot, snapshot.component_snapshot
            )
            self.assertEqual(
                new_apps.get_model("foods", "FoodComponent")
                .objects.get(pk=component.pk)
                .child_version_id,
                version_ids[1],
            )
            reverse = MigrationExecutor(connection)
            reverse.migrate(self.migrate_from)
            reversed_apps = reverse.loader.project_state(self.migrate_from).apps
            self.assertEqual(
                reversed_apps.get_model("foods", "FoodItemVersion")
                .objects.filter(pk__in=version_ids)
                .count(),
                2,
            )
        finally:
            latest = MigrationExecutor(connection)
            latest.migrate(latest.loader.graph.leaf_nodes())


class FoodVisibilityMigrationTests(TransactionTestCase):
    def test_legacy_ownership_product_codes_and_recipe_history_survive(self):
        from apps.foods.identity import food_signature

        before = [
            ("foods", "0006_canonical_food_identity"),
            ("meals", "0005_mealitem_selected_portion_key"),
            ("estimates", "0007_ai_spending"),
        ]
        executor = MigrationExecutor(connection)
        try:
            executor.migrate(before)
            old = executor.loader.project_state(before).apps
            Food = old.get_model("foods", "FoodItem")
            Version = old.get_model("foods", "FoodItemVersion")
            user = old.get_model("authentication", "User").objects.create(
                username="old-cook", email="old-cook@example.com"
            )
            private = Food.objects.create(
                scope="personal",
                owner=user,
                name="My toast",
                origin_type="branded",
                provider_name="Bakery",
            )
            for market in ("US", "GB"):
                Food.objects.create(
                    scope="shared", name="Regional toast", market=market
                )
            food = Food.objects.create(
                scope="shared",
                name="Bread",
                provider_name="Bakery",
                origin_type="branded",
                product_identifier="001",
                identity_url="https://example.com/bread",
                market="US",
            )
            child = Version.objects.create(
                food_item=food,
                version_number=1,
                serving_quantity=1,
                serving_unit="item",
                calories=67,
                provenance="ai_estimate",
                confidence_score="0.6",
            )
            food.current_version = child
            food.save()
            parent = Version.objects.create(
                food_item=private,
                version_number=1,
                serving_quantity=1,
                serving_unit="item",
                calories=134,
                provenance="user_entered",
            )
            old.get_model("foods", "FoodComponent").objects.create(
                parent_version=parent, child_version=child, servings=2
            )
            meal = old.get_model("meals", "MealEntry").objects.create(
                owner=user, name="Toast", entry_date="2026-11-11"
            )
            snapshot = old.get_model("meals", "MealItem").objects.create(
                meal_entry=meal,
                food_version=parent,
                servings=1,
                order=0,
                food_name="My toast",
                provider_name="Bakery",
                serving_quantity=1,
                serving_unit="item",
                calories=134,
                component_snapshot=[
                    {
                        "food_version_id": child.pk,
                        "provider_name": "Bakery",
                        "origin_type": "branded",
                        "nutrients": {"calories": "67"},
                    }
                ],
            )
        finally:
            executor = MigrationExecutor(connection)
            targets = executor.loader.graph.leaf_nodes()
            executor.migrate(targets)
        new = executor.loader.project_state(targets).apps
        foods = new.get_model("foods", "FoodItem").objects
        self.assertTrue(
            foods.filter(
                pk=private.pk, visibility="private", owner_id=user.pk, signature=None
            ).exists()
        )
        self.assertEqual(
            foods.filter(
                name="Regional toast", visibility="public", signature=None
            ).count(),
            2,
        )
        bread = foods.get(pk=food.pk)
        self.assertEqual(bread.product_code, "001")
        self.assertEqual(
            bread.signature,
            food_signature(
                name="Bread", producer="Bakery", origin="branded", product_code="001"
            ),
        )
        self.assertEqual(
            bread.current_version.estimate_evidence.get().metadata["legacy_identity"][
                "url"
            ],
            "https://example.com/bread",
        )
        saved = new.get_model("meals", "MealItem").objects.get(pk=snapshot.pk)
        self.assertEqual(saved.food_version_id, parent.pk)
        self.assertEqual(saved.producer, "Bakery")
        self.assertEqual(saved.calories, 134)
        self.assertEqual(
            saved.component_snapshot,
            [
                {
                    "food_version_id": child.pk,
                    "producer": "Bakery",
                    "origin": "branded",
                    "nutrients": {"calories": "67"},
                }
            ],
        )
