# 0019: Device service is Qt-free; state precedence, staleness and last-seen persistence

Status: Accepted (2026-12-09)

Adds to [0016](0016-tracked-set-and-device-list-states.md) and [0018](0018-backend-scan-contract.md). Replaces nothing in them, except that the de-duplication of the backend conflict warning moves from change 03 to change 04.

## Context
Change 02 delivered a stateless backend ([0018](0018-backend-scan-contract.md)): each `Scan` is one snapshot. The tray, the popup and the reminders need state that only exists across scans: the tracked device, its state S1–S8 ([0016](0016-tracked-set-and-device-list-states.md)), staleness, and when and at what level a device was last seen connected. Change 03 adds the device service that owns this. The owner decided on 2026-12-09:
- the service is Qt-free, and change 04 adds the timer, the worker thread and the Qt signals
- the last-seen data of tracked devices is persisted
- the stale threshold is 60 minutes
- the state precedence is S8 → S5 → S3 → S7 → S6 → S2 → S4 → S1

## Decision
- **Qt-free service.** `service.py` and `config.py` import neither Qt nor PySide6. `DeviceService.poll()` and `track()` return an immutable snapshot. Change 04 owns the `QTimer`, the worker thread that calls `poll()`, the bridge from snapshots to Qt signals, the logging setup (including a filter that de-duplicates the backend's per-scan conflict warning) and the call to `close()` on quit and on session end. No listener registry in the service.
- **State precedence.** The tracked device gets the first state that applies: S8 Bluetooth off, S5 no devices known, S3 nothing tracked, S7 tracked device not in the scan, S6 not connected, S2 connected without a level, S4 stale, S1 live.
- **Staleness.** `STALE_AFTER = 60 minutes`, a module constant. A connected value is stale when it has not changed for more than 60 minutes, counted from the first scan of the current connection that showed it. A change or a new connection restarts the count. A disconnected device or a `None` value is never stale.
- **Per-device memory.** The service keeps, per MAC across scans:
  - the last live value
  - the last-seen time: the timestamp of the last scan in which the device was connected *with a battery level*, so the time and the value shown with it belong together (owner, 2026-12-09, after the code review)
  - the value's start time

  For a disconnected device it shows the last live value, not a newer-looking but older stored value (the carry-over from 0018). A device never seen live shows the stored value with an unknown last-seen time. A device missing from a scan counts as not connected.
- **Last-seen persistence.** For tracked MACs only, the config stores a record with the name and, once known, the last live value and last-seen time. Tracking always writes the name, so a device tracked while disconnected keeps its name in S7 (owner, 2026-12-09, after the code review).
  - Writes happen only when a device becomes tracked, when the tracked device's live value changes, when it goes from connected to not connected or leaves the scan, and on `close()`; never once per poll.
  - After a restart, the record's value and time are used only if the device is not connected and its stored value equals the record's value in the first scan that lists it. Otherwise the stored value is shown with no last-seen time, and the record keeps only the name.
  - A false match is accepted: only the time can be too old, never the percentage.
  - A cold start with Bluetooth off can still show an older stored value without a time when it differs from the record. This is the case ADR 0018 already accepts.
- **Errors keep the last snapshot.** A `BackendError` is not a state. The previous snapshot is kept with the error and the start of the failure streak. The first failure of a streak logs at warning level, later ones at debug, and the recovery at info. Other exceptions propagate.
- **Config file.** One UTF-8 JSON file, `%APPDATA%\budbattery\config.json`, written atomically (temporary file in the same folder, then `os.replace`). A damaged file is renamed to `config.json.bad` (an existing one is kept; the next goes to `config.json.bad.1` and so on) and the defaults are used. A UTF-8 byte order mark is accepted, because Windows editors write one. Hand-edited MACs are normalised to upper case with colons. If the file exists but cannot be read, a damaged file cannot be moved aside, or its format version is newer or unknown, the app runs with the defaults and refuses every save for that session, so the real file is never overwritten (owner, 2026-12-09).
- **Poll order.** Overlapping polls are ordered by a sequence number taken before the scan, not by scan timestamps, so a clock set back does not freeze the app. Unknown top-level keys survive a save, so later settings (change 10) extend the same file. JSON rather than `QSettings` because the service is Qt-free.
- **One MAC rule.** `backend/base.py` exposes `is_valid_mac`, which config and service reuse.

## Consequences
- Change 04 must call `poll()` from a worker thread, bridge the snapshots to Qt, configure logging with the conflict-warning filter and call `close()` on quit and on Windows session end.
- After a crash while the tracked device is connected, the persisted last-seen time can lag by up to one value step.
- The config file has a single writer only once change 04's single-instance check exists. Until then, last write wins.
- The UI shows "Battery data may be outdated" for an idle connected device after an hour. The wording is muted and says "may"; the threshold is one constant.
- How the tray and popup show "no scan yet" and a persistent backend error is open for changes 00, 04 and 05. The service exposes both.
- The config file holds real MACs and names. It lives in the user's app-data folder, never in the repository.
