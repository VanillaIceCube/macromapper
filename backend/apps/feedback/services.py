"""Public feedback publication for the API and MCP tools."""

import logging
from types import SimpleNamespace

from django.conf import settings
from rest_framework.exceptions import APIException, NotFound, Throttled
from rest_framework.throttling import UserRateThrottle

from . import publishing
from .serializers import PublicFeedbackSerializer

logger = logging.getLogger(__name__)


class FeedbackThrottle(UserRateThrottle):
    scope = "feedback"
    rate = "10/hour"


class PublicationFailed(APIException):
    status_code = 503
    default_detail = (
        "Could not confirm publication. Check GitHub before submitting again."
    )


def public_repository():
    if (
        settings.FEEDBACK_PUBLIC_ENABLED
        and settings.FEEDBACK_GITHUB_APP_ID
        and settings.FEEDBACK_GITHUB_PRIVATE_KEY
    ):
        return settings.FEEDBACK_REPOSITORY or None
    return None


def post_public_feedback(user, data, *, user_agent):
    if not public_repository():
        raise NotFound("Public feedback is unavailable.")
    throttle = FeedbackThrottle()
    if not throttle.allow_request(SimpleNamespace(user=user), None):
        raise Throttled(wait=throttle.wait())
    serializer = PublicFeedbackSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    values = serializer.validated_data
    repository = values["repository"]
    try:
        token = publishing.installation_token(repository)
        number = publishing.create_issue(values, user_agent, token)
    except publishing.PublishingError as exc:
        logger.warning("Could not confirm feedback in %s: %s", repository, exc)
        raise PublicationFailed() from exc
    return {
        "issue_number": number,
        "issue_url": f"https://github.com/{repository}/issues/{number}",
    }
