"""Check mobile gateway against an installed real CLI, without model weights."""
import argparse
import importlib.util
import json
from pathlib import Path
import socket
import tempfile
import threading
import time
import http.client
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("mobile_server", ROOT / "mobile/server.py")
mobile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mobile)


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", type=Path, default=ROOT / ".runtime-check/Scripts/litert-lm.exe")
    args = parser.parse_args()
    if not args.cli.is_file():
        raise SystemExit("Provide --cli /path/to/installed/litert-lm")
    results = {}
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        config = mobile.load_config(directory)
        config.update(host="127.0.0.1", port=free_port(), upstream_port=free_port())
        runtime = mobile.Runtime(config, directory)
        server = mobile.Server(("127.0.0.1", config["port"]), runtime)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        running = None
        def request(path, method="GET"):
            connection = http.client.HTTPConnection("127.0.0.1", config["port"], timeout=15)
            try:
                connection.request(method, path, headers={"Authorization": "Bearer " + config["api_key"]})
                response = connection.getresponse()
                return response.status, json.loads(response.read())
            finally:
                connection.close()
        def wait_ready():
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if runtime.ready():
                    return True
                if runtime.proc.poll() is not None:
                    return False
                time.sleep(.15)
            return False
        try:
            with patch.object(mobile.shutil, "which", return_value=str(args.cli.resolve())):
                runtime.start()
                first = runtime.proc
                results["real_cli_ready"] = wait_ready()
                status, models = request("/v1/models")
                results["authenticated_models"] = status == 200 and isinstance(models.get("data"), list)
                results["web_status_ready"] = request("/api/status")[1]["state"] == "ready"
                results["web_stop"] = request("/api/stop", "POST")[1]["state"] == "stopped" and first.poll() is not None
                results["web_start"] = request("/api/start", "POST")[0] == 200 and wait_ready()
                results["new_process"] = runtime.proc.pid != first.pid
                running = runtime.proc
        finally:
            runtime.close()
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)
        results["shutdown_stopped_backend"] = running is not None and running.poll() is not None
    output = ROOT / "artifacts/mobile-runtime-check.json"
    output.write_text(json.dumps({"checks": results, "scope": "Windows real LiteRT-LM CLI; no model inference or Android validation"}, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
    if not all(results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
