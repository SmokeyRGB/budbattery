# Proposal: 03-device-service

## Why

Change 02 delivered a stateless backend: each `Scan` is one snapshot with no memory of earlier scans. The tray (04), the popup (05) and the reminders (07) need state that only exists across scans. They need to know:
- which device is tracked
- what to show for it (one of the states S1–S8, ADR 0016)
- whether its value is stale
- when it was last seen connected and at what level

Without one service that owns this, each UI change would re-derive it and they would disagree.

## What Changes

- New `service.py` with a Qt-free `DeviceService` built on `Backend`, `Scan` and `Reading` (ADR 0018). It:
  - Takes one poll step at a time: it reads the backend, updates per-device state and returns an immutable snapshot. The timer, the worker thread and the Qt signals are added in change 04 (owner, 2026-12-09), so this change needs neither Qt nor PySide6.
  - Publishes one state S1–S8 for the tracked device in a fixed order where the first match wins: S8 Bluetooth off, S5 no devices known, S3 nothing tracked, S7 tracked device not found, S6 tracked device disconnected, S2 connected without a level, S4 stale, S1 live (owner, 2026-12-09).
  - Lists every known device with its display value, a live/not-live flag and a "last seen" time where one is known.
  - Remembers each device's last live value across scans. This is the carry-over from 02: a scan with the radio off can return an older stored value.
  - Marks a connected device's value stale when it has not changed for 60 minutes (S4; owner, 2026-12-09).
  - Handles a backend error by keeping the last snapshot, recording the error and logging it once per failure streak. A backend error is not a new state.
- New `config.py`: a JSON settings file in the user's app-data folder, written so that a crash mid-write cannot corrupt it. It stores:
  - the tracked MAC set. Empty means nothing is tracked; there is no auto-pick, and disconnecting never untracks (ADR 0016). Selecting a device replaces the set (MVP: one device).
  - for each tracked device: its name (for S7 "{name} not found"), its last live value and the time it was last seen connected, so S6 keeps "Last seen {time} ago" across restarts (owner, 2026-12-09).
- New wording for an unknown last-seen time: "Last seen: {percent}" when the app never saw the device connected. It is added to ADR 0016's list.
- New ADR 0019 records these decisions:
  - the service is Qt-free and change 04 adds the Qt bridge
  - state precedence
  - the 60-minute stale threshold
  - last-seen persistence
  - error handling

  ROADMAP.md (scope of 03 and 04, Status), CLAUDE.md (Architecture) and ADR 0016 are updated to match.

Out of scope:
- polling timer, worker thread, Qt signals, logging setup (change 04)
- poll interval and appearance settings (change 10; they extend the same config file)
- reminder logic (07), history in SQLite (12)
- de-duplicating the backend's per-scan conflict warning: ADR 0018 places it in 03, but the filter belongs where logging is configured (change 04). ADR 0019 records the move.
- a "loading" or "backend error" look in the UI: the service exposes "no scan yet" and the error, and changes 00/04/05 decide how to show them

## Capabilities

### New Capabilities
- `device-service`: Per-device state across scans, the tracked device's state S1–S8, staleness, last-seen value and time, and backend-error handling.
- `app-config`: The persisted user configuration file: location, format, safe writes, recovery from a damaged file, the tracked device set and the tracked devices' last-seen records. Later settings (change 10) extend this capability.

### Modified Capabilities
- None. `battery-backend` is used as it is.

## Impact

- Code: new `src/budbattery/service.py` and `src/budbattery/config.py`. In `backend/base.py`, the existing MAC check becomes a public helper, so config and service reuse it (no behaviour change). No new dependencies (`dependencies = []` stays; no PySide6).
- Tests: new `tests/test_service.py` and `tests/test_config.py`, using `FakeBackend`, a fixed clock and a temporary config path. No Qt, no hardware.
- Docs: new ADR 0019; ADR 0016 (last-seen wording without a time), ADR 0018 (where the warning de-duplication goes), CLAUDE.md "Architecture", ROADMAP.md (scope of 03 and 04, Status: PR #4 is merged).
- Consumers: change 04 calls the poll step from a worker thread and turns the snapshots into Qt signals. Change 05 renders them. Change 06 calls "track this device".
- Privacy: the config file holds real MACs and names. It lives in the user's app-data folder, never in the repo. Tests use synthetic MACs only.
