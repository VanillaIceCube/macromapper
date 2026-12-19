"""Catalog-backed food and meal operations preserve REST schemas and validation."""

from copy import deepcopy
from datetime import date
from unittest import skipUnless

from django.conf import settings
from django.test import TestCase
from rest_framework.exceptions import ValidationError

from apps.estimates.models import AIUsage, MealProposal
from apps.estimates.services import _catalog_food
from apps.foods.models import FoodItem
from apps.foods.services import publish_public_food
from apps.foods.tests.helpers import definition as estimate_definition
from apps.meals.models import MealEntry

from .. import operations, queries
from ..permissions import READ, WRITE
from .helpers import MCPToolFixtures, definition


@skipUnless(settings.MCP_ENABLED, "Run the enabled app-owned OAuth profile")
class MCPCatalogOperationTests(MCPToolFixtures, TestCase):
    def test_user_instructions_and_external_estimates_without_model_are_distinct(self):
        for provenance in ("user_entered", "external_ai_estimate"):
            payload = {
                "name": "Example toast",
                "origin": "generic",
                "visibility": "public",
                "definition": {**definition(), "holistic_provenance": provenance},
            }
            self.execute(self.request("food.create", payload=payload))
        version = FoodItem.objects.get(name="Example toast").versions.get()
        records = version.evidence_records.all()
        self.assertEqual(
            list(records.values_list("holistic_provenance", flat=True)),
            ["user_entered", "external_ai_estimate"],
        )
        for record in records:
            self.assertEqual(record.nutrient_provenance["status"], "unverified")
            self.assertFalse(record.client_reported_model)
        self.assertFalse(AIUsage.objects.exists())

    def test_food_create_preserves_research_without_granting_verification(self):
        self.token.scope = " ".join([READ, WRITE])
        self.token.save()
        citation = {
            "title": "Example cereal nutrition label",
            "publisher": "Example Foods",
            "url": "https://example.com/cereal",
            "accessed_on": "2026-10-30",
            "retrieved_facts": {"retrieved": True, "nutrients": {"calories": "100"}},
        }
        payload = {
            "name": "Example cereal",
            "origin": "generic",
            "visibility": "public",
            "definition": {
                **definition(),
                "sources": [citation],
                "holistic_provenance": "external_ai_estimate",
                "client_reported_provider": "Example AI",
                "client_reported_model": "Example-1",
            },
        }
        created = self.execute(self.request("food.create", payload=payload))
        food_id = created["result"]["data"]["id"]
        saved = queries.get_record(self.raw, "foods", food_id)["data"][
            "current_version"
        ]
        self.assertEqual(saved["holistic_provenance"], "external_ai_estimate")
        self.assertFalse(saved["estimation_model"])
        self.assertFalse(saved["estimation_provider"])
        self.assertEqual(saved["client_reported_provider"], "Example AI")
        self.assertEqual(saved["client_reported_model"], "Example-1")
        self.assertEqual(saved["nutrient_provenance"]["status"], "unverified")
        self.assertEqual(len(saved["sources"]), 1)
        source = saved["sources"][0]
        self.assertFalse(source["is_official"])
        self.assertEqual({key: source[key] for key in citation}, citation)
        self.assertFalse(AIUsage.objects.exists())
        self.assertFalse(MealProposal.objects.exists())

    def test_client_estimates_keep_independent_evidence_on_one_version(self):
        payload = {
            "name": "Example rice",
            "origin": "generic",
            "visibility": "public",
        }
        for attribution in (
            {"client_reported_model": "First"},
            {"client_reported_model": "Second"},
            {"client_reported_model": "Second"},
            {"client_reported_provider": "Example AI"},
        ):
            payload["definition"] = {
                **definition(),
                "holistic_provenance": "external_ai_estimate",
                **attribution,
            }
            self.execute(self.request("food.create", payload=payload))
        food = FoodItem.objects.get(name=payload["name"])
        version = food.versions.get()
        self.assertEqual(version.original_evidence.client_reported_model, "First")
        self.assertEqual(version.preferred_evidence.pk, version.original_evidence.pk)
        self.assertEqual(
            list(
                version.evidence_records.values_list(
                    "client_reported_model", "client_reported_provider"
                )
            ),
            [("First", ""), ("Second", ""), ("", "Example AI")],
        )

    def test_client_estimates_require_public_visibility_and_cannot_claim_server_fields(
        self,
    ):
        payload = {"name": "Example soup", "origin": "homemade"}
        for visibility, fields in (
            ({}, {"client_reported_model": "Example"}),
            ({"visibility": "private"}, {"holistic_provenance": "ai_estimate"}),
            (
                {"visibility": "private"},
                {"holistic_provenance": "external_ai_estimate"},
            ),
            ({"visibility": "public"}, {"holistic_provenance": "internal_ai_estimate"}),
            ({"visibility": "public"}, {"holistic_provenance": "community_estimate"}),
            ({"visibility": "public"}, {"holistic_provenance": "ai_estimate"}),
            ({"visibility": "public"}, {"client_reported_model": "Example"}),
            ({"visibility": "private"}, {"client_reported_provider": "Example"}),
            ({"visibility": "private"}, {"client_reported_model": "Example"}),
            ({"visibility": "public"}, {"client_reported_model": "  "}),
            ({"visibility": "public"}, {"client_reported_provider": "x" * 81}),
            ({"visibility": "public"}, {"client_reported_model": "x" * 121}),
            ({"visibility": "public"}, {"estimation_provider": "Example"}),
            ({"visibility": "public"}, {"estimation_model": "Example"}),
            ({"visibility": "public"}, {"estimation_response_id": "Example"}),
        ):
            data = {**payload, **visibility, "definition": {**definition(), **fields}}
            with self.subTest(data=data), self.assertRaises(ValidationError):
                self.execute(self.request("food.create", payload=data))
        self.assertFalse(FoodItem.objects.filter(name=payload["name"]).exists())

    def test_catalog_approval_pins_original_estimate_only(self):
        item = {"name": "Synthetic food", "origin": "generic", "producer": ""}
        food, _ = publish_public_food(item=item, definition=estimate_definition())
        initial = queries.catalog_state([food.pk], [], self.user)
        self.assertEqual(
            initial["versions"][0]["signature"], food.current_version.signature
        )
        self.assertEqual(
            initial["evidence_records"][0]["estimation_response_id"], "mock-response"
        )
        repeat = {**estimate_definition(), "estimation_response_id": "later"}
        publish_public_food(item=item, definition=repeat)
        updated = queries.catalog_state([food.pk], [], self.user)
        self.assertEqual(updated["versions"], initial["versions"])
        self.assertEqual(updated["evidence_records"], initial["evidence_records"])

    def test_private_food_create_update_archive_uses_rest_validation(self):
        payload = {
            "name": "Private food",
            "origin": "homemade",
            "visibility": "private",
            "producer": "",
            "definition": definition(),
        }
        food_id = self.execute(self.request("food.create", payload=payload))["result"][
            "data"
        ]["id"]
        food = FoodItem.objects.get(pk=food_id)
        self.assertEqual(food.owner_id, self.user.pk)
        original = food.current_version.preferred_evidence
        self.assertEqual(original.holistic_provenance, "user_entered")
        payload["definition"]["nutrients"]["calories"] = "120"
        self.execute(
            self.request(
                "food.update",
                food_id,
                {"name": "Renamed", "definition": payload["definition"]},
            )
        )
        food.refresh_from_db()
        edited = food.current_version.preferred_evidence
        self.assertNotEqual(edited.pk, original.pk)
        self.assertEqual(edited.holistic_provenance, "user_entered")
        self.assertEqual(edited.nutrient_provenance["status"], "unverified")
        self.execute(self.request("food.archive", food_id, {}))
        food.refresh_from_db()
        self.assertIsNotNone(food.archived_at)

    def test_schema_exposes_typed_writable_fields_and_no_querysets(self):
        schema = operations.operation_schema(self.raw, "food.create")["data"]
        self.assertIn("definition", schema["fields"])
        self.assertTrue(schema["fields"]["definition"]["required"])
        self.assertNotIn("scope", schema["fields"])
        self.assertTrue(schema["fields"]["visibility"]["required"])
        self.assertNotIn(
            "visibility",
            operations.operation_schema(self.raw, "food.update")["data"]["fields"],
        )
        definition_fields = schema["fields"]["definition"]["fields"]
        self.assertIn("ingredients", definition_fields)
        self.assertIn("holistic_provenance", definition_fields)
        self.assertEqual(
            set(definition_fields["holistic_provenance"]["choices"]),
            {"user_entered", "external_ai_estimate"},
        )
        update = operations.operation_schema(self.raw, "food.update")["data"]["fields"]
        for field in ("client_reported_provider", "client_reported_model"):
            self.assertFalse(definition_fields[field]["required"])
            self.assertNotIn(field, update["definition"]["fields"])
        source = definition_fields["sources"]["items"]["fields"]
        self.assertIn("publisher", source)
        self.assertTrue(source["retrieved_facts"]["required"])
        self.assertIn("nutrients", schema["fields"]["definition"]["fields"])
        self.assertNotIn("owner", schema["fields"])
        paid = operations.operation_schema(self.raw, "proposal.estimate")["data"]
        self.assertEqual(set(paid["fields"]), {"original_description", "entry_date"})
        self.assertTrue(paid["paid"])
        review = operations.operation_schema(self.raw, "proposal.update")["data"]
        self.assertEqual(review["fields"]["category"]["choices"], ["meal", "snack"])
        self.assertEqual(
            set(review["fields"]),
            {"title", "notes", "entry_date", "category", "meal_items"},
        )

    def test_meal_item_descriptors_match_food_identity_and_serving_serializer_bounds(
        self,
    ):
        from apps.estimates.serializers import MapYourMealItemsField, ProposalItemsField

        for action in (
            "meal.draft_create",
            "meal.draft_update",
            "proposal.update",
            "proposal.follow_up",
            "proposal.adjustment",
        ):
            descriptor = operations.operation_schema(self.raw, action)["data"][
                "fields"
            ]["meal_items"]["items"]["fields"]
            self.assertEqual(descriptor["product_code"]["type"], "string")
            self.assertEqual(descriptor["natural_servings"]["type"], "array")
            self.assertEqual(descriptor["natural_servings"]["max_length"], 12)
            self.assertEqual(
                set(descriptor["natural_servings"]["items"]),
                {"key", "label", "weight_grams"},
            )
            self.assertEqual(descriptor["portion_options"]["max_length"], 20)
        definition_descriptor = operations.operation_schema(self.raw, "food.create")[
            "data"
        ]["fields"]["definition"]["fields"]["natural_servings"]
        self.assertEqual(definition_descriptor["type"], "array")
        self.assertEqual(definition_descriptor["max_length"], 12)

        item = _catalog_food(self.food.current_version)
        item["natural_servings"] = [
            {
                "key": f"size{index}",
                "label": f"Size {index}",
                "weight_grams": str(index + 1),
            }
            for index in range(12)
        ]
        item["portion_options"] = [
            {
                "key": f"portion{index}",
                "label": f"Portion {index}",
                "unit_label": "item",
                "serving_multiplier": "1",
            }
            for index in range(20)
        ]
        item["portion_key"] = "portion0"
        for field_class in (MapYourMealItemsField, ProposalItemsField):
            validated = field_class().run_validation([item])[0]
            self.assertEqual(len(validated["natural_servings"]), 12)
            self.assertEqual(len(validated["portion_options"]), 20)
            for key, extra in (
                (
                    "natural_servings",
                    {"key": "extra", "label": "Extra", "weight_grams": "1"},
                ),
                (
                    "portion_options",
                    {
                        "key": "extra",
                        "label": "Extra",
                        "unit_label": "item",
                        "serving_multiplier": "1",
                    },
                ),
            ):
                oversized = deepcopy(item)
                oversized[key].append(extra)
                with self.assertRaises(ValidationError):
                    field_class().run_validation([oversized])

    def test_catalog_drafts_proposal_review_acceptance_and_bounded_reads(self):
        from apps.estimates.services import (
            create_builder_proposal,
            prepare_builder_proposal,
        )

        fields = dict(
            owner=self.user,
            entry_date=date(2026, 10, 30),
            title="Draft",
            notes="",
            meal_items=[_catalog_food(self.food.current_version)],
        )
        # The extracted preparation helper is pure; the existing REST helper
        # still persists exactly the same proposal and initial revision policy.
        prepared = prepare_builder_proposal(**fields)
        self.assertFalse(MealProposal.objects.exists())
        proposal = create_builder_proposal(**fields)
        self.assertEqual(proposal.title, prepared["title"])
        updated = self.execute(
            self.request("proposal.update", proposal.pk, {"title": "Reviewed"})
        )
        self.assertEqual(updated["result"]["data"]["title"], "Reviewed")
        with self.assertRaises(ValidationError):
            self.execute(
                self.request(
                    "proposal.update", proposal.pk, {"description": "rejected by REST"}
                )
            )
        self.execute(self.request("proposal.delete", proposal.pk, {}))
        draft = self.execute(
            self.request(
                "meal.draft_create",
                payload={
                    "entry_date": "2026-10-30",
                    "title": "Catalog diary",
                    "notes": "",
                    "meal_items": fields["meal_items"],
                },
            )
        )
        meal_id = draft["result"]["data"]["id"]
        with self.assertRaises(ValidationError):
            self.execute(
                self.request(
                    "meal.draft_update",
                    meal_id,
                    {
                        "entry_date": "2026-10-30",
                        "notes": "",
                        "meal_items": fields["meal_items"],
                    },
                )
            )
        self.assertTrue(
            operations.operation_schema(self.raw, "meal.draft_update")["data"][
                "fields"
            ]["title"]["required"]
        )
        self.execute(
            self.request(
                "meal.draft_update",
                meal_id,
                {
                    "entry_date": "2026-10-30",
                    "title": "Renamed",
                    "expected_updated_at": draft["result"]["data"]["updated_at"],
                    "notes": "",
                    "meal_items": fields["meal_items"],
                },
            )
        )
        listing = queries.list_records(
            self.raw, "meals", {"entry_date": "2026-10-30"}, 1, 0
        )
        self.assertEqual(listing["data"][0]["title"], "Renamed")
        self.assertEqual(
            queries.nutrition_totals(self.raw, date(2026, 10, 30), date(2026, 10, 30))[
                "data"
            ]["meal_count"],
            1,
        )
        with self.assertRaises(ValidationError):
            queries.nutrition_totals(self.raw, date(2026, 1, 1), date(2026, 2, 1))
        self.assertEqual(
            queries.list_records(self.raw, "foods", {"search": "Apple"}, 10, 0)["data"][
                0
            ]["id"],
            self.food.pk,
        )
        # Build through the existing catalog service, then separately request
        # acceptance into the diary rather than treating estimates as meals.
        proposal = create_builder_proposal(
            **(fields | {"meal_items": [_catalog_food(self.food.current_version)]})
        )

        def proposals(status):
            return queries.list_records(
                self.raw, "proposals", {"status": status}, 10, 0
            )["data"]

        self.assertEqual([row["id"] for row in proposals("draft")], [proposal.pk])
        self.assertEqual(proposals("accepted"), [])
        accepted = self.execute(self.request("proposal.accept", proposal.pk, {}))
        self.assertEqual(proposals("draft"), [])
        self.assertEqual(
            proposals("accepted")[0]["meal_entry_id"],
            accepted["result"]["data"]["id"],
        )
        self.assertTrue(
            MealEntry.objects.filter(
                pk=accepted["result"]["data"]["id"], owner=self.user
            ).exists()
        )
        with self.assertRaises(ValidationError):
            self.execute(
                self.request("proposal.update", proposal.pk, {"name": "Too late"})
            )
