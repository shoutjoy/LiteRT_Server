from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import http.client
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/windows"))
from litert_manager.traffic import TrafficServer
from litert_manager.core import Engine


class Upstream(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.received = json.loads(body)
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "http://localhost:8765")
        if self.server.received.get("stream"):
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            # Split a UTF-8 character across writes to exercise the stream observer.
            first = ('data: ' + json.dumps({"choices": [{"delta": {"content": "안녕"}}]}, ensure_ascii=False) + '\n\n').encode()
            self.wfile.write(first[:52])
            self.wfile.flush()
            time.sleep(.03)
            self.wfile.write(first[52:])
            self.wfile.write(b'data: {"usage":{"prompt_tokens":5,"completion_tokens":2,"total_tokens":7},"choices":[]}\n\ndata: [DONE]\n\n')
            self.wfile.flush()
        else:
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"message": {"content": "Paris"}}], "usage": {"prompt_tokens":5,"completion_tokens":2,"total_tokens":7}}).encode())


class TrafficTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.engine = Engine(self.temp.name)
        self.upstream = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
        self.gateway = TrafficServer(("127.0.0.1", 0), self.upstream.server_port, self.engine.log, lambda: self.engine.capture_tokens)
        for server in (self.upstream, self.gateway):
            threading.Thread(target=server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.gateway.close()
        self.upstream.shutdown()
        self.upstream.server_close()
        self.engine.shutdown()
        self.temp.cleanup()

    def request(self, stream=False):
        conn = http.client.HTTPConnection("127.0.0.1", self.gateway.server_port, timeout=5)
        data = {"model": "test", "messages": [{"role": "user", "content": "France?"}], "stream": stream}
        conn.request("POST", "/v1/chat/completions", json.dumps(data), {"Content-Type": "application/json", "Authorization": "Bearer secret-should-not-be-logged"})
        response = conn.getresponse()
        content = response.read()
        self.assertEqual(response.getheader("Access-Control-Allow-Origin"), "http://localhost:8765")
        conn.close()
        time.sleep(.05)
        return data, content

    def test_json_forwarding_content_and_usage_persisted(self):
        data, body = self.request()
        self.assertEqual(self.upstream.received, data)
        self.assertEqual(json.loads(body)["choices"][0]["message"]["content"], "Paris")
        log = self.engine.log_path.read_text(encoding="utf-8")
        for expected in ("France?", "Paris", '"prompt_tokens": 5', '"completion_tokens": 2'):
            self.assertIn(expected, log)
        self.assertNotIn("secret-should-not-be-logged", log)

    def test_sse_stream_and_usage_logged(self):
        _, body = self.request(True)
        self.assertIn(b"data: [DONE]", body)
        log = self.engine.log_path.read_text(encoding="utf-8")
        self.assertIn("안녕", log)
        self.assertIn('"total_tokens": 7', log)

    def test_content_capture_can_be_disabled(self):
        self.engine.capture_tokens = False
        _, body = self.request()
        self.assertIn(b"Paris", body)
        self.engine.log("operational log")
        self.assertNotIn("France?", self.engine.log_path.read_text(encoding="utf-8"))

    def test_api_key_blocks_get_and_post_before_forwarding(self):
        self.gateway.api_key = "sk-test-private"
        self.gateway.origins = ("http://localhost:8765",)
        for method in ("GET", "POST"):
            for key in (None, "Bearer wrong", "Bearer sk-test-private-extra"):
                conn = http.client.HTTPConnection("127.0.0.1", self.gateway.server_port, timeout=3)
                headers = {"Origin": "http://localhost:8765"}
                if key:
                    headers["Authorization"] = key
                conn.request(method, "/v1/models", headers=headers)
                response = conn.getresponse()
                self.assertEqual(response.status, 401)
                self.assertEqual(response.getheader("Access-Control-Allow-Origin"), "http://localhost:8765")
                self.assertEqual(json.loads(response.read())["error"]["code"], "invalid_api_key")
                conn.close()
        self.assertFalse(hasattr(self.upstream, "received"))
        self.assertNotIn("sk-test-private", self.engine.log_path.read_text(encoding="utf-8") if self.engine.log_path.exists() else "")

    def test_correct_key_preserves_json_and_streaming(self):
        self.gateway.api_key = "secret-should-not-be-logged"
        for stream in (False, True):
            self.request(stream)
        self.assertNotIn(self.gateway.api_key, self.engine.log_path.read_text(encoding="utf-8"))
