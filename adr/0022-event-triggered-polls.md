# 0022: Event-triggered polls on connect and disconnect

Status: Accepted (2026-12-10, owner, after change 04b's spike; evidence in `openspec/changes/archive/2026-12-10-04b-event-based-updates/validation.md`). Partially supersedes [0002](0002-layered-architecture.md) ("event-based updates are a later change"). Partially superseded by [0024](0024-battery-freshness-after-connect.md) (2026-12-11): the single 5 s follow-up becomes a schedule (5, 17 and 22 s; 22 s added 2026-12-13), which also runs once after the first poll at app start.

## Context
With polling every 30 s (ADR 0021), the tray shows a newly connected or disconnected device up to 30 s late. In check 8.2 of change 04 (2026-12-10) the owner found that wait too long and asked for an update triggered by Windows when a Bluetooth device connects or disconnects.

Change 04b's spike (2026-12-10, Windows 10, one headset, normal user rights) logged four sources side by side:
- **Radio handle event.** `CM_Register_Notification` on the Bluetooth radio's handle delivered `GUID_BLUETOOTH_HCI_EVENT` on every connect and disconnect, including earbuds going into and coming out of the case. Each event carried the device address and a connected flag. The node property `{83DA…} 15` (ADR 0017) followed within 0.1–0.4 s.
- **Generic device events.** Device-interface and device-instance notifications for all devices showed no Bluetooth device on a connect or disconnect. Only audio endpoints (`SWD\MMDEVAPI`) appeared, and those are not Bluetooth-specific. When Bluetooth was turned off or on, the same notifications fired for every Bluetooth node.
- **Battery value.** It did not change in any step, so the delay until a fresh value arrives after a connect is unknown.
- **WinRT.** Not run; not needed.

## Decision
- Event-triggered polls are part of the MVP, as change 04b (`event-based-updates`), right after 04 and before the popup (05).
- Sources (all `cfgmgr32`, no new dependency):
  - **Connect and disconnect:** `GUID_BLUETOOTH_HCI_EVENT` on the radio handle (opened through `GUID_BTHPORT_DEVICE_INTERFACE` with access 0).
  - **Bluetooth off and on:** device-instance events, filtered to the Bluetooth enumerators, also when no device is connected.
  - **Radio returns:** the handle is closed when Windows reports the radio being removed, and re-opened when the radio interface arrives again (driver restart, adapter re-plugged).
- A notification starts a poll at once, plus one follow-up poll **5 s** later. The 5 s value was set by the owner, because the battery delay could not be measured; it covers the measured connected-flag lag with margin. The 30 s poll timer stays as a safety net and picks up a battery value that arrives later.
- WinRT `ConnectionStatusChanged` was not needed. The WinRT packages stay in the `spike` dependency group.

## Consequences
- The service and the backend stay as they are; the trigger feeds the existing `Poller` (ADR 0021).
- The immediate poll can run before Windows updates the connected flag (lag up to about 0.4 s). The queued and follow-up polls cover that.
- Still unverified: behaviour after sleep and resume, the radio-handle re-open on a real driver restart, and Windows 11.
- CLAUDE.md (Priorities) and ROADMAP.md (04b) list it as MVP.
