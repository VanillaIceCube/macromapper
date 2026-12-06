from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .. import publishing, queue, triage
from ..models import PublicFeedbackReceipt


@override_settings(
    FEEDBACK_ENABLED=True,
    FEEDBACK_PUBLIC_ENABLED=True,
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

    def test_submission_response_precedes_worker_and_replays_share_one_job(self):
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
        self.assertTrue(queue.process_next())
        self.assertFalse(queue.process_next())
        self.assertEqual(self.post().status_code, 200)
        self.assertFalse(queue.process_next())
        self.run_triage.assert_called_once()
        self.assertEqual(self.run_triage.call_args.args[0].issue_number, 33)
        self.assertIsNotNone(PublicFeedbackReceipt.objects.get().triaged_at)

    def test_transient_failure_retries_original_issue_and_excludes_active_claims(self):
        self.post()
        self.run_triage.side_effect = publishing.PublishingError()
        call_command("run_feedback_triage", once=True)
        receipt = PublicFeedbackReceipt.objects.get()
        self.assertGreater(receipt.triage_due_at, timezone.now())
        self.assertIsNone(receipt.triaged_at)
        self.assertFalse(queue.process_next())
        PublicFeedbackReceipt.objects.update(triage_claim=uuid4())
        with self.assertRaises(CommandError):
            call_command("run_feedback_triage", retry=33)
        # Simulate a dead worker. Another process can reclaim the expired lease.
        PublicFeedbackReceipt.objects.update(
            triage_due_at=timezone.now() - timedelta(seconds=1)
        )
        self.run_triage.side_effect = lambda receipt: self.assertFalse(
            queue.process_next()
        )
        self.assertTrue(queue.process_next())
        self.assertFalse(queue.process_next())
        receipt.refresh_from_db()
        self.assertEqual(receipt.triage_attempts, 2)
        self.assertIsNotNone(receipt.triaged_at)
        self.create.assert_called_once()

    def test_recovers_a_committed_github_issue_without_another_client_request(self):
        self.create.side_effect = publishing.PublishingError()
        self.assertEqual(self.post().status_code, 503)
        receipt = PublicFeedbackReceipt.objects.get()
        self.assertIsNone(receipt.issue_number)
        PublicFeedbackReceipt.objects.update(triage_due_at=timezone.now())
        with patch.object(publishing, "find_published_issue", return_value=44):
            self.assertTrue(queue.process_next())
        receipt.refresh_from_db()
        self.assertEqual(receipt.issue_number, 44)
        self.assertEqual(
            self.post().json(),
            {
                "issue_number": 44,
                "issue_url": "https://github.com/owner/demo/issues/44",
            },
        )
        self.assertIsNotNone(receipt.triaged_at)
        self.create.assert_called_once()

    def test_definite_rejection_cancels_recovery(self):
        self.create.side_effect = publishing.Rejected()
        self.assertEqual(self.post().status_code, 503)
        self.assertIsNone(PublicFeedbackReceipt.objects.get().triage_due_at)
        self.assertFalse(queue.process_next())

    @override_settings(FEEDBACK_TRIAGE_ENABLED=False)
    def test_disabled_triage_preserves_public_submission(self):
        self.assertEqual(self.post().status_code, 201)
        self.assertIsNone(PublicFeedbackReceipt.objects.get().triage_due_at)
        self.run_triage.assert_not_called()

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
