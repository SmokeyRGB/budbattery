# 0002: Backend / service / UI layers with a fake backend

Status: Accepted (2026-12-08). Return type partially superseded by [0018](0018-backend-scan-contract.md) (2026-12-09): `Backend.read()` returns a `Scan` holding the readings and the Bluetooth-off flag, not readings alone. The layers, the `Reading` fields and the fake backend are unchanged. "Event-based updates are a later change" superseded by [0022](0022-event-triggered-polls.md) (2026-12-10).

## Context
Later backends (BLE, Linux) are plausible, and the UI must be developable without hardware.

## Decision
Three layers: Backend (cfgmgr32 / WinRT) → `DeviceService` (state, history, alerts, polling) → UI (tray + popup), connected by Qt signals; history in SQLite. Backends implement one `Backend` protocol returning `Reading(mac, name, battery, connected, timestamp)` (since 0018: wrapped in a `Scan`). A `fake.py` backend exists for UI work and tests. Reminder logic is a pure module (`reminders.py`) without Qt.

## Consequences
- Backend, service and reminder logic are testable without Qt and hardware.
- Polling (30–60 s) is the MVP mechanism; event-based updates are a later change. (Superseded by [0022](0022-event-triggered-polls.md), 2026-12-10: event-triggered polls move into the MVP as change 04b; the poll timer stays.)
- Files are created only when a change needs them (YAGNI).
