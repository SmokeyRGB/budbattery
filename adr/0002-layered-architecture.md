# 0002: Backend / service / UI layers with a fake backend

Status: Accepted (2026-12-08)

## Context
Later backends (BLE, Linux) are plausible, and the UI must be developable without hardware.

## Decision
Three layers: Backend (cfgmgr32 / WinRT) → `DeviceService` (state, history, alerts, polling) → UI (tray + popup), connected by Qt signals; history in SQLite. Backends implement one `Backend` protocol returning `Reading(mac, name, battery, connected, timestamp)`. A `fake.py` backend exists for UI work and tests. Reminder logic is a pure module (`reminders.py`) without Qt.

## Consequences
- Backend, service and reminder logic are testable without Qt and hardware.
- Polling (30–60 s) is the MVP mechanism; event-based updates are a later change.
- Files are created only when a change needs them (YAGNI).
