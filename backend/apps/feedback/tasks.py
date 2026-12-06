"""Database-backed Django tasks for public feedback."""

import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.tasks import TaskResultStatus, task
from django.utils import timezone
from django_tasks_db.models import DBTaskResult

from . import publishing, triage
from .models import PublicFeedbackReceipt

logger = logging.getLogger(__name__)


@transaction.atomic
def enqueue_triage(receipt_id, *, run_after=None):
    # Both rows use the same database. A rollback must discard the job and its
    # receipt update together, including when publication has yet to reach GitHub.
    job = triage_feedback.using(run_after=run_after).enqueue(receipt_id)
    PublicFeedbackReceipt.objects.filter(pk=receipt_id).update(triage_task_id=job.id)


def publication_confirmed(receipt):
    if receipt.triaged_at:
        return
    if receipt.triage_task_id:
        # Wake the delayed recovery job as soon as the issue number is available.
        DBTaskResult.objects.filter(
            pk=receipt.triage_task_id, status=TaskResultStatus.READY
        ).update(run_after=timezone.now())
    else:
        enqueue_triage(receipt.pk)


@transaction.atomic
def _reschedule(owned, receipt_id, delay):
    # The operator or publisher may already have replaced or disarmed this job.
    if owned.update(triage_task_id=None):
        enqueue_triage(receipt_id, run_after=timezone.now() + delay)


@task(takes_context=True, queue_name="feedback")
def triage_feedback(context, receipt_id):
    owned = PublicFeedbackReceipt.objects.filter(
        pk=receipt_id,
        triage_task_id=context.task_result.id,
        publish_started=True,
        triaged_at__isnull=True,
    )
    if not settings.FEEDBACK_TRIAGE_ENABLED:
        _reschedule(owned, receipt_id, timedelta(hours=1))
        return

    with transaction.atomic():
        if not owned.update(triage_attempts=F("triage_attempts") + 1):
            return
        receipt = owned.get()
    try:
        if receipt.issue_number is None:
            token = publishing.installation_token(receipt.repository)
            number = publishing.find_published_issue(receipt, token)
            if number is None:
                raise publishing.PublishingError("Waiting for GitHub publication.")
            if not owned.update(issue_number=number):
                return
            receipt.issue_number = number
        triage.run(receipt)
        owned.update(triaged_at=timezone.now())
    except Exception as error:
        delay = timedelta(
            seconds=min(3600, 15 * 2 ** min(receipt.triage_attempts - 1, 8))
        )
        logger.warning(
            "Retrying feedback receipt %s after %s (attempt %s).",
            receipt_id,
            type(error).__name__,
            receipt.triage_attempts,
        )
        _reschedule(owned, receipt_id, delay)


def recover_worker(worker_id):
    """Before restarting this stopped worker, release its interrupted jobs."""
    interrupted = DBTaskResult.objects.running().filter(
        task_path=triage_feedback.module_path,
        queue_name=triage_feedback.queue_name,
    )
    for job in interrupted.only("pk", "worker_ids").iterator():
        if job.worker_ids[-1:] == [worker_id]:
            interrupted.filter(pk=job.pk, worker_ids=job.worker_ids).update(
                status=TaskResultStatus.READY, started_at=None
            )


@transaction.atomic
def retry_issue(issue_number):
    """Requeue a published report after an operator requests another pass."""
    if not settings.FEEDBACK_TRIAGE_ENABLED:
        raise ValueError("Feedback triage is disabled.")
    receipt = PublicFeedbackReceipt.objects.select_for_update().get(
        repository=settings.FEEDBACK_REPOSITORY,
        issue_number=issue_number,
        publish_started=True,
    )
    if receipt.triage_task_id:
        current = DBTaskResult.objects.filter(pk=receipt.triage_task_id)
        if current.filter(status=TaskResultStatus.READY).update(
            run_after=timezone.now()
        ):
            return
        if current.filter(status=TaskResultStatus.RUNNING).exists():
            raise ValueError("This feedback issue is already being triaged.")
    receipt.triaged_at = None
    receipt.save(update_fields=["triaged_at"])
    enqueue_triage(receipt.pk)
