from django.conf import settings
from rest_framework import serializers

from .models import Feedback


class PrivateFeedbackSerializer(serializers.Serializer):
    submission_id = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=Feedback.Kind)
    description = serializers.CharField(max_length=2000)
    page = serializers.ChoiceField(choices=Feedback.Page, default=Feedback.Page.OTHER)


class PublicFeedbackSerializer(serializers.Serializer):
    submission_id = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=Feedback.Kind)
    description = serializers.CharField(max_length=2000, trim_whitespace=False)
    repository = serializers.CharField(max_length=160)

    def validate_description(self, value):
        if not value.strip():
            raise serializers.ValidationError("Enter a description.")
        return value

    def validate_repository(self, value):
        if not settings.FEEDBACK_REPOSITORY or value != settings.FEEDBACK_REPOSITORY:
            raise serializers.ValidationError(
                "The public feedback destination has changed."
            )
        return value
