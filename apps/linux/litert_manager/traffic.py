"""Local forwarding endpoint with transparent SSE and token/usage observation."""
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import socket
import hmac
import threading
import uuid

HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer", "transfer-encoding", "upgrade"}


class Observer:
    def __init__(self, log, enabled, request_id):
        self.log, self.enabled, self.request_id = log, enabled, request_id
        self.pending = b""

    def emit(self, label, value):
        if self.enabled():
            text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
            self.log(f"[{self.request_id}] {label}: {text[:16000]}")

    def payload(self, data):
        if not isinstance(data, dict):
            return
        if data.get("usage"):
            self.emit("토큰 사용량 (서버 usage)", data["usage"])
        for choice in data.get("choices", []):
            part = choice.get("delta") or choice.get("message") or {}
            for key in ("content", "reasoning_content", "tool_calls"):
                if part.get(key):
                    self.emit("출력 " + key, part[key])
        if data.get("error"):
            self.emit("API 오류", data["error"])

    def feed(self, chunk):
        self.pending += chunk
        while b"\n" in self.pending:
            line, self.pending = self.pending.split(b"\n", 1)
            if line.startswith(b"data:"):
                try:
                    self.payload(json.loads(line[5:].strip()))
                except (ValueError, UnicodeDecodeError):
                    pass
        # A malformed stream must not grow the observation buffer indefinitely.
        if len(self.pending) > 262144:
            self.pending = b""


class TrafficServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def server_bind(self):
        if os.name == "nt":
            # SO_REUSEADDR on Windows can allow two listeners on one port.
            self.allow_reuse_address = False
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def __init__(self, address, upstream_port, log, enabled, api_key="", origins=()):
        self.upstream_port, self.log, self.enabled = upstream_port, log, enabled
        self.api_key, self.origins = api_key, tuple(origins)
        self.connections = set()
        self.connection_lock = threading.Lock()
        super().__init__(address, Forwarder)

    def close(self):
        self.shutdown()
        with self.connection_lock:
            for connection in self.connections:
                connection.close()
        self.server_close()


class Forwarder(BaseHTTPRequestHandler):
    # HTTP/1.0 closes responses without a length; SSE remains incremental.
    protocol_version = "HTTP/1.0"

    def log_message(self, *_):
        pass

    def forward(self):
        # Preflight has no credentials; only registered origins receive CORS headers.
        if self.server.api_key and self.command != "OPTIONS":
            supplied = self.headers.get("Authorization", "")
            if not hmac.compare_digest(supplied.encode(), ("Bearer " + self.server.api_key).encode()):
                body = json.dumps({"error": {"message": "Invalid or missing API key", "type": "authentication_error", "code": "invalid_api_key"}}).encode()
                self.send_response(401)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("WWW-Authenticate", "Bearer")
                origin = self.headers.get("Origin")
                if origin in self.server.origins:
                    self.send_header("Access-Control-Allow-Origin", origin)
                    self.send_header("Vary", "Origin")
                self.end_headers()
                self.wfile.write(body)
                return
        upstream = http.client.HTTPConnection("127.0.0.1", self.server.upstream_port, timeout=600)
        request_id = uuid.uuid4().hex[:8]
        observer = Observer(self.server.log, self.server.enabled, request_id)
        sent = False
        with self.server.connection_lock:
            self.server.connections.add(upstream)
        try:
            if self.headers.get("Transfer-Encoding"):
                self.send_error(501, "Use Content-Length for request bodies")
                return
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= 32 * 1024 * 1024:
                self.send_error(413)
                return
            body = self.rfile.read(length) if length else None
            if self.command == "POST":
                observer.emit("요청", f"{self.command} {self.path}")
                try:
                    data = json.loads(body)
                    # Headers (including API keys) are never recorded.
                    for key in ("model", "messages", "input", "max_tokens", "max_completion_tokens", "stream"):
                        if key in data:
                            observer.emit("입력 " + key, data[key])
                except (ValueError, TypeError):
                    pass
            excluded = HOP | {v.strip().lower() for v in self.headers.get("Connection", "").split(",")}
            headers = {k: v for k, v in self.headers.items() if k.lower() not in excluded | {"host"}}
            headers["Host"] = f"127.0.0.1:{self.server.upstream_port}"
            upstream.request(self.command, self.path, body=body, headers=headers)
            response = upstream.getresponse()
            self.send_response(response.status, response.reason)
            excluded = HOP | {v.strip().lower() for v in response.getheader("Connection", "").split(",")}
            for key, value in response.getheaders():
                if key.lower() not in excluded | {"server", "date"}:
                    self.send_header(key, value)
            self.end_headers()
            sent = True
            sse = "text/event-stream" in response.getheader("Content-Type", "")
            collected = bytearray()
            while True:
                chunk = response.read1(4096)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
                if self.command == "POST":
                    if sse:
                        observer.feed(chunk)
                    elif len(collected) < 1024 * 1024:
                        collected.extend(chunk)
            if self.command == "POST":
                if not sse:
                    try:
                        observer.payload(json.loads(collected))
                    except (ValueError, UnicodeDecodeError):
                        pass
                observer.emit("요청 완료", f"HTTP {response.status}")
        except (BrokenPipeError, ConnectionResetError):
            observer.emit("연결 종료", "클라이언트 연결이 종료되었습니다.")
        except Exception as e:
            self.server.log(f"[{request_id}] 전달 오류: {e}")
            if not sent:
                self.send_error(502, "LiteRT-LM upstream unavailable")
        finally:
            upstream.close()
            with self.server.connection_lock:
                self.server.connections.discard(upstream)

    do_GET = forward
    do_POST = forward
    do_OPTIONS = forward
