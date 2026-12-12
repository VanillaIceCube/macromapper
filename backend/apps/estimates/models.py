from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class AIBudget(models.Model):
    """A null user is the shared pool. An individual limit replaces it."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="ai_budget",
    )
    monthly_usd = models.DecimalField(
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
    reasoning = models.CharField(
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

    @property
    def effective_model(self):
        return self.model or settings.OPENAI_MEAL_ESTIMATION_MODEL

    @property
    def reasoning_error(self):
        if self.reasoning == "none" and self.effective_model in {
            "gpt-6.2-sol",
            "gpt-6.3-astra",
        }:
            return "Sol and Astra require reasoning. Choose Model default or Low through Max."
        if self.reasoning == "max" and self.effective_model == "gpt-5.4-mini":
            return "GPT-5.4 mini supports up to Extra high. Choose a lower effort."
        return None

    def clean(self):
        super().clean()
        if error := self.reasoning_error:
            raise ValidationError({"reasoning": error})

    class Meta:
        verbose_name = "AI budget"
        constraints = [
            models.UniqueConstraint(
                models.Value(1),
                condition=models.Q(user__isnull=True),
                name="one_shared_ai_budget",
            ),
            models.CheckConstraint(
                condition=models.Q(monthly_usd__gte=0), name="nonnegative_ai_budget"
            ),
        ]

    def __str__(self):
        return str(self.user) if self.user_id else "Shared pool"


class AIUsage(models.Model):
    """One reservation per Responses request. Amounts use integer billionths of USD."""

    # Deleting a user or an override must never replenish a pool.
    account_id = models.PositiveBigIntegerField()
    shared = models.BooleanField()
    started_at = models.DateTimeField(default=timezone.now)
    operation = models.CharField(max_length=64)
    model = models.CharField(max_length=60)
    reserved_nusd = models.PositiveBigIntegerField()
    cost_nusd = models.PositiveBigIntegerField(null=True)
    input_tokens = models.PositiveIntegerField(default=0)
    cached_tokens = models.PositiveIntegerField(default=0)
    cache_write_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    searches = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name_plural = "Monthly AI spending"
        indexes = [
            models.Index(fields=["shared", "started_at"]),
            models.Index(fields=["account_id", "started_at"]),
        ]


class MealProposal(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACCEPTED = "accepted", "Accepted"

    class Generator(models.TextChoices):
        CATALOG = "catalog", "Catalog"
        OPENAI = "openai", "OpenAI"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="meal_proposals",
    )
    description = models.TextField(max_length=2000)
    entry_date = models.DateField(db_index=True)
    name = models.CharField(max_length=120)
    notes = models.TextField(max_length=2000, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status,
        default=Status.DRAFT,
    )
    generator = models.CharField(max_length=16, choices=Generator)
    provider_name = models.CharField(max_length=80, blank=True)
    provider_model = models.CharField(max_length=120, blank=True)
    provider_response_id = models.CharField(max_length=160, blank=True)
    confidence_score = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("1"))],
    )
    items = models.JSONField(default=list)
    accepted_meal = models.OneToOneField(
        "meals.MealEntry",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="accepted_proposal",
    )
    accepted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["owner", "status", "created_at"])]

    def __str__(self):
        return f"{self.entry_date}: {self.name} ({self.get_status_display()})"


class MealProposalRevision(models.Model):
    class Kind(models.TextChoices):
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
    kind = models.CharField(max_length=24, choices=Kind)
    name = models.CharField(max_length=120)
    notes = models.TextField(max_length=2000, blank=True)
    items = models.JSONField(default=list)
    follow_up = models.CharField(max_length=500, blank=True)
    message = models.CharField(max_length=300, blank=True)
    parent_revision = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="child_revisions",
    )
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
            models.UniqueConstraint(
                fields=["proposal", "revision_number"],
                name="unique_meal_proposal_revision_number",
            )
        ]

    def clean(self):
        super().clean()
        if (
            self.parent_revision_id
            and self.parent_revision.proposal_id != self.proposal_id
        ):
            raise ValidationError(
                {"parent_revision": "The parent must belong to the same proposal."}
            )

    def __str__(self):
        return f"{self.proposal} revision {self.revision_number}"
