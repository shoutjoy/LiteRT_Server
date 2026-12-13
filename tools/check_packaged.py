"""Verify EXE -> BAT -> packaged GUI on Windows, then clean up owned processes."""
from pathlib import Path
import ctypes
from ctypes import wintypes
import json
import os
import subprocess
import sys
import time
import tempfile

import psutil

ROOT = Path(__file__).resolve().parents[1]


def main():
    info = json.loads((ROOT / "dist/windows/build-info.json").read_text(encoding="utf-8"))
    exe = ROOT / "dist/windows" / info.get("executable", "LiteRTLMStudio.exe")
    launcher = ROOT / "dist/windows/LiteRTLM-Launcher.exe"
    baseline = {p.pid for p in psutil.process_iter()}
    launched = []
    result = {}
    profile = tempfile.TemporaryDirectory()
    env = dict(os.environ, LOCALAPPDATA=profile.name)
    try:
        process = subprocess.Popen([str(launcher)], cwd=str(launcher.parent), env=env)
        result["launcher_exit"] = process.wait(timeout=15) == 0
        deadline = time.monotonic() + 20
        hwnd = None
        while time.monotonic() < deadline:
            launched = []
            for p in psutil.process_iter(["pid", "exe"]):
                if p.pid not in baseline and p.info["exe"] and Path(p.info["exe"]).resolve() == exe.resolve():
                    launched.append(p)
            pids = {p.pid for p in launched}
            found = []
            callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            def callback(window, _):
                pid = wintypes.DWORD()
                ctypes.windll.user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
                title = ctypes.create_unicode_buffer(512)
                ctypes.windll.user32.GetWindowTextW(window, title, 512)
                if pid.value in pids and title.value == "LiteRT-LM Studio":
                    found.append(window)
                return True
            ctypes.windll.user32.EnumWindows(callback_type(callback), 0)
            if found:
                hwnd = found[0]
                break
            time.sleep(.2)
        result["packaged_gui_visible"] = bool(hwnd and ctypes.windll.user32.IsWindowVisible(hwnd))
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 6)  # minimize existing window
            second = subprocess.Popen([str(exe)], cwd=str(exe.parent), env=env)
            result["duplicate_exits"] = second.wait(timeout=20) == 0
            time.sleep(.5)
            result["existing_window_restored"] = not bool(ctypes.windll.user32.IsIconic(hwnd))
            ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)
            _, alive = psutil.wait_procs(launched, timeout=15)
            result["unchecked_close_exits"] = not alive
    finally:
        for p in reversed(launched):
            try:
                p.terminate()
            except psutil.NoSuchProcess:
                pass
        psutil.wait_procs(launched, timeout=5)
        profile.cleanup()
    (ROOT / "artifacts/packaged-check.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(result)
    if not result or not all(result.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
