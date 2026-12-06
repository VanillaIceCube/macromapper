import base64
import hashlib
import json
from copy import deepcopy
from uuid import UUID

from django.test import override_settings

from .. import publishing, triage
from .helpers import BOT, NOTOLI, TEMPLATE, FeedbackTestCase

REFERENCE = UUID("11111111-2222-3333-4444-555555555555")
SOURCE = (NOTOLI, 10)
PARENT = (TEMPLATE, 7)
PATH = f"repos/{NOTOLI}/issues/10"
PLAN = {
    "type": "Feature",
    "priority": "P0",
    "domain": "Backend",
    "size": "M",
    "parent": 0,
    "title": "Support Google sign-in",
    "summary": "Allow Google login for existing accounts.",
}


@override_settings(FEEDBACK_SEARCH_REPOS=["notoli", "fullstack-template"])
class FeedbackTriageTests(FeedbackTestCase):
    def setUp(self):
        super().setUp()
        self.receipt = self.report(*SOURCE)
        self.receipt.reference = REFERENCE
        self.issue = self.issues[SOURCE]
        self.issue["title"] = "I would like Google login please"
        self.issue["body"] = (
            "## Summary\n\n<blockquote>\n<p>Google login</p>\n</blockquote>"
            "\n\n## Original feedback\n\n<blockquote>\n<p>Allow Google login</p>"
            "\n</blockquote>\n\n*Submitted from Chrome 158 on PC*\n\n"
            f"<!-- public-feedback:{REFERENCE} -->"
        )
        self.entry(*PARENT, "Support OAuth for the suite.", title="Google sign-in")
        self.search = [PARENT]
        self.entries = self.fields[SOURCE]
        self.plan = PLAN | {
            "owner": "product",
            "sisters": [],
            "verification": "Sign in with Google.",
        }
        self.model.return_value = self.plan

    def run_triage(self):
        triage.run(self.receipt)

    def save_legacy_decision(self):
        saved = {
            "plan": {**PLAN, "parent": 1},
            "parent": {"repo": TEMPLATE, "number": 7},
            "originalTitle": self.issue["title"],
            "bodyHash": hashlib.sha256(self.issue["body"].encode()).hexdigest(),
        }
        encoded = (
            base64.urlsafe_b64encode(json.dumps(saved).encode()).decode().rstrip("=")
        )
        self.issue["comments"] = 1
        self.comments.append(
            {
                "user": {"login": BOT},
                "body": "<!-- feedback-triage-v1 " + encoded + " -->\nSelected parent.",
            }
        )

    def test_standalone_open_only_bounded_model_input_and_native_fields(self):
        self.search.extend(
            [
                self.entry(TEMPLATE, 8, "closed-only context", state="closed"),
                self.entry(TEMPLATE, 9, labels=[{"name": "codex"}]),
                self.entry(
                    TEMPLATE, 99, "Support OAuth for the suite.", title="Google sign-in"
                ),
                self.entry("external/repo", 1),
            ]
        )
        original = (
            self.issue["body"].partition(triage.ORIGINAL_HEADING)[2].split("<!--")[0]
        )
        self.run_triage()
        self.assertIn("is:open", self.search_query.split())
        self.assertIn("is:public", self.search_query.split())
        self.assertTrue(self.search_query.endswith("google login"))
        payload = json.loads(self.model_payload["input"])
        self.assertEqual(
            [
                (item["index"], item["repo"], item["number"])
                for item in payload["candidates"]
            ],
            [(1, TEMPLATE, 7), (2, TEMPLATE, 99)],
        )
        self.assertNotIn("closed-only context", self.model_payload["input"])
        self.assertEqual(payload["candidates"][0]["title"], "Google sign-in")
        self.assertEqual(
            payload["candidates"][0]["excerpt"], "Support OAuth for the suite."
        )
        self.assertEqual(self.model_payload["model"], "fixture-model")
        self.assertEqual(
            self.model_payload["text"]["format"]["schema"]["properties"]["parent"][
                "maximum"
            ],
            2,
        )
        self.assertFalse(self.model_payload["store"])
        self.assertEqual(self.issue["type"], PLAN["type"])
        self.assertEqual(self.issue["title"], PLAN["title"])
        self.assertIn(
            f"## Summary\n\n<blockquote>\n<p>{PLAN['summary']}</p>\n</blockquote>",
            self.issue["body"],
        )
        self.assertEqual(
            original,
            self.issue["body"].partition(triage.ORIGINAL_HEADING)[2].split("<!--")[0],
        )
        self.assertEqual(self.entries, {1: "P0", 2: "Backend", 3: "M"})
        self.assertNotIn("Standalone feedback", self.issue["body"])
        self.assertNotIn("Child of", self.issue["body"])
        self.assertTrue(publishing.matches_receipt(self.issue, REFERENCE))
        self.assertFalse(self.comments)
        self.assertFalse(self.edges["parent"])

    def test_cross_repo_parent_rechecked_with_minimal_write_scope_and_linked_once(self):
        self.plan.update(parent=1, owner="fullstack-template")
        self.run_triage()
        self.run_triage()
        footer = (
            f"*Child of [fullstack-template#7](https://github.com/{TEMPLATE}/issues/7)*"
        )
        self.assertIn(
            f"*Submitted from Chrome 158 on PC*  \n{footer}\n\n<!--", self.issue["body"]
        )
        self.assertEqual(self.issue["body"].count("Child of"), 1)
        self.assertTrue(publishing.matches_receipt(self.issue, REFERENCE))
        self.assertFalse(self.comments)
        self.assertEqual(self.edges["parent"], {(PARENT, SOURCE)})
        self.assertEqual(self.writes.count("graphql"), 1)
        self.assertEqual(self.openai.call_count, 1)
        self.tokens.assert_any_call([NOTOLI, TEMPLATE], write=False)
        self.tokens.assert_any_call([NOTOLI, TEMPLATE], write=True)

    def test_retry_after_link_recovers_footer_and_preserves_edits(self):
        self.plan.update(parent=1, owner="fullstack-template")

        def fail_footer(path, token, data=None, method=None):
            if path == PATH and method == "PATCH" and self.edges["parent"]:
                raise publishing.PublishingError("Unavailable")
            return self.github_request(path, token, data, method)

        self.github.side_effect = fail_footer
        with (
            self.assertLogs(triage.logger),
            self.assertRaises(publishing.PublishingError),
        ):
            self.run_triage()
        self.assertNotIn("Child of", self.issue["body"])
        self.issue["body"] = self.issue["body"].replace(
            PLAN["summary"], "Manual summary"
        )
        self.github.side_effect = self.github_request
        self.run_triage()
        self.assertIn("Manual summary", self.issue["body"])
        self.assertIn("*Child of [fullstack-template#7]", self.issue["body"])
        self.assertEqual(self.writes.count("graphql"), 1)
        self.assertEqual(self.openai.call_count, 1)

    def test_legacy_fence_wraps_without_interpreting_feedback_as_metadata(self):
        self.issue["body"] = self.issue["body"].replace(
            "<blockquote>\n<p>Allow Google login</p>\n</blockquote>",
            "````\nAllow Google login\n```\n<!-- feedback-triage-v1 bad -->\n````",
        )
        self.run_triage()
        self.assertEqual(self.openai.call_count, 1)
        self.assertIn(
            "<blockquote>\n<p>Allow Google login<br>```<br>"
            "&lt;!-- feedback-triage-v1 bad --&gt;</p>\n</blockquote>",
            self.issue["body"],
        )
        self.assertTrue(publishing.matches_receipt(self.issue, REFERENCE))

    def test_hidden_parent_on_retry_never_requests_cross_repo_write_access(self):
        self.save_legacy_decision()

        def hidden_repository(path, token, data=None, method=None):
            if (
                path == "graphql"
                and "query FeedbackEvidence" in data["query"]
                and data["variables"]["repo"] == "fullstack-template"
            ):
                return {"errors": [{"type": "NOT_FOUND", "path": ["repository"]}]}
            return self.github_request(path, token, data, method)

        self.github.side_effect = hidden_repository
        self.run_triage()
        self.tokens.assert_any_call([NOTOLI, TEMPLATE], write=False)
        self.assertFalse(
            any(
                call.kwargs["write"] and len(call.args[0]) > 1
                for call in self.tokens.call_args_list
            )
        )
        self.openai.assert_not_called()
        self.assertFalse(self.edges["parent"])
        self.assertNotIn("Child of", self.issue["body"])

    def test_malformed_github_response_is_retryable_without_writing(self):
        self.github.side_effect = None
        self.github.return_value = {"labels": [{}]}
        with self.assertRaises(publishing.PublishingError):
            self.run_triage()
        self.assertEqual(self.writes, [])
        self.openai.assert_not_called()

    def test_closed_protected_private_and_cyclic_candidates_stay_separate(self):
        original = deepcopy(self.issues)
        for change in [
            {"state": "closed"},
            {"visibility": "PRIVATE"},
            {"visibility": "INTERNAL"},
            {"labels": [{"name": "Jules"}]},
            {"more_labels": True},
            {"duplicateOf": self.ref(SOURCE)},
            {
                "duplicateOf": {
                    "repository": {"nameWithOwner": "external/repo"},
                    "number": 1,
                }
            },
        ]:
            with self.subTest(change=change):
                self.issues = deepcopy(original)
                self.issue = self.issues[SOURCE]
                self.comments.clear()
                self.save_legacy_decision()
                self.issues[PARENT].update(change)
                self.run_triage()
                self.assertNotIn("Child of", self.issue["body"])
                self.assertFalse(self.edges["parent"])
        self.assertFalse(
            any(
                call.kwargs["write"] and len(call.args[0]) > 1
                for call in self.tokens.call_args_list
            )
        )

    def test_open_canonical_work_is_followed_but_a_newly_closed_hop_is_not(self):
        self.plan.update(parent=1, owner="fullstack-template")
        candidate = self.entry(NOTOLI, 7, labels=[{"name": "user-feedback"}])
        self.search = [candidate]
        self.edges["parent"].add((PARENT, candidate))
        self.run_triage()
        self.assertIn((PARENT, SOURCE), self.edges["parent"])
        self.assertIn("*Child of [fullstack-template#7]", self.issue["body"])

        self.issues[PARENT]["state"] = "closed"
        self.edges["parent"].remove((PARENT, SOURCE))
        self.run_triage()
        self.assertNotIn((PARENT, SOURCE), self.edges["parent"])

    def test_retry_uses_proposal_after_partial_failure_preserving_manual_edits(self):
        self.fail_fields = True
        with (
            self.assertLogs(triage.logger),
            self.assertRaises(publishing.PublishingError),
        ):
            self.run_triage()
        self.fail_fields = False
        self.entries[1] = "P3"
        self.issue["type"] = "Research"
        self.issue["title"] = "Manual title"
        self.issue["body"] = self.issue["body"].replace(
            PLAN["summary"], "Manual summary"
        )
        self.run_triage()
        self.assertEqual(self.openai.call_count, 1)
        self.assertFalse(self.comments)
        self.assertEqual(self.entries, {1: "P3", 2: "Backend", 3: "M"})
        self.assertEqual(self.issue["type"], "Research")
        self.assertEqual(self.issue["title"], "Manual title")
        self.assertIn("Manual summary", self.issue["body"])

    def test_old_actions_receipt_is_reused_without_sending_any_report_to_openai(self):
        self.save_legacy_decision()
        manual = self.entry(TEMPLATE, 99)
        self.edges["parent"].add((manual, SOURCE))
        self.run_triage()
        self.openai.assert_not_called()
        self.assertEqual(self.edges["parent"], {(manual, SOURCE)})
        self.assertNotIn("Child of", self.issue["body"])
        self.assertEqual(self.entries[1], "P0")
        self.assertEqual(len(self.comments), 1)
        self.assertTrue(
            all(len(call.args[0]) == 1 for call in self.tokens.call_args_list)
        )

    def test_source_identity_protection_and_receipt_must_match(self):
        original = self.issue.copy()
        for change in [
            {"labels": [{"name": "user-feedback"}, {"name": "CODEX"}]},
            {"user": {"login": "other[bot]"}},
            {"labels": []},
            {
                "body": original["body"].replace(
                    str(REFERENCE), "00000000-0000-0000-0000-000000000000"
                )
            },
        ]:
            with self.subTest(change=change):
                self.issues[SOURCE] = original | change
                self.run_triage()
        self.openai.assert_not_called()
        self.assertFalse(self.writes)

    def test_invalid_selection_and_provider_failure_cannot_mutate_github(self):
        self.plan["parent"] = 2
        with self.assertRaises(publishing.PublishingError):
            self.run_triage()
        self.openai.return_value.open.side_effect = TimeoutError
        with self.assertRaises(publishing.PublishingError):
            self.run_triage()
        self.assertFalse(self.writes)

    def test_current_model_must_supply_ownership_and_valid_sisters(self):
        for plan in (
            PLAN,
            self.plan | {"owner": "other"},
            self.plan | {"sisters": [2]},
        ):
            with self.subTest(plan=plan), self.assertRaises(publishing.PublishingError):
                self.model.return_value = plan
                self.run_triage()
        self.assertFalse(self.writes)
