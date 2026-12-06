"""Read eligible issues and verify changes to GitHub's native relationships."""

import re

from django.conf import settings

from . import publishing

ISSUE_REFERENCE = re.compile(
    r"(?<![\w/])(?:https://github\.com/(?P<url_repo>[\w.-]+/[\w.-]+)/issues/"
    r"|(?P<short_repo>[\w.-]+/[\w.-]+)#)(?P<number>[1-9]\d*)\b",
    re.IGNORECASE,
)
PEER = re.compile(r"^(?:companion|counterpart|sister|related to)\b", re.IGNORECASE)
BLOCKED = re.compile(
    r"^(?:this (?:issue|work) (?:is )?)?(?:blocked by|depends on)\b", re.IGNORECASE
)
BLOCKING = re.compile(r"^(?:this (?:issue|work) )?(?:blocks|blocking)\b", re.IGNORECASE)


def issue_key(issue):
    return issue["repository"]["nameWithOwner"].lower(), issue["number"]


def endpoint(key):
    return f"repos/{key[0]}/issues/{key[1]}"


def references(text):
    for match in ISSUE_REFERENCE.finditer(text):
        repo = match["url_repo"] or match["short_repo"]
        yield repo.lower(), int(match["number"])


def explicit_links(issue):
    """Trust explicit relationship statements only on issues authored by the repository owner."""
    repo, _ = issue_key(issue)
    if (issue.get("author") or {}).get("login", "").lower() != repo.split("/")[0]:
        return
    fence = None
    for line in issue["body"].splitlines():
        if fence:
            if line.strip().startswith(fence):
                fence = None
            continue
        if line.lstrip().startswith(("```", "~~~")):
            fence = line.lstrip()[:3]
            continue
        if line.startswith((">", "    ")):
            continue
        statement = line.lstrip(" -*")
        if BLOCKED.match(statement):
            relation = "blocked"
        elif BLOCKING.match(statement):
            relation = "blocking"
        elif PEER.match(statement):
            relation = "peer"
        else:
            continue
        for target in references(statement):
            yield relation, target


def open_issue(issue):
    """REST search results also include pull requests."""
    labels = {label["name"].lower() for label in issue["labels"]}
    return (
        issue["state"] == "open"
        and not issue.get("pull_request")
        and not labels & publishing.PROTECTED_LABELS
    )


def eligible(issue):
    labels = issue["labels"]
    return (
        issue["repository"]["visibility"] == "PUBLIC"
        and issue["state"] == "OPEN"
        and not labels["pageInfo"]["hasNextPage"]
        and not {node["name"].lower() for node in labels["nodes"]}
        & publishing.PROTECTED_LABELS
    )


def issue_graph(report, key, token=None, *, follow_duplicates=False):
    if key[0] not in report.repositories:
        return None
    owner, repo = key[0].split("/")
    data = publishing.graphql(
        token or report.read_token,
        """query FeedbackEvidence($owner:String!, $repo:String!, $n:Int!) {
          repository(owner:$owner, name:$repo) {
            issue(number:$n) {
              id number title body state
              author { login }
              repository { nameWithOwner visibility }
              labels(first:100) { nodes { name } pageInfo { hasNextPage } }
              parent { number repository { nameWithOwner } }
              duplicateOf { number repository { nameWithOwner } }
              subIssues(first:100) { nodes { number repository { nameWithOwner } } }
              relatesTo(first:100) { nodes { id } }
              blockedBy(first:100) { nodes { id } }
              blocking(first:100) { nodes { id } }
              linkedBranches(first:1) { totalCount }
            }
          }
        }""",
        {"owner": owner, "repo": repo, "n": key[1]},
        missing_repository_ok=True,
    )
    issue = (data["repository"] or {}).get("issue")
    if not issue or issue_key(issue) != key or not eligible(issue):
        return None
    if issue["duplicateOf"] and not follow_duplicates:
        return None
    if key == report.source:
        author = (issue["author"] or {}).get("login", "").removesuffix("[bot]")
        labels = {label["name"].lower() for label in issue["labels"]["nodes"]}
        if (
            author != settings.FEEDBACK_GITHUB_BOT.removesuffix("[bot]")
            or "user-feedback" not in labels
            or not issue["body"].endswith(
                f"<!-- public-feedback:{report.reference} -->"
            )
        ):
            return None
    return issue


def attach(report, parent, child):
    """Return whether the child has this parent, preserving any manual choice."""
    parent_key, child_key = issue_key(parent), issue_key(child)
    if child["parent"]:
        return issue_key(child["parent"]) == parent_key
    token = publishing.triage_token([child_key[0], parent_key[0]], write=True)
    parent = issue_graph(report, parent_key, token)
    child = issue_graph(report, child_key, token)
    if not parent or not child:
        return False
    if child["parent"]:
        return issue_key(child["parent"]) == parent_key
    publishing.graphql(
        token,
        """mutation FeedbackAttach($parent:ID!, $child:ID!) {
          addSubIssue(input:{issueId:$parent,subIssueId:$child}) { issue { id } }
        }""",
        {"parent": parent["id"], "child": child["id"]},
    )
    linked = issue_graph(report, child_key, token)
    if not linked or not linked["parent"] or issue_key(linked["parent"]) != parent_key:
        raise publishing.PublishingError("GitHub did not confirm the parent link.")
    return True


def _linked(first, field, second, reverse):
    return any(node["id"] == second["id"] for node in first[field]["nodes"]) and any(
        node["id"] == first["id"] for node in second[reverse]["nodes"]
    )


def write_relationship(report, kind, first, second):
    field, reverse, mutation, argument = {
        "peer": ("relatesTo", "relatesTo", "addRelatesTo", "relatedIssueId"),
        "blocked": ("blockedBy", "blocking", "addBlockedBy", "blockingIssueId"),
    }[kind]
    if _linked(first, field, second, reverse):
        return
    keys = issue_key(first), issue_key(second)
    token = publishing.triage_token([key[0] for key in keys], write=True)
    first, second = (issue_graph(report, key, token) for key in keys)
    if not first or not second or _linked(first, field, second, reverse):
        return
    publishing.graphql(
        token,
        f"mutation FeedbackRelationship($first:ID!,$second:ID!){{"
        f"{mutation}(input:{{issueId:$first,{argument}:$second}}){{issue{{id}}}}}}",
        {"first": first["id"], "second": second["id"]},
    )
    first, second = (issue_graph(report, key) for key in keys)
    if not first or not second or not _linked(first, field, second, reverse):
        raise publishing.PublishingError(
            "GitHub did not confirm both sides of the relationship."
        )


def dependencies(report, issues):
    pairs = set()
    for key, issue in issues.items():
        for relation, target in explicit_links(issue):
            if (
                relation == "peer"
                or target == key
                or target[0] not in report.repositories
            ):
                continue
            if not report.shared and target[0] != report.source[0]:
                continue
            pair = (key, target) if relation == "blocked" else (target, key)
            pairs.add(pair)
    for blocked, blocker in sorted(pairs):
        with report.step("link dependency"):
            first = issues.get(blocked) or issue_graph(report, blocked)
            second = issues.get(blocker) or issue_graph(report, blocker)
            if first and second:
                write_relationship(report, "blocked", first, second)
