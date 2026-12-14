# 0026: Reminder handlers: separate reminder signal, QtMultimedia tones, a dialog that is not activated until clicked, and a timed follow-up

Status: Accepted (2026-12-14, owner answers in change 08 planning)

Amends [0007](0007-remind-again-and-modal-dialog.md) and [0013](0013-asset-licensing-and-tones.md). Partly supersedes [0025](0025-reminder-engine.md): its "not a time-based snooze" part and its "Default N".

## Context
Change 07 ([0025](0025-reminder-engine.md)) decides when a reminder fires. Nothing acts on it yet. [0007](0007-remind-again-and-modal-dialog.md) fixed the dialog's buttons and said "Remind again" is not a timer; [0013](0013-asset-licensing-and-tones.md) fixed the five shipped tones. Change 08 builds the handlers (tone, dialog, toast). The owner decided on 2026-12-14:
- the dialog and its picker are designed in change 08, not 00b; the owner's mock `design/reminder_modal_dialog/reminder_modal_dialog.html` is the design
- tones play through QtMultimedia (`PySide6-Addons`), not `winsound`
- copying an uploaded tone into app data moves to change 09
- "Remind again" offers minutes as well as a level, because earbuds often report in 10% steps, so a level follow-up a few percent lower may only fire when the device is nearly empty

## Decision
- **A separate reminder signal.** `Poller` emits `reminderFired` from `_deliver` before the `seq` check, so a reminder is not lost when the poller drops a superseded snapshot (the consequence recorded in 0025). It carries the snapshot, so handlers get the device name from the same scan.
- **A registry with one handler per action.** `ui/reminder_actions.py` maps each `Action` to one handler. A failing handler does not stop the others; an action without a handler is logged. A new action kind is one `Action` member, one handler and one registry entry.
- **Tones through QtMultimedia.** `PySide6-Addons` (same version as `PySide6-Essentials`) is a dependency; only QtMultimedia is imported from it. The player sets its output to the current default audio output on every play, because the headphones become the default output exactly when reminders fire. A missing, unknown or unplayable tone falls back to the default tone and is logged. The shipped tones are CC0 sounds from Freesound (amends 0013: seven tones, chime, synth, marimba, bird, ethereal, hum and chord, with the chime as default and no alarm; each recorded in `assets/LICENSES.md` before it is added).
- **The dialog is not activated until clicked.** It is shown always-on-top with `Qt.WindowDoesNotAcceptFocus` (`WS_EX_NOACTIVATE`), so it cannot take focus from a game or call. A click anywhere in it clears the flag and requests activation, so the keyboard works afterwards. It opens centred in the primary screen's available area. If the spike shows that this does not work on Windows 10, the dialog stays mouse-only, which goes back to the owner.
- **"Remind again" has two modes, minutes (default) and levels.** Minutes: 1, 2, 5, 10 or 15 min. Levels (owner, 2026-12-14, after hardware check 11.2): the live level (the lowest level seen while the dialog is open) minus 10, 20 and 30, shown as the target level, each kept only if it is above the reminder's floor (the highest rule threshold of the device below the reminder's level, 0 if none) and at least 1%. The mode switch shows whenever minutes are offered; its levels segment is disabled when no choice is left. `Reminder.floor` replaces `Reminder.suggested`. This supersedes 0025's "Default N" (half the level, none when a lower rule exists) and the "not a time-based snooze" part of 0025. "Snooze 30 min" and "Mute today" stay dropped.
- **The timed follow-up is in the engine.** `TimedFollowUp` and `evaluate_timed` in `reminders.py` (pure, with `now` as an argument); the service keeps it in memory for the tracked device. It fires once, at the first poll at or after its due time whose confirmed live level is at or below the threshold of the rule it came from, with that rule's actions and tone. The app polls at the due time. It is not saved. It is dropped without firing on disconnect, on a live level above the threshold, when a later reminder fires, when another device is tracked, and on quit. It fires on a poll, not on its own timer, so a reminder always comes from a confirmed live level.
- **One pending follow-up per device across both kinds.** Choosing a timed follow-up removes a saved level follow-up (one save); choosing a level follow-up clears the timed one. A fired timed reminder carries `after_min` (`Reminder` gains it as its last field).
- **Work leaves the UI thread.** `remind_again` and `remind_again_after` run on the poller's worker-thread chain, in click order after `track`.
- **Moved between changes:** the dialog design (with its picker) moves from 00b to 08; copying an uploaded tone into app data, and the upload validation, move to 09.

## Consequences
- A timed follow-up can fire up to one poll interval late: if the poll at the due time has no live level (S2), it fires at the next poll that has one.
- A timed follow-up does not survive a restart. It lasts at most 60 minutes (the dialog offers at most 15), so it has no value across one, and saving it would need a config migration.
- The wall-clock due time means that after sleep it fires at the first poll with a live level, and a backwards clock jump delays it.
- `PySide6-Addons` makes the install and the exe larger and ships FFmpeg libraries; change 11 must bundle them and handle their licence (Pending: the libraries' licence is not stated in the installed files, task 1.2 / `spike.md`).
- The Windows toast can be suppressed by Focus Assist, and an exclusive-fullscreen game can hide the dialog. The tone still plays.
- Verified on Windows 10 in the spike (2026-12-14, change 08 `spike.md`): the dialog is shown without taking focus and takes keyboard input after a click; playback follows the default output when the headset disconnects and reconnects, and the first play takes 125 ms; the toast appears, and Focus Assist hides it. Not yet seen: the toast with the app's level-tile icon, and whether Windows adds its own sound. The toast header names the sending process ("Python" when run from source), which matters for packaging (change 11).
- The owner picked the tones by listening (2026-12-14). Two CC-BY 4.0 candidates were rejected, so whether CC-BY tones may ship with in-app attribution stays unanswered (CLAUDE.md's CC-BY rule was never confirmed).
- ADR 0025's remaining decisions (latch, saved fired flags, lowest wins, rules per device, level follow-up lifetime) are unchanged.
