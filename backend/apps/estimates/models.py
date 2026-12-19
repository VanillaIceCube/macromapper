from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.meals.models import MealCategory


class AIBudget(models.Model):
    """A null user is the shared pool. An individual limit replaces it."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="ai_budget",
    )

    monthly_limit_usd = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("5.00"),
        validators=[MinValueValidator(0)],
    )

    model = models.CharField(
        max_length=60,
        blank=True,
        choices=[
            ("", "Server default"),
            ("gpt-6-luna", "GPT-6 Luna"),
            ("gpt-6.1-terra", "GPT-6.1 Terra"),
            ("gpt-6.2-sol", "GPT-6.2 Sol"),
            ("gpt-6.3-astra", "GPT-6.3 Astra"),
            ("gpt-5.6-luna", "GPT-5.6 Luna"),
            ("gpt-5.4-mini", "GPT-5.4 mini"),
        ],
    )
    reasoning_effort = models.CharField(
        max_length=10,
        blank=True,
        choices=[
            ("", "Model default"),
            ("none", "None"),
            ("low", "Low"),
            ("medium", "Medium"),
            ("high", "High"),
            ("xhigh", "Extra high"),
            ("max", "Max"),
        ],
        help_text="Sol and Astra require reasoning. GPT-5.4 mini supports up to Extra high.",
    )

    class Meta:
        verbose_name = "AI budget"
        constraints = [
            models.UniqueConstraint(
                models.Value(1),
                condition=models.Q(user__isnull=True),
                name="one_shared_ai_budget",
            ),
            models.CheckConstraint(
                condition=models.Q(monthly_limit_usd__gte=0),
                name="nonnegative_ai_budget",
            ),
        ]

    @property
    def effective_model(self):
        return self.model or settings.OPENAI_MEAL_ESTIMATION_MODEL

    @property
    def reasoning_error(self):
        if self.reasoning_effort == "none" and self.effective_model in {
            "gpt-6.2-sol",
            "gpt-6.3-astra",
        }:
            return "Sol and Astra require reasoning. Choose Model default or Low through Max."
        if self.reasoning_effort == "max" and self.effective_model == "gpt-5.4-mini":
            return "GPT-5.4 mini supports up to Extra high. Choose a lower effort."
        return None

    def clean(self):
        super().clean()
        if error := self.reasoning_error:
            raise ValidationError({"reasoning_effort": error})

    def __str__(self):
        return str(self.user) if self.user_id else "Shared pool"


class AIUsage(models.Model):
    """One row per Responses request. A null cost means usage is unconfirmed."""

    # Deleting a user or an override must never replenish a pool.
    account_id = models.PositiveBigIntegerField()
    uses_shared_budget = models.BooleanField()

    operation = models.CharField(max_length=64)
    model = models.CharField(max_length=60)

    input_tokens = models.PositiveIntegerField(default=0)
    cached_tokens = models.PositiveIntegerField(default=0)
    cache_write_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    web_search_count = models.PositiveIntegerField(default=0)
    cost_nusd = models.PositiveBigIntegerField(null=True)

    started_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name_plural = "Monthly AI spending"
        indexes = [
            models.Index(fields=["uses_shared_budget", "started_at"]),
            models.Index(fields=["account_id", "started_at"]),
        ]


class MealProposal(models.Model):
    """Private proposal identity and lifecycle. Its current revision owns the meal."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACCEPTED = "accepted", "Accepted"

    class EstimationMethod(models.TextChoices):
        CATALOG = "catalog", "Catalog"
        AI = "ai", "AI"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="meal_proposals",
    )
    current_revision = models.OneToOneField(
        "MealProposalRevision",
        on_delete=models.RESTRICT,
        related_name="current_for_proposal",
        null=True,
        blank=True,
        editable=False,
    )

    original_description = models.TextField(max_length=2000, blank=True)

    estimation_method = models.CharField(max_length=16, choices=EstimationMethod)
    estimation_provider = models.CharField(max_length=80, blank=True)
    estimation_model = models.CharField(max_length=120, blank=True)
    estimation_response_id = models.CharField(max_length=160, blank=True)
    confidence_score = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("1"))],
    )

    meal_entry = models.ForeignKey(
        "meals.MealEntry",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="accepted_proposals",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    accepted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["owner", "created_at"], name="proposal_owner_created")
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(meal_entry__isnull=True)
                | models.Q(accepted_at__isnull=False),
                name="proposal_entry_requires_acceptance",
            ),
            models.CheckConstraint(
                condition=models.Q(confidence_score__isnull=True)
                | models.Q(confidence_score__range=(0, 1)),
                name="proposal_confidence_range",
            ),
        ]

    def clean(self):
        super().clean()
        if self.current_revision_id and self.current_revision.proposal_id != self.pk:
            raise ValidationError(
                {"current_revision": "Choose a revision of this proposal."}
            )

    @property
    def title(self):
        return self.current_revision.title

    @property
    def entry_date(self):
        return self.current_revision.entry_date

    @property
    def category(self):
        return self.current_revision.category

    @property
    def notes(self):
        return self.current_revision.notes

    @property
    def meal_items(self):
        return self.current_revision.meal_items

    @property
    def status(self):
        """Deleting a diary entry clears its link but never reopens the proposal."""
        return (
            self.Status.ACCEPTED if self.accepted_at is not None else self.Status.DRAFT
        )

    def __str__(self):
        if not self.current_revision_id:
            return f"Proposal {self.pk}"
        return f"{self.entry_date}: {self.title} ({self.status.label})"


class MealProposalRevision(models.Model):
    class RevisionType(models.TextChoices):
        GENERATED = "generated", "Generated"
        USER_REVIEWED = "user_reviewed", "User reviewed"
        AI_FOLLOW_UP = "ai_follow_up", "AI follow-up"
        ACCEPTED = "accepted", "Accepted"

    proposal = models.ForeignKey(
        MealProposal,
        on_delete=models.CASCADE,
        related_name="revisions",
    )
    revision_number = models.PositiveIntegerField()
    revision_type = models.CharField(max_length=24, choices=RevisionType)

    # Revisions saved before date tracking may have no known meal date.
    entry_date = models.DateField(null=True)
    category = models.CharField(
        max_length=5, choices=MealCategory, default=MealCategory.MEAL
    )
    title = models.CharField(max_length=120)
    notes = models.TextField(max_length=2000, blank=True)
    meal_items = models.JSONField(default=list, blank=True)

    change_request = models.CharField(max_length=500, blank=True)
    change_summary = models.CharField(max_length=300, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="meal_proposal_revisions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["revision_number", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(category__in=MealCategory.values),
                name="meal_proposal_revision_category_valid",
            ),
            models.UniqueConstraint(
                fields=["proposal", "revision_number"],
                name="unique_meal_proposal_revision_number",
            ),
            models.CheckConstraint(
                condition=models.Q(revision_number__gt=0),
                name="positive_proposal_revision_number",
            ),
        ]

    def __str__(self):
        return f"{self.title} (revision {self.revision_number})"
