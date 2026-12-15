"""Exercise feedback through the registered HTTP MCP transport."""

import unittest
from unittest.mock import patch

from asgiref.sync import sync_to_async
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.asgi import get_asgi_application
from django.core.cache import cache
from django.test import TransactionTestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from apps.feedback import publishing
from apps.mcp.framework.asgi import create_application
from apps.mcp.framework.tests.helpers import make_application, make_token

REPO = "VanillaIceCube/macromapper"


@unittest.skipUnless(settings.MCP_ENABLED, "Requires the enabled MCP profile")
@override_settings(
    PUBLIC_FEEDBACK_ENABLED=True,
    FEEDBACK_REPOSITORY=REPO,
    FEEDBACK_GITHUB_APP_ID="test",
    FEEDBACK_GITHUB_PRIVATE_KEY="test",
)
class FeedbackTransportTests(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = get_user_model().objects.create_user(
            "reporter", email="reporter@example.test"
        )
        self.token = make_token(self.user, make_application())

    async def test_discovery_permissions_publication_and_shared_quota(self):
        import httpx2

        app = create_application(get_asgi_application())
        async with (
            app.router.lifespan_context(app),
            httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app),
                base_url=settings.MCP_BASE_URL,
                headers={
                    "Accept": "application/json, text/event-stream",
                    "MCP-Protocol-Version": "2025-11-25",
                    "Authorization": "Bearer framework-access",
                },
            ) as client,
        ):

            async def rpc(method, params):
                response = await client.post(
                    "/mcp",
                    json={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": method,
                        "params": params,
                    },
                )
                self.assertEqual(response.status_code, 200, response.text)
                return response.json()["result"]

            async def tool(name, **arguments):
                return await rpc("tools/call", {"name": name, "arguments": arguments})

            tools = {t["name"]: t for t in (await rpc("tools/list", {}))["tools"]}
            post = tools["post_feedback"]
            self.assertTrue(tools["get_feedback_board"]["annotations"]["readOnlyHint"])
            self.assertTrue(post["annotations"]["openWorldHint"])
            self.assertFalse(post["annotations"]["readOnlyHint"])
            self.assertFalse(post["annotations"]["idempotentHint"])
            self.assertNotIn("submission_id", post["inputSchema"]["properties"])
            scopes = [*settings.MCP_REQUIRED_SCOPES, settings.MCP_FEEDBACK_SCOPE]
            self.assertEqual(post["_meta"]["securitySchemes"][0]["scopes"], scopes)
            board = (await tool("get_feedback_board"))["structuredContent"]
            self.assertEqual(
                board,
                {
                    "repository": REPO,
                    "board_url": f"https://github.com/{REPO}/issues/views/MDQ6VmlldzM3NTY2",
                },
            )
            args = dict(
                repository=REPO,
                kind="bug",
                description="  Exact words  ",
            )
            with (
                patch.object(
                    publishing, "installation_token", return_value="test"
                ) as token,
                patch.object(
                    publishing, "github", return_value={"number": 38}
                ) as github,
            ):
                denied = await tool("post_feedback", **args)
                self.assertTrue(denied["isError"])
                self.assertIn(
                    "insufficient_scope", denied["_meta"]["mcp/www_authenticate"][0]
                )
                self.token.scope = " ".join(scopes)
                await self.token.asave()
                with self.settings(PUBLIC_FEEDBACK_ENABLED=False):
                    self.assertIsNone(
                        (await tool("get_feedback_board"))["structuredContent"][
                            "board_url"
                        ]
                    )
                    self.assertTrue((await tool("post_feedback", **args))["isError"])
                for changes in (
                    {"repository": "someone/else"},
                    {"description": "  "},
                    {"kind": "other"},
                ):
                    self.assertTrue(
                        (await tool("post_feedback", **{**args, **changes}))["isError"]
                    )
                token.assert_not_called()
                result = (await tool("post_feedback", **args))["structuredContent"]
                self.assertEqual(
                    result,
                    {
                        "issue_number": 38,
                        "issue_url": f"https://github.com/{REPO}/issues/38",
                    },
                )
                issue = github.call_args.args[2]
                self.assertIn("Submitted via MCP", issue["body"])
                self.assertIn(args["description"], issue["body"])
                self.assertEqual(issue["labels"], ["user-feedback"])

                def submit_form():
                    form = APIClient()
                    form.force_authenticate(self.user)
                    response = form.post(
                        reverse("public-feedback-intake"), args, format="json"
                    )
                    self.assertEqual(response.status_code, 201)
                    self.assertEqual(
                        response.json(),
                        {
                            "issue_number": 38,
                            "issue_url": f"https://github.com/{REPO}/issues/38",
                        },
                    )

                # Start a fresh quota window. One form post and nine MCP posts use all ten slots.
                await cache.aclear()
                await sync_to_async(submit_form)()
                for _ in range(9):
                    response = await tool("post_feedback", **args)
                    self.assertEqual(response["structuredContent"], result)
                response = await tool("post_feedback", **args)
                self.assertTrue(response["isError"])
                self.assertIn("throttled", response["content"][0]["text"].lower())
                self.assertEqual(github.call_count, 11)
