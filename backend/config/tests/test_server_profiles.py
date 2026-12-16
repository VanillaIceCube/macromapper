"""Django serves ordinary API requests in both MCP profiles."""

import os
import runpy
from pathlib import Path
from unittest.mock import patch

import httpx2
from django.conf import settings
from django.test import SimpleTestCase, override_settings


class ServerProfileTests(SimpleTestCase):
    @override_settings(ALLOWED_HOSTS=["localhost"])
    async def test_asgi_serves_rest_and_only_advertises_enabled_mcp(self):
        from config.asgi import application

        async with httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=application),
            base_url="http://localhost",
        ) as client:
            rest = await client.get("/api/notifications/")
            discovery = await client.get("/.well-known/oauth-protected-resource/mcp")

        self.assertEqual(rest.status_code, 401)
        self.assertEqual(discovery.status_code, 200 if settings.MCP_ENABLED else 404)

    def test_mcp_does_not_change_cookie_security_or_proxy_trust(self):
        settings_file = Path(__file__).resolve().parents[1] / "settings.py"
        for debug in ("0", "1"):
            for enabled in ("0", "1"):
                environment = {
                    "DJANGO_DEBUG": debug,
                    "DJANGO_MCP_ENABLED": enabled,
                    "DJANGO_SECRET_KEY": "disposable-settings-test-key",
                    "DJANGO_ALLOWED_HOSTS": "app.example.com",
                    "DJANGO_TRUSTED_PROXY_IPS": "192.0.2.2",
                }
                with (
                    self.subTest(debug=debug, mcp=enabled),
                    patch.dict(os.environ, environment, clear=True),
                    patch("dotenv.load_dotenv"),
                ):
                    values = runpy.run_path(str(settings_file))
                    self.assertEqual(values["SESSION_COOKIE_SECURE"], debug == "0")
                    self.assertEqual(values["CSRF_COOKIE_SECURE"], debug == "0")
                    self.assertEqual(values["TRUSTED_PROXY_IPS"], ["192.0.2.2"])
                    self.assertIsNone(values["SECURE_PROXY_SSL_HEADER"])
                    self.assertFalse(values["USE_X_FORWARDED_HOST"])
