"""Nutrition completeness, source verification and immutable catalog lineage."""

from copy import deepcopy
from datetime import date
from decimal import Decimal
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.foods.models import FoodItem, FoodItemVersion
from apps.foods.serializers import FoodItemVersionSerializer
from apps.foods.services import create_food_item
from apps.meals.models import MealEntry
from apps.meals.serializers import MealItemSerializer
from apps.meals.services import replace_meal_items

from ..provider import (
    EstimatedMeal,
    EstimatedNutrients,
    EstimatedSource,
    EstimationProviderError,
    NutritionResearch,
    OpenAIMealEstimationProvider,
    RetrievedFacts,
)
from ..services import _public_estimate_items, create_proposal
from .helpers import URL, estimate, pizza, sdk_food, simple_ai_estimate, web_response


@override_settings(OPENAI_API_KEY="mock-only", OPENAI_MEAL_ESTIMATION_TIMEOUT=10)
class CatalogIntegrityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_user(
            username="owner", email="owner@example.com"
        )
        cls.other = get_user_model().objects.create_user(
            username="other", email="other@example.com"
        )

    def test_null_parent_or_ingredient_never_partially_publishes(self):
        for nested in (False, True):
            with self.subTest(nested=nested):
                item = pizza(ingredients=nested)
                target = item["ingredients"][0] if nested else item
                target["nutrients"] = {field: None for field in target["nutrients"]}
                with self.assertRaisesMessage(
                    EstimationProviderError, "no usable nutrition"
                ):
                    _public_estimate_items(estimate(item))
                self.assertEqual(FoodItem.objects.count(), 0)

    def test_zero_and_partial_nutrition_remain_valid(self):
        for calories in ("0", "710"):
            result = _public_estimate_items(
                estimate(simple_ai_estimate(calories=calories)["meal_items"][0])
            )
            self.assertEqual(
                Decimal(result[0]["nutrients"]["calories"]), Decimal(calories)
            )
            self.assertIsNone(result[0]["nutrients"]["fiber"])

    def test_other_public_publication_paths_reject_empty_definitions(self):
        with self.assertRaisesMessage(ValidationError, "usable nutrition"):
            create_food_item(
                name="Empty cheese",
                visibility="public",
                origin="generic",
                producer="",
                owner=None,
                created_by=None,
                definition={
                    "serving_quantity": Decimal("1"),
                    "serving_unit": "item",
                    "holistic_provenance": "internal_ai_estimate",
                    "confidence_score": Decimal(".8"),
                    "nutrients": {"calories": None},
                },
            )
        self.assertEqual(FoodItem.objects.count(), 0)

    def test_new_evidence_is_distinct_on_an_unchanged_definition(self):
        raw = pizza()
        raw["sources"] = []
        first = _public_estimate_items(estimate(raw))[0]
        verified = _public_estimate_items(estimate(pizza()))[0]
        self.assertEqual(first["food_version_id"], verified["food_version_id"])
        version = FoodItemVersion.objects.get(pk=first["food_version_id"])
        self.assertEqual(version.evidence_records.count(), 2)
        self.assertEqual(
            version.original_evidence.holistic_provenance, "internal_ai_estimate"
        )
        self.assertEqual(
            version.preferred_evidence.holistic_provenance, "internal_ai_estimate"
        )
        self.assertNotIn("confidence", version.preferred_evidence.nutrient_provenance)
        self.assertNotIn("status", version.preferred_evidence.nutrient_provenance)
        self.assertEqual(verified["nutrient_provenance"]["confidence"]["model"], 0.98)
        self.assertEqual(verified["source_kind"], "official_verified")
        self.assertEqual(verified["holistic_provenance"], "internal_ai_estimate")
        self.assertEqual(verified["nutrient_provenance"]["status"], "official_verified")
        replay = _public_estimate_items(estimate(pizza()))[0]
        self.assertEqual(replay["nutrient_provenance"], verified["nutrient_provenance"])
        self.assertEqual(version.evidence_records.count(), 2)
        again = pizza()
        again["confidence_score"] = "0.7"
        again["sources"][0]["retrieved_facts"]["retrieval_response_id"] = (
            "different_request"
        )
        self.assertEqual(
            _public_estimate_items(estimate(again))[0]["food_version_id"],
            verified["food_version_id"],
        )

    def test_returned_source_without_tool_retrieval_cannot_verify(self):
        item = sdk_food(pizza()).model_copy(update={"producer": ""})
        source = EstimatedSource(
            title="Claimed label",
            publisher="Costco",
            url=URL,
            is_official=True,
            retrieved_facts=RetrievedFacts(
                product_name=item.name,
                brand="",
                region="US",
                serving_label="1 slice",
                serving_unit="item",
                serving_weight_grams=300,
                nutrients=EstimatedNutrients(calories=710),
            ),
        )
        item.sources = [source]
        for urls, status in (
            (["https://www.costco.com/unrelated"], "completed"),
            ([URL], "failed"),
        ):
            with self.subTest(status=status):
                client = Mock()
                client.responses.parse.return_value = web_response(
                    EstimatedMeal(
                        title="Pizza", confidence_score=0.99, meal_items=[item]
                    ),
                    urls=urls,
                    status=status,
                )
                result = OpenAIMealEstimationProvider(client=client).estimate("pizza")[
                    "meal_items"
                ][0]
                self.assertEqual(result["holistic_provenance"], "internal_ai_estimate")
                self.assertFalse(result["sources"][0]["retrieved_facts"]["retrieved"])
                self.assertEqual(
                    result["nutrient_provenance"]["research_status"],
                    "failed" if status == "failed" else "no_source_found",
                )

    def test_official_parent_and_inferred_child_survive_publication_reuse_and_diary(
        self,
    ):
        item = _public_estimate_items(estimate(pizza(ingredients=True)))[0]
        self.assertEqual(item["holistic_provenance"], "internal_ai_estimate")
        self.assertEqual(item["source_kind"], "official_verified")
        self.assertEqual(
            item["nutrient_provenance"]["status"], "source_backed_ai_ingredients"
        )
        self.assertEqual(item["nutrients"]["calories"], "710")
        self.assertEqual(
            item["ingredients"][0]["holistic_provenance"], "internal_ai_estimate"
        )
        self.assertEqual(item["nutrient_provenance"]["confidence"]["combined"], 0.5)
        with patch("apps.estimates.services.get_estimation_provider") as provider:
            proposal = create_proposal(
                owner=self.other,
                original_description="Cheese Pizza Slice from Costco Food Court",
                entry_date=date(2026, 11, 11),
            )
        provider.assert_not_called()
        self.assertEqual(
            proposal.meal_items[0]["food_version_id"], item["food_version_id"]
        )
        version = FoodItemVersion.objects.get(pk=item["food_version_id"])
        catalog = FoodItemVersionSerializer(version).data
        self.assertTrue(catalog["sources"][0]["is_official"])
        self.assertEqual(
            catalog["nutrient_provenance"]["status"], "source_backed_ai_ingredients"
        )
        meal = MealEntry.objects.create(
            owner=self.owner, entry_date=date(2026, 11, 11), title="Pizza"
        )
        replace_meal_items(
            meal_entry=meal,
            item_inputs=[
                {
                    "food_item": version.food_item,
                    "servings": Decimal("2"),
                    "position": 0,
                }
            ],
        )
        saved = meal.meal_items.get()
        self.assertEqual(saved.calories, Decimal("1420"))
        self.assertEqual(
            MealItemSerializer(saved).data["sources"][0]["retrieved_facts"][
                "nutrients"
            ]["calories"],
            "710",
        )
        self.assertEqual(
            saved.ingredient_snapshot[0]["nutrient_provenance"]["status"],
            "internal_ai_estimate",
        )

    def test_source_product_brand_region_serving_and_unretrieved_mismatches(self):
        for field, value in (
            ("product_name", "Frozen Pizza"),
            ("brand", "Other Brand"),
            ("region", "UK"),
            ("serving_label", "whole pizza"),
            ("serving_unit", "g"),
            ("serving_quantity", "2"),
            ("serving_weight_grams", "600"),
            ("retrieved", False),
        ):
            with self.subTest(field=field):
                item = pizza()
                item["sources"][0]["retrieved_facts"][field] = value
                result = _public_estimate_items(estimate(item))[0]
                self.assertEqual(result["holistic_provenance"], "internal_ai_estimate")

    def test_partial_source_coverage_does_not_verify_sugar_or_fiber(self):
        item = pizza()
        item["nutrients"].update(sugar="3", fiber="2")
        result = _public_estimate_items(estimate(item))[0]
        self.assertEqual(result["holistic_provenance"], "internal_ai_estimate")
        self.assertEqual(
            result["nutrient_provenance"]["status"], "partially_source_backed"
        )
        self.assertEqual(
            result["nutrient_provenance"]["nutrients"]["calories"]["status"],
            "official_verified",
        )
        self.assertEqual(
            result["nutrient_provenance"]["nutrients"]["sugar"]["status"],
            "internal_ai_estimate",
        )
        self.assertEqual(
            result["nutrient_provenance"]["nutrients"]["fiber"]["status"],
            "internal_ai_estimate",
        )

    def test_high_confidence_or_url_alone_never_verifies(self):
        item = pizza()
        item["holistic_provenance"] = "official"
        item["confidence_score"] = "0.999"
        item["sources"][0].pop("retrieved_facts")
        result = _public_estimate_items(estimate(item))[0]
        self.assertEqual(result["holistic_provenance"], "internal_ai_estimate")
        self.assertEqual(result["sources"], [])

    def test_user_edit_clears_verification_but_retains_immutable_lineage(self):
        version_item = _public_estimate_items(estimate(pizza(ingredients=True)))[0]
        with patch("apps.estimates.services.get_estimation_provider"):
            proposal = create_proposal(
                owner=self.owner,
                original_description="Cheese Pizza Slice from Costco Food Court",
                entry_date=date(2026, 11, 11),
            )
        before = deepcopy(proposal.revisions.get().meal_items)
        client = APIClient()
        client.force_authenticate(self.owner)
        unchanged = client.patch(
            f"/api/meal-proposals/{proposal.pk}/",
            {"meal_items": proposal.meal_items},
            format="json",
        )
        self.assertEqual(unchanged.status_code, 200)
        self.assertEqual(
            unchanged.data["meal_items"][0]["holistic_provenance"],
            "internal_ai_estimate",
        )
        self.assertEqual(
            unchanged.data["meal_items"][0]["nutrient_provenance"]["status"],
            "source_backed_ai_ingredients",
        )
        edited = deepcopy(unchanged.data["meal_items"])
        edited[0]["ingredients"][0]["nutrients"]["calories"] = "300"
        edited[0]["nutrient_provenance"] = {"status": "official_verified"}
        response = client.patch(
            f"/api/meal-proposals/{proposal.pk}/", {"meal_items": edited}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["meal_items"][0]["holistic_provenance"],
            "user_modified_estimate",
        )
        self.assertEqual(response.data["meal_items"][0]["nutrients"]["calories"], "300")
        self.assertEqual(
            response.data["meal_items"][0]["nutrient_provenance"]["status"],
            "user_modified_estimate",
        )
        self.assertEqual(
            proposal.revisions.order_by("revision_number").first().meal_items, before
        )
        self.assertEqual(
            FoodItemVersion.objects.get(pk=version_item["food_version_id"]).calories,
            Decimal("710"),
        )

    def test_costco_pizza_gets_targeted_search_and_retains_exact_source(self):
        food = sdk_food(pizza())
        source = EstimatedSource(
            title="Costco nutrition",
            publisher="Costco",
            url=URL,
            is_official=True,
            retrieved_facts=RetrievedFacts(
                product_name=food.name,
                brand=food.producer,
                region="US",
                serving_label="1 slice",
                serving_quantity=1,
                serving_unit="item",
                serving_weight_grams=300,
                nutrients=EstimatedNutrients(calories=710),
            ),
        )
        muffin = food.model_copy(
            update={
                "name": "Chocolate Muffin",
                "sources": [
                    source.model_copy(
                        update={
                            "retrieved_facts": source.retrieved_facts.model_copy(
                                update={"product_name": "Chocolate Muffin"}
                            )
                        }
                    )
                ],
            }
        )
        client = Mock()
        client.responses.parse.side_effect = [
            web_response(
                EstimatedMeal(
                    title="Costco Pizza & Muffin",
                    confidence_score=0.9,
                    meal_items=[food, muffin],
                ),
                urls=[URL],
            ),
            web_response(NutritionResearch(sources=[source]), urls=[URL]),
        ]
        result = OpenAIMealEstimationProvider(client=client).estimate(
            "Costco Pizza + some chocolate muffins"
        )
        self.assertEqual(client.responses.parse.call_count, 2)
        research = client.responses.parse.call_args.kwargs
        self.assertEqual(research["tool_choice"], "required")
        self.assertIn("Cheese Pizza Slice", research["input"][1]["content"])
        self.assertNotIn("Chocolate Muffin", research["input"][1]["content"])
        self.assertEqual(
            result["meal_items"][0]["nutrient_provenance"]["research_status"], "found"
        )
        self.assertEqual(
            result["meal_items"][0]["holistic_provenance"], "internal_ai_estimate"
        )
        self.assertEqual(result["meal_items"][0]["source_kind"], "official_verified")
        self.assertEqual(result["meal_items"][0]["sources"][0]["url"], URL)
        self.assertEqual(
            result["meal_items"][1]["sources"][0]["retrieved_facts"]["product_name"],
            "Chocolate Muffin",
        )

    def test_retrieval_failure_distinct_from_no_source_and_fallback_kept(self):
        food = sdk_food(pizza())
        for research_result, status in (
            (web_response(NutritionResearch()), "no_source_found"),
            (RuntimeError("offline"), "failed"),
        ):
            client = Mock()
            client.responses.parse.side_effect = [
                web_response(
                    EstimatedMeal(
                        title="Pizza", confidence_score=0.9, meal_items=[food]
                    )
                ),
                research_result,
            ]
            result = OpenAIMealEstimationProvider(client=client).estimate(
                "Costco pizza"
            )["meal_items"][0]
            self.assertEqual(result["nutrient_provenance"]["research_status"], status)
            self.assertEqual(result["holistic_provenance"], "internal_ai_estimate")
            self.assertEqual(result["nutrients"]["calories"], 710)
