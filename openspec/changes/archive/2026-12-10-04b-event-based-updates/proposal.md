# Proposal: 04b-event-based-updates

## Why

The app polls every 30 s (ADR 0021), so the tray icon can take up to 30 s to show that a headset connected or disconnected. In check 8.2 of change 04 (2026-12-10) the owner found that wait too long and asked for Windows to trigger the update when a Bluetooth device connects or disconnects (ADR 0022, Proposed).

## What Changes

- **Spike first (on the owner's machine), then an approval gate.** A throw-away script under `spikes/device_events/` logs which Windows device notifications arrive when a headset connects, disconnects, and when Bluetooth is turned off and on. It also logs how long the battery property takes to hold a value after a connect. The candidate sources, in order:
  1. `CM_Register_Notification`, which fits the existing `cfgmgr32` backend
  2. WinRT `BluetoothDevice.ConnectionStatusChanged`, only if cfgmgr gives no usable signal

  The owner approves the chosen source and the follow-up delay before any app code is written (owner, 2026-12-10). ADR 0022 then becomes Accepted.
- **A device-change watcher** (new module). It subscribes to the Windows notifications chosen at the gate (2026-12-10, ADR 0022):
  - the Bluetooth radio's connect/disconnect event
  - Bluetooth device-instance events, for the radio turning on or off

  It reports any Bluetooth device connecting or disconnecting, not only the tracked one (owner, 2026-12-10). It re-opens the radio when the adapter returns after a driver restart or re-plug, and releases the radio when Windows asks to remove it. It does not read battery values or decide state; the backend and the service stay unchanged.
- **Triggered polls in `Poller`.** A notification triggers one poll at once and one follow-up poll after the delay set by the spike. A burst of notifications collapses into one request. A request that arrives while a poll is running is queued, and one more poll runs right after it ends; today such a timer tick is skipped (owner, 2026-12-10). The 30 s timer stays as a safety net.
- **The app keeps working without notifications.** If subscribing fails, the app logs it once and keeps working on the 30 s timer. The subscription is removed on quit.
- **No new runtime dependency.** The owner had allowed the WinRT packages as runtime dependencies if the fallback was needed (2026-12-10). The gate chose `cfgmgr32` sources only, so they stay in the `spike` group.
- **Docs.** ADR 0022 becomes Accepted, with the spike result. CLAUDE.md (layout, Architecture) and ROADMAP.md (Status) are updated.

Out of scope:
- updates on battery level changes while a device stays connected; those still come from the timer
- toasts on connect or disconnect (change 15)
- making the poll interval adjustable (change 10)

## Capabilities

### New Capabilities
- `device-change-events`: tells the app when Windows reports a Bluetooth device connecting or disconnecting, or the radio turning on or off. It covers subscribing, reporting on a non-UI thread, failing without breaking the app, recovering when the radio returns, never blocking the radio's removal, and unsubscribing on quit.

### Modified Capabilities
- `app-runtime`: "Poll schedule" gains triggered polls (immediate plus follow-up), the queued poll after a running one, and the fallback to timer-only polling. "Clean quit" gains removing the subscription.

## Impact

- New: `src/budbattery/device_events.py`, with tests under `tests/`. The final name and location are fixed in design.
- New (not shipped): `spikes/device_events/`.
- Changed: `src/budbattery/poller.py` (request API, queued poll, follow-up) and `src/budbattery/app.py` (wiring, shutdown), with tests in `tests/test_poller.py` and `tests/test_app.py`.
- Docs: `adr/0022-event-triggered-polls.md`, `adr/README.md`, CLAUDE.md, ROADMAP.md.
- Hardware: the spike and the final check need the owner's Windows 10 machine and a real headset. Windows 11 stays unverified.
