# 0022: Event-triggered polls on connect and disconnect

Status: Proposed (2026-12-10). Change 04b validates it with a spike on the owner's machine and finalises the mechanism. Partially supersedes [0002](0002-layered-architecture.md) ("event-based updates are a later change").

## Context
With polling every 30 s (ADR 0021), the tray shows a newly connected or disconnected device up to 30 s late. In check 8.2 of change 04 (2026-12-10) the owner found that wait too long and asked for an update triggered by Windows when a Bluetooth device connects or disconnects.

## Decision
- Event-triggered polls are part of the MVP, as change 04b (`event-based-updates`), right after 04 and before the popup (05).
- A Windows notification about the device starts a poll at once, plus a follow-up poll a few seconds later (the battery value may arrive after the connection). The 30 s poll timer stays as a safety net.
- Preferred source: `CM_Register_Notification` (device interface arrival and removal), which fits the existing `cfgmgr32` backend. WinRT `BluetoothDevice.ConnectionStatusChanged` only if cfgmgr gives no usable signal. Which events arrive, and how long the battery value takes, is measured in 04b's spike first; this ADR becomes Accepted with that result.

## Consequences
- The service and the backend stay as they are; the trigger feeds the existing `Poller` (ADR 0021).
- CLAUDE.md (Priorities) and ROADMAP.md (04b) list it as MVP.
