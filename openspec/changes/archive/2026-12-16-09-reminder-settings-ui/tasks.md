# Tasks: 09-reminder-settings-ui

Legend:
- **[MANUAL – owner]** needs the owner's machine, headset or ears. Real device names and MACs stay in chat.
- **[GATE]** stops the work until the owner approves.

All MACs and names in code, tests and docs are synthetic (`02:00:00:00:00:NN`, "Example Buds", "Example Headset"). Test audio files are generated in temporary folders by the tests; none are committed.

Every group that changes code ends with `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` passing.

## 1. Branch and Windows probe (design D6, Risks)

- [x] 1.1 Create `feat/09-reminder-settings-ui` from an up-to-date main (PR #14 is merged at `f0c8ee7`) and move the untracked `openspec/changes/09-reminder-settings-ui/` onto it. Verify: `git status` shows only the change folder as new, and `openspec validate 09-reminder-settings-ui --strict` passes.
- [x] 1.2 Write `spikes/tone_probe/probe.py` (not shipped). It takes file paths and, for each one, loads it into a fresh `QMediaPlayer` and logs the media status sequence, `duration()` at `LoadedMedia`, any later `durationChanged`, errors, and the time to the result (5 s timeout). It also has a `--pick` option that opens `QFileDialog.getOpenFileName` with D6's filter and prints the result. Verify: `uv run python spikes/tone_probe/probe.py assets/tones/*` prints a duration of 4 s or less for each of the seven shipped tones.
- [x] 1.3 **[MANUAL – owner]** Run the probe on one file the owner picks of each format: WAV, OGG, FLAC and MP3 (a VBR MP3 if one is at hand). Also run it on a text file renamed to `.wav` and on an audio file longer than 5 s. Run `--pick` once. Record in `openspec/changes/09-reminder-settings-ui/spike.md` (file names generic, no personal paths):
  - each format's duration at `LoadedMedia` and whether it was 0
  - the result for the damaged file
  - whether the native picker opened, with its filter
- [x] 1.4 **[GATE]** Sum up 1.3 in `spike.md` and in design.md Status. If any format reports no duration, apply the D6 fallback named under Risks, or drop that format from the filter and take the choice back to the owner before group 5.

## 2. Reminder screens design (from 00b; design D7)

- [x] 2.1 Mock of a single Settings window with a Reminders section in `design/settings/code.html` (Sonnet subagent). Superseded on 2026-12-15: the owner chose two windows and supplied `design/settings/reminder_settings.html`; `code.html` was deleted (design Status).
- [x] 2.2 Segmented control, toggle chip and radio row states in `design/components/code.html` (from 00b). The chip and radio row are used by 09; the segmented control is built by change 10.
- [x] 2.3 **[GATE]** **[MANUAL – owner]** Approve `design/settings/reminder_settings.html` as changed by the planner on 2026-12-15 (design Status) and the revised proposal, specs, design and tasks. Verify: the owner's approval is recorded in design.md Status, and `uv run pytest tests/test_repo_privacy.py tests/ui/test_no_literal_colours.py` passes with the mock.

## 3. Decision record and project docs (design D9)

- [x] 3.1 Write `adr/0027-reminder-settings.md` per D9, using the answers from 1.4 and 2.3. Add "Amended by 0027" to ADR 0025 and a row to `adr/README.md`. Verify: every link between 0025, 0027 and the README resolves.
- [x] 3.2 Update ROADMAP.md, CLAUDE.md and design/README.md per D9 (00b merged into 09; the Reminders window; row 10 gains the Settings window, the popup gear, the tray menu item with icons, and the segmented control; the tones-folder hazard; the 5 s and 5 MB limits; the `settings/` mocks). Verify: `grep -n "00b" ROADMAP.md CLAUDE.md design/README.md` shows no 00b work left open, `grep -n "code.html" design/README.md` lists no `settings/code.html`, and `uv run pytest tests/test_repo_privacy.py` passes.
- [x] 3.3 After check 9.4 (design D9, first bullet): add the frameless window (D10) and deleting uploaded tones (D11) to `adr/0027-reminder-settings.md`. In CLAUDE.md, name the Reminders window as drawn by the app. In ROADMAP.md, drop the tones-folder hazard, note in row 10 that the Settings window should match the Reminders window's frame, and add "themed scroll bar in the popup" to `popup-cleanups`. In design/README.md, the Reminders row: own frame, title bar, resizing, delete for uploaded tones. Verify: `uv run pytest tests/test_repo_privacy.py` passes and the links in ADR 0027 resolve.

## 4. Engine, service and poller (design D1, D2; spec reminder-rules)

- [x] 4.1 Add `RuleEdit`, `apply_edit` and `replace_rules` to `reminders.py` per D1. Verify with `tests/test_reminders.py` (plain values, no Qt):
  - each of add, change and remove
  - `ValueError` for a missing `old_level`, an empty edit and a duplicate level
  - fired flags kept for surviving levels and dropped for changed ones
  - the follow-up kept or dropped by `rearm_above`
  - an empty list is accepted
- [x] 4.2 Add `Snapshot.rules` and `DeviceService.edit_rules` per D2. Verify with `tests/test_service.py` (`FakeBackend`, fake clock, in-memory store):
  - an edit is saved and in the returned snapshot
  - an edit for an untracked MAC returns `None` and changes nothing
  - `ValueError` changes nothing
  - the timed follow-up is dropped only when its rule is gone
  - a fired rule whose tone changed does not fire at the next poll at 12%
  - a rule changed from 15% to 20% fires at the next poll at 12%
  - a 40% rule added at 35% fires at the next poll
  - `rules` before the first scan, with nothing tracked, and for a device with no entry (`DEFAULT_RULES`)
- [x] 4.3 Add the `Poller.edit_rules(mac, edit)` slot per D2. Verify with `tests/test_poller.py`:
  - it runs after a `track` requested before it (click order)
  - its snapshot is delivered
  - `ValueError` and other exceptions are logged and emit nothing
  - nothing runs after `stop()`
  - the UI thread does not wait during a slow save (the app-runtime scenario "Rule edit during a slow scan")
- [x] 4.4 Check the delta `specs/reminder-rules/spec.md` scenario by scenario against the tests of 4.1–4.3 and list any scenario without a test in design.md Status (expected: none).

## 5. Tone catalog and uploads (design D5, D6; spec custom-tones; needs gate 1.4)

- [x] 5.1 Add `display_name` and `list_custom` to `ui/tones.py` per D5. Mark the shipped names with `QT_TRANSLATE_NOOP`. Verify with `tests/ui/test_tones.py`:
  - shipped, default (`None`), custom, missing custom and unknown ids
  - `list_custom` skips `.upload-*` files and other extensions, and sorts case-insensitively

  `tests/ui/test_translatable.py` must pass.
- [x] 5.2 Add the naming of D6a to `ui/custom_tones.py` as a pure function over a folder. Verify with tests in a temporary folder:
  - the forbidden characters and `..`, a reserved stem, an empty stem, trailing dots
  - `doorbell (2).wav` for a different file of the same name
  - reuse of an identical file
  - every result passes `tones.resolve`
- [x] 5.3 Add the upload flow of D6 with an injectable picker and probe, and the copy on a worker thread. Verify with tests, using generated WAV files and a fake probe:
  - each rejection reason with its D6b title and message (values rounded up: 5,001 ms gives "5.1 s"), with nothing left in the tones folder
  - exactly 5,242,880 bytes and 5,000 ms are accepted
  - a copy failure (read-only folder) is rejected
  - a left-over `.upload-*` file is deleted by the next upload
  - the original file is unchanged
  - the UI thread is not blocked during a slow copy (fake copy with a delay)
- [x] 5.4 Add the real `QMediaPlayer` probe (D6 step 4) with the fallback chosen at gate 1.4. Verify with a generated 1 s and a 6 s WAV through the real probe: 1,000 ms (±50) and "too long". Also verify that a text file named `.wav` is rejected as not playable within the 5 s timeout.
- [x] 5.5 Add `TonePlayer.release()` (stop, `setSource(QUrl())`) and `ToneUploader.delete(tone_id)` per D11: the delete runs on a worker thread, emits `deleted(tone_id)` or `deleteFailed(file_name)`, shares the busy guard with uploads, and refuses shipped ids and unsafe names. Verify with tests: the file is gone and `deleted` is emitted; a locked or missing file gives `deleteFailed` (fake remove raising `OSError`); a delete while an upload runs is ignored; `release` stops and clears the source (fake player); the UI thread is not blocked.

## 6. Assets and tokens (design D7, D9; spec asset-licensing)

- [x] 6.1 Add the rows for `notifications`, `notifications_off`, `add`, `remove`, `edit`, `delete`, `play_arrow`, `upload_file`, `warning`, `volume_up` and `dialogs` (Material Symbols, Apache 2.0) to `assets/LICENSES.md` **before** adding the SVGs to `assets/icons/`, in the same form as the existing icons. Verify: `uv run pytest tests/test_asset_licences.py` passes.
- [x] 6.2 Add `reminders_window_width` and `level_field_width` (D7) to `design/budbattery_design_system.md` and `ui/tokens.py`, and expose them through the QML theme. Verify: `uv run pytest tests/ui/test_tokens.py tests/ui/test_theme.py` passes.
- [x] 6.3 Add `minimize` and `close` (Material Symbols, Apache 2.0) with their `assets/LICENSES.md` rows first, as in 6.1. Add the tokens `reminders_window_min_width` (400 px) and a scroll bar width (D10) to the design system document and `tokens.py`. Verify: `uv run pytest tests/test_asset_licences.py tests/ui/test_tokens.py tests/ui/test_theme.py` passes.

## 7. Reminders window (design D3, D4, D7; spec reminder-settings; needs gate 2.3)

- [x] 7.1 Add the pure helpers of D4 to `ui/reminders_window.py`: `rule_rows` and the editor checks with the exact texts of the spec. Verify with `tests/ui/test_reminders_window_view.py`:
  - the order (highest first)
  - status per level (15 critical, 20 warning, 40 healthy)
  - the actions text order, and "No tone" without the tone action
  - the missing-tone mark
  - each check message and the order of the checks
- [x] 7.2 Add `RemindersWindowController` per D3 and D4: the window is created on the first `open`; the controller keeps the last snapshot and holds the editor state; Save and delete emit `editRequested`; the upload states come from 5.3; "Preview" calls `TonePlayer.play`. Verify with tests and a fake engine or offscreen QML:
  - a second `open` reuses the window
  - one editor at a time
  - the 20% preset
  - Save disabled while a check fails or an upload is copying
  - the emitted `RuleEdit` for add, change and delete
  - an unchanged tone stays `None`, and turning Tone off stores `tone=None`
  - a snapshot with another tracked device closes the editor and shows that device; a snapshot with nothing tracked hides the window
  - a rejection stays until the next upload or until the editor closes
  - `close()` deletes the window and emits nothing
- [x] 7.3 Write `RemindersWindow.qml`, `RuleRow.qml` and `RuleEditor.qml` per the mock and D7: tokens only, the app theme, Tab order, Enter, Space and Esc per the spec, hide on close. Verify with `tests/ui/test_reminders_window_qml.py` (offscreen):
  - the window loads without QML warnings and is titled "Reminders — Example Buds"
  - the rows render the view model, and the empty state shows with no rules
  - Esc closes the editor, then the window
  - Tab reaches every control in reading order

  `tests/ui/test_no_literal_colours.py`, `test_no_literal_sizes.py` and `test_translatable.py` must pass with the new files.
- [x] 7.4 Frame per D10: frameless flags with the minimize hint, the drawn frame and shadow like the popup, the title bar (icon, title, minimize, close; a press moves the window with `startSystemMove`), edge and corner resize handles (`startSystemResize`, minimum and maximum sizes), `userSized`, and `ThemedScrollBar.qml`. Verify with offscreen tests:
  - no Windows title bar flag, and the minimize hint is set
  - the title text follows the device
  - minimize calls `showMinimized`, and close hides the window
  - a press on the title bar calls `startSystemMove`, and each handle calls `startSystemResize` with the right edges (spy or fake window)
  - before `userSized` the height follows the content; after it, the size stays when the editor opens
  - the scroll bar appears only when the content is taller, uses tokens only, and loads without a style warning

  The literal, translatable and QML-warning tests must pass.
- [x] 7.5 Tone delete in the window per D11: a delete button on uploaded tone rows only (accessible name "Delete %1"); `deleteTone` releases the player, then deletes; on `deleted` the list refreshes and a selected deleted tone falls back to the default; `deleteFailed` shows the box with the spec's texts; rules naming the tone show "(missing)". Verify with controller and QML tests for each custom-tones delete scenario.
- [x] 7.6 Drop manual resizing (D10, owner 2026-12-15 after check 9.6): remove the eight resize handles, `beginResize`, `userSized`, the `startResize` controller slot and the conditional `Binding`; the height is one binding `min(content, maxHeight)`, the width is fixed. Remove the token `reminders_window_min_width` from the design system document and `tokens.py`, and the resize mentions in ADR 0027, CLAUDE.md and design/README.md if any. Delete or rewrite the tests that cover resizing. Verify with offscreen tests: no item named `resize*` exists; the window grows when an editor opens and shrinks back after an upload and Save (the planner's reproduction: 502 → 1126 → 502 px); the height is capped by the work area; the title-bar move still calls `startSystemMove`; the full suite and ruff pass.

## 8. Bell and wiring (design D8; specs tray-popup, app-runtime)

- [x] 8.1 Add the bell to the tracked card in `Popup.qml` and `PopupController.remindersRequested`, which closes the popup. Verify with `tests/ui/test_popup_qml.py` and `test_popup_view.py`:
  - the bell shows in S1, S2, S4, S6, S7 and S8 with a tracked device, and not in S3
  - it follows Refresh in the tab order
  - activating it emits the signal and closes the popup
  - it has no disabled state
- [x] 8.2 Wire D8 in `app.py`. Verify with `tests/test_app.py` and a `FakeBackend`:
  - the bell opens one window
  - an edit made in the controller reaches the service, is saved, and comes back in the next snapshot
  - shutdown closes the window before stopping the player

- [x] 8.3 Fix the flaky `tests/ui/test_popup_qml.py::test_without_an_icon_position_a_short_guard_runs_from_the_focus_loss` (owner, 2026-12-15: fold into this change). Cause: the test checks the 0.3 s reopen guard (`REOPEN_GUARD_S`, measured with `time.monotonic()` in `ui/popup.py`) against real `QTest.qWait` gaps (150 ms, then 350 ms); under full-suite load the first wait can pass 0.3 s, so the click is no longer guarded. Fix: drive the guard and swallow times from a fake monotonic clock in the tests (`qWait` stays only where a fade or timer must run). Sweep the same defect class: every popup test that compares a real wait with `REOPEN_GUARD_S` or `SWALLOW_S` (for example `test_the_swallow_expires`, 400 ms against 0.3 s). Verify: the fixed tests pass 20 of 20 runs of the full `tests/ui/test_popup_qml.py`, and the full suite passes. Name the sweep in design.md Status.

## 9. Owner checks on hardware

Run from source on the owner's Windows 10 machine, with the headset connected and tracked unless a step says otherwise.

- [x] 9.1 **[MANUAL – owner]** Open the Reminders window from the bell on the tracked card.
  - The window comes to the front with focus, and a second open reuses it.
  - Esc and the close button hide it, and the tray stays.
  - Switching the Windows app theme while it is open changes it.
  - Light and dark match the mock.
- [x] 9.2 **[MANUAL – owner]** Add a 30% toast rule, change the 15% rule's tone to marimba (preview it in the headset first), and delete a rule. Check `config.json` after each step. Restart and check that the rules are unchanged.
- [x] 9.3 **[MANUAL – owner]** While the level is below 99%, add a 99% rule with the dialog action: the dialog comes at the next poll (within 30 s). Then change that rule's tone only: nothing fires again. Delete it while a "Remind again" follow-up from it is pending: the log says the follow-up was dropped, and nothing fires.
- [x] 9.4 **[MANUAL – owner]** Upload one valid file of each format (and a variable-bitrate MP3 if one is at hand), a file over 5 s, a file over 5 MB and a damaged file. Check each message.
  - Upload the same file twice, then a different file with the same name. The tones folder holds one copy and one `(2)` file.
  - Delete the original of an uploaded tone that a rule uses; the rule still plays it.
  - Delete the copy from the tones folder; the row shows "(missing)" and the default tone plays.
- [x] 9.5 **[MANUAL – owner]** With the Reminders window open, track another device in the popup: the window's title and rules switch to it.
- [x] 9.6 **[MANUAL – owner]** The frame (D10) on Windows 10:
  - rounded corners and shadow like the popup, in light and dark
  - drag the title bar, and snap to a screen edge
  - no resize from the edges; the height grows when an editor opens and shrinks after Save, also after an upload
  - minimize, then restore from the taskbar
  - the themed scroll bar on a long editor
  - Esc and the close button hide the window
  - delete an uploaded tone that a rule uses: the row shows "(missing)" and the reminder plays Chime

## 10. Review

- [x] 10.1 Run `/code-review high` on the branch. Fix findings only with the owner's approval, sweep the whole defect class for each, and name the sweep in the commit message. Update design.md Status with the outcome.
- [x] 10.2 **[MANUAL – owner]** Check the two visible review fixes on Windows 10: (a) a reminder dialog is open, the user deletes its rule in the Reminders window and clicks "Remind again": nothing is scheduled, and the log says "ignoring remind-again: the N% rule no longer exists"; (b) move the Reminders window low on the screen and open the editor: the window moves up and Save stays visible.

## Workflow follow-up

- Commit only when the owner asks. Push and open the PR only with the owner's explicit yes.
- Archive the change on its branch and push it into the open PR before merge (owner's standing practice for this project).
- The owner merges.
