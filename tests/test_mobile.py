"""Real HTTP transport tests using a controlled fake inference backend."""
from contextlib import contextmanager, ExitStack
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("mobile_server", ROOT / "mobile/server.py")
mobile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mobile)


class FakeModel(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"data":[{"id":"test-model"}]}')

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.received = body
        self.server.authorization = self.headers.get("Authorization")
        if body.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(b'data: {"choices":[{"delta":{"content":"hi"}}]}\n\n')
            self.wfile.flush()
            self.server.first_sent.set()
            self.server.release.wait(3)
            self.wfile.write(b'data: [DONE]\n\n')
        elif body.get("model") == "missing":
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b'{"error":{"message":"unknown model"}}')
        else:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"message": {"content": "hello"}}]}).encode())


@contextmanager
def serving(server):
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=3)


class MobileTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.contexts = ExitStack()
        self.addCleanup(self.contexts.close)
        backend = ThreadingHTTPServer(("127.0.0.1", 0), FakeModel)
        backend.first_sent = threading.Event()
        backend.release = threading.Event()
        self.backend = self.contexts.enter_context(serving(backend))
        self.addCleanup(backend.release.set)
        self.config = mobile.load_config(Path(self.directory.name))
        self.config["upstream_port"] = backend.server_port
        self.config["origins"] = ["https://client.example.com"]
        self.runtime = mobile.Runtime(self.config, Path(self.directory.name), external=True)
        self.runtime.registry = Path(self.directory.name) / "registry"
        self.addCleanup(self.runtime.close)
        self.server = self.contexts.enter_context(serving(mobile.Server(("127.0.0.1", 0), self.runtime)))

    def request(self, path, method="GET", body=None, auth=True, headers=None):
        request_headers = {"Content-Type": "application/json"}
        if auth:
            request_headers["Authorization"] = "Bearer " + self.config["api_key"]
        request_headers.update(headers or {})
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=request_headers)
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            conn.close()

    def test_static_login_and_key_never_exposed(self):
        code, headers, body = self.request("/", auth=False)
        self.assertEqual(code, 200)
        self.assertIn(b"LiteRT-LM Mobile", body)
        self.assertNotIn(self.config["api_key"].encode(), body)
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        for path in ("/api/status", "/v1/models", "/../../server.py"):
            self.assertEqual(self.request(path, auth=False)[0], 401)
        self.assertEqual(self.request("/v1/models", headers={"Authorization": "Bearer incorrect"})[0], 401)

    def test_status_models_and_upstream_key_isolation(self):
        self.assertEqual(json.loads(self.request("/api/status")[2])["state"], "ready")
        self.assertEqual(json.loads(self.request("/v1/models")[2])["data"][0]["id"], "test-model")
        data = {"model": "test-model", "messages": [{"role": "user", "content": "hi"}], "stream": False}
        code, _, body = self.request("/v1/chat/completions", "POST", json.dumps(data))
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)["choices"][0]["message"]["content"], "hello")
        self.assertEqual(self.backend.received, data)
        self.assertIsNone(self.backend.authorization)

    def test_cors_preflight_requires_exact_origin(self):
        code, headers, _ = self.request("/v1/models", "OPTIONS", auth=False,
                                        headers={"Origin": "https://client.example.com"})
        self.assertEqual(code, 204)
        self.assertEqual(headers["Access-Control-Allow-Origin"], "https://client.example.com")
        self.assertEqual(self.request("/v1/models", "OPTIONS", auth=False,
                                     headers={"Origin": "https://evil.example.com"})[0], 403)
        self.assertNotIn("Access-Control-Allow-Origin", self.request("/v1/models", headers={"Origin": "https://evil.example.com"})[1])
        self.assertEqual(self.request("/api/start", "OPTIONS", auth=False,
                                     headers={"Origin": "https://client.example.com"})[0], 404)

    def test_mdpro_always_allowed_on_preflight_success_and_errors(self):
        # Even an old configuration with no saved origins must allow MDpro.
        self.config["origins"] = []
        origin = {"Origin": mobile.MDPRO_ORIGIN}
        for path in mobile.ROUTES:
            code, headers, _ = self.request(path, "OPTIONS", auth=False,
                headers={**origin, "Access-Control-Request-Headers": "authorization, content-type, x-stainless-lang"})
            self.assertEqual(code, 204)
            self.assertEqual(headers["Access-Control-Allow-Origin"], mobile.MDPRO_ORIGIN)
            self.assertIn("x-stainless-lang", headers["Access-Control-Allow-Headers"])
        for auth, expected in ((False, 401), (True, 200)):
            code, headers, _ = self.request("/v1/models", auth=auth, headers=origin)
            self.assertEqual(code, expected)
            self.assertEqual(headers["Access-Control-Allow-Origin"], mobile.MDPRO_ORIGIN)
        code, headers, _ = self.request("/v1/chat/completions", "POST", '{"model":"missing","messages":[]}', headers=origin)
        self.assertEqual(code, 404)
        self.assertEqual(headers["Access-Control-Allow-Origin"], mobile.MDPRO_ORIGIN)
        code, headers, _ = self.request("/v1/chat/completions", "POST", '{"model":"test-model","messages":[]}', headers=origin)
        self.assertEqual(code, 200)
        self.assertEqual(headers["Access-Control-Allow-Origin"], mobile.MDPRO_ORIGIN)
        self.assertEqual(self.request("/v1/models", "OPTIONS", auth=False,
                                     headers={"Origin": "https://mdproviewer.vercel.app.evil.example"})[0], 403)

    def test_existing_config_migrates_without_losing_key_or_custom_origins(self):
        path = Path(self.directory.name)
        config = dict(self.config, origins=["https://client.example.com"])
        (path / "settings.json").write_text(json.dumps(config))
        upgraded = mobile.load_config(path)
        self.assertEqual(upgraded["api_key"], config["api_key"])
        self.assertEqual(upgraded["origins"], [mobile.MDPRO_ORIGIN, "https://client.example.com"])
        self.assertIn(mobile.MDPRO_ORIGIN, json.loads((path / "settings.json").read_text())["origins"])

    def test_diagnostics_distinguish_cors_auth_and_runtime_without_key_leak(self):
        config = dict(self.config, port=self.server.server_port)
        report = mobile.diagnose(config)
        self.assertTrue(report["cors_ok"])
        self.assertTrue(report["gateway_ok"])
        self.assertTrue(report["runtime_ready"])
        self.assertEqual(report["checks"]["models"]["model_count"], 1)
        self.assertNotIn(config["api_key"], json.dumps(report))
        report = mobile.diagnose(dict(config, api_key="incorrect-test-key-never-printed"))
        self.assertTrue(report["cors_ok"])
        self.assertFalse(report["gateway_ok"])
        self.assertEqual(report["checks"]["models"]["http_status"], 401)
        self.assertNotIn("incorrect-test-key-never-printed", json.dumps(report))

    def test_connection_addresses_saved_without_exposing_key_or_fetching_urls(self):
        self.assertEqual(self.request("/api/network", auth=False)[0], 401)
        with patch.object(mobile, "discover_addresses", return_value=[("wifi", "192.168.43.1")]):
            payload = {"wifi": "192.168.1.25", "tailscale": "100.80.1.2", "public": "https://phone.example.com/v1"}
            code, _, body = self.request("/api/network", "POST", json.dumps(payload))
            self.assertEqual(code, 200)
            data = json.loads(body)
            self.assertEqual(data["saved"]["tailscale"], "http://100.80.1.2:9381")
            self.assertEqual(data["saved"]["public"], "https://phone.example.com")
            self.assertTrue(any(entry["api_url"] == "http://192.168.43.1:9381/v1" for entry in data["addresses"]))
            self.assertNotIn(self.config["api_key"].encode(), body)
            again = json.loads(self.request("/api/network")[2])
            self.assertEqual(again["saved"], data["saved"])
            # A CLI tunnel registration must appear without restarting the gateway.
            mobile.save_addresses(self.config, Path(self.directory.name), {"public": "https://new.trycloudflare.com"})
            again = json.loads(self.request("/api/network")[2])
            self.assertEqual(again["saved"]["public"], "https://new.trycloudflare.com")

    def test_addresses_validate_and_respect_changed_gateway_port(self):
        self.assertEqual(mobile.normalize_address("tailscale", "100.80.1.2", 9391), "http://100.80.1.2:9391")
        self.assertEqual(mobile.normalize_address("tailscale", "phone.my-tailnet.ts.net", 9391), "http://phone.my-tailnet.ts.net:9391")
        self.assertEqual(mobile.normalize_address("tailscale", "https://phone.my-tailnet.ts.net", 9391), "https://phone.my-tailnet.ts.net")
        for values in ({"tailscale": "192.168.1.1"}, {"wifi": "8.8.8.8"}, {"public": "http://example.com"},
                       {"public": "https://user:secret@example.com"}, {"public": "https://example.com/?key=secret"},
                       {"public": "javascript:alert(1)"}, {"origins": []}):
            with self.subTest(values=values):
                self.assertEqual(self.request("/api/network", "POST", json.dumps(values))[0], 400)

    def test_tunnel_url_discovery_ignores_unrelated_log_links(self):
        spec = importlib.util.spec_from_file_location("mobile_tunnel", ROOT / "mobile/scripts/tunnel.py")
        tunnel = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tunnel)
        self.assertEqual(tunnel.find_tunnel_url("| https://phone-abc.trycloudflare.com |"), "https://phone-abc.trycloudflare.com")
        self.assertIsNone(tunnel.find_tunnel_url("https://developers.cloudflare.com/tunnel/"))

    def test_web_download_is_authenticated_async_single_job_and_registers_model(self):
        self.assertEqual(self.request("/api/downloads", auth=False)[0], 401)
        self.assertEqual(self.request("/api/downloads", "POST", '{"model":"e2b"}', auth=False)[0], 401)
        for payload in ({"model": "other"}, {"model": ["e2b"]}, {"model": "e2b", "hf_token": "bad token"}):
            self.assertEqual(self.request("/api/downloads", "POST", json.dumps(payload))[0], 400)
        target = self.runtime.model_file("e2b")
        code = ("import os,time; from pathlib import Path; print(os.environ['HF_TOKEN'],flush=True); time.sleep(.5); "
                f"p=Path({str(target)!r}); p.parent.mkdir(parents=True); p.write_bytes(b'test-model')")
        original = subprocess.Popen
        launched = []
        def launch(command, **kwargs):
            launched.append(command)
            return original([sys.executable, "-u", "-c", code], **kwargs)
        with patch.object(mobile, "cli_executable", return_value="litert-lm"), patch.object(mobile.subprocess, "Popen", side_effect=launch):
            status, _, body = self.request("/api/downloads", "POST", '{"model":"e2b","hf_token":"hf_testsecret"}')
            self.assertEqual(status, 202)
            self.assertEqual(json.loads(body)["job"]["state"], "downloading")
            self.assertEqual(self.request("/api/downloads", "POST", '{"model":"e4b"}')[0], 409)
            self.assertEqual(self.request("/", auth=False)[0], 200)
            self.runtime.download_thread.join(timeout=8)
        data = json.loads(self.request("/api/downloads")[2])
        self.assertEqual(data["job"]["state"], "completed")
        self.assertTrue(data["models"][0]["installed"])
        self.assertIn("[숨김]", "\n".join(data["job"]["logs"]))
        self.assertNotIn("hf_testsecret", json.dumps(data))
        self.assertNotIn("hf_testsecret", (Path(self.directory.name) / "settings.json").read_text())
        self.assertEqual(launched[0], ["litert-lm", "import", "--from-huggingface-repo=litert-community/gemma-4-E2B-it-litert-lm", "gemma-4-E2B-it.litertlm", "gemma4-e2b"])
        with patch.object(mobile.subprocess, "Popen") as create:
            self.assertEqual(self.request("/api/downloads", "POST", '{"model":"e2b"}')[0], 202)
            self.assertEqual(self.runtime.download_job["state"], "completed")
            create.assert_not_called()

    def test_web_download_reports_failure_and_cancel_stops_child(self):
        original = subprocess.Popen
        with patch.object(mobile, "cli_executable", return_value="litert-lm"), patch.object(mobile.subprocess, "Popen", side_effect=lambda *args, **kwargs: original([sys.executable, "-u", "-c", "print('HTTP 403: gated model'); raise SystemExit(3)"], **kwargs)):
            self.request("/api/downloads", "POST", '{"model":"e4b"}')
            self.runtime.download_thread.join(timeout=8)
        result = self.runtime.downloads()["job"]
        self.assertEqual(result["state"], "failed")
        self.assertIn("403", "\n".join(result["logs"]))
        self.assertIsNotNone(result["error"])
        with patch.object(mobile, "cli_executable", return_value="litert-lm"), patch.object(mobile.subprocess, "Popen", side_effect=lambda *args, **kwargs: original([sys.executable, "-u", "-c", "import time; print('downloading',flush=True); time.sleep(60)"], **kwargs)):
            self.request("/api/downloads", "POST", '{"model":"e2b"}')
            with self.runtime.lock:
                process = self.runtime.download_proc
            self.assertEqual(self.request("/api/downloads/cancel", "POST", "{}")[0], 200)
            self.runtime.download_thread.join(timeout=8)
            self.assertEqual(self.runtime.downloads()["job"]["state"], "cancelled")
            if process:
                self.assertIsNotNone(process.poll())

    def test_invalid_body_and_route_rejected(self):
        for body in ("{", "[]", '{"messages":"wrong"}'):
            self.assertEqual(self.request("/v1/chat/completions", "POST", body)[0], 400)
        self.assertEqual(self.request("/v1/chat/completions", "POST", "", headers={"Content-Length": str(mobile.MAX_BODY + 1)})[0], 400)
        self.assertEqual(self.request("/arbitrary", "POST", "{}")[0], 404)
        self.assertEqual(self.request("/api/start", "POST", "{}", auth=False)[0], 401)
        self.assertEqual(self.request("/api/start", "POST", "{}")[0], 400)
        self.assertEqual(self.request("/api/stop", "POST", "{}")[0], 400)

    def test_upstream_errors_and_concurrency_limit(self):
        code, _, body = self.request("/v1/chat/completions", "POST", '{"model":"missing","messages":[]}')
        self.assertEqual(code, 404)
        self.assertEqual(json.loads(body)["error"]["message"], "unknown model")
        self.runtime.slots.acquire()
        self.runtime.slots.acquire()
        try:
            self.assertEqual(self.request("/v1/models")[0], 429)
        finally:
            self.runtime.slots.release()
            self.runtime.slots.release()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.config["upstream_port"] = sock.getsockname()[1]
            self.assertEqual(self.request("/v1/models")[0], 502)

    def test_sse_first_event_delivered_before_backend_finishes(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            conn.request("POST", "/v1/chat/completions", '{"messages":[],"stream":true}',
                         {"Authorization": "Bearer " + self.config["api_key"]})
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            self.assertEqual(response.getheader("Content-Type"), "text/event-stream")
            self.assertTrue(self.backend.first_sent.wait(1))
            # read1 returns the first event while the backend is still blocked.
            first = response.read1(4096)
            self.assertIn(b'"content":"hi"', first)
            self.assertFalse(self.backend.release.is_set())
            self.backend.release.set()
            self.assertIn(b"[DONE]", response.read())
        finally:
            conn.close()

    def test_key_persists_and_unsafe_config_fails(self):
        path = Path(self.directory.name)
        self.assertEqual(mobile.load_config(path)["api_key"], self.config["api_key"])
        for field, value in (("api_key", "short"), ("origins", ["*"]), ("origins", ["https://host/path"]),
                             ("port", 80), ("port", 9380), ("backend", "gpu")):
            config = dict(self.config)
            config["upstream_port"] = 9380
            config[field] = value
            (path / "settings.json").write_text(json.dumps(config))
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                mobile.load_config(path)


if __name__ == "__main__":
    unittest.main()
