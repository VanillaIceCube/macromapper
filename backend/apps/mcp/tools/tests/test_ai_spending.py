"""Read-only AI budget and usage visibility over live MCP grants."""

from datetime import UTC, datetime
from unittest import skipUnless
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.test import TestCase, override_settings
from rest_framework.exceptions import ValidationError

from apps.estimates.models import AIBudget, AIUsage
from apps.estimates.spending import USD
from apps.mcp.framework.errors import ConnectionPermissionDenied

from .. import services
from ..permissions import READ, REPORT_SCOPES
from .helpers import MCPToolFixtures


@skipUnless(settings.MCP_ENABLED, "Run the enabled app-owned OAuth profile")
@override_settings(OPENAI_MEAL_ESTIMATION_MODEL="gpt-6-luna")
class AISpendingTests(MCPToolFixtures, TestCase):
    def setUp(self):
        super().setUp()
        self.token.scope = READ
        self.token.save()
        self.pool, _ = AIBudget.objects.get_or_create(user=None)
        clock = patch(
            "apps.mcp.tools.queries.timezone.now",
            return_value=datetime(2026, 12, 31, 23, 59, tzinfo=UTC),
        )
        self.now = clock.start().return_value
        self.addCleanup(clock.stop)
        self.token.expires = datetime(2027, 1, 2, tzinfo=UTC)
        self.token.save()

    def record(self, user, amount, *, shared=True, when=None, model="gpt-6-luna"):
        AIUsage.objects.create(
            account_id=user.pk,
            uses_shared_budget=shared,
            started_at=when or self.now,
            operation="EstimatedMeal",
            model=model,
            cost_nusd=amount,
            web_search_count=0 if amount is None else 2,
        )

    def test_budget_shows_availability_but_never_exposes_shared_dollars(self):
        self.record(self.other, None)
        budget = services.read(self.raw, "get_ai_budget")["data"]
        self.assertEqual(
            budget,
            {
                "budget_type": "shared",
                "model": "gpt-6-luna",
                "reasoning_effort": "model_default",
                "available_for_estimate": True,
                "resets_at": "2027-01-01T00:00:00+00:00",
            },
        )
        self.record(self.other, 5 * USD)
        exhausted = services.read(self.raw, "get_ai_budget")["data"]
        self.assertFalse(exhausted["available_for_estimate"])
        self.assertNotIn("remaining_usd", exhausted)
        policy = AIBudget.objects.create(
            user=self.user,
            model="gpt-6.1-terra",
            reasoning_effort="max",
        )
        self.record(self.user, 12_345_678, shared=False)
        budget = services.read(self.raw, "get_ai_budget")["data"]
        self.assertTrue(budget["available_for_estimate"])
        self.assertEqual(budget["budget_type"], "personal")
        self.assertEqual(budget["model"], "gpt-6.1-terra")
        self.assertEqual(budget["reasoning_effort"], "max")
        self.assertEqual(budget["estimated_spend_usd"], "0.012345678")
        self.assertEqual(budget["remaining_usd"], "4.987654322")
        self.assertNotIn("reserved_usd", budget)
        policy.monthly_limit_usd = 0
        policy.save()
        paused = services.read(self.raw, "get_ai_budget")["data"]
        self.assertFalse(paused["available_for_estimate"])
        self.assertEqual(paused["remaining_usd"], "0")
        self.assertEqual(AIUsage.objects.count(), 3)

    @patch("apps.estimates.provider.OpenAI")
    def test_own_usage_includes_both_funding_sources_and_only_this_accounts_calls(
        self, sdk
    ):
        self.record(self.user, USD)
        self.record(self.user, USD // 2, shared=False, model="gpt-6.2-sol")
        self.record(self.user, None)
        self.record(self.other, 4 * USD)
        self.record(self.user, 2 * USD, when=datetime(2026, 11, 30, 23, 59, tzinfo=UTC))
        usage = services.read(self.raw, "get_ai_usage")["data"]
        self.assertEqual(usage["month"], "2026-12")
        self.assertEqual(usage["requests"], 3)
        self.assertEqual(usage["web_search_count"], 4)
        self.assertEqual(usage["unconfirmed_requests"], 1)
        self.assertEqual(usage["estimated_spend_usd"], "1.5")
        self.assertEqual(
            usage["by_model"][0],
            {
                "model": "gpt-6-luna",
                "requests": 2,
                "web_search_count": 2,
                "unconfirmed_requests": 1,
                "estimated_spend_usd": "1",
            },
        )
        self.assertNotIn("reserved", str(usage))
        previous = services.read(self.raw, "get_ai_usage", "2026-11")["data"]
        self.assertEqual(previous["estimated_spend_usd"], "2")
        for invalid in ("2027-01", "invalid", "2026-13"):
            with self.assertRaises(ValidationError):
                services.read(self.raw, "get_ai_usage", invalid)
        self.token.delete()
        for name in ("get_ai_usage", "get_ai_budget"):
            with self.assertRaises(ConnectionPermissionDenied):
                services.read(self.raw, name)
        sdk.assert_not_called()

    def test_report_requires_grant_and_both_live_permissions_and_pages_by_total(self):
        self.user.is_staff = True
        self.user.save()
        report = "get_ai_spending_report"
        with self.assertRaises(ConnectionPermissionDenied):
            services.read(self.raw, report)
        self.token.scope = " ".join(REPORT_SCOPES)
        self.token.save()
        views = Permission.objects.filter(content_type__app_label="estimates")
        self.user.user_permissions.add(views.get(codename="view_aiusage"))
        with self.assertRaises(PermissionDenied):
            services.read(self.raw, report)
        budget_view = views.get(codename="view_aibudget")
        self.user.user_permissions.add(budget_view)
        self.record(self.user, USD)
        self.record(self.other, 2 * USD)
        self.record(self.other, 3 * USD, shared=False, model="gpt-6.3-astra")
        first = services.read(self.raw, report, None, 1, 0)
        self.assertTrue(first["has_more"])
        second = services.read(self.raw, report, "2026-12", 1, first["next_offset"])
        self.assertFalse(second["has_more"])
        self.assertEqual(first["data"]["users"][0]["username"], self.other.username)
        self.assertEqual(first["data"]["users"][0]["estimated_spend_usd"], "5")
        self.assertEqual(second["data"]["users"][0]["username"], self.user.username)
        for page in (first, second):
            data = page["data"]
            self.assertEqual(data["estimated_spend_usd"], "6")
            self.assertEqual(data["shared_spend_usd"], "3")
            self.assertEqual(data["personal_spend_usd"], "3")
            self.assertEqual(data["shared_budget"]["remaining_usd"], "2")
            self.assertEqual(len(data["by_model"]), 2)
        past = services.read(self.raw, report, "2026-11")["data"]
        self.assertNotIn("shared_budget", past)
        self.assertEqual(past["users"], [])
        with self.assertRaises(ValidationError):
            services.read(self.raw, report, None, 21, 0)
        self.user.user_permissions.remove(budget_view)
        with self.assertRaises(PermissionDenied):
            services.read(self.raw, report)
