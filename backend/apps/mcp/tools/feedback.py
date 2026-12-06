"""Account-bound MCP access to the same public feedback intake as the form."""

from typing import Annotated, Literal
from uuid import UUID

from asgiref.sync import sync_to_async
from django.conf import settings
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field
from rest_framework.exceptions import APIException, ValidationError

from apps.feedback.services import post_public_feedback, public_repository
from apps.mcp.framework.errors import ConnectionPermissionDenied, connection_error

from .schemas import FeedbackBoard, PostedFeedback


def register_feedback_tools(server):
    from apps.mcp.framework.oauth import resolve_token

    baseline = settings.MCP_REQUIRED_SCOPES
    post_scopes = [*baseline, settings.MCP_FEEDBACK_SCOPE]

    @server.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=False,
        ),
        structured_output=True,
        meta={"securitySchemes": [{"type": "oauth2", "scopes": baseline}]},
    )
    async def get_feedback_board() -> FeedbackBoard:
        """Find this app's public GitHub feedback board before posting. Null means publishing is unavailable."""
        repository = public_repository()
        url = f"https://github.com/{repository}/issues" if repository else None
        if repository and repository.lower() == "vanillaicecube/macromapper":
            url += "/views/MDQ6VmlldzM3NTY2"
        return FeedbackBoard(repository=repository, board_url=url)

    @server.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
        structured_output=True,
        meta={"securitySchemes": [{"type": "oauth2", "scopes": post_scopes}]},
    )
    async def post_feedback(
        repository: Annotated[str, Field(max_length=160)],
        kind: Literal["bug", "feature", "general"],
        description: Annotated[str, Field(min_length=1, max_length=2000)],
        submission_id: UUID,
    ) -> PostedFeedback:
        """Post the user's exact description as a public GitHub issue.

        Use the repository from get_feedback_board. Confirm the text and destination
        with the user. Generate a submission UUID and reuse it with the same arguments
        on retry.
        """
        access = get_access_token()

        def submit():
            if access is None:
                raise ConnectionPermissionDenied("Connect your account.")
            token = resolve_token(access.token)
            if not set(post_scopes).issubset(token.scope.split()):
                raise ConnectionPermissionDenied(
                    "Feedback permission is required.", "insufficient_scope"
                )
            data = dict(
                repository=repository,
                kind=kind,
                description=description,
                submission_id=submission_id,
            )
            issue, _ = post_public_feedback(token.user, data, user_agent=None)
            return PostedFeedback(**issue)

        try:
            return await sync_to_async(submit, thread_sensitive=True)()
        except ConnectionPermissionDenied as error:
            return connection_error(error, post_scopes)
        except ValidationError as error:
            raise ToolError(
                " ".join(
                    str(item) for errors in error.detail.values() for item in errors
                )
            ) from None
        except APIException as error:
            raise ToolError(str(error.detail)) from None
        except Exception:
            # An interrupted response may follow a successful GitHub write.
            raise ToolError(
                "Publication could not be confirmed. Retry with the same submission ID."
            ) from None
