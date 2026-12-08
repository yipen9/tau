"""Best-effort system clipboard reading and writing for the interactive TUI."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import time
from collections.abc import Sequence
from typing import Any

__all__ = ["read_system_clipboard", "write_system_clipboard"]

_CF_UNICODETEXT = 13
_GMEM_MOVEABLE = 0x0002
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


def write_system_clipboard(text: str) -> bool:
    """Write plain text to the OS clipboard when a backend is available.

    Returns ``True`` when an OS backend (or ``pyperclip``) accepted the text,
    and ``False`` when no clipboard backend is available or writing failed.
    """
    if sys.platform == "win32":
        if _write_win32_clipboard(text):
            return True
    elif sys.platform == "darwin":
        if shutil.which("pbcopy") and _run_clipboard_write_command(["pbcopy"], text):
            return True
    else:
        for command in _posix_clipboard_write_commands():
            if _run_clipboard_write_command(command, text):
                return True

    return _write_pyperclip_clipboard(text)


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


def _posix_clipboard_write_commands() -> list[list[str]]:
    """Return ordered clipboard write commands for Wayland, X11, and WSL."""
    commands: list[list[str]] = []
    if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-copy"):
        commands.append(["wl-copy"])
    if os.environ.get("DISPLAY"):
        if shutil.which("xclip"):
            commands.append(["xclip", "-i", "-selection", "clipboard"])
        if shutil.which("xsel"):
            commands.append(["xsel", "--clipboard", "--input"])
    if _is_wsl() and shutil.which("powershell.exe"):
        commands.append(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "[Console]::InputEncoding = [System.Text.Encoding]::UTF8; "
                "Set-Clipboard -Value ([Console]::In.ReadToEnd())",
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


def _run_clipboard_write_command(command: Sequence[str], text: str) -> bool:
    """Run one clipboard write command and return whether it succeeded."""
    try:
        result = subprocess.run(
            list(command),
            input=text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=_CLIPBOARD_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def _open_win32_clipboard(user32: Any) -> bool:
    """Open the Win32 clipboard with brief retries for transient locks."""
    for attempt in range(_WIN32_OPEN_RETRIES):
        if user32.OpenClipboard(None):
            return True
        if attempt + 1 < _WIN32_OPEN_RETRIES:
            time.sleep(_WIN32_OPEN_RETRY_DELAY_SECONDS)
    return False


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

    if not _open_win32_clipboard(user32):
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


def _write_win32_clipboard(text: str) -> bool:
    """Write UTF-16 text to the Windows clipboard using Win32 APIs."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.argtypes = []
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE

    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL

    if not _open_win32_clipboard(user32):
        return False

    try:
        if not user32.EmptyClipboard():
            return False
        encoded = text.encode("utf-16-le") + b"\x00\x00"
        handle = kernel32.GlobalAlloc(_GMEM_MOVEABLE, len(encoded))
        if not handle:
            return False
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            kernel32.GlobalFree(handle)
            return False
        try:
            ctypes.memmove(pointer, encoded, len(encoded))
        finally:
            kernel32.GlobalUnlock(handle)
        if not user32.SetClipboardData(_CF_UNICODETEXT, handle):
            kernel32.GlobalFree(handle)
            return False
        return True
    finally:
        user32.CloseClipboard()


def _import_pyperclip() -> Any | None:
    """Import optional ``pyperclip`` when installed."""
    try:
        import pyperclip  # type: ignore[import-untyped]
    except ImportError:
        return None
    return pyperclip


def _read_pyperclip_clipboard() -> str | None:
    """Fall back to optional ``pyperclip`` when installed."""
    pyperclip = _import_pyperclip()
    if pyperclip is None:
        return None
    try:
        value = pyperclip.paste()
    except Exception:
        return None
    return value if isinstance(value, str) else None


def _write_pyperclip_clipboard(text: str) -> bool:
    """Fall back to optional ``pyperclip`` when writing clipboard text."""
    pyperclip = _import_pyperclip()
    if pyperclip is None:
        return False
    try:
        pyperclip.copy(text)
    except Exception:
        return False
    return True
