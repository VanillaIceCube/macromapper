"""Canonical product identity, version signatures and private overrides."""

from copy import deepcopy
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.estimates.services import (
    _catalog_food,
    resolve_catalog_matches,
    save_meal_draft,
)

from ..identity import food_signature
from ..models import (
    FoodItem,
)
from ..services import (
    create_food_version,
    publish_public_food,
)
from .helpers import (
    CanonicalIdentityFixtures,
    definition,
    source,
)


class CanonicalIdentityTests(CanonicalIdentityFixtures, TestCase):
    def test_provider_punctuation_pluralization_and_classification_share_identity(self):
        food, original = self.publish()
        variant = {
            "name": "Hash Brown",
            "producer": "McDonalds",
            "origin": "branded",
        }
        second_food, alternative = self.publish(
            item=variant, calories="145", confidence="0.95"
        )
        self.assertEqual(food.pk, second_food.pk)
        self.assertNotEqual(original.pk, alternative.pk)
        self.assertEqual(food.signature, second_food.signature)
        self.assertNotEqual(original.signature, alternative.signature)
        original.refresh_from_db()
        self.assertEqual(original.calories, Decimal("140"))
        self.assertEqual(food.versions.count(), 2)
        food.refresh_from_db()
        self.assertEqual(food.current_version_id, alternative.pk)

    def test_product_codes_distinguish_foods_but_citations_do_not(self):
        base = food_signature(**self.item, product_code="001")
        self.assertNotEqual(base, food_signature(**self.item, product_code="1"))
        food, first = self.publish(sources=[source()])
        same, second = self.publish(sources=[source("https://example.com/menu.pdf")])
        self.assertEqual(food.pk, same.pk)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(len(first.sources), 2)
        self.assertNotEqual(
            food_signature(name="Toast", origin="homemade", producer="Alex"),
            food_signature(name="Toast", origin="branded", producer="Alex"),
        )

    def test_generic_sizes_share_identity_but_branded_size_variants_do_not(self):
        self.assertEqual(
            food_signature(name="Small red apples"),
            food_signature(name="Large red apple"),
        )
        self.assertNotEqual(
            food_signature(name="Small shake", producer="Brand", origin="branded"),
            food_signature(name="Large shake", producer="Brand", origin="branded"),
        )

    def test_serving_definition_changes_are_versions(self):
        food, original = self.publish()
        revised = definition()
        revised["serving_weight_grams"] = Decimal("60")
        changed = create_food_version(
            food_item=food, definition=revised, created_by=None
        )
        self.assertNotEqual(original.pk, changed.pk)
        self.assertEqual(food.versions.count(), 2)

    def test_recipe_versions_preserve_the_product_code_of_each_pinned_child(self):
        us_child, us_version = self.publish(
            item={**self.item, "product_code": "001"}, sources=[source()]
        )
        uk_source = source("https://www.mcdonalds.com/gb/en-gb/product/hash-brown.html")
        uk_child, uk_version = self.publish(
            item={**self.item, "product_code": "002"}, sources=[uk_source]
        )
        self.assertNotEqual(us_child.signature, uk_child.signature)
        self.assertEqual(us_version.signature, uk_version.signature)
        recipe_item = {
            "name": "Synthetic regional breakfast",
            "origin": "generic",
            "producer": "",
        }
        us_recipe_definition = {
            **definition(),
            "ingredients": [
                {
                    "food_item": us_child,
                    "food_version": us_version,
                    "servings": Decimal("1"),
                    "position": 0,
                }
            ],
        }
        uk_recipe_definition = {
            **definition(),
            "ingredients": [
                {
                    "food_item": uk_child,
                    "food_version": uk_version,
                    "servings": Decimal("1"),
                    "position": 0,
                }
            ],
        }

        recipe, us_recipe = publish_public_food(
            item=recipe_item, definition=us_recipe_definition
        )
        same_recipe, uk_recipe = publish_public_food(
            item=recipe_item, definition=uk_recipe_definition
        )
        repeated = create_food_version(
            food_item=recipe, definition=uk_recipe_definition, created_by=None
        )

        self.assertEqual(same_recipe.pk, recipe.pk)
        self.assertNotEqual(us_recipe.pk, uk_recipe.pk)
        self.assertEqual(repeated.pk, uk_recipe.pk)
        self.assertEqual(recipe.versions.count(), 2)
        self.assertEqual(us_recipe.ingredients.get().ingredient_id, us_version.pk)
        self.assertEqual(uk_recipe.ingredients.get().ingredient_id, uk_version.pk)

        # Legacy children have no registered identity and can have a newer source.
        us_child.signature = None
        us_child.save(update_fields=["signature"])
        create_food_version(
            food_item=us_child,
            definition=definition(sources=[uk_source]),
            created_by=None,
        )
        self.assertNotEqual(us_child.current_version_id, us_version.pk)
        us_version.refresh_from_db()
        pinned_recipe = create_food_version(
            food_item=recipe, definition=us_recipe_definition, created_by=None
        )
        self.assertEqual(pinned_recipe.pk, us_recipe.pk)

    def test_natural_servings_validate_and_participate_in_definition_signature(self):
        food, original = self.publish()
        revised = definition()
        revised["natural_servings"] = [
            {"key": "small", "label": "Small", "weight_grams": "40"}
        ]
        changed = create_food_version(
            food_item=food, definition=revised, created_by=None
        )
        self.assertNotEqual(original.pk, changed.pk)
        revised["natural_servings"][0]["weight_grams"] = "NaN"
        with self.assertRaises(ValidationError):
            create_food_version(food_item=food, definition=revised, created_by=None)

    def test_restaurant_adjustment_changes_only_one_logged_portion(self):
        food, original = self.publish()
        base = _catalog_food(original, servings="4", key="standard")
        changed = deepcopy(base)
        changed["key"] = "custom"
        changed["nutrients"]["calories"] = "155"
        meal = save_meal_draft(
            owner=self.user,
            meal=None,
            entry_date=date(2026, 11, 11),
            title="Two portions",
            notes="",
            meal_items=[base, changed],
        )
        standard, edited = meal.meal_items.all()
        self.assertEqual(standard.food_version_id, original.pk)
        self.assertEqual(edited.food_version_id, original.pk)
        self.assertFalse(standard.is_user_modified)
        self.assertTrue(edited.is_user_modified)
        self.assertEqual(standard.calories, original.calories * 4)
        self.assertEqual(edited.calories, Decimal("620"))
        self.assertEqual(FoodItem.objects.count(), 1)
        self.assertEqual(food.versions.count(), 1)
        self.assertEqual(original.evidence_records.count(), 1)

    def test_normalized_serving_definitions_reuse_the_same_public_version(self):
        from ..serializers import FoodDefinitionInputSerializer

        original = definition()
        original["natural_servings"] = [
            {"key": "small", "label": "Small", "weight_grams": "40"}
        ]
        food, first = publish_public_food(item=self.item, definition=original)
        incoming = deepcopy(original)
        incoming["natural_servings"] = [
            {"key": "small", "label": "  Small  ", "weight_grams": 40.0}
        ]
        # Exercise the API normalization boundary before the public version service.
        serializer = FoodDefinitionInputSerializer(
            data={k: v for k, v in incoming.items() if not k.startswith("estimation_")}
        )
        serializer.is_valid(raise_exception=True)

        repeated = create_food_version(
            food_item=food, definition=serializer.validated_data, created_by=None
        )

        self.assertEqual(repeated.pk, first.pk)
        self.assertEqual(repeated.natural_servings, original["natural_servings"])
        self.assertEqual(food.versions.count(), 1)

    def test_meal_adjustment_does_not_change_future_catalog_matches(self):
        food, version = self.publish()
        item = _catalog_food(version)
        item["nutrients"]["calories"] = "200"
        save_meal_draft(
            owner=self.user,
            meal=None,
            entry_date=date(2026, 11, 11),
            title="Adjusted meal",
            notes="",
            meal_items=[item],
        )
        for user in (
            self.user,
            get_user_model().objects.create_user(
                username="other-identity-owner", email="other-identity@example.com"
            ),
        ):
            resolution = resolve_catalog_matches(
                description="4 hash browns mcdonalds", user=user
            )
            match = resolution["matches"][0]
            self.assertEqual(match["food"].pk, food.pk)
            self.assertEqual(match["food"].current_version_id, version.pk)
            self.assertEqual(match["servings"], Decimal("4"))
