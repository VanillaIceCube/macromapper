import json
import re
import time
from datetime import timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

import jwt
from django.conf import settings
from django.utils.text import Truncator

from .models import Feedback


class PublishingError(Exception):
    """An upstream error; never include a credential or a reporter's words."""


class Rejected(PublishingError):
    """GitHub definitively refused the request before creating an issue."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def github(path, token, data=None, method=None):
    request = Request(
        f"https://api.github.com/{path}",
        data=json.dumps(data).encode() if data is not None else None,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "X-GitHub-Api-Version": "2026-03-10",
        },
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=10) as response:
            return json.load(response)
    except HTTPError as exc:
        if 400 <= exc.code < 500 and exc.code != 408:
            raise Rejected(f"GitHub rejected the request (HTTP {exc.code}).") from None
        raise PublishingError(
            f"GitHub did not confirm the request (HTTP {exc.code})."
        ) from None
    except (OSError, URLError, ValueError) as exc:
        raise PublishingError(
            "GitHub configuration, connection or response could not be verified."
        ) from exc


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
        device = "Computer"
    return browser, device


def create_issue(receipt, values, user_agent, token):
    description = values["description"]
    plain = " ".join(description.split())
    title = Truncator(plain).chars(100)
    summary = Truncator(plain).words(40)
    source = "Submitted via MCP"
    if user_agent is not None:
        browser, device = client_context(user_agent)
        source = f"Submitted from {browser} on {device}"
    kind = Feedback.Kind(values["kind"]).label.lower()
    # A longer code fence preserves arbitrary text without executing GitHub mentions or embeds.
    fence = "`" * max([3, *(len(run) + 1 for run in re.findall(r"`+", description))])
    version = settings.FEEDBACK_APP_VERSION or "unknown"
    body = (
        f"## Summary\n\n{fence}\n{summary}\n{fence}\n\n"
        f"## Original feedback\n\n{fence}\n{description}\n{fence}\n\n"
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
    if type(result.get("number")) is not int or result["number"] < 1:
        raise PublishingError()
    if (result.get("status") or {}).get("category") == "planned":
        # Owner assignment can automatically move a new issue to Todo. Never issue a second
        # create if subsequent reconciliation of the new issue fails.
        path = f"repos/{receipt.repository}/issues/{result['number']}"
        try:
            current = github(path, token)
            protected = any(
                label["name"].lower() in {"codex", "jules"}
                for label in current.get("labels", [])
            )
            if (
                not protected
                and current.get("updated_at") == result.get("updated_at")
                and (current.get("status") or {}).get("category") == "planned"
            ):
                github(path, token, {"status": "Backlog"}, method="PATCH")
        except PublishingError as exc:
            raise PublishingError(
                "The issue was posted, but status confirmation failed."
            ) from exc
    return result["number"]


def find_published_issue(receipt, token):
    # A timeout after GitHub committed can be reconciled by marker without posting again.
    query = urlencode(
        {
            "q": f'repo:{receipt.repository} is:issue in:body "{receipt.reference}"',
            "per_page": 10,
        }
    )
    result = github(f"search/issues?{query}", token)
    marker = f"<!-- public-feedback:{receipt.reference} -->"

    def matching_number(issues):
        for issue in issues:
            if (issue.get("body") or "").endswith(marker) and issue.get("user", {}).get(
                "login"
            ) == settings.FEEDBACK_GITHUB_BOT:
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
