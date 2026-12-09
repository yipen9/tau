# Steering, Escape Handoff, and Non-Destructive Dequeue

## What Was Added

1. **Mid-batch steering tool skip (`src/tau_agent/loop.py`)**:
   When an assistant turn emits multiple tool calls, `run_agent_loop` now checks `get_steering_messages()` after each completed tool whenever remaining sibling calls exist in the batch (`index < len(calls) - 1`). If steering is queued, the remaining calls are not executed; instead they emit `ToolExecutionStartEvent`, `ToolExecutionEndEvent`, and an error `ToolResultMessage` with `"Skipped due to queued user message."`, and the steering messages are injected into the next turn.
   When the final (or only) tool call finishes, steering polling continues to happen after `finish_turn` so explicit `AgentTurnDecision(action="end")` boundaries remain intact.
   Skipped calls never run, so `before_tool_call` is not invoked for them; `after_tool_call` still receives the synthetic error result so every emitted `ToolResultMessage` passes through result-shaping hooks.

2. **Immediate steering send on `Esc` (`src/tau_coding/tui/app.py`)**:
   When the TUI has queued steering during an active run, pressing `Esc` (`action_cancel`) runs `_interrupt_and_send_steering`:
   - Cancels the active `CodingSession` / worker and awaits worker teardown (so `AgentHarness._run`'s `finally` block appends `"Tool call interrupted by user"` results, reconciles JSONL persistence, and resets `is_running`).
   - Closes any open provisional streaming widgets in `TranscriptView`.
   - Starts `session.continue_()` to deliver the queued steering immediately (respecting `queue_mode` and keeping queued follow-ups intact).
   - If the session still reports `is_running` `STEERING_HANDOFF_SETTLE_TIMEOUT_SECONDS` (0.25s) after the old worker drained, `continue_()` would be rejected, so the handoff falls back to the regular `Esc` cancel path and restores the queued messages to the editor.
   - Pressing `Esc` a second time during the handoff (or pressing `Esc` with no steering queued) performs a full abort and restores any unsent queued messages to the prompt editor.

3. **Pi-style queue recovery and `Alt+Up` dequeue (`src/tau_coding/tui/config.py`, `src/tau_coding/tui/app.py`)**:
   - Added `TuiKeybindings.dequeue_messages` (default `"alt+up"`).
   - Added `_restore_queued_messages_to_editor(*, abort: bool)` to clear queued messages from the session and restore them into `#prompt` joined with `"\n\n"` (preserving any existing draft text).
   - `Alt+Up` invokes `action_dequeue_messages()` (`abort=False`) to edit queued messages without stopping the active run.
   - `Esc` without steering invokes `_restore_queued_messages_to_editor(abort=True)` so queued follow-ups are never left orphaned in an idle queue.

## Why It Exists & Mapping to Pi

In Pi (`pi-mono`):
- Mid-batch steering skips remaining tools with `"Skipped due to queued user message."`.
- `Alt+Up` (`restoreQueuedMessagesToEditor({ abort: false })`) pulls queued messages back into the editor without interrupting the agent.
- `Esc` (`restoreQueuedMessagesToEditor({ abort: true })`) aborts the active run and restores queued messages to the editor.

Tau adopts Pi's mid-batch tool skipping, `Alt+Up` non-destructive dequeue, and editor restoration on pure cancel, with one intentional workflow refinement: when steering is already queued, the first `Esc` interrupts and immediately dispatches `session.continue_()` instead of requiring `Esc` then `Enter`, while a second `Esc` aborts and restores the messages to the editor.

## How to Test

Run the targeted agent loop, session, config, and TUI suites:

```bash
uv run pytest tests/test_agent_loop.py tests/test_agent_turns.py tests/test_agent_harness.py
uv run pytest tests/test_coding_session.py
uv run pytest tests/test_tui_config.py
uv run pytest tests/test_tui_app.py -k "steer or follow_up or escape or cancel or footer or dequeue or hotkeys"
```
