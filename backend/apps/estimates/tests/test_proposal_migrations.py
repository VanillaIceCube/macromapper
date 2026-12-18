"""Acceptance and revision history must survive schema changes in either direction."""

from datetime import date

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.utils import timezone


class ProposalMigrationTests(TransactionTestCase):
    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def test_nested_draft_and_attribution_round_trip_without_republishing(self):
        before = [("estimates", "0012_align_model_fields")]
        after = [("estimates", "0013_revision_meal_items")]
        self.addCleanup(
            self.migrate, MigrationExecutor(connection).loader.graph.leaf_nodes()
        )
        old = self.migrate(before)
        owner = old.get_model("authentication", "User").objects.create(
            username="draft-owner"
        )
        proposal = old.get_model("estimates", "MealProposal").objects.create(
            owner=owner, estimation_method="ai"
        )
        source = {
            "provider": "Example Kitchen",
            "evidence": {"retrieved": True, "nutrients": {"calories": "0"}},
        }
        items = [
            {
                "name": "Private toast",
                "producer": "Example",
                "origin": "homemade",
                "product_code": "001",
                "selected_portion_key": "base",
                "provenance": "ai_estimate",
                "evidence": {
                    "observation_id": 42,
                    "status": "source_backed_ai_components",
                    "confidence": {"evidence": None},
                },
                "components": [
                    {
                        "key": "bread",
                        "sources": [source],
                        "nutrients": {"calories": "0", "protein": None},
                        "components": [],
                    }
                ],
            }
        ]
        revision = old.get_model("estimates", "MealProposalRevision").objects.create(
            proposal=proposal,
            revision_number=1,
            revision_type="generated",
            title="Private breakfast",
            meal_items=items,
        )
        proposal.current_revision = revision
        proposal.save()
        new = self.migrate(after)
        saved = (
            new.get_model("estimates", "MealProposal")
            .objects.get(pk=proposal.pk)
            .current_revision
        )
        self.assertEqual(saved.pk, revision.pk)
        parent = saved.meal_items[0]
        self.assertEqual(parent["product_code"], "001")
        self.assertEqual(parent["portion_key"], "base")
        self.assertEqual(parent["holistic_provenance"], "ai_estimate")
        self.assertEqual(
            parent["nutrient_provenance"],
            {
                "food_version_evidence_id": 42,
                "status": "source_backed_ai_ingredients",
                "confidence": {"evidence": None},
            },
        )
        ingredient = parent["ingredients"][0]
        self.assertEqual(
            ingredient["sources"],
            [{"publisher": source["provider"], "retrieved_facts": source["evidence"]}],
        )
        self.assertEqual(
            ingredient["nutrients"], items[0]["components"][0]["nutrients"]
        )
        self.assertNotIn("components", parent)
        self.assertFalse(new.get_model("foods", "FoodItem").objects.exists())
        restored = self.migrate(before)
        self.assertEqual(
            restored.get_model("estimates", "MealProposalRevision")
            .objects.get(pk=revision.pk)
            .meal_items,
            items,
        )

    def test_budget_usage_and_original_description_survive_field_renames(self):
        before = [("estimates", "0011_current_revision")]
        after = [("estimates", "0012_align_model_fields")]
        self.addCleanup(
            self.migrate, MigrationExecutor(connection).loader.graph.leaf_nodes()
        )
        old = self.migrate(before)
        owner = old.get_model("authentication", "User").objects.create(
            username="budget-owner"
        )
        budget = old.get_model("estimates", "AIBudget").objects.create(
            user=owner, monthly_usd=17, reasoning="low"
        )
        usage = old.get_model("estimates", "AIUsage").objects.create(
            account_id=owner.pk,
            operation="test",
            model="test",
            shared=False,
            searches=3,
        )
        proposal = old.get_model("estimates", "MealProposal").objects.create(
            owner=owner, description="Toast and tea", estimation_method="ai"
        )

        def check(apps, limit, effort, shared, searches, description):
            def values(model, pk, *fields):
                return (
                    apps.get_model("estimates", model)
                    .objects.values_list(*fields)
                    .get(pk=pk)
                )

            self.assertEqual(values("AIBudget", budget.pk, limit, effort), (17, "low"))
            self.assertEqual(values("AIUsage", usage.pk, shared, searches), (False, 3))
            self.assertEqual(
                values("MealProposal", proposal.pk, description), ("Toast and tea",)
            )

        check(
            self.migrate(after),
            "monthly_limit_usd",
            "reasoning_effort",
            "uses_shared_budget",
            "web_search_count",
            "original_description",
        )
        check(
            self.migrate(before),
            "monthly_usd",
            "reasoning",
            "shared",
            "searches",
            "description",
        )

    def test_titles_and_acceptance_round_trip_without_guessing_revision_dates(self):
        before = [
            ("estimates", "0007_ai_spending"),
            ("meals", "0011_evidence_and_portion_keys"),
        ]
        after = [("estimates", "0010_estimation_method"), ("meals", "0012_meal_title")]
        self.addCleanup(
            self.migrate, MigrationExecutor(connection).loader.graph.leaf_nodes()
        )
        old = self.migrate(before)
        owner = old.get_model("authentication", "User").objects.create(
            username="proposal-owner"
        )
        day = date(2026, 12, 1)
        meal = old.get_model("meals", "MealEntry").objects.create(
            owner=owner, entry_date=day, name="Saturday dinner"
        )
        proposals = old.get_model("estimates", "MealProposal").objects
        proposal = proposals.create(
            owner=owner,
            entry_date=day,
            name="Dinner draft",
            generator="openai",
            provider_name="Example",
            provider_model="Test",
            provider_response_id="test-1",
            accepted_meal=meal,
            status="accepted",
        )
        draft = proposals.create(
            owner=owner, entry_date=day, name="Lunch", generator="catalog"
        )
        revisions = old.get_model("estimates", "MealProposalRevision").objects
        first = revisions.create(
            proposal=proposal, name="First draft", revision_number=1, kind="generated"
        )
        items = [{"name": "Burger", "components": [{"name": "Patty"}]}]
        second = revisions.create(
            proposal=proposal,
            name="Second draft",
            revision_number=2,
            kind="ai_follow_up",
            parent_revision=first,
            items=items,
            follow_up="Remove cheese",
            message="Removed cheese",
        )
        with self.assertRaisesMessage(ValueError, "Review acceptance"):
            self.migrate(after)
        proposal.accepted_at = timezone.now()
        # The title rename has already committed before the acceptance check.
        proposal.save(update_fields=["accepted_at"])
        current = self.migrate(after)
        revision = current.get_model("estimates", "MealProposalRevision").objects.get(
            pk=second.pk
        )
        saved = revision.proposal
        self.assertEqual(saved.title, "Dinner draft")
        self.assertEqual(saved.meal_entry.title, "Saturday dinner")
        self.assertEqual(saved.accepted_at, proposal.accepted_at)
        self.assertEqual(saved.estimation_method, "ai")
        self.assertEqual(saved.estimation_provider, "Example")
        proposals = current.get_model("estimates", "MealProposal").objects
        self.assertEqual(proposals.get(pk=draft.pk).estimation_method, "catalog")
        self.assertEqual(saved.estimation_model, "Test")
        self.assertEqual(saved.estimation_response_id, "test-1")
        self.assertIsNone(revision.entry_date)
        self.assertEqual(revision.parent_id, first.pk)
        self.assertEqual(revision.parent.title, "First draft")
        self.assertEqual(revision.title, "Second draft")
        self.assertEqual(revision.items, items)
        self.assertEqual(revision.change_request, "Remove cheese")
        self.assertEqual(revision.change_summary, "Removed cheese")
        # A matching draft already has a complete revision. A different draft
        # has no history, and the accepted meal has only undated old revisions.
        exact = proposals.create(
            owner_id=owner.pk,
            entry_date=day,
            title="Snack",
            notes="Shared",
            estimation_method="catalog",
            items=items,
        )
        existing = exact.revisions.create(
            title="Snack",
            notes="Shared",
            entry_date=day,
            items=items,
            revision_number=1,
            kind="generated",
            created_by_id=owner.pk,
        )
        latest = [("estimates", "0011_current_revision"), after[1]]
        revisions = current.get_model("estimates", "MealProposalRevision").objects
        revisions.filter(pk=second.pk).update(parent_id=None)
        with self.assertRaisesMessage(ValueError, "Review non-linear history"):
            self.migrate(latest)
        revisions.filter(pk=second.pk).update(parent_id=first.pk)
        moved = self.migrate(latest)
        proposals = moved.get_model("estimates", "MealProposal").objects
        unchanged = proposals.get(pk=exact.pk)
        self.assertEqual(unchanged.current_revision_id, existing.pk)
        self.assertEqual(unchanged.revisions.count(), 1)
        self.assertEqual(unchanged.current_revision.created_by_id, owner.pk)
        self.assertEqual(unchanged.current_revision.meal_items, items)
        self.assertEqual(proposals.get(pk=draft.pk).current_revision.title, "Lunch")
        saved = proposals.get(pk=proposal.pk)
        self.assertEqual(saved.current_revision.title, "Dinner draft")
        self.assertEqual(saved.current_revision.revision_number, 3)
        self.assertEqual(saved.current_revision.revision_type, "accepted")
        self.assertEqual(saved.current_revision.entry_date, day)
        prior = saved.revisions.get(pk=second.pk)
        self.assertIsNone(prior.entry_date)
        self.assertEqual(prior.meal_items, items)
        self.assertEqual(prior.change_request, "Remove cheese")
        saved.meal_entry.delete()
        restored = self.migrate(before)
        proposals = restored.get_model("estimates", "MealProposal").objects
        self.assertEqual(proposals.get(pk=draft.pk).status, "draft")
        accepted = proposals.get(pk=proposal.pk)
        self.assertEqual(accepted.status, "accepted")
        self.assertEqual(accepted.generator, "openai")
        self.assertEqual(proposals.get(pk=draft.pk).generator, "catalog")
        self.assertIsNone(accepted.accepted_meal_id)
        self.assertEqual(accepted.name, "Dinner draft")
        self.assertEqual(proposals.get(pk=exact.pk).items, items)
        self.assertEqual(proposals.get(pk=exact.pk).notes, "Shared")
        self.assertEqual(
            accepted.revisions.get(revision_number=3).parent_revision_id, second.pk
        )
        self.assertEqual(accepted.provider_response_id, "test-1")
        self.assertEqual(
            accepted.revisions.get(pk=second.pk).parent_revision_id, first.pk
        )
