"""Direct domain entrypoints enforce catalog privacy and shared immutability."""

from decimal import Decimal

from django.test import TestCase
from rest_framework.exceptions import PermissionDenied, ValidationError

from .. import services
from ..models import FoodItem
from .helpers import FoodApiFixtures, food_definition


class FoodDomainServiceTests(FoodApiFixtures, TestCase):
    def test_direct_mutations_recheck_owner_even_for_staff(self):
        self.owner.is_staff = True
        self.owner.save()
        for food in (self.public_food, self.other_food):
            with self.assertRaises(PermissionDenied):
                services.update_private_food(self.owner, food, {"name": "Changed"})
            with self.assertRaises(PermissionDenied):
                services.archive_private_food(self.owner, food)
            food.refresh_from_db()
            self.assertIsNone(food.archived_at)
            self.assertNotEqual(food.name, "Changed")

    def test_direct_create_rejects_foreign_private_ingredients_atomically(self):
        count = FoodItem.objects.count()
        with self.assertRaises(ValidationError):
            services.create_manual_food(
                self.owner,
                {
                    "name": "Private recipe",
                    "origin": "generic",
                    "producer": "",
                    "definition": food_definition(
                        ingredients=[
                            {
                                "food_item": self.other_food,
                                "servings": Decimal("1"),
                                "position": 0,
                            }
                        ]
                    ),
                },
            )
        self.assertEqual(FoodItem.objects.count(), count)

    def test_query_and_mutation_recheck_archive_state(self):
        services.archive_private_food(self.owner, self.private_food)
        self.assertFalse(
            services.foods_for(self.owner).filter(pk=self.private_food.pk).exists()
        )
        with self.assertRaises(PermissionDenied):
            services.update_private_food(
                self.owner, self.private_food, {"name": "Resurrected"}
            )
