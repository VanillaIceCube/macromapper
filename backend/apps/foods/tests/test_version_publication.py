"""Version reuse, verification coverage and deterministic current versions."""

from copy import deepcopy
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.estimates.services import (
    _public_estimate_items,
)

from ..models import (
    FoodItem,
    FoodItemVersion,
)
from ..services import (
    create_food_version,
    foods_for,
    publish_public_food,
)
from .helpers import (
    CanonicalIdentityFixtures,
    definition,
    source,
)


class FoodVersionPublicationTests(CanonicalIdentityFixtures, TestCase):
    def test_new_citations_require_retrieval_and_a_known_nutrient(self):
        food, version = self.publish()
        for facts in (
            {},
            {"retrieved": False, "nutrients": {"protein": 10}},
            {"retrieved": True, "product_name": "Hash brown"},
            {"retrieved": True, "nutrients": {"protein": None, "other": 3}},
            {"retrieved": True, "nutrients": {"calories": -1}},
            {"retrieved": True, "nutrients": {"fat": "NaN"}},
            {"retrieved": True, "nutrients": []},
        ):
            with self.subTest(facts=facts), self.assertRaises(ValidationError) as error:
                self.publish(sources=[{**source(), "retrieved_facts": facts}])
            self.assertIn("retrieved_facts", error.exception.message_dict)
        self.assertEqual(food.versions.count(), 1)
        self.assertEqual(version.evidence_records.count(), 1)
        self.assertFalse(version.sources)

    def test_publication_discards_unsupported_links_and_keeps_measured_zero(self):
        from apps.estimates.tests.helpers import simple_ai_estimate

        estimate = simple_ai_estimate()
        estimate["meal_items"][0]["sources"] = [
            {**source("https://example.com/missing"), "retrieved_facts": {}},
            {
                **source("https://example.com/unread"),
                "retrieved_facts": {"retrieved": False, "nutrients": {"protein": 10}},
            },
            {
                **source("https://example.com/label"),
                "retrieved_facts": {"retrieved": True, "nutrients": {"protein": 0}},
            },
        ]
        item = _public_estimate_items(estimate)[0]
        version = FoodItemVersion.objects.get(pk=item["food_version_id"])
        saved = version.original_evidence.sources.get()
        self.assertEqual(saved.url, "https://example.com/label")
        self.assertEqual(Decimal(saved.retrieved_facts["nutrients"]["protein"]), 0)
        self.assertEqual(item["nutrient_provenance"]["status"], "internal_ai_estimate")

    def test_replaying_citations_in_another_order_is_the_same_observation(self):
        sources = [source(), source("https://example.com/other")]
        food, original = self.publish(sources=sources)
        _, replay = self.publish(sources=list(reversed(sources)))
        self.assertEqual(original.pk, replay.pk)
        self.assertEqual(food.versions.count(), 1)
        self.assertEqual(replay.evidence_records.get().sources.count(), 2)
        with self.assertRaisesMessage(ValidationError, "only once"):
            self.publish(sources=[source(), source()])
        self.assertEqual(original.evidence_records.count(), 1)

    def test_equivalent_definition_reuses_version_and_preserves_estimate_evidence(self):
        food, original = self.publish(confidence="0.8", sources=[source()])
        _, repeated = self.publish(
            confidence="0.95",
            sources=[source(), source("https://example.com/independent-nutrition")],
        )
        self.assertEqual(original.pk, repeated.pk)
        self.assertEqual(food.versions.count(), 1)
        self.assertEqual(len(repeated.sources), 2)
        self.assertEqual(repeated.evidence_records.count(), 2)
        original.refresh_from_db()
        self.assertEqual(original.original_evidence.confidence_score, Decimal("0.8"))

    def test_catalog_keeps_first_attribution_without_loading_every_observation(self):
        food, original = self.publish()
        later = definition(confidence="0.99")
        later.update(
            estimation_model="later-model", estimation_response_id="later-response"
        )
        _, repeat = publish_public_food(item=self.item, definition=later)
        self.assertEqual(original.pk, repeat.pk)
        self.publish(confidence="0.5")
        self.publish(item={**self.item, "name": "Another food"})
        with self.assertNumQueries(3):
            catalog = {row.pk: row.current_version for row in foods_for(self.user)}
            self.assertEqual(len(catalog), 2)
            self.assertEqual(
                catalog[food.pk].original_evidence.estimation_model, "mock-model"
            )
            self.assertEqual(
                catalog[food.pk].original_evidence.estimation_response_id,
                "mock-response",
            )
        self.assertEqual(len(catalog[food.pk].catalog_evidence_records), 2)
        self.assertEqual(catalog[food.pk].evidence_records.count(), 3)

    def test_incomplete_ingredient_does_not_create_a_version(self):
        recipe = FoodItem.objects.create(
            name="Recipe", owner=self.user, origin="homemade", visibility="private"
        )
        ingredient = FoodItem.objects.create(name="Flour", visibility="public")
        data = definition()
        data["ingredients"] = [{"food_item": ingredient, "servings": 1}]
        with self.assertRaisesMessage(
            ValidationError, "Flour has no current definition"
        ):
            create_food_version(food_item=recipe, definition=data, created_by=self.user)
        self.assertFalse(recipe.versions.exists())

    def test_invalid_model_rejected_even_when_reusing_version(self):
        _, original = self.publish()
        invalid = {**definition(), "estimation_model": "x" * 121}
        with self.assertRaises(ValidationError) as error:
            publish_public_food(item=self.item, definition=invalid)
        self.assertIn("estimation_model", error.exception.message_dict)
        self.assertEqual(original.evidence_records.count(), 1)

    def test_publication_merges_ordinary_citations_without_splitting_versions(self):
        from apps.estimates.tests.helpers import simple_ai_estimate

        estimate = simple_ai_estimate(name="Synthetic fruit")
        item = estimate["meal_items"][0]
        item["region"] = "US"
        item["sources"] = [
            {
                "title": "Ordinary citation",
                "publisher": "Example",
                "url": "https://example.com/nutrition-one",
                "is_official": False,
                "retrieved_facts": {"retrieved": True, "nutrients": {"protein": 0}},
            }
        ]
        original_item = _public_estimate_items(estimate)[0]
        item["sources"].append(
            {
                "title": "Another citation",
                "publisher": "Example",
                "url": "https://example.com/nutrition-two",
                "is_official": False,
                "retrieved_facts": {"retrieved": True, "nutrients": {"protein": 0}},
            }
        )

        repeated_item = _public_estimate_items(estimate)[0]

        self.assertEqual(repeated_item["food_item_id"], original_item["food_item_id"])
        self.assertEqual(
            repeated_item["food_version_id"], original_item["food_version_id"]
        )
        version = FoodItemVersion.objects.get(pk=original_item["food_version_id"])
        self.assertEqual(version.food_item.versions.count(), 1)
        self.assertEqual(len(version.sources), 2)
        self.assertEqual(version.evidence_records.count(), 2)
        recorded_sources = [
            list(entry.sources.all()) for entry in version.evidence_records.all()
        ]
        self.assertEqual(sorted(len(sources) for sources in recorded_sources), [1, 2])
        self.assertTrue(
            all(
                reference.is_official is False
                and Decimal(reference.retrieved_facts["nutrients"]["protein"]) == 0
                for reference in version.sources
            )
        )

        # A first-party flag is retained as new immutable source content, but a
        # bare flag still cannot establish verified nutrient coverage.
        item["sources"][0]["is_official"] = True
        first_party_item = _public_estimate_items(estimate)[0]
        self.assertEqual(
            first_party_item["food_item_id"], original_item["food_item_id"]
        )
        self.assertEqual(
            first_party_item["food_version_id"], original_item["food_version_id"]
        )
        self.assertEqual(
            first_party_item["nutrient_provenance"]["status"], "internal_ai_estimate"
        )
        self.assertIs(
            version.original_evidence.sources.get(
                url=item["sources"][0]["url"]
            ).is_official,
            False,
        )

        item["sources"][0]["retrieved_facts"] = {
            "retrieved": True,
            "retrieval_response_id": "retrieved-fruit",
            "product_name": item["name"],
            "brand": "",
            "region": "US",
            "serving_quantity": item["serving_quantity"],
            "serving_unit": item["serving_unit"],
            "serving_label": item["serving_label"],
            "serving_weight_grams": item["serving_weight_grams"],
            "nutrients": {"calories": item["nutrients"]["calories"]},
        }
        verified_item = _public_estimate_items(estimate)[0]
        self.assertEqual(verified_item["food_item_id"], original_item["food_item_id"])
        self.assertEqual(
            verified_item["food_version_id"], first_party_item["food_version_id"]
        )
        self.assertEqual(
            verified_item["nutrient_provenance"]["status"], "official_verified"
        )

    def test_official_evidence_wins_over_more_recent_high_confidence_ai(self):
        food, official = self.publish(
            holistic_provenance="official", confidence="0.8", sources=[source()]
        )
        _, ai = self.publish(calories="142", confidence="1", sources=[source()])
        food.refresh_from_db()
        self.assertNotEqual(official.pk, ai.pk)
        self.assertEqual(food.current_version_id, official.pk)

    def test_verified_evidence_reuses_version_and_preserves_both_retrievals(self):
        original_definition = definition(
            holistic_provenance="official", confidence="1", sources=[source()]
        )
        food, original = publish_public_food(
            item=self.item, definition=original_definition
        )
        verified_definition = deepcopy(original_definition)
        verified_definition["confidence_score"] = Decimal("0.5")
        verified_definition["nutrient_provenance"] = {
            "status": "official_verified",
            "research_status": "found",
            "region": "US",
            "nutrients": {
                "calories": {
                    "status": "official_verified",
                    "source_urls": [source()["url"]],
                }
            },
            "confidence": {"model": 0.5, "combined": 0.5, "evidence": None},
        }
        verified_definition["sources"][0].update(
            is_official=True,
            retrieved_facts={
                "retrieved": True,
                "retrieval_response_id": "retrieval-first",
                "product_name": "Hash Browns",
                "brand": "McDonald's",
                "region": "US",
                "serving_quantity": "1",
                "serving_unit": "item",
                "serving_label": "1 hash brown",
                "serving_weight_grams": "53",
                "nutrients": {"calories": "140"},
            },
        )

        same_food, verified = publish_public_food(
            item=self.item, definition=verified_definition
        )

        self.assertEqual(food.pk, same_food.pk)
        self.assertEqual(original.pk, verified.pk)
        food.refresh_from_db()
        self.assertEqual(food.current_version_id, verified.pk)
        original.refresh_from_db()
        self.assertEqual(
            original.original_evidence.nutrient_provenance["status"], "unverified"
        )
        self.assertIsNone(original.original_evidence.sources.get().is_official)
        repeated_definition = deepcopy(verified_definition)
        repeated_definition["nutrient_provenance"]["confidence"]["model"] = 0.8
        repeated_definition["sources"][0]["retrieved_facts"][
            "retrieval_response_id"
        ] = "retrieval-second"
        repeated = create_food_version(
            food_item=food, definition=repeated_definition, created_by=None
        )
        self.assertEqual(repeated.pk, verified.pk)
        retrieval_ids = {
            entry.sources.get().retrieved_facts["retrieval_response_id"]
            for entry in repeated.evidence_records.exclude(is_original=True)
        }
        self.assertEqual(retrieval_ids, {"retrieval-first", "retrieval-second"})

    def test_version_reuse_preserves_confidence_and_source_validation_gates(self):
        food, original = self.publish()
        for invalid in (
            {**definition(), "confidence_score": Decimal("2")},
            {**definition(), "sources": [{"title": "Bad URL", "url": "not-a-url"}]},
        ):
            with self.assertRaises(ValidationError):
                create_food_version(food_item=food, definition=invalid, created_by=None)
        self.assertEqual(food.versions.count(), 1)
        self.assertEqual(original.evidence_records.count(), 1)

    def test_current_version_tie_uses_earliest_version(self):
        food, original = self.publish()
        self.publish(calories="141")
        food.refresh_from_db()
        self.assertEqual(food.current_version_id, original.pk)
