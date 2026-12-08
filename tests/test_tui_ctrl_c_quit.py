"""Tests for single-Ctrl+C quit when empty, clear-prompt, and copy behavior in the TUI."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import pytest
from textual import events
from textual.selection import SELECT_ALL, Selection
from textual.widgets import Input

from tau_agent import AgentStartEvent, UserMessage
from tau_coding.tui.app import (
    PASTE_DISPLAY_THRESHOLD,
    QUIT_DRAIN_TIMEOUT_SECONDS,
    ExtensionInputScreen,
    PromptInput,
    TauTuiApp,
)
from tau_coding.tui.config import TAU_DARK_THEME, TuiKeybindings, TuiSettings
from tau_coding.tui.widgets import TranscriptMessageWidget
from test_tui_app import FakeSession, _component_bridge


@pytest.mark.anyio
async def test_ctrl_c_on_empty_prompt_quits_immediately() -> None:
    app = TauTuiApp(FakeSession())

    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.press("ctrl+c")
        await pilot.pause()

        assert app._exit is True


@pytest.mark.anyio
async def test_ctrl_c_on_non_empty_prompt_clears_then_quits_on_next_press() -> None:
    app = TauTuiApp(FakeSession())

    async with app.run_test(size=(100, 30)) as pilot:
        prompt = app.query_one("#prompt", PromptInput)
        prompt.on_paste(events.Paste("x" * (PASTE_DISPLAY_THRESHOLD + 5)))
        assert prompt._pending_pastes

        # 1st Ctrl+C clears text and pending paste without quitting.
        await pilot.press("ctrl+c")
        await pilot.pause()
        assert prompt.text == ""
        assert prompt._pending_pastes == []
        assert app._exit is False

        # 2nd Ctrl+C (prompt is now empty) quits immediately.
        await pilot.press("ctrl+c")
        await pilot.pause()
        assert app._exit is True


@pytest.mark.anyio
async def test_ctrl_c_with_prompt_selection_copies_without_clearing_or_quitting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = TauTuiApp(FakeSession())
    copied: list[str] = []
    monkeypatch.setattr(app, "copy_to_clipboard", copied.append)

    async with app.run_test(size=(100, 30)) as pilot:
        prompt = app.query_one("#prompt", PromptInput)
        prompt.text = "hello world"
        prompt.selection = Selection((0, 0), (0, 5))

        await pilot.press("ctrl+c")
        await pilot.pause()

        assert copied == ["hello"]
        assert prompt.text == "hello world"
        assert app._exit is False


@pytest.mark.anyio
async def test_ctrl_c_with_transcript_selection_copies_without_clearing_or_quitting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = TauTuiApp(FakeSession(messages=(UserMessage(content="transcript text"),)))
    copied: list[str] = []
    monkeypatch.setattr(app, "copy_to_clipboard", copied.append)

    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.pause()
        prompt = app.query_one("#prompt", PromptInput)
        prompt.text = "keep me"
        message = app.query_one(TranscriptMessageWidget)
        app.screen.selections = {message: SELECT_ALL}

        await pilot.press("ctrl+c")
        await pilot.pause()

        assert copied == ["transcript text"]
        assert prompt.text == "keep me"
        assert app._exit is False


@pytest.mark.anyio
async def test_ctrl_c_while_working_with_empty_prompt_quits_immediately() -> None:
    app = TauTuiApp(FakeSession())

    async with app.run_test(size=(100, 30)) as pilot:
        app.state.running = True
        await pilot.press("ctrl+c")
        await pilot.pause()

        assert app._exit is True


@pytest.mark.anyio
async def test_ctrl_c_outside_prompt_clears_non_empty_prompt_and_quits_when_empty() -> None:
    app = TauTuiApp(FakeSession())

    async with app.run_test(size=(100, 30)) as pilot:
        prompt = app.query_one("#prompt", PromptInput)
        prompt.text = "draft text"
        app.set_focus(None)
        await pilot.pause()
        assert app.focused is None

        # Non-empty prompt is cleared first instead of exiting.
        await pilot.press("ctrl+c")
        await pilot.pause()
        assert prompt.text == ""
        assert app._exit is False

        # Empty prompt quits immediately.
        await pilot.press("ctrl+c")
        await pilot.pause()
        assert app._exit is True


@pytest.mark.anyio
async def test_ctrl_c_in_modal_screen_copies_selection_or_quits_immediately(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = TauTuiApp(FakeSession())
    copied: list[str] = []
    monkeypatch.setattr(app, "copy_to_clipboard", copied.append)

    async with app.run_test(size=(100, 30)) as pilot:
        screen = ExtensionInputScreen("API Key", theme=TAU_DARK_THEME)
        app.push_screen(screen)
        await pilot.pause()

        field = screen.query_one("#extension-input-field", Input)
        field.value = "secret-value"
        field.select_all()

        # Selection active -> copies instead of quitting.
        await pilot.press("ctrl+c")
        await pilot.pause()
        assert copied == ["secret-value"]
        assert app._exit is False

        # Clear selection -> Ctrl+C quits immediately.
        field.cursor_position = len(field.value)
        await pilot.press("ctrl+c")
        await pilot.pause()
        assert app._exit is True


@pytest.mark.anyio
async def test_remapped_copy_message_clears_prompt_while_ctrl_c_and_ctrl_d_still_quit() -> None:
    app_ctrl_c = TauTuiApp(
        FakeSession(),
        tui_settings=TuiSettings(keybindings=TuiKeybindings(copy_message="ctrl+b")),
    )
    async with app_ctrl_c.run_test(size=(100, 30)) as pilot:
        prompt = app_ctrl_c.query_one("#prompt", PromptInput)
        prompt.text = "clear with ctrl+b"
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert prompt.text == ""
        assert app_ctrl_c._exit is False

        await pilot.press("ctrl+c")
        await pilot.pause()
        assert app_ctrl_c._exit is True

    app_ctrl_d = TauTuiApp(FakeSession())
    async with app_ctrl_d.run_test(size=(100, 30)) as pilot:
        await pilot.press("ctrl+d")
        await pilot.pause()
        assert app_ctrl_d._exit is True


@pytest.mark.anyio
async def test_greedy_extension_interceptor_cannot_block_ctrl_c_quit() -> None:
    app = TauTuiApp(FakeSession())

    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.pause()
        seen: list[str] = []
        _component_bridge(app).register_key_interceptor(
            lambda event, _text: (seen.append(event.key), True)[1]
        )

        await pilot.press("ctrl+c")
        await pilot.pause()

        assert app._exit is True
        assert "ctrl+c" not in seen


class _GracefulPromptSession(FakeSession):
    def __init__(self, *, swallow_cancel: bool = False) -> None:
        super().__init__()
        self.swallow_cancel = swallow_cancel
        self.started = asyncio.Event()
        self.cleanup_started = asyncio.Event()
        self.allow_cleanup_finish = asyncio.Event()
        self.cleanup_finished = asyncio.Event()
        self.release_stubborn = asyncio.Event()
        self.exit_seen_during_cleanup: bool | None = None
        self.app_ref: TauTuiApp | None = None

    async def prompt(
        self,
        text: str,
        *,
        streaming_behavior: str | None = None,
        source: str = "interactive",
        custom_type: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> AsyncIterator[Any]:
        del streaming_behavior, source, custom_type, details
        self.prompt_texts.append(text)
        yield AgentStartEvent()
        self.started.set()
        try:
            if self.swallow_cancel:
                while not self.release_stubborn.is_set():
                    try:
                        await self.release_stubborn.wait()
                    except asyncio.CancelledError:
                        continue
            else:
                await asyncio.Event().wait()
        finally:
            self.cleanup_started.set()
            if not self.swallow_cancel:
                await self.allow_cleanup_finish.wait()
            if self.app_ref is not None:
                self.exit_seen_during_cleanup = self.app_ref._exit
            self.cleanup_finished.set()


class _CompactingSession(FakeSession):
    def __init__(self) -> None:
        super().__init__()
        self.started = asyncio.Event()
        self.cleanup_finished = asyncio.Event()

    async def compact(self, summary: str) -> str:
        self.compact_summaries.append(summary)
        self.started.set()
        try:
            await asyncio.Event().wait()
        finally:
            await asyncio.sleep(0)
            self.cleanup_finished.set()
        return "Compacted."


@pytest.mark.anyio
@pytest.mark.parametrize("quit_key", ["ctrl+c", "ctrl+d"])
async def test_quit_cancels_and_drains_active_prompt_worker(quit_key: str) -> None:
    session = _GracefulPromptSession()
    app = TauTuiApp(session)
    session.app_ref = app

    async with app.run_test(size=(100, 30)) as pilot:
        prompt = app.query_one("#prompt", PromptInput)
        prompt.text = "long task"
        await pilot.press("enter")
        await asyncio.wait_for(session.started.wait(), timeout=2.0)

        await pilot.press(quit_key)
        await asyncio.wait_for(session.cleanup_started.wait(), timeout=2.0)

        assert session.cancel_count == 1
        assert app._exit is False

        session.allow_cleanup_finish.set()
        await asyncio.wait_for(session.cleanup_finished.wait(), timeout=2.0)
        await pilot.pause()

        assert session.exit_seen_during_cleanup is False
        assert app._exit is True


@pytest.mark.anyio
async def test_quit_cancels_and_drains_active_compaction_worker() -> None:
    session = _CompactingSession()
    app = TauTuiApp(session)

    async with app.run_test(size=(100, 30)) as pilot:
        prompt = app.query_one("#prompt", PromptInput)
        prompt.text = "/compact"
        await pilot.press("enter")
        await asyncio.wait_for(session.started.wait(), timeout=2.0)

        await pilot.press("ctrl+c")
        await asyncio.wait_for(session.cleanup_finished.wait(), timeout=2.0)
        await pilot.pause()

        assert app._exit is True


@pytest.mark.anyio
async def test_second_quit_press_force_exits_while_draining_stubborn_worker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("tau_coding.tui.app.QUIT_DRAIN_TIMEOUT_SECONDS", 10.0)
    session = _GracefulPromptSession(swallow_cancel=True)
    app = TauTuiApp(session)

    async with app.run_test(size=(100, 30)) as pilot:
        prompt = app.query_one("#prompt", PromptInput)
        prompt.text = "stubborn task"
        await pilot.press("enter")
        await asyncio.wait_for(session.started.wait(), timeout=2.0)

        # First press starts draining; stubborn worker keeps app open.
        await pilot.press("ctrl+c")
        await pilot.pause()
        assert session.cancel_count == 1
        assert app._quitting is True
        assert app._exit is False

        # Second press forces immediate exit without waiting for timeout.
        await pilot.press("ctrl+c")
        await pilot.pause()
        assert app._exit is True
        session.release_stubborn.set()


@pytest.mark.anyio
async def test_quit_drain_timeout_exits_even_if_worker_hangs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert QUIT_DRAIN_TIMEOUT_SECONDS > 0
    monkeypatch.setattr("tau_coding.tui.app.QUIT_DRAIN_TIMEOUT_SECONDS", 0.05)
    session = _GracefulPromptSession(swallow_cancel=True)
    app = TauTuiApp(session)

    async with app.run_test(size=(100, 30)) as pilot:
        prompt = app.query_one("#prompt", PromptInput)
        prompt.text = "hanging task"
        await pilot.press("enter")
        await asyncio.wait_for(session.started.wait(), timeout=2.0)

        await pilot.press("ctrl+d")
        await asyncio.sleep(0.15)
        await pilot.pause()

        assert session.cancel_count == 1
        assert app._exit is True
        session.release_stubborn.set()
