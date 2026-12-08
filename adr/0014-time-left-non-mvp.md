# 0014: Time-left estimate is non-MVP and per-device

Status: Accepted (2026-12-08)

## Context
The mocks show "~6 h 40 m left" on the card, in the dialog and on the Detail view. It needs history data, which arrives in Phase 3.

## Decision
- Time left is a planned non-MVP feature (roadmap change 14), computed from each device's own discharge data (linear fit over recent discharge, smoothing for 10% steps, shown only with enough points).
- The MVP card and dialog render without time left, sparkline or history link.

## Consequences
- Dialog and card layouts must degrade gracefully when the estimate is absent.
