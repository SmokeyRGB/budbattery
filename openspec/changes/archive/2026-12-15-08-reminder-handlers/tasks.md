# Tasks: 08-reminder-handlers

Legend:
- **[MANUAL – owner]** needs the owner's machine, headset or ears. Real device names and MACs stay in chat.
- **[GATE]** stops the work until the owner approves.

All MACs and names in code, tests and docs are synthetic (`02:00:00:00:00:NN`, "Example Buds").

Every group that changes code ends with `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` passing.

## 1. Branch, dependency and Windows spike (design D3, D4, D5, D9)

- [x] 1.1 After PR #13 is merged, create `feat/08-reminder-handlers` from an up-to-date main, and move the untracked `openspec/changes/08-reminder-handlers/` onto it. Verify:
  - `git branch --show-current` names the branch
  - `openspec/changes/archive/2026-12-14-07-reminder-rules-engine/` exists on it
- [x] 1.2 Add `PySide6-Addons>=6.8` to `pyproject.toml` `dependencies` and run `uv sync`. Verify:
  - `uv.lock` pins `pyside6-addons` and `pyside6-essentials` to the same version
  - `uv run python -c "from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput, QMediaDevices"` succeeds

  Record in `openspec/changes/08-reminder-handlers/spike.md`, for change 11:
  - the installed size of the Addons package
  - the file names of the FFmpeg libraries it ships
  - the licence those libraries state
- [x] 1.3 Write `spikes/reminder_handlers/spike.py` (not shipped). It is a QML window with D5's flags, a press handler that calls `activateForKeyboard`, and a "Got it" button. It also has a `QMediaPlayer` that plays a given file on `QMediaDevices.defaultAudioOutput()` and logs the time from `play()` to `PlayingState`, plus a tray icon whose `showMessage` uses its own icon. The script shows the window 5 s after start, without activation.

  Colours come from `tokens.py` (`tests/ui/test_no_literal_colours.py` also scans `spikes/`). Verify that `QT_QPA_PLATFORM=offscreen uv run python spikes/reminder_handlers/spike.py --smoke` starts and exits with code 0.
- [x] 1.4 **[MANUAL – owner]** Dialog focus (D5). Start the spike, then type in Notepad until the window appears, and keep typing, including Enter. Then click the window and press Tab and Enter. Record in `spike.md`:
  - whether the typing stayed in Notepad and the window stayed open
  - whether keyboard input worked after the click
- [x] 1.5 **[MANUAL – owner]** Audio (D3). With the headset connected (so it is the default output), play a WAV, an OGG, a FLAC and an MP3 file. Then disconnect and reconnect the headset while the spike runs, and play again. Record in `spike.md`:
  - which formats play
  - whether the sound followed the default output
  - the logged start delay of the first and a later play

  If the first play takes over 1 s, D3's "load the default tone at start" applies.
- [x] 1.6 **[MANUAL – owner]** Toast (D4). Trigger `showMessage`. Record in `spike.md`:
  - whether the notification appears, and with which icon
  - whether Windows plays its own sound with it
- [x] 1.7 **[GATE]** Sum up 1.4–1.6 in `spike.md`, and add a Status line to `design.md`. Replace the spike "Pending:" lines in `adr/0026-reminder-handlers.md` (Consequences) with the results.

  Fallbacks:
  - If 1.4 fails, propose the mouse-only fallback with its spec change.
  - If 1.5 fails, propose a fix or ask.

  The owner approves before group 6. Group 5 (engine, no Qt) does not depend on the spike and may start after group 4.

  1.5 partial result (2026-12-14): the first play of a 24-bit WAV reached the headset in 125 ms. The spike's later delays of 6–10 s were a timing bug (clock started after `setSource`), fixed by the planner; re-run 1.5 with the fixed spike.

  Done 2026-12-14: the owner approved the gate (`spike.md` 1.7). ADR 0026's spike lines were filled earlier.

## 2. Tones (design D8, spec "Shipped tones")

- [x] 2.1 Search Freesound for 2–3 candidates per slot (chime, second chime, bird, deep marimba-like, alarm), licence "Creative Commons 0" only, about 4 s or shorter. List them in `openspec/changes/08-reminder-handlers/tones.md` with link, author, duration, format and the licence shown on the sound's page. Verify that every listed page shows CC0. Use no Freesound account.
- [x] 2.2 **[MANUAL – owner]** Listen to the candidates. Then:
  - Done 2026-12-14: seven CC0 tones, chime (default), synth, marimba, bird, ethereal (h1), hum (h2) and chord (h3). The CC-BY files and the planner's CC0 alternatives are rejected; no alarm. Ethereal is cut to about 3 s with a fade-out (`tones.md`).
  - Owner's picks (2026-12-14): chime (default), synth, marimba and bird (`tones.md`). The CC-BY files are rejected and CC0 alternatives are listed. Open: the fifth slot or slots, and the alarm.
  - Status 2026-12-14: six files downloaded to `assets/sounds/` (untracked; must not be committed there). Four are CC0, two CC-BY 4.0 (`tones.md`). Open: which file fills which slot, an alarm (none yet), the default tone, and whether CC-BY may ship (design Open Questions). The files move to `assets/tones/<id>.<ext>` in 2.3 and `assets/sounds/` is removed.
  - Pick one per slot, and the default tone (suggestion: the first chime).
  - Download the originals (this needs the owner's Freesound login) into a folder outside the repo, and give its path.
  - Choose the editing tool, if trimming or level changes are needed.
- [x] 2.3 For each picked file, add its row to `assets/LICENSES.md` **before** adding the file: path `assets/tones/<id>.<ext>`, kind `tone`, author, source URL, `CC0-1.0`, attribution no, date, and any trim or level change. Then add the files to `assets/tones/`, at most 4 s each, roughly loudness-matched. Also update the "Planned" section of `assets/LICENSES.md`. Verify `uv run pytest tests/test_asset_licences.py` passes. `test_repo_assets_have_no_problems` fails on an unrecorded file (it fails today because of the untracked `assets/sounds/`). Replace the tone "Pending:" lines in `adr/0026-reminder-handlers.md`, `CLAUDE.md` (default tone) and `ROADMAP.md` (Status line and open question 2) with the owner's choice.
  Progress 2026-12-14 (planner): rows and a "Changes to the originals" note added to `assets/LICENSES.md` first, the "Planned" tones line removed; the seven files are in `assets/tones/` (`ethereal.wav` cut to 3.0 s, fade-out from 2.5 s; the others unchanged and at most 2.0 s); `tones.py` `SHIPPED` set, `DEFAULT_TONE = "chime"`; new test `test_every_shipped_tone_exists_in_the_repo`; the spec "Shipped tones", proposal, design D3, ADR 0026, CLAUDE.md and ROADMAP.md updated. The originals are in the planner's scratchpad, not in the repo.
  Done 2026-12-14: after the owner closed the spike, `assets/sounds/` was deleted; `tests/test_asset_licences.py` and `tests/ui/test_tones.py` pass (34 passed).

- [x] 2.4 **[MANUAL – owner]** Play the seven final files in `assets/tones/` in the headset with the spike player. Approve loudness and length, or name the files to change.
  - Done 2026-12-14: the owner approved all seven tones (loudness and length).

## 3. Dialog design (design D5, D6; moved from 00b)

- [x] 3.1 Update `design/reminder_modal_dialog/code.html` (superseded on 2026-12-14 by the owner's `reminder_modal_dialog.html`; see 3.2):
  - the "Remind again at N%" picker (proposed: a `−  7%  +` stepper beside the button), with default, hover, focus and disabled states
  - a rule reminder at 15%, a follow-up at 7%, and a dialog with only "Got it"
  - wording for every dialog text and for the toast (spec "Toast")
  - position (proposed: centred)
  - light and dark

  Remove the mock's tone-name subtitle unless the owner wants it. Verify the file opens in a browser, and that the top comment names change 08.
- [x] 3.2 **[GATE]** **[MANUAL – owner]** Approve the dialog design, the picker look, the position and the wording. Record the answers in `design.md` (Status, and D5 and D6 if they change) before group 9.
  - Done 2026-12-14: the owner's mock `reminder_modal_dialog.html` (two-step bottom row; minutes or levels) replaces the stepper; position centred; time-based follow-up added (D12). Recorded in design.md Status, D5, D6 and D12.
- [x] 3.3 Bring the mocks in line with the decision: in `reminder_modal_dialog.html`, replace the real brand name with "Example Buds", replace the subtitle "~45 min left · Chime Warm" with the reminder text ("Your 15% reminder"), and add a top comment naming change 08 and the level filter (14%: 3%, 5%, 10%). Mark `code.html` as superseded in its top comment, or delete it if the owner agrees. Verify `uv run pytest tests/test_repo_privacy.py tests/ui/test_no_literal_colours.py` passes.
  - Done 2026-12-14 (planner): "Example Buds" in both states; subtitles "Your 20% reminder" (18%) and "Your 10% reminder" (8%); top comment names change 08, the QML file and the level filter; `code.html` marked superseded (kept); design/README.md's dialog row updated.

## 4. Decision record and project docs (design D11)

- [x] 4.1 Write `adr/0026-reminder-handlers.md` per D11, using the results of groups 1–3. Add "Amended by 0026" lines to ADR 0007 and 0013, "Partly superseded by 0026" (the time-based snooze) to ADR 0025, and a row to `adr/README.md`. Verify every link between 0007, 0013, 0025, 0026 and the README resolves.
- [x] 4.2 Update ROADMAP.md:
  - Status line for 08
  - 00b's scope without the picker
  - 08's dependencies without 00b
  - 09 gains the upload copy and validation
  - Open question 2 answered with the owner's default tone
  - Hazards: FFmpeg/LGPL libraries for 11, the toast under Focus Assist, the dialog under exclusive fullscreen
- [x] 4.3 Update CLAUDE.md (the Reminders "Dialog buttons" bullet: minutes or levels, the timed follow-up's rules; planned layout, `PySide6-Addons`, default tone, dialog designed in 08), ROADMAP.md's "Dialog buttons" decision line, and design/README.md (the "Dialog buttons" row, the "Moved to 00b" row, a dialog row naming `reminder_modal_dialog.html`). Verify:
  - `grep -n -i "picker\|not a timer\|time-based snooze\|Snooze 30" design/README.md CLAUDE.md ROADMAP.md` shows no line that still puts the picker in 00b or forbids a time-based follow-up
  - `uv run pytest tests/test_repo_privacy.py` passes

## 5. Timed follow-up engine (`reminders.py`, `service.py`, design D12, spec reminder-rules)

- [x] 5.1 Add `TimedFollowUp`, `Reminder.after_min` (last field, default `None`) and `evaluate_timed` per D12. Verify with `tests/test_reminders.py` (plain values, no Qt):
  - validation: minutes 0 and 61, `rearm_above` 0 and 100 raise `ValueError`
  - each branch of D12's order: none, disconnected, `fired=True`, no level kept, charged above the threshold, not yet due, due and at or below (fires with `after_min`, `threshold=rearm_above`, `follow_up=True`, the floor), due exactly at `now == due`
  - "Due without a live level": kept, then fires at the next poll with a level
  - change 07's tests still pass unchanged (positional `Reminder` construction)
- [x] 5.2 Add the service side per D12: `_timed`, `remind_again_after`, the second step in `_evaluate_reminder`, clearing in `track` (other MAC), `close` and `remind_again`, and clearing a saved level follow-up in `remind_again_after`. Verify with `tests/test_service.py` using `FakeBackend`, a fake clock and the in-memory store:
  - "Valid request": due = clock + 10 min, the saved config holds no timed follow-up
  - "Replaces a level follow-up" (the saved follow-up is gone after one save) and "Replaces a timed follow-up" (level request clears `_timed`)
  - "Out of range" (0 and 61 raise `ValueError`, nothing changes) and "Device switched meanwhile" (returns `None`)
  - "Due and still low", "Not yet due", "Charged", "Disconnected", "Later reminder fires" (only the 10% rule fires; the timed follow-up is gone), "Restart" (a new service has none)
  - the log names a dropped and a fired timed follow-up
- [x] 5.3 Check the delta `specs/reminder-rules/spec.md` scenario by scenario against the tests of 5.1 and 5.2, and list any scenario without a test in `design.md` Status (expected: none).

## 6. Delivery and worker thread (`poller.py`, design D1, D7, spec app-runtime)

- [x] 6.1 Add `reminderFired = Signal(object)`, emitted in `_deliver` before the `seq` check when `snapshot.reminder` is set and the poller is not stopped. Verify with `tests/test_poller.py`:
  - "Selection during the firing poll": the reminder is emitted once, and `snapshot` is not emitted for the older snapshot
  - a snapshot without a reminder emits no `reminderFired`
  - "Quit during a poll": nothing is emitted after `stop()`
- [x] 6.2 Extract `_run_serial(name, work)` from `track`. Add the slots `remind_again(reminder, n)` and `remind_again_after(reminder, minutes)`, which call the service on the chain, log `ValueError` and other exceptions, emit no snapshot, and do nothing after `stop()`. On a returned due time, `remind_again_after` schedules `request_poll` at that time on the UI thread (D12). Verify with tests:
  - `track` then `remind_again` run in that order (a blocking fake service)
  - `wait()` joins a pending `remind_again`
  - an exception is logged and the poller keeps working
  - the existing `track` tests still pass
  - "Remind again during a slow save": the slot returns at once while the fake service blocks
  - "Due between regular polls": a due time 1 min ahead starts a poll then (fake service returning a due time; a short real `QTimer` interval or a patched delay)
  - "Quit before due": no poll after `stop()`

- [x] 6.3 Fix the flaky `test_the_schedule_runs_in_order_once` (owner, 2026-12-14: fix it in this change). Cause: on Windows `time.monotonic()` ticks in steps of about 15.6 ms, so a 70 ms gap measured as 62 ms (2 of 8 runs failed on clean `HEAD`). Fix: time the follow-up timer in the UI thread with `time.perf_counter()`. Sweep of the same defect: `TimedService.times` and the reference times of the two other schedule tests (one had a 20 ms margin) use `perf_counter` too. The remaining `monotonic` checks in `tests/` have margins of 1 s or more. Verified: the test passed 25 of 25 runs, and `tests/test_poller.py` passed 8 of 8.

## 7. Registry and toast (`ui/reminder_actions.py`, `ui/tray.py`, design D2, D4)

- [x] 7.1 Add `ReminderActions` and `toast_text` per D2. Verify with `tests/ui/test_reminder_actions.py`, using fake handlers:
  - "Default rule": only tone runs
  - "All three actions": order tone, dialog, toast
  - "Sound output fails": the dialog still runs, and the exception is logged
  - a missing handler is logged as a warning
  - the name comes from `snapshot.tracked`, or is the MAC when it does not match
  - `toast_text` for a rule (`Example Buds — 14%`, `Your 15% reminder`), a level follow-up (`Reminding you again at 7%`) and a timed follow-up (`Reminding you again after 10 min`, and the singular for 1 min)
- [x] 7.2 Add `TrayController.show_message(title, body)` per D4. Verify in `tests/ui/test_tray_controller.py` that it calls `showMessage` with the tray's current icon. `tests/ui/test_translatable.py` passes with the new strings.

## 8. Tones code (`ui/tones.py`, design D3)

- [x] 8.1 Add the catalog (`SHIPPED`, `DEFAULT_TONE` from 2.2) and `resolve(tone_id, assets_dir, custom_dir)`. Verify with `tests/ui/test_tones.py`:
  - every shipped id resolves to an existing file under `assets/tones/`
  - `None` resolves to the default
  - an unknown id gives `None`
  - `custom/x.wav` resolves under `custom_dir`
  - `custom/../x.wav`, `custom/a\b.wav` and `custom/C:x.wav` give `None`
  - a missing custom file gives `None`
- [x] 8.2 Add `TonePlayer` with an injectable media player and output for tests. Verify with a fake player:
  - "Named tone" plays the resolved file
  - "Default tone"
  - "Custom tone file deleted" plays the default, logs a warning naming the tone, and does not touch the rule
  - an `errorOccurred` on a non-default tone plays the default once
  - an error on the default only logs
  - a second `play` replaces the first
  - the output device is set from `QMediaDevices.defaultAudioOutput()` on every play

  If 1.5 measured over 1 s, also verify that the default tone is loaded at start.

## 9. Dialog (`ui/reminder_dialog.py`, `ui/qml/ReminderDialog.qml`, design D5, D6; needs gate 3.2)

- [x] 9.1 Add `offers_minutes`, `level_choices` and the `live` tracking per D6. Verify with `tests/ui/test_reminder_dialog.py`:
  - "Level choices at 14%" (3, 5, 10) and "Level drops while open" (9% → 3, 5)
  - a rise does not add choices back; S2 or S4 keep them
  - "Lower rule exists" (minutes only, no levels) and "No level choice left" (fired at 3%: minutes only)
  - another MAC tracked → nothing offered; "Device disconnects while open" → nothing offered
- [x] 9.2 Add `ReminderDialogController`. Verify with tests:
  - `show` sets name, level, status (`critical` at 14%) and the reminder text for a rule, a level follow-up and a timed follow-up
  - "First step" and "Open the choices" (`choosing`, `mode` = minutes); `back` returns; the mode switch is offered only when both modes are
  - "Second reminder while open" replaces the content and returns to the first step
  - `chooseMinutes(10)` emits `remindAfterRequested(reminder, 10)` and hides the window; `chooseLevel(5)` emits `remindAgainRequested(reminder, 5)` and hides it; a value not offered is ignored and logged
  - "Got it" emits nothing and hides it
  - losing the offer while choosing returns to the first step
  - `activateForKeyboard` clears `WindowDoesNotAcceptFocus`
- [x] 9.3 Write `ReminderDialog.qml` per the owner's mock (D6): D5's flags, theme tokens only, the two-step bottom row, the mode switch, and keyboard use once active (Tab, Enter or Space, Esc goes back in the choices and is "Got it" in the first step, visible focus). It is created with `QQmlComponent.createWithInitialProperties`. Verify:
  - an offscreen load test like `tests/ui/test_popup_qml.py` (it loads without QML warnings, and the flags include `WindowDoesNotAcceptFocus` and `WindowStaysOnTopHint`)
  - `tests/ui/test_no_literal_colours.py`, `test_no_literal_sizes.py` and `test_translatable.py` pass with the new files

- [x] 9.4 Owner decision 2026-12-14 (design Status): level choices are the live level minus 10, 20 and 30, above `Reminder.floor` and at least 1%; `Reminder.suggested` becomes `Reminder.floor` (`lower_rule_floor`); the mode switch shows whenever minutes are offered and the levels segment is disabled without a choice (`DialogButton` supports `enabled: false`). Verify with tests:
  - `tests/test_reminders.py`: `lower_rule_floor`; `evaluate` and `evaluate_timed` carry the floor
  - `tests/ui/test_reminder_dialog.py`: the four examples (40% with a 99% rule only, with 99% and 15%, 22% with 15%, 12% with none), a drop and a rise while open, another MAC or disconnected, `levelsOffered`, losing the last choice, an unoffered `chooseLevel`
  - `tests/ui/test_reminder_dialog_qml.py`: the disabled levels segment is visible, not clickable and skipped by Tab, without QML warnings

## 10. Wiring (`app.py`, design D10)

- [x] 10.1 Wire D10: player, dialog (created on first use in the popup's engine), registry, `reminderFired`, `snapshot → dialog.on_snapshot`, `remindAgainRequested → poller.remind_again` and `remindAfterRequested → poller.remind_again_after`. The shutdown order closes the dialog and stops the player. Verify with `tests/test_app.py` and a `FakeBackend` scan that fires the 15% rule:
  - the tone handler is called once
  - quitting with the dialog open exits cleanly with code 0

  Inject handlers only if the existing `run()` test hooks need it, and justify any new parameter in the diff.

## 11. Owner checks on hardware

Set a 99% rule with all three actions in `config.json`, as in change 07's check 7.2. Record the results in `openspec/changes/08-reminder-handlers/validation.md`.

- [x] 11.1 **[MANUAL – owner]** Start the app with the headset connected. Check:
  - the tone plays once in the headset
  - the notification appears with the expected title and text
  - the dialog appears without taking focus while typing in another window
- [x] 11.2 **[MANUAL – owner]** Click "Remind again", switch to levels (at 40% with only the 99% rule the levels are 30%, 20% and 10%) and choose a level. Check that `config.json` holds the follow-up at that level, and that the log has "follow-up set at N%".
- [x] 11.3 **[MANUAL – owner]** Trigger again by editing the rule. Choose "Got it" and check that no follow-up is stored. Switch the Windows app theme while the dialog is open and check that it follows.
- [x] 11.4 **[MANUAL – owner]** Rename `assets/tones/<default file>` to something else, restart with a rule that names another tone that is also missing, and confirm the log warning. Restore the file afterwards. (This covers "Missing tone falls back" end to end; the unit tests cover the rest.)
- [x] 11.5 **[MANUAL – owner]** With the 99% rule, choose "Remind again" → "1 min". Check that the tone (and the other actions) come again about 1 minute later, with the toast text "Reminding you again after 1 min", and that `config.json` holds no follow-up. Then set "1 min" again and disconnect the headset before it is due: nothing fires, and the log says the timed follow-up was dropped.

## 12. Review

- [x] 12.1 Run `/code-review high` on the branch. Fix findings only with the owner's approval, sweep the whole defect class for each, and name the sweep in the commit message. Update `design.md` Status with the outcome.
  - Review 2026-12-15 (`/code-review high`): 6 findings, all fixed with the owner's approval:
    1. session-end save kept the timed follow-up (sweep: `close()` is the only cleanup on the session-end path);
    2. snapshot before reminder (sweep: covers the toast icon and the dialog's first offers);
    3. dialog releases the engine (sweep: the popup holds no engine reference);
    4. due poll is one plain poll, rounded up (sweep: the only delayed timer in `poller.py`);
    5. hover opacity token (sweep: no literal opacity left in QML);
    6. seven tones in the ADR index and ROADMAP (sweep: grep for "five tones/five shipped").

## Workflow follow-up

- Commit only when the owner asks. Push and open the PR only with the owner's explicit yes.
- Archive the change on its branch and push it into the open PR before merge (owner's standing practice for this project).
- The owner merges.
