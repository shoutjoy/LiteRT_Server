from pathlib import Path
import json
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/windows"))
sys.path.insert(0, str(ROOT / "tools"))
from litert_manager.core import Engine, validate, server_command, validate_api_key
from bridge import sync


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class CoreTests(unittest.TestCase):
    def test_origins_and_invalid_settings(self):
        self.assertEqual(validate("127.0.0.1", "9379", ["http://localhost:8765", "http://localhost:8765", ""])[2], ["http://localhost:8765"])
        for origin in ("*", "https://host/", "file:///x", "https://user:pass@host", "http://localhost:99999"):
            with self.assertRaises(ValueError):
                validate("127.0.0.1", 9379, [origin])
        with self.assertRaises(ValueError):
            validate("127.0.0.1", 0, [])

    def test_cli_backend_config_and_multiple_origins(self):
        with tempfile.TemporaryDirectory() as folder, patch("litert_manager.core.executable", return_value="litert-lm"):
            path = Path(folder) / "config.json"
            command = server_command("127.0.0.1", 9379, ["http://localhost:8765", "http://127.0.0.1:8765"], "gpu", path)
            self.assertEqual(command.count("--cors-origin"), 2)
            self.assertEqual(json.loads(path.read_text())["default"]["backend"], "gpu")
            self.assertIn("--config", command)

    def test_server_readiness_duplicate_start_stop_and_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            engine = Engine(folder)
            port = free_port()
            cmd = [sys.executable, str(ROOT / "tests/fake_server.py"), str(port)]
            try:
                with patch("litert_manager.core.server_command", side_effect=lambda h, p, *args: [sys.executable, str(ROOT / "tests/fake_server.py"), str(p)]):
                    engine.start("127.0.0.1", port, [], "cpu")
                    deadline = time.monotonic() + 10
                    while engine.state == "시작 중" and time.monotonic() < deadline:
                        time.sleep(.05)
                    self.assertEqual(engine.state, "실행 중")
                    first = engine.server
                    engine.start("127.0.0.1", port, [], "cpu")
                    self.assertIs(engine.server, first)
                    engine.stop()
                    self.assertIsNotNone(first.poll())
                    engine.start("127.0.0.1", port, [], "cpu")
                    self.assertNotEqual(engine.server.pid, first.pid)
            finally:
                engine.shutdown()

    def test_occupied_port_rejected(self):
        with tempfile.TemporaryDirectory() as folder, socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            engine = Engine(folder)
            try:
                with patch("litert_manager.core.server_command", return_value=["fake"]):
                    with self.assertRaisesRegex(RuntimeError, "이미 사용"):
                        engine.start("127.0.0.1", listener.getsockname()[1], [], "cpu")
            finally:
                engine.shutdown()

    def test_existing_litert_server_reused_and_survives_detach(self):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass
            def do_GET(self):
                if self.headers.get('Authorization') != 'Bearer shared-key':
                    self.send_response(401)
                    self.end_headers()
                    return
                raw = json.dumps({'data':[{'id':'E2B','owned_by':self.server.owner}]}).encode()
                self.send_response(200)
                self.send_header('Content-Length',str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
        server = ThreadingHTTPServer(('127.0.0.1',0),Handler)
        server.owner = 'litert-lm'
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as folder:
                engine = Engine(folder)
                try:
                    with patch.object(engine,'spawn') as spawn:
                        engine.start('127.0.0.1',server.server_port,[],'cpu','shared-key')
                        spawn.assert_not_called()
                    self.assertEqual(engine.state,'실행 중')
                    self.assertIsNotNone(engine.attachment)
                    self.assertEqual(engine.fetch_models()['data'][0]['id'],'E2B')
                    engine.stop()
                    self.assertIsNone(engine.attachment)
                    self.assertEqual(engine._read_models(f'http://127.0.0.1:{server.server_port}/v1','shared-key')['data'][0]['id'],'E2B')
                    with self.assertRaisesRegex(RuntimeError,'API 키'):
                        engine.start('127.0.0.1',server.server_port,[],'cpu','wrong-key')
                    self.assertEqual(engine.state,'시작 실패')
                    self.assertTrue(engine.start_error)
                    server.owner = 'another-server'
                    with self.assertRaisesRegex(RuntimeError,'확인할 수 없습니다'):
                        engine.start('127.0.0.1',server.server_port,[],'cpu','shared-key')
                finally:
                    engine.shutdown()
        finally:
            server.shutdown()
            server.server_close()

    def test_failed_install_stops_following_commands(self):
        with tempfile.TemporaryDirectory() as folder:
            engine = Engine(folder)
            marker = Path(folder) / "should-not-exist"
            engine.run_job([[sys.executable, "-c", "raise SystemExit(7)"], [sys.executable, "-c", f"open({str(marker)!r},'w').close()"]])
            deadline = time.monotonic() + 8
            while engine.job is not None and time.monotonic() < deadline:
                time.sleep(.05)
            self.assertIsNone(engine.job)
            self.assertFalse(marker.exists())
            engine.shutdown()

    def test_cancel_terminates_running_job(self):
        with tempfile.TemporaryDirectory() as folder:
            engine = Engine(folder)
            engine.run_job([[sys.executable, "-c", "import time; time.sleep(60)"]])
            deadline = time.monotonic() + 8
            while not isinstance(engine.job, subprocess.Popen) and time.monotonic() < deadline:
                time.sleep(.05)
            proc = engine.job
            engine.cancel()
            self.assertIsNotNone(proc.poll())
            engine.shutdown()

    def test_platform_mirrors(self):
        self.assertEqual(sync(check=True), [])

    def test_models_use_active_key_and_endpoint(self):
        with tempfile.TemporaryDirectory() as folder:
            engine = Engine(folder)
            try:
                with self.assertRaisesRegex(RuntimeError, "서버 시작"):
                    engine.fetch_models()
                with patch("litert_manager.core.server_command", side_effect=lambda h, p, *args: [sys.executable, str(ROOT / "tests/fake_server.py"), str(p)]):
                    engine.start("127.0.0.1", free_port(), [], "cpu", "sk-active-key")
                    deadline = time.monotonic() + 10
                    while engine.state == "시작 중" and time.monotonic() < deadline:
                        time.sleep(.05)
                    self.assertEqual(engine.fetch_models(), {"data": []})
                    engine.api_key = "wrong-key"
                    with self.assertRaisesRegex(RuntimeError, "401"):
                        engine.fetch_models()
                    engine.stop()
                    with self.assertRaisesRegex(RuntimeError, "서버 시작"):
                        engine.fetch_models()
            finally:
                engine.shutdown()

    def test_api_key_validation(self):
        for key in ("", "sk-local-key_123"):
            self.assertEqual(validate_api_key(key), key)
        for key in ("a b", "a\nb", "한글", "x" * 513):
            with self.assertRaises(ValueError):
                validate_api_key(key)


if __name__ == "__main__":
    unittest.main()
