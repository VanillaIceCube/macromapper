from io import StringIO
from subprocess import CalledProcessError
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from rest_framework.test import APITestCase

from ..models import Feedback, ReviewedHandoff


class HandoffPlanTests(APITestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="author", email="author@example.com"
        )
        item = Feedback.objects.create(
            user=user,
            kind="bug",
            description="private meal or task",
            submission_id=uuid4(),
        )
        self.packet = ReviewedHandoff.objects.create(
            feedback=item,
            approved_by=user,
            repository="example/product",
            summary="Save confirmation",
            area="Workspace",
            impact="Confirmation disappears early.",
        )
        self.search = {"total_count": 0, "items": [], "incomplete_results": False}
        self.issue = {"number": 23, "state": "open", "labels": []}

    def plan(self, **options):
        return call_command(
            "plan_feedback_handoff",
            str(self.packet.reference),
            stdout=StringIO(),
            **options,
        )

    @patch("apps.feedback.management.commands.plan_feedback_handoff.read_github")
    def test_new_duplicate_and_uncertain_suggestions(self, read):
        read.side_effect = [
            self.search,
            self.search,
            self.issue,
            self.search,
            self.issue,
        ]
        self.assertIn("native Backlog", self.plan())
        self.assertIn("distinct", self.plan(candidate=23))
        self.assertIn(
            "approved evidence", self.plan(candidate=23, verified_duplicate=True)
        )
        for (endpoint,) in (call.args for call in read.call_args_list):
            self.assertNotIn("private", endpoint)
            self.assertNotIn("confirmation", endpoint)
        self.assertEqual(read.call_args.args, ("repos/example/product/issues/23",))

    @patch("apps.feedback.management.commands.plan_feedback_handoff.read_github")
    def test_existing_reference_and_protected_candidates(self, read):
        read.return_value = {**self.search, "total_count": 1, "items": [{"number": 42}]}
        self.assertIn(
            "Reference found", self.plan(candidate=23, verified_duplicate=True)
        )
        read.assert_called_once()
        for label in ["codex", "jules"]:
            read.side_effect = [
                self.search,
                {**self.issue, "labels": [{"name": label}]},
            ]
            with self.assertRaisesMessage(CommandError, "protected"):
                self.plan(candidate=23, verified_duplicate=True)
        read.side_effect = [{**self.search, "incomplete_results": True}]
        with self.assertRaisesMessage(CommandError, "incomplete"):
            self.plan()

    @patch("apps.feedback.management.commands.plan_feedback_handoff.subprocess.run")
    def test_permission_failure_stops_at_read(self, run):
        run.side_effect = CalledProcessError(1, "gh api")
        with self.assertRaisesMessage(CommandError, "GitHub read failed"):
            self.plan(candidate=23, verified_duplicate=True)
        run.assert_called_once()
        self.assertEqual(
            run.call_args.args[0][:4], ["gh", "api", "--hostname", "github.com"]
        )
