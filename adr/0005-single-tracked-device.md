# 0005: MVP tracks exactly one device

Status: Accepted (2026-12-08)

## Context
The UI lists all candidate devices and lets the user choose which to track. Multi-device tracking is wanted only later.

## Decision
- Opening the UI lists all known devices (connected or not); the user selects one to track. Selecting another replaces it.
- Only the tracked device gets tray display, reminders, history and visualization. Live levels may be shown for untracked devices in the list.
- The model stores a set of tracked MACs so multi-device is an addition, not a migration. No multi-device UI or logic now (YAGNI).
- The selection persists. A tracked device that is not found shows as disconnected/not found and is never silently untracked.

See also [0016](0016-tracked-set-and-device-list-states.md): it adds to this ADR and replaces nothing in it.

## Consequences
- `multi-device-tracking` is a roadmap item under "Later".
