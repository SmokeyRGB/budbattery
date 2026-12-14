# Design: 08-reminder-handlers

## Status

- 2026-12-14: proposed. Owner answers on 2026-12-14:
  - the dialog and its N picker are designed in 08, not 00b
  - tones play through QtMultimedia (`PySide6-Addons`), not `winsound`
  - the five tones are CC0 sounds from Freesound; the owner picks them by listening
  - copying an uploaded tone into app data moves to 09
- 2026-12-14: approved by the owner (`/opsx:apply`); implementation on `feat/08-reminder-handlers` by a Sonnet subagent, reviewed by the planner. PR #13 merged (`f4a31ae`); task 1.1 done.
- 2026-12-14: tasks 1.2, 1.3, 2.1 and 3.1 done by the Sonnet subagent and reviewed by the planner (pytest 989 passed, ruff clean, spike `--smoke` ok). `PySide6-Addons` 6.12.1 adds 101.10 MB and ships FFmpeg DLLs whose licence the installed files do not state (`spike.md`; for change 11). Mock variant B corrected by the planner (N at its maximum is 6% at a live level of 7%). Waiting for the owner: 1.4–1.6 (spike on Windows 10), 2.2 (tone choice), 3.2 (dialog design).
- 2026-12-14: owner decisions after the first spike run and the design review:
  - **Dialog:** the owner's mock `design/reminder_modal_dialog/reminder_modal_dialog.html` replaces the stepper of `code.html` (gate 3.2 approved). The bottom row shows "Remind again" and "Got it"; "Remind again" opens the choices and hides "Got it". A switch chooses minutes (default; 1, 2, 5, 10, 15 min) or levels (3%, 5%, 10%, 15%, below the live level). Reason: earbuds often report in 10% steps, so a follow-up a few percent lower may only fire near empty.
  - **Timed follow-up built in 08** (D12). It replaces the "not a time-based snooze" part of ADR 0025 (ADR 0026). Dropped on disconnect, on a charge above the threshold, when a later reminder fires, when another device is tracked, and on quit; not saved. One pending follow-up per device across both kinds (both refinements approved by the owner).
  - **Spike 1.5, first result:** the first play of a 24-bit WAV reached the headset in 125 ms. A timing bug in the spike (clock started after `setSource`) showed false delays of 6–10 s on later plays; fixed by the planner, not yet re-run.
  - **Tones:** the owner downloaded six Freesound files; four are CC0, two are CC-BY 4.0 (`tones.md`). Slot mapping, the alarm and the CC-BY question are open (task 2.2).
  - **Tones, final (later on 2026-12-14):** seven CC0 tones: chime (default), synth, marimba, bird, ethereal, hum and chord (`tones.md`). The CC-BY files and the planner's CC0 alternatives are rejected; no alarm. Ethereal is cut to 3.0 s with a fade-out. Recorded in `assets/LICENSES.md` (task 2.3).

- 2026-12-14: groups 4 and 5 done by the Sonnet subagent, reviewed by the planner. New: `adr/0026-reminder-handlers.md` (0007 and 0013 amended, 0025 partly superseded), ROADMAP.md, CLAUDE.md and design/README.md updated, with "Pending:" lines for the spike results and the tone choice (filled at 1.7 and 2.3). Engine: `TimedFollowUp`, `evaluate_timed`, `Reminder.after_min`; service: `remind_again_after`. Deviation from D12, accepted: `_evaluate_reminder` reads the clock only while a timed follow-up is pending (reading it on every poll would consume the ticking clock in existing tests; behaviour is the same). Every reminder-rules delta scenario has a test (5.3). pytest 1030 passed, 1 failed: `test_repo_assets_have_no_problems`, caused by the untracked `assets/sounds/` (task 2.3). Ruff clean. Spike 1.4 F4 passes (Tab moves focus; the spike logs the key on the control being left).

- 2026-12-14: spike 1.4–1.6 run by the owner on Windows 10. Dialog focus (D5), audio output switching (D3) and the toast (D4) work; the mouse-only fallback is not needed. The toast header names the process ("Python" from source), noted for change 11. Summary in `spike.md` 1.7; waiting for the owner's approval of gate 1.7. Groups 6–8 started at the owner's request before the gate, because they do not depend on the spike results.

- 2026-12-14: groups 6–8 done by the Sonnet subagent, reviewed by the planner:
  - poller: `reminderFired`, `_run_serial`, `remind_again`, `remind_again_after` with a poll at the due time
  - `ui/reminder_actions.py`, `TrayController.show_message`, `ui/tones.py` with placeholder tone ids until task 2.3

  Deviation, accepted: `Poller` takes an injectable `now` (default UTC now, the same as the service's default clock), because the service's clock is private. Untranslated English gives "after 1 min" and "after 10 min", which reads correctly.

  Checks: pytest 1078 passed and 1 failed (the known `assets/sounds/`); ruff clean.

  Found, out of scope: `tests/test_poller.py::test_the_schedule_runs_in_order_once` is flaky on clean `HEAD` too (2 of 8 runs failed; its gap assertion is 65 ms against a 70 ms offset). It needs its own change.

- 2026-12-14: gate 1.7 approved by the owner; groups 9 and 10 start. Task 6.3 (the flaky schedule test, owner: fix it in this change) done with `perf_counter`. Tones final (see the earlier Status entry and D3).

- 2026-12-14: groups 9 and 10 done by the Sonnet subagent, reviewed by the planner. New: `ui/reminder_dialog.py`, `ui/qml/ReminderDialog.qml`, `ui/qml/DialogButton.qml` (one button component for the dialog's five looks), wiring in `app.py` (the poller gets the run's clock as `now`). Decisions accepted: the offers use the last snapshot's tracked entry (nothing is offered before the first snapshot); `offersChanged` fires only on a real change, so keyboard focus survives polls; focus is parked on an inert item on show and activation, so a stray Enter presses nothing; the card is `popupCardWidth` (380 px, the mock has 400) and the back control is a "×" glyph (no close icon in `assets/icons`). Review fix by the planner: the dialog's own copy of the three reminder texts (a second translation context) is replaced by the shared `reminder_actions.reminder_text`, which the toast also uses. Not verifiable offscreen: shadow and icons render only on a real GPU backend; click-to-activate, Tab and Esc on Windows 10 are owner checks 11.1–11.3.

- 2026-12-14: owner decision after hardware check 11.2: the level mode of "Remind again" changes. Level choices are the live level minus 10, 20 and 30, kept only above the reminder's `floor` (the highest rule threshold below its level, 0 if none) and at least 1%; the mode switch shows whenever minutes are offered, and its levels segment is disabled when no choice is left. `Reminder.suggested` and `suggested_remind_again` are replaced by `Reminder.floor` and `lower_rule_floor`; the engine still accepts any follow-up N from 1 to level - 1. Applied by a Sonnet subagent from closed instructions; the planner reviews the diff.

- 2026-12-14: planner review of the level-choice change: engine and dialog logic match the decision. Fixes: the disabled look uses a new token `disabled_opacity` (0.38, `tokens.py` and `design/budbattery_design_system.md`) instead of a literal; the proposal's level wording updated. pytest 1135 passed, ruff clean, the change validates.

- 2026-12-15: code review (`/code-review high`), 6 findings fixed by a Sonnet subagent with the owner's approval (tasks 12.1).

## Context

Motivation and scope: [proposal.md](proposal.md). Required behaviour: [specs/reminder-handlers/spec.md](specs/reminder-handlers/spec.md), [specs/app-runtime/spec.md](specs/app-runtime/spec.md).

Current state (branch `feat/07-reminder-rules-engine` at `3addc30`, change 07 archived):
- `DeviceService.poll()` returns a `Snapshot` whose `reminder` is set only on the poll that fired it (`service.py` `_publish`). `remind_again(reminder, level)` saves under the service lock. It returns False for a MAC that is no longer tracked, and raises `ValueError` for N outside 1..`reminder.level - 1` (`service.py` lines 186–206).
- `Poller._deliver` (`poller.py`) drops a snapshot whose `seq` is older than the last one it passed on. That can drop a reminder (ADR 0025, Consequences).
- `Poller.track` runs `service.track` on a chain of short threads; `wait()` joins them at quit.
- `Reminder` carries the MAC, threshold, level, actions, tone (`None` = default), follow-up flag, `floor` (the highest rule threshold below the level, 0 if none) and `rearm_above` (`reminders.py`). It carries no device name.
- `TrayController` owns the `QSystemTrayIcon` (`ui/tray.py` line 159).
- The popup is loaded with `engine.load(...)` and takes `engine.rootObjects()[0]` (`ui/popup.py` `load`). Its controller reaches QML through a singleton registration, a pattern that already exists twice (ROADMAP `popup-cleanups`).
- The venv has `PySide6-Essentials` 6.12.1 only; `from PySide6 import QtMultimedia` fails.
- Level colours come from `tokens.level_status`: 31% and up is healthy, 16–30% warning, 15% and below critical.

## Goals / Non-Goals

**Goals:**
- Each action kind is one handler behind one registry, so adding a kind (for example change 15's connection toast) touches only the registry and its handler.
- No handler decides anything the engine already decided: no thresholds and no timing in the UI layer. The timed follow-up's due time and firing live in the engine and the service (D12); the UI only offers the choices.
- Decisions that depend on Windows (no-activation dialog, audio output, toast) are checked on the owner's machine before the code that relies on them.

**Non-Goals:**
- No rule editing, tone preview or upload (09). The tone catalog only exposes ids and display names, which 09 will reuse.
- No changes to `config.py`: the timed follow-up is not saved.
- No volume setting, no repeating alarm, no timer that fires without a poll.
- No memory of the last "Remind again" mode.

## Decisions

### D1. Reminders get their own signal, never lost to the snapshot order check

- `Poller` gains `reminderFired = Signal(object)`. `_deliver` (UI thread) emits the snapshot first when it is newer than the last one passed on, then the reminder whenever `snapshot.reminder` is set and the poller is not stopped; a dropped snapshot's reminder is still passed on (review finding, 2026-12-15).
- Exactly once: each poll's snapshot passes through `_deliver` once, and only poll snapshots carry a reminder (spec "Poll step and snapshot").
- The signal carries the snapshot, not just the `Reminder`, so handlers get the device name from the same scan (`snapshot.tracked`).
- Alternatives rejected:
  - Passing older snapshots on: the popup would show stale state.
  - Copying the reminder onto the next snapshot: that needs state in the poller, and the next snapshot may come much later.
  - A queue in the service: a second channel to the UI for one field.

### D2. Registry: `ui/reminder_actions.py`

```python
Handler = Callable[[Reminder, str], None]   # (reminder, device name)

class ReminderActions:
    def __init__(self, handlers: Mapping[Action, Handler]) -> None: ...
    def on_reminder(self, snapshot: Snapshot) -> None: ...
```

- `on_reminder` takes the device name from `snapshot.tracked` when its MAC matches, and otherwise uses the MAC. It runs the handlers in `Action` declaration order (tone, dialog, toast), each in its own `try`, with `log.exception` on failure. An action without a handler gets `log.warning`.
- The mapping is built in `app.py`. A new action kind is one `Action` member (engine), one handler and one mapping entry.
- Handlers are plain callables, not classes behind a protocol, because each one is a method of an object that already exists (player, tray, dialog). A protocol adds nothing yet (YAGNI).
- The toast's text function `toast_text(reminder, name) -> (title, body)` lives here too. It is pure and tested. Wording is in the spec, "Toast":
  - title `%1 — %2%`, matching the tooltip
  - body `Your %1% reminder`; for a level follow-up `Reminding you again at %1%`; for a timed follow-up `Reminding you again after %n min` (`%n` plural form)
- Why a module: the registry is the extension point the roadmap asks for, and it is the only place that knows all action kinds.

### D3. Tones: `ui/tones.py` (catalog and player)

- **Catalog:** `SHIPPED: tuple[Tone, ...]`, where `Tone` has an id, a file name and a display name. Display names are translated only where they are shown (09). Planned ids:
  - `chime` (`chime.wav`, the default)
  - `synth` (`synth.ogg`)
  - `marimba` (`marimba.wav`)
  - `bird` (`bird.ogg`)
  - `ethereal` (`ethereal.wav`)
  - `hum` (`hum.wav`)
  - `chord` (`chord.flac`)

  Ids, files and `DEFAULT_TONE = "chime"` are the owner's choice at the listening gate (task 2.2, 2026-12-14).
- **Custom ids** take the form `custom/<file name>` and resolve to `%APPDATA%\budbattery\tones\<file name>`. 09 creates the files. A name containing a path separator, `..` or a drive is invalid and is treated as missing, so a config edit cannot point the player outside that folder.
- **Pure resolver:** `resolve(tone_id, assets_dir, custom_dir) -> Path | None`. It returns `None` for an unknown id and for a missing file, and is unit-tested without Qt.
- **Player:** `TonePlayer(QObject)` holds one `QMediaPlayer` and one `QAudioOutput`, on the UI thread. `play(tone_id)`:
  1. resolves the id, falling back to the default with a warning
  2. sets the audio output to `QMediaDevices.defaultAudioOutput()`
  3. calls `setSource` and `play()`

  A tone that is still playing is replaced. `errorOccurred` on a non-default tone logs a warning and plays the default once. An error on the default tone is logged, with no retry.
- **Why the output is set on every play:** a `QAudioOutput` keeps the device it was created with. The headphones become the default output when they connect, which is exactly when reminders fire. The spike checks this (task 1.5).
- **Volume** is 1.0, so the Windows mixer controls loudness. The tones are loudness-matched when they are prepared (D8).
- **Alternative rejected by the owner:** `winsound`, which plays WAV only and cannot be stopped per sound.

### D4. Toast through the tray icon

- `TrayController.show_message(title, body)` calls `QSystemTrayIcon.showMessage(title, body, self._tray.icon(), 10_000)`. Using the tray's current icon shows the level tile in the notification.
- The handler is `lambda r, name: tray.show_message(*toast_text(r, name))`.
- Windows Focus Assist may suppress the notification. This is accepted, because the tone and dialog actions exist for that case. The spike records whether Windows plays its own sound with the notification (task 1.6).

### D5. Dialog window: no activation until clicked

- `ui/qml/ReminderDialog.qml` is a `Window` with these flags:
  - `Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint`: no taskbar button; corners and shadow are drawn as in the popup (ADR 0020)
  - `Qt.WindowStaysOnTopHint`
  - `Qt.WindowDoesNotAcceptFocus`, which sets `WS_EX_NOACTIVATE` on Windows: showing it does not take focus from the game or call window
- **Keyboard after a click:** a press anywhere in the dialog calls the controller's `activateForKeyboard()`. It clears `WindowDoesNotAcceptFocus` and calls `requestActivate()`. The spike checks that clearing the flag at runtime works on Windows 10 (task 1.4).
  - **Fallback**, if it does not: the dialog stays mouse-only. That changes the spec ("Keyboard use after activation"), so it goes back to the owner.
- **"Modal" here** means the dialog must be answered and stays on top. The app has no other window to block, and the popup can still be opened.
- **Answering:**
  - Esc (once active) and Alt+F4 act as "Got it".
  - Focus loss does nothing.
  - On quit the dialog closes without an answer, which is the same as "Got it".
- **Position:** centred in the primary screen's available area, so it is not missed. The owner kept it at the design gate (2026-12-14).
- **Loading:** built with `QQmlComponent(engine, url).createWithInitialProperties({"controller": ...})` in the popup's engine, once, when the first dialog reminder arrives. Later reminders reuse the window.
  - Why not `engine.load`: that would add a second root to `rootObjects()`, and the popup relies on `roots[0]`.
  - Why not a singleton: it would be a third copy of the registration code (ROADMAP `popup-cleanups`).
  - Tokens come from the existing `Theme` singleton, so the dialog follows the app theme live (spec "Dialog theme and text").

### D6. Dialog controller and view model: `ui/reminder_dialog.py`

Layout and flow follow the owner's mock (Status, 2026-12-14). The mock's subtitle "~45 min left · Chime Warm" becomes the reminder text ("Your 15% reminder", "Reminding you again"); time left is non-MVP and the tone name is not shown.

- **Pure functions:**
  - `MINUTE_CHOICES = (1, 2, 5, 10, 15)`, `LEVEL_STEPS = (10, 20, 30)`
  - `offers_minutes(reminder, tracked: DeviceEntry | None) -> bool`: the tracked device has the reminder's MAC and is connected.
  - `level_choices(reminder, tracked, live: int) -> tuple[int, ...]`: empty when `offers_minutes` is False; otherwise `min(reminder.level, live)` minus each of `LEVEL_STEPS`, keeping a target only if it is above `reminder.floor` and at least 1 (descending: 30, 20, 10 at 40%).
- **`live`** is the lowest level seen while the dialog is open. It starts at `reminder.level` and is lowered by each snapshot whose tracked device is in S1 with the reminder's MAC. A rise does not raise it: the follow-up is dropped on charge anyway (ADR 0025), and a bound that only goes down is simpler to reason about. Snapshots in S2 or S4 keep it. Any snapshot updates the "tracked and connected" check; when nothing is offered any more, the dialog returns to the first step.
- **`ReminderDialogController(QObject)`:**
  - properties for QML: `deviceName`, `level`, `status` (from `level_status`), `reminderText`, `offerMinutes`, `levelChoices` (list of int), `levelsOffered` (level choices non-empty; enables the levels segment), `showModeSwitch` (= `offerMinutes`, so the switch is shown whenever minutes are offered), `choosing` (second step shown), `mode` (`"minutes"` or `"levels"`; starts at minutes, or at levels when minutes are not offered; `setMode("levels")` without a choice is ignored and logged, and losing the last choice in levels mode switches to minutes)
  - slots: `openChoices`, `back`, `setMode`, `chooseMinutes(int)`, `chooseLevel(int)`, `gotIt`, `activateForKeyboard`
  - signals: `remindAgainRequested(object, int)` (level), `remindAfterRequested(object, int)` (minutes)
  - `show(reminder, name)` is the dialog handler, and `on_snapshot(snapshot)` updates `live` and the offers
  - texts are built in Python with `QCoreApplication.translate` and `fill()`, like `popup_view.py`; the reminder text is `reminder_actions.reminder_text`, the same string as the toast body (one translation); QML-only labels use `qsTr`
- **Answers:** `chooseMinutes` and `chooseLevel` emit their signal and close the window at once (spec "Remind again answer"). A value not in the current offer is ignored and logged. A newer reminder (spec "Second reminder while open") replaces `reminder`, resets `live`, returns to the first step and keeps the window open.
- **Keys** (once active): Esc in the second step calls `back`; Esc in the first step calls `gotIt`.

### D7. `remind_again` on the worker-thread chain

- `Poller._run_serial(name, work)` takes over the chain that `track` uses today: each thread joins the one before it, and the list is pruned on every call. `track` and the new slots `remind_again(reminder, n)` and `remind_again_after(reminder, minutes)` all use it.
- So a selection followed by "Remind again" runs in click order. If the device was switched, the service refuses the request and logs it, which is the spec case "Device switched meanwhile".
- `remind_again` emits no snapshot (the service publishes none, change 07 D5). It catches and logs `ValueError` and any other exception. After `stop()` it does nothing.
- `wait()` keeps joining every thread in the chain, so a pending save finishes before `service.close()`, as with `track`.
- `remind_again_after` also clears a saved level follow-up (D12), so it saves too and needs the thread for the same reason.

### D8. Shipped tones from Freesound (CC0)

- **Candidates:** a candidates file in the change (`tones.md`) lists 2–3 Freesound sounds per slot. Each has a link and is filtered to licence "Creative Commons 0".
- **Picking:** the owner listens and picks 5, plus the default.
- **Downloading:** needs a Freesound login, so the owner downloads the originals and puts them in a local folder outside the repo. Claude never signs in.
- **Recording:** for each file, the licence shown on its page is checked to be CC0 and recorded in `assets/LICENSES.md` (path, kind `tone`, author, source URL, CC0, attribution no, date) before the file is added.
- **Targets:** at most 4 s and roughly the same loudness. Trimming, fading and level changes are allowed under CC0 and are noted in the row.
- **Tool:** the owner chooses the editing tool when one is needed. Claude does not install one without asking.
- **Format:** WAV, OGG or FLAC as downloaded, whichever the spike shows QMediaPlayer playing.
- CC0 needs no licence text shipped (spec `asset-licensing`, "Licence texts ship with the assets", covers OFL, Apache and MIT only).

### D9. Dependency

- **`pyproject.toml`:** `dependencies = ["PySide6-Essentials>=6.8", "PySide6-Addons>=6.8"]`. The lock must resolve both to the same version (6.12.1 today); task 1.2 checks `uv.lock`.
- **Only QtMultimedia is imported** from Addons.
- **Packaging (11):**
  - must bundle the multimedia plugin and its FFmpeg libraries
  - must add them to the LGPL handling it already owns for Qt (ROADMAP Hazards)
  - task 1.2 records the libraries' file names and licence for 11
- No other module may depend on Addons without a reason in its change.

### D10. Wiring (`app.py`)

```text
poller.reminderFired -> actions.on_reminder
poller.snapshot      -> dialog.on_snapshot
dialog.remindAgainRequested -> poller.remind_again
dialog.remindAfterRequested -> poller.remind_again_after
actions = ReminderActions({TONE: player.play_for, DIALOG: dialog.show, TOAST: toast})
```

- `player.play_for(reminder, name)` calls `play(reminder.tone)`.
- The dialog's QML is created on first use, in the popup's engine (D5).
- Shutdown order: close the dialog, stop the player, then the existing order.

### D11. Docs

- **`adr/0026-reminder-handlers.md`** records:
  - the timed follow-up (D12) and the dialog's two modes, which **supersede** ADR 0025's "not a time-based snooze" part (0025 gets "Partly superseded by 0026")
  - D1 (a separate reminder signal)
  - D3 and D9 (QtMultimedia via Addons, output device on every play, default-tone fallback)
  - D5 (no activation until clicked, centred position)
  - the dialog design moving from 00b to 08 and the upload copy moving to 09

  It marks 0007 and 0013 "Amended by 0026" and adds a row to `adr/README.md`.
- **ROADMAP.md:**
  - Status line for 08
  - 00b scope without the picker
  - 08 depends on 07, 04, 00 (not 00b)
  - 09 gains the upload copy and validation
  - Open question 2 answered
  - hazards: FFmpeg/LGPL for 11, the toast under Focus Assist, exclusive fullscreen
- **CLAUDE.md:**
  - the "Dialog buttons" bullet under Reminders: "Remind again" after minutes or at a level, the timed follow-up's rules
  - planned layout (`reminder_actions.py`, `tones.py`, `reminder_dialog.py`, `qml/ReminderDialog.qml`, `assets/tones/`)
  - Addons dependency
  - default tone
  - dialog designed in 08
- **ROADMAP.md** line "Dialog buttons" (decisions list) and **design/README.md** row "Dialog buttons": "Remind again" offers minutes or levels; no "Mute today". design/README.md also gets the "Moved to 00b" row without the picker, and a row naming `reminder_modal_dialog.html` as the dialog's source and the centred position.

### D12. Timed follow-up (engine, service, poller)

- **Engine (`reminders.py`, pure, no clock of its own):**
  - `TimedFollowUp(due: datetime, minutes: int, rearm_above: int, actions, tone)`, validated like `FollowUp` (`minutes` 1..60, `rearm_above` 1..99).
  - `Reminder` gains `after_min: int | None = None` as its last field, so change 07's positional construction stays valid. A timed follow-up's reminder has `follow_up=True`, `threshold=rearm_above` and `after_min=minutes`.
  - `evaluate_timed(timed, rules, mac, level, connected, now, fired: bool) -> tuple[TimedFollowUp | None, Reminder | None]`, in this order:
    1. `timed is None` → `(None, None)`
    2. not connected, or `fired` (another reminder fired in this poll) → dropped
    3. `level is None` → kept
    4. `level > rearm_above` → dropped
    5. `now >= due` → fires, with `floor = lower_rule_floor(level, rules)`, and is removed
    6. otherwise kept
- **Service (`service.py`):**
  - `self._timed: TimedFollowUp | None`, in memory only, for the tracked MAC. `track` of another MAC and `close` clear it.
  - `_evaluate_reminder` runs `evaluate` first, then `evaluate_timed(..., fired=reminder is not None)`; so at most one reminder per poll stays true. Drop and fire are logged like the level follow-up.
  - `remind_again_after(reminder, minutes) -> datetime | None`: under the lock; `None` and a log line for a MAC that is not tracked; `ValueError` for minutes outside 1..60. It sets `_timed` with `due = clock() + minutes`, clears a pending level follow-up and saves only if one was cleared, and returns `due`.
  - `remind_again` (level) also clears `_timed`.
  - The clock is the service's injected `clock` (UTC `datetime`), so tests use a fake clock.
- **Poller:** the slot `remind_again_after(reminder, minutes)` runs on the chain (D7). On a returned due time it emits an internal signal to the UI thread, which starts `QTimer.singleShot(due_delay_ms(due, now), self._on_due)`. `_on_due` calls `_start_or_queue`, which merges with a running poll: one plain poll (no follow-up schedule), delay rounded up plus 50 ms (review finding, 2026-12-15). After `stop()` the timer callback does nothing.
- **Why it fires on a poll, not on its own timer:** a reminder must come from a confirmed live level (spec "Only confirmed live values count"); a timer that plays the actions without a scan could fire for a device that was charged or disconnected meanwhile. Cost: if the poll at the due time has no live level, it fires at the next poll that has one, up to one poll interval late.
- **Why not saved:** a timer of at most 15 minutes in the UI (60 accepted) has no value across a restart, and saving it would need a config migration.
- **Alternatives rejected:**
  - A timed follow-up as a second field of `DeviceReminders`: that state is saved, and the clock would enter the saved config.
  - Converting minutes to a level from the drain rate: no drain estimate exists before change 14.

## Risks / Trade-offs

Pre-mortem: "08 shipped, and the owner missed a reminder or was annoyed by one. Why?"

- [The dialog takes focus on Windows 10 anyway, or cannot take it after a click] → Spike task 1.4 checks both before the dialog code is written. Fallback: mouse-only, with the owner's approval of a spec change.
- [The tone plays on the speakers after the headphones connected, or on no device] → The output is set on every play (D3). Spike task 1.5 checks it with the owner's headset.
- [The first `play()` is slow while FFmpeg starts, so the tone comes a second late] → Spike task 1.5 measures it. If it is over 1 s, the player loads the default tone at start.
- [The tone is painfully loud in the headphones during a call] → The tones are loudness-matched at the listening gate, and the owner judges them in the headset. The mixer controls the volume (D3).
- [Windows plays its own notification sound together with the tone] → Spike task 1.6 records it. If it does, the owner decides whether that is acceptable or the toast changes in a later change (Qt has no flag for it).
- [Focus Assist or exclusive-fullscreen games hide the toast or the dialog] → Accepted, and recorded as a hazard. The tone still plays.
- [A reminder for a device that was switched away shows a "Remind again" that the service refuses] → The button is hidden for a MAC other than the tracked one (D6), and the service also refuses it.
- [A late answer would make the follow-up fire at once] → Level choices only shrink with the live level (D6), and the service rejects N ≥ the fired level.
- [The timed follow-up fires late or not at all] → The poller polls at the due time (D12). If that poll has no live level, it fires at the next one, up to one poll interval late; accepted.
- [A timed follow-up fires after the level rose without a charge above the threshold] → It fires only at or below the rule's threshold, the same condition as the rule.
- [The system clock jumps (sleep, time sync)] → The due time is a wall-clock time from the service clock: after sleep it fires at the first poll with a live level. A backwards jump delays it. Accepted, because it is not saved and lasts at most 60 minutes.
- [Two pending follow-ups fire twice] → One pending follow-up per device across both kinds (D12).
- [A crafted `config.json` tone id points outside the tones folder] → The resolver rejects separators, `..` and drives (D3).
- [Addons makes the install and the exe much larger] → Accepted by the owner. Task 1.4 records the size for change 11.
- [The handlers raise during quit, or after the poller stopped] → `reminderFired` is not emitted after `stop()` (spec "Quit during a poll"). The dialog and the player close in `shutdown()`.

## Migration Plan

- `uv sync` installs `PySide6-Addons`. The config is not migrated, because 08 reads only what 07 writes.
- Rollback: revert the change. Saved follow-ups stay valid for 07's engine; timed follow-ups are never saved.

## Open Questions

- Which tones ship and which is the default: answered on 2026-12-14 (seven CC0 tones, chime default; D3).
- The dialog design: answered on 2026-12-14 (the owner's mock). Position stays centred.
- Whether CC-BY 4.0 sounds may ship with in-app attribution: moot for 08, the owner rejected both CC-BY files (2026-12-14). CLAUDE.md's CC-BY rule stays unconfirmed.
