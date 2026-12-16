"""Exercise the production ASGI server with synthetic meal provider I/O."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from django.http import JsonResponse
from django.test import override_settings
from django.urls import path

from apps.estimates.provider import (
    EstimationProviderError,
    OpenAIMealEstimationProvider,
)

ROOT = Path(__file__).resolve().parents[3]


def health(request):
    return JsonResponse({"pid": os.getpid()})


def estimate(request, delay, budget):
    def parse(**kwargs):
        time.sleep(delay)
        return SimpleNamespace()

    client = SimpleNamespace(responses=SimpleNamespace(parse=parse))
    with override_settings(OPENAI_MEAL_ESTIMATION_TIMEOUT=budget):
        try:
            OpenAIMealEstimationProvider(client=client)._parse(model="fake")
        except EstimationProviderError:
            return JsonResponse({"pid": os.getpid()}, status=503)
    return JsonResponse({"pid": os.getpid()})


urlpatterns = [
    path("health", health),
    path("slow", estimate, {"delay": 35, "budget": 110}),
    path("deadline", estimate, {"delay": 1, "budget": 0.1}),
]


class UvicornDeadlineTests(unittest.TestCase):
    def test_slow_estimate_keeps_health_responsive_and_respects_deadlines(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            (target / "runtime_settings.py").write_text(
                "from config.settings import *\n"
                "ROOT_URLCONF = 'apps.estimates.tests.test_uvicorn_runtime'\n"
            )
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]

            # Serve the test routes through the real Django ASGI entry point.
            dockerfile = (ROOT / "docker" / "Dockerfile").read_text()
            command = json.loads(dockerfile.split("CMD ")[-1])
            self.assertEqual(command[:2], ["uvicorn", "config.asgi:application"])
            command[command.index("--host") + 1] = "127.0.0.1"
            command[command.index("--port") + 1] = str(port)
            command = [sys.executable, "-m", *command, "--app-dir", str(target)]
            env = {
                **os.environ,
                "DJANGO_MCP_ENABLED": "0",
                "DJANGO_SETTINGS_MODULE": "runtime_settings",
                "DJANGO_DEBUG": "1",
                "DJANGO_SECRET_KEY": "synthetic-runtime-test-key",
                "DJANGO_SQLITE_PATH": str(target / "test.sqlite3"),
            }
            url = f"http://127.0.0.1:{port}"

            def request(path, timeout=45):
                try:
                    response = urllib.request.urlopen(url + path, timeout=timeout)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    return response.status, json.loads(response.read())

            with (target / "server.log").open("w+") as log:
                process = subprocess.Popen(
                    command, cwd=ROOT, env=env, stdout=log, stderr=log
                )
                try:
                    status, body = 0, {}
                    for _ in range(100):
                        if process.poll() is not None:
                            log.seek(0)
                            self.fail(log.read())
                        try:
                            status, body = request("/health", timeout=1)
                            break
                        except OSError:
                            time.sleep(0.1)
                    else:
                        self.fail("Uvicorn did not start")
                    self.assertEqual(status, 200)
                    pid = body["pid"]
                    with ThreadPoolExecutor(max_workers=1) as executor:
                        slow = executor.submit(request, "/slow")
                        time.sleep(1)
                        started = time.monotonic()
                        self.assertEqual(
                            request("/health", timeout=2), (200, {"pid": pid})
                        )
                        self.assertLess(time.monotonic() - started, 2)
                        self.assertEqual(slow.result(timeout=40), (200, {"pid": pid}))
                    self.assertEqual(request("/deadline"), (503, {"pid": pid}))
                    self.assertEqual(request("/health"), (200, {"pid": pid}))
                finally:
                    process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)
