"""Tests for system clipboard reading/writing and TUI right-click copy/paste."""

from __future__ import annotations

import builtins
import ctypes
import subprocess
import sys
from types import SimpleNamespace
from typing import Any

import pytest
from textual import events
from textual.screen import ModalScreen
from textual.selection import SELECT_ALL, Selection
from textual.widgets import Collapsible, Input, TextArea
from textual.widgets._collapsible import CollapsibleTitle

from tau_agent import UserMessage
from tau_coding.tui import clipboard as clipboard_module
from tau_coding.tui.app import (
    COPY_NOTIFICATION_TIMEOUT_SECONDS,
    PASTE_DISPLAY_THRESHOLD,
    RIGHT_CLICK_PASTE_DEBOUNCE_SECONDS,
    RIGHT_CLICK_TERMINAL_PASTE_DEDUPE_SECONDS,
    ExtensionConfirmScreen,
    ExtensionInputScreen,
    PromptInput,
    TauTuiApp,
)
from tau_coding.tui.config import TAU_DARK_THEME
from tau_coding.tui.widgets import TranscriptMessageWidget, TranscriptView
from test_tui_app import FakeSession


def _block_pyperclip(monkeypatch: pytest.MonkeyPatch) -> None:
    real_import = builtins.__import__

    def fake_import(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "pyperclip":
            raise ImportError("no pyperclip")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)


class TestReadSystemClipboard:
    def test_macos_pbpaste_normalizes_line_endings(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls: list[list[str]] = []

        monkeypatch.setattr(sys, "platform", "darwin")
        monkeypatch.setattr(
            clipboard_module.shutil,
            "which",
            lambda name: "/usr/bin/pbpaste" if name == "pbpaste" else None,
        )

        def fake_run(cmd: list[str], **kwargs: Any) -> SimpleNamespace:
            calls.append(cmd)
            return SimpleNamespace(returncode=0, stdout="one\r\ntwo\rthree\n")

        monkeypatch.setattr(clipboard_module.subprocess, "run", fake_run)

        assert clipboard_module.read_system_clipboard() == "one\ntwo\nthree\n"
        assert calls == [["pbpaste"]]

    def test_wayland_uses_wl_paste(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls: list[list[str]] = []

        monkeypatch.setattr(sys, "platform", "linux")
        monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
        monkeypatch.delenv("DISPLAY", raising=False)
        monkeypatch.setattr(
            clipboard_module.shutil,
            "which",
            lambda name: "/usr/bin/wl-paste" if name == "wl-paste" else None,
        )

        def fake_run(cmd: list[str], **kwargs: Any) -> SimpleNamespace:
            calls.append(cmd)
            return SimpleNamespace(returncode=0, stdout="wayland text")

        monkeypatch.setattr(clipboard_module.subprocess, "run", fake_run)

        assert clipboard_module.read_system_clipboard() == "wayland text"
        assert calls == [["wl-paste", "--no-newline"]]

    def test_x11_uses_xclip_and_falls_back_to_xsel(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls: list[list[str]] = []

        monkeypatch.setattr(sys, "platform", "linux")
        monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
        monkeypatch.setenv("DISPLAY", ":0")
        monkeypatch.setattr(
            clipboard_module.shutil,
            "which",
            lambda name: f"/usr/bin/{name}" if name in {"xclip", "xsel"} else None,
        )

        def fake_run(cmd: list[str], **kwargs: Any) -> SimpleNamespace:
            calls.append(cmd)
            if cmd[0] == "xclip":
                return SimpleNamespace(returncode=1, stdout="")
            return SimpleNamespace(returncode=0, stdout="from xsel")

        monkeypatch.setattr(clipboard_module.subprocess, "run", fake_run)

        assert clipboard_module.read_system_clipboard() == "from xsel"
        assert calls == [
            ["xclip", "-o", "-selection", "clipboard"],
            ["xsel", "--clipboard", "--output"],
        ]

    def test_wsl_uses_powershell_get_clipboard(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls: list[list[str]] = []

        monkeypatch.setattr(sys, "platform", "linux")
        monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
        monkeypatch.delenv("DISPLAY", raising=False)
        monkeypatch.setenv("WSL_DISTRO_NAME", "Ubuntu")
        monkeypatch.setattr(
            clipboard_module.shutil,
            "which",
            lambda name: "/mnt/c/powershell.exe" if name == "powershell.exe" else None,
        )

        def fake_run(cmd: list[str], **kwargs: Any) -> SimpleNamespace:
            calls.append(cmd)
            return SimpleNamespace(returncode=0, stdout="wsl\r\nclipboard")

        monkeypatch.setattr(clipboard_module.subprocess, "run", fake_run)

        assert clipboard_module.read_system_clipboard() == "wsl\nclipboard"
        assert len(calls) == 1
        assert calls[0][:3] == ["powershell.exe", "-NoProfile", "-NonInteractive"]

    def test_falls_back_to_pyperclip_when_command_fails(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "platform", "darwin")
        monkeypatch.setattr(
            clipboard_module.shutil,
            "which",
            lambda name: "/usr/bin/pbpaste" if name == "pbpaste" else None,
        )

        def fail_run(cmd: list[str], **kwargs: Any) -> SimpleNamespace:
            raise subprocess.TimeoutExpired(cmd, 1.0)

        monkeypatch.setattr(clipboard_module.subprocess, "run", fail_run)
        monkeypatch.setitem(
            sys.modules,
            "pyperclip",
            SimpleNamespace(paste=lambda: "from\r\npyperclip"),
        )

        assert clipboard_module.read_system_clipboard() == "from\npyperclip"

    def test_returns_none_on_oserror_or_missing_backends(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "platform", "linux")
        monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
        monkeypatch.setenv("DISPLAY", ":0")
        monkeypatch.setattr(
            clipboard_module.shutil,
            "which",
            lambda name: "/usr/bin/xclip" if name == "xclip" else None,
        )

        def raise_oserror(cmd: list[str], **kwargs: Any) -> SimpleNamespace:
            raise OSError("missing binary")

        monkeypatch.setattr(clipboard_module.subprocess, "run", raise_oserror)
        _block_pyperclip(monkeypatch)

        assert clipboard_module.read_system_clipboard() is None

    def test_win32_reader_reads_and_normalizes_text(self, monkeypatch: pytest.MonkeyPatch) -> None:
        closed = False
        unlocked = False

        class FakeUser32:
            OpenClipboard = SimpleNamespace(argtypes=None, restype=None)
            CloseClipboard = SimpleNamespace(argtypes=None, restype=None)
            IsClipboardFormatAvailable = SimpleNamespace(argtypes=None, restype=None)
            GetClipboardData = SimpleNamespace(argtypes=None, restype=None)

        class FakeKernel32:
            GlobalLock = SimpleNamespace(argtypes=None, restype=None)
            GlobalUnlock = SimpleNamespace(argtypes=None, restype=None)

        def open_clipboard(_hwnd: Any) -> bool:
            return True

        def close_clipboard() -> bool:
            nonlocal closed
            closed = True
            return True

        def global_unlock(_handle: Any) -> bool:
            nonlocal unlocked
            unlocked = True
            return True

        FakeUser32.OpenClipboard = open_clipboard  # type: ignore[assignment]
        FakeUser32.CloseClipboard = close_clipboard  # type: ignore[assignment]
        FakeUser32.IsClipboardFormatAvailable = lambda fmt: fmt == 13  # type: ignore[assignment]
        FakeUser32.GetClipboardData = lambda _fmt: 42  # type: ignore[assignment]
        FakeKernel32.GlobalLock = lambda _handle: 99  # type: ignore[assignment]
        FakeKernel32.GlobalUnlock = global_unlock  # type: ignore[assignment]

        fake_wintypes = SimpleNamespace(
            HWND=ctypes.c_void_p,
            BOOL=ctypes.c_int,
            UINT=ctypes.c_uint,
            HANDLE=ctypes.c_void_p,
            HGLOBAL=ctypes.c_void_p,
        )

        monkeypatch.setattr(sys, "platform", "win32")
        monkeypatch.setattr(ctypes, "wintypes", fake_wintypes, raising=False)
        monkeypatch.setattr(
            ctypes,
            "WinDLL",
            lambda name, **kwargs: FakeUser32 if name == "user32" else FakeKernel32,
            raising=False,
        )
        monkeypatch.setattr(ctypes, "set_last_error", lambda _err: None, raising=False)
        monkeypatch.setattr(ctypes, "get_last_error", lambda: 0, raising=False)
        monkeypatch.setattr(ctypes, "wstring_at", lambda _ptr: "hello\r\nwin32", raising=False)

        assert clipboard_module.read_system_clipboard() == "hello\nwin32"
        assert unlocked is True
        assert closed is True

    def test_win32_reader_distinguishes_empty_from_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        closed_count = 0

        class FakeUser32:
            OpenClipboard = SimpleNamespace(argtypes=None, restype=None)
            CloseClipboard = SimpleNamespace(argtypes=None, restype=None)
            IsClipboardFormatAvailable = SimpleNamespace(argtypes=None, restype=None)
            GetClipboardData = SimpleNamespace(argtypes=None, restype=None)

        class FakeKernel32:
            GlobalLock = SimpleNamespace(argtypes=None, restype=None)
            GlobalUnlock = SimpleNamespace(argtypes=None, restype=None)

        def close_clipboard() -> bool:
            nonlocal closed_count
            closed_count += 1
            return True

        FakeUser32.OpenClipboard = lambda _hwnd: True  # type: ignore[assignment]
        FakeUser32.CloseClipboard = close_clipboard  # type: ignore[assignment]
        FakeUser32.IsClipboardFormatAvailable = lambda _fmt: False  # type: ignore[assignment]
        FakeUser32.GetClipboardData = lambda _fmt: 0  # type: ignore[assignment]
        FakeKernel32.GlobalLock = lambda _handle: 0  # type: ignore[assignment]
        FakeKernel32.GlobalUnlock = lambda _handle: True  # type: ignore[assignment]

        fake_wintypes = SimpleNamespace(
            HWND=ctypes.c_void_p,
            BOOL=ctypes.c_int,
            UINT=ctypes.c_uint,
            HANDLE=ctypes.c_void_p,
            HGLOBAL=ctypes.c_void_p,
        )

        monkeypatch.setattr(sys, "platform", "win32")
        monkeypatch.setattr(ctypes, "wintypes", fake_wintypes, raising=False)
        monkeypatch.setattr(
            ctypes,
            "WinDLL",
            lambda name, **kwargs: FakeUser32 if name == "user32" else FakeKernel32,
            raising=False,
        )
        monkeypatch.setattr(ctypes, "set_last_error", lambda _err: None, raising=False)
        monkeypatch.setattr(ctypes, "get_last_error", lambda: 5, raising=False)
        _block_pyperclip(monkeypatch)

        # No CF_UNICODETEXT format available -> empty clipboard, not backend error.
        assert clipboard_module.read_system_clipboard() == ""

        # CF_UNICODETEXT available, GetClipboardData fails with Win32 error -> None.
        FakeUser32.IsClipboardFormatAvailable = lambda _fmt: True  # type: ignore[assignment]
        assert clipboard_module.read_system_clipboard() is None
        assert closed_count == 2


class TestWriteSystemClipboard:
    def test_macos_pbcopy_writes_text(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls: list[tuple[list[str], str]] = []

        monkeypatch.setattr(sys, "platform", "darwin")
        monkeypatch.setattr(
            clipboard_module.shutil,
            "which",
            lambda name: "/usr/bin/pbcopy" if name == "pbcopy" else None,
        )

        def fake_run(cmd: list[str], **kwargs: Any) -> SimpleNamespace:
            calls.append((cmd, kwargs["input"]))
            return SimpleNamespace(returncode=0)

        monkeypatch.setattr(clipboard_module.subprocess, "run", fake_run)

        assert clipboard_module.write_system_clipboard("hello mac") is True
        assert calls == [(["pbcopy"], "hello mac")]

    def test_wayland_uses_wl_copy(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls: list[tuple[list[str], str]] = []

        monkeypatch.setattr(sys, "platform", "linux")
        monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
        monkeypatch.delenv("DISPLAY", raising=False)
        monkeypatch.setattr(
            clipboard_module.shutil,
            "which",
            lambda name: "/usr/bin/wl-copy" if name == "wl-copy" else None,
        )

        def fake_run(cmd: list[str], **kwargs: Any) -> SimpleNamespace:
            calls.append((cmd, kwargs["input"]))
            return SimpleNamespace(returncode=0)

        monkeypatch.setattr(clipboard_module.subprocess, "run", fake_run)

        assert clipboard_module.write_system_clipboard("hello wayland") is True
        assert calls == [(["wl-copy"], "hello wayland")]

    def test_x11_uses_xclip_and_falls_back_to_xsel(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls: list[list[str]] = []

        monkeypatch.setattr(sys, "platform", "linux")
        monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
        monkeypatch.setenv("DISPLAY", ":0")
        monkeypatch.setattr(
            clipboard_module.shutil,
            "which",
            lambda name: f"/usr/bin/{name}" if name in {"xclip", "xsel"} else None,
        )

        def fake_run(cmd: list[str], **kwargs: Any) -> SimpleNamespace:
            calls.append(cmd)
            return SimpleNamespace(returncode=1 if cmd[0] == "xclip" else 0)

        monkeypatch.setattr(clipboard_module.subprocess, "run", fake_run)

        assert clipboard_module.write_system_clipboard("hello x11") is True
        assert calls == [
            ["xclip", "-i", "-selection", "clipboard"],
            ["xsel", "--clipboard", "--input"],
        ]

    def test_wsl_uses_powershell_set_clipboard(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls: list[tuple[list[str], str]] = []

        monkeypatch.setattr(sys, "platform", "linux")
        monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
        monkeypatch.delenv("DISPLAY", raising=False)
        monkeypatch.setenv("WSL_DISTRO_NAME", "Ubuntu")
        monkeypatch.setattr(
            clipboard_module.shutil,
            "which",
            lambda name: "/mnt/c/powershell.exe" if name == "powershell.exe" else None,
        )

        def fake_run(cmd: list[str], **kwargs: Any) -> SimpleNamespace:
            calls.append((cmd, kwargs["input"]))
            return SimpleNamespace(returncode=0)

        monkeypatch.setattr(clipboard_module.subprocess, "run", fake_run)

        assert clipboard_module.write_system_clipboard("hello wsl") is True
        assert len(calls) == 1
        assert calls[0][0][:3] == ["powershell.exe", "-NoProfile", "-NonInteractive"]
        assert calls[0][1] == "hello wsl"

    def test_falls_back_to_pyperclip_when_command_fails(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        copied: list[str] = []

        monkeypatch.setattr(sys, "platform", "darwin")
        monkeypatch.setattr(
            clipboard_module.shutil,
            "which",
            lambda name: "/usr/bin/pbcopy" if name == "pbcopy" else None,
        )
        monkeypatch.setattr(
            clipboard_module.subprocess,
            "run",
            lambda *args, **kwargs: SimpleNamespace(returncode=1),
        )
        monkeypatch.setitem(
            sys.modules,
            "pyperclip",
            SimpleNamespace(copy=copied.append),
        )

        assert clipboard_module.write_system_clipboard("via pyperclip") is True
        assert copied == ["via pyperclip"]

    def test_win32_writer_writes_and_frees_on_failure(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        closed_count = 0
        freed_handles: list[int] = []
        unlocked_handles: list[int] = []
        copied_bytes: list[bytes] = []
        set_data_result = 77

        class FakeUser32:
            OpenClipboard = SimpleNamespace(argtypes=None, restype=None)
            CloseClipboard = SimpleNamespace(argtypes=None, restype=None)
            EmptyClipboard = SimpleNamespace(argtypes=None, restype=None)
            SetClipboardData = SimpleNamespace(argtypes=None, restype=None)

        class FakeKernel32:
            GlobalAlloc = SimpleNamespace(argtypes=None, restype=None)
            GlobalFree = SimpleNamespace(argtypes=None, restype=None)
            GlobalLock = SimpleNamespace(argtypes=None, restype=None)
            GlobalUnlock = SimpleNamespace(argtypes=None, restype=None)

        def close_clipboard() -> bool:
            nonlocal closed_count
            closed_count += 1
            return True

        FakeUser32.OpenClipboard = lambda _hwnd: True  # type: ignore[assignment]
        FakeUser32.CloseClipboard = close_clipboard  # type: ignore[assignment]
        FakeUser32.EmptyClipboard = lambda: True  # type: ignore[assignment]
        FakeUser32.SetClipboardData = lambda _fmt, _handle: set_data_result  # type: ignore[assignment]
        FakeKernel32.GlobalAlloc = lambda _flags, _size: 77  # type: ignore[assignment]
        FakeKernel32.GlobalFree = lambda handle: freed_handles.append(handle) or 0  # type: ignore[assignment]
        FakeKernel32.GlobalLock = lambda _handle: 999  # type: ignore[assignment]
        FakeKernel32.GlobalUnlock = lambda handle: unlocked_handles.append(handle) or True  # type: ignore[assignment]

        fake_wintypes = SimpleNamespace(
            HWND=ctypes.c_void_p,
            BOOL=ctypes.c_int,
            UINT=ctypes.c_uint,
            HANDLE=ctypes.c_void_p,
            HGLOBAL=ctypes.c_void_p,
        )

        monkeypatch.setattr(sys, "platform", "win32")
        monkeypatch.setattr(ctypes, "wintypes", fake_wintypes, raising=False)
        monkeypatch.setattr(
            ctypes,
            "WinDLL",
            lambda name, **kwargs: FakeUser32 if name == "user32" else FakeKernel32,
            raising=False,
        )
        monkeypatch.setattr(
            ctypes,
            "memmove",
            lambda _dst, src, _size: copied_bytes.append(src),
            raising=False,
        )
        _block_pyperclip(monkeypatch)

        # Success: handle is owned by Windows, must NOT be freed.
        assert clipboard_module.write_system_clipboard("hi") is True
        assert copied_bytes == ["hi".encode("utf-16-le") + b"\x00\x00"]
        assert unlocked_handles == [77]
        assert freed_handles == []

        # SetClipboardData failure: caller must free handle.
        set_data_result = 0
        assert clipboard_module.write_system_clipboard("hi") is False
        assert freed_handles == [77]
        assert closed_count == 2


class _ReadOnlyModal(ModalScreen[None]):
    def compose(self) -> Any:
        yield TextArea("locked text", read_only=True, id="readonly-area")
        yield Input("disabled text", disabled=True, id="disabled-input")


class TestRightClickPaste:
    @pytest.mark.anyio
    async def test_right_click_prompt_pastes_at_cursor_without_moving_cursor(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: " world",
        )
        app = TauTuiApp(FakeSession())

        async with app.run_test(size=(100, 30)) as pilot:
            prompt = app.query_one("#prompt", PromptInput)
            prompt.text = "hello"
            prompt.cursor_position = len("hello")

            # Click near the left edge over "h" — cursor must stay at the end.
            await pilot.click("#prompt", offset=(1, 1), button=3)
            await pilot.pause()

            assert prompt.text == "hello world"

    @pytest.mark.anyio
    async def test_right_click_prompt_with_selection_copies_without_pasting(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        copied: list[str] = []
        notifications: list[tuple[str, float | None]] = []
        monkeypatch.setattr("tau_coding.tui.app.read_system_clipboard", lambda: "SHOULD NOT PASTE")
        app = TauTuiApp(FakeSession())
        monkeypatch.setattr(app, "copy_to_clipboard", copied.append)
        monkeypatch.setattr(
            app,
            "notify",
            lambda message, **kwargs: notifications.append((str(message), kwargs.get("timeout"))),
        )

        async with app.run_test(size=(100, 30)) as pilot:
            prompt = app.query_one("#prompt", PromptInput)
            prompt.text = "hello world"
            prompt.selection = Selection((0, 6), (0, 11))

            await pilot.click("#prompt", offset=(2, 1), button=3)
            await pilot.pause()

            assert copied == ["world"]
            assert prompt.text == "hello world"
            assert prompt.selected_text == ""
            assert COPY_NOTIFICATION_TIMEOUT_SECONDS == 0.8
            assert notifications == [("Copied selection to clipboard.", 0.8)]

    @pytest.mark.anyio
    async def test_right_click_transcript_selection_copies_without_pasting(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        copied: list[str] = []
        monkeypatch.setattr("tau_coding.tui.app.read_system_clipboard", lambda: "SHOULD NOT PASTE")
        app = TauTuiApp(FakeSession(messages=(UserMessage(content="copy from transcript"),)))
        monkeypatch.setattr(app, "copy_to_clipboard", copied.append)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            prompt = app.query_one("#prompt", PromptInput)
            prompt.text = "keep me"
            message = app.query_one(TranscriptMessageWidget)
            app.screen.selections = {message: SELECT_ALL}

            await pilot.click("#transcript", offset=(2, 2), button=3)
            await pilot.pause()

            assert copied == ["copy from transcript"]
            assert prompt.text == "keep me"
            assert app.screen.get_selected_text() is None
            assert app.focused is prompt

    @pytest.mark.anyio
    async def test_right_click_transcript_focuses_prompt_and_pastes(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: "from transcript",
        )
        app = TauTuiApp(FakeSession())

        async with app.run_test(size=(100, 30)) as pilot:
            prompt = app.query_one("#prompt", PromptInput)
            prompt.text = "hi "
            prompt.cursor_position = len(prompt.text)
            app.set_focus(None)
            await pilot.pause()

            await pilot.click("#transcript", offset=(2, 2), button=3)
            await pilot.pause()

            assert app.focused is prompt
            assert prompt.text == "hi from transcript"

    @pytest.mark.anyio
    async def test_right_click_unfocused_prompt_focuses_and_pastes(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: "focused paste",
        )
        app = TauTuiApp(FakeSession())

        async with app.run_test(size=(100, 30)) as pilot:
            prompt = app.query_one("#prompt", PromptInput)
            app.set_focus(None)
            await pilot.pause()
            assert app.focused is None

            await pilot.click("#prompt", offset=(2, 1), button=3)
            await pilot.pause()

            assert app.focused is prompt
            assert prompt.text == "focused paste"

    @pytest.mark.anyio
    async def test_right_click_large_paste_creates_placeholder_and_expands(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        large_text = "x" * (PASTE_DISPLAY_THRESHOLD + 5)
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: large_text,
        )
        session = FakeSession()
        app = TauTuiApp(session)

        async with app.run_test(size=(100, 30)) as pilot:
            prompt = app.query_one("#prompt", PromptInput)

            await pilot.click("#prompt", offset=(2, 1), button=3)
            await pilot.pause()

            assert prompt.text.startswith("[Pasted content #1:")
            await pilot.press("enter")
            await pilot.pause()

        assert session.prompt_texts == [large_text]

    @pytest.mark.anyio
    async def test_right_click_falls_back_to_local_clipboard_only_when_unavailable(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = TauTuiApp(FakeSession())

        async with app.run_test(size=(100, 30)) as pilot:
            prompt = app.query_one("#prompt", PromptInput)
            app._clipboard = "local fallback"

            # OS clipboard queried and genuinely empty -> must not paste stale local clipboard.
            monkeypatch.setattr("tau_coding.tui.app.read_system_clipboard", lambda: "")
            await pilot.click("#prompt", offset=(2, 1), button=3)
            await pilot.pause()
            assert prompt.text == ""

            # OS clipboard unavailable -> falls back to local clipboard.
            monkeypatch.setattr("tau_coding.tui.app.read_system_clipboard", lambda: None)
            await pilot.click("#prompt", offset=(2, 1), button=3)
            await pilot.pause()
            assert prompt.text == "local fallback"

    @pytest.mark.anyio
    async def test_right_click_modal_input_pastes_first_line(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: "secret-token\nignored-second-line",
        )
        app = TauTuiApp(FakeSession())

        async with app.run_test(size=(100, 30)) as pilot:
            screen = ExtensionInputScreen("API Key", theme=TAU_DARK_THEME)
            app.push_screen(screen)
            await pilot.pause()

            await pilot.click("#extension-input-field", offset=(2, 1), button=3)
            await pilot.pause()

            field = screen.query_one("#extension-input-field", Input)
            assert field.value == "secret-token"

    @pytest.mark.anyio
    async def test_right_click_ignores_readonly_and_disabled_inputs(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: "should not paste",
        )
        app = TauTuiApp(FakeSession())

        async with app.run_test(size=(100, 30)) as pilot:
            modal = _ReadOnlyModal()
            app.push_screen(modal)
            await pilot.pause()

            await pilot.click("#readonly-area", offset=(2, 1), button=3)
            await pilot.click("#disabled-input", offset=(2, 1), button=3)
            await pilot.pause()

            assert modal.query_one("#readonly-area", TextArea).text == "locked text"
            assert modal.query_one("#disabled-input", Input).value == "disabled text"

    @pytest.mark.anyio
    async def test_right_click_modal_non_input_pastes_into_modal_input(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: "modal-paste",
        )
        app = TauTuiApp(FakeSession())

        async with app.run_test(size=(100, 30)) as pilot:
            screen = ExtensionInputScreen("API Key", theme=TAU_DARK_THEME)
            app.push_screen(screen)
            await pilot.pause()
            app.set_focus(None)
            await pilot.pause()

            await pilot.click("#extension-input-title", offset=(2, 0), button=3)
            await pilot.pause()

            field = screen.query_one("#extension-input-field", Input)
            assert app.focused is field
            assert field.value == "modal-paste"

    @pytest.mark.anyio
    async def test_right_click_modal_without_inputs_does_not_leak_to_prompt(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: "should-not-leak",
        )
        app = TauTuiApp(FakeSession())

        async with app.run_test(size=(100, 30)) as pilot:
            screen = ExtensionConfirmScreen("Confirm", "Proceed?", theme=TAU_DARK_THEME)
            app.push_screen(screen)
            await pilot.pause()

            await pilot.click("#extension-confirm-title", offset=(2, 0), button=3)
            await pilot.pause()

            assert app.query_one("#prompt", PromptInput).text == ""

    @pytest.mark.anyio
    async def test_rapid_double_right_click_pastes_once_without_selecting_all(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        now = 100.0
        monkeypatch.setattr("tau_coding.tui.app._monotonic_time", lambda: now)
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: "ab",
        )
        app = TauTuiApp(FakeSession())

        async with app.run_test(size=(100, 30)) as pilot:
            prompt = app.query_one("#prompt", PromptInput)
            prompt.text = "start "
            prompt.cursor_position = len(prompt.text)

            await pilot.click("#prompt", offset=(1, 1), button=3, times=2)
            await pilot.pause()

            assert prompt.text == "start ab"
            assert prompt.selected_text == ""

            now += RIGHT_CLICK_PASTE_DEBOUNCE_SECONDS + 0.05
            await pilot.click("#prompt", offset=(1, 1), button=3)
            await pilot.pause()

            assert prompt.text == "start abab"

    @pytest.mark.anyio
    async def test_stray_right_mouse_up_without_mouse_down_does_not_paste(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: "ab",
        )
        app = TauTuiApp(FakeSession())

        async with app.run_test(size=(100, 30)) as pilot:
            prompt = app.query_one("#prompt", PromptInput)
            prompt.text = "start "
            prompt.cursor_position = len(prompt.text)

            await pilot.click("#prompt", offset=(1, 1), button=1)
            await pilot.pause()

            region = prompt.region
            app.post_message(
                events.MouseUp(
                    None,
                    region.x + 1,
                    region.y + 1,
                    0,
                    0,
                    3,
                    False,
                    False,
                    False,
                    screen_x=region.x + 1,
                    screen_y=region.y + 1,
                )
            )
            await pilot.pause()

            assert prompt.text == "start "

    @pytest.mark.anyio
    async def test_right_click_dedupes_against_terminal_paste_in_both_orders(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        now = 200.0
        monkeypatch.setattr("tau_coding.tui.app._monotonic_time", lambda: now)
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: "hello\nworld",
        )
        app = TauTuiApp(FakeSession())

        async with app.run_test(size=(100, 30)) as pilot:
            prompt = app.query_one("#prompt", PromptInput)

            # Terminal paste arrives first, then right-click paste fires immediately.
            app.post_message(events.Paste("hello\r\nworld"))
            await pilot.pause()
            await pilot.click("#prompt", offset=(1, 1), button=3)
            await pilot.pause()
            assert prompt.text == "hello\nworld"

            # Advance past dedupe & debounce windows, reset prompt, test reverse order.
            now += (
                max(
                    RIGHT_CLICK_PASTE_DEBOUNCE_SECONDS,
                    RIGHT_CLICK_TERMINAL_PASTE_DEDUPE_SECONDS,
                )
                + 0.1
            )
            prompt.text = ""
            await pilot.click("#prompt", offset=(1, 1), button=3)
            await pilot.pause()
            app.post_message(events.Paste("hello\r\nworld"))
            await pilot.pause()
            assert prompt.text == "hello\nworld"

            # Normal consecutive terminal pastes (without right-click) still paste twice.
            now += (
                max(
                    RIGHT_CLICK_PASTE_DEBOUNCE_SECONDS,
                    RIGHT_CLICK_TERMINAL_PASTE_DEDUPE_SECONDS,
                )
                + 0.1
            )
            prompt.text = ""
            app.post_message(events.Paste("hello"))
            app.post_message(events.Paste("hello"))
            await pilot.pause()
            assert prompt.text == "hellohello"

    @pytest.mark.anyio
    async def test_rapid_double_right_click_after_copy_does_not_paste(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        now = 300.0
        copied: list[str] = []
        monkeypatch.setattr("tau_coding.tui.app._monotonic_time", lambda: now)
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: "SHOULD NOT PASTE",
        )
        app = TauTuiApp(FakeSession())
        monkeypatch.setattr(app, "copy_to_clipboard", copied.append)

        async with app.run_test(size=(100, 30)) as pilot:
            prompt = app.query_one("#prompt", PromptInput)
            prompt.text = "hello world"
            prompt.selection = Selection((0, 6), (0, 11))

            await pilot.click("#prompt", offset=(2, 1), button=3, times=2)
            await pilot.pause()

            assert copied == ["world"]
            assert prompt.text == "hello world"
            assert prompt.selected_text == ""

    @pytest.mark.anyio
    async def test_right_click_transcript_and_sidebar_with_terminal_paste_pastes_once(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        now = 400.0
        monkeypatch.setattr("tau_coding.tui.app._monotonic_time", lambda: now)
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: "hello\nworld",
        )
        app = TauTuiApp(FakeSession(messages=(UserMessage(content="transcript line"),)))

        def _post_right_button(event_cls: type[events.MouseEvent], x: int, y: int) -> None:
            app.post_message(
                event_cls(
                    None,
                    x,
                    y,
                    0,
                    0,
                    3,
                    False,
                    False,
                    False,
                    screen_x=x,
                    screen_y=y,
                )
            )

        async with app.run_test(size=(160, 40)) as pilot:
            await pilot.pause()
            prompt = app.query_one("#prompt", PromptInput)
            transcript = app.query_one("#transcript", TranscriptView)
            sidebar = app.query_one("#sidebar")

            tx = transcript.region.x + 2
            ty = transcript.region.y + 2

            # Case 1: Paste arrives while #transcript is focused, followed immediately
            # by MouseDown(3) + MouseUp(3) in the same burst without pausing.
            transcript.focus()
            await pilot.pause()
            assert app.focused is transcript
            app.post_message(events.Paste("hello\r\nworld"))
            _post_right_button(events.MouseDown, tx, ty)
            _post_right_button(events.MouseUp, tx, ty)
            await pilot.pause()
            assert app.focused is prompt
            assert prompt.text == "hello\nworld"

            # Case 2: MouseDown(3) -> Paste -> MouseUp(3) on #transcript.
            now += (
                max(
                    RIGHT_CLICK_PASTE_DEBOUNCE_SECONDS,
                    RIGHT_CLICK_TERMINAL_PASTE_DEDUPE_SECONDS,
                )
                + 0.1
            )
            prompt.text = ""
            transcript.focus()
            await pilot.pause()
            _post_right_button(events.MouseDown, tx, ty)
            app.post_message(events.Paste("hello\r\nworld"))
            _post_right_button(events.MouseUp, tx, ty)
            await pilot.pause()
            assert app.focused is prompt
            assert prompt.text == "hello\nworld"

            # Case 3: MouseDown(3) + MouseUp(3) -> Paste on sidebar.
            now += (
                max(
                    RIGHT_CLICK_PASTE_DEBOUNCE_SECONDS,
                    RIGHT_CLICK_TERMINAL_PASTE_DEDUPE_SECONDS,
                )
                + 0.1
            )
            prompt.text = ""
            sx = sidebar.region.x + 2
            sy = sidebar.region.y + 2
            _post_right_button(events.MouseDown, sx, sy)
            _post_right_button(events.MouseUp, sx, sy)
            app.post_message(events.Paste("hello\r\nworld"))
            await pilot.pause()
            assert app.focused is prompt
            assert prompt.text == "hello\nworld"

    @pytest.mark.anyio
    async def test_terminal_paste_only_while_non_input_focused_routes_to_prompt_and_respects_modals(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: "unused",
        )
        app = TauTuiApp(FakeSession())

        async with app.run_test(size=(100, 30)) as pilot:
            prompt = app.query_one("#prompt", PromptInput)
            transcript = app.query_one("#transcript", TranscriptView)

            transcript.focus()
            await pilot.pause()
            assert app.focused is transcript

            app.post_message(events.Paste("from non-input focus"))
            await pilot.pause()
            assert app.focused is prompt
            assert prompt.text == "from non-input focus"

            # Read-only modal must refuse terminal paste and not leak to #prompt.
            readonly_modal = _ReadOnlyModal()
            app.push_screen(readonly_modal)
            await pilot.pause()
            readonly_area = readonly_modal.query_one("#readonly-area", TextArea)
            readonly_area.focus()
            await pilot.pause()
            app.post_message(events.Paste("blocked readonly"))
            await pilot.pause()
            assert readonly_area.text == "locked text"
            assert prompt.text == "from non-input focus"
            app.pop_screen()
            await pilot.pause()

            # Confirm modal without writable inputs must not leak to #prompt.
            confirm = ExtensionConfirmScreen("Confirm", "Proceed?", theme=TAU_DARK_THEME)
            app.push_screen(confirm)
            await pilot.pause()
            app.post_message(events.Paste("blocked confirm"))
            await pilot.pause()
            assert prompt.text == "from non-input focus"

    @pytest.mark.anyio
    async def test_right_click_pastes_across_scrollbar_drift_and_skips_readonly(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        now = 500.0
        monkeypatch.setattr("tau_coding.tui.app._monotonic_time", lambda: now)
        monkeypatch.setattr(
            "tau_coding.tui.app.read_system_clipboard",
            lambda: "pasted",
        )
        long_text = "\n".join(f"line {i}" for i in range(60))
        app = TauTuiApp(FakeSession(messages=(UserMessage(content=long_text),)))

        def _right_click_coords(down_x: int, down_y: int, up_x: int, up_y: int) -> None:
            app.post_message(
                events.MouseDown(
                    None,
                    down_x,
                    down_y,
                    0,
                    0,
                    3,
                    False,
                    False,
                    False,
                    screen_x=down_x,
                    screen_y=down_y,
                )
            )
            app.post_message(
                events.MouseUp(
                    None,
                    up_x,
                    up_y,
                    0,
                    0,
                    3,
                    False,
                    False,
                    False,
                    screen_x=up_x,
                    screen_y=up_y,
                )
            )

        async with app.run_test(size=(160, 40)) as pilot:
            await pilot.pause()
            prompt = app.query_one("#prompt", PromptInput)
            transcript = app.query_one("#transcript", TranscriptView)
            skills_collapsible = app.query_one("#sidebar-skills", Collapsible)
            skills_title = skills_collapsible.query_one(CollapsibleTitle)
            initial_collapsed = skills_collapsible.collapsed

            # 1. Right-click on CollapsibleTitle pastes into #prompt without toggling.
            cx = skills_title.region.x + 1
            cy = skills_title.region.y
            _right_click_coords(cx, cy, cx, cy)
            await pilot.pause()
            assert prompt.text == "pasted"
            assert skills_collapsible.collapsed is initial_collapsed
            assert app.focused is prompt

            # 2. Right-click on sidebar scrollbar pastes into #prompt.
            now += RIGHT_CLICK_PASTE_DEBOUNCE_SECONDS + 0.1
            prompt.text = ""
            skills_collapsible.collapsed = False
            app.query_one("#sidebar-prompts", Collapsible).collapsed = False
            await pilot.pause()
            sidebar_scroll = app.query_one("#sidebar-scroll")
            scrollbar = sidebar_scroll.vertical_scrollbar
            assert scrollbar.region.width > 0
            sbx = scrollbar.region.x
            sby = scrollbar.region.y + 1
            _right_click_coords(sbx, sby, sbx, sby)
            await pilot.pause()
            assert prompt.text == "pasted"
            assert app.focused is prompt

            # 3. Right-click on #transcript keeps focus on #prompt even on MouseDown(3),
            #    and pointer drift from #transcript to another non-input widget still pastes.
            now += RIGHT_CLICK_PASTE_DEBOUNCE_SECONDS + 0.1
            prompt.text = ""
            prompt.focus()
            await pilot.pause()
            tx = transcript.region.x + 2
            ty = transcript.region.y + 2
            app.post_message(
                events.MouseDown(
                    None, tx, ty, 0, 0, 3, False, False, False, screen_x=tx, screen_y=ty
                )
            )
            await pilot.pause()
            assert app.focused is prompt
            footer = app.query_one("#compact-session-info")
            fx = footer.region.x + 2
            fy = footer.region.y
            app.post_message(
                events.MouseUp(None, fx, fy, 0, 0, 3, False, False, False, screen_x=fx, screen_y=fy)
            )
            await pilot.pause()
            assert prompt.text == "pasted"
            assert app.focused is prompt

            # 4. Right-click on #readonly-area via MouseDown(3)/MouseUp(3) does NOT paste.
            now += RIGHT_CLICK_PASTE_DEBOUNCE_SECONDS + 0.1
            modal = _ReadOnlyModal()
            app.push_screen(modal)
            await pilot.pause()
            readonly_area = modal.query_one("#readonly-area", TextArea)
            rx = readonly_area.region.x + 1
            ry = readonly_area.region.y + 1
            _right_click_coords(rx, ry, rx, ry)
            await pilot.pause()
            assert readonly_area.text == "locked text"
