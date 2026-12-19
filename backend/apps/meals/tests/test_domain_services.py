"""Direct diary services preserve ownership and catalog authorization."""

import ast
from datetime import date
from decimal import Decimal
from pathlib import Path

from django.test import SimpleTestCase, TestCase
from rest_framework.exceptions import PermissionDenied, ValidationError

from .. import services
from ..models import MealEntry
from .helpers import MealEntryFixtures


class MealDomainServiceTests(MealEntryFixtures, TestCase):
    def inputs(self, food):
        return {
            "entry_date": date(2026, 11, 15),
            "title": "Lunch",
            "meal_items": [
                {"food_item": food, "servings": Decimal("1"), "position": 0}
            ],
        }

    def test_direct_create_rejects_foreign_private_food_without_writes(self):
        with self.assertRaises(ValidationError):
            services.create_meal(self.owner, self.inputs(self.other_food))
        self.assertFalse(MealEntry.objects.exists())

    def test_delete_rechecks_the_locked_row_after_a_concurrent_update(self):
        original = services.create_meal(self.owner, self.inputs(self.apple))
        services.update_meal(self.owner, original, {"notes": "Added later"})
        with self.assertRaises(services.StaleMealEntry):
            services.delete_meal(self.owner, original)
        original.refresh_from_db()
        self.assertEqual(original.notes, "Added later")

    def test_direct_update_and_delete_require_current_owner(self):
        meal = services.create_meal(self.owner, self.inputs(self.apple))
        self.assertEqual(meal.meal_items.get().food_version.food_item_id, self.apple.pk)
        for operation, args in (
            (services.update_meal, ({"title": "Foreign"},)),
            (services.delete_meal, ()),
        ):
            with self.assertRaises(PermissionDenied):
                operation(self.other_user, meal, *args)
        meal.refresh_from_db()
        self.assertEqual(meal.title, "Lunch")
        self.assertEqual(meal.meal_items.count(), 1)


class DomainServiceDependencyTests(SimpleTestCase):
    def test_domain_service_imports_are_acyclic_including_lazy_imports(self):
        apps = Path(services.__file__).resolve().parents[1]
        graph = {}
        for source in apps.glob("*/services.py"):
            module = f"apps.{source.parent.name}.services"
            dependencies = set()
            for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module:
                    dependencies.add(node.module)
                    dependencies.update(
                        f"{node.module}.{name.name}" for name in node.names
                    )
                elif isinstance(node, ast.Import):
                    dependencies.update(name.name for name in node.names)
            graph[module] = dependencies

        def visit(module, ancestors):
            self.assertNotIn(
                module, ancestors, f"Cyclic services: {ancestors} -> {module}"
            )
            for dependency in graph[module] & graph.keys():
                visit(dependency, (*ancestors, module))

        for module in graph:
            visit(module, ())
