# 0006: Reminder rules: level + set of actions, fire once per downward crossing

Status: Accepted (2026-12-08)

## Context
The owner wants self-set levels with different reminder kinds, e.g. "40%: signal tone", "15%: popup".

## Decision
- A rule = battery level + a set of actions (signal tone, modal dialog, toast), at least one. Several rules per tracked device; add, edit (level, actions) and remove. Rule colour (green/amber/red) is derived from the level.
- A rule fires once when the level crosses the threshold downward while connected, and re-arms when the level rises above it. Never fires from stale or disconnected values. No rules on rising levels.
- Default rule on first run: signal tone at 15%, editable and deletable.
- One handler per action kind in the UI layer; the set is extensible. Logic lives in pure `reminders.py`, unit-tested with fake readings.
- Toasts use `QSystemTrayIcon.showMessage`.

## Consequences
- The design mock's single tone dropdown is not enough; the rule editor (level, actions, tone picker) is designed in change 00.
