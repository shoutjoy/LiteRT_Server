"""Exercise the real LiteRT-LM HTTP server without downloading model weights."""
from pathlib import Path
import json
import socket
import sys
import tempfile
import time
import urllib.request
import urllib.error
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/windows"))
from litert_manager.core import Engine


def main():
    cli = ROOT / ".runtime-check/Scripts/litert-lm.exe"
    if not cli.exists():
        raise SystemExit("Create .runtime-check and install litert-lm==0.20.1 first")
    results = {}
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with tempfile.TemporaryDirectory() as folder, patch("litert_manager.core.executable", return_value=str(cli)):
        engine = Engine(folder)
        try:
            engine.start("127.0.0.1", port, ["http://localhost:8765", "http://127.0.0.1:8765"], "cpu", "runtime-test-key")
            deadline = time.monotonic() + 25
            while engine.state == "시작 중" and time.monotonic() < deadline:
                time.sleep(.1)
            results["ready"] = engine.state == "실행 중"
            results["authenticated_models"] = isinstance(engine.fetch_models()["data"], list)
            for label, headers in (("missing_key", {}), ("wrong_key", {"Authorization": "Bearer wrong"})):
                try:
                    opener.open(urllib.request.Request(f"http://127.0.0.1:{port}/v1/models", headers=headers), timeout=3)
                    results[label] = False
                except urllib.error.HTTPError as e:
                    results[label] = e.code == 401
                    e.close()
            for origin in ("http://localhost:8765", "http://127.0.0.1:8765", "http://untrusted.invalid"):
                req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/models", headers={"Origin": origin, "Authorization": "Bearer runtime-test-key"})
                with opener.open(req, timeout=3) as response:
                    allowed = response.headers.get("Access-Control-Allow-Origin")
                    results[origin] = allowed == origin if "8765" in origin else allowed is None
                    results["models_list"] = isinstance(json.load(response)["data"], list)
            req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", method="OPTIONS", headers={"Origin": "http://localhost:8765", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type,authorization"})
            with opener.open(req, timeout=3) as response:
                results["preflight"] = response.status in (200, 204) and response.headers.get("Access-Control-Allow-Origin") == "http://localhost:8765" and "authorization" in response.headers.get("Access-Control-Allow-Headers", "").lower()
        finally:
            proc = engine.server
            engine.shutdown()
            results["stopped"] = proc is not None and proc.poll() is not None
            logs = []
            while not engine.events.empty():
                logs.append(engine.events.get_nowait())
            (ROOT / "artifacts/runtime-log.json").write_text(json.dumps(logs, ensure_ascii=False, indent=2), encoding="utf-8")
    (ROOT / "artifacts/runtime-check.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(results)
    if not all(results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
