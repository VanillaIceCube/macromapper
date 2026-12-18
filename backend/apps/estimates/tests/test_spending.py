from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx2
from django.test import TestCase, override_settings
from django.urls import reverse
from openai import APIStatusError

from ..models import AIBudget, AIUsage, MealProposal
from ..provider import (
    EstimatedMeal,
    EstimationProviderError,
    OpenAIMealEstimationProvider,
    get_estimation_provider,
)
from ..spending import USD, SpendingLimit, settle, start_request
from .helpers import ProposalFixtures, public_food


def request():
    return {"text_format": EstimatedMeal, "tools": [{"type": "web_search"}]}


def response():
    return SimpleNamespace(
        usage=SimpleNamespace(
            input_tokens=1000,
            output_tokens=100,
            input_tokens_details=SimpleNamespace(
                cached_tokens=200,
                cache_write_tokens=100,
                cache_write_tokens_details=SimpleNamespace(ttl_12h_tokens=20),
            ),
        ),
        output=[
            SimpleNamespace(type="web_search_call"),
            SimpleNamespace(type="message"),
        ],
    )


@override_settings(
    OPENAI_API_KEY="mock-key", OPENAI_MEAL_ESTIMATION_MODEL="gpt-5.6-luna"
)
class SpendingTests(ProposalFixtures, TestCase):
    def setUp(self):
        super().setUp()
        self.pool, _ = AIBudget.objects.get_or_create(user=None)

    @patch("apps.estimates.provider.OpenAI")
    def test_one_key_and_server_selected_options_for_both_accounts(self, sdk):
        AIBudget.objects.create(
            user=self.user,
            model="gpt-5.4-mini",
            reasoning_effort="low",
        )
        sdk.return_value.responses.parse.return_value = response()
        for actor in [self.user, self.other_user]:
            get_estimation_provider(actor)._parse(**request())
        self.assertEqual(
            [call.kwargs["api_key"] for call in sdk.call_args_list], ["mock-key"] * 2
        )
        individual, shared = sdk.return_value.responses.parse.call_args_list
        self.assertEqual(individual.kwargs["model"], "gpt-5.4-mini")
        self.assertEqual(individual.kwargs["reasoning"], {"effort": "low"})
        for call in (individual, shared):
            self.assertNotIn("max_tool_calls", call.kwargs)
            self.assertNotIn("max_output_tokens", call.kwargs)
        self.assertEqual(shared.kwargs["model"], "gpt-5.6-luna")
        self.assertNotIn("reasoning", shared.kwargs)
        entry = AIUsage.objects.get(uses_shared_budget=True)
        self.assertEqual(entry.account_id, self.other_user.pk)
        self.assertEqual(entry.cost_nusd, 10_294_000)
        self.assertEqual(entry.web_search_count, 1)
        self.assertEqual(
            AIUsage.objects.get(uses_shared_budget=False).cost_nusd, 11_065_000
        )
        settle(entry, response())
        self.assertEqual(AIUsage.objects.count(), 2)

    @override_settings(OPENAI_MEAL_ESTIMATION_MODEL="gpt-5.4-mini")
    def test_server_default_and_explicit_reasoning_with_multiple_searches(self):
        policy = AIBudget.objects.create(user=self.user, reasoning_effort="none")
        payload = request()
        entry = start_request(self.user, payload)
        self.assertEqual(payload["model"], "gpt-5.4-mini")
        self.assertEqual(payload["reasoning"], {"effort": "none"})
        result = response()
        result.output = [SimpleNamespace(type="web_search_call") for _ in range(5)]
        settle(entry, result)
        entry.refresh_from_db()
        self.assertEqual(entry.web_search_count, 5)
        self.assertEqual(entry.cost_nusd, 51_065_000)
        policy.model = "gpt-5.6-luna"
        policy.reasoning_effort = "xhigh"
        policy.save()
        payload = {"text_format": EstimatedMeal}
        start_request(self.user, payload)
        self.assertEqual(payload["model"], "gpt-5.6-luna")
        self.assertEqual(payload["reasoning"], {"effort": "xhigh"})
        self.assertNotIn("max_output_tokens", payload)
        self.assertNotIn("max_tool_calls", payload)

    @patch("apps.estimates.provider.OpenAI")
    def test_current_models_support_max_without_caps_and_settle_at_their_own_rates(
        self, sdk
    ):
        sdk.return_value.responses.parse.return_value = response()
        for model, cost in (
            ("gpt-6-luna", 10_137_000),
            ("gpt-6.1-terra", 11_360_000),
            ("gpt-6.2-sol", 12_720_000),
            ("gpt-6.3-astra", 20_880_000),
        ):
            with self.subTest(model=model):
                AIBudget.objects.update(model=model, reasoning_effort="max")
                get_estimation_provider(self.user)._parse(**request())
                payload = sdk.return_value.responses.parse.call_args.kwargs
                self.assertEqual(payload["model"], model)
                self.assertEqual(payload["reasoning"], {"effort": "max"})
                self.assertNotIn("max_tool_calls", payload)
                self.assertNotIn("max_output_tokens", payload)
                self.assertEqual(AIUsage.objects.get(model=model).cost_nusd, cost)

    def test_astra_records_full_long_context_cost_even_when_over_budget(self):
        AIBudget.objects.update(model="gpt-6.3-astra")
        entry = start_request(self.user, request())
        result = response()
        result.usage.input_tokens = 300_300
        result.usage.output_tokens = 10_000
        settle(entry, result)
        entry.refresh_from_db()
        self.assertEqual(entry.cost_nusd, 5_412_560_000)
        with self.assertRaisesRegex(SpendingLimit, "used up"):
            start_request(self.other_user, request())

    def test_admin_checks_reasoning_and_runtime_rechecks_server_default(self):
        self.login_admin()
        edit = reverse("admin:estimates_aibudget_change", args=[self.pool.pk])
        data = {"monthly_limit_usd": "5.00", "reasoning_effort": "none"}
        for model, reasoning in (
            ("gpt-6.2-sol", "none"),
            ("gpt-6.3-astra", "none"),
            ("gpt-5.4-mini", "max"),
        ):
            invalid = self.client.post(
                edit, {**data, "model": model, "reasoning_effort": reasoning}
            )
            self.assertIn("reasoning_effort", invalid.context["adminform"].form.errors)
        self.assertEqual(self.client.post(edit, {**data, "model": ""}).status_code, 302)
        with self.settings(OPENAI_MEAL_ESTIMATION_MODEL="gpt-6.2-sol"):
            with self.assertRaises(SpendingLimit):
                start_request(self.user, request())
            self.assertFalse(AIUsage.objects.exists())
        for model in ("gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol", "gpt-6.3-astra"):
            for effort in ("", "low", "medium", "high", "xhigh", "max"):
                AIBudget(model=model, reasoning_effort=effort).clean()

    def test_discard_rejections_and_keep_missing_usage_unconfirmed(self):
        client = Mock()
        client.responses.parse.side_effect = APIStatusError(
            "Rejected",
            response=httpx2.Response(
                401, request=httpx2.Request("POST", "https://example.org/responses")
            ),
            body=None,
        )
        provider = OpenAIMealEstimationProvider(actor=self.user, client=client)
        with self.assertRaises(EstimationProviderError):
            provider.estimate("toast")
        self.assertFalse(AIUsage.objects.exists())
        client.responses.parse.side_effect = None
        client.responses.parse.return_value = SimpleNamespace(usage=None)
        provider._parse(**request())
        self.assertIsNone(AIUsage.objects.get().cost_nusd)

    def test_admin_distinguishes_paused_active_and_exhausted(self):
        self.login_admin()
        url = reverse("admin:estimates_aibudget_changelist")
        AIBudget.objects.update(monthly_limit_usd=Decimal("0.01"))
        entry = start_request(self.user, request())
        active = self.client.get(url)
        self.assertContains(active, ">Active<")
        self.assertNotContains(active, "Reserved")
        AIUsage.objects.filter(pk=entry.pk).update(cost_nusd=USD // 100)
        exhausted = self.client.get(url)
        self.assertContains(exhausted, ">Exhausted<")
        self.assertNotContains(exhausted, ">Paused<")
        with self.assertRaisesRegex(SpendingLimit, "used up"):
            start_request(self.other_user, request())
        AIBudget.objects.update(monthly_limit_usd=0)
        paused = self.client.get(url)
        self.assertContains(paused, ">Paused<")
        self.assertNotContains(paused, ">Exhausted<")

    def test_unknown_model_fails_closed(self):
        with self.settings(OPENAI_MEAL_ESTIMATION_MODEL="unknown"):
            with self.assertRaises(SpendingLimit):
                start_request(self.user, request())
        self.assertFalse(AIUsage.objects.exists())

    def test_timeout_does_not_block_the_pool_and_confirmed_usage_resets_in_january(
        self,
    ):
        client = Mock()
        client.responses.parse.side_effect = TimeoutError
        provider = OpenAIMealEstimationProvider(actor=self.user, client=client)
        with patch(
            "apps.estimates.spending.timezone.now",
            return_value=datetime(2026, 12, 31, 23, 59, tzinfo=UTC),
        ):
            with self.assertRaisesRegex(EstimationProviderError, "time limit"):
                provider.estimate("test")
            self.assertIsNone(AIUsage.objects.get().cost_nusd)
            entry = start_request(self.other_user, request())
            AIUsage.objects.filter(pk=entry.pk).update(cost_nusd=5 * USD)
            with self.assertRaises(SpendingLimit):
                start_request(self.user, request())
        with patch(
            "apps.estimates.spending.timezone.now",
            return_value=datetime(2027, 1, 1, tzinfo=UTC),
        ):
            start_request(self.user, request())

    @patch("apps.estimates.provider.OpenAI")
    def test_community_limit_reports_next_month_without_disclosing_other_users(
        self, sdk
    ):
        with patch(
            "apps.estimates.spending.timezone.now",
            return_value=datetime(2028, 2, 29, 23, 59, tzinfo=UTC),
        ):
            entry = start_request(self.other_user, request())
            AIUsage.objects.filter(pk=entry.pk).update(cost_nusd=5 * USD)
            blocked = self.client.post(
                "/api/meal-proposals/",
                {"original_description": "unknown recipe", "entry_date": "2028-02-29"},
                format="json",
            )
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(
            blocked.json(),
            {
                "detail": (
                    "The community AI allowance has been used up for this month. "
                    "It resets on March 1. You can still log meals manually."
                )
            },
        )
        sdk.return_value.responses.parse.assert_not_called()

    def test_paused_personal_budget_can_resume_with_one_cent(self):
        policy = AIBudget.objects.create(user=self.user, monthly_limit_usd=0)
        with self.assertRaises(SpendingLimit) as paused:
            start_request(self.user, request())
        self.assertEqual(
            str(paused.exception.detail),
            "AI estimates are paused for your account. You can still log meals manually.",
        )
        policy.monthly_limit_usd = Decimal("0.01")
        policy.save()
        self.assertFalse(start_request(self.user, request()).uses_shared_budget)

    @patch(
        "apps.estimates.spending.timezone.now",
        return_value=datetime(2026, 12, 31, 23, 59, tzinfo=UTC),
    )
    @patch("apps.estimates.provider.OpenAI")
    def test_exhausted_user_cannot_borrow_or_spoof_and_draft_survives(self, sdk, clock):
        AIBudget.objects.create(user=self.user, monthly_limit_usd=5)
        entry = start_request(self.user, request())
        AIUsage.objects.filter(pk=entry.pk).update(cost_nusd=5 * USD)
        url = "/api/meal-proposals/"
        data = {
            "entry_date": "2026-12-12",
            "original_description": "unknown food",
            "model": "other",
            "user": self.other_user.pk,
        }
        self.assertEqual(self.client.post(url, data, format="json").status_code, 400)
        del data["model"], data["user"]
        blocked = self.client.post(url, data, format="json")
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(
            blocked.json(),
            {
                "detail": (
                    "You've reached your monthly AI allowance. It resets on January 1. "
                    "You can still log meals manually."
                )
            },
        )
        public_food(name="Burger")
        draft = self.client.post(
            url,
            {"entry_date": data["entry_date"], "original_description": "Burger"},
            format="json",
        )
        self.assertEqual(draft.status_code, 201)
        follow = self.client.post(
            f"{url}{draft.data['id']}/follow-up/",
            {
                "title": draft.data["title"],
                "meal_items": draft.data["meal_items"],
                "change_request": "add milk",
            },
            format="json",
        )
        self.assertEqual(follow.status_code, 429)
        adjust = self.client.post(
            url + "adjustments/",
            {
                "change_request": "add milk",
                "entry_date": data["entry_date"],
                "title": "",
                "notes": "",
                "meal_items": [],
            },
            format="json",
        )
        self.assertEqual(adjust.status_code, 429)
        self.assertEqual(follow.json(), blocked.json())
        self.assertEqual(adjust.json(), blocked.json())
        self.assertEqual(MealProposal.objects.get().title, draft.data["title"])
        sdk.return_value.responses.parse.assert_not_called()
        self.assertTrue(start_request(self.other_user, request()).uses_shared_budget)

    def test_switching_assignment_keeps_spend_and_never_double_counts(self):
        shared = start_request(self.user, request())
        AIUsage.objects.filter(pk=shared.pk).update(cost_nusd=USD)
        policy = AIBudget.objects.create(user=self.user, monthly_limit_usd=2)
        individual = start_request(self.user, request())
        AIUsage.objects.filter(pk=individual.pk).update(cost_nusd=2 * USD)
        policy.delete()
        self.login_admin()
        report = self.client.get(reverse("admin:estimates_aiusage_changelist"))
        self.assertContains(report, "$1.00")
        self.assertContains(report, "$2.00")
        self.assertContains(report, "$3.00")
        self.assertEqual(report.context["cl"].result_count, 1)
        AIBudget.objects.create(user=self.user, monthly_limit_usd=2)
        with self.assertRaises(SpendingLimit):
            start_request(self.user, request())

    def login_admin(self):
        self.user.is_staff = self.user.is_superuser = True
        self.user.save()
        self.client.force_login(self.user)

    def test_admin_budget_forms_protect_pool_and_do_not_reassign_users(self):
        url = reverse("admin:estimates_aibudget_changelist")
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code, 302)
        self.user.is_staff = True
        self.user.save()
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("admin:estimates_aiusage_changelist")).status_code,
            403,
        )
        self.login_admin()
        self.assertContains(self.client.get(url), "Shared pool")
        data = {
            "user": self.other_user.pk,
            "monthly_limit_usd": "5.00",
            "model": "gpt-5.4-mini",
            "reasoning_effort": "low",
        }
        add = reverse("admin:estimates_aibudget_add")
        form = self.client.get(add)
        self.assertContains(form, "Server default")
        self.assertContains(form, "Model default")
        self.assertContains(form, "Extra high")
        self.assertContains(form, 'value="max"')
        self.assertContains(form, "GPT-6 Luna")
        self.assertContains(form, "GPT-6.1 Terra")
        self.assertContains(form, "GPT-6.2 Sol")
        self.assertContains(form, "GPT-6.3 Astra")
        self.assertNotContains(form, "max_tool_calls")
        self.assertNotContains(form, "max_output_tokens")
        self.assertContains(self.client.post(add, {**data, "user": ""}), "errorlist")
        self.assertRedirects(self.client.post(add, data), url)
        policy = AIBudget.objects.get(user=self.other_user)
        self.assertEqual(policy.model, "gpt-5.4-mini")
        edit = reverse("admin:estimates_aibudget_change", args=[policy.pk])
        self.assertContains(
            self.client.post(edit, {**data, "monthly_limit_usd": "-1"}), "errorlist"
        )
        self.assertRedirects(
            self.client.post(
                edit, {**data, "user": self.user.pk, "monthly_limit_usd": "0"}
            ),
            url,
        )
        policy.refresh_from_db()
        self.assertEqual(policy.user_id, self.other_user.pk)
        self.assertEqual(policy.monthly_limit_usd, 0)
        pool_delete = reverse("admin:estimates_aibudget_delete", args=[self.pool.pk])
        self.assertEqual(
            self.client.post(pool_delete, {"post": "yes"}).status_code, 403
        )
        delete = reverse("admin:estimates_aibudget_delete", args=[policy.pk])
        self.assertRedirects(self.client.post(delete, {"post": "yes"}), url)
        self.assertTrue(start_request(self.other_user, request()).uses_shared_budget)

    def test_month_filter_keeps_unconfirmed_costs_separate_and_usage_read_only(self):
        self.login_admin()
        url = reverse("admin:estimates_aiusage_changelist")
        entry = start_request(self.user, request())
        AIUsage.objects.filter(pk=entry.pk).update(
            started_at=datetime(2020, 1, 4, tzinfo=UTC), cost_nusd=USD
        )
        start_request(self.user, request())
        current = self.client.get(url)
        self.assertNotContains(current, "$1.00")
        self.assertContains(current, "Unconfirmed requests")
        self.assertEqual(current.context["cl"].result_list[0].unconfirmed_count, 1)
        previous = self.client.get(url, {"month": "2020-01"})
        self.assertContains(previous, "Shared pool $1.00")
        self.assertEqual(previous.context["cl"].result_list[0].unconfirmed_count, 0)
        for action in ("change", "delete"):
            self.assertEqual(
                self.client.post(
                    reverse(f"admin:estimates_aiusage_{action}", args=[entry.pk])
                ).status_code,
                403,
            )
        self.assertEqual(
            self.client.get(reverse("admin:estimates_aiusage_add")).status_code, 403
        )

    def test_overlapping_calls_can_finish_but_the_next_call_is_blocked(self):
        AIBudget.objects.update(monthly_limit_usd=Decimal("0.01"), model="gpt-6-luna")
        first = start_request(self.user, request())
        second = start_request(self.other_user, request())
        settle(first, response())
        with self.assertRaises(SpendingLimit):
            start_request(self.other_user, request())
        settle(second, response())
        settle(second, response())
        self.assertEqual(AIUsage.objects.count(), 2)
        self.assertEqual(
            sum(row.cost_nusd for row in AIUsage.objects.all()), 20_274_000
        )
