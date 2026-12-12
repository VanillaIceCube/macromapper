"""Account for paid meal requests separately from proposal publication."""

from datetime import UTC, datetime
from typing import NamedTuple

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F, OuterRef, Q, Sum
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from .models import AIBudget, AIUsage

USD = 1_000_000_000
SEARCH = 10_000_000  # $10 / 1,000 web searches


class Rates(NamedTuple):
    input: int
    cached: int
    output: int
    write: int
    extended_write: int


# Standard tier, nanodollars per token. https://developers.openai.com/api/docs/pricing
# Each pair is short context, then long context (over 272K input tokens).
MINI = Rates(750, 75, 4500, 750, 750)
PRICES = {
    "gpt-6-luna": (Rates(100, 10, 500, 125, 250), Rates(200, 20, 750, 250, 500)),
    "gpt-6.1-terra": (
        Rates(1000, 50, 5000, 1250, 2500),
        Rates(2000, 100, 7500, 2500, 5000),
    ),
    "gpt-6.2-sol": (
        Rates(2000, 100, 10000, 2500, 5000),
        Rates(4000, 200, 15000, 5000, 10000),
    ),
    "gpt-6.3-astra": (
        Rates(8000, 400, 40000, 10000, 20000),
        Rates(16000, 800, 60000, 20000, 40000),
    ),
    "gpt-5.6-luna": (Rates(200, 20, 1200, 250, 500), Rates(400, 40, 1800, 500, 1000)),
    "gpt-5.4-mini": (MINI, MINI),
}


class SpendingLimit(APIException):
    status_code = 429
    default_code = "ai_budget"


def allowance_message(balance, now):
    shared = balance.policy.user_id is None
    if not balance.policy.monthly_usd:
        scope = "the community" if shared else "your account"
        return f"AI estimates are paused for {scope}. You can still log meals manually."

    if balance.spent >= balance.policy.monthly_usd * USD:
        reason = (
            "The community AI allowance has been used up for this month."
            if shared
            else "You've reached your monthly AI allowance."
        )
    else:
        allowance = (
            "The remaining community AI allowance"
            if shared
            else "Your remaining AI allowance"
        )
        reason = f"{allowance} can't cover this request."
    _, reset = month_range(now)
    return f"{reason} It resets on {reset:%B} {reset.day}. You can still log meals manually."


def month_range(when):
    start = datetime(when.year, when.month, 1, tzinfo=UTC)
    end = start.replace(
        year=start.year + int(start.month == 12), month=start.month % 12 + 1
    )
    return start, end


def usage_month(month, now):
    if month is None:
        return now
    try:
        start = datetime.strptime(month, "%Y-%m").replace(tzinfo=UTC)
    except (TypeError, ValueError):
        raise ValidationError("Expected a UTC month in YYYY-MM format.") from None
    if start > now or start.strftime("%Y-%m") != month:
        raise ValidationError("Choose the current month or an earlier month.")
    return start


def monthly_usage(when):
    start, end = month_range(when)
    return AIUsage.objects.filter(started_at__gte=start, started_at__lt=end)


def usage_username():
    # Usage survives account deletion, so a username may no longer exist.
    return (
        get_user_model()
        .objects.filter(pk=OuterRef("account_id"))
        .values("username")[:1]
    )


def budget_for(actor):
    return AIBudget.objects.filter(user=actor).first() or AIBudget.objects.get(
        user=None
    )


BUDGET_TOTALS = {
    "spent": Sum("cost_nusd", default=0),
    "held": Sum("reserved_nusd", filter=Q(cost_nusd=None), default=0),
}


class Balance(NamedTuple):
    policy: AIBudget
    spent: int = 0
    held: int = 0

    @property
    def remaining(self):
        return max(0, int(self.policy.monthly_usd * USD) - self.spent - self.held)

    def reservation(self, *, web_search):
        model = self.policy.effective_model
        if self.policy.reasoning_error or model not in PRICES:
            return 0
        short, long = PRICES[model]
        fee = SEARCH if web_search else 0
        ceiling = 272_000 if model == "gpt-5.4-mini" else 922_000
        full = ceiling * long.extended_write + 128_000 * long.output + fee
        remaining = self.remaining
        if remaining >= full:
            return full

        # A full context can cost more than the monthly allowance. Let one
        # request hold the balance if it covers a reference request.
        estimate = 2_000 * short.input + 1_000 * short.output + fee
        if self.held or remaining < estimate:
            return 0
        return remaining


def budget_balance(policy, when):
    usage = monthly_usage(when).filter(shared=policy.user_id is None)
    if policy.user_id is not None:
        usage = usage.filter(account_id=policy.user_id)
    return Balance(policy, **usage.aggregate(**BUDGET_TOTALS))


@transaction.atomic
def reserve(actor, request):
    # SQLite ignores SELECT FOR UPDATE. Take the writer lock before reading
    # balances, and release it before waiting for the provider.
    if not AIBudget.objects.filter(user=None).update(monthly_usd=F("monthly_usd")):
        raise SpendingLimit("AI settings are unavailable. Log the meal manually.")
    policy = budget_for(actor)
    model = policy.effective_model
    now = timezone.now()
    balance = budget_balance(policy, now)
    reservation = balance.reservation(web_search=bool(request.get("tools")))
    if not reservation:
        if policy.reasoning_error:
            raise SpendingLimit("AI settings are unavailable. Log the meal manually.")
        if model not in PRICES:
            raise SpendingLimit("AI pricing is unavailable. Log the meal manually.")
        raise SpendingLimit(allowance_message(balance, now))
    request.update(model=model, service_tier="default")
    if policy.reasoning:
        request["reasoning"] = {"effort": policy.reasoning}
    return AIUsage.objects.create(
        account_id=actor.pk,
        shared=policy.user_id is None,
        started_at=now,
        model=model,
        operation=request["text_format"].__name__,
        reserved_nusd=reservation,
    )


def settle(entry, response):
    """Missing or ambiguous usage stays reserved, never counted as measured."""
    usage = getattr(response, "usage", None)
    if usage is None:
        return
    details = usage.input_tokens_details
    cached = details.cached_tokens
    written = getattr(details, "cache_write_tokens", 0) or 0
    ttl = getattr(details, "cache_write_tokens_details", None)
    extended = ttl.ttl_12h_tokens if ttl else 0
    ordinary = usage.input_tokens - cached - written
    if min(ordinary, cached, written - extended, extended, usage.output_tokens) < 0:
        return
    short, long = PRICES[entry.model]
    rates = long if usage.input_tokens > 272_000 else short
    searches = sum(item.type == "web_search_call" for item in response.output)
    cost = (
        ordinary * rates.input
        + cached * rates.cached
        + (written - extended) * rates.write
        + extended * rates.extended_write
        + usage.output_tokens * rates.output
        + searches * SEARCH
    )
    AIUsage.objects.filter(pk=entry.pk, cost_nusd=None).update(
        cost_nusd=cost,
        input_tokens=usage.input_tokens,
        cached_tokens=cached,
        cache_write_tokens=written,
        output_tokens=usage.output_tokens,
        searches=searches,
    )
