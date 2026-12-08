"""Tests for single-Ctrl+C quit when empty, clear-prompt, and copy behavior in the TUI."""

from __future__ import annotations

import pytest
from textual import events
from textual.selection import SELECT_ALL, Selection
from textual.widgets import Input

from tau_agent import UserMessage
from tau_coding.tui.app import (
    PASTE_DISPLAY_THRESHOLD,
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
