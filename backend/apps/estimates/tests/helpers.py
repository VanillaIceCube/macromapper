"""Synthetic food, provider and proposal fixtures shared by behavior tests."""

from decimal import Decimal
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.foods.evidence import estimate_evidence
from apps.foods.models import FoodItem, FoodItemVersion, FoodVersionEvidence
from apps.foods.nutrients import NUTRIENT_FIELDS
from apps.foods.services import create_food_item

from ..provider import (
    EstimatedFood,
)


def public_food(
    *,
    name,
    producer="",
    origin="generic",
    ingredients=None,
    holistic_provenance=FoodVersionEvidence.Provenance.OFFICIAL,
    confidence="0.990",
):
    return create_food_item(
        name=name,
        visibility=FoodItem.Visibility.PUBLIC,
        origin=origin,
        producer=producer,
        owner=None,
        definition={
            "serving_quantity": Decimal("1"),
            "serving_unit": FoodItemVersion.ServingUnit.ITEM,
            "serving_label": "one item",
            "holistic_provenance": holistic_provenance,
            "confidence_score": Decimal(confidence),
            "nutrients": {
                "calories": Decimal("100"),
                "protein": Decimal("10"),
                "carbohydrates": Decimal("5"),
                "fat": Decimal("4"),
            },
            "sources": [
                {
                    "title": f"{name} nutrition",
                    "publisher": producer or "Example source",
                    "retrieved_facts": {
                        "retrieved": True,
                        "nutrients": {"calories": "100"},
                    },
                    "url": f"https://example.com/{name.lower().replace(' ', '-')}",
                }
            ],
            "ingredients": ingredients or [],
        },
        created_by=None,
    )


def ai_estimate():
    source = {
        "title": "Restaurant nutrition",
        "publisher": "Example Restaurant",
        "url": "https://example.com/nutrition",
        "accessed_on": None,
        "is_official": True,
    }
    ingredient_nutrients = {
        "calories": "200",
        "protein": "12",
        "carbohydrates": "20",
        "fat": "8",
        "fiber": None,
        "sugar": None,
        "sodium": "300",
        "cholesterol": None,
    }
    ingredient = {
        "key": "ai-0.0",
        "food_item_id": None,
        "food_version_id": None,
        "name": "Burger patty",
        "producer": "Example Restaurant",
        "origin": "restaurant",
        "servings": "2",
        "serving_quantity": "1",
        "serving_unit": "item",
        "serving_label": "one patty",
        "holistic_provenance": "internal_ai_estimate",
        "source_kind": "internal_ai_estimate",
        "confidence_score": "0.800",
        "nutrients": ingredient_nutrients,
        "sources": [source],
        "ingredients": [],
    }
    return {
        "title": "Estimated burger",
        "confidence_score": Decimal("0.800"),
        "estimation_provider": "OpenAI",
        "estimation_model": "gpt-test",
        "estimation_response_id": "resp_test",
        "meal_items": [
            {
                "key": "ai-0",
                "food_item_id": None,
                "food_version_id": None,
                "name": "Restaurant burger",
                "producer": "Example Restaurant",
                "origin": "restaurant",
                "servings": "1",
                "serving_quantity": "1",
                "serving_unit": "item",
                "serving_label": "one burger",
                "holistic_provenance": "internal_ai_estimate",
                "source_kind": "internal_ai_estimate",
                "confidence_score": "0.800",
                "nutrients": {field: "0" for field in NUTRIENT_FIELDS},
                "sources": [source],
                "ingredients": [ingredient],
            }
        ],
    }


def simple_ai_estimate(*, name="Apple", calories="95"):
    estimate = ai_estimate()
    estimate["title"] = name
    item = estimate["meal_items"][0]
    item.update(
        {
            "name": name,
            "producer": "",
            "origin": "generic",
            "servings": "1",
            "serving_label": f"one {name.lower()}",
            "serving_weight_grams": "182",
            "serving_volume_ml": None,
            "nutrients": {
                field: calories if field == "calories" else None
                for field in NUTRIENT_FIELDS
            },
            "ingredients": [],
        }
    )
    return estimate


URL = "https://www.costco.com/food-court-nutrition.pdf"


def pizza(*, ingredients=False):
    item = simple_ai_estimate(name="Cheese Pizza Slice", calories="710")["meal_items"][
        0
    ]
    item.update(
        producer="Costco Food Court",
        origin="restaurant",
        region="US",
        serving_label="1 slice",
        serving_weight_grams="300",
        confidence_score="0.98",
    )
    item["sources"] = [
        {
            "title": "Costco Food Court nutrition",
            "publisher": "Costco",
            "url": URL,
            "is_official": True,
            "retrieved_facts": {
                "retrieved": True,
                "product_name": item["name"],
                "brand": item["producer"],
                "region": "US",
                "serving_label": "1 slice",
                "serving_quantity": "1",
                "serving_unit": "item",
                "serving_weight_grams": "300",
                "nutrients": {"calories": "710"},
            },
        }
    ]
    if ingredients:
        child = simple_ai_estimate(name="Pizza crust", calories="400")["meal_items"][0]
        child["key"] = "crust"
        child["sources"] = []
        child["confidence_score"] = "0.5"
        item["ingredients"] = [child]
    item["nutrient_provenance"] = estimate_evidence(item, research_status="found")
    return item


def estimate(item):
    return {**simple_ai_estimate(), "meal_items": [item]}


def sdk_food(item):
    return EstimatedFood(
        **{
            key: value
            for key, value in item.items()
            if key in EstimatedFood.model_fields
            and key not in {"sources", "ingredients"}
        },
        sources=[],
        ingredients=[],
    )


def web_response(parsed, *, urls=(), status="completed"):
    return SimpleNamespace(
        id="mock_response",
        output_parsed=parsed,
        output=[
            {
                "type": "web_search_call",
                "status": status,
                "action": {"type": "search", "sources": [{"url": url} for url in urls]},
            }
        ],
    )


class ProposalFixtures:
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="owner", email="owner@example.com", password="secret-pass"
        )
        self.other_user = get_user_model().objects.create_user(
            username="other", email="other@example.com", password="secret-pass"
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)
