from django.urls import path

from .views import (
    FeedbackIntake,
    PublicFeedbackConfiguration,
    PublicFeedbackIntake,
)

urlpatterns = [
    path(
        "feedback/public/config/",
        PublicFeedbackConfiguration.as_view(),
        name="public-feedback-config",
    ),
    path(
        "feedback/public/",
        PublicFeedbackIntake.as_view(),
        name="public-feedback-intake",
    ),
    path("feedback/", FeedbackIntake.as_view(), name="feedback-intake"),
]
