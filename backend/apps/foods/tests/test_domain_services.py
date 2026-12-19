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

    def private_recipe(self, *foods):
        ingredients = [
            {"food_item": food, "servings": Decimal("1"), "position": i}
            for i, food in enumerate(foods)
        ]
        return self.private_food_payload(
            definition=food_definition(ingredients=ingredients)
        )

    def test_direct_create_rejects_foreign_private_ingredients_atomically(self):
        count = FoodItem.objects.count()
        recipe = self.private_recipe(self.public_food, self.other_food)
        with self.assertRaises(ValidationError) as error:
            services.create_manual_food(self.owner, recipe)
        self.assertIn("ingredients", error.exception.detail["definition"])
        self.assertEqual(FoodItem.objects.count(), count)

    def test_recipe_checks_access_to_all_ingredients_in_one_query(self):
        recipe = self.private_recipe(self.public_food, self.private_food)
        with self.assertNumQueries(1):
            services.validate_food_data(self.owner, recipe)

    def test_query_and_mutation_recheck_archive_state(self):
        services.archive_private_food(self.owner, self.private_food)
        self.assertFalse(
            services.foods_for(self.owner).filter(pk=self.private_food.pk).exists()
        )
        with self.assertRaises(PermissionDenied):
            services.update_private_food(
                self.owner, self.private_food, {"name": "Resurrected"}
            )
