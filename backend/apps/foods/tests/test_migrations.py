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
                        "servings": "1",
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
                derived_from=child,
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
        observation = bread.current_version.evidence_records.get()
        self.assertFalse(hasattr(bread.current_version, "derived_from"))
        self.assertFalse(hasattr(observation, "legacy_metadata"))
        self.assertFalse(observation.sources.exists())
        saved = new.get_model("meals", "MealItem").objects.get(pk=snapshot.pk)
        self.assertEqual(saved.food_version_evidence.food_version_id, parent.pk)
        self.assertEqual(
            saved.food_version_evidence.food_version.ingredients.get().ingredient_id,
            child.pk,
        )
        self.assertEqual(
            saved.food_version_evidence.food_version.food_item.producer, "Bakery"
        )
        self.assertEqual(saved.calories, 134)
        ingredient = saved.ingredients.get()
        self.assertEqual(ingredient.food_version_evidence_id, observation.pk)
        self.assertEqual(ingredient.servings, 2)
        self.assertEqual(ingredient.nutrient_overrides, {})


class FoodVersionMigrationTests(TransactionTestCase):
    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def test_estimator_sources_preserve_evidence_links_and_nested_draft(self):
        from apps.foods.identity import evidence_signature

        latest = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.addCleanup(self.migrate, latest)
        old = self.migrate(
            [
                ("foods", "0020_client_reported_estimate"),
                ("estimates", "0013_revision_meal_items"),
            ]
        )
        food = old.get_model("foods", "FoodItem").objects.create(
            name="Toast", visibility="public"
        )
        version = old.get_model("foods", "FoodItemVersion").objects.create(
            food_item=food,
            version_number=1,
            serving_quantity=1,
            serving_unit="item",
            calories=120,
        )
        items = []
        for index, (label, model) in enumerate(
            [
                ("ai_estimate", ""),
                ("community_estimate", "Example-1"),
                ("community_estimate", ""),
            ]
        ):
            facts = {
                "status": "unverified",
                "nutrients": {"calories": {"status": label}},
            }
            record = old.get_model("foods", "FoodVersionEvidence")(
                food_version=version,
                holistic_provenance=label,
                client_reported_model=model,
                nutrient_provenance=facts,
                confidence_score=0,
                is_original=index == 0,
                is_preferred=index == 0,
            )
            record.signature = evidence_signature(
                record, [], provenance=label, evidence=facts if index == 0 else {}
            )
            record.save()
            items.append(
                {
                    "holistic_provenance": label,
                    "source_kind": label if index == 0 else "catalog_estimate",
                    "nutrient_provenance": {
                        **facts,
                        "food_version_evidence_id": record.pk,
                    },
                }
            )
        items[0]["ingredients"] = items[1:]
        user = old.get_model("authentication", "User").objects.create(
            username="estimate-owner"
        )
        proposal = old.get_model("estimates", "MealProposal").objects.create(
            owner=user, estimation_method="ai"
        )
        revision = old.get_model("estimates", "MealProposalRevision").objects.create(
            proposal=proposal,
            revision_number=1,
            revision_type="generated",
            meal_items=items[:1],
        )
        new = self.migrate(latest)
        parent = (
            new.get_model("estimates", "MealProposalRevision")
            .objects.get(pk=revision.pk)
            .meal_items[0]
        )
        for index, (item, expected) in enumerate(
            zip(
                [parent, *parent["ingredients"]],
                ["internal_ai_estimate", "external_ai_estimate", "user_entered"],
                strict=True,
            )
        ):
            self.assertEqual(item["source_kind"], expected)
            self.assertEqual(item["holistic_provenance"], expected)
            facts = item["nutrient_provenance"]
            self.assertEqual(facts["nutrients"]["calories"]["status"], expected)
            saved = new.get_model("foods", "FoodVersionEvidence").objects.get(
                pk=facts["food_version_evidence_id"]
            )
            self.assertEqual(saved.holistic_provenance, expected)
            self.assertEqual(saved.food_version_id, version.pk)
            self.assertEqual(
                saved.signature,
                evidence_signature(
                    saved,
                    [],
                    provenance=expected,
                    evidence=saved.nutrient_provenance if index == 0 else {},
                ),
            )
            self.assertEqual(saved.food_version.calories, 120)

    def test_nutrition_source_and_recipe_rename_preserves_links_both_ways(self):
        before = [("foods", "0014_nutrient_provenance")]
        after = [("foods", "0015_nutrition_source_and_recipe")]
        self.addCleanup(
            self.migrate, MigrationExecutor(connection).loader.graph.leaf_nodes()
        )
        old = self.migrate(before)
        foods = old.get_model("foods", "FoodItem").objects
        versions = old.get_model("foods", "FoodItemVersion").objects
        recipe, ingredient = [
            versions.create(
                food_item=foods.create(name=name, visibility="public"),
                version_number=1,
                serving_quantity=1,
                serving_unit="item",
            )
            for name in ("Toast", "Bread")
        ]
        link = old.get_model("foods", "FoodIngredient").objects.create(
            food=recipe, ingredient=ingredient, position=2, servings=Decimal("0.75")
        )
        citations = []
        for index in (1, 2):
            observation = old.get_model("foods", "FoodVersionEvidence").objects.create(
                food_version=recipe,
                signature=str(index) * 64,
                holistic_provenance="ai_estimate",
                confidence_score="0.75",
                nutrient_provenance={"status": "unverified"},
                is_original=index == 1,
                is_current=index == 2,
            )
            citations.append(
                old.get_model("foods", "SourceReference").objects.create(
                    observation=observation,
                    title="Toast guide",
                    provider="Example Bakery",
                    url="https://example.test/menu",
                    is_official=True,
                    evidence={
                        "retrieval_response_id": str(index),
                        "nutrients": {"calories": "120"},
                    },
                    accessed_on="2026-12-01",
                )
            )

        migrated = self.migrate(after)
        row = migrated.get_model("foods", "FoodIngredient").objects.get(pk=link.pk)
        self.assertEqual(
            (row.recipe_id, row.ingredient_id, row.position, row.servings),
            (recipe.pk, ingredient.pk, link.position, link.servings),
        )
        for citation in citations:
            saved = migrated.get_model("foods", "NutritionSource").objects.get(
                pk=citation.pk
            )
            self.assertEqual(saved.food_version_evidence_id, citation.observation_id)
            self.assertEqual(saved.publisher, citation.provider)
            self.assertEqual(saved.retrieved_facts, citation.evidence)
            self.assertEqual(saved.url, citation.url)
            self.assertEqual(saved.accessed_on.isoformat(), citation.accessed_on)
            self.assertIs(saved.is_official, True)

        restored = self.migrate(before)
        row = restored.get_model("foods", "FoodIngredient").objects.get(pk=link.pk)
        self.assertEqual((row.food_id, row.ingredient_id), (recipe.pk, ingredient.pk))
        for citation in citations:
            saved = restored.get_model("foods", "SourceReference").objects.get(
                pk=citation.pk
            )
            self.assertEqual(saved.observation_id, citation.observation_id)
            self.assertEqual(saved.provider, citation.provider)
            self.assertEqual(saved.evidence, citation.evidence)

    def test_nutrient_provenance_keeps_attribution_and_round_trips(self):
        before = [("foods", "0013_food_ingredient")]
        after = [("foods", "0014_nutrient_provenance")]
        self.addCleanup(
            self.migrate, MigrationExecutor(connection).loader.graph.leaf_nodes()
        )
        old = self.migrate(before)
        food = old.get_model("foods", "FoodItem").objects.create(
            name="Toast", visibility="public"
        )
        version = old.get_model("foods", "FoodItemVersion").objects.create(
            food_item=food,
            version_number=1,
            serving_quantity=1,
            serving_unit="item",
            calories=175,
        )
        payload = {
            "status": "source_backed_ai_components",
            "region": "US",
            "research_status": "found",
            "nutrients": {
                "calories": {
                    "status": "official_verified",
                    "source_urls": ["https://example.test/toast"],
                }
            },
            "confidence": {"model": 0.95, "combined": 0.65, "evidence": None},
        }
        observations = old.get_model("foods", "FoodVersionEvidence").objects
        row = observations.create(
            food_version=version,
            signature="b" * 64,
            provenance="official",
            confidence_score="0.950",
            nutrition_evidence=payload,
            is_current=True,
            is_original=True,
        )
        unknown = observations.create(
            food_version=version,
            signature="d" * 64,
            provenance="user_entered",
            nutrition_evidence={},
        )
        old_data = {"status": "ai_estimate", "region": "GB"}
        legacy = observations.create(
            food_version=version,
            signature="c" * 64,
            provenance="ai_estimate",
            nutrition_evidence=old_data,
        )

        renamed = self.migrate(after).get_model("foods", "FoodVersionEvidence").objects
        saved = renamed.get(pk=row.pk)
        self.assertEqual(saved.signature, row.signature)
        self.assertEqual(saved.holistic_provenance, "official")
        self.assertEqual(saved.nutrient_provenance["nutrients"], payload["nutrients"])
        self.assertNotIn("status", saved.nutrient_provenance)
        self.assertNotIn("confidence", saved.nutrient_provenance)
        self.assertEqual(saved.nutrient_provenance["combined_confidence"], 0.65)
        self.assertTrue(saved.nutrient_provenance["inferred_ingredients"])
        self.assertEqual(renamed.get(pk=legacy.pk).nutrient_provenance, old_data)
        self.assertEqual(
            renamed.get(pk=unknown.pk).nutrient_provenance["status"],
            "legacy_unverified",
        )

        restored = (
            self.migrate(before).get_model("foods", "FoodVersionEvidence").objects
        )
        self.assertEqual(restored.get(pk=row.pk).nutrition_evidence, payload)
        self.assertEqual(restored.get(pk=row.pk).provenance, "official")
        self.assertEqual(restored.get(pk=legacy.pk).nutrition_evidence, old_data)
        self.assertEqual(restored.get(pk=unknown.pk).nutrition_evidence, {})

    def test_ingredient_rename_preserves_pinned_versions_and_portions_both_ways(self):
        before = [("foods", "0012_remove_retired_food_fields")]
        after = [("foods", "0013_food_ingredient")]
        self.addCleanup(
            self.migrate, MigrationExecutor(connection).loader.graph.leaf_nodes()
        )
        old = self.migrate(before)
        foods = old.get_model("foods", "FoodItem").objects
        versions = old.get_model("foods", "FoodItemVersion").objects
        components = old.get_model("foods", "FoodComponent").objects
        serving = dict(version_number=1, serving_quantity=1, serving_unit="item")
        toast, bread, cheese = [
            versions.create(
                food_item=foods.create(name=name, visibility="public"), **serving
            )
            for name in ("Cheese toast", "Bread", "Cheese")
        ]
        topping = components.create(
            parent_version=toast,
            child_version=cheese,
            order=1,
            servings=Decimal("0.75"),
        )
        base = components.create(
            parent_version=toast, child_version=bread, order=0, servings=2
        )
        expected = [
            (base.pk, toast.pk, bread.pk, 0, Decimal("2")),
            (topping.pk, toast.pk, cheese.pk, 1, Decimal("0.75")),
        ]

        migrated = self.migrate(after)
        recipe = migrated.get_model("foods", "FoodItemVersion").objects.get(pk=toast.pk)
        self.assertEqual(
            list(
                recipe.ingredients.values_list(
                    "pk", "food_id", "ingredient_id", "position", "servings"
                )
            ),
            expected,
        )
        restored = self.migrate(before)
        recipe = restored.get_model("foods", "FoodItemVersion").objects.get(pk=toast.pk)
        self.assertEqual(
            list(
                recipe.components.values_list(
                    "pk", "parent_version_id", "child_version_id", "order", "servings"
                )
            ),
            expected,
        )

    def test_version_signature_rename_preserves_both_signatures_and_recipe_links(self):
        before = [("foods", "0009_original_estimate")]
        after = [("foods", "0010_food_version_signature")]
        self.addCleanup(
            self.migrate, MigrationExecutor(connection).loader.graph.leaf_nodes()
        )
        old = self.migrate(before)
        foods = old.get_model("foods", "FoodItem").objects
        versions = old.get_model("foods", "FoodItemVersion").objects
        food = foods.create(name="Bread", visibility="public", signature="a" * 64)
        recipe = foods.create(name="Toast", visibility="public", signature="b" * 64)
        serving = dict(
            version_number=1,
            serving_quantity=1,
            serving_unit="item",
            calories=85,
            provenance="ai_estimate",
            confidence_score="0.9",
        )
        child = versions.create(food_item=food, content_fingerprint="c" * 64, **serving)
        parent = versions.create(
            food_item=recipe, content_fingerprint="d" * 64, **serving
        )
        old.get_model("foods", "FoodComponent").objects.create(
            parent_version=parent, child_version=child, servings=1
        )
        foods.filter(pk=recipe.pk).update(current_version_id=parent.pk)

        migrated = self.migrate(after)
        toast = migrated.get_model("foods", "FoodItem").objects.get(pk=recipe.pk)
        self.assertEqual(toast.signature, "b" * 64)
        self.assertEqual(toast.current_version_id, parent.pk)
        self.assertEqual(toast.current_version.signature, "d" * 64)
        ingredient = toast.current_version.components.get().child_version
        self.assertEqual(ingredient.pk, child.pk)
        self.assertEqual(ingredient.signature, "c" * 64)

        restored = self.migrate(before)
        versions = restored.get_model("foods", "FoodItemVersion").objects
        self.assertEqual(versions.get(pk=parent.pk).content_fingerprint, "d" * 64)

    def test_reuse_or_restore_original_attribution_and_round_trip(self):
        before = [("foods", "0008_food_constraints")]
        after = [("foods", "0009_original_estimate")]
        self.addCleanup(
            self.migrate, MigrationExecutor(connection).loader.graph.leaf_nodes()
        )
        old = self.migrate(before)
        food = old.get_model("foods", "FoodItem").objects.create(
            name="Synthetic bread", visibility="public"
        )
        versions = old.get_model("foods", "FoodItemVersion").objects
        observations = old.get_model("foods", "FoodVersionEvidence").objects
        original = {
            "estimation_provider": "Synthetic provider",
            "estimation_model": "Original model",
            "estimation_response_id": "Original response",
        }
        different = {**original, "estimation_response_id": "Other response"}
        for number in (1, 2, 3):
            version = versions.create(
                food_item=food,
                version_number=number,
                serving_quantity=1,
                serving_unit="item",
                calories=number,
                provenance="ai_estimate",
                confidence_score="0.5",
                **(original if number != 3 else {}),
            )
            observations.create(
                food_version=version, metadata=different, fingerprint="other"
            )
            if number == 1:
                observations.create(
                    food_version=version, metadata=original, fingerprint="match"
                )

        migrated = self.migrate(after)
        evidence = migrated.get_model("foods", "FoodVersionEvidence").objects
        self.assertEqual(evidence.count(), 5)
        self.assertEqual(evidence.filter(is_original=True).count(), 2)
        self.assertTrue(evidence.get(fingerprint="match").is_original)
        self.assertFalse(
            evidence.filter(fingerprint="other", is_original=True).exists()
        )
        self.assertEqual(
            evidence.get(food_version__version_number=2, is_original=True).metadata,
            original,
        )

        restored = self.migrate(before)
        versions = restored.get_model("foods", "FoodItemVersion").objects
        self.assertEqual(
            list(versions.order_by("version_number").values(*original)),
            [original, original, dict.fromkeys(original, "")],
        )

    def test_observations_sources_and_meals_round_trip_without_reassigning_history(
        self,
    ):
        before = [
            ("foods", "0010_food_version_signature"),
            ("meals", "0006_meal_food_fields"),
        ]
        latest = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.addCleanup(self.migrate, latest)
        old = self.migrate(before)
        user = old.get_model("authentication", "User").objects.create(
            username="baker", email="baker@example.test"
        )
        food = old.get_model("foods", "FoodItem").objects.create(
            name="Toast", visibility="public"
        )
        version = old.get_model("foods", "FoodItemVersion").objects.create(
            food_item=food,
            version_number=1,
            serving_quantity=1,
            serving_unit="item",
            provenance="ai_estimate",
            confidence_score="0.700",
            calories=120,
            signature="a" * 64,
            evidence={"status": "ai_estimate", "region": "US"},
        )
        meal = old.get_model("meals", "MealEntry").objects.create(
            owner=user, name="Breakfast", entry_date="2026-11-15"
        )
        portion = old.get_model("meals", "MealItem").objects.create(
            meal_entry=meal,
            food_version=version,
            servings=2,
            food_name="Toast",
            serving_quantity=1,
            serving_unit="item",
            calories=240,
        )
        source = {
            "url": "https://example.com/toast",
            "title": "Nutrition",
            "provider": "Kitchen",
            "is_official": False,
            "evidence": {"retrieval_response_id": "first"},
        }
        original_source = old.get_model("foods", "SourceReference").objects.create(
            food_version=version, **source
        )
        prior = old.get_model("foods", "SourceReference").objects.create(
            food_version=version, url="https://example.com/label", title="Prior label"
        )
        for response in ("later", "first"):
            row = old.get_model("foods", "FoodVersionEvidence").objects.create(
                food_version=version,
                fingerprint=response,
                is_original=response == "first",
                metadata={
                    "estimation_provider": "Synthetic",
                    "estimation_model": "Model",
                    "estimation_response_id": response,
                    "provenance": "ai_estimate",
                    "confidence_score": "0.700",
                    "nutrition_evidence": version.evidence,
                    "sources": [
                        {**source, "evidence": {"retrieval_response_id": response}},
                        {"url": prior.url, "title": "Updated label"},
                    ],
                },
            )
        # Only the structured evidence migration retains the rollback metadata.
        migrated = self.migrate(
            [("foods", "0011_structured_evidence"), ("meals", "0007_recorded_evidence")]
        )
        saved = migrated.get_model("meals", "MealItem").objects.get(pk=portion.pk)
        self.assertEqual(saved.recorded_evidence_id, row.pk)
        self.assertEqual(saved.recorded_evidence.food_version_id, version.pk)
        self.assertEqual(saved.calories, 240)
        self.assertEqual(saved.recorded_evidence.estimation_response_id, "first")
        self.assertEqual(
            saved.recorded_evidence.sources.get(url=source["url"]).pk,
            original_source.pk,
        )
        self.assertEqual(
            saved.recorded_evidence.sources.get(url=prior.url).title, "Updated label"
        )
        self.assertEqual(saved.recorded_evidence.nutrition_evidence, version.evidence)
        self.assertNotIn("sources", saved.recorded_evidence.legacy_metadata)
        references = migrated.get_model("foods", "SourceReference").objects
        self.assertEqual(references.get(pk=prior.pk).title, "Prior label")
        self.assertEqual(
            set(
                references.filter(url=source["url"]).values_list(
                    "evidence__retrieval_response_id", flat=True
                )
            ),
            {"first", "later"},
        )
        restored = self.migrate(before)
        saved = restored.get_model("meals", "MealItem").objects.get(pk=portion.pk)
        self.assertEqual(saved.food_version_id, version.pk)
        self.assertEqual(saved.food_version.signature, "a" * 64)
        self.assertEqual(saved.food_version.confidence_score, Decimal("0.700"))
        self.assertEqual(
            saved.food_version.sources.get(url=source["url"]).pk, original_source.pk
        )
        self.assertEqual(
            saved.food_version.sources.get(pk=prior.pk).title, "Prior label"
        )
        later = saved.food_version.estimate_evidence.get(fingerprint="later")
        self.assertEqual(
            later.metadata["sources"][0]["evidence"]["retrieval_response_id"], "later"
        )
