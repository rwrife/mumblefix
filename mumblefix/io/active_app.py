"""Best-effort identification of the foreground or active audio application."""

import ctypes
import json
import logging
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

from mumblefix.config import AppConfig


logger = logging.getLogger(__name__)


def detect_active_apps(platform: str | None = None, runner: Callable = subprocess.run) -> list[str]:
    platform = platform or sys.platform
    if platform.startswith("win"):
        return _windows_foreground_app()
    if platform.startswith("linux"):
        return _linux_audio_apps(runner)
    return []


def _windows_foreground_app() -> list[str]:
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    window = user32.GetForegroundWindow()
    if not window:
        return []
    process_id = wintypes.DWORD()
    if not user32.GetWindowThreadProcessId(window, ctypes.byref(process_id)):
        return []
    handle = kernel32.OpenProcess(0x1000, False, process_id.value)
    if not handle:
        raise RuntimeError(f"cannot inspect foreground process {process_id.value}")
    try:
        image_path = ctypes.create_unicode_buffer(32768)
        length = wintypes.DWORD(len(image_path))
        if not kernel32.QueryFullProcessImageNameW(handle, 0, image_path, ctypes.byref(length)):
            raise RuntimeError(f"cannot read foreground process {process_id.value}")
        return [Path(image_path.value).name]
    finally:
        kernel32.CloseHandle(handle)


def _linux_audio_apps(runner: Callable = subprocess.run) -> list[str]:
    pactl = shutil.which("pactl")
    if pactl is None:
        raise RuntimeError("pactl is unavailable; app profiles need PulseAudio/PipeWire tools")
    try:
        result = runner(
            [pactl, "--format=json", "list", "sink-inputs"],
            capture_output=True,
            text=True,
            timeout=1,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError(f"could not inspect active audio applications: {error}") from error
    if result.returncode:
        raise RuntimeError(f"pactl could not list active audio streams: {result.stderr.strip()}")
    try:
        streams = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError("pactl returned invalid stream data") from error

    apps: list[str] = []
    for stream in streams:
        properties = stream.get("properties", {}) if isinstance(stream, dict) else {}
        for key in ("application.process.binary", "application.name"):
            value = properties.get(key)
            if isinstance(value, str) and value and value not in apps:
                apps.append(value)
    return apps


class LiveProfileResolver:
    def __init__(self, config: AppConfig, detector: Callable[[], list[str]] = detect_active_apps) -> None:
        self.config = config
        self.detector = detector
        self.next_refresh = 0.0
        self.current: tuple[str, float] | None = None
        self.disabled = False
        self.has_night_profile = any(
            profile.preset == "night" for profile in (config.profiles or {}).values()
        )

    def __call__(self) -> tuple[str, float] | None:
        if self.disabled:
            return None
        now = time.monotonic()
        if now >= self.next_refresh:
            self.next_refresh = now + 1.0
            try:
                self.current = self.config.profile_for(self.detector())
            except RuntimeError as error:
                logger.warning("App profile detection failed; using the default profile: %s", error)
                self.current = None
                self.disabled = True
        return self.current
