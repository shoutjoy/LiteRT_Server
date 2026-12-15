"""Phone-hosted LiteRT-LM web console and authenticated OpenAI gateway (stdlib)."""
from __future__ import annotations

import argparse
from collections import deque
import hmac
import http.client
import ipaddress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import re
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("LITERT_MOBILE_DATA", str(Path.home() / ".litertlm-mobile")))
ROUTES = {"/v1/models": "GET", "/v1/chat/completions": "POST", "/v1/embeddings": "POST"}
MAX_BODY = 4 * 1024 * 1024
MDPRO_ORIGIN = "https://mdproviewer.vercel.app"
TAILNET = ipaddress.ip_network("100.64.0.0/10")
LAN_NETWORKS = tuple(ipaddress.ip_network(value) for value in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
DOWNLOAD_MODELS = {size: {"id": f"gemma4-{size}", "repo": f"litert-community/gemma-4-{size.upper()}-it-litert-lm",
                          "filename": f"gemma-4-{size.upper()}-it.litertlm"} for size in ("e2b", "e4b")}


def cli_executable():
    sibling = Path(sys.executable).with_name("litert-lm.exe" if os.name == "nt" else "litert-lm")
    executable = str(sibling) if sibling.is_file() else shutil.which("litert-lm")
    if not executable:
        raise ValueError("LiteRT-LM이 없습니다. Termux에서 bash mobile.sh setup을 실행하세요.")
    return executable


def terminate_process(proc):
    if proc is None or proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            proc.terminate()
        else:
            os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                proc.kill()
            else:
                os.killpg(proc.pid, signal.SIGKILL)
            proc.wait(timeout=3)
    except ProcessLookupError:
        pass


class DownloadBusy(ValueError):
    pass


def write_json(path, value):
    temporary = path.with_name(path.name + "." + secrets.token_hex(6) + ".tmp")
    try:
        with temporary.open("x", encoding="utf-8") as file:
            temporary.chmod(0o600)
            json.dump(value, file, ensure_ascii=False, indent=2)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def allowed_origins(config):
    # This origin is an app requirement, independent of saved or old settings.
    return list(dict.fromkeys([MDPRO_ORIGIN] + config.get("origins", [])))


def diagnose(config):
    """Probe the running gateway, using the saved key without printing it."""
    results = {"base_url": f"http://127.0.0.1:{config['port']}/v1", "origin": MDPRO_ORIGIN, "checks": {}}
    probes = [("models_preflight", "OPTIONS", "/v1/models"),
              ("chat_preflight", "OPTIONS", "/v1/chat/completions"),
              ("models", "GET", "/v1/models"), ("runtime", "GET", "/api/status")]
    for name, method, path in probes:
        connection = http.client.HTTPConnection("127.0.0.1", config["port"], timeout=8)
        headers = {"Origin": MDPRO_ORIGIN}
        if method == "OPTIONS":
            headers.update({"Access-Control-Request-Method": "GET" if name == "models_preflight" else "POST",
                            "Access-Control-Request-Headers": "authorization, content-type"})
        else:
            headers["Authorization"] = "Bearer " + config["api_key"]
        try:
            connection.request(method, path, headers=headers)
            response = connection.getresponse()
            entry = {"http_status": response.status,
                     "mdpro_cors": response.getheader("Access-Control-Allow-Origin") == MDPRO_ORIGIN}
            raw = response.read(MAX_BODY)
            if name in ("models", "runtime") and response.status == 200:
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise ValueError("Expected a JSON object")
                if name == "models":
                    if not isinstance(data.get("data"), list):
                        raise ValueError("Expected a model list")
                    entry["model_count"] = len(data.get("data", []))
                else:
                    entry["state"] = data.get("state")
                    entry["runtime_error"] = data.get("error")
            results["checks"][name] = entry
        except (OSError, ValueError, http.client.HTTPException) as error:
            # Exception messages can contain header values; report the type only.
            results["checks"][name] = {"error_type": type(error).__name__}
        finally:
            connection.close()
    results["cors_ok"] = all(entry.get("mdpro_cors") for entry in results["checks"].values())
    results["gateway_ok"] = all(200 <= entry.get("http_status", 0) < 300 for entry in results["checks"].values())
    results["runtime_ready"] = results["checks"]["runtime"].get("state") == "ready"
    results["browser_note"] = "모든 검사가 정상인데 MDpro만 실패하면 브라우저의 로컬 네트워크 권한과 MDpro에 저장한 API Key를 확인하세요."
    return results


def normalize_address(kind, value, port):
    if kind not in ("wifi", "tailscale", "public") or not isinstance(value, str):
        raise ValueError("지원 주소 종류: wifi, tailscale, public")
    value = value.strip()
    if not value:
        return ""
    if len(value) > 2048 or any(char.isspace() for char in value):
        raise ValueError("주소에 공백을 넣을 수 없습니다.")
    if "://" not in value:
        value = ("https://" if kind == "public" else "http://") + value
    parsed = urlsplit(value)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None
            or parsed.password is not None or parsed.query or parsed.fragment or parsed.path not in ("", "/", "/v1", "/v1/")):
        raise ValueError("IP 또는 서버 주소만 입력하세요. 예: 100.80.1.2, https://example.com")
    host = parsed.hostname.lower()
    selected_port = parsed.port
    try:
        address = ipaddress.IPv4Address(host)
    except ipaddress.AddressValueError:
        address = None
    if kind == "wifi" and not (address and any(address in network for network in LAN_NETWORKS)):
        raise ValueError("Wi-Fi/핫스팟의 사설 IPv4 주소를 입력하세요.")
    if kind == "tailscale" and not ((address and address in TAILNET) or re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.ts\.net", host)):
        raise ValueError("Tailscale 앱의 100.x.x.x 주소 또는 .ts.net 기기 이름을 입력하세요.")
    if kind == "public" and (parsed.scheme != "https" or not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", host)):
        raise ValueError("외부 접속은 유효한 HTTPS 호스트 주소를 입력하세요.")
    if selected_port is None and parsed.scheme == "http" and kind != "public":
        selected_port = port
    if selected_port is not None and not 1 <= selected_port <= 65535:
        raise ValueError("포트 범위: 1–65535")
    return f"{parsed.scheme}://{host}" + (f":{selected_port}" if selected_port is not None else "")


def discover_addresses():
    """Best effort, no packets sent. Android can deny interface enumeration."""
    candidates = set()
    try:
        candidates.update(row[4][0] for row in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET))
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 80))  # Select a route without sending data.
            candidates.add(probe.getsockname()[0])
    except OSError:
        pass
    command = shutil.which("ip")
    if command:
        try:
            result = subprocess.run([command, "-j", "-4", "address", "show"], capture_output=True, text=True, timeout=2)
            for interface in json.loads(result.stdout):
                candidates.update(row.get("local", "") for row in interface.get("addr_info", []))
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    found = []
    for candidate in sorted(candidates):
        try:
            address = ipaddress.IPv4Address(candidate)
        except ipaddress.AddressValueError:
            continue
        kind = "tailscale" if address in TAILNET else "wifi" if any(address in network for network in LAN_NETWORKS) else None
        if kind:
            found.append((kind, str(address)))
    return found


def connection_info(config, directory):
    path = directory / "connections.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not isinstance(saved, dict):
        raise ValueError("connections.json must be an object")
    values = {kind: normalize_address(kind, saved.get(kind, ""), config["port"]) for kind in ("wifi", "tailscale", "public")}
    entries = [{"kind": "local", "web_url": f"http://127.0.0.1:{config['port']}", "source": "local"}]
    if config["host"] == "0.0.0.0":
        entries += [{"kind": kind, "web_url": normalize_address(kind, host, config["port"]), "source": "detected"}
                    for kind, host in discover_addresses()]
    entries += [{"kind": kind, "web_url": value, "source": "saved"} for kind, value in values.items() if value]
    unique = {}
    for entry in entries:
        entry["api_url"] = entry["web_url"] + "/v1"
        unique[entry["web_url"]] = entry
    return {"mdpro_origin": MDPRO_ORIGIN, "mdpro_allowed": True, "origins": allowed_origins(config),
            "listen_host": config["host"], "port": config["port"], "saved": values, "addresses": list(unique.values())}


def save_addresses(config, directory, values):
    if not isinstance(values, dict) or any(kind not in ("wifi", "tailscale", "public") for kind in values):
        raise ValueError("주소 설정 형식을 확인하세요.")
    path = directory / "connections.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not isinstance(saved, dict):
        raise ValueError("connections.json must be an object")
    normalized = {kind: normalize_address(kind, value, config["port"]) for kind, value in values.items()}
    saved.update(normalized)
    write_json(path, saved)


def load_config(directory):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "settings.json"
    if not path.exists():
        config = {"host": "0.0.0.0", "port": 9381, "upstream_port": 9380,
                  "api_key": secrets.token_urlsafe(32), "origins": [MDPRO_ORIGIN], "backend": "cpu"}
        # Exclusive creation prevents concurrent launches from replacing the key.
        try:
            with path.open("x", encoding="utf-8") as file:
                json.dump(config, file, indent=2)
            path.chmod(0o600)
        except FileExistsError:
            pass
    config = json.loads(path.read_text(encoding="utf-8"))
    if config.get("host") not in ("0.0.0.0", "127.0.0.1"):
        raise ValueError("host must be 0.0.0.0 or 127.0.0.1")
    for key in ("port", "upstream_port"):
        if type(config.get(key)) is not int or not 1024 <= config[key] <= 65535:
            raise ValueError(f"{key} must be an integer between 1024 and 65535")
    if config["port"] == config["upstream_port"]:
        raise ValueError("Public and private ports must differ")
    if not isinstance(config.get("api_key"), str) or len(config["api_key"]) < 24 or not config["api_key"].isascii():
        raise ValueError("api_key must contain at least 24 ASCII characters")
    if config.get("backend") != "cpu":
        raise ValueError("The Ubuntu/PRoot mobile runtime currently supports CPU only")
    if not isinstance(config.get("origins"), list):
        raise ValueError("origins must be a list")
    for origin in config["origins"]:
        parsed = urlsplit(origin)
        if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.path or parsed.query or parsed.fragment or parsed.username:
            raise ValueError("origins must contain exact HTTP(S) origins without paths")
        parsed.port  # Reject invalid ports.
    if MDPRO_ORIGIN not in config["origins"]:
        config["origins"] = allowed_origins(config)
        write_json(path, config)
    return config


class Runtime:
    def __init__(self, config, directory, external=False):
        self.config, self.directory, self.external = config, directory, external
        self.lock = threading.RLock()
        self.proc = None
        self.error = None
        self.started = time.monotonic()
        self.slots = threading.BoundedSemaphore(2)
        self.registry = Path.home() / ".litert-lm/models"
        self.download_job = {"state": "idle", "id": None, "model": None, "error": None}
        self.download_lines = deque(maxlen=100)
        self.download_proc = None
        self.download_thread = None
        self.cancel_download = threading.Event()
        self.closing = False
        self.logger = logging.getLogger(f"mobile.{id(self)}")
        self.logger.setLevel(logging.INFO)
        handler = RotatingFileHandler(directory / "runtime.log", maxBytes=2_000_000, backupCount=2, encoding="utf-8")
        self.logger.addHandler(handler)

    def connection(self, timeout=600):
        return http.client.HTTPConnection("127.0.0.1", self.config["upstream_port"], timeout=timeout)

    def ready(self):
        conn = self.connection(timeout=1)
        try:
            conn.request("GET", "/v1/models")
            response = conn.getresponse()
            return response.status == 200 and isinstance(json.loads(response.read(MAX_BODY)).get("data"), list)
        except (OSError, ValueError, http.client.HTTPException):
            return False
        finally:
            conn.close()

    def start(self):
        with self.lock:
            if self.external:
                raise ValueError("External upstream mode: control the backend in its own terminal")
            if self.proc and self.proc.poll() is None:
                return
            executable = cli_executable()
            with socket.socket() as sock:
                if sock.connect_ex(("127.0.0.1", self.config["upstream_port"])) == 0:
                    raise ValueError("비공개 런타임 포트가 사용 중입니다. settings.json의 upstream_port를 변경하세요.")
            engine = self.directory / "engine.json"
            engine.write_text(json.dumps({"default": {"backend": "cpu", "cpu_thread_count": 4,
                                                       "max_num_tokens": 4096}}), encoding="utf-8")
            command = [executable, "serve", "--config", str(engine), "--host", "127.0.0.1",
                       "--port", str(self.config["upstream_port"])]
            self.proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                                         start_new_session=os.name != "nt")
            self.error = None
            threading.Thread(target=self._capture, args=(self.proc,), daemon=True).start()

    def _capture(self, proc):
        with proc.stdout:
            for line in proc.stdout:
                self.logger.info(line.rstrip())
        code = proc.wait()
        with self.lock:
            if self.proc is proc and code:
                self.error = f"LiteRT-LM 종료 코드 {code}. runtime.log를 확인하세요."

    def stop(self):
        with self.lock:
            proc = self.proc
            if not proc:
                return
            if proc.poll() is None:
                if os.name == "nt":
                    proc.terminate()
                else:
                    os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    if os.name == "nt":
                        proc.kill()
                    else:
                        os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait(timeout=3)
            self.proc = None

    def status(self):
        with self.lock:
            running = self.external or bool(self.proc and self.proc.poll() is None)
            ready = running and self.ready()
            return {"state": "ready" if ready else "starting" if running else "stopped",
                    "error": self.error, "external": self.external, "backend": "cpu",
                    "port": self.config["port"], "uptime": int(time.monotonic() - self.started)}

    def model_file(self, size):
        return self.registry / DOWNLOAD_MODELS[size]["id"] / "model.litertlm"

    def downloads(self):
        with self.lock:
            models = []
            for size, info in DOWNLOAD_MODELS.items():
                path = self.model_file(size)
                try:
                    length = path.stat().st_size if path.is_file() else 0
                except OSError:
                    length = 0
                models.append({"size": size, "id": info["id"], "installed": length > 0, "bytes": length})
            return {"models": models, "job": dict(self.download_job, logs=list(self.download_lines)),
                    "free_bytes": shutil.disk_usage(self.directory).free}

    def download_model(self, size, token=""):
        if not isinstance(size, str) or size not in DOWNLOAD_MODELS:
            raise ValueError("지원 모델: e2b, e4b")
        if not isinstance(token, str) or len(token) > 1024 or (token and not re.fullmatch(r"hf_[A-Za-z0-9]+", token)):
            raise ValueError("Hugging Face 토큰 형식을 확인하세요.")
        with self.lock:
            if self.closing:
                raise ValueError("서버 종료 중입니다.")
            if self.download_job["state"] in ("downloading", "cancelling") or (self.download_thread and self.download_thread.is_alive()):
                raise DownloadBusy("다른 모델 다운로드가 진행 중입니다.")
            self.download_lines.clear()
            self.cancel_download.clear()
            self.download_job = {"id": secrets.token_hex(8), "model": size, "state": "downloading", "error": None}
            path = self.model_file(size)
            if path.is_file() and path.stat().st_size > 0:
                self.download_job["state"] = "completed"
                self.download_lines.append("이미 등록된 모델입니다. 다시 다운로드하지 않습니다.")
                return self.downloads()
            self.download_thread = threading.Thread(target=self._download, args=(size, token), daemon=True)
            self.download_thread.start()
            return self.downloads()

    def _download(self, size, token):
        proc = None
        try:
            info = DOWNLOAD_MODELS[size]
            command = [cli_executable(), "import", "--from-huggingface-repo=" + info["repo"], info["filename"], info["id"]]
            env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", NO_COLOR="1")
            if token:
                env["HF_TOKEN"] = token  # Never pass it on the command line or save it.
            with self.lock:
                if self.cancel_download.is_set():
                    self.download_job["state"] = "cancelled"
                    return
                proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                                        env=env, start_new_session=os.name != "nt")
                self.download_proc = proc
            with proc.stdout:
                for line in proc.stdout:
                    line = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", line).strip()
                    for secret in (token, env.get("HF_TOKEN", ""), self.config["api_key"]):
                        if secret:
                            line = line.replace(secret, "[숨김]")
                    if line:
                        with self.lock:
                            self.download_lines.append(line[:1500])
            code = proc.wait()
            with self.lock:
                if self.cancel_download.is_set():
                    self.download_job["state"] = "cancelled"
                elif code == 0 and self.model_file(size).is_file() and self.model_file(size).stat().st_size > 0:
                    self.download_job["state"] = "completed"
                else:
                    self.download_job.update(state="failed", error=f"모델 등록 실패 (종료 코드 {code}). 아래 로그와 저장 공간·네트워크·모델 접근 권한을 확인하세요.")
        except (OSError, ValueError):
            with self.lock:
                self.download_job.update(state="cancelled" if self.cancel_download.is_set() else "failed",
                                         error=None if self.cancel_download.is_set() else "다운로드 실행에 실패했습니다. 런타임 설치와 저장 공간을 확인하세요.")
        finally:
            terminate_process(proc)
            with self.lock:
                self.download_proc = None

    def stop_download(self):
        with self.lock:
            if self.download_job["state"] not in ("downloading", "cancelling"):
                return self.downloads()
            self.cancel_download.set()
            self.download_job["state"] = "cancelling"
            proc = self.download_proc
        terminate_process(proc)
        return self.downloads()

    def close(self):
        with self.lock:
            self.closing = True
        self.stop_download()
        if self.download_thread:
            self.download_thread.join(timeout=10)
        self.stop()
        for handler in self.logger.handlers[:]:
            handler.close()
            self.logger.removeHandler(handler)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, runtime):
        self.runtime = runtime
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    # HTTP/1.0 deliberately closes each connection: also delimits SSE bodies.
    server_version = "LiteRTMobile/1"

    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def log_message(self, *_):
        pass  # Never log bearer keys, prompt bodies, or query strings.

    @property
    def runtime(self):
        return self.server.runtime

    def headers_out(self, status, content_type, length=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'")
        origin = self.headers.get("Origin")
        if origin and origin in allowed_origins(self.runtime.config):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.end_headers()

    def reply(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.headers_out(status, "application/json; charset=utf-8", len(body))
        self.wfile.write(body)

    def authorized(self):
        supplied = self.headers.get("Authorization", "")
        expected = "Bearer " + self.runtime.config["api_key"]
        if not hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8")):
            self.reply(401, {"error": {"message": "접속 키를 입력하세요.", "type": "authentication_error"}})
            return False
        return True

    def body(self):
        if self.headers.get("Transfer-Encoding"):
            raise ValueError("Chunked request bodies are unsupported")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ValueError("Invalid Content-Length") from None
        if length < 0 or length > MAX_BODY:
            raise ValueError("Request body limit is 4 MiB")
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise ValueError("Incomplete request body")
        return raw

    def do_OPTIONS(self):
        if self.path not in ROUTES:
            return self.reply(404, {"error": "Unknown endpoint"})
        if self.headers.get("Origin") not in allowed_origins(self.runtime.config):
            return self.reply(403, {"error": "Origin is not allowed"})
        requested = self.headers.get("Access-Control-Request-Headers", "Authorization, Content-Type")
        if any(not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name.strip()) for name in requested.split(",")):
            return self.reply(400, {"error": "Invalid CORS request headers"})
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", self.headers["Origin"])
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", requested)
        self.send_header("Access-Control-Max-Age", "600")
        self.end_headers()

    def do_GET(self):
        static = {"/": ("index.html", "text/html; charset=utf-8"),
                  "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                  "/style.css": ("style.css", "text/css; charset=utf-8"),
                  "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
                  "/icon.svg": ("icon.svg", "image/svg+xml")}
        if self.path in static:
            name, mime = static[self.path]
            body = (ROOT / "web" / name).read_bytes()
            self.headers_out(200, mime, len(body))
            return self.wfile.write(body)
        if not self.authorized():
            return
        if self.path == "/api/status":
            return self.reply(200, self.runtime.status())
        if self.path == "/api/downloads":
            return self.reply(200, self.runtime.downloads())
        if self.path == "/api/network":
            try:
                return self.reply(200, connection_info(self.runtime.config, self.runtime.directory))
            except (ValueError, OSError) as error:
                return self.reply(400, {"error": {"message": str(error)}})
        if ROUTES.get(self.path) == "GET":
            return self.proxy(None)
        self.reply(404, {"error": "Unknown endpoint"})

    def do_POST(self):
        if not self.authorized():
            return
        try:
            raw = self.body()
            if self.path == "/api/downloads":
                payload = json.loads(raw)
                if not isinstance(payload, dict):
                    raise ValueError("JSON object required")
                return self.reply(202, self.runtime.download_model(payload.get("model"), payload.get("hf_token", "")))
            if self.path == "/api/downloads/cancel":
                return self.reply(200, self.runtime.stop_download())
            if self.path == "/api/network":
                with self.runtime.lock:
                    save_addresses(self.runtime.config, self.runtime.directory, json.loads(raw))
                return self.reply(200, connection_info(self.runtime.config, self.runtime.directory))
            if self.path in ("/api/start", "/api/stop"):
                if self.path.endswith("start"):
                    self.runtime.start()
                elif self.runtime.external:
                    raise ValueError("External upstream cannot be stopped here")
                else:
                    self.runtime.stop()
                return self.reply(200, self.runtime.status())
            if ROUTES.get(self.path) != "POST":
                return self.reply(404, {"error": "Unknown endpoint"})
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise ValueError("JSON object required")
            if self.path == "/v1/chat/completions" and not isinstance(payload.get("messages"), list):
                raise ValueError("messages must be a list")
            self.proxy(raw)
        except DownloadBusy as error:
            self.reply(409, {"error": {"message": str(error)}})
        except (ValueError, OSError) as error:
            self.reply(400, {"error": {"message": str(error)}})

    def proxy(self, body):
        if not self.runtime.slots.acquire(blocking=False):
            return self.reply(429, {"error": {"message": "스마트폰이 처리 중입니다. 잠시 후 다시 시도하세요."}})
        conn = self.runtime.connection()
        sent = False
        try:
            conn.request(self.command, self.path, body=body,
                         headers={"Content-Type": "application/json", "Accept": self.headers.get("Accept", "application/json")})
            response = conn.getresponse()
            self.headers_out(response.status, response.getheader("Content-Type", "application/json"))
            sent = True
            while True:
                chunk = response.read1(16384)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
        except (OSError, http.client.HTTPException):
            if not sent:
                self.reply(502, {"error": {"message": "LiteRT-LM 응답이 없습니다. 서버 상태·모델 등록·runtime.log를 확인하세요."}})
        finally:
            conn.close()
            self.runtime.slots.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DATA)
    parser.add_argument("--show-key", action="store_true", help="Print the connection key locally, then exit")
    parser.add_argument("--external-upstream", action="store_true", help="Use a separately managed loopback LiteRT-LM server")
    parser.add_argument("--connections", action="store_true", help="Show connection addresses locally")
    parser.add_argument("--set-address", nargs=2, metavar=("KIND", "ADDRESS"), help="Save wifi, tailscale, or public URL")
    parser.add_argument("--print-port", action="store_true", help="Print the configured gateway port")
    parser.add_argument("--diagnose", action="store_true", help="Check live CORS, authentication, models and runtime; never prints the key")
    args = parser.parse_args()
    config = load_config(args.data_dir)
    if args.diagnose:
        report = diagnose(config)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        raise SystemExit(0 if report["cors_ok"] and report["gateway_ok"] and report["runtime_ready"] else 1)
    if args.show_key:
        print(config["api_key"])
        return
    if args.print_port:
        print(config["port"])
        return
    if args.set_address:
        save_addresses(config, args.data_dir, dict([args.set_address]))
    if args.connections or args.set_address:
        info = connection_info(config, args.data_dir)
        for entry in info["addresses"]:
            print(f"{entry['kind']}: {entry['web_url']} | AI Jena Base URL: {entry['api_url']}")
        print(f"AI Jena 자동 허용: {MDPRO_ORIGIN}")
        return
    runtime = Runtime(config, args.data_dir, args.external_upstream)
    server = None
    try:
        server = Server((config["host"], config["port"]), runtime)
        if not args.external_upstream:
            try:
                runtime.start()
            except (OSError, ValueError) as error:
                runtime.error = str(error)
        print(f"Web: http://127.0.0.1:{config['port']} | LAN: http://<phone-WiFi-IP>:{config['port']}", flush=True)
        print(f"CORS 자동 허용: {MDPRO_ORIGIN} | 진단: bash mobile.sh check", flush=True)
        print("접속 키: bash mobile.sh key | 종료: Ctrl+C", flush=True)
        def shutdown_signal(*_):
            raise KeyboardInterrupt
        signal.signal(signal.SIGTERM, shutdown_signal)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if server:
            server.server_close()
        runtime.close()


if __name__ == "__main__":
    main()
