from decimal import Decimal

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db.models import Case, Count, F, Q, Sum, When, Window
from django.db.models.functions import RowNumber
from django.http import Http404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from . import spending
from .models import AIBudget, AIUsage, MealProposal, MealProposalRevision


def dollars(amount):
    return f"${Decimal(amount or 0) / spending.USD:,.2f}"


@admin.register(AIBudget)
class AIBudgetAdmin(admin.ModelAdmin):
    ordering = ("user__username",)
    list_select_related = ("user",)
    actions = None
    fields = ("user", "monthly_limit_usd", "model", "reasoning_effort")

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

    def get_list_display(self, request):
        rows = (
            spending.monthly_usage(timezone.now())
            .values(owner=Case(When(uses_shared_budget=False, then=F("account_id"))))
            .annotate(spent=Sum("cost_nusd", default=0))
        )
        amounts = {row["owner"]: row["spent"] for row in rows}

        @admin.display(description="Spent this month")
        def spent(obj):
            return dollars(amounts.get(obj.user_id, 0))

        @admin.display(description="Status")
        def status(obj):
            return spending.Balance(obj, amounts.get(obj.user_id, 0)).status

        return (
            "budget",
            spent,
            "monthly_limit_usd",
            status,
            "effective_model",
            "reasoning_effort",
        )


class UsageMonth(admin.SimpleListFilter):
    title = "month"
    parameter_name = "month"

    def lookups(self, request, model_admin):
        start, _ = spending.month_range(timezone.now())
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
        try:
            return spending.usage_month(request.GET.get("month"), timezone.now())
        except ValidationError:
            raise Http404 from None

    def queryset(self, request, queryset):
        start, end = spending.month_range(self.selected(request))
        return queryset.filter(started_at__gte=start, started_at__lt=end)


@admin.register(AIUsage)
class AIUsageAdmin(admin.ModelAdmin):
    list_display = ("account", "pool_spend", "individual_spend", "total", "unconfirmed")
    list_display_links = None
    list_filter = (UsageMonth,)
    actions = None

    def changelist_view(self, request, extra_context=None):
        month = UsageMonth.selected(request)
        totals = spending.monthly_usage(month).aggregate(
            shared=Sum("cost_nusd", filter=Q(uses_shared_budget=True)),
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
                username=spending.usage_username(),
                pool=Window(
                    Sum("cost_nusd", filter=Q(uses_shared_budget=True)),
                    partition_by="account_id",
                ),
                individual=Window(
                    Sum("cost_nusd", filter=Q(uses_shared_budget=False)),
                    partition_by="account_id",
                ),
                unconfirmed_count=Window(
                    Count("pk", filter=Q(cost_nusd=None)),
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

    @admin.display(description="Unconfirmed requests")
    def unconfirmed(self, obj):
        return obj.unconfirmed_count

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
        "entry_date",
        "revision_type",
        "change_request",
        "change_summary",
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


class ProposalStatusFilter(admin.SimpleListFilter):
    title = "status"
    parameter_name = "status"

    def lookups(self, request, model_admin):
        return MealProposal.Status.choices

    def queryset(self, request, queryset):
        if self.value() in MealProposal.Status.values:
            return queryset.filter(
                accepted_at__isnull=self.value() == MealProposal.Status.DRAFT
            )
        return queryset


@admin.register(MealProposal)
class MealProposalAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "owner",
        "entry_date",
        "status",
        "estimation_method",
        "estimation_model",
        "created_at",
    )
    list_select_related = ("owner", "current_revision")
    list_filter = (
        ProposalStatusFilter,
        "estimation_method",
        "current_revision__entry_date",
    )
    search_fields = ("current_revision__title", "original_description", "owner__email")
    readonly_fields = (
        "owner",
        "current_revision",
        "original_description",
        "entry_date",
        "title",
        "notes",
        "status",
        "estimation_method",
        "estimation_provider",
        "estimation_model",
        "estimation_response_id",
        "confidence_score",
        "meal_items",
        "meal_entry",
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
        "entry_date",
        "revision_type",
        "created_by",
        "created_at",
    )
    list_select_related = ("proposal__current_revision", "created_by")
    list_filter = ("revision_type", "created_at")
    search_fields = ("title", "proposal__owner__email")
    readonly_fields = (
        "proposal",
        "revision_number",
        "entry_date",
        "revision_type",
        "title",
        "notes",
        "meal_items",
        "change_request",
        "change_summary",
        "created_by",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
