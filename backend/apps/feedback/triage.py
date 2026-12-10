"""Apply a saved or newly classified feedback report to its GitHub issues."""

import hashlib
import itertools
import logging
import re
from contextlib import contextmanager

from django.conf import settings

from . import branches, classification, links, parents, publishing
from .links import endpoint, issue_graph, issue_key

logger = logging.getLogger(__name__)

ORIGINAL_HEADING = "\n\n## Original feedback\n\n"
LEGACY_FEEDBACK = re.compile(
    r"(?P<fence>`{3,})\n(?P<text>.*?)\n(?P=fence)\n\n", re.DOTALL
)
FIELD_QUERY = """
query FeedbackFields($owner:String!, $repo:String!) {
  repository(owner:$owner, name:$repo) {
    issueFields(first:40) {
      nodes {
        ... on IssueFieldCommon { name fullDatabaseId }
        ... on IssueFieldSingleSelect { options { name } }
      }
    }
  }
}
"""


class Report:
    """The scope and retry state of one published submission."""

    def __init__(self, receipt, issue, saved, repositories, read_token):
        repo = receipt.repository.lower()
        self.source = repo, receipt.issue_number
        self.reference = receipt.reference
        self.issue = issue
        self.repositories = repositories
        self.read_token = read_token
        self.plan = saved["plan"]
        self.retry = False

        self.account = repo.split("/")[0]
        target = self.plan.get("owner")
        self.shared = target in classification.SHARED_OWNERS
        self.legacy = target is None
        self.owner_repo = f"{self.account}/{target}" if self.shared else repo
        self.shared_repos = {
            f"{self.account}/{slug}" for slug in classification.SHARED_OWNERS
        } & set(repositories)
        self.app_repos = {
            repo,
            f"{self.account}/notoli",
            f"{self.account}/macromapper",
            f"{self.account}/mera-mera-no-mi-chest",
        } & set(repositories)
        self.app_repos.discard(self.owner_repo)
        parent = saved["parent"]
        self.selected_parent = (parent["repo"], parent["number"]) if parent else None
        self.sister_keys = (
            [tuple(key) for key in saved.get("sisters", [])] if self.shared else []
        )

    @contextmanager
    def step(self, action):
        """Let independent writes finish, then retry unconfirmed operations together."""
        try:
            yield
        except publishing.Rejected as error:
            logger.warning(
                "GitHub declined %s for %s#%s: %s", action, *self.source, error
            )
            if error.status not in {401, 403, 404}:
                self.retry = True
        except publishing.PublishingError as error:
            logger.warning(
                "Could not confirm %s for %s#%s: %s", action, *self.source, error
            )
            self.retry = True


def run(receipt):
    repositories = _search_repositories(receipt)
    repo = receipt.repository.lower()
    source = repo, receipt.issue_number
    path = endpoint(source)
    token = publishing.triage_token([repo], write=True)
    issue = publishing.github(path, token)
    if not _source_allowed(issue, receipt.reference):
        return

    _, marker, _ = publishing.split_body(issue["body"])
    if not marker and issue["comments"]:
        marker = classification.legacy_marker(path, token)
    if marker:
        saved = classification.decode(marker)
        read_token = (
            publishing.triage_token(repositories, write=False)
            if "owner" in saved["plan"]
            else token
        )
    else:
        read_token = publishing.triage_token(repositories, write=False)
        saved = classification.propose(issue, source, repositories, read_token)
        issue = publishing.github(path, token)
        if not _source_allowed(issue, receipt.reference):
            return

    report = Report(receipt, issue, saved, repositories, read_token)
    changes = _issue_changes(issue, saved)
    if not marker:
        visible, _, receipt_marker = publishing.split_body(
            changes.get("body", issue["body"])
        )
        changes["body"] = (
            f"{visible}\n\n{classification.encode(saved)}\n{receipt_marker}"
        )
    if changes:
        with report.step("save source proposal"):
            publishing.github(path, token, changes, method="PATCH")
    with report.step("fill source fields"):
        _fill_fields(report, source, token)
    _reconcile(report, token)
    if report.retry:
        raise publishing.PublishingError("Some triage steps need to be retried.")


def _search_repositories(receipt):
    repo = receipt.repository.lower()
    slugs = settings.FEEDBACK_SEARCH_REPOS
    if (
        repo != settings.FEEDBACK_REPOSITORY.lower()
        or not re.fullmatch(r"[a-z0-9-]+/[a-z0-9_.-]+", repo)
        or not 1 <= len(slugs) <= 10
        or any(not re.fullmatch(r"[a-z0-9_.-]+", slug) for slug in slugs)
    ):
        raise publishing.PublishingError(
            "Invalid feedback triage repository configuration."
        )
    owner = repo.split("/")[0]
    repositories = list(dict.fromkeys(f"{owner}/{slug}" for slug in slugs))
    if (
        repo not in repositories
        or type(receipt.issue_number) is not int
        or receipt.issue_number < 1
    ):
        raise publishing.PublishingError("Invalid feedback triage source.")
    return repositories


def _source_allowed(issue, reference):
    try:
        return (
            links.open_issue(issue)
            and publishing.matches_receipt(issue, reference)
            and any(
                label["name"].lower() == "user-feedback" for label in issue["labels"]
            )
        )
    except (KeyError, TypeError, AttributeError):
        raise publishing.PublishingError(
            "GitHub returned an invalid feedback issue."
        ) from None


def _issue_changes(issue, saved):
    """Apply the proposal only to fields a maintainer has left untouched."""
    plan = saved["plan"]
    changes = {}
    if not issue.get("type"):
        changes["type"] = plan["type"]
    if issue["title"] == saved["originalTitle"] and issue["title"] != plan["title"]:
        changes["title"] = plan["title"]
    if hashlib.sha256(issue["body"].encode()).hexdigest() == saved["bodyHash"]:
        prefix, heading, original = issue["body"].partition(ORIGINAL_HEADING)
        if prefix and heading:
            if legacy := LEGACY_FEEDBACK.match(original):
                quote = publishing.quoted_text(legacy["text"])
                original = f"{quote}\n\n{original[legacy.end() :]}"
            summary = publishing.quoted_text(plan["summary"].strip())
            body = f"## Summary\n\n{summary}{heading}{original}"
            if body != issue["body"]:
                changes["body"] = body
    return changes


def _fill_fields(report, issue_key, token):
    repo, _ = issue_key
    path = endpoint(issue_key)
    plan = report.plan
    owner, slug = repo.split("/")
    data = publishing.graphql(token, FIELD_QUERY, {"owner": owner, "repo": slug})
    fields = {
        field.get("name", "").lower(): field
        for field in data["repository"]["issueFields"]["nodes"]
    }
    route = f"{path}/issue-field-values"
    current = {str(row["issue_field_id"]) for row in publishing.github(route, token)}
    missing = []
    for key in ("priority", "domain", "size"):
        field = fields.get(key, {})
        field_id = str(field.get("fullDatabaseId", ""))
        if not field_id.isdecimal() or int(field_id) < 1:
            raise publishing.PublishingError(f"Missing native feedback field: {key}.")
        if field_id in current:
            continue
        if not any(option["name"] == plan[key] for option in field.get("options", [])):
            raise publishing.PublishingError(f"Missing native feedback {key} option.")
        missing.append({"field_id": int(field_id), "value": plan[key]})
    if not missing:
        return
    issue = publishing.github(path, token)
    allowed = (
        _source_allowed(issue, report.reference)
        if issue_key == report.source
        else parents.managed(issue, report.reference)
    )
    if not allowed:
        return
    publishing.github(route, token, {"issue_field_values": missing})
    updated = {row["issue_field_id"] for row in publishing.github(route, token)}
    if not {row["field_id"] for row in missing} <= updated:
        raise publishing.PublishingError("GitHub did not confirm the planning fields.")


def _finish_parent(report, parent):
    if not parent["body"].rstrip().endswith(parents.marker(report.reference)):
        return
    key = issue_key(parent)
    token = publishing.triage_token([key[0]], write=True)
    path = endpoint(key)
    issue = publishing.github(path, token)
    if not parents.managed(issue, report.reference):
        return
    if not issue.get("type"):
        publishing.github(path, token, {"type": report.plan["type"]}, method="PATCH")
        issue = publishing.github(path, token)
        if not issue.get("type"):
            raise publishing.PublishingError(
                "GitHub did not confirm the parent issue type."
            )
    if issue.get("created_at") == issue.get("updated_at"):
        publishing.restore_backlog(key[0], issue, token)
        issue = publishing.github(path, token)
    if not (issue.get("status") or {}).get("name"):
        publishing.github(path, token, {"status": "Backlog"}, method="PATCH")
        if (publishing.github(path, token).get("status") or {}).get(
            "name"
        ) != "Backlog":
            raise publishing.PublishingError(
                "GitHub did not confirm the parent planning status."
            )
    _fill_fields(report, key, token)


def _add_sister(report, sisters, key):
    if (
        not key
        or key == report.source
        or key in sisters
        or key[0] not in report.app_repos
    ):
        return
    sister = issue_graph(report, key)
    if sister:
        sisters[key] = sister


def _match_children(report, parent, sisters):
    # Sharing an umbrella issue is insufficient evidence of the same change.
    _add_sister(report, sisters, parents.original_report(parent))
    children = []
    for child in parent["subIssues"]["nodes"]:
        key = issue_key(child)
        if key == report.source or key in sisters or key[0] not in report.app_repos:
            continue
        current = issue_graph(report, key)
        if current:
            children.append(current)
        if len(children) == classification.MAX_CANDIDATES:
            break
    if not children:
        return
    candidates = [
        classification.candidate(issue_key(item)[0], item) for item in children
    ]
    match = classification.classify(
        report.issue,
        candidates,
        source=report.source[0],
        owner_hint=issue_key(parent)[0],
    )
    for index in match["sisters"]:
        child = children[index - 1]
        sisters[issue_key(child)] = child


def _record_parent(report, parent, token):
    path = endpoint(report.source)
    issue = publishing.github(path, token)
    if not _source_allowed(issue, report.reference):
        return
    repo = parent["repository"]["nameWithOwner"]
    slug = repo.split("/")[1]
    number = parent["number"]
    footer = f"*Child of [{slug}#{number}](https://github.com/{repo}/issues/{number})*"
    body = publishing.with_footer(issue["body"], footer)
    if body != issue["body"]:
        publishing.github(path, token, {"body": body}, method="PATCH")


def _reconcile(report, source_token):
    source = issue_graph(report, report.source)
    if not source:
        return
    if report.legacy:
        # Earlier jobs can resume only the specific link in their receipt.
        if not report.selected_parent or (
            source["parent"] and issue_key(source["parent"]) != report.selected_parent
        ):
            return
        if report.selected_parent[0] not in report.repositories:
            return
        report.read_token = publishing.triage_token(
            [report.source[0], report.selected_parent[0]], write=False
        )

    sisters = {}
    parent = None
    with report.step("resolve parent"):
        if report.shared:
            # Follow the strongest match first if several app issues have parents.
            _add_sister(report, sisters, report.selected_parent)
            for key in report.sister_keys:
                _add_sister(report, sisters, key)
        parent = parents.resolve(report, source, sisters)

    if parent and report.shared:
        with report.step("fill managed parent fields"):
            _finish_parent(report, parent)
        with report.step("match existing children"):
            _match_children(report, parent, sisters)
    if report.shared:
        evidence = [source, *sisters.values()]
        if parent:
            evidence.append(parent)
        for item in evidence:
            for relation, key in links.explicit_links(item):
                if relation == "peer":
                    with report.step("read explicit companion"):
                        _add_sister(report, sisters, key)

    members = {report.source: source, **sisters}
    if parent:
        with report.step("attach source"):
            linked = links.attach(report, parent, source)
            if linked:
                _record_parent(report, parent, source_token)
        for sister in sisters.values():
            with report.step("attach sister"):
                links.attach(report, parent, sister)

    for first, second in itertools.combinations(members.values(), 2):
        if issue_key(first)[0] != issue_key(second)[0]:
            with report.step("link sister issues"):
                links.write_relationship(report, "peer", first, second)

    if report.legacy:
        return
    if parent:
        members[issue_key(parent)] = parent
    links.dependencies(report, members)
    for issue in members.values():
        with report.step("check Development"):
            branches.record(report, issue)
