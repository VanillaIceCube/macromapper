from django.urls import path

from .views import PublicFeedbackConfiguration, PublicFeedbackIntake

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
]
