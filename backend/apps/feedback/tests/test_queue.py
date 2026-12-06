from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.tasks import TaskResultStatus
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django_tasks_db.models import DBTaskResult
from rest_framework.test import APIClient

from .. import publishing, triage
from ..models import PublicFeedbackReceipt
from ..tasks import recover_worker, retry_issue, triage_feedback


class FeedbackQueueMigrationTests(TransactionTestCase):
    def migrate(self, name):
        executor = MigrationExecutor(connection)
        target = [("feedback", name)]
        executor.migrate(target)
        return executor.loader.project_state(target).apps

    def test_upgrade_preserves_pending_work_and_rollback_restores_it(self):
        previous = "0004_feedback_triage_queue"
        current = "0005_django_tasks"
        legacy = self.migrate(previous)
        self.addCleanup(self.migrate, current)
        user = get_user_model().objects.create_user(username="existing-feedback")
        receipts = legacy.get_model("feedback", "PublicFeedbackReceipt").objects
        now = timezone.now()

        def receipt(**values):
            return receipts.create(
                user_id=user.pk,
                repository="owner/demo",
                submission_id=uuid4(),
                **values,
            )

        pending = receipt(
            publish_started=True,
            triage_due_at=now,
            triage_claim=uuid4(),
            triage_attempts=2,
        )
        finished = receipt(publish_started=True, triaged_at=now)
        rejected = receipt(publish_started=False, triage_due_at=now)
        self.migrate(current)
        upgraded = PublicFeedbackReceipt.objects.get(pk=pending.pk)
        job = DBTaskResult.objects.get(pk=upgraded.triage_task_id)
        self.assertEqual(job.args_kwargs, {"args": [pending.pk], "kwargs": {}})
        self.assertEqual(job.run_after, now)
        self.assertEqual(job.status, TaskResultStatus.READY)
        self.assertEqual(upgraded.triage_attempts, 2)
        self.assertFalse(
            PublicFeedbackReceipt.objects.filter(
                pk__in=[finished.pk, rejected.pk], triage_task_id__isnull=False
            ).exists()
        )
        restored = (
            self.migrate(previous)
            .get_model("feedback", "PublicFeedbackReceipt")
            .objects
        )
        self.assertIsNotNone(restored.get(pk=pending.pk).triage_due_at)
        self.assertIsNone(restored.get(pk=finished.pk).triage_due_at)
        self.assertFalse(DBTaskResult.objects.filter(pk=job.pk).exists())


@override_settings(
    FEEDBACK_ENABLED=True,
    FEEDBACK_PUBLIC_ENABLED=True,
    FEEDBACK_GITHUB_APP_ID="123",
    FEEDBACK_GITHUB_PRIVATE_KEY="test",
    FEEDBACK_TRIAGE_ENABLED=True,
    FEEDBACK_REPOSITORY="owner/demo",
    FEEDBACK_SEARCH_REPOS=["demo", "other"],
)
class FeedbackWorkerTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.client = APIClient()
        self.client.force_authenticate(
            get_user_model().objects.create_user(username="reader")
        )
        self.data = dict(
            submission_id=str(uuid4()),
            kind="bug",
            description="Public feedback",
            repository="owner/demo",
        )
        self.run_triage = self.enterContext(patch.object(triage, "run"))
        self.enterContext(
            patch.object(publishing, "installation_token", return_value="source")
        )
        self.create = self.enterContext(
            patch.object(publishing, "create_issue", return_value=33)
        )

    def post(self):
        return self.client.post(
            reverse("public-feedback-intake"), self.data, format="json"
        )

    def run_worker(self):
        # The real worker otherwise replaces the test runner's signal handlers.
        with patch(
            "django_tasks_db.management.commands.db_worker.Worker.configure_signals"
        ):
            call_command(
                "db_worker",
                queue_name="feedback",
                batch=True,
                reload=False,
                startup_delay=False,
                interval=0,
                worker_id="feedback",
                verbosity=0,
            )

    def queued_job(self):
        return DBTaskResult.objects.get(
            pk=PublicFeedbackReceipt.objects.get().triage_task_id
        )

    def test_submission_returns_before_worker_and_replay_shares_job(self):
        self.assertEqual(
            self.post().json(),
            {
                "issue_number": 33,
                "issue_url": "https://github.com/owner/demo/issues/33",
            },
        )
        self.assertEqual(self.post().status_code, 200)
        self.create.assert_called_once()
        self.run_triage.assert_not_called()
        job = self.queued_job()
        self.assertEqual(
            job.args_kwargs,
            {"args": [PublicFeedbackReceipt.objects.get().pk], "kwargs": {}},
        )
        self.assertEqual(DBTaskResult.objects.count(), 1)
        self.run_worker()
        self.assertEqual(self.post().status_code, 200)
        self.run_triage.assert_called_once()
        self.assertEqual(self.run_triage.call_args.args[0].issue_number, 33)
        self.assertIsNotNone(PublicFeedbackReceipt.objects.get().triaged_at)
        job.refresh_from_db()
        self.assertEqual(job.status, TaskResultStatus.SUCCESSFUL)

    def test_transient_failure_schedules_retry_and_completes_original_issue(self):
        self.post()
        self.run_triage.side_effect = publishing.PublishingError()
        self.run_worker()
        retry = self.queued_job()
        self.assertEqual(retry.status, TaskResultStatus.READY)
        self.assertGreater(retry.run_after, timezone.now())
        self.assertEqual(DBTaskResult.objects.count(), 2)
        self.assertIsNone(PublicFeedbackReceipt.objects.get().triaged_at)
        self.run_triage.side_effect = None
        retry_issue(33)
        self.run_worker()
        receipt = PublicFeedbackReceipt.objects.get()
        self.assertEqual(receipt.triage_attempts, 2)
        self.assertIsNotNone(receipt.triaged_at)
        self.create.assert_called_once()

    def test_interrupted_worker_resumes_its_claim_and_excludes_live_workers(self):
        self.post()
        job = self.queued_job()
        job.claim("feedback")
        recover_worker("another-worker")
        with self.assertRaisesMessage(ValueError, "already being triaged"):
            retry_issue(33)
        self.run_worker()
        self.run_triage.assert_not_called()
        recover_worker("feedback")
        self.run_worker()
        self.run_triage.assert_called_once()
        self.assertIsNotNone(PublicFeedbackReceipt.objects.get().triaged_at)

    def test_recovers_a_published_issue_without_another_client_request(self):
        self.create.side_effect = publishing.PublishingError()
        self.assertEqual(self.post().status_code, 503)
        job = self.queued_job()
        self.assertGreater(job.run_after, timezone.now())
        DBTaskResult.objects.filter(pk=job.pk).update(run_after=timezone.now())
        with patch.object(publishing, "find_published_issue", return_value=44):
            self.run_worker()
        receipt = PublicFeedbackReceipt.objects.get()
        self.assertEqual(receipt.issue_number, 44)
        self.assertIsNotNone(receipt.triaged_at)
        self.assertEqual(self.post().json()["issue_number"], 44)
        self.create.assert_called_once()

    def test_definite_rejection_disarms_recovery(self):
        self.create.side_effect = publishing.Rejected()
        self.assertEqual(self.post().status_code, 503)
        self.assertIsNone(PublicFeedbackReceipt.objects.get().triage_task_id)
        DBTaskResult.objects.update(run_after=timezone.now())
        with patch.object(publishing, "find_published_issue") as find:
            self.run_worker()
        find.assert_not_called()
        self.run_triage.assert_not_called()

    @override_settings(FEEDBACK_TRIAGE_ENABLED=False)
    def test_disabled_triage_preserves_public_submission(self):
        self.assertEqual(self.post().status_code, 201)
        self.assertFalse(DBTaskResult.objects.exists())
        self.run_triage.assert_not_called()

    def test_pausing_queued_work_preserves_the_first_attempt(self):
        self.post()
        with self.settings(FEEDBACK_TRIAGE_ENABLED=False):
            self.run_worker()
        self.run_triage.assert_not_called()
        self.assertEqual(PublicFeedbackReceipt.objects.get().triage_attempts, 0)
        self.assertGreater(self.queued_job().run_after, timezone.now())
        retry_issue(33)
        self.run_worker()
        self.run_triage.assert_called_once()
        self.assertEqual(PublicFeedbackReceipt.objects.get().triage_attempts, 1)

    def test_enqueue_failure_rolls_back_claim_before_github_write(self):
        with patch.object(
            triage_feedback.__class__,
            "enqueue",
            side_effect=RuntimeError("queue unavailable"),
        ):
            with self.assertRaisesMessage(RuntimeError, "queue unavailable"):
                self.post()
        self.create.assert_not_called()
        self.assertFalse(PublicFeedbackReceipt.objects.get().publish_started)
        self.assertEqual(self.post().status_code, 201)

    @patch.object(publishing, "_issues_token", return_value="scoped-token")
    @patch.object(publishing, "github", return_value={"visibility": "public"})
    def test_triage_credentials_restrict_read_and_write_destinations(
        self, github, mint
    ):
        publishing.triage_token(["owner/demo", "owner/other"])
        mint.assert_called_with(["owner/demo", "owner/other"], "read")
        github.assert_not_called()
        with self.assertRaises(publishing.PublishingError):
            publishing.triage_token(["another/demo"], write=True)
        self.assertEqual(mint.call_count, 1)
        github.return_value = {"visibility": "private"}
        with self.assertRaises(publishing.PublishingError):
            publishing.triage_token(["owner/other"], write=True)
        mint.assert_called_with(["owner/other"], "write")
