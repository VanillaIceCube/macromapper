"""Match published branches to issues without creating a Git ref."""

import re
from urllib.parse import quote, unquote

from . import publishing
from .links import endpoint, issue_graph, issue_key

IMPLEMENTATION = re.compile(
    r"\b(close[sd]?|fix(?:e[sd])?|resolve[sd]?|refs?|implement[sd]?)\s+",
    re.IGNORECASE,
)


def _pull_requests(issue, token):
    try:
        data = publishing.graphql(
            token,
            """query FeedbackDevelopment($id:ID!) {
          node(id:$id) { ... on Issue {
            timelineItems(first:100,itemTypes:[CROSS_REFERENCED_EVENT]) {
              nodes { ... on CrossReferencedEvent {
                willCloseTarget
                source { ... on PullRequest {
                  title body headRefName
                  headRepository { nameWithOwner visibility }
                  baseRepository { nameWithOwner }
                } }
              } }
            }
          } }
        }""",
            {"id": issue["id"]},
        )
        return (data["node"] or {}).get("timelineItems", {}).get("nodes", [])
    except publishing.Rejected as error:
        if error.status not in {403, 404}:
            raise
        return _public_pull_requests(issue, token)


def _public_pull_requests(issue, token):
    repo, _ = issue_key(issue)
    events = publishing.github(
        f"{endpoint(issue_key(issue))}/timeline?per_page=100", token
    )
    for event in events:
        if event.get("event") != "cross-referenced":
            continue
        pr_issue = (event.get("source") or {}).get("issue") or {}
        if (
            not pr_issue.get("pull_request")
            or pr_issue.get("repository_url", "").lower()
            != f"https://api.github.com/repos/{repo}"
            or type(pr_issue.get("number")) is not int
        ):
            continue
        try:
            pr = publishing.github(f"repos/{repo}/pulls/{pr_issue['number']}", None)
        except publishing.Rejected as error:
            if error.status == 404:
                continue
            raise
        head, base = pr["head"], pr["base"]
        head_repo = head.get("repo") or {}
        base_repo = base.get("repo") or {}
        yield {
            "willCloseTarget": False,
            "source": {
                "title": pr["title"],
                "body": pr["body"] or "",
                "headRefName": head["ref"],
                "headRepository": {
                    "nameWithOwner": head_repo.get("full_name", ""),
                    "visibility": head_repo.get("visibility"),
                },
                "baseRepository": {"nameWithOwner": base_repo.get("full_name", "")},
            },
        }


def _published(repo, branch, token):
    owner, slug = repo.split("/")
    try:
        data = publishing.graphql(
            token,
            """query FeedbackRef($owner:String!, $repo:String!, $ref:String!) {
              repository(owner:$owner,name:$repo){ref(qualifiedName:$ref){name}}
            }""",
            {"owner": owner, "repo": slug, "ref": f"refs/heads/{branch}"},
            missing_repository_ok=True,
        )
        ref = (data["repository"] or {}).get("ref")
    except publishing.Rejected as error:
        if error.status not in {403, 404}:
            raise
        ref = None
    # An Issues installation can lack Contents permission on a public branch.
    if not ref:
        try:
            ref = publishing.github(
                f"repos/{repo}/branches/{quote(branch, safe='')}", None
            )
        except publishing.Rejected as error:
            if error.status == 404:
                return False
            raise
    return ref["name"] == branch


def best_branch(issue, token):
    repo, number = issue_key(issue)
    owner, _ = repo.split("/")
    explicit = re.compile(
        rf"(?:{re.escape(repo)}#|(?<![\w/])#|"
        rf"https://github\.com/{re.escape(repo)}/issues/){number}(?!\d)",
        re.IGNORECASE,
    )
    closing = set()
    referenced = set()
    for event in _pull_requests(issue, token):
        pr = event.get("source") or {}
        head = pr.get("headRepository") or {}
        base = pr.get("baseRepository") or {}
        if (
            head.get("nameWithOwner", "").lower() != repo
            or head.get("visibility") != "PUBLIC"
            or base.get("nameWithOwner", "").lower() != repo
            or not pr.get("headRefName")
        ):
            continue
        if event["willCloseTarget"]:
            closing.add(pr["headRefName"])
        else:
            text = f"{pr['title']}\n{pr['body']}"
            if any(
                explicit.match(text, match.end())
                for match in IMPLEMENTATION.finditer(text)
            ):
                referenced.add(pr["headRefName"])

    # Only the repository owner can identify a branch through the issue body alone.
    if (issue.get("author") or {}).get("login", "").lower() == owner:
        for branch in re.findall(
            rf"\bPublished branch\]\(https://github\.com/{re.escape(repo)}/tree/([^\s)]+)\)",
            issue["body"],
            re.IGNORECASE,
        ):
            referenced.add(unquote(branch))

    for candidates in (closing, referenced - closing):
        published = [name for name in candidates if _published(repo, name, token)]
        if published:
            return published[0] if len(published) == 1 else None
    return None


def record(report, issue):
    if issue["linkedBranches"]["totalCount"]:
        return
    branch = best_branch(issue, report.read_token)
    if not branch:
        return
    key = issue_key(issue)
    # GitHub's public branch mutation creates a ref. Existing refs are read-only.
    url = f"https://github.com/{key[0]}/tree/{quote(branch, safe='/')}"
    footer = f"*Verified [published working branch]({url}). Native Development link unavailable via API.*"
    if footer in issue["body"].splitlines():
        return
    token = publishing.triage_token([key[0]], write=True)
    current = issue_graph(report, key, token)
    if not current or current["linkedBranches"]["totalCount"]:
        return
    body = publishing.with_footer(current["body"], footer)
    if body == current["body"]:
        return
    publishing.github(endpoint(key), token, {"body": body}, method="PATCH")
    confirmed = issue_graph(report, key, token)
    if not confirmed or footer not in confirmed["body"].splitlines():
        raise publishing.PublishingError("GitHub did not confirm the Development URL.")
