import json
import logging
import re
import time
from datetime import timedelta
from html import escape
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

import jwt
from django.conf import settings
from django.utils.text import Truncator

from .models import FeedbackKind

logger = logging.getLogger(__name__)
PROTECTED_LABELS = {"codex", "jules"}
TRIAGE_MARKER = "<!-- feedback-triage-v1 "
PARENT_MARKER = "<!-- feedback-shared-parent-v1:"


class PublishingError(Exception):
    """An upstream error; never include a credential or a reporter's words."""


class Rejected(PublishingError):
    """GitHub definitively refused the request before creating an issue."""

    def __init__(self, message="", *, status=None):
        super().__init__(message)
        self.status = status


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def github(path, token, data=None, method=None):
    request = Request(
        f"https://api.github.com/{path}",
        data=json.dumps(data).encode() if data is not None else None,
        method=method,
        headers={
            **({"Authorization": f"Bearer {token}"} if token else {}),
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "X-GitHub-Api-Version": "2026-03-10",
        },
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=10) as response:
            return json.load(response)
    except HTTPError as exc:
        headers = exc.headers or {}
        if (
            400 <= exc.code < 500
            and exc.code not in {408, 429}
            and not headers.get("Retry-After")
            and headers.get("X-RateLimit-Remaining") != "0"
        ):
            raise Rejected(
                f"GitHub rejected the request (HTTP {exc.code}).", status=exc.code
            ) from None
        raise PublishingError(
            f"GitHub did not confirm the request (HTTP {exc.code})."
        ) from None
    except (OSError, HTTPException, ValueError) as exc:
        raise PublishingError(
            "GitHub configuration, connection or response could not be verified."
        ) from exc


def graphql(token, query, variables, *, missing_repository_ok=False):
    result = github("graphql", token, {"query": query, "variables": variables})
    errors = result.get("errors") or []
    if (
        missing_repository_ok
        and errors
        and all(
            error.get("type") == "NOT_FOUND" and error.get("path") == ["repository"]
            for error in errors
        )
    ):
        return {"repository": None}
    if errors or not result.get("data"):
        error_types = {error.get("type") for error in errors}
        for kind, status in (
            ("FORBIDDEN", 403),
            ("NOT_FOUND", 404),
            ("UNPROCESSABLE", 422),
        ):
            if error_types == {kind}:
                raise Rejected("GitHub refused a triage operation.", status=status)
        raise PublishingError("GitHub did not confirm a triage operation.")
    return result["data"]


def _issues_token(repositories, permission):
    app = settings.FEEDBACK_GITHUB_APP_ID
    private_key = settings.FEEDBACK_GITHUB_PRIVATE_KEY
    if (
        not app
        or not private_key
        or not repositories
        or any(
            not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo)
            for repo in repositories
        )
    ):
        raise PublishingError()
    now = int(time.time())
    try:
        signed = jwt.encode(
            {"iss": app, "iat": now - 60, "exp": now + 480},
            private_key,
            algorithm="RS256",
        )
        installation = github(f"repos/{repositories[0]}/installation", signed)
        if installation.get("app_slug") != settings.FEEDBACK_GITHUB_BOT.removesuffix(
            "[bot]"
        ):
            raise PublishingError()
        return github(
            f"app/installations/{int(installation['id'])}/access_tokens",
            signed,
            {
                "repositories": [repo.split("/")[1] for repo in repositories],
                "permissions": {"issues": permission},
            },
        )["token"]
    except (KeyError, ValueError, jwt.PyJWTError) as exc:
        raise PublishingError(
            "GitHub configuration, connection or response could not be verified."
        ) from exc


def installation_token(repository):
    token = _issues_token([repository], "write")
    if github(f"repos/{repository}", token).get("visibility") != "public":
        raise PublishingError("Public feedback requires a public repository.")
    github(f"repos/{repository}/labels/user-feedback", token)
    return token


def triage_token(repositories, *, write=False):
    owner = settings.FEEDBACK_REPOSITORY.partition("/")[0].lower()
    allowed = {f"{owner}/{slug}" for slug in settings.FEEDBACK_SEARCH_REPOS}
    repos = list(dict.fromkeys(repo.lower() for repo in repositories))
    if not repos or not set(repos) <= allowed or (write and len(repos) > 2):
        raise PublishingError("Invalid feedback triage destination.")
    token = _issues_token(repos, "write" if write else "read")
    if write and any(
        github(f"repos/{repo}", token).get("visibility") != "public" for repo in repos
    ):
        raise PublishingError("Public feedback requires a public repository.")
    return token


def client_context(user_agent):
    ua = user_agent[:512]
    browser = "Unknown browser"
    for family, pattern in (
        ("Edge", r"(?:EdgA?|EdgiOS)/(\d{1,3})\b"),
        ("Opera", r"(?:OPR|OPiOS)/(\d{1,3})\b"),
        ("Firefox", r"(?:Firefox|FxiOS)/(\d{1,3})\b"),
        ("Chrome", r"(?:Chrome|CriOS)/(\d{1,3})\b"),
        ("Safari", r"Version/(\d{1,3})\b.*Safari/"),
    ):
        match = re.search(pattern, ua)
        if match:
            browser = f"{family} {match[1]}"
            break
    device = "Unknown device"
    if re.search(r"iPad|Tablet|Android(?!.*Mobile)", ua):
        device = "Tablet"
    elif re.search(r"iPhone|iPod|Mobile", ua):
        device = "Phone"
    elif re.search(r"Windows NT|Macintosh|X11|CrOS", ua):
        device = "PC"
    return browser, device


def quoted_text(text):
    """Render feedback as wrapping, literal text inside a GitHub quote."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    escaped = escape(text, quote=False)
    # GitHub expands mentions, references, links and emoji in raw HTML text.
    escaped = re.sub(
        r"@(?=[\w-])|#(?=\d)|(?<=\bgh)-(?=\d)|:(?=//|[+\w-]+:)|(?<=www)\.",
        r"<span>\g<0></span>",
        escaped,
        flags=re.IGNORECASE,
    )
    paragraphs = re.split(r"\n(?:[ \t]*\n)+", escaped)
    content = "</p>\n<p>".join(
        paragraph.replace("\n", "<br>") for paragraph in paragraphs
    )
    return f"<blockquote>\n<p>{content}</p>\n</blockquote>"


def split_body(body):
    """Only the final publication receipt can authenticate a saved triage decision."""
    visible, _, receipt = body.rstrip().rpartition("\n")
    if receipt.startswith(PARENT_MARKER):
        return visible.rstrip(), "", receipt
    if not receipt.startswith("<!-- public-feedback:"):
        return body.rstrip(), "", ""
    text, _, marker = visible.rstrip().rpartition("\n")
    if marker.startswith(TRIAGE_MARKER) and marker.endswith(" -->"):
        return text.rstrip(), marker, receipt
    return visible.rstrip(), "", receipt


def with_footer(body, footer):
    visible, marker, receipt = split_body(body)
    if footer in visible.splitlines():
        return body
    metadata = "\n".join(filter(None, (marker, receipt)))
    return f"{visible}  \n{footer}\n\n{metadata}".rstrip()


def matches_receipt(issue, reference):
    return (
        not issue.get("pull_request")
        and (issue.get("user") or {}).get("login") == settings.FEEDBACK_GITHUB_BOT
        and (issue.get("body") or "").endswith(f"<!-- public-feedback:{reference} -->")
    )


def create_issue(receipt, values, user_agent, token):
    description = values["description"]
    plain = " ".join(description.split())
    title = Truncator(plain).chars(100)
    summary = Truncator(plain).words(40)
    source = "Submitted via MCP"
    if user_agent is not None:
        browser, device = client_context(user_agent)
        source = f"Submitted from {browser} on {device}"
    kind = FeedbackKind(values["kind"]).label.lower()
    version = settings.FEEDBACK_APP_VERSION or "unknown"
    body = (
        f"## Summary\n\n{quoted_text(summary)}\n\n"
        f"## Original feedback\n\n{quoted_text(description)}\n\n"
        f"*Submitted as {kind} in {settings.FEEDBACK_APP_NAME} · App version {version}*  \n"
        f"*{source}*\n\n"
        f"<!-- public-feedback:{receipt.reference} -->"
    )
    result = github(
        f"repos/{receipt.repository}/issues",
        token,
        {
            "title": title,
            "body": body,
            "labels": ["user-feedback"],
            "status": "Backlog",
            "assignees": [receipt.repository.split("/")[0]],
        },
    )
    number = result.get("number") if isinstance(result, dict) else None
    if type(number) is not int or number < 1:
        raise PublishingError("GitHub did not confirm an issue number.")
    try:
        restore_backlog(receipt.repository, result, token)
    except PublishingError:
        # A status failure cannot undo the issue. Keep the link and never retry the POST.
        logger.warning(
            "Could not restore Backlog for %s#%s.", receipt.repository, number
        )
    return number


def _is_planned(issue):
    status = issue.get("status") if isinstance(issue, dict) else None
    return isinstance(status, dict) and status.get("category") == "planned"


def restore_backlog(repository, created, token):
    # Assigning the owner can move a new issue to Todo. Leave subsequent edits alone.
    if not _is_planned(created) or not created.get("updated_at"):
        return
    path = f"repos/{repository}/issues/{created['number']}"
    current = github(path, token)
    if not _is_planned(current) or current.get("updated_at") != created["updated_at"]:
        return
    labels = current.get("labels")
    if not isinstance(labels, list) or any(
        not isinstance(label, dict)
        or str(label.get("name")).lower() in PROTECTED_LABELS
        for label in labels
    ):
        return
    github(path, token, {"status": "Backlog"}, method="PATCH")


def find_published_issue(receipt, token):
    # A timeout after GitHub committed can be reconciled by marker without posting again.
    query = urlencode(
        {
            "q": f'repo:{receipt.repository} is:issue in:body "{receipt.reference}"',
            "per_page": 10,
        }
    )
    result = github(f"search/issues?{query}", token)

    def matching_number(issues):
        for issue in issues:
            if matches_receipt(issue, receipt.reference):
                return issue["number"]
        return None

    number = matching_number(result.get("items", []))
    if number:
        return number
    # GitHub issue search is eventually consistent. Recent direct reads give failed
    # responses an immediate recovery path without another create request.
    params = urlencode(
        {
            "state": "all",
            "creator": settings.FEEDBACK_GITHUB_BOT,
            "since": (receipt.created_at - timedelta(minutes=1)).isoformat(),
            "sort": "created",
            "direction": "desc",
            "per_page": 100,
        }
    )
    recent = github(f"repos/{receipt.repository}/issues?{params}", token)
    return matching_number(recent)
