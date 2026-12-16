# Proposal: 09-reminder-settings-ui

## Why

Reminders work since change 08, but the only rule a user has is the default (tone at 15%), and it can only be changed by editing `config.json`. Change 09 lets the user add, edit and remove rules for the tracked device: level, actions, and tone, with a preview and their own uploaded tones. Change 08 moved two jobs here: copying an uploaded tone into app data and validating the upload (owner, 2026-12-14).

The 00b design work (rule editor, tone upload states) was never done. The owner decided on 2026-12-15:
- 00b folds into 09, as 08 took over the dialog design; the owner supplied the reference mock `design/settings/reminder_settings.html`
- reminders get their own **Reminders window**, opened from a bell on the tracked device's card in the popup; app-wide settings get a separate Settings window, which change 10 builds (gear in the popup, "Settings" in the tray menu, segmented control; mock `design/settings/budbattery_settings.html`)
- no per-rule on/off switch: a rule is deleted, not disabled
- an uploaded tone is at most 5 s long and 5 MB large; a rejected upload says why, naming the file and the measured value, and the message stays until it is resolved (no dismiss)

## What Changes

- **Reminders window:** a window drawn by the app like the popup (rounded corners, shadow, its own title bar "Reminders — Example Buds" with minimize and close, a themed scroll bar; owner, 2026-12-15, after check 9.1), movable with Windows snapping, with a fixed width and a height that follows its content (no manual resizing, owner, 2026-12-15, after check 9.6), for the tracked device only. It opens from a bell button on the tracked device's card in the popup. There is one window, and it follows the tracked device when another one is tracked. App theme, keyboard use, translatable text.
- **Rules list and editor:**
  - rules, highest level first; each row shows the level (coloured by the battery status of that level), the actions and the tone name, with edit and delete buttons; "Add rule"
  - an inline editor: level 1–99 with − and + (preset 20%), three action chips (at least one), and, while Tone is on, a list of the seven shipped tones (Chime marked default) plus uploaded tones, "Preview" and "Upload…"; Save and Cancel; the editor says what is wrong (level out of range, duplicate level, no action)
  - an empty state when the device has no rules
  - not built: rule names, an on/off switch
- **Rule edits go through the service** on the poller's worker-thread chain, like `track`. Each add, change or delete is applied to the current rules there and saved, so two quick edits cannot undo each other. Fired flags stay for levels that still exist; a new or changed level starts armed (ADR 0025: it can fire at the next poll). A pending follow-up (level or timed) is dropped when the rule it came from is removed. Snapshots carry the tracked device's rules, so the window shows the saved state.
- **Uploaded tones:** a file picker for WAV, OGG, FLAC and MP3. A file is accepted only when it is at most 5 MB, plays, and lasts at most 5 s. Accepted files are copied into `%APPDATA%\budbattery\tones\` off the UI thread, under a safe, unique name, so the rule keeps working when the original moves. While copying, the editor shows "Copying <file>…" (no percentage). A rejected or failed upload changes nothing and says why until the next upload or until the editor closes. Uploaded tones are offered to every rule, and each has a delete button (owner, 2026-12-15, after check 9.4): the file is deleted at once, and rules that use it show it as missing and play the default tone.
- A rule whose uploaded tone file is missing keeps its tone and shows it as missing; the handler already falls back to the default tone (change 08).
- Docs: a new ADR (Reminders window, rule edit semantics, upload limits), and updates to ROADMAP.md (00b merged into 09; 10 builds the Settings window, its entry points and the segmented control), CLAUDE.md and design/README.md.

Out of scope:
- the Settings window, the popup's gear, the tray menu's "Settings" item and the segmented control (10)
- an enabled/disabled state for rules
- renaming uploaded tones
- a volume setting, or trimming long files
- rules for devices that are not tracked (the model keeps them per device; the bell is only on the tracked device's card, MVP)

## Capabilities

### New Capabilities
- `reminder-settings`: the Reminders window: how it opens, one instance, following the tracked device, theme, keyboard and text; listing, adding, editing and removing the tracked device's rules; the editor's checks; the tone picker and preview; the empty state.
- `custom-tones`: uploading a tone: accepted formats, the 5 s and 5 MB limits, the rejection messages, the copy into app data and its naming, listing uploaded tones, and missing tone files.

### Modified Capabilities
- `reminder-rules`: added "Replace the tracked device's rules", "Fired flags after a replacement", "Follow-ups after a replacement" and "Published state carries the rules".
- `tray-popup`: a Reminders (bell) button on the tracked device's card (added); "Keyboard use" includes it in the tab order (modified).
- `app-runtime`: "UI never waits for a scan or a save" also covers rule edits and the copy of an uploaded tone.

## Impact

- New code:
  - `src/budbattery/ui/reminders_window.py` (window controller and rules view model)
  - `src/budbattery/ui/custom_tones.py` (validation, copy, listing; Qt-free except the duration probe)
  - `src/budbattery/ui/qml/RemindersWindow.qml`, `RuleRow.qml`, `RuleEditor.qml` (names final at implementation)
- Changed code:
  - `reminders.py`: pure `RuleEdit`, `apply_edit` and `replace_rules` (done)
  - `service.py`: `edit_rules`; `Snapshot.rules` (done)
  - `poller.py`: an `edit_rules` slot on the worker chain (done)
  - `ui/popup.py`, `ui/qml/Popup.qml`: the bell on the tracked card
  - `ui/tones.py`: display names through `tr`, the list of uploaded tones
  - `app.py`: wiring
- Not changed: `config.py` (rules are already stored per device; uploaded tones are files, not config); `ui/tray_menu.py` (change 10).
- Assets: new Material Symbols SVGs (Apache 2.0, recorded in `assets/LICENSES.md` first).
- Dependencies: none new (QtMultimedia and QtWidgets' file dialog are installed).
- Tests: `apply_edit`, `replace_rules` and `edit_rules` with fake data (done); the rules view model and editor checks; upload validation, naming and copy with temporary folders and a fake duration probe; the poller slot (done); the popup bell.
- Hardware checks: owner only (the window on Windows 10, preview through the headset, uploads of real files).
