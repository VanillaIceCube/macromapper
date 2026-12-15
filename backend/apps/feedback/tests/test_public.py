from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from .. import publishing
from ..models import Feedback

PLANNED_ISSUE = {
    "number": 41,
    "status": {"category": "planned"},
    "updated_at": "2026-12-04T12:00:00Z",
    "labels": [{"name": "user-feedback"}],
}


@override_settings(
    FEEDBACK_PUBLIC_ENABLED=True,
    FEEDBACK_GITHUB_APP_ID="123",
    FEEDBACK_GITHUB_PRIVATE_KEY="test",
    FEEDBACK_APP_VERSION="1.8.2",
    FEEDBACK_REPOSITORY="owner/demo",
)
class PublicFeedbackTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        user = get_user_model().objects.create_user(
            username="reporter", email="private@example.com"
        )
        self.client.force_authenticate(user)
        self.url = reverse("public-feedback-intake")
        self.payload = {
            "kind": "bug",
            "description": "  Original\nfeedback  ",
            "repository": "owner/demo",
        }
        self.token = self.enterContext(
            patch.object(publishing, "installation_token", return_value="test")
        )

    def post(self, **changes):
        return self.client.post(
            self.url,
            {**self.payload, **changes},
            format="json",
            HTTP_USER_AGENT="iPhone Version/18.2 Mobile/xxx Safari/604.1",
        )

    @patch.object(publishing, "github")
    def test_public_issue_returns_the_github_link(self, github):
        github.return_value = {"number": 123}
        response = self.post(page="/private-route")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response.json(),
            {
                "issue_number": 123,
                "issue_url": "https://github.com/owner/demo/issues/123",
            },
        )
        github.assert_called_once()
        path, _, issue = github.call_args.args
        self.assertEqual(path, "repos/owner/demo/issues")
        self.assertEqual(issue["labels"], ["user-feedback"])
        self.assertIn(
            "## Summary\n\n<blockquote>\n<p>Original feedback</p>\n</blockquote>",
            issue["body"],
        )
        self.assertIn(
            "## Original feedback\n\n<blockquote>\n<p>  Original<br>feedback  </p>\n</blockquote>",
            issue["body"],
        )
        self.assertIn("Submitted from Safari 18 on Phone", issue["body"])
        self.assertIn("App version 1.8.2", issue["body"])
        for secret in [
            "private-route",
            "private@example.com",
            "Mobile/xxx",
            "reporter",
        ]:
            self.assertNotIn(secret, issue["body"])
        self.assertFalse(Feedback.objects.exists())

    @patch.object(publishing, "github", return_value={"number": 123})
    def test_published_feedback_preserves_paragraphs_and_literal_text(self, github):
        paragraph = "A long feedback paragraph with enough text to wrap. " * 5
        line = (
            "**literal** & <b>word</b> @octocat #42 GH-42 :smile: https://example.org"
        )
        description = f"{paragraph}\r\n \r\n{line}\r\n    Next line"
        self.assertEqual(self.post(description=description).status_code, 201)

        self.assertIn(
            f"<p>{paragraph}</p>\n"
            "<p>**literal** &amp; &lt;b&gt;word&lt;/b&gt; "
            "<span>@</span>octocat <span>#</span>42 GH<span>-</span>42 "
            "<span>:</span>smile: https<span>:</span>//example.org"
            "<br>    Next line</p>\n</blockquote>",
            github.call_args.args[2]["body"],
        )

    @patch.object(publishing, "github")
    def test_each_submit_posts_once_even_after_an_unconfirmed_response(self, github):
        github.side_effect = [
            publishing.PublishingError(),
            {"number": 41},
            {"number": 42},
        ]
        self.assertEqual(self.post().status_code, 503)
        github.assert_called_once()
        self.assertEqual(self.post().json()["issue_number"], 41)
        self.assertEqual(self.post().json()["issue_number"], 42)
        self.assertEqual(github.call_count, 3)
        for call in github.call_args_list:
            self.assertEqual(call.args[0], "repos/owner/demo/issues")
            self.assertIn("<!-- public-feedback:", call.args[2]["body"])

    def test_public_validation_and_authorization(self):
        for changes in (
            {"description": "   "},
            {"description": "x" * 2001},
            {"repository": "other/repo"},
            {"kind": "unknown"},
        ):
            self.assertEqual(self.post(**changes).status_code, 400)
        self.client.force_authenticate(None)
        self.assertEqual(self.post().status_code, 401)
        self.token.assert_not_called()

    def test_retired_private_endpoint_cannot_save_or_publish(self):
        response = self.client.post("/api/feedback/", self.payload, format="json")
        self.assertEqual(response.status_code, 404)
        self.assertFalse(Feedback.objects.exists())
        self.token.assert_not_called()

    @override_settings(FEEDBACK_PUBLIC_ENABLED=False)
    def test_disabled_public_intake(self):
        self.assertEqual(self.post().status_code, 404)
        self.token.assert_not_called()

    @patch.object(publishing, "github")
    def test_owner_assignment_preserves_backlog(self, github):
        github.side_effect = [PLANNED_ISSUE, PLANNED_ISSUE, {}]
        self.assertEqual(self.post().status_code, 201)
        self.assertEqual(github.call_args.args[2], {"status": "Backlog"})
        self.assertEqual(github.call_args.kwargs, {"method": "PATCH"})

    @patch.object(publishing, "github")
    def test_backlog_reconciliation_respects_later_edits_and_protected_labels(
        self, github
    ):
        for change in (
            {"updated_at": "2026-12-04T12:05:00Z"},
            {"labels": [{"name": "Codex"}]},
            {"status": {"category": "completed"}},
        ):
            with self.subTest(change=change):
                github.reset_mock()
                github.side_effect = [PLANNED_ISSUE, {**PLANNED_ISSUE, **change}]
                self.assertEqual(self.post().status_code, 201)
                self.assertEqual(github.call_count, 2)

    @patch.object(publishing, "github")
    def test_backlog_failure_keeps_the_confirmed_issue(self, github):
        for responses in (
            [PLANNED_ISSUE, publishing.PublishingError()],
            [PLANNED_ISSUE, PLANNED_ISSUE, publishing.PublishingError()],
        ):
            with self.subTest(requests=len(responses)):
                github.reset_mock()
                github.side_effect = responses
                with self.assertLogs(publishing.logger, level="WARNING"):
                    response = self.post()
                self.assertEqual(response.status_code, 201)
                self.assertEqual(
                    response.json()["issue_url"],
                    "https://github.com/owner/demo/issues/41",
                )
                self.assertEqual(github.call_count, len(responses))

    def test_discovery_requires_authentication_and_configured_publishing(self):
        config = reverse("public-feedback-config")
        self.assertEqual(self.client.get(config).json(), {"repository": "owner/demo"})
        for options in (
            {"FEEDBACK_PUBLIC_ENABLED": False},
            {"FEEDBACK_GITHUB_PRIVATE_KEY": ""},
            {"FEEDBACK_GITHUB_APP_ID": ""},
        ):
            with self.settings(**options):
                self.assertEqual(self.client.get(config).json(), {"repository": None})
                self.assertEqual(self.post().status_code, 404)
        self.token.assert_not_called()
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(config).status_code, 401)

    def test_desktop_context(self):
        self.assertEqual(
            publishing.client_context("Windows NT 10.0 Chrome/158.0.0.0"),
            ("Chrome 158", "PC"),
        )

    def test_neutral_context(self):
        self.assertEqual(
            publishing.client_context("unique-string"),
            ("Unknown browser", "Unknown device"),
        )

    @patch.object(publishing, "create_issue", return_value=1)
    def test_public_rate_limit(self, create_issue):
        for _ in range(10):
            self.assertEqual(self.post().status_code, 201)
        self.assertEqual(self.post().status_code, 429)
        self.assertEqual(create_issue.call_count, 10)


class PublishingCredentialTests(SimpleTestCase):
    @override_settings(FEEDBACK_GITHUB_APP_ID="123", FEEDBACK_GITHUB_PRIVATE_KEY="test")
    @patch.object(publishing.jwt, "encode", return_value="signed")
    @patch.object(publishing, "github")
    def test_bot_identity_and_scope(self, github, encode):
        github.side_effect = [{"id": 7, "app_slug": "another-app"}]
        with self.assertRaises(publishing.PublishingError):
            publishing.installation_token("owner/demo")
        github.side_effect = [
            {"id": 7, "app_slug": "clerk-kent-bookkeeper"},
            {"token": "test"},
            {"visibility": "public"},
            {"name": "user-feedback"},
        ]
        self.assertEqual(publishing.installation_token("owner/demo"), "test")
        scope = github.call_args_list[-3].args
        self.assertEqual(
            scope,
            (
                "app/installations/7/access_tokens",
                "signed",
                {"repositories": ["demo"], "permissions": {"issues": "write"}},
            ),
        )
