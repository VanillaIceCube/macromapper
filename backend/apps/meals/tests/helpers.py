"""Synthetic meal definitions and owner-scoped diary fixtures."""

from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework import status

from apps.foods.models import FoodItem, FoodItemVersion, FoodVersionEvidence
from apps.foods.services import (
    create_food_item,
)

User = get_user_model()


def definition(*, calories="100", protein="5", ingredients=None):
    return {
        "serving_quantity": Decimal("1"),
        "serving_unit": FoodItemVersion.ServingUnit.ITEM,
        "serving_label": "one item",
        "holistic_provenance": FoodVersionEvidence.Provenance.USER_ENTERED,
        "confidence_score": None,
        "nutrients": {
            "calories": Decimal(calories),
            "protein": Decimal(protein),
        },
        "sources": [],
        "ingredients": ingredients or [],
    }


class MealEntryFixtures:
    def setUp(self):
        self.owner = User.objects.create_user(
            username="owner",
            email="owner@example.com",
            password="owner-password",
        )
        self.other_user = User.objects.create_user(
            username="other",
            email="other@example.com",
            password="other-password",
        )
        self.apple = create_food_item(
            name="Apple",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.owner,
            definition=definition(calories="95", protein="0.5"),
            created_by=self.owner,
        )
        self.toast = create_food_item(
            name="Toast",
            visibility=FoodItem.Visibility.PUBLIC,
            origin=FoodItem.Origin.BRANDED,
            producer="Example Bakery",
            owner=None,
            definition={
                **definition(calories="80", protein="3"),
                "holistic_provenance": FoodVersionEvidence.Provenance.OFFICIAL,
                "confidence_score": Decimal("0.990"),
            },
            created_by=self.owner,
        )
        self.other_food = create_food_item(
            name="Private pear",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.other_user,
            definition=definition(),
            created_by=self.other_user,
        )

    def payload(self, **overrides):
        payload = {
            "entry_date": "2026-08-16",
            "title": "Breakfast",
            "notes": "Before work",
            "meal_items": [
                {"food_item_id": self.apple.id, "servings": "2", "position": 0},
                {"food_item_id": self.toast.id, "servings": "1", "position": 1},
            ],
        }
        payload.update(overrides)
        return payload

    def create_meal(self, **overrides):
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(
            "/api/meal-entries/", self.payload(**overrides), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        return response
