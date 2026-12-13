from __future__ import annotations

import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import platform
import queue
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
from urllib.parse import urlsplit

import psutil
from .traffic import TrafficServer

MODELS = {s: (f"litert-community/gemma-4-{s}-it-litert-lm", f"gemma-4-{s}-it.litertlm") for s in ("E2B", "E4B")}
HOME = "https://developers.google.com/edge/litert-lm"
DOCS = HOME + "/cli"
OFFICIAL_LINKS = (("홈페이지", HOME), ("설치", DOCS + "/installation"),
                  ("서버", DOCS + "/openai_server"), ("설정", DOCS + "/configuration"),
                  ("소스", "https://github.com/google-ai-edge/LiteRT-LM"), ("uv", "https://docs.astral.sh/uv/"))


def data_dir():
    base = Path(os.getenv("LOCALAPPDATA", str(Path.home() / "AppData/Local"))) if os.name == "nt" else Path.home() / ("Library/Application Support" if platform.system() == "Darwin" else ".config")
    p = base / "LiteRTLMStudio"
    p.mkdir(parents=True, exist_ok=True)
    return p


def executable(name):
    found = shutil.which(name)
    if found:
        return found
    for folder in (Path.home() / ".local/bin", Path.home() / ".cargo/bin"):
        p = folder / (name + (".exe" if os.name == "nt" else ""))
        if p.is_file():
            return str(p)
    raise FileNotFoundError(f"{name}가 없습니다. 설치 탭에서 먼저 설치하세요.")


def validate(host, port, origins):
    if host not in ("127.0.0.1", "localhost", "0.0.0.0"):
        raise ValueError("호스트는 127.0.0.1, localhost, 0.0.0.0 중 선택하세요.")
    port = int(port)
    if not 1 <= port <= 65535:
        raise ValueError("포트 범위: 1–65535")
    cleaned = []
    for origin in origins:
        origin = origin.strip()
        if not origin:
            continue
        u = urlsplit(origin)
        try:
            u.port
        except ValueError:
            raise ValueError(f"CORS 포트 오류: {origin}")
        if u.scheme not in ("http", "https") or not u.hostname or u.path or u.query or u.fragment or u.username or u.password:
            raise ValueError(f"CORS는 경로 없는 origin이어야 합니다: {origin}")
        if origin not in cleaned:
            cleaned.append(origin)
    return host, port, cleaned


def server_command(host, port, origins, backend, config_path):
    host, port, origins = validate(host, port, origins)
    if backend not in ("gpu", "cpu"):
        raise ValueError("지원 backend: cpu, gpu")
    Path(config_path).write_text(json.dumps({"default": {"backend": backend}}), encoding="utf-8")
    cmd = [executable("litert-lm"), "serve", "--config", str(config_path), "--host", host, "--port", str(port)]
    for origin in origins:
        cmd += ["--cors-origin", origin]
    return cmd


def validate_api_key(value):
    if value and (len(value) > 512 or any(ord(c) < 33 or ord(c) > 126 for c in value)):
        raise ValueError("API 키는 공백 없는 영문·숫자·기호로 512자 이내로 입력하세요.")
    return value


def kill_tree(proc):
    if proc is None or proc.poll() is not None:
        return
    try:
        parent = psutil.Process(proc.pid)
        children = parent.children(recursive=True)
        for p in children:
            try:
                p.terminate()
            except psutil.NoSuchProcess:
                pass
        parent.terminate()
        _, alive = psutil.wait_procs(children + [parent], timeout=4)
        for p in alive:
            try:
                p.kill()
            except psutil.NoSuchProcess:
                pass
        proc.wait(timeout=3)
    except (psutil.NoSuchProcess, subprocess.TimeoutExpired):
        pass


class Engine:
    def __init__(self, directory=None):
        self.directory = Path(directory) if directory else data_dir()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.log_path = self.directory / "logs/studio.log"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.logger = logging.Logger(f"studio.{id(self)}", level=logging.INFO)
        self.handler = RotatingFileHandler(self.log_path, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8", delay=True)
        self.handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        self.logger.addHandler(self.handler)
        self.capture_tokens = True
        self.gateway = None
        self.events = queue.Queue()
        self.server = None
        self.job = None
        self.job_thread = None
        self.state = "중지됨"
        self.lock = threading.Lock()
        self.closing = False
        self.cancel_job = threading.Event()
        self.api_url = None
        self.api_key = ""
        self.start_error = ""
        self.attachment = None

    def log(self, line):
        self.logger.info(line)
        self.events.put(("log", line))

    def status(self, value):
        self.state = value
        self.events.put(("state", value))
        self.log("서버 상태: " + value)

    def spawn(self, cmd):
        self.log("$ " + subprocess.list2cmdline(cmd))
        env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", NO_COLOR="1")
        return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                encoding="utf-8", errors="replace", bufsize=1, env=env,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                                start_new_session=os.name != "nt")

    def stream(self, proc):
        try:
            for line in proc.stdout:
                self.log(line.rstrip())
        finally:
            proc.stdout.close()
        return proc.wait()

    def start(self, host, port, origins, backend, api_key=""):
        with self.lock:
            if self.closing or self.state in ("시작 중", "실행 중", "중지 중"):
                return
            validate(host, port, origins)
            validate_api_key(api_key)
            self.start_error = ""
            probe_host = "127.0.0.1" if host == "0.0.0.0" else host
            with socket.socket() as s:
                if s.connect_ex((probe_host, int(port))) == 0:
                    url = f"http://{probe_host}:{port}/v1"
                    try:
                        payload = self._read_models(url, api_key, timeout=1.5)
                        models = payload['data']
                        if not models or not all(isinstance(m, dict) and m.get('owned_by') == 'litert-lm' for m in models):
                            raise ValueError('LiteRT-LM 서버인지 확인할 수 없습니다.')
                    except Exception as e:
                        self.start_error = f"포트 {port}가 이미 사용 중입니다. 기존 서버의 API 키를 확인하거나 다른 포트를 사용하세요. ({e})"
                        self.status("시작 실패")
                        raise RuntimeError(self.start_error) from e
                    self.api_url, self.api_key = url, api_key
                    self.attachment = marker = object()
                    self.status("실행 중")
                    self.log(f"이미 실행 중인 LiteRT-LM 서버에 연결했습니다: {url}. 중지는 이 관리자의 연결만 해제합니다.")
                    threading.Thread(target=self._monitor_attached, args=(marker, url, api_key), daemon=True).start()
                    return
            self.status("시작 중")
            try:
                # Reserve the public port before launching the private CLI endpoint.
                with socket.socket() as private:
                    private.bind(("127.0.0.1", 0))
                    upstream_port = private.getsockname()[1]
                self.gateway = TrafficServer((host, int(port)), upstream_port, self.log, lambda: self.capture_tokens, api_key, origins)
                cmd = server_command("127.0.0.1", upstream_port, origins, backend, self.directory / "engine.json")
                proc = self.spawn(cmd)
                self.server = proc
                threading.Thread(target=self.gateway.serve_forever, daemon=True).start()
                self.api_url = f"http://{probe_host}:{port}/v1"
                self.api_key = api_key
                self.log(f"API http://{host}:{port}/v1 | 요청·출력·usage 기록 {'켜짐' if self.capture_tokens else '꺼짐'}")
            except Exception as e:
                if self.gateway:
                    self.gateway.server_close()
                    self.gateway = None
                self.status("시작 실패")
                self.start_error = str(e)
                raise
        threading.Thread(target=self._monitor, args=(proc, "127.0.0.1", upstream_port), daemon=True).start()

    def fetch_models(self):
        if self.state != "실행 중" or not self.api_url:
            raise RuntimeError("서버가 실행 중이 아닙니다. '서버 시작'을 누르고 '실행 중' 표시를 확인한 뒤 다시 조회하세요. 시작에 실패하면 실행 콘솔을 확인하세요.")
        try:
            return self._read_models(self.api_url, self.api_key)
        except Exception as e:
            raise RuntimeError(f"모델 목록 조회 실패: {e}\n서버 상태와 실행 콘솔을 확인하세요.") from e

    @staticmethod
    def _read_models(url, api_key, timeout=5):
        headers = {"Authorization": "Bearer " + api_key} if api_key else {}
        request = urllib.request.Request(url + "/models", headers=headers)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(request, timeout=timeout) as response:
            payload = json.load(response)
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise ValueError("모델 목록 응답 형식이 올바르지 않습니다.")
        return payload

    def _monitor_attached(self, marker, url, api_key):
        failures = 0
        while self.attachment is marker and not self.closing:
            time.sleep(2)
            if self.attachment is not marker or self.closing:
                return
            try:
                self._read_models(url, api_key, timeout=2)
                failures = 0
            except Exception:
                failures += 1
                if failures >= 2:
                    with self.lock:
                        if self.attachment is marker:
                            self.attachment = None
                            self.api_url = None
                            self.start_error = "연결한 기존 LiteRT-LM 서버가 종료되었거나 응답하지 않습니다. 다시 시작 · 연결을 누르세요."
                            self.status("연결 끊김")
                    return

    def _monitor(self, proc, host, port):
        threading.Thread(target=self.stream, args=(proc,), daemon=True).start()
        deadline = time.monotonic() + 90
        ready = False
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        while proc.poll() is None:
            if self.server is not proc or self.state == "중지 중":
                return
            if not ready:
                try:
                    with opener.open(f"http://{host}:{port}/v1/models", timeout=1) as response:
                        payload = json.load(response)
                        if response.status == 200 and isinstance(payload.get("data"), list):
                            ready = True
                            self.status("실행 중")
                except Exception:
                    pass
                if not ready and time.monotonic() > deadline:
                    self.start_error = "서버 준비 시간 초과. 관리자 실행 콘솔을 확인하세요."
                    self.log(self.start_error)
                    kill_tree(proc)
                    break
            time.sleep(0.4)
        with self.lock:
            if self.server is proc and self.state != "중지 중":
                if self.gateway:
                    self.gateway.close()
                    self.gateway = None
                self.status("오류" if proc.returncode else "중지됨")
                if not ready and not self.start_error:
                    self.start_error = f"LiteRT-LM 서버가 준비되기 전에 종료되었습니다 (코드 {proc.poll()}). 관리자 실행 콘솔을 확인하세요."
                self.log(f"서버 종료 코드: {proc.poll()}")

    def stop(self):
        with self.lock:
            if self.attachment is not None:
                self.attachment = None
                self.api_url = None
                self.status("중지됨")
                self.log("기존 LiteRT-LM 서버 연결을 해제했습니다. 해당 서버는 원래 관리자에서 계속 실행됩니다.")
                return
            self.status("중지 중")
            kill_tree(self.server)
            if self.gateway:
                self.gateway.close()
                self.gateway = None
            self.server = None
            self.status("중지됨")

    def run_job(self, commands):
        with self.lock:
            if self.closing or self.job is not None:
                raise RuntimeError("다른 작업이 실행 중입니다.")
            self.job = True
            self.cancel_job.clear()
        def worker():
            self.events.put(("busy", True))
            try:
                for command in commands:
                    if self.cancel_job.is_set():
                        break
                    cmd = command() if callable(command) else command
                    with self.lock:
                        if self.cancel_job.is_set():
                            break
                        proc = self.spawn(cmd)
                        self.job = proc
                    code = self.stream(proc)
                    if code:
                        raise RuntimeError(f"작업 종료 코드: {code}")
                self.log("작업 취소됨" if self.cancel_job.is_set() else "작업 완료")
            except Exception as e:
                self.log(str(e))
            finally:
                with self.lock:
                    self.job = None
                self.events.put(("busy", False))
        self.job_thread = threading.Thread(target=worker, daemon=True)
        self.job_thread.start()

    def cancel(self):
        self.cancel_job.set()
        with self.lock:
            if isinstance(self.job, subprocess.Popen):
                kill_tree(self.job)

    def shutdown(self):
        self.closing = True
        self.cancel()
        if self.job_thread and self.job_thread is not threading.current_thread():
            self.job_thread.join(timeout=8)
        self.stop()
        self.logger.removeHandler(self.handler)
        self.handler.close()


def install_commands():
    commands = []
    try:
        executable("uv")
    except FileNotFoundError:
        if os.name == "nt":
            commands.append(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "irm https://astral.sh/uv/install.ps1 | iex"])
        else:
            commands.append(["/bin/sh", "-c", "curl -LsSf https://astral.sh/uv/install.sh | sh"])
    commands.append(lambda: [executable("uv"), "tool", "install", "--upgrade", "litert-lm==0.20.1"])
    return commands
