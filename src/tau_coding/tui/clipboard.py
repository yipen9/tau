"""Best-effort system clipboard reading for the interactive TUI."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import time
from collections.abc import Sequence

__all__ = ["read_system_clipboard"]

_CF_UNICODETEXT = 13
_CLIPBOARD_TIMEOUT_SECONDS = 1.0
_WIN32_OPEN_RETRIES = 3
_WIN32_OPEN_RETRY_DELAY_SECONDS = 0.01


def read_system_clipboard() -> str | None:
    """Read plain text from the OS clipboard when a backend is available.

    Returns ``""`` when the OS clipboard was queried and is empty or holds
    non-text data, and ``None`` when no clipboard backend is available or
    reading failed.
    """
    if sys.platform == "win32":
        text = _read_win32_clipboard()
        if text is not None:
            return _normalize_line_endings(text)
    elif sys.platform == "darwin":
        if shutil.which("pbpaste"):
            text = _run_clipboard_command(["pbpaste"])
            if text is not None:
                return _normalize_line_endings(text)
    else:
        for command in _posix_clipboard_commands():
            text = _run_clipboard_command(command)
            if text is not None:
                return _normalize_line_endings(text)

    fallback = _read_pyperclip_clipboard()
    if fallback is not None:
        return _normalize_line_endings(fallback)
    return None


def _normalize_line_endings(text: str) -> str:
    """Normalize CRLF/CR clipboard line endings to LF for TUI insertion."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _posix_clipboard_commands() -> list[list[str]]:
    """Return ordered clipboard read commands for Wayland, X11, and WSL."""
    commands: list[list[str]] = []
    if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-paste"):
        commands.append(["wl-paste", "--no-newline"])
    if os.environ.get("DISPLAY"):
        if shutil.which("xclip"):
            commands.append(["xclip", "-o", "-selection", "clipboard"])
        if shutil.which("xsel"):
            commands.append(["xsel", "--clipboard", "--output"])
    if _is_wsl() and shutil.which("powershell.exe"):
        commands.append(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
                "[Console]::Out.Write((Get-Clipboard -Raw))",
            ]
        )
    return commands


def _is_wsl() -> bool:
    """Return whether the process appears to be running under WSL."""
    if os.environ.get("WSL_DISTRO_NAME"):
        return True
    return "microsoft" in platform.release().lower()


def _run_clipboard_command(command: Sequence[str]) -> str | None:
    """Run one clipboard command and return stdout on success, else ``None``."""
    try:
        result = subprocess.run(
            list(command),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=_CLIPBOARD_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout


def _read_win32_clipboard() -> str | None:
    """Read UTF-16 text from the Windows clipboard using Win32 APIs."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    user32.IsClipboardFormatAvailable.restype = wintypes.BOOL
    user32.GetClipboardData.argtypes = [wintypes.UINT]
    user32.GetClipboardData.restype = wintypes.HANDLE

    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL

    opened = False
    for attempt in range(_WIN32_OPEN_RETRIES):
        if user32.OpenClipboard(None):
            opened = True
            break
        if attempt + 1 < _WIN32_OPEN_RETRIES:
            time.sleep(_WIN32_OPEN_RETRY_DELAY_SECONDS)
    if not opened:
        return None

    try:
        if not user32.IsClipboardFormatAvailable(_CF_UNICODETEXT):
            return ""
        ctypes.set_last_error(0)
        handle = user32.GetClipboardData(_CF_UNICODETEXT)
        if not handle:
            return None if ctypes.get_last_error() else ""
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            return None
        try:
            return ctypes.wstring_at(pointer)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def _read_pyperclip_clipboard() -> str | None:
    """Fall back to optional ``pyperclip`` when installed."""
    try:
        import pyperclip  # type: ignore[import-untyped]
    except ImportError:
        return None
    try:
        value = pyperclip.paste()
    except Exception:
        return None
    return value if isinstance(value, str) else None
