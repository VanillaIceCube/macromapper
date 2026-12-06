import base64
import hashlib
import json
from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from django.test import SimpleTestCase, override_settings

from .. import publishing, triage

REFERENCE = UUID("11111111-2222-3333-4444-555555555555")
BOT = "clerk-kent-bookkeeper[bot]"
SOURCE = "owner/notoli"
SIBLING = "owner/fullstack-template"
PATH = f"repos/{SOURCE}/issues/10"
PLAN = {
    "type": "Feature",
    "priority": "P0",
    "domain": "Backend",
    "size": "M",
    "parent": 0,
    "title": "Support Google sign-in",
    "summary": "Allow Google login for existing accounts.",
}


@override_settings(
    FEEDBACK_REPOSITORY=SOURCE,
    FEEDBACK_SEARCH_REPOS=["notoli", "fullstack-template"],
    FEEDBACK_GITHUB_BOT=BOT,
    FEEDBACK_TRIAGE_MODEL="fixture-model",
    FEEDBACK_TRIAGE_API_KEY="synthetic",
)
class FeedbackTriageTests(SimpleTestCase):
    def setUp(self):
        self.receipt = SimpleNamespace(
            repository=SOURCE, issue_number=10, reference=REFERENCE
        )
        self.issue = {
            "number": 10,
            "comments": 0,
            "node_id": "source-10",
            "user": {"login": BOT},
            "labels": [{"name": "user-feedback"}],
            "title": "I would like Google login please",
            "body": (
                "## Summary\n\n<blockquote>\n<p>Google login</p>\n</blockquote>"
                "\n\n## Original feedback\n\n<blockquote>\n<p>Allow Google login</p>"
                "\n</blockquote>\n\n*Submitted from Chrome 158 on PC*\n\n"
                f"<!-- public-feedback:{REFERENCE} -->"
            ),
            "created_at": "2026-12-04T10:00:00Z",
        }
        self.original_issue = deepcopy(self.issue)
        self.hit = {
            "repository_url": f"https://api.github.com/repos/{SIBLING}",
            "number": 7,
            "state": "open",
            "labels": [],
            "created_at": "2026-12-04T09:00:00Z",
            "title": "Google sign-in",
            "body": "Support OAuth for the suite.",
        }
        self.search_results = [self.hit]
        self.graph = {
            (SIBLING, 7): {
                "visibility": "PUBLIC",
                "issue": {
                    "id": "parent-7",
                    "state": "OPEN",
                    "labels": {"nodes": [], "pageInfo": {"hasNextPage": False}},
                    "duplicateOf": None,
                    "parent": None,
                },
            }
        }
        self.current_parent = None
        self.entries = {}
        self.comments = []
        self.writes = []
        self.plan = PLAN.copy()
        self.tokens = self.enterContext(
            patch.object(
                publishing,
                "triage_token",
                side_effect=lambda repos, *, write: (tuple(repos), write),
            )
        )
        self.github = self.enterContext(
            patch.object(publishing, "github", side_effect=self.github_request)
        )
        self.openai = self.enterContext(patch.object(triage, "build_opener"))
        self.openai.return_value.open.side_effect = self.model_response
        self.fail_fields = False

    def model_response(self, request, timeout):
        self.assertEqual(request.full_url, "https://api.openai.com/v1/responses")
        self.assertEqual(timeout, 30)
        self.model_payload = json.loads(request.data)
        return BytesIO(
            json.dumps(
                {
                    "status": "completed",
                    "output": [
                        {
                            "content": [
                                {"type": "output_text", "text": json.dumps(self.plan)}
                            ]
                        }
                    ],
                }
            ).encode()
        )

    def github_request(self, path, token, data=None, method=None):
        method = method or ("POST" if data is not None else "GET")
        scopes, write = token
        if method != "GET" and (path != "graphql" or "mutation" in data["query"]):
            self.assertTrue(write)
            self.writes.append((path, deepcopy(data)))
        if path == PATH:
            self.assertIn(SOURCE, scopes)
            if method == "PATCH":
                self.issue.update(data)
            return deepcopy(self.issue)
        if path.startswith(PATH + "/comments"):
            self.assertEqual(method, "GET")
            return deepcopy(self.comments)
        if path.startswith("search/issues?"):
            self.assertFalse(write)
            self.assertEqual(set(scopes), {SOURCE, SIBLING})
            self.search_query = parse_qs(urlsplit(path).query)["q"][0]
            return {"items": deepcopy(self.search_results)}
        if path == PATH + "/issue-field-values":
            if self.fail_fields:
                raise publishing.PublishingError("Unavailable")
            if method == "POST":
                self.entries.update(
                    {
                        field["field_id"]: field["value"]
                        for field in data["issue_field_values"]
                    }
                )
            return [
                {"issue_field_id": key, "value": value}
                for key, value in self.entries.items()
            ]
        if path == "graphql":
            query, variables = data["query"], data["variables"]
            if "query FeedbackFields" in query:
                return {
                    "data": {
                        "repository": {
                            "issueFields": {
                                "nodes": [
                                    {
                                        "name": key.title(),
                                        "fullDatabaseId": str(idx),
                                        "options": [
                                            {"name": choice}
                                            for choice in triage.FIELDS[key]
                                        ],
                                    }
                                    for idx, key in enumerate(
                                        ("priority", "domain", "size"), 1
                                    )
                                ]
                            }
                        }
                    }
                }
            if "query FeedbackParent" in query:
                repo = variables["owner"] + "/" + variables["repo"]
                self.assertIn(repo, scopes)
                return {
                    "data": {"repository": deepcopy(self.graph[(repo, variables["n"])])}
                }
            if "query FeedbackChild" in query:
                return {"data": {"node": {"parent": self.current_parent}}}
            if "mutation FeedbackLink" in query:
                self.assertEqual(set(scopes), {SOURCE, SIBLING})
                self.assertEqual(variables["child"], self.issue["node_id"])
                number = next(
                    n
                    for (_, n), repo in self.graph.items()
                    if repo["issue"]["id"] == variables["parent"]
                )
                self.current_parent = {
                    "number": number,
                    "repository": {
                        "nameWithOwner": "Owner/fullstack-template",
                        "visibility": "PUBLIC",
                    },
                }
                link = {"issue": self.current_parent, "subIssue": {"id": "source-10"}}
                return {"data": {"addSubIssue": link}}
        self.fail(f"Unexpected GitHub operation: {method} {path}")

    def run_triage(self):
        triage.run(self.receipt)

    def test_standalone_open_only_bounded_model_input_and_native_fields(self):
        self.search_results.extend(
            [
                {
                    **self.hit,
                    "number": 8,
                    "state": "closed",
                    "body": "closed-only context",
                },
                {**self.hit, "number": 9, "labels": [{"name": "codex"}]},
                {**self.hit, "number": 99, "created_at": "2026-12-05T00:00:00Z"},
                {
                    **self.hit,
                    "repository_url": "https://api.github.com/repos/external/repo",
                },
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
            payload["candidates"],
            [
                {
                    "index": 1,
                    "repo": SIBLING,
                    "title": self.hit["title"],
                    "excerpt": self.hit["body"],
                }
            ],
        )
        self.assertEqual(self.model_payload["model"], "fixture-model")
        self.assertEqual(
            self.model_payload["text"]["format"]["schema"]["properties"]["parent"][
                "maximum"
            ],
            1,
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
        self.assertIsNone(self.current_parent)

    def test_cross_repo_parent_rechecked_with_minimal_write_scope_and_linked_once(self):
        self.plan["parent"] = 1
        self.run_triage()
        self.run_triage()
        footer = "*Child of [fullstack-template#7](https://github.com/Owner/fullstack-template/issues/7)*"
        self.assertIn(
            f"*Submitted from Chrome 158 on PC*  \n{footer}\n\n<!--", self.issue["body"]
        )
        self.assertEqual(self.issue["body"].count("Child of"), 1)
        self.assertTrue(publishing.matches_receipt(self.issue, REFERENCE))
        self.assertFalse(self.comments)
        self.assertEqual(self.current_parent["number"], 7)
        self.assertEqual(sum(path == "graphql" for path, _ in self.writes), 1)
        self.assertEqual(self.openai.call_count, 1)
        self.tokens.assert_any_call([SOURCE, SIBLING], write=False)
        self.tokens.assert_any_call([SOURCE, SIBLING], write=True)

    def test_retry_after_link_recovers_footer_and_preserves_edits(self):
        self.plan["parent"] = 1

        def fail_footer(path, token, data=None, method=None):
            if path == PATH and method == "PATCH" and self.current_parent:
                raise publishing.PublishingError("Unavailable")
            return self.github_request(path, token, data, method)

        self.github.side_effect = fail_footer
        with self.assertRaises(publishing.PublishingError):
            self.run_triage()
        self.assertNotIn("Child of", self.issue["body"])
        self.issue["body"] = self.issue["body"].replace(
            PLAN["summary"], "Manual summary"
        )
        self.github.side_effect = self.github_request
        self.run_triage()
        self.assertIn("Manual summary", self.issue["body"])
        self.assertIn("*Child of [fullstack-template#7]", self.issue["body"])
        self.assertEqual(sum(path == "graphql" for path, _ in self.writes), 1)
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
        self.plan["parent"] = 1
        self.fail_fields = True
        with self.assertRaises(publishing.PublishingError):
            self.run_triage()
        self.fail_fields = False
        self.tokens.reset_mock()

        def hidden_repository(path, token, data=None, method=None):
            if path == "graphql" and "query FeedbackParent" in data["query"]:
                return {"errors": [{"type": "NOT_FOUND", "path": ["repository"]}]}
            return self.github_request(path, token, data, method)

        self.github.side_effect = hidden_repository
        self.run_triage()
        self.tokens.assert_any_call([SOURCE, SIBLING], write=False)
        self.assertFalse(
            any(
                call.kwargs["write"] and len(call.args[0]) > 1
                for call in self.tokens.call_args_list
            )
        )
        self.assertEqual(self.openai.call_count, 1)
        self.assertIsNone(self.current_parent)
        self.assertNotIn("Child of", self.issue["body"])

    def test_malformed_github_response_is_retryable_without_writing(self):
        self.github.side_effect = None
        self.github.return_value = {"labels": [{}]}
        with self.assertRaises(publishing.PublishingError):
            self.run_triage()
        self.assertEqual(self.writes, [])
        self.openai.assert_not_called()

    def test_closed_protected_private_and_cyclic_candidates_stay_separate(self):
        original = self.graph[(SIBLING, 7)]
        self.plan["parent"] = 1
        for patch_values, visibility in [
            ({"state": "CLOSED"}, "PUBLIC"),
            ({}, "PRIVATE"),
            ({}, "INTERNAL"),
            (
                {
                    "labels": {
                        "nodes": [{"name": "Jules"}],
                        "pageInfo": {"hasNextPage": False},
                    }
                },
                "PUBLIC",
            ),
            ({"labels": {"nodes": [], "pageInfo": {"hasNextPage": True}}}, "PUBLIC"),
            (
                {
                    "duplicateOf": {
                        "repository": {"nameWithOwner": SOURCE},
                        "number": 10,
                    }
                },
                "PUBLIC",
            ),
            (
                {
                    "duplicateOf": {
                        "repository": {"nameWithOwner": "external/repo"},
                        "number": 1,
                    }
                },
                "PUBLIC",
            ),
        ]:
            with self.subTest(patch_values=patch_values, visibility=visibility):
                self.issue = deepcopy(self.original_issue)
                self.graph[(SIBLING, 7)] = {
                    "visibility": visibility,
                    "issue": {**original["issue"], **patch_values},
                }
                self.run_triage()
                self.assertNotIn("Child of", self.issue["body"])
                self.assertIsNone(self.current_parent)
        self.assertFalse(
            any(
                call.kwargs["write"] and len(call.args[0]) > 1
                for call in self.tokens.call_args_list
            )
        )

    def test_open_canonical_work_is_followed_but_a_newly_closed_hop_is_not(self):
        self.plan["parent"] = 1
        first = self.graph[(SIBLING, 7)]["issue"]
        first["labels"]["nodes"] = [{"name": "user-feedback"}]
        first["parent"] = {"repository": {"nameWithOwner": SIBLING}, "number": 9}
        self.graph[(SIBLING, 9)] = {
            "visibility": "PUBLIC",
            "issue": {**first, "id": "parent-9", "parent": None},
        }
        self.run_triage()
        self.assertEqual(self.current_parent["number"], 9)
        self.assertIn("*Child of [fullstack-template#9]", self.issue["body"])
        self.issue = deepcopy(self.original_issue)
        self.current_parent = None
        first["state"] = "CLOSED"
        self.run_triage()
        self.assertIsNone(self.current_parent)

    def test_retry_uses_proposal_after_partial_failure_preserving_manual_edits(self):
        self.fail_fields = True
        with self.assertRaises(publishing.PublishingError):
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
        saved = {
            "plan": {**PLAN, "parent": 1},
            "parent": {"repo": SIBLING, "number": 7},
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
        self.current_parent = {
            "number": 99,
            "repository": {"nameWithOwner": SIBLING, "visibility": "PUBLIC"},
        }
        self.run_triage()
        self.openai.assert_not_called()
        self.assertEqual(
            self.current_parent,
            {
                "number": 99,
                "repository": {"nameWithOwner": SIBLING, "visibility": "PUBLIC"},
            },
        )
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
                self.issue = original | change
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
