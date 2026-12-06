"""Private intake and public feedback publication for the API and MCP tools."""

import logging
from datetime import timedelta
from types import SimpleNamespace

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from rest_framework.exceptions import APIException, NotFound, Throttled
from rest_framework.throttling import UserRateThrottle

from . import publishing
from .models import Feedback, PublicFeedbackReceipt
from .serializers import PublicFeedbackSerializer
from .tasks import enqueue_triage, publication_confirmed

logger = logging.getLogger(__name__)


class FeedbackThrottle(UserRateThrottle):
    scope = "feedback"
    rate = "10/hour"


class SubmissionConflict(APIException):
    status_code = 409
    default_detail = "This submission ID has already been used."


class PublicationPending(APIException):
    status_code = 503
    default_detail = (
        "GitHub could not confirm publication. Retry with the same submission ID."
    )


def save_private_feedback(user, *, submission_id, **values):
    feedback, created = Feedback.objects.get_or_create(
        user=user,
        submission_id=submission_id,
        defaults={**values, "app_version": settings.FEEDBACK_APP_VERSION},
    )
    if not created and any(
        getattr(feedback, key) != value for key, value in values.items()
    ):
        raise SubmissionConflict()
    return created


def public_repository():
    if (
        settings.FEEDBACK_ENABLED
        and settings.FEEDBACK_PUBLIC_ENABLED
        and settings.FEEDBACK_GITHUB_APP_ID
        and settings.FEEDBACK_GITHUB_PRIVATE_KEY
    ):
        return settings.FEEDBACK_REPOSITORY or None
    return None


def published_issue(repository, number):
    return {
        "issue_number": number,
        "issue_url": f"https://github.com/{repository}/issues/{number}",
    }


def _submission_receipt(user, values):
    digest = salted_hmac(
        "public-feedback",
        values["kind"] + "\\0" + values["description"],
        algorithm="sha256",
    ).hexdigest()
    receipt, _ = PublicFeedbackReceipt.objects.get_or_create(
        user=user,
        submission_id=values["submission_id"],
        defaults={"payload_digest": digest, "repository": values["repository"]},
    )
    if receipt.payload_digest != digest or receipt.repository != values["repository"]:
        raise SubmissionConflict()
    return receipt


@transaction.atomic
def _claim_publication(receipt):
    claimed = PublicFeedbackReceipt.objects.filter(
        pk=receipt.pk, publish_started=False
    ).update(publish_started=True)
    if claimed and settings.FEEDBACK_TRIAGE_ENABLED:
        # Schedule recovery before contacting GitHub in case the web process dies after posting.
        enqueue_triage(receipt.pk, run_after=timezone.now() + timedelta(minutes=2))
    return bool(claimed)


def _publish_or_recover(receipt, values, user_agent):
    token = publishing.installation_token(receipt.repository)
    if not _claim_publication(receipt):
        number = publishing.find_published_issue(receipt, token)
        if not number:
            raise PublicationPending()
        return number, False

    try:
        return publishing.create_issue(receipt, values, user_agent, token), True
    except publishing.Rejected:
        # Only a definite refusal makes it safe to attempt another POST.
        PublicFeedbackReceipt.objects.filter(pk=receipt.pk).update(
            publish_started=False, triage_task_id=None
        )
        raise


def post_public_feedback(user, data, *, user_agent):
    if not public_repository():
        raise NotFound("Public feedback is unavailable.")
    throttle = FeedbackThrottle()
    if not throttle.allow_request(SimpleNamespace(user=user), None):
        raise Throttled(wait=throttle.wait())
    serializer = PublicFeedbackSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    values = serializer.validated_data
    receipt = _submission_receipt(user, values)
    if receipt.issue_number:
        return published_issue(receipt.repository, receipt.issue_number), False
    try:
        number, created = _publish_or_recover(receipt, values, user_agent)
    except publishing.PublishingError as exc:
        logger.warning(
            "Public feedback receipt %s is awaiting publication confirmation: %s",
            receipt.reference,
            exc,
        )
        raise PublicationPending() from exc
    with transaction.atomic():
        receipts = PublicFeedbackReceipt.objects.filter(pk=receipt.pk)
        receipts.update(issue_number=number)
        if settings.FEEDBACK_TRIAGE_ENABLED:
            publication_confirmed(receipts.get())
    return published_issue(receipt.repository, number), created
