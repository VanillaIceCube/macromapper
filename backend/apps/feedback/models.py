import uuid

from django.conf import settings
from django.db import models


class FeedbackKind(models.TextChoices):
    BUG = "bug", "Bug report"
    FEATURE = "feature", "Feature request"
    GENERAL = "general", "General feedback"


class Feedback(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "New"
        REVIEWED = "reviewed", "Reviewed"
        RESOLVED = "resolved", "Resolved"

    class Page(models.TextChoices):
        HOME = "home", "Home"
        WORKSPACE = "workspace", "Workspace"
        CONNECTIONS = "connections", "Connected apps"
        COMPONENTS = "components", "Components"
        SERVICES = "services", "Services"
        OTHER = "other", "Other"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    submission_id = models.UUIDField(editable=False)
    kind = models.CharField(max_length=10, choices=FeedbackKind)
    description = models.TextField(max_length=2000)
    page = models.CharField(max_length=12, choices=Page, default=Page.OTHER)
    app_version = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.NEW)

    class Meta:
        verbose_name_plural = "feedback"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "submission_id"], name="feedback_user_submission"
            )
        ]

    def __str__(self):
        return f"{self.get_kind_display()} #{self.pk}"


class ReviewedHandoff(models.Model):
    """The exact redacted text approved for one repository."""

    feedback = models.OneToOneField(Feedback, on_delete=models.CASCADE)
    reference = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    repository = models.CharField(max_length=160, editable=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, editable=False
    )
    approved_at = models.DateTimeField(auto_now_add=True)
    summary = models.CharField(max_length=160)
    area = models.CharField(max_length=120)
    impact = models.TextField(max_length=2000)
    reproduction = models.TextField(max_length=2000, blank=True)
    user_priority = models.CharField(max_length=160, blank=True)

    @property
    def approved_text(self):
        parts = [self.summary, f"Affected area: {self.area}", self.impact]
        if self.reproduction:
            parts.append(f"Reproduction: {self.reproduction}")
        if self.user_priority:
            parts.append(f"User-reported priority: {self.user_priority}")
        parts.append(f"Feedback reference: {self.reference}")
        return "\n\n".join(parts)

    def __str__(self):
        return self.summary


class PublicFeedbackReceipt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    submission_id = models.UUIDField()
    reference = models.UUIDField(default=uuid.uuid4, unique=True)
    repository = models.CharField(max_length=160)
    payload_digest = models.CharField(max_length=64)
    publish_started = models.BooleanField(default=False)
    issue_number = models.PositiveIntegerField(null=True)
    triage_task_id = models.UUIDField(null=True)
    triage_attempts = models.PositiveIntegerField(default=0)
    triaged_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "submission_id"], name="public_feedback_user_submission"
            )
        ]
