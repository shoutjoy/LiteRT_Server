from __future__ import annotations

import json
from collections import deque
import os
import subprocess
import platform
import queue
import secrets
from pathlib import Path
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox
import webbrowser

from .metrics import Monitor
from .instance import SingleInstance
from .core import data_dir
from .core import Engine, MODELS, HOME, DOCS, OFFICIAL_LINKS, executable, install_commands, validate, validate_api_key

BG, PANEL, TEXT, MUTED, ACCENT = "#0c1220", "#151f32", "#e7efff", "#9bacc8", "#63dfc0"


class App:
    def __init__(self, root):
        self.root = root
        self.engine = Engine()
        self.tray = None
        self.tray_thread = None
        self.actions = queue.Queue()
        self.quitting = False
        self.chat_host = None
        root.title("LiteRT-LM Studio")
        root.geometry("1120x840")
        root.minsize(940, 740)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.settings_path = self.engine.directory / "settings.json"
        defaults = dict(host="127.0.0.1", port="9379", backend="gpu", origins="http://127.0.0.1:8765\nhttp://localhost:8765", tray=False, capture_tokens=True, api_key="")
        try:
            defaults.update(json.loads(self.settings_path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        self.host = tk.StringVar(value=defaults["host"])
        self.port = tk.StringVar(value=defaults["port"])
        self.backend = tk.StringVar(value=defaults["backend"])
        self.api_key = tk.StringVar(value=defaults["api_key"])
        self.show_api_key = tk.BooleanVar(value=False)
        self.api_label = tk.StringVar()
        for var in (self.host, self.port):
            var.trace_add("write", lambda *_: self.update_api_label())
        self.update_api_label()
        self.keep_tray = tk.BooleanVar(value=defaults["tray"])
        self.capture_tokens = tk.BooleanVar(value=defaults["capture_tokens"])
        self.engine.capture_tokens = self.capture_tokens.get()
        self.state = tk.StringVar(value="●  중지됨")
        self.job_state = tk.StringVar(value="작업 대기")
        self.style()
        self.monitor = Monitor()
        self.metric_cards = {}
        self.layout(defaults["origins"])
        self.root.after(500, self.refresh_metrics)
        self.root.after(100, self.poll)
        self.engine.log("LiteRT-LM Studio에 오신 것을 환영합니다. 설치 → 모델 등록 → 서버 시작 순서로 진행하세요.")
        self.engine.log(f"환경: {platform.system()} {platform.machine()} | 설정: {self.engine.directory}")

    def style(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("TFrame", background=BG)
        s.configure("Card.TFrame", background=PANEL)
        s.configure("TLabel", background=BG, foreground=TEXT, font=("Segoe UI", 11))
        s.configure("Muted.TLabel", foreground=MUTED)
        s.configure("Title.TLabel", font=("Segoe UI", 27, "bold"))
        s.configure("TButton", background="#24324a", foreground=TEXT, borderwidth=0, padding=(16, 11), font=("Segoe UI", 10, "bold"))
        s.map("TButton", background=[("active", "#354967"), ("disabled", "#182235")])
        s.configure("Accent.TButton", background=ACCENT, foreground=BG)
        s.map("Accent.TButton", background=[("active", "#94efd9")])
        s.configure("TNotebook", background=BG, borderwidth=0)
        s.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(22, 12))
        s.map("TNotebook.Tab", background=[("selected", "#253653")], foreground=[("selected", TEXT)])
        s.configure("TEntry", fieldbackground=PANEL, foreground=TEXT, padding=8)
        s.configure("TCombobox", fieldbackground=PANEL, foreground=TEXT, padding=8)
        s.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", TEXT)])
        s.configure("TCheckbutton", background=BG, foreground=TEXT)

    def button(self, parent, label, command, accent=False):
        b = ttk.Button(parent, text=label, command=lambda: self.guard(command), style="Accent.TButton" if accent else "TButton")
        b.pack(side="left", padx=(0, 10), pady=6)
        return b

    def layout(self, origins):
        outer = ttk.Frame(self.root, padding=28)
        outer.pack(fill="both", expand=True)
        top = ttk.Frame(outer)
        top.pack(fill="x")
        ttk.Label(top, text="LiteRT-LM Studio", style="Title.TLabel").pack(side="left")
        ttk.Label(top, textvariable=self.state, foreground=ACCENT).pack(side="right")
        ttk.Button(top, text="AI JENA 열기  →", command=lambda: self.guard(self.open_chat)).pack(side="right", padx=16)
        ttk.Label(outer, text="LOCAL AI, BEAUTIFULLY CONNECTED     /     로컬 모델 서버 관리", style="Muted.TLabel").pack(anchor="w", pady=(8, 20))
        self.tray_checkbox = ttk.Checkbutton(
            outer, text="닫기(X)를 누르면 시스템 트레이로 보내기 (서버 계속 실행)",
            variable=self.keep_tray, command=lambda: self.guard(self.save_tray_preference))
        self.tray_checkbox.pack(anchor="w", pady=(0, 10))
        self.tabs = ttk.Notebook(outer)
        self.tabs.pack(fill="both", expand=True)
        server_tab, setup, guide, logs = (ttk.Frame(self.tabs, padding=20) for _ in range(4))
        for frame, name in ((server_tab, "서버 & 연결"), (setup, "설치 & 모델"), (guide, "사용 가이드"), (logs, "로그 파일")):
            self.tabs.add(frame, text=name)
        metrics_panel = ttk.Frame(server_tab, padding=(16, 0, 0), width=340)
        metrics_panel.pack(side="right", fill="y")
        metrics_panel.pack_propagate(False)
        ttk.Label(metrics_panel, text="하드웨어 사용량", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        ttk.Label(metrics_panel, text="시스템 전체 · 2초 간격 · 최근 2분", style="Muted.TLabel").pack(anchor="w", pady=(4, 8))
        metrics_canvas = tk.Canvas(metrics_panel, bg=BG, highlightthickness=0)
        metrics_scroll = ttk.Scrollbar(metrics_panel, orient="vertical", command=metrics_canvas.yview)
        metrics_scroll.pack(side="right", fill="y")
        metrics_canvas.configure(yscrollcommand=metrics_scroll.set)
        metrics_canvas.pack(fill="both", expand=True)
        self.metrics_body = ttk.Frame(metrics_canvas)
        metrics_window = metrics_canvas.create_window((0, 0), window=self.metrics_body, anchor="nw")
        metrics_canvas.bind("<Configure>", lambda e: metrics_canvas.itemconfigure(metrics_window, width=e.width))
        self.metrics_body.bind("<Configure>", lambda _: metrics_canvas.configure(scrollregion=metrics_canvas.bbox("all")))
        self.metrics_note = ttk.Label(self.metrics_body, text="장치 확인 중…", style="Muted.TLabel", wraplength=295)
        self.metrics_note.pack(anchor="w", pady=6)
        # Installation and its official links share a scrollable page.
        setup_page = setup
        setup_canvas = tk.Canvas(setup_page, bg=BG, highlightthickness=0)
        setup_scroll = ttk.Scrollbar(setup_page, orient="vertical", command=setup_canvas.yview)
        setup_scroll.pack(side="right", fill="y")
        setup_canvas.configure(yscrollcommand=setup_scroll.set)
        setup_canvas.pack(fill="both", expand=True)
        setup = ttk.Frame(setup_canvas)
        setup_window = setup_canvas.create_window((0, 0), window=setup, anchor="nw")
        setup_canvas.bind("<Configure>", lambda e: setup_canvas.itemconfigure(setup_window, width=e.width))
        setup.bind("<Configure>", lambda _: setup_canvas.configure(scrollregion=setup_canvas.bbox("all")))
        canvas = tk.Canvas(server_tab, bg=BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(server_tab, orient="vertical", command=canvas.yview)
        scrollbar.pack(side="right", fill="y")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        server = ttk.Frame(canvas)
        window = canvas.create_window((0, 0), window=server, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))
        server.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-int(e.delta / 120), "units"))
        server_header = ttk.Frame(server)
        server_header.pack(fill="x", pady=(0, 12))
        ttk.Label(server_header, text="서버 연결 설정", font=("Segoe UI", 16, "bold")).pack(side="left")
        ttk.Button(server_header, text="API 모델 목록 열기", command=lambda: self.guard(self.open_models)).pack(side="right")
        fields = ttk.Frame(server)
        fields.pack(fill="x")
        for column, (name, var, values) in enumerate((("호스트", self.host, ("127.0.0.1", "localhost", "0.0.0.0")), ("포트", self.port, None), ("모델 Backend", self.backend, ("gpu", "cpu")))):
            group = ttk.Frame(fields)
            group.grid(row=0, column=column, padx=(0, 16), sticky="ew")
            fields.columnconfigure(column, weight=1)
            ttk.Label(group, text=name, style="Muted.TLabel").pack(anchor="w", pady=4)
            widget = ttk.Combobox(group, textvariable=var, values=values, state="readonly", width=16 if column == 0 else 7) if values else ttk.Entry(group, textvariable=var, width=8)
            widget.pack(fill="x")
        ttk.Label(server, text="API 키 · 비워두면 인증 없이 사용", style="Muted.TLabel").pack(anchor="w", pady=(12, 4))
        key_row = ttk.Frame(server)
        key_row.pack(fill="x")
        self.key_entry = ttk.Entry(key_row, textvariable=self.api_key, show="*")
        self.key_entry.pack(side="left", fill="x", expand=True)
        ttk.Checkbutton(key_row, text="표시", variable=self.show_api_key, command=lambda: self.key_entry.configure(show="" if self.show_api_key.get() else "*")).pack(side="left", padx=6)
        self.button(key_row, "키 생성", lambda: self.api_key.set("sk-local-" + secrets.token_urlsafe(32)))
        self.button(key_row, "복사", self.copy_api_key)
        ttk.Label(server, text="클라이언트 API 키에 같은 값을 입력하세요. 로컬 설정 파일에 저장되며, 저장 후 서버 재시작 시 적용됩니다.", style="Muted.TLabel", wraplength=600).pack(anchor="w", pady=4)
        ttk.Label(server, text="허용 CORS Origin · 한 줄에 하나", style="Muted.TLabel").pack(anchor="w", pady=(16, 6))
        self.origins = tk.Text(server, height=3, bg=PANEL, fg=TEXT, insertbackground=ACCENT, relief="flat", padx=12, pady=8, font=("Consolas", 11))
        self.origins.insert("1.0", origins)
        self.origins.pack(fill="x")
        row = ttk.Frame(server)
        row.pack(fill="x", pady=10)
        self.button(row, "▶  서버 시작", self.start, True)
        self.button(row, "■  중지", lambda: self.background(self.engine.stop))
        self.button(row, "↻  재시작", self.restart)
        self.button(row, "설정 저장", self.save)
        ttk.Label(server, textvariable=self.api_label, style="Muted.TLabel", wraplength=600).pack(anchor="w", pady=6)
        links = ttk.Frame(server)
        links.pack(fill="x")
        self.button(links, "트레이로 숨기기", self.hide)
        self.button(links, "서버 중지 후 앱 종료", self.quit)
        ttk.Label(setup, text="01 / 런타임 설치", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(setup, text="Astral 공식 uv 설치 후 LiteRT-LM 0.20.1을 설치합니다. 진행 상황은 아래 콘솔에 표시됩니다.", style="Muted.TLabel", wraplength=850).pack(anchor="w", pady=8)
        row = ttk.Frame(setup)
        row.pack(fill="x")
        self.button(row, "uv + LiteRT-LM 설치 / 복구", self.install, True)
        self.button(row, "설치 확인", lambda: self.engine.run_job([[executable("litert-lm"), "--version"], [executable("litert-lm"), "serve", "--help"]]))
        ttk.Label(setup, text="02 / Gemma 4 모델 등록", font=("Segoe UI", 16, "bold")).pack(anchor="w", pady=(15, 5))
        row = ttk.Frame(setup)
        row.pack(fill="x")
        for size in MODELS:
            self.button(row, f"Gemma 4 {size} 설치", lambda size=size: self.import_model(size))
        row = ttk.Frame(setup)
        row.pack(fill="x")
        self.button(row, "등록된 모델 조회", lambda: self.engine.run_job([[executable("litert-lm"), "list"]]))
        self.button(row, "E2B 테스트 실행", self.test_model)
        self.button(row, "진행 작업 취소", lambda: self.background(self.engine.cancel))
        ttk.Label(setup, text="모델 파일은 수 GB입니다. 다운로드는 버튼을 누를 때 시작합니다. GPU 지원은 장치·드라이버에 따라 다릅니다.", style="Muted.TLabel", wraplength=850).pack(anchor="w", pady=8)
        official_panel = ttk.Frame(setup, padding=(0, 12, 0, 0))
        official_panel.pack(fill="x")
        ttk.Label(official_panel, text="공식 링크", font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 8))
        official = ttk.Frame(official_panel)
        official.pack(fill="x")
        for index, (label, url) in enumerate(OFFICIAL_LINKS):
            item = ttk.Frame(official)
            item.grid(row=index, column=0, sticky="ew", pady=(0, 12))
            ttk.Label(item, text=label, style="Muted.TLabel").pack(anchor="w")
            ttk.Label(item, text=url, wraplength=270, font=("Consolas", 9)).pack(anchor="w")
            ttk.Button(official, text="열기 ↗", command=lambda url=url: webbrowser.open(url), padding=(5, 4)).grid(row=index, column=1, sticky="e", padx=(6, 0), pady=(0, 12))
        box = tk.Text(guide, bg=PANEL, fg=TEXT, font=("Consolas", 11), wrap="word", relief="flat", padx=16, pady=16)
        scroll = ttk.Scrollbar(guide, command=box.yview)
        scroll.pack(side="right", fill="y")
        box.configure(yscrollcommand=scroll.set)
        box.pack(fill="both", expand=True)
        resource = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[3])) / "docs/GUIDE.md"
        box.insert("1.0", resource.read_text(encoding="utf-8") if resource.exists() else "가이드: " + DOCS)
        box.configure(state="disabled")
        log_controls = ttk.Frame(logs)
        log_controls.pack(fill="x")
        self.button(log_controls, "새로고침", self.refresh_log)
        self.button(log_controls, "로그 파일 열기", lambda: self.open_path(self.engine.log_path))
        self.button(log_controls, "로그 폴더 열기", lambda: self.open_path(self.engine.log_path.parent))
        ttk.Label(logs, text=str(self.engine.log_path), style="Muted.TLabel", wraplength=830).pack(anchor="w", pady=6)
        self.log_view = tk.Text(logs, bg=PANEL, fg=TEXT, font=("Consolas", 10), wrap="word", state="disabled", relief="flat")
        log_scroll = ttk.Scrollbar(logs, command=self.log_view.yview)
        log_scroll.pack(side="right", fill="y")
        self.log_view.configure(yscrollcommand=log_scroll.set)
        self.log_view.pack(fill="both", expand=True)
        self.tabs.bind("<<NotebookTabChanged>>", lambda _: self.refresh_log() if self.tabs.index("current") == 3 else None)
        console_header = ttk.Frame(outer)
        console_header.pack(fill="x", pady=(16, 6))
        ttk.Label(console_header, text="실행 콘솔", font=("Segoe UI", 11, "bold")).pack(side="left")
        ttk.Checkbutton(console_header, text="입력·출력 토큰/내용 기록", variable=self.capture_tokens, command=lambda: self.guard(self.save)).pack(side="left", padx=12)
        ttk.Button(console_header, text="로그 보기", command=lambda: (self.tabs.select(3), self.refresh_log()), padding=(8, 3)).pack(side="left")
        ttk.Label(console_header, textvariable=self.job_state, style="Muted.TLabel").pack(side="right")
        console_frame = ttk.Frame(outer)
        console_frame.pack(fill="x")
        self.console = tk.Text(console_frame, height=9, bg="#080d17", fg="#b7cfdf", insertbackground=TEXT, font=("Consolas", 10), relief="flat", padx=12, pady=10, state="disabled", wrap="word")
        console_scroll = ttk.Scrollbar(console_frame, command=self.console.yview)
        console_scroll.pack(side="right", fill="y")
        self.console.configure(yscrollcommand=console_scroll.set)
        self.console.pack(side="left", fill="x", expand=True)

    def refresh_metrics(self):
        if self.quitting:
            return
        values, error = self.monitor.snapshot()
        for key in list(self.metric_cards):
            if key not in values:
                self.metric_cards.pop(key)[0].destroy()
        for key, (value, detail) in values.items():
            if key not in self.metric_cards:
                frame = ttk.Frame(self.metrics_body)
                frame.pack(fill="x", before=self.metrics_note, pady=(0, 8))
                label = ttk.Label(frame, text=key, font=("Segoe UI", 10, "bold"), wraplength=292)
                label.pack(anchor="w")
                subtitle = ttk.Label(frame, style="Muted.TLabel", font=("Segoe UI", 9))
                subtitle.pack(anchor="w")
                graph = tk.Canvas(frame, height=38, bg=PANEL, highlightthickness=0)
                graph.pack(fill="x", pady=(4, 0))
                history = deque(maxlen=60)
                graph.bind("<Configure>", lambda _, g=graph, h=history: self.draw_metric(g, h))
                self.metric_cards[key] = (frame, label, subtitle, graph, history)
            _, label, subtitle, graph, history = self.metric_cards[key]
            label.configure(text=f"{key}   {value:.0f}%")
            subtitle.configure(text=detail)
            history.append(value)
            self.draw_metric(graph, history)
        self.metrics_note.configure(text=error or "GPU·NPU는 감지되고 사용량 측정이 가능한 장치만 표시됩니다.")
        self.root.after(2000, self.refresh_metrics)

    @staticmethod
    def draw_metric(graph, history):
        graph.delete("all")
        width, height = max(10, graph.winfo_width()), max(10, graph.winfo_height())
        for fraction in (0.25, 0.5, 0.75):
            y = 2 + (height - 4) * fraction
            graph.create_line(0, y, width, y, fill="#24324a")
        points = []
        for i, value in enumerate(history):
            points.extend((2 + (width - 4) * (60 - len(history) + i) / 59,
                           height - 2 - (height - 4) * max(0, min(100, value)) / 100))
        if len(points) >= 4:
            graph.create_polygon(points[0], height, *points, points[-2], height, fill="#193c40", outline="")
            graph.create_line(*points, fill=ACCENT, width=2)
        elif points:
            x, y = points
            graph.create_oval(x - 2, y - 2, x + 2, y + 2, fill=ACCENT, outline="")

    def open_path(self, path):
        if os.name == "nt":
            os.startfile(str(path))
        else:
            subprocess.Popen(["open" if platform.system() == "Darwin" else "xdg-open", str(path)])

    def refresh_log(self):
        if not hasattr(self, "log_view"):
            return
        try:
            with self.engine.log_path.open("rb") as file:
                file.seek(0, 2)
                file.seek(max(0, file.tell() - 262144))
                text = file.read().decode("utf-8", errors="replace")
        except OSError as e:
            text = str(e)
        self.log_view.configure(state="normal")
        self.log_view.delete("1.0", "end")
        self.log_view.insert("1.0", text)
        self.log_view.see("end")
        self.log_view.configure(state="disabled")

    def guard(self, command):
        try:
            return command()
        except Exception as e:
            messagebox.showerror("LiteRT-LM Studio", str(e), parent=self.root)

    def background(self, command):
        def worker():
            try:
                command()
            except Exception as e:
                self.engine.log(str(e))
        threading.Thread(target=worker, daemon=True).start()

    def settings(self):
        h, p, origins = validate(self.host.get(), self.port.get(), self.origins.get("1.0", "end").splitlines())
        return h, p, origins, self.backend.get(), validate_api_key(self.api_key.get())

    def update_api_label(self):
        host = "127.0.0.1" if self.host.get() == "0.0.0.0" else self.host.get()
        self.api_label.set(f"설정 API: http://{host}:{self.port.get()}/v1 · 저장 후 재시작 시 적용")

    def copy_api_key(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.api_key.get())

    def save(self):
        h, p, origins, backend, api_key = self.settings()
        self.engine.capture_tokens = self.capture_tokens.get()
        self.settings_path.write_text(json.dumps(dict(host=h, port=str(p), backend=backend, origins="\n".join(origins), tray=self.keep_tray.get(), capture_tokens=self.capture_tokens.get(), api_key=api_key), indent=2), encoding="utf-8")
        self.engine.log("설정 저장 완료. 실행 중인 서버에는 재시작 시 적용됩니다.")

    def save_tray_preference(self):
        try:
            settings = json.loads(self.settings_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            settings = {}
        settings["tray"] = self.keep_tray.get()
        self.settings_path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        if not self.keep_tray.get() and self.tray:
            self.tray.stop()
            self.tray = None
        self.engine.log("닫기 동작 저장: " + ("시스템 트레이로 이동" if self.keep_tray.get() else "서버 중지 후 앱 종료"))

    def start(self):
        self.engine.start_error = ""
        try:
            values = self.settings()
            self.save()
        except Exception as e:
            self.engine.start_error = str(e)
            self.engine.status("시작 실패")
            raise
        def work():
            try:
                self.engine.start(*values)
            except Exception as e:
                self.engine.start_error = str(e)
                self.engine.status("시작 실패")
                self.engine.log(str(e))
        self.background(work)

    def open_chat(self):
        resource = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[3]))
        if str(resource) not in sys.path:
            sys.path.insert(0, str(resource))
        from AI_JENA.host import ChatHost
        if self.chat_host is None:
            def local_config():
                return {"url": self.engine.api_url or "http://127.0.0.1:9379/v1",
                        "key": self.engine.api_key, "state": self.engine.state,
                        "error": self.engine.start_error, "shared": self.engine.attachment is not None}
            port_file = self.engine.directory / "chat-port.txt"
            try:
                previous_port = int(port_file.read_text().strip())
                if not 1024 <= previous_port <= 65535:
                    previous_port = 8766
            except (OSError, ValueError):
                previous_port = 8766
            for port in dict.fromkeys([previous_port, *range(8766, 8787)]):
                try:
                    self.chat_host = ChatHost(local_config, lambda: self.actions.put("chat_start"), resource / "AI_JENA/web", port=port)
                    break
                except OSError:
                    continue
            if self.chat_host is None:
                raise RuntimeError("AI JENA 포트 8766~8786이 사용 중입니다. 이전 관리자 인스턴스를 종료하세요.")
            port_file.write_text(str(self.chat_host.server_port), encoding="ascii")
            self.chat_host.start()
        width = min(500, max(380, self.root.winfo_screenwidth() // 3))
        height = min(self.root.winfo_screenheight() - 70, max(700, self.root.winfo_height()))
        x = self.root.winfo_screenwidth() - width
        y = max(0, min(self.root.winfo_y(), self.root.winfo_screenheight() - height - 40))
        # A dedicated browser app window preserves the original web UI.
        if os.name == "nt":
            candidates = [Path(os.environ.get(env, "C:/")) / suffix for env, suffix in (
                ("ProgramFiles(x86)", "Microsoft/Edge/Application/msedge.exe"),
                ("ProgramFiles", "Microsoft/Edge/Application/msedge.exe"),
                ("ProgramFiles", "Google/Chrome/Application/chrome.exe"))]
            browser = next((p for p in candidates if p.is_file()), None)
            if browser:
                self.root.minsize(700, 650)
                self.root.geometry(f"{max(700, x - 24)}x{height}+8+{y}")
                subprocess.Popen([str(browser), "--app=" + self.chat_host.url,
                                  "--user-data-dir=" + str(self.engine.directory / "jena-browser"),
                                  f"--window-position={x},{y}", f"--window-size={width},{height}",
                                  "--no-first-run", "--no-default-browser-check"],
                                 creationflags=subprocess.CREATE_NO_WINDOW)
                return
        webbrowser.open(self.chat_host.url)

    def restart(self):
        if self.engine.attachment is not None:
            raise RuntimeError("기존 서버에 연결한 상태입니다. 서버를 실행한 원래 관리자에서 재시작하거나 다른 포트로 시작하세요.")
        values = self.settings()
        self.save()
        def work():
            self.engine.stop()
            self.engine.start(*values)
        self.background(work)

    def install(self):
        if self.engine.server and self.engine.server.poll() is None:
            raise RuntimeError("런타임을 설치하려면 서버를 먼저 중지하세요.")
        self.engine.run_job(install_commands())

    def import_model(self, size):
        repo, filename = MODELS[size]
        self.engine.run_job([[executable("litert-lm"), "import", "--from-huggingface-repo=" + repo, filename]])

    def test_model(self):
        _, filename = MODELS["E2B"]
        self.engine.run_job([[executable("litert-lm"), "run", filename, "--backend=" + self.backend.get(), "--prompt=What is the capital of France?"]])

    def open_models(self):
        def work():
            try:
                payload = self.engine.fetch_models()
                self.engine.events.put(("models", payload))
            except Exception as e:
                self.engine.events.put(("api_error", str(e)))
        self.background(work)

    def show_models(self, payload):
        window = tk.Toplevel(self.root)
        window.title("API 모델 목록")
        window.geometry("640x420")
        ttk.Label(window, text=f"{self.engine.api_url}/models", padding=12).pack(anchor="w")
        box = tk.Text(window, wrap="word", bg=PANEL, fg=TEXT, padx=12, pady=12)
        box.pack(fill="both", expand=True)
        box.insert("1.0", json.dumps(payload, ensure_ascii=False, indent=2) if payload["data"] else "등록된 모델이 없습니다. '설치 & 모델' 탭에서 모델을 설치하세요.")
        box.configure(state="disabled")

    def poll(self):
        if self.quitting:
            return
        for _ in range(250):
            try:
                kind, value = self.engine.events.get_nowait()
            except queue.Empty:
                break
            if kind == "log":
                self.console.configure(state="normal")
                self.console.insert("end", value + "\n")
                if int(self.console.index("end-1c").split(".")[0]) > 1800:
                    self.console.delete("1.0", "300.0")
                self.console.see("end")
                self.console.configure(state="disabled")
            elif kind == "state":
                self.state.set("●  " + value)
            elif kind == "busy":
                self.job_state.set("작업 실행 중…" if value else "작업 대기")
            elif kind == "models":
                self.show_models(value)
            elif kind == "api_error":
                messagebox.showerror("API 모델 목록", value, parent=self.root)
        while not self.actions.empty():
            action = self.actions.get_nowait()
            if action == "show":
                self.show()
            elif action == "chat_start":
                if self.engine.state not in ("실행 중", "시작 중"):
                    self.guard(self.start)
            elif action == "quit":
                self.quit()
            elif action == "tray_failed":
                self.show()
                messagebox.showwarning("트레이", "시스템 트레이를 사용할 수 없어 창을 복원했습니다.")
        if not self.quitting:
            self.root.after(100, self.poll)

    def on_close(self):
        if self.keep_tray.get():
            self.hide()
        else:
            self.quit()

    def hide(self):
        if self.quitting or not self.keep_tray.get():
            return
        try:
            if self.tray is None:
                import pystray
                from PIL import Image, ImageDraw
                image = Image.new("RGB", (64, 64), BG)
                draw = ImageDraw.Draw(image)
                draw.rounded_rectangle((8, 8, 56, 56), radius=13, fill=ACCENT)
                draw.text((23, 23), "L", fill=BG)
                self.tray = pystray.Icon("LiteRTLMStudio", image, "LiteRT-LM Studio", pystray.Menu(
                    pystray.MenuItem("창 열기", lambda *_: self.actions.put("show"), default=True),
                    pystray.MenuItem("서버 중지", lambda *_: self.background(self.engine.stop)),
                    pystray.MenuItem("서버 중지 후 종료", lambda *_: self.actions.put("quit"))))
                def tray_ready(icon):
                    icon.visible = True
                    self.actions.put("tray_ready")
                def run_tray():
                    try:
                        self.tray.run(setup=tray_ready)
                    except Exception as e:
                        self.engine.log(f"트레이 오류: {e}")
                        self.actions.put("tray_failed")
                if platform.system() == "Darwin":
                    self.tray.run_detached(setup=tray_ready)
                else:
                    self.tray_thread = threading.Thread(target=run_tray, daemon=True)
                    self.tray_thread.start()
                self.root.after(300, self._hide_when_ready)
            else:
                if self.tray.visible:
                    self.root.withdraw()
                else:
                    raise RuntimeError("시스템 트레이가 준비되지 않았습니다.")
        except Exception as e:
            self.tray = None
            self.show()
            messagebox.showwarning("트레이", f"트레이를 사용할 수 없어 창을 유지합니다.\n{e}")

    def _hide_when_ready(self, retries=15):
        if self.quitting or not self.keep_tray.get():
            return
        if self.tray and self.tray.visible:
            self.root.withdraw()
        elif retries:
            self.root.after(200, lambda: self._hide_when_ready(retries - 1))
        else:
            self.show()
            messagebox.showwarning("트레이", "트레이가 준비되지 않아 창을 유지합니다. Linux는 AppIndicator 또는 트레이 확장이 필요할 수 있습니다.")

    def show(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def quit(self):
        if self.quitting:
            return
        self.quitting = True
        self.monitor.stop.set()
        self.root.withdraw()
        def finish():
            if self.chat_host:
                self.chat_host.close()
            self.engine.shutdown()
            if self.tray:
                self.tray.stop()
            self.actions.put("destroy")
        threading.Thread(target=finish, daemon=True).start()
        self._await_quit()

    def _await_quit(self):
        try:
            while True:
                if self.actions.get_nowait() == "destroy":
                    self.root.destroy()
                    return
        except queue.Empty:
            self.root.after(100, self._await_quit)


def main():
    instance = SingleInstance(data_dir())
    if not instance.acquire():
        return
    try:
        root = tk.Tk()
        app = App(root)
        def check_instance():
            if instance.poll() and not app.quitting:
                app.show()
            if not app.quitting:
                root.after(150, check_instance)
        root.after(150, check_instance)
        root.mainloop()
    finally:
        instance.close()
