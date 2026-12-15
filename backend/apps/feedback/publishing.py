import json
import logging
import re
import time
from html import escape
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4

import jwt
from django.conf import settings
from django.utils.text import Truncator

from .models import FeedbackKind

logger = logging.getLogger(__name__)
PROTECTED_LABELS = {"codex", "jules"}


class PublishingError(Exception):
    """An upstream error; never include a credential or a reporter's words."""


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
        raise PublishingError(
            f"GitHub did not confirm the request (HTTP {exc.code})."
        ) from None
    except (OSError, HTTPException, ValueError) as exc:
        raise PublishingError(
            "GitHub configuration, connection or response could not be verified."
        ) from exc


def installation_token(repository):
    app = settings.FEEDBACK_GITHUB_APP_ID
    private_key = settings.FEEDBACK_GITHUB_PRIVATE_KEY
    if (
        not app
        or not private_key
        or not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repository)
    ):
        raise PublishingError()
    now = int(time.time())
    try:
        signed = jwt.encode(
            {"iss": app, "iat": now - 60, "exp": now + 480},
            private_key,
            algorithm="RS256",
        )
        installation = github(f"repos/{repository}/installation", signed)
        if installation.get("app_slug") != settings.FEEDBACK_GITHUB_BOT.removesuffix(
            "[bot]"
        ):
            raise PublishingError()
        token = github(
            f"app/installations/{int(installation['id'])}/access_tokens",
            signed,
            {
                "repositories": [repository.split("/")[1]],
                "permissions": {"issues": "write"},
            },
        )["token"]
    except (KeyError, ValueError, jwt.PyJWTError) as exc:
        raise PublishingError(
            "GitHub configuration, connection or response could not be verified."
        ) from exc
    if github(f"repos/{repository}", token).get("visibility") != "public":
        raise PublishingError("Public feedback requires a public repository.")
    github(f"repos/{repository}/labels/user-feedback", token)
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


def create_issue(values, user_agent, token):
    repository = values["repository"]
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
        f"<!-- public-feedback:{uuid4()} -->"
    )
    result = github(
        f"repos/{repository}/issues",
        token,
        {
            "title": title,
            "body": body,
            "labels": ["user-feedback"],
            "status": "Backlog",
            "assignees": [repository.split("/")[0]],
        },
    )
    number = result.get("number") if isinstance(result, dict) else None
    if type(number) is not int or number < 1:
        raise PublishingError("GitHub did not confirm an issue number.")
    try:
        restore_backlog(repository, result, token)
    except PublishingError:
        # A status failure cannot undo the issue. Keep the link and never retry the POST.
        logger.warning("Could not restore Backlog for %s#%s.", repository, number)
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
