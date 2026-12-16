"""Django trusts forwarded headers only from the configured proxy."""

import io

from asgiref.sync import async_to_sync
from django.core.exceptions import ImproperlyConfigured
from django.core.handlers.asgi import ASGIRequest
from django.test import SimpleTestCase, override_settings

from apps.mcp.framework.proxy import TrustedProxyHeadersMiddleware


class ProxyTrustTests(SimpleTestCase):
    @override_settings(ALLOWED_HOSTS=["app.example"])
    def inspect_request(self, peer, trusted_ips):
        captured = {}

        async def app(scope, receive, send):
            request = ASGIRequest(scope, io.BytesIO())
            captured.update(
                scheme=request.scheme,
                host=request.get_host(),
                client=request.META.get("REMOTE_ADDR"),
                headers=dict(scope["headers"]),
            )

        scope = {
            "type": "http",
            "method": "GET",
            "path": "/auth/mcp/authorize/",
            "query_string": b"",
            "scheme": "http",
            "server": ("backend", 8000),
            "client": peer,
            "headers": [
                (b"host", b"app.example"),
                (b"x-forwarded-host", b"attacker.example"),
                (b"x-forwarded-proto", b"https"),
                (b"x-forwarded-for", b"198.51.100.23"),
                (b"forwarded", b"host=attacker.example;proto=https"),
            ],
        }
        async_to_sync(TrustedProxyHeadersMiddleware(app, trusted_ips))(
            scope, None, None
        )
        return captured

    def test_untrusted_peer_cannot_forge_django_scheme_host_or_client(self):
        for peer, trusted in (
            (("192.0.2.3", 1234), ["192.0.2.2"]),
            (("127.0.0.1", 1234), []),
            (None, ["192.0.2.2"]),
        ):
            request = self.inspect_request(peer, trusted)
            self.assertEqual(request["scheme"], "http")
            self.assertEqual(request["host"], "app.example")
            self.assertEqual(request["client"], peer[0] if peer else None)
            self.assertEqual(request["headers"], {b"host": b"app.example"})

    def test_exact_trusted_proxy_sets_scheme_and_client_but_not_host(self):
        request = self.inspect_request(("192.0.2.2", 1234), ["192.0.2.2"])
        self.assertEqual(request["scheme"], "https")
        self.assertEqual(request["host"], "app.example")
        self.assertEqual(request["client"], "198.51.100.23")
        self.assertNotIn(b"x-forwarded-host", request["headers"])
        self.assertNotIn(b"forwarded", request["headers"])

    def test_wildcards_subnets_and_hostnames_are_rejected(self):
        for value in ("*", "192.0.2.0/29", "proxy", "invalid"):
            with self.assertRaises(ImproperlyConfigured):
                TrustedProxyHeadersMiddleware(None, [value])
