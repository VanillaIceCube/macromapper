from django.contrib import admin
from django.urls import include, path

from apps.feedback.views import (
    FeedbackIntake,
    PublicFeedbackConfiguration,
    PublicFeedbackIntake,
)
from apps.mcp.framework.routing import urlpatterns as mcp_urlpatterns

admin.site.site_header = "MacroMapper administration"
admin.site.site_title = "MacroMapper admin"
admin.site.index_title = "Data management"

urlpatterns = mcp_urlpatterns() + [
    path("admin/", admin.site.urls),
    path(
        "api/feedback/public/config/",
        PublicFeedbackConfiguration.as_view(),
        name="public-feedback-config",
    ),
    path(
        "api/feedback/public/",
        PublicFeedbackIntake.as_view(),
        name="public-feedback-intake",
    ),
    path("api/feedback/", FeedbackIntake.as_view(), name="feedback-intake"),
    path("api/", include("apps.foods.urls")),
    path("api/", include("apps.estimates.urls")),
    path("api/", include("apps.meals.urls")),
    path("api/", include("apps.notifications.urls")),
    path("api/", include("apps.settings.urls")),
    path("auth/", include("apps.authentication.urls")),
]
