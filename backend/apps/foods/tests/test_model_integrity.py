"""Food ownership constraints, ingredient boundaries and immutable versions."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from ..models import (
    FoodIngredient,
    FoodItem,
    FoodItemVersion,
    FoodVersionEvidence,
)
from ..services import (
    create_food_item,
    create_food_version,
)
from .helpers import FoodModelFixtures, food_definition


class FoodModelIntegrityTests(FoodModelFixtures, TestCase):
    def test_new_private_food_requires_homemade_origin_and_explicit_visibility(self):
        private = FoodItem(
            name="Invalid",
            origin="restaurant",
            producer="Example",
            visibility="private",
            owner=self.user,
        )
        with self.assertRaises(ValidationError) as rejected:
            private.full_clean()
        self.assertIn("origin", rejected.exception.message_dict)
        missing = FoodItem(name="Invalid", origin="homemade", owner=self.user)
        with self.assertRaises(ValidationError) as rejected:
            missing.full_clean()
        self.assertIn("visibility", rejected.exception.message_dict)

    def test_private_food_requires_an_owner_at_database_level(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            FoodItem.objects.create(
                name="Ownerless food",
                origin="homemade",
                visibility=FoodItem.Visibility.PRIVATE,
            )

    def test_private_food_cannot_use_a_signature(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            FoodItem.objects.create(
                name="Personal fingerprint",
                origin="homemade",
                visibility=FoodItem.Visibility.PRIVATE,
                owner=self.user,
                signature="a" * 64,
            )

    def test_public_version_requires_confidence(self):
        public_food = FoodItem.objects.create(
            name="Public food",
            visibility=FoodItem.Visibility.PUBLIC,
        )
        version = FoodItemVersion.objects.create(
            food_item=public_food,
            version_number=1,
            serving_quantity=Decimal("1"),
            serving_unit=FoodItemVersion.ServingUnit.ITEM,
        )
        evidence_record = FoodVersionEvidence(
            food_version=version,
            signature="a" * 64,
            holistic_provenance=FoodVersionEvidence.Provenance.COMMUNITY_ESTIMATE,
            nutrient_provenance={"status": "unverified", "nutrients": {}},
            confidence_score=None,
        )

        with self.assertRaises(ValidationError):
            evidence_record.full_clean()

    def test_nutrient_provenance_is_required_in_python_and_database(self):
        food = create_food_item(
            name="Toast",
            visibility="private",
            origin="homemade",
            producer="",
            owner=self.user,
            definition=food_definition(),
            created_by=self.user,
        )
        row = food.current_version.preferred_evidence
        for blank in (None, {}, [], ""):
            with self.subTest(blank=blank):
                row.nutrient_provenance = blank
                with self.assertRaises(ValidationError) as error:
                    row.full_clean()
                self.assertIn("nutrient_provenance", error.exception.message_dict)
                with self.assertRaises(IntegrityError), transaction.atomic():
                    FoodVersionEvidence.objects.filter(pk=row.pk).update(
                        nutrient_provenance=blank
                    )

    def test_ingredient_validation_rejects_cycles(self):
        first = create_food_item(
            name="First food",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.user,
            definition=food_definition(),
            created_by=self.user,
        )
        second = create_food_item(
            name="Second food",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.user,
            definition=food_definition(),
            created_by=self.user,
        )
        FoodIngredient.objects.create(
            recipe=first.current_version,
            ingredient=second.current_version,
            servings=Decimal("1"),
        )
        reverse_ingredient = FoodIngredient(
            recipe=second.current_version,
            ingredient=first.current_version,
            servings=Decimal("1"),
        )

        with self.assertRaises(ValidationError):
            reverse_ingredient.full_clean()

    def test_public_composite_cannot_expose_a_private_ingredient(self):
        private_food = create_food_item(
            name="Private ingredient",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.user,
            definition=food_definition(confidence=None),
            created_by=self.user,
        )
        public_food = create_food_item(
            name="Shared composite",
            visibility=FoodItem.Visibility.PUBLIC,
            origin=FoodItem.Origin.GENERIC,
            producer="",
            owner=None,
            definition=food_definition(),
            created_by=self.user,
        )
        ingredient = FoodIngredient(
            recipe=public_food.current_version,
            ingredient=private_food.current_version,
            servings=Decimal("1"),
        )

        with self.assertRaises(ValidationError):
            ingredient.full_clean()

    def test_new_version_preserves_the_old_nutrient_values(self):
        food = create_food_item(
            name="Versioned food",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.user,
            definition=food_definition(calories="100"),
            created_by=self.user,
        )
        old_version = food.current_version

        new_version = create_food_version(
            food_item=food,
            definition=food_definition(calories="125"),
            created_by=self.user,
        )

        self.assertEqual(new_version.version_number, 2)
        self.assertEqual(food.current_version_id, new_version.id)
        self.assertEqual(
            old_version.calories,
            Decimal("100"),
        )
