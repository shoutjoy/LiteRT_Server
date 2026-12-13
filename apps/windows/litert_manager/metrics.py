"""System-wide telemetry. Missing counters are unavailable, never fabricated zeroes."""
from __future__ import annotations

import ctypes as ct
from ctypes import wintypes as wt
import os
import re
import shutil
import subprocess
import threading
from collections import defaultdict

import psutil


def engine_usage(samples):
    """Sum processes on each physical engine, then select its busiest engine."""
    engines = defaultdict(float)
    for name, value in samples:
        match = re.search(r"luid_0x([0-9a-f]+)_0x([0-9a-f]+).*?phys_(\d+)_eng_(\d+)", name, re.I)
        if match:
            high, low, physical, engine = match.groups()
            engines[(int(high, 16) << 32 | int(low, 16), physical, engine)] += max(0, value)
    result = {}
    for (luid, _, _), value in engines.items():
        result[luid] = min(100.0, max(result.get(luid, 0), value))
    return result


class WindowsCounters:
    def __init__(self):
        import winreg

        self.adapters = {}
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\DirectX") as key:
            for i in range(winreg.QueryInfoKey(key)[0]):
                try:
                    with winreg.OpenKey(key, winreg.EnumKey(key, i)) as adapter:
                        luid = winreg.QueryValueEx(adapter, "AdapterLuid")[0]
                        name = winreg.QueryValueEx(adapter, "Description")[0]
                        vendor = winreg.QueryValueEx(adapter, "VendorId")[0]
                        self.adapters[luid] = (name, vendor)
                except OSError:
                    continue
        self.dll = ct.WinDLL("pdh")
        self.query = wt.HANDLE()
        self.dll.PdhOpenQueryW.argtypes = [wt.LPCWSTR, ct.c_size_t, ct.POINTER(wt.HANDLE)]
        self.dll.PdhAddEnglishCounterW.argtypes = [wt.HANDLE, wt.LPCWSTR, ct.c_size_t, ct.POINTER(wt.HANDLE)]
        self.dll.PdhCollectQueryData.argtypes = [wt.HANDLE]
        self.dll.PdhCloseQuery.argtypes = [wt.HANDLE]
        self.dll.PdhGetFormattedCounterArrayW.argtypes = [wt.HANDLE, wt.DWORD, ct.POINTER(wt.DWORD), ct.POINTER(wt.DWORD), ct.c_void_p]
        if self.dll.PdhOpenQueryW(None, 0, ct.byref(self.query)):
            raise OSError("Performance query unavailable")
        self.counters = {}
        for kind in ("GPU", "NPU", "Compute"):
            handle = wt.HANDLE()
            if not self.dll.PdhAddEnglishCounterW(self.query, f"\\{kind} Engine(*)\\Utilization Percentage", 0, ct.byref(handle)):
                self.counters[kind] = handle
        self.dll.PdhCollectQueryData(self.query)

    def read(self):
        class Value(ct.Structure):
            _fields_ = [("status", wt.DWORD), ("value", ct.c_double)]

        class Item(ct.Structure):
            _fields_ = [("name", wt.LPWSTR), ("formatted", Value)]

        self.dll.PdhCollectQueryData(self.query)
        readings = {}
        for kind, counter in self.counters.items():
            size, count = wt.DWORD(), wt.DWORD()
            self.dll.PdhGetFormattedCounterArrayW(counter, 0x200, ct.byref(size), ct.byref(count), None)
            if not size.value:
                continue
            buffer = ct.create_string_buffer(size.value)
            if self.dll.PdhGetFormattedCounterArrayW(counter, 0x200, ct.byref(size), ct.byref(count), buffer):
                continue
            items = ct.cast(buffer, ct.POINTER(Item))
            usage = engine_usage((items[i].name, items[i].formatted.value) for i in range(count.value) if items[i].formatted.status in (0, 1))
            for luid, value in usage.items():
                name, vendor = self.adapters.get(luid, (f"장치 {luid:x}", 0))
                if vendor == 0x1414:  # Windows software rasterizer is not hardware.
                    continue
                neural = kind == "NPU" or bool(re.search(r"NPU|Neural|AI Boost|IPU|Hexagon", name, re.I))
                if kind == "Compute" and not neural:
                    continue
                label = "NPU" if neural else "GPU (CUDA)" if vendor == 0x10DE else "GPU (내장)" if vendor == 0x8086 or "radeon graphics" in name.lower() else "GPU"
                readings[f"{label} · {name}"] = (value, "장치 전체 · 가장 바쁜 엔진")
        return readings

    def close(self):
        self.dll.PdhCloseQuery(self.query)


class Monitor:
    def __init__(self):
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.latest = {}
        self.error = "장치 확인 중…"
        threading.Thread(target=self.run, daemon=True).start()

    def snapshot(self):
        with self.lock:
            return dict(self.latest), self.error

    def run(self):
        counters = None
        smi = shutil.which("nvidia-smi")
        try:
            if os.name == "nt":
                try:
                    counters = WindowsCounters()
                except (OSError, AttributeError):
                    pass
            psutil.cpu_percent()
            while not self.stop.wait(2):
                memory = psutil.virtual_memory()
                values = {
                    "CPU": (psutil.cpu_percent(), f"{psutil.cpu_count()} 논리 프로세서"),
                    "RAM": (memory.percent, f"{(memory.total - memory.available) / 2**30:.1f} / {memory.total / 2**30:.1f} GB"),
                }
                errors = []
                if counters:
                    try:
                        values.update(counters.read())
                    except (OSError, ValueError):
                        errors.append("장치 카운터 읽기 실패")
                if smi and not any(key.startswith("GPU (CUDA)") for key in values):
                    try:
                        output = subprocess.run([smi, "--query-gpu=name,utilization.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3, creationflags=0x08000000 if os.name == "nt" else 0)
                        for index, line in enumerate(output.stdout.splitlines()):
                            name, usage, used, total = [part.strip() for part in line.split(",")]
                            values[f"GPU (CUDA) · {name} #{index + 1}"] = (float(usage), f"VRAM {used} / {total} MB")
                    except (OSError, ValueError, subprocess.TimeoutExpired):
                        errors.append("NVIDIA 사용량 읽기 실패")
                with self.lock:
                    self.latest = values
                    self.error = " · ".join(errors)
        finally:
            if counters:
                counters.close()
