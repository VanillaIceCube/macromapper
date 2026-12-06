"""Find, recover or create the owning issue for a feedback report."""

import logging
from datetime import datetime, timedelta
from urllib.parse import urlencode

from django.conf import settings

from . import classification, links, publishing

logger = logging.getLogger(__name__)


def marker(reference):
    return f"{publishing.PARENT_MARKER}{reference} -->"


def managed(issue, reference):
    return (
        links.open_issue(issue)
        and (issue.get("user") or {}).get("login") == settings.FEEDBACK_GITHUB_BOT
        and (issue.get("body") or "").rstrip().endswith(marker(reference))
    )


def _shared_parent(issue):
    author = (issue.get("author") or {}).get("login", "").removesuffix("[bot]")
    _, _, receipt = publishing.split_body(issue["body"])
    return author == settings.FEEDBACK_GITHUB_BOT.removesuffix(
        "[bot]"
    ) and receipt.startswith(publishing.PARENT_MARKER)


def original_report(parent):
    if _shared_parent(parent):
        for line in parent["body"].splitlines():
            if line.startswith("Original report "):
                return next(links.references(line), None)
    return None


def _canonical(report, key):
    seen = {report.source}
    while key not in seen and len(seen) <= 8:
        seen.add(key)
        issue = links.issue_graph(report, key, follow_duplicates=True)
        if not issue:
            return None
        if issue["duplicateOf"]:
            key = links.issue_key(issue["duplicateOf"])
            continue
        if key[0] == report.owner_repo or report.legacy:
            return issue
        if not issue["parent"] or not report.shared:
            return None
        key = links.issue_key(issue["parent"])
    return None


def resolve(report, source, sisters):
    # A maintainer's choice wins even when it is outside the worker's scope.
    if source["parent"]:
        key = links.issue_key(source["parent"])
        parent = links.issue_graph(report, key)
        if not parent or report.legacy or key[0] == report.owner_repo:
            return parent
        if report.shared and key[0] in report.shared_repos and _shared_parent(parent):
            return parent
        return None

    if report.selected_parent and report.selected_parent not in sisters:
        parent = _canonical(report, report.selected_parent)
        if parent:
            return parent
    if not report.shared or report.owner_repo not in report.repositories:
        return None
    for sister in sisters.values():
        if sister["parent"]:
            parent = _canonical(report, links.issue_key(sister["parent"]))
            if parent:
                return parent
    return _create_or_recover(report)


def _recent_issues(repository, since, token):
    # Direct listing also finds writes that GitHub search has not indexed yet.
    params = {"state": "all", "sort": "created", "direction": "desc", "per_page": 100}
    for page in range(1, 11):
        issues = publishing.github(
            f"repos/{repository}/issues?{urlencode(params | {'page': page})}", token
        )
        for issue in issues:
            if issue["created_at"] < since:
                return
            if not issue.get("pull_request"):
                yield issue
        if len(issues) < 100:
            return
    raise publishing.PublishingError(
        "Could not check all recent work before creating a parent."
    )


def _previous_post(issues, reference):
    # Even a closed or protected issue proves our POST was accepted.
    for issue in issues:
        if (issue.get("user") or {}).get("login") == settings.FEEDBACK_GITHUB_BOT and (
            issue.get("body") or ""
        ).rstrip().endswith(marker(reference)):
            return issue
    return None


def _matching_parent(report, recent, since):
    candidates = [
        classification.candidate(report.owner_repo, item)
        for item in recent
        if links.open_issue(item)
        and (report.owner_repo, item["number"]) != report.source
    ]
    # Two reports can initially disagree on ownership. Check recent Clerk Kent
    # parents in the other shared repos before creating an overlapping issue.
    for repo in sorted(report.shared_repos - {report.owner_repo}):
        try:
            for item in _recent_issues(repo, since, report.read_token):
                if publishing.PARENT_MARKER not in (item["body"] or ""):
                    continue
                issue = links.issue_graph(report, (repo, item["number"]))
                if issue and _shared_parent(issue):
                    candidates.append(classification.candidate(repo, issue))
        except publishing.Rejected as error:
            if error.status not in {401, 403, 404}:
                raise
            logger.warning("Could not check recent shared parents in %s.", repo)
    if not candidates:
        return None

    words = set(classification.terms(report.plan["title"]))
    candidates.sort(
        key=lambda item: len(words.intersection(classification.terms(item["title"]))),
        reverse=True,
    )
    candidates = candidates[: classification.MAX_CANDIDATES]
    decision = classification.classify(
        report.issue, candidates, source=report.source[0], owner_hint=report.owner_repo
    )
    if not decision["parent"]:
        return None
    selected = candidates[decision["parent"] - 1]
    repo = selected["repo"]
    if repo != report.owner_repo and repo != f"{report.account}/{decision['owner']}":
        return None
    return links.issue_graph(report, (repo, selected["number"]))


def _parent_data(report):
    plan = report.plan
    repo, number = report.source
    body = (
        f"## Shared outcome\n\n{publishing.quoted_text(plan['summary'].strip())}\n\n"
        f"## Verification\n\n{publishing.quoted_text(plan['verification'].strip())}\n\n"
        f"Original report https://github.com/{repo}/issues/{number}\n\n{marker(report.reference)}"
    )
    return {
        "title": plan["title"],
        "body": body,
        "type": plan["type"],
        "assignees": [report.account],
        "status": "Backlog",
    }


def _create_or_recover(report):
    repo = report.owner_repo
    token = publishing.triage_token([repo], write=True)
    since = (
        (datetime.fromisoformat(report.issue["created_at"]) - timedelta(days=1))
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )
    recent = list(_recent_issues(repo, since, token))
    previous = _previous_post(recent, report.reference)
    if previous:
        return links.issue_graph(report, (repo, previous["number"]))

    # Two workers can still post at once. Daily triage reconciles those duplicates.
    match = _matching_parent(report, recent, since)
    if match:
        return match

    created = publishing.github(f"repos/{repo}/issues", token, _parent_data(report))
    if type(created.get("number")) is not int or created["number"] < 1:
        raise publishing.PublishingError(
            "GitHub did not confirm the shared parent number."
        )
    publishing.restore_backlog(repo, created, token)
    parent = links.issue_graph(report, (repo, created["number"]))
    if not parent:
        raise publishing.PublishingError("GitHub did not confirm the new parent.")
    return parent
