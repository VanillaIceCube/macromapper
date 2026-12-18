"""Account for paid meal requests separately from proposal publication."""

from datetime import UTC, datetime
from typing import NamedTuple

from django.contrib.auth import get_user_model
from django.db.models import OuterRef, Sum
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


def allowance_message(policy, now):
    shared = policy.user_id is None
    if not policy.monthly_limit_usd:
        scope = "the community" if shared else "your account"
        return f"AI estimates are paused for {scope}. You can still log meals manually."

    reason = (
        "The community AI allowance has been used up for this month."
        if shared
        else "You've reached your monthly AI allowance."
    )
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
    personal = AIBudget.objects.filter(user=actor).first()
    if personal:
        return personal
    try:
        return AIBudget.objects.get(user=None)
    except AIBudget.DoesNotExist:
        raise SpendingLimit(
            "AI settings are unavailable. Log the meal manually."
        ) from None


class Balance(NamedTuple):
    policy: AIBudget
    spent: int

    @property
    def remaining(self):
        return max(0, int(self.policy.monthly_limit_usd * USD) - self.spent)

    @property
    def status(self):
        if not self.policy.monthly_limit_usd:
            return "Paused"
        if not self.remaining:
            return "Exhausted"
        if self.policy.reasoning_error:
            return "Check reasoning"
        if self.policy.effective_model not in PRICES:
            return "Unknown price"
        return "Active"


def budget_balance(policy, when):
    usage = monthly_usage(when).filter(uses_shared_budget=policy.user_id is None)
    if policy.user_id is not None:
        usage = usage.filter(account_id=policy.user_id)
    spent = usage.aggregate(total=Sum("cost_nusd", default=0))["total"]
    return Balance(policy, spent)


def start_request(actor, request):
    """Check recorded spend before each call. Concurrent calls can cross the limit."""
    policy = budget_for(actor)
    now = timezone.now()
    if not budget_balance(policy, now).remaining:
        raise SpendingLimit(allowance_message(policy, now))
    model = policy.effective_model
    if policy.reasoning_error:
        raise SpendingLimit("AI settings are unavailable. Log the meal manually.")
    if model not in PRICES:
        raise SpendingLimit("AI pricing is unavailable. Log the meal manually.")
    request.update(model=model, service_tier="default")
    if policy.reasoning_effort:
        request["reasoning"] = {"effort": policy.reasoning_effort}
    return AIUsage.objects.create(
        account_id=actor.pk,
        uses_shared_budget=policy.user_id is None,
        started_at=now,
        model=model,
        operation=request["text_format"].__name__,
    )


def settle(entry, response):
    """Only confirmed usage contributes to monthly spending."""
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
        web_search_count=searches,
    )
