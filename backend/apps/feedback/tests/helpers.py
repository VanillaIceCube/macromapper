"""An in-memory GitHub installation shared by the feedback worker tests."""

import json
from collections import defaultdict
from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from django.conf import settings
from django.test import SimpleTestCase, override_settings

from .. import classification, publishing, triage

OWNER = "vanillaicecube"
NOTOLI = f"{OWNER}/notoli"
MACRO = f"{OWNER}/macromapper"
TEMPLATE = f"{OWNER}/fullstack-template"
INFRA = f"{OWNER}/infrastructure"
HUB = f"{OWNER}/agent-hub"
SLUGS = ["notoli", "macromapper", "fullstack-template", "infrastructure", "agent-hub"]
BOT = "clerk-kent-bookkeeper[bot]"
NOW = "2026-12-06T20:00:00Z"
PLAN = {
    "type": "Enhancement",
    "priority": "P2",
    "domain": "Backend",
    "size": "M",
    "title": "Wrap feedback text",
    "summary": "Display feedback in wrapping quotes.",
    "verification": "Submit a long report and inspect the issue at 320 pixels.",
    "owner": "fullstack-template",
    "parent": 0,
    "sisters": [],
}


@override_settings(
    FEEDBACK_REPOSITORY=NOTOLI,
    FEEDBACK_SEARCH_REPOS=SLUGS,
    FEEDBACK_GITHUB_BOT=BOT,
    FEEDBACK_TRIAGE_API_KEY="synthetic",
    FEEDBACK_TRIAGE_MODEL="fixture-model",
)
class FeedbackTestCase(SimpleTestCase):
    def setUp(self):
        self.issues = {}
        self.edges = defaultdict(set)
        self.fields = defaultdict(dict)
        self.lock = {}
        self.confirmed_branches = set()
        self.linked_branches = set()
        self.development_events = defaultdict(list)
        self.search = []
        self.writes = []
        self.parent_posts = 0
        self.when_posting = None
        self.lose_parent_response = False
        self.deny_peer = False
        self.comments = []
        self.fail_fields = False
        self.model = Mock(return_value=PLAN)
        self.openai = self.enterContext(patch.object(classification, "build_opener"))
        self.openai.return_value.open.side_effect = self.model_response
        self.tokens = self.enterContext(
            patch.object(publishing, "triage_token", side_effect=self.token)
        )
        self.github = self.enterContext(
            patch.object(publishing, "github", side_effect=self.github_request)
        )

    def token(self, repos, *, write=False):
        allowed = {f"{OWNER}/{slug}" for slug in settings.FEEDBACK_SEARCH_REPOS}
        self.assertLessEqual(set(repos), allowed)
        if write:
            self.assertLessEqual(len(set(repos)), 2)
        return frozenset(repos), write

    def model_response(self, request, timeout):
        self.assertEqual(request.full_url, "https://api.openai.com/v1/responses")
        self.assertEqual(timeout, 30)
        self.model_payload = json.loads(request.data)
        plan = self.model(json.loads(self.model_payload["input"]))
        part = {"type": "output_text", "text": json.dumps(plan)}
        result = {"status": "completed", "output": [{"content": [part]}]}
        return BytesIO(json.dumps(result).encode())

    def entry(self, repo, number, body="", **values):
        key = repo, number
        self.issues[key] = {
            "number": number,
            "node_id": f"{repo}:{number}",
            "title": "Wrap feedback text",
            "body": body,
            "state": "open",
            "labels": [],
            "comments": 0,
            "user": {"login": OWNER},
            "created_at": NOW,
            "updated_at": NOW,
            "status": {"name": "Backlog", "category": "backlog"},
            **values,
        }
        return key

    def report(self, repo, number):
        reference = UUID(int=number)
        self.entry(
            repo,
            number,
            f"## Summary\n\nWrap feedback\n\n## Original feedback\n\n"
            f"Display narrow feedback as wrapping text.\n\n<!-- public-feedback:{reference} -->",
            user={"login": BOT},
            labels=[{"name": "user-feedback"}],
        )
        return SimpleNamespace(
            repository=repo, issue_number=number, reference=reference
        )

    def ref(self, key):
        return {
            "number": key[1],
            "repository": {
                "nameWithOwner": key[0],
                "visibility": self.issues[key].get("visibility", "PUBLIC"),
            },
            "title": self.issues[key]["title"],
        }

    def graph(self, key):
        item = self.issues.get(key)
        if not item:
            return None
        children = [
            self.ref(child) for parent, child in self.edges["parent"] if parent == key
        ]
        parents = [
            self.ref(parent) for parent, child in self.edges["parent"] if child == key
        ]

        def linked_ids(edges):
            return {
                "nodes": [
                    {"id": self.issues[other]["node_id"]}
                    for source, other in edges
                    if source == key
                ]
            }

        return {
            **self.ref(key),
            "id": item["node_id"],
            "state": item["state"].upper(),
            "author": {"login": item["user"]["login"].removesuffix("[bot]")},
            "title": item["title"],
            "body": item["body"],
            "labels": {
                "nodes": item["labels"],
                "pageInfo": {"hasNextPage": item.get("more_labels", False)},
            },
            "duplicateOf": item.get("duplicateOf"),
            "parent": next(iter(parents), None),
            "subIssues": {"nodes": children},
            "relatesTo": linked_ids(self.edges["peer"]),
            "blockedBy": linked_ids(self.edges["blocked"]),
            "blocking": linked_ids((b, a) for a, b in self.edges["blocked"]),
            "linkedBranches": {"totalCount": int(key in self.linked_branches)},
        }

    def key_for_id(self, id_):
        repo, number = id_.rsplit(":", 1)
        return repo, int(number)

    def graphql(self, payload, permitted):
        query, values = payload["query"], payload["variables"]
        if "FeedbackFields" in query:
            return {
                "repository": {
                    "issueFields": {
                        "nodes": [
                            {
                                "name": field.title(),
                                "fullDatabaseId": str(number),
                                "options": [
                                    {"name": name}
                                    for name in classification.FIELDS[field]
                                ],
                            }
                            for number, field in enumerate(
                                ("priority", "domain", "size"), 1
                            )
                        ]
                    }
                }
            }
        if "FeedbackEvidence" in query:
            repo = f"{values['owner']}/{values['repo']}"
            self.assertIn(repo, permitted)
            return {
                "repository": {
                    "issue": self.graph((repo, values["n"])),
                    "visibility": "PUBLIC",
                }
            }
        if "FeedbackSearchEvidence" in query:
            return {
                "nodes": [self.graph(self.key_for_id(id_)) for id_ in values["ids"]]
            }
        if "FeedbackDevelopment" in query:
            key = self.key_for_id(values["id"])
            return {"node": {"timelineItems": {"nodes": self.development_events[key]}}}
        if "FeedbackRef" in query:
            repo = f"{values['owner']}/{values['repo']}"
            name = values["ref"].removeprefix("refs/heads/")
            return {
                "repository": {
                    "ref": {"name": name}
                    if (repo, name) in self.confirmed_branches
                    else None
                }
            }
        if "FeedbackAttach" in query:
            parent, child = (
                self.key_for_id(values[field]) for field in ("parent", "child")
            )
            self.assertLessEqual({parent[0], child[0]}, permitted)
            self.assertFalse(self.graph(child)["parent"])
            self.edges["parent"].add((parent, child))
            return {"addSubIssue": {"issue": {"id": values["parent"]}}}
        if "FeedbackRelationship" in query:
            first, second = (
                self.key_for_id(values[field]) for field in ("first", "second")
            )
            self.assertLessEqual({first[0], second[0]}, permitted)
            if "addRelatesTo" in query:
                if self.deny_peer:
                    raise publishing.Rejected("Denied", status=403)
                self.assertNotIn((first, second), self.edges["peer"])
                self.edges["peer"].update({(first, second), (second, first)})
                return {"addRelatesTo": {"issue": {"id": values["first"]}}}
            self.assertNotIn((first, second), self.edges["blocked"])
            self.edges["blocked"].add((first, second))
            return {"addBlockedBy": {"issue": {"id": values["first"]}}}
        if "FeedbackReleaseParentLock" in query:
            for repo, lock in list(self.lock.items()):
                if lock["node_id"] == values["id"]:
                    del self.lock[repo]
            return {"deleteLabel": {}}
        self.fail(f"Unexpected GraphQL call {query}")

    def github_request(self, path, token, data=None, method=None):
        permitted, write = token
        if path == "graphql":
            if data["query"].lstrip().startswith("mutation"):
                self.assertTrue(write)
                self.writes.append(path)
            return {"data": self.graphql(data, permitted)}
        if path.startswith("search/issues?"):
            query = parse_qs(urlsplit(path).query)["q"][0]
            self.assertFalse(write)
            self.search_query = query
            self.assertEqual(
                permitted,
                {f"{OWNER}/{slug}" for slug in settings.FEEDBACK_SEARCH_REPOS},
            )
            for slug in settings.FEEDBACK_SEARCH_REPOS:
                self.assertIn(f"repo:{OWNER}/{slug}", query)
            return {
                "items": [
                    self.issues[key]
                    | {"repository_url": f"https://api.github.com/repos/{key[0]}"}
                    for key in self.search
                ]
            }

        _, owner, slug, resource, *parts = urlsplit(path).path.split("/")
        repo = f"{owner}/{slug}"
        self.assertIn(repo, permitted)
        if data is not None:
            self.assertTrue(write)
            self.writes.append(path)
        if resource == "labels":
            if data:
                if repo in self.lock:
                    raise publishing.Rejected("Already exists", status=422)
                self.lock[repo] = data | {"node_id": data["description"]}
            return deepcopy(self.lock[repo])
        if not parts:
            return self.repo_issues(repo, data)
        key = repo, int(parts[0])
        if parts[1:] == ["comments"]:
            self.assertIsNone(data)
            return deepcopy(self.comments)
        if parts[1:] == ["issue-field-values"]:
            if self.fail_fields:
                raise publishing.PublishingError("Unavailable")
            if data:
                for value in data["issue_field_values"]:
                    self.assertNotIn(value["field_id"], self.fields[key])
                    self.fields[key][value["field_id"]] = value["value"]
            return [
                {"issue_field_id": field, "value": value}
                for field, value in self.fields[key].items()
            ]
        if method == "PATCH":
            self.issues[key].update(data)
        return deepcopy(self.issues[key])

    def repo_issues(self, repo, data):
        if not data:
            return [
                deepcopy(issue)
                for (r, _), issue in reversed(list(self.issues.items()))
                if r == repo
            ]
        self.parent_posts += 1
        self.assertEqual(data["status"], "Backlog")
        self.assertEqual(data["assignees"], [OWNER])
        if self.when_posting:
            callback, self.when_posting = self.when_posting, None
            callback()
        key = self.entry(
            repo,
            700,
            body=data["body"],
            title=data["title"],
            type=data["type"],
            user={"login": BOT},
            assignees=data["assignees"],
        )
        if self.lose_parent_response:
            self.lose_parent_response = False
            raise publishing.PublishingError("Connection reset after accepting parent.")
        return deepcopy(self.issues[key])

    def run_report(self, receipt):
        with self.settings(FEEDBACK_REPOSITORY=receipt.repository):
            triage.run(receipt)
