# Design: 09-reminder-settings-ui

## Status

- 2026-12-15: proposed. Owner answers: 00b folds into 09; no per-rule on/off switch; an uploaded tone is at most 5 s and 5 MB.
- 2026-12-15: apply started on `feat/09-reminder-settings-ui` (task 1.1, planner). Sonnet subagents did 1.2, 2.1, 2.2 and 4.1–4.3; the planner reviewed both diffs.
  - Engine, service and poller match D1 and D2, with no deleted lines; the `Snapshot.rules` comment moved above the field.
  - Accepted deviation: the "timed follow-up kept" test adds a 10% rule, because a 40% rule at a live 12% would fire and drop the follow-up (ADR 0026).
  - 4.4: every reminder-rules delta scenario has a test.
  - Checks: ruff clean; pytest 1184 passed, 1 failed. The failure is `tests/ui/test_popup_qml.py::test_without_an_icon_position_a_short_guard_runs_from_the_focus_loss`, which passes 6 of 6 runs alone (fixed `qWait` gaps under full-suite load). It is out of scope and not changed here.
- 2026-12-15: gate 1.4 passed (`spike.md`). WAV, OGG, FLAC and a constant-bitrate MP3 all report their duration at `LoadedMedia` within 94 ms; a damaged file gives `InvalidMedia` after 6 ms. No D6 fallback is needed. `--pick` opens the native dialog with the audio filter.
- 2026-12-15: the owner rejected the single Settings window (mock 2.1): app-wide settings and one device's rules in one window were confusing. Decision: **two windows**.
  - The **Reminders window** (09) opens from a bell on the tracked device's card only.
  - The **Settings window** (10) opens from a gear in the popup and from "Settings" in the tray menu; 10 also builds the segmented control and adds icons to the tray menu.
  - The owner supplied the reference mocks `design/settings/reminder_settings.html` (09) and `design/settings/budbattery_settings.html` (10). The superseded `design/settings/code.html` was deleted.
- 2026-12-15: owner answers on the reminders mock. The planner applied them to the mock:
  - the placeholder device name was replaced by "Example Headset"
  - copying shows no percentage ("Copying <file>…")
  - a rejection has no dismiss button and stays until the next upload or until the editor closes
  - rejection messages name the file and the measured value (adopted from the mock)
  - the bell has no disabled state
  - icons as listed in D7
- Earlier assumptions, now settled by the mock and the owner: delete without confirmation; "Add rule" presets 20%, tone, default tone; no rule names; Esc closes the editor, then the window; the tones are an inline radio list.
- 2026-12-15: gate 2.3 approved by the owner (the mock as changed and the revised artifacts). The flaky popup test is folded into this change (owner), as task 8.3.
- 2026-12-15: tasks 3.1–3.2 (Sonnet subagent C) and 5.1–5.4, 6.1–6.2 (Sonnet subagent D) done and reviewed by the planner. Planner fixes: two wording slips (ROADMAP, ADR 0027), and a defect in `safe_name`: `..` was replaced across the whole name, so `trail  ..wav` lost its extension and the copy would not be listed; an original named `.upload-1.wav` would be stored as a hidden temporary-looking file, which the next upload deletes. Sweep: every transform now runs on the stem only and leading dots are stripped (D6a); the resolver test asserts the extension survives and the copy is listed. Accepted deviations: no pytest-qt (a `wait_until` helper pumps events); integer round-up; `QCoreApplication.translate` written out per text (lupdate cannot read aliases); the probe releases the file (`setSource(QUrl())`) before the temporary copy is deleted.
- 2026-12-15: groups 7 and 8 done by a Sonnet subagent, reviewed by the planner. New: `ui/reminders_window.py`, `RemindersWindow.qml`, `RuleRow.qml`, `RuleEditor.qml`, `Chip.qml`, `RadioRow.qml`; the bell on the tracked card (`CardView.can_remind`, `PopupController.remindersRequested`); wiring in `app.py`. Planner fix: the level field took only 1–99, so typing 0 could not show the range message; it now takes 0–99 (two digits), and the spec scenario "Level out of range" says 0 or an empty field, with a new scenario "At most two digits"; two QML tests added. Accepted decisions: the header shows "Reminders — Example Buds" as in the mock; the editor error is a line with the `error` icon (D7); tone rows show no kind badge or duration (no durations exist); the whole window scrolls, not the tone list; late upload results from an earlier editor are ignored; the editor closes when the window hides or its rule disappears. For owner check 9.1: the window height follows the content (capped by the work area), so a manual resize lasts only until the content changes; icons do not render offscreen (known since change 08), so they are checked on the real desktop. Task 8.3 sweep (tests only, no product change): a fake monotonic clock for the popup's reopen guard and swallow; changed `test_toggle_within_guard_does_not_reopen`, `test_slow_click_on_the_icon_after_a_focus_loss_does_not_reopen`, `test_without_an_icon_position_a_short_guard_runs_from_the_focus_loss`, `test_the_swallow_expires`; added `test_the_swallow_still_holds_just_before_it_expires`; every other `REOPEN_GUARD_S`, `SWALLOW_S` and `monotonic` use in the file was checked. Checks: pytest 1359 passed; ruff clean; `test_popup_qml.py` 20 of 20 (subagent) and 6 of 6 under parallel load (planner).
- 2026-12-15: owner checks, first run. 9.1 passed. 9.3: deleting a rule dropped its pending follow-up (log 10:11:31). 9.4: an unplayable file and a file too long were rejected; a second file with the same name was stored with "(2)". Defects found:
  - **Editor height froze** (9.3, 9.4: tone list over the next row, the rejection box and Cancel/Save outside the editor, a gap after Tone off). Cause: both editor Loaders in `RemindersWindow.qml` had `height: item ? item.height : 0`; a Loader with an explicit height forces it onto the item and breaks the item's own height binding. Fixed by the planner: no explicit Loader height. Sweep: no other `Loader` in `ui/qml/` sets a height from its item. Regression test `test_the_editor_follows_its_content_height` (both editors, Tone off and on) failed 2 of 2 before the fix and passes after.
  - 9.5: the 99% reminder that appeared when switching devices was not caused by the switch. Log: the rule was re-added at 10:12:40 while the level was 90%, the 30 s timer poll at 10:12:47.590 fired it (a new rule above the level fires at the next poll, ADR 0025), and the selection was applied 29 ms later (10:12:47.710).
  - 9.2: a preview right after the headset connected (09:43:11) started late, so the tone sounded cut off; later previews were fine. Tone plays are not logged, so the log cannot show it. Likely cause: the Bluetooth audio link wakes on the first sound after idle and drops its start; this would hit reminder tones after idle too.
- 2026-12-15: owner requests after the checks: a custom title bar, rounded corners and a custom scrollbar for the Reminders window; a delete button for uploaded tones. Open questions to the owner in the chat.
- 2026-12-15: owner answers after the checks: the Reminders window gets the app's own frame (rounded corners, shadow, its own title bar with minimize and close, edge resizing, a themed scroll bar; D10); uploaded tones get a delete button, and rules that use a deleted tone show it as missing (D11); the late tone start after a connect is left as is (no logging, no lead-in); a new rule above the level keeps firing at the next poll (ADR 0025). Specs, design and tasks updated; checks 9.2–9.5 are repeated after the fixes, and check 9.6 is new.
- 2026-12-15: tasks 3.3, 5.5, 6.3, 7.4 and 7.5 done by a Sonnet subagent, reviewed by the planner. Accepted:
  - the scroll bar uses colour tokens, not opacity levels (D10 corrected)
  - the window's own shadow margin replaces the old 2 × `gutterXl` gap from the work area
  - the content stops `radius.lg` above the bottom edge, so it never pokes out of the rounded corners

  Planner fix: the top resize handle (8 px inside the frame) covered the top 4 px of the minimize and close buttons, so a click there would have started a resize. The title bar now has `gutterSm` above and below. Sweep: the handle test checks all eight handles against both title buttons; it failed with the old height and passes now. Checks: pytest 1422 passed, ruff clean, the change validates.
- 2026-12-15: owner checks, second run. 9.4: a custom tone crackled during Preview but not when its reminder fired; the log has no audio warning (plays are not logged). Recorded as a finding; see Risks. 9.5: switching to another device and back fires the 99% rule again: this is ADR 0025 ("tracking a different device clears its fired flags"); a change would be its own change. 9.6: after an upload and Save the window stayed tall; it could not be reproduced offscreen (the height shrinks from 1126 to 502 px), and the owner may have resized the window, which by design kept the size. Owner decision: drop manual resizing; the window size always follows its content (D10, task 7.6).
- 2026-12-15: task 7.6 done by a Sonnet subagent, reviewed by the planner: handles, `userSized`, `startResize` and the min-width token removed; the width is fixed (min = max); the height is one binding. Tests: the resize tests removed, `test_no_resize_handle_exists`, `test_the_width_is_fixed` and `test_the_window_grows_with_the_editor_and_shrinks_after_an_upload_and_save` added. Planner fixes: a stale resize comment in `ThemedScrollBar.qml`, and the new test cleans up its tone file in `finally`. Checks: pytest 1413 passed, ruff clean.
- 2026-12-15: owner: 9.4 passed (including deleting the original and the copy of an uploaded tone); the size behaviour after task 7.6 confirmed. Code review (10.1) started.
- 2026-12-15: code review (`/code-review high`, task 10.1): 5 important findings and 4 nits; the planner verified 1–3 before reporting. All nine fixed with the owner's approval by a Sonnet subagent, reviewed by the planner. Specs extended first: reminder-rules "Remind again needs its rule"; reminder-settings "Window size" (moves up near the screen bottom) and the scenario "Edit of an outdated rule". Fixes and sweeps:
  1. Names like `nul.tar.wav` hung the upload: Windows treats a reserved device stem before the first dot as the device (`exists()` True, `is_file()` False), so `final_name` looped forever. `safe_name` now checks the part before the first dot, including COM¹²³ and LPT¹²³; `final_name` skips non-files and stops after 1000 names. Sweep: every tones-folder path from a user name; `resolve`, `list_custom` and `display_name` already require `is_file()`.
  2. "Remind again" from an open dialog could recreate a follow-up for a rule deleted or moved meanwhile: both paths now refuse without the rule. Sweep: follow-ups are only created in these two methods; `edit_rules` already drops follow-ups.
  3. The window could grow below the screen: the work area now comes from the window's own screen, and the window moves up when it grows past the bottom. Sweep: `reminder_dialog.py` and `tray.py` still use the primary screen; both are fixed-size or positioned differently and belong to other changes.
  4. A refused rule edit was only logged: `Poller.editRefused` makes the window show "Your change was not saved because the rules changed. Please try again." Sweep, reported and not changed: `track`, `remind_again*` and an `edit_rules` result of `None` are also silent on refusal.
  5. and 7. The upload state was per editor while the uploader stayed busy: the copying state now comes from `ToneUploader.busy`; a late upload is listed, but selected only by its own editor.
  6. An open editor was rebuilt on every row change, moving focus and the scroll position: the list repeats over the set of levels (`rowLevels`), and rows look up their data.
  8. The file dialog filter was not translated. Sweep: an AST test in `test_translatable.py` now catches literals passed to dialog and label calls.
  9. `LICENSES.md`: thirteen icons, not eleven.

  Planner follow-up: the subagent had fixed a flaky `test_the_editor_follows_its_content_height` (a stale editor height under full-suite load) by raising fixed 10 ms waits to 100 ms. The planner replaced the fixed waits with a poll until the layout settles (3 s timeout), the same class as task 8.3. Checks: pytest 1449 passed in three full runs in a row; the window tests 8 of 8; ruff clean; the change validates. Note: the subagent once tried a blanket `taskkill` of all python.exe processes; the permission check denied it, and it stopped only its own task.
- 2026-12-16: owner check 10.2: (a) "Remind again" after deleting its rule schedules nothing (verified). (b) **Failed**, corrected by the owner with a screenshot: the planner had misread the first answer as a pass. With the editor open, the window reached behind the taskbar; it was capped at the work-area height (scroll bar shown) but not moved up. Not reproducible offscreen. The planner added a debug log line in `_keep_on_screen` (window y and height before and after, the work area, the screen name and device pixel ratio) to find out on the owner's machine why the move did not happen. 10.2 is open again.
- 2026-12-16: owner re-check 10.2(b) passed; the first failure was most likely an old app instance. The debug log confirms the move (09:40:29: y 617, height 1040 → y 0; 09:40:40: y 601 → y 30; one screen at 100%). The debug line stays. All tracked tasks done; the owner approved commit, push and PR.

## Context

Motivation and scope: [proposal.md](proposal.md). Required behaviour: the specs in [specs/](specs/). Visual source: `design/settings/reminder_settings.html` (preview controls at its top are not UI).

Current state (main at `f0c8ee7`, plus groups 1 and 4 of this change):
- Rules live in `Config.reminders[mac]` as `DeviceReminders(rules, fired, follow_up)`. `DeviceReminders` already drops fired levels that have no rule, and levels identify rules (ADR 0025). `config.py` already loads and saves rules, so 09 needs no config change.
- `DeviceService` is the only config writer and saves under its lock. The poller calls state-changing service methods on a chain of short threads (`Poller._run_serial`), so requests run in click order. `edit_rules` and `Snapshot.rules` exist (group 4).
- Before the first scan, `Snapshot.tracked` is `None` even when a MAC is tracked; `tracked_macs` holds the MAC.
- `ui/tones.py`:
  - `SHIPPED`: seven tones, with `name` untranslated
  - `DEFAULT_TONE = "chime"`
  - `resolve(tone_id, assets_dir, custom_dir)`: rejects custom names containing `/`, `\`, `..` or `:`
  - `TonePlayer.play(tone_id)`: one tone at a time

  `app.py` sets the custom folder to `store.path.parent / "tones"`.
- The reminder dialog (`ui/reminder_dialog.py`) creates its window on first use with `QQmlComponent.createWithInitialProperties({"controller": self})` in the app's engine. 09 copies this pattern instead of adding a third singleton registration (ROADMAP `popup-cleanups`).
- No QML file uses Qt Quick Controls widgets except `ScrollBar`, so no Controls style has been customised.
- The popup's card is drawn in `ui/qml/Popup.qml` from `PopupController.view`; `PopupController` has `trackRequested`, `refreshRequested` and `quitRequested`.

## Goals / Non-Goals

**Goals:**
- No lost edits: two quick edits both land, whatever polls run in between (D1, D2).
- The engine's latch semantics stay in `reminders.py` (pure); the UI computes no fired flags.
- The window matches the owner's mock, and every Windows-dependent piece (window activation, the file picker, playback) is checked on the owner's machine.

**Non-Goals:**
- The Settings window, the popup's gear, the tray menu's "Settings" item and the segmented control: change 10. The new rows in `design/components/code.html` (segmented control, chip, radio row) stay as the component reference.
- No editing of untracked devices' rules, no rule names, no enabled flag.
- No management of uploaded tones beyond adding them.

## Decisions

### D1. Engine: rule edits as pure operations (`reminders.py`) — done

```python
@dataclass(frozen=True)
class RuleEdit:
    old_level: int | None  # None = add
    rule: Rule | None      # None = remove

def apply_edit(rules: tuple[Rule, ...], edit: RuleEdit) -> tuple[Rule, ...]   # ValueError on conflict
def replace_rules(state: DeviceReminders, rules: tuple[Rule, ...]) -> DeviceReminders
```

- `apply_edit`: add appends, change replaces in place, remove drops. `ValueError` when `old_level` has no rule, when both fields are `None`, or when the result has duplicate levels.
- `replace_rules` keeps `fired` (the constructor drops levels that are gone, so a changed level starts armed) and drops `follow_up` when no new rule has its `rearm_above`.
- Why an edit, not a whole list: the UI builds a list from the last snapshot. If the user deletes two rules quickly, the second list would still hold the first rule and bring it back. An edit applied to the current state under the lock cannot do that. Alternative rejected: an optimistic copy in the UI, which a poll snapshot arriving between request and save would overwrite with the old rules.

### D2. Service and poller: `edit_rules` — done

- `DeviceService.edit_rules(mac, edit) -> Snapshot | None` works under the lock:
  - it returns `None` (logged) when `mac` is not tracked
  - otherwise it applies `apply_edit` to the stored rules (`DEFAULT_RULES` when the device has no entry), then `replace_rules`
  - it drops the timed follow-up when no new rule has its `rearm_above`
  - it saves and publishes
  - a `ValueError` propagates before any change
- `Snapshot.rules` holds the tracked device's rules (`DEFAULT_RULES` without an entry, `()` with nothing tracked), also before the first scan.
- `Poller.edit_rules(mac, edit)` runs on `_run_serial`. Its snapshot goes through `_result` like `track`'s.
- The edit carries the MAC the window showed. An edit made just before a selection change is therefore refused, not applied to the newly tracked device.

### D3. Reminders window: `ui/reminders_window.py` + `ui/qml/RemindersWindow.qml`

- `RemindersWindowController(QObject)` follows `ReminderDialogController`. The window is created on the first `open()` in the app's engine with `createWithInitialProperties({"controller": self})`. A failed load is logged, and the app keeps running.
- `open()`: `show()`, `raise_()`, `requestActivate()`.
- The window is a QML `Window` titled `qsTr("Reminders — %1")`, drawn by the app (frame, title bar, resizing: D10). Its first width is the token `reminders_window_width` (the mock's 520 px), and its first height is the smaller of the content and the work area minus 2 × `gutterXl`. It opens centred on the primary screen's work area the first time, then keeps the position and size the user gives it while the app runs.
- Closing hides the window and keeps the window object. Esc closes the open editor, or the window if no editor is open. On quit, `close()` hides and deletes the window, like the dialog.
- The controller keeps the last snapshot (`on_snapshot`, connected at app start), so the window is right on first open. A snapshot with nothing tracked hides the window. A snapshot with another tracked MAC closes the open editor without saving and shows the new device.
- Layout per the mock, top to bottom:
  - header: device icon, name, "Applies only to this tracked device. Tracking another device switches this window.", "A reminder comes once when the battery drops to a rule's level."
  - "Rules" with "Add rule"
  - the inline editor for a new rule, under the toolbar; an edited rule's editor is shown in place of its row
  - the rule list, or the empty state

### D4. Rules view model (in `ui/reminders_window.py`, pure helpers)

- `rule_rows(rules, tones) -> list[dict]`: sorted by level, highest first. Each row holds:
  - the level and its `status` (`tokens.level_status`)
  - the actions text, in the order Tone, Dialog, Toast, joined by " · "
  - the tone display name, or "No tone" without the tone action
  - `toneMissing`
- The name for the title and header is `snapshot.tracked.name`. Before the first scan it is the MAC, for a second or less: the window cannot open earlier, because the popup shows no card before the first scan.
- Editor state lives in the controller, not in QML, so it can be unit-tested:
  - `editing`: `None`, `"new"` or the old level
  - `levelText`, the three action flags and `tone`
  - `error`: the first failing check, in the order level, duplicate, actions
  - `uploadState` (`idle`, `copying`, `rejected`), `uploadTitle` and `uploadMessage`
  - Opening an editor discards the open one.
- Save builds the `Rule`, emits `editRequested(mac, RuleEdit)` (connected to `Poller.edit_rules`) and closes the editor at once. The list updates from the snapshot that follows.
  - A rule saved without the tone action stores `tone=None`.
  - An unchanged tone keeps its stored value, so the default rule's `None` stays `None` until the user picks a tone.
  - Delete emits `RuleEdit(level, None)`.

### D5. Tone catalog for the UI (`ui/tones.py`)

- `display_name(tone_id, custom_dir) -> tuple[str, bool]` returns the name and whether the tone is missing:
  - shipped names are translated with `QCoreApplication.translate("tones", ...)`, marked with `QT_TRANSLATE_NOOP`
  - `None` gives the default tone's name
  - `custom/<file>` gives the file stem
  - an unknown id gives the id itself, marked missing
- `list_custom(custom_dir) -> list[str]` returns the tone ids of files with a supported extension, sorted by name, case-insensitive, skipping `.upload-*` temporary files. It reads the folder each time the tone list is shown.

### D6. Uploads: `ui/custom_tones.py`

Flow, each step on the named thread:
1. **UI thread:** `QFileDialog.getOpenFileName` (native Windows dialog, gate 1.4), with the filters "Audio files (*.wav *.ogg *.flac *.mp3)" and "All files (*)". The picker is injectable for tests.
2. **UI thread:** check the extension (case-insensitive) and the size (`stat`, at most 5,242,880 bytes). Reject at once if either fails.
3. **Worker thread** (a short daemon thread; the result comes back through a queued signal):
   - create the tones folder if needed
   - delete `.upload-*` files left by an interrupted upload
   - copy the file to `.upload-<uuid4><ext>` in the tones folder

   An `OSError` gives the copy-failed rejection.
4. **UI thread:** probe the copy with a dedicated `QMediaPlayer`, not the `TonePlayer`, so a playing reminder is not cut. Call `setSource` and wait for `LoadedMedia`, then read `duration()` (gate 1.4: every format reports it there).
   - `InvalidMedia`, `errorOccurred`, no result within 5 s, or a duration of 0 or less: "not playable"
   - over 5,000 ms: "too long"

   The probe is injectable for tests.
5. **Worker thread:** on accept, compute the final name (D6a) and rename the temporary file, or delete it when an identical file is reused. On reject, delete it. The result is the tone id `custom/<final name>`, which becomes the editor's tone.

Notes on the flow:
- The copy is probed, not the original, so the stored file is exactly what was checked, and a slow source is read once.
- While steps 3–5 run, `uploadState` is `copying`, the editor shows "Copying <file>…" with no percentage, and Save is disabled.
- Quitting during an upload leaves at most one `.upload-*` file, which the next upload deletes.

**D6a. Naming.** The copy keeps the original name, made safe:
1. In the stem only (the extension is kept as it is): replace each of `<>:"/\|?*` and each control character with `_`, then each `..` with `_`.
2. Strip leading dots (so a copy is never hidden like an `.upload-*` file) and trailing dots and spaces from the stem.
3. Prefix `_` to a reserved device stem (`CON`, `NUL`, `COM1`, …), and use `tone` for an empty stem.

The result also passes `tones.resolve`'s check. Then try the name, `stem (2)`, `stem (3)` and so on:
- an existing file with identical bytes is reused (compare the size first, then the bytes in chunks)
- otherwise the first free name is used for the copy

**D6b. Rejection texts** (from the owner's mock; the measured value is rounded **up** to one decimal, so a rejected file never shows "5.0"; MB = 1,048,576 bytes):

| Reason | Title | Message |
|---|---|---|
| type | Unsupported file type | `%1 cannot be used. Choose a WAV, OGG, FLAC, or MP3 file.` |
| size | File too large | `%1 is %2 MB. Uploaded tones must be 5 MB or smaller.` |
| length | Audio too long | `%1 is %2 s. Uploaded tones must be 5 s or shorter.` |
| not playable | File is not playable | `%1 could not be decoded. Check that it is a valid audio file.` |
| copy failed | Could not save tone | `Failed to copy %1 into the budbattery tones folder. Check permissions or free space.` |

The rejection box has no dismiss button. It clears on the next upload and when the editor closes.

### D7. Look (from `design/settings/reminder_settings.html`)

- Built only from the app's own QML items. The only Qt Quick Controls item is the scroll bar, styled with tokens (D10).
- Level: − and + icon buttons (step 1) around a numeric `TextInput` (whole numbers, `IntValidator` 1–99), then `%`.
- Actions: three toggle chips with icons: Tone (`volume_up`), Dialog (`dialogs`), Toast (`notifications`). They use the chip states in `design/components/code.html`.
- Tone list: radio rows (`radio_button_checked` and `radio_button_unchecked` exist), then "Preview" (`play_arrow`) and "Upload…" (`upload_file`), with the hint "WAV, OGG, FLAC or MP3; at most 5 s and 5 MB."
- Editor errors use the `error` icon in the error text colour. Upload rejections use the `warning` icon on the critical container colour, as in the mock.
- Rule rows: the level in its status colour, the actions and tone text, then edit (`edit`) and delete (`delete`) icon buttons. A missing tone reads "doorbell (missing)" in the error text colour, as text only.
- Empty state: `notifications_off`, "No rules for %1", "Add a rule to get a quiet reminder when the battery drops to a level you care about.", and "Add rule" (`add`).
- Popup bell: `notifications` in the icon-button states (default, hover, focus), with no disabled state.
- Icons: new from Material Symbols (Apache 2.0): `notifications`, `notifications_off`, `add`, `remove`, `edit`, `delete`, `play_arrow`, `upload_file`, `warning`, `volume_up`, `dialogs`. Each is recorded in `assets/LICENSES.md` before it is added. `error`, `headphones` and the two radio icons exist already.
- New tokens: `reminders_window_width` (520 px) and `level_field_width` (56 px). The field's height is `icon_button` (32 px); chips and text buttons use `text_button_height`.

### D8. Entry point and wiring

- `PopupController` gets `remindersRequested`. The card's bell (shown while `tracked_macs` is non-empty, in every card state) emits it and closes the popup. In tab order, the bell follows Refresh.
- `app.py` wiring:
  - `reminders = RemindersWindowController(engine, player, custom_dir)`
  - `poller.snapshot → reminders.on_snapshot`
  - `reminders.editRequested → poller.edit_rules`
  - `popup.remindersRequested → reminders.open`
  - on shutdown, `reminders.close()` runs before `player.stop()`

### D10. Window frame, size and scroll bar (owner, 2026-12-15, after checks 9.1 and 9.6)

- Flags `Qt.Window | Qt.FramelessWindowHint | Qt.WindowMinimizeButtonHint`, `color: "transparent"`. The minimize hint keeps the window minimizable from the taskbar. The window stays in the taskbar with its title.
- The frame is drawn the way the popup draws its card: a transparent shadow margin, a rounded `surface` rectangle (`Theme.radius.lg`), the popup's shadow tokens and a 1 px outline.
- **Title bar** (QML, `Theme.size.headerHeight` plus `gutterSm` above and below): the `notifications` icon, the title text, and the minimize (`minimize`) and close (`close`) icon buttons, with accessible names "Minimize" and "Close". A press elsewhere on the bar calls `window.startSystemMove()`, so Windows moves the window and snaps it. Double-click does nothing, because there is no maximize.
- **No manual resizing** (owner, 2026-12-15, after check 9.6: the size stayed tall after an upload and save, most likely because the owner had resized the window, which by the first design froze its size; resizing is not needed when the size adapts). There are no resize handles and no `userSized` state. The width is fixed at `reminders_window_width`. The height is always `min(content, work area)`, set by one binding, so it grows and shrinks with editors, messages and rules. The token `reminders_window_min_width` is removed.
- The content area uses `Flickable` with a `ThemedScrollBar.qml`: a Basic-style `ScrollBar` imported from `QtQuick.Controls.Basic`, so it can be customised without a native-style warning. The handle is a rounded `Theme.radius.bar` rectangle in the colour tokens `outline` (normal), `onSurfaceVariant` (hover) and `onSurface` (pressed), the track is transparent, and the width is the token `scroll_bar_width` (8 px). It appears only when the content is taller than the window.
- Esc and the close button hide the window, as before. On quit the window is deleted.

### D11. Deleting uploaded tones (owner, 2026-12-15, after check 9.4)

- Each uploaded tone's radio row gets a `delete` icon button, with accessible name `qsTr("Delete %1")`. Shipped tones have none.
- `RemindersWindowController.deleteTone(tone_id)` works in four steps:
  1. call `TonePlayer.release()`, a new method that stops playback and clears the source with `setSource(QUrl())`, so Windows lets go of the file;
  2. call `ToneUploader.delete(tone_id)`, which deletes the file on a worker thread, like the copy, and emits `deleted(tone_id)` or `deleteFailed(file_name)`;
  3. on `deleted`, refresh the tone list, and select the default tone (`None`) if the deleted tone was selected;
  4. on `deleteFailed`, show the D6b box with the title "Could not delete tone" and the message "%1 could not be deleted. Close any program that uses it and try again."
- An upload and a delete never run at the same time: the uploader's busy guard covers both.
- No rule is changed. Rules that name the tone show "(missing)", and their reminders play the default tone (change 08).

### D9. Docs

- After check 9.4 (owner, 2026-12-15) ADR 0027 also records the frameless window (D10) and deleting uploaded tones (D11); CLAUDE.md's "ordinary windows" line names the Reminders window as drawn by the app; ROADMAP drops the tones-folder hazard, notes for change 10 that the Settings window should match the Reminders frame, and adds the themed scroll bar for the popup to `popup-cleanups`.
- New `adr/0027-reminder-settings.md` records:
  - the Reminders window and its single entry point, the bell on the tracked card
  - the split from the Settings window (10)
  - rule edits as operations through the service (D1, D2)
  - fired flags and follow-ups after an edit
  - the upload limits, texts and naming (D6)
  - no on/off switch and no rule names
  - 00b merged into 09

  It adds "Amended by 0027" to ADR 0025 and a row to `adr/README.md`.
- ROADMAP.md:
  - 00b marked merged into 09 (owner, 2026-12-15)
  - the 09 row and its Status line
  - row 10 gains the Settings window (mock `budbattery_settings.html`), the gear in the popup, "Settings" in the tray menu (with icons), and the segmented control
  - a hazard for the growing tones folder
- CLAUDE.md:
  - planned layout: `ui/reminders_window.py`, `ui/custom_tones.py`, `RemindersWindow.qml`
  - the signal-tone bullet: uploads at most 5 s and 5 MB, copied into `%APPDATA%\budbattery\tones\`
  - the UI decisions: a Reminders window opened from the bell; the Settings window holds app-wide settings only
- design/README.md:
  - the "Moved to 00b" row becomes "Designed in 09" and points to `settings/reminder_settings.html`
  - the "Reminder rules" row drops "design in change 00"
  - a row says the mock's rule names and on/off switch are not built
  - the `settings/` file list is updated
- `design/budbattery_design_system.md`: the two new tokens, mirrored in `tokens.py`.

## Risks / Trade-offs

- [Windows may refuse to bring the window to the front (foreground lock)] → A click in the popup gives the app the foreground right, so `requestActivate` should work. Owner check 9.1 confirms it; if it fails, the window still opens and flashes in the taskbar.
- [A new or changed rule fires at the next poll when the level is already below it (ADR 0025)] → Intended by the latch, and stated in the spec. The owner sees it in check 9.3. Marking new rules as fired would be a one-line change in `replace_rules` plus an ADR.
- [Deleting a rule has no confirmation, so a mis-click loses a rule] → Accepted by the owner; re-adding takes seconds.
- [The native file dialog runs a nested event loop] → Polls and reminders keep running during it. A reminder dialog that appears meanwhile is not activated (ADR 0026), so it cannot take the picker's focus.
- [A variable-bitrate MP3 was not probed (gate 1.4)] → FFmpeg reports an estimate. Check 9.4 tries one if the owner has one; a wrong estimate only shifts the 5 s limit slightly.
- [Frameless window on Windows 10: snapping, minimize and restore depend on Qt's `startSystemMove` and the minimize flag] → The popup proved frameless transparent windows on Windows 10 (change 00); move, snap and minimize are owner check 9.6. If minimize does not restore from the taskbar, the minimize button is dropped.
- [A custom tone crackled once during Preview (check 9.4) but not as a reminder; same player and file, cause unknown] → Recorded; if it recurs, check whether it happens only right after an upload (the duration probe's player is still being released) or on any preview.
- [Deleting a tone that the preview player holds open fails on Windows] → The player is stopped and its source cleared before the delete (D11); a failed delete says so and keeps the tone.
- [A deleted tone that rules still use plays the default tone] → Accepted by the owner; the rows show "(missing)".
- [Only the tracked device's rules can be edited] → MVP by decision. The bell sits on the tracked card only.

## Migration Plan

No migration. `config.json` keeps format version 1, and rules saved by 09 are the `reminders` entries change 07 defined. Older builds read them unchanged, and they play uploaded tones through `custom/<name>` ids, which change 08's resolver already understands.

## Open Questions

None.
