from datetime import datetime
from decimal import Decimal

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db.models import Case, F, OuterRef, Q, Sum, When, Window
from django.db.models.functions import RowNumber
from django.http import Http404
from django.utils import timezone

from .models import AIBudget, AIUsage, MealProposal, MealProposalRevision
from .spending import USD, SpendingLimit, month_range, monthly_usage, reservation_cost


def dollars(amount):
    return f"${Decimal(amount or 0) / USD:,.2f}"


@admin.register(AIBudget)
class AIBudgetAdmin(admin.ModelAdmin):
    ordering = ("user__username",)
    list_select_related = ("user",)
    actions = None
    fields = ("user", "monthly_usd", "model", "reasoning")

    def get_fields(self, request, obj=None):
        return ("budget", *self.fields[1:]) if obj else self.fields

    readonly_fields = ("budget",)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "user":
            kwargs["required"] = True
            kwargs["queryset"] = (
                get_user_model()
                .objects.filter(is_active=True, ai_budget__isnull=True)
                .order_by("username")
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def has_delete_permission(self, request, obj=None):
        # Deleting an override returns that user to the pool. The pool must stay.
        return bool(obj and obj.user_id and super().has_delete_permission(request, obj))

    @admin.display(description="Budget")
    def budget(self, obj):
        return str(obj)

    @admin.display(description="Model")
    def effective_model(self, obj):
        return obj.effective_model

    @admin.display(description="Reasoning")
    def reasoning_label(self, obj):
        return obj.get_reasoning_display()

    def get_list_display(self, request):
        rows = (
            monthly_usage(timezone.now())
            .values(owner=Case(When(shared=False, then=F("account_id"))))
            .annotate(
                spent=Sum("cost_nusd", default=0),
                held=Sum("reserved_nusd", filter=Q(cost_nusd=None), default=0),
            )
        )
        amounts = {row["owner"]: row for row in rows}

        @admin.display(description="Spent this month")
        def spent(obj):
            return dollars(amounts.get(obj.user_id, {}).get("spent"))

        @admin.display(description="Reserved")
        def reserved(obj):
            return dollars(amounts.get(obj.user_id, {}).get("held"))

        @admin.display(description="Status")
        def status(obj):
            row = amounts.get(obj.user_id, {})
            held = row.get("held", 0)
            available = int(obj.monthly_usd * USD) - row.get("spent", 0) - held
            if available <= 0:
                return "Paused"
            if obj.reasoning_error:
                return "Check reasoning"
            try:
                reservation = reservation_cost(
                    obj.effective_model, web_search=True, available=available, held=held
                )
            except SpendingLimit:
                return "Unknown price"
            return "Active" if reservation else "Insufficient for search"

        return (
            "budget",
            spent,
            reserved,
            "monthly_usd",
            status,
            "effective_model",
            "reasoning_label",
        )


class UsageMonth(admin.SimpleListFilter):
    title = "month"
    parameter_name = "month"

    def lookups(self, request, model_admin):
        start, _ = month_range(timezone.now())
        months = AIUsage.objects.filter(started_at__lt=start).dates(
            "started_at", "month", order="DESC"
        )
        return [(date.strftime("%Y-%m"), date.strftime("%B %Y")) for date in months]

    def choices(self, changelist):
        # The default is a single month, never an all-time sum.
        options = super().choices(changelist)
        yield {**next(options), "display": "Current month"}
        yield from options

    @staticmethod
    def selected(request):
        value = request.GET.get("month")
        try:
            when = datetime.strptime(value, "%Y-%m") if value else timezone.now()
        except ValueError:
            raise Http404 from None
        if when.date() > timezone.now().date():
            raise Http404
        return when

    def queryset(self, request, queryset):
        start, end = month_range(self.selected(request))
        return queryset.filter(started_at__gte=start, started_at__lt=end)


@admin.register(AIUsage)
class AIUsageAdmin(admin.ModelAdmin):
    list_display = ("account", "pool_spend", "individual_spend", "total", "reserved")
    list_display_links = None
    list_filter = (UsageMonth,)
    actions = None

    def changelist_view(self, request, extra_context=None):
        month = UsageMonth.selected(request)
        totals = monthly_usage(month).aggregate(
            shared=Sum("cost_nusd", filter=Q(shared=True)),
            total=Sum("cost_nusd"),
        )
        return super().changelist_view(
            request,
            {
                "title": f"AI spending · {month:%B %Y}",
                "subtitle": f"Shared pool {dollars(totals['shared'])} · Estimated total {dollars(totals['total'])}",
            },
        )

    def get_queryset(self, request):
        # Native admin needs one model instance per row. Keep just the first
        # request per account, with totals across that account's selected month.
        return (
            super()
            .get_queryset(request)
            .annotate(
                position=Window(RowNumber(), partition_by="account_id", order_by="pk"),
                username=get_user_model()
                .objects.filter(pk=OuterRef("account_id"))
                .values("username")[:1],
                pool=Window(
                    Sum("cost_nusd", filter=Q(shared=True)), partition_by="account_id"
                ),
                individual=Window(
                    Sum("cost_nusd", filter=Q(shared=False)), partition_by="account_id"
                ),
                held=Window(
                    Sum("reserved_nusd", filter=Q(cost_nusd=None)),
                    partition_by="account_id",
                ),
            )
            .filter(position=1)
            .order_by("username", "account_id")
        )

    @admin.display(description="User")
    def account(self, obj):
        return obj.username or f"Deleted account #{obj.account_id}"

    @admin.display(description="Shared")
    def pool_spend(self, obj):
        return dollars(obj.pool)

    @admin.display(description="Individual")
    def individual_spend(self, obj):
        return dollars(obj.individual)

    def total(self, obj):
        return dollars((obj.pool or 0) + (obj.individual or 0))

    def reserved(self, obj):
        return dollars(obj.held)

    def has_view_permission(self, request, obj=None):
        return obj is None and super().has_view_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class MealProposalRevisionInline(admin.TabularInline):
    model = MealProposalRevision
    extra = 0
    fields = (
        "revision_number",
        "kind",
        "follow_up",
        "message",
        "parent_revision",
        "created_by",
        "created_at",
    )
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MealProposal)
class MealProposalAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "owner",
        "entry_date",
        "status",
        "generator",
        "provider_model",
        "created_at",
    )
    list_filter = ("status", "generator", "entry_date")
    search_fields = ("name", "description", "owner__email")
    readonly_fields = (
        "owner",
        "description",
        "entry_date",
        "name",
        "status",
        "generator",
        "provider_name",
        "provider_model",
        "provider_response_id",
        "confidence_score",
        "items",
        "accepted_meal",
        "accepted_at",
        "created_at",
        "updated_at",
    )
    inlines = (MealProposalRevisionInline,)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MealProposalRevision)
class MealProposalRevisionAdmin(admin.ModelAdmin):
    list_display = (
        "proposal",
        "revision_number",
        "kind",
        "created_by",
        "created_at",
    )
    list_filter = ("kind", "created_at")
    search_fields = ("proposal__name", "proposal__owner__email")
    readonly_fields = (
        "proposal",
        "revision_number",
        "kind",
        "name",
        "items",
        "follow_up",
        "message",
        "parent_revision",
        "created_by",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
