# 0025: Reminder engine in the device service: latch with saved fired flags, lowest wins, rules per device

Status: Accepted (2026-12-14, owner answers in change 07 planning)

Partly superseded by [0026](0026-reminder-handlers.md) (time-based follow-up and "Default N"): "Remind again" also offers minutes; a timed follow-up is not saved and is dropped on disconnect, charge, a later reminder, tracking another device and quit.

Amended by [0027](0027-reminder-settings.md) (rule edits: fired flags and follow-ups after an edit).

Amends [0006](0006-reminder-rules.md) and [0007](0007-remind-again-and-modal-dialog.md). Replaces nothing in them, except the points named under Decision.

## Context
[0006](0006-reminder-rules.md) says a rule "fires once when the level crosses the threshold downward" and re-arms on a rise. It does not say what happens at app start, after a reconnect or after tracking a device, when there is no earlier level to cross from. [0007](0007-remind-again-and-modal-dialog.md) says "Remind again" creates a one-time threshold with a default N of "roughly half", but not how long that follow-up lives. Neither says where the logic runs, how rules are stored, or what happens when one drop reaches several rules. Change 07 builds the engine. The owner decided on 2026-12-14:
- a rule fires once from the first live level at or below its threshold, and the fired flag is saved
- when one step reaches several rules, only the lowest threshold fires
- rules are stored per device and kept after switching the tracked device
- a "Remind again" follow-up is dropped on charge or on disconnect, and saved otherwise

## Decision
- **The engine runs in the service.** `reminders.py` holds pure value types and functions (`evaluate`, `with_follow_up`, `suggested_remind_again`) and imports neither Qt nor `service.py` nor `config.py`. `DeviceService.poll()` calls `evaluate` under its lock for the tracked device only. The service is the only config writer, so rules, fired flags and last-seen records cannot overwrite each other. A separate engine with its own save would write back a stale copy of `tracked` or `last_seen`.
- **A latch, not a crossing.** A rule is armed until it fires. The first confirmed live level (state S1) at or below its threshold fires it once, also right after an app start, a reconnect or tracking. A fired rule re-arms when a live level is above its threshold. A level that only rises to the threshold does not re-arm it. Stale (S4), unconfirmed (S2) and not-connected values never fire or re-arm a rule. Failed polls change nothing.
- **Fired flags are saved.** They are kept per rule level in `config.json`, so restarting at 12% does not repeat the 15% reminder. A rule is identified by its level; levels are unique per device.
- **Lowest wins.** When one evaluation reaches several armed rules (and the follow-up), only the lowest threshold fires, a rule beating the follow-up on a tie. All reached rules count as fired. At most one reminder fires per poll, so a tone and a dialog never come back to back from one drop.
- **Rules per device.** Entries are keyed by MAC and kept for devices that are no longer tracked, so switching back restores the rules. Tracking a different device clears that device's fired flags and follow-up, so its first live level is judged afresh. A tracked device with no entry gets the default rule (tone at 15%, default tone) in memory; it is saved with the next save. An empty rule list stays empty. The format version stays 1: an older build keeps the key and writes it back.
- **Follow-up lifetime.** Only one follow-up is pending. It fires once, with the actions and tone of the reminder it came from, then is removed. It is dropped without firing when a live level rises above the threshold of the rule it came from (`rearm_above`, carried over when a follow-up is made from a follow-up), and when a successful poll shows the tracked device not connected. Otherwise it is saved and survives a restart. `remind_again` is refused (returns False) when the reminder is for a device that is no longer tracked, and raises `ValueError` for an N outside 1 to the reminder's level minus 1.
- **Default N.** Half the reminder's level, rounded down, at least 1%: 15% gives 7%, 10% gives 5%, 2% gives 1%. There is none when the level is 1% or lower, or when the device has a rule with a lower threshold (that reminder will come anyway).
- **No hysteresis.** Re-arm happens at the first level above the threshold.

## Consequences
- A device that hovers around 15%/16% in 1% steps can fire the 15% rule again on every dip. Earbuds report in 10% steps and ADR 0024's confirmation removes node flicker, so this is recorded as a hazard. A hysteresis margin would be a one-line change in `evaluate` plus an ADR.
- The first reminder after a start or connect can come up to about 22 s late, because S1 needs a confirmed value (ADR 0024). This is intended.
- A saved fired flag means that if the device was charged and drained elsewhere while the app was closed, there is no reminder at the next start. A full charge seen live re-arms.
- A Bluetooth link flicker (ADR 0024: about 3.5 s after Bluetooth on) drops a pending follow-up. The rule itself stays fired, so nothing repeats.
- A read-only config session (ADR 0019) cannot save fired flags, so a restart may repeat a reminder.
- `Snapshot.reminder` holds the reminder of one poll only. `poller._deliver` drops a poll snapshot when a `track()` snapshot with a higher `seq` was delivered first, so re-tracking the same device during the poll that fires can lose one reminder. Change 08 delivers reminders so that cannot happen (owner, 2026-12-14). The stored snapshot never holds a reminder, so the `snapshot` property and a superseded poll cannot hand one out twice.
- `remind_again` accepts any N below the level the reminder fired at. If the level has meanwhile dropped to N or below (the user answered late), the follow-up fires at the next poll. Change 08's picker keeps N below the current live level (owner, 2026-12-14, change 07 code review).
- `remind_again` saves the config under the service lock; change 08 calls it from a worker thread, like `track`.
- Editing a rule's level (change 09) makes it a new, armed rule and fires at the next poll if the level is already below it.
- The config holds one small entry for every device ever tracked. There is no cleanup.
- An unknown action written by a later version is dropped on load and lost on the next save.
- Change 08 acts on `Snapshot.reminder` and calls `DeviceService.remind_again`. Change 09 edits the rules. Rules store `tone: null` for "the default tone"; change 08 picks it (ROADMAP open question 2).
