"""Synthetic food definitions and fixture mixins without discoverable tests."""

from decimal import Decimal

from django.contrib.auth import get_user_model

from ..models import (
    FoodItem,
    FoodItemVersion,
    FoodVersionEvidence,
)
from ..services import (
    create_food_item,
    publish_public_food,
)

User = get_user_model()


def food_definition(*, calories="100", confidence="0.900", ingredients=None):
    return {
        "serving_quantity": Decimal("1"),
        "serving_unit": FoodItemVersion.ServingUnit.ITEM,
        "serving_label": "one item",
        "holistic_provenance": FoodVersionEvidence.Provenance.USER_ENTERED,
        "confidence_score": (Decimal(confidence) if confidence is not None else None),
        "nutrients": {"calories": Decimal(calories)},
        "sources": [],
        "ingredients": ingredients or [],
    }


def definition(
    calories="140",
    *,
    confidence="0.9",
    holistic_provenance="internal_ai_estimate",
    sources=None,
):
    return {
        "serving_quantity": Decimal("1"),
        "serving_unit": "item",
        "serving_label": "1 hash brown",
        "serving_weight_grams": Decimal("53"),
        "holistic_provenance": holistic_provenance,
        "confidence_score": Decimal(confidence),
        "nutrients": {"calories": Decimal(calories)},
        "sources": sources or [],
        "ingredients": [],
        "estimation_provider": "OpenAI",
        "estimation_model": "mock-model",
        "estimation_response_id": "mock-response",
    }


def source(url="https://www.mcdonalds.com/us/en-us/product/hash-browns.html"):
    return {
        "title": "Product information",
        "publisher": "McDonald's",
        "url": url,
        "retrieved_facts": {"retrieved": True, "nutrients": {"calories": "140"}},
    }


class FoodModelFixtures:
    def setUp(self):
        self.user = User.objects.create_user(
            username="owner",
            email="owner@example.com",
            password="owner-password",
        )


class FoodApiFixtures:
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
        self.public_food = create_food_item(
            name="Shared apple",
            visibility=FoodItem.Visibility.PUBLIC,
            origin=FoodItem.Origin.BRANDED,
            producer="Example Orchard",
            owner=None,
            definition={
                **food_definition(calories="95", confidence="0.990"),
                "holistic_provenance": FoodVersionEvidence.Provenance.OFFICIAL,
                "sources": [
                    {
                        "title": "Official apple data",
                        "publisher": "Example source",
                        "url": "https://example.com/apple",
                        "retrieved_facts": {
                            "retrieved": True,
                            "nutrients": {"calories": "95"},
                        },
                    }
                ],
            },
            created_by=self.owner,
        )
        self.private_food = create_food_item(
            name="Owner smoothie",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.owner,
            definition=food_definition(calories="210", confidence=None),
            created_by=self.owner,
        )
        self.other_food = create_food_item(
            name="Other private food",
            visibility=FoodItem.Visibility.PRIVATE,
            origin="homemade",
            producer="",
            owner=self.other_user,
            definition=food_definition(calories="300", confidence=None),
            created_by=self.other_user,
        )

    def private_food_payload(self, **overrides):
        payload = {
            "name": "Personal toast",
            "origin": FoodItem.Origin.HOMEMADE,
            "visibility": "private",
            "producer": "Example Bakery",
            "definition": {
                "serving_quantity": "1",
                "serving_unit": FoodItemVersion.ServingUnit.ITEM,
                "serving_label": "one slice",
                "holistic_provenance": FoodVersionEvidence.Provenance.USER_ENTERED,
                "confidence_score": None,
                "nutrients": {"calories": "80", "fiber": "0"},
                "sources": [],
                "ingredients": [],
            },
        }
        payload.update(overrides)
        return payload


class CanonicalIdentityFixtures:
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="identity-owner")
        self.item = {
            "name": "Hash Browns",
            "producer": "McDonald's",
            "origin": "restaurant",
        }

    def publish(self, *, item=None, **kwargs):
        return publish_public_food(
            item=item or self.item, definition=definition(**kwargs)
        )
