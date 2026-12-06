import re

from django import forms
from django.conf import settings
from django.contrib import admin
from django.core.exceptions import ValidationError

from .models import Feedback, ReviewedHandoff


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("id", "kind", "status", "created_at", "page")
    list_filter = ("kind", "status")
    ordering = ("-created_at",)
    fieldsets = [
        ("Submission", {"fields": ("user", "kind", "description")}),
        ("Automatically recorded", {"fields": ("page", "app_version", "created_at")}),
        ("Review", {"fields": ("status",)}),
    ]
    readonly_fields = (
        "user",
        "kind",
        "description",
        "page",
        "app_version",
        "created_at",
    )

    def has_add_permission(self, request):
        return False


class HandoffApprovalForm(forms.ModelForm):
    approve = forms.BooleanField(
        label="I approve publication of this redacted text to the configured repository."
    )

    class Meta:
        model = ReviewedHandoff
        fields = (
            "feedback",
            "summary",
            "area",
            "impact",
            "reproduction",
            "user_priority",
        )

    def clean(self):
        values = super().clean()
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", settings.FEEDBACK_REPOSITORY, re.ASCII):
            raise ValidationError(
                "Configure the feedback destination as owner/repository before approving a handoff."
            )
        return values


@admin.register(ReviewedHandoff)
class ReviewedHandoffAdmin(admin.ModelAdmin):
    form = HandoffApprovalForm
    list_display = ("summary", "repository", "approved_by", "approved_at")
    raw_id_fields = ("feedback",)

    def get_fields(self, request, obj=None):
        if obj:
            return (
                "feedback",
                "repository",
                "approved_by",
                "approved_at",
                "approved_text",
            )
        return ("destination", *HandoffApprovalForm.Meta.fields, "approve")

    def get_readonly_fields(self, request, obj=None):
        return self.get_fields(request, obj) if obj else ("destination",)

    @admin.display(description="Publication destination")
    def destination(self, obj):
        return settings.FEEDBACK_REPOSITORY or "Unconfigured"

    def has_add_permission(self, request):
        return super().has_add_permission(request) and request.user.has_perm(
            "feedback.view_feedback"
        )

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        obj.repository = settings.FEEDBACK_REPOSITORY
        obj.approved_by = request.user
        super().save_model(request, obj, form, change)
