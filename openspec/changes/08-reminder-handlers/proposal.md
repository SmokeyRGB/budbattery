# Proposal: 08-reminder-handlers

## Why

Change 07 decides when a reminder fires (`Snapshot.reminder`), but nothing acts on it yet: the app makes no sound and shows no dialog or toast. Change 08 adds the handlers, so the default 15% rule reminds the user. It also takes over three findings from change 07's code review (owner, 2026-12-14):
- a reminder can be lost when `Poller._deliver` drops a superseded snapshot
- `remind_again` must not save on the UI thread
- the picker must keep N below the current live level

The owner also decided on 2026-12-14 that "Remind again" offers a time as well as a level: earbuds often report in 10% steps, so a follow-up a few percent lower may only fire when the device is nearly empty. This replaces the "not a time-based snooze" part of ADR 0025.

## What Changes

- **Delivery:** the poller passes every reminder on, even when it drops the snapshot that carried it, through its own signal.
- **Handler registry** (UI layer): one handler per `Action` (tone, dialog, toast). Each reminder runs the handler of every action in it. A failing handler does not stop the others. An action without a handler is logged. A new action kind is one more registry entry.
- **Tone handler:** plays the rule's tone once through QtMultimedia. **New dependency `PySide6-Addons`** (owner, 2026-12-14), the same version as `PySide6-Essentials`. `None` means the default tone. An unknown tone id, or a missing or unplayable file, falls back to the default tone and is logged.
- **Seven shipped tones:** chime, synth, marimba, bird, ethereal, hum and chord, all CC0 sounds from Freesound picked by the owner by listening (2026-12-14). No alarm. Each file is recorded in `assets/LICENSES.md` before it is added. The default tone is the chime (ROADMAP open question 2).
- **Toast handler:** a Windows notification through the existing tray icon (`QSystemTrayIcon.showMessage`).
- **Dialog handler:** a QML reminder dialog that stays on top and is shown without taking keyboard focus. Its layout follows the owner's mock `design/reminder_modal_dialog/reminder_modal_dialog.html` (owner, 2026-12-14):
  - The bottom row first shows "Remind again" and "Got it". "Remind again" opens the choices and hides "Got it"; ✕ goes back.
  - A switch chooses between minutes (the default: 1, 2, 5, 10, 15 min) and levels: the live level minus 10, 20 and 30, each above the next lower rule and at least 1% (owner, 2026-12-14, after check 11.2). The live level only goes down while the dialog is open.
  - The switch shows whenever minutes are offered; with no level choice the levels segment is disabled. "Remind again" is hidden when the device is not tracked and connected.
  - The answer is saved or scheduled on a worker thread.
- **Timed follow-up** (engine, owner, 2026-12-14): "Remind again after N minutes" fires once, at the first poll at or after the due time whose confirmed live level is still at or below the rule's threshold, with the rule's actions and tone. The app polls at the due time. It is dropped on disconnect, on a charge above the threshold, when a later reminder fires, when another device is tracked, and on quit; it is not saved. A device has at most one pending follow-up: choosing a timed one removes a pending level one, and the other way round.
- **Dialog design moves from 00b to 08** (owner, 2026-12-14): the owner's mock replaces the stepper picker of `design/reminder_modal_dialog/code.html`, and the owner approved it on 2026-12-14. 00b keeps the rule editor, rule-row level editing, the segmented control and the tone upload states, all for change 09.
- **Copying an uploaded tone into app data moves to 09** (owner, 2026-12-14). Change 08 only plays tone ids: shipped ones, and custom files that 09 will have copied.
- A spike on the owner's Windows 10 machine comes before the handler code. It checks QtMultimedia playback, showing a window without activation, and the toast.
- Docs: a new ADR (handlers, QtMultimedia, dialog focus), and updates to ROADMAP.md (00b and 09 scope, 08's dependencies, open question 2), CLAUDE.md and design/README.md.

Out of scope:
- rule editing, tone preview, upload UI and validation (09)
- connect/disconnect toasts (15)
- time left in the dialog (14)
- remembering the last "Remind again" mode
- a volume setting
- a tone that repeats until it is answered

## Capabilities

### New Capabilities
- `reminder-handlers`: what the app does when a reminder fires. It covers the action registry, tone playback and the default tone, the toast, the reminder dialog with its "Remind again" choices (minutes or levels) and "Got it", and the shipped tone set.

### Modified Capabilities
- `reminder-rules`:
  - Added: "Remind again after N minutes", the timed follow-up firing once and being dropped.
  - Modified: one pending follow-up per device across both kinds; a reminder carries the minutes of a timed follow-up.
- `app-runtime`:
  - "UI never waits for a scan or a save" also covers both remind-again answers.
  - Added: the app polls when a timed follow-up is due.
  - Added: no reminder is lost when the poller drops a superseded snapshot.

## Impact

- New code:
  - `src/budbattery/ui/reminder_actions.py` (registry and toast handler)
  - `src/budbattery/ui/tones.py` (tone catalog and player)
  - `src/budbattery/ui/reminder_dialog.py` (dialog controller and view model)
  - `src/budbattery/ui/qml/ReminderDialog.qml`
- Changed code:
  - `reminders.py`: `TimedFollowUp` and `evaluate_timed` (pure); `Reminder` gains `after_min`
  - `service.py`: `remind_again_after`; the timed follow-up kept in memory and evaluated on each poll; a level follow-up and a timed one replace each other
  - `poller.py`: reminder signal; `remind_again` and `remind_again_after` on the shared worker-thread chain with `track`; a poll at the due time
  - `ui/tray.py`: shows a message
  - `app.py`: wiring
- Not changed: `config.py`, because the timed follow-up is not saved.
- Dependencies: `PySide6-Addons` (QtMultimedia and its FFmpeg backend). A larger install, plus more files for packaging (11) to bundle and licence-check (LGPL, as Qt already is).
- Assets: `assets/tones/` (5 files) and new rows in `assets/LICENSES.md`.
- Tests:
  - the registry and the dialog view model, with fake handlers and fake readings
  - the timed follow-up in the engine and the service (fake clock)
  - the poller's reminder delivery, the remind-again threads and the due-time poll
  - the tone catalog's fallback
- Hardware checks: owner only.
