# 0007: "Remind again at N%" and a non-focus-stealing modal dialog

Status: Accepted (2026-12-08)

## Context
The mock's dialog offered "Snooze 30 min" and "Mute today". At low levels earbuds are empty within 30 minutes, so a time snooze is useless.

## Decision
- Dialog buttons: "Remind again at N%" and "Got it". "Remind again" creates a one-time follow-up threshold below the current level; N is adjustable. It is not a timer.
- "Snooze 30 min" and "Mute today" are dropped.
- Default N: roughly half the current level, never below 1%, hidden if a lower rule already exists. The picker UI is designed in change 00/08.
- The dialog is modal but shown always-on-top without taking keyboard focus, so a stray Enter during a call or game cannot dismiss it.

## Consequences
- The rules engine supports one-time follow-up thresholds.
