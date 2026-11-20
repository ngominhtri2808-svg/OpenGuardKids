"""Theo dõi ứng dụng đang mở; không đọc tiêu đề cửa sổ, phím gõ hay tài liệu."""
from datetime import datetime, timezone
import ctypes
from ctypes import wintypes
import os
import time
import uuid

import psutil


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def idle_seconds() -> float:
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return 0.0
    elapsed_ms = (ctypes.windll.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF
    return elapsed_ms / 1000.0


def foreground_app_name() -> str | None:
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    if not hwnd:
        return None
    process_id = wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
    if not process_id.value or process_id.value == os.getpid():
        return None
    try:
        name = psutil.Process(process_id.value).name()
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        return None
    return name[:255] if name else None


class ForegroundSampler:
    def __init__(self, store, sample_seconds: int = 5, idle_limit_seconds: int = 300):
        self.store = store
        self.sample_seconds = sample_seconds
        self.idle_limit_seconds = idle_limit_seconds
        self.current_name: str | None = None
        self.current_started_at: datetime | None = None
        self.current_duration = 0
        self._last_sample = time.monotonic()
        self.usage_today_sec = 0
        self._today = datetime.now().date()

    def sample_once(self):
        now_mono = time.monotonic()
        elapsed = max(0, min(int(now_mono - self._last_sample), self.sample_seconds + 2))
        self._last_sample = now_mono
        if datetime.now().date() != self._today:
            self._today = datetime.now().date()
            self.usage_today_sec = 0
        app_name = foreground_app_name() if idle_seconds() <= self.idle_limit_seconds else None
        if app_name != self.current_name:
            self._finish_current()
            if app_name:
                self.current_name = app_name
                self.current_started_at = datetime.now(timezone.utc)
                self.store.add_event({
                    "event_id": str(uuid.uuid4()),
                    "ts": self.current_started_at.isoformat(),
                    "type": "app_start",
                    "subject": app_name,
                })
        elif app_name:
            self.current_duration += elapsed
            self.usage_today_sec += elapsed

    def _finish_current(self):
        if self.current_name and self.current_started_at:
            stopped_at = datetime.now(timezone.utc)
            self.store.add_event({
                "event_id": str(uuid.uuid4()),
                "ts": stopped_at.isoformat(),
                "type": "app_stop",
                "subject": self.current_name,
                "duration_sec": self.current_duration,
            })
        self.current_name = None
        self.current_started_at = None
        self.current_duration = 0

    def stop(self):
        self._finish_current()
