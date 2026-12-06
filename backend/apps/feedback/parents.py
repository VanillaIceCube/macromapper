"""Select the owning issue and serialize parent creation across app workers."""

import logging
import re
import time
from datetime import datetime, timedelta
from urllib.parse import urlencode
from uuid import uuid4

from django.conf import settings

from . import classification, links, publishing

logger = logging.getLogger(__name__)
PARENT_LOCK = "clerk-kent-parent-creation"
LEASE_SECONDS = 300
LOCK_PREFIX = "feedback-shared-parent-v1"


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


def _release_lock(lock, token):
    try:
        publishing.graphql(
            token,
            "mutation FeedbackReleaseParentLock($id:ID!) {"
            "deleteLabel(input:{id:$id}){clientMutationId}}",
            {"id": lock["node_id"]},
        )
    except publishing.Rejected as error:
        # A different worker can already have removed an expired lease.
        if error.status != 404:
            raise


def _acquire_lock(repo, token):
    path = f"repos/{repo}/labels"
    expiry = int(time.time()) + LEASE_SECONDS
    claim = f"{LOCK_PREFIX} {expiry} {uuid4().hex}"
    try:
        locked = publishing.github(
            path, token, {"name": PARENT_LOCK, "color": "ededed", "description": claim}
        )
    except publishing.PublishingError as exc:
        if isinstance(exc, publishing.Rejected) and exc.status != 422:
            raise
        try:
            locked = publishing.github(f"{path}/{PARENT_LOCK}", token)
        except publishing.Rejected as read_error:
            if read_error.status != 404:
                raise
            raise publishing.PublishingError(
                "Could not confirm the parent creation lock."
            ) from None
    description = locked["description"] or ""
    if description == claim:
        return locked, expiry
    match = re.fullmatch(rf"{LOCK_PREFIX} (\d+) [a-f0-9]{{32}}", description)
    if not match:
        raise publishing.Rejected(
            "The parent creation label is reserved by a maintainer."
        )
    if int(match[1]) <= time.time():
        _release_lock(locked, token)
    raise publishing.PublishingError(
        "Another worker is reconciling shared work in this repository."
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
    # A lost POST response leaves the lease in place. The original worker can
    # recover its own issue immediately without waiting to acquire it again.
    previous = _previous_post(_recent_issues(repo, since, token), report.reference)
    if previous:
        return links.issue_graph(report, (repo, previous["number"]))

    hub = f"{report.account}/agent-hub"
    lock_repo = hub if hub in report.repositories else repo
    lock_token = (
        token if lock_repo == repo else publishing.triage_token([lock_repo], write=True)
    )
    lock, expiry = _acquire_lock(lock_repo, lock_token)
    pending_post = False
    try:
        recent = list(_recent_issues(repo, since, token))
        previous = _previous_post(recent, report.reference)
        if previous:
            return links.issue_graph(report, (repo, previous["number"]))
        match = _matching_parent(report, recent, since)
        if match:
            return match
        if time.time() + 30 >= expiry:
            raise publishing.PublishingError(
                "The parent creation lock is about to expire."
            )

        pending_post = True
        created = publishing.github(f"repos/{repo}/issues", token, _parent_data(report))
        if type(created.get("number")) is not int or created["number"] < 1:
            raise publishing.PublishingError(
                "GitHub did not confirm the shared parent number."
            )
        pending_post = False
        publishing.restore_backlog(repo, created, token)
        parent = links.issue_graph(report, (repo, created["number"]))
        if not parent:
            raise publishing.PublishingError("GitHub did not confirm the new parent.")
        return parent
    except publishing.Rejected:
        pending_post = False
        raise
    finally:
        # Timeouts can mean GitHub accepted a write. Keep the lease in that case.
        if not pending_post:
            with report.step("release parent lock"):
                _release_lock(lock, lock_token)
