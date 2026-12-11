# Proposal: 06-device-selection

## Why

The popup (change 05) lists every device Windows knows, but the list is read-only, so the only way to track a device is to edit `config.json` by hand. Without a tracked device the app stays in S3 and the tray shows no level. The tracked MAC set, its persistence and `DeviceService.track()` already exist (change 03); the UI to use them does not. See ROADMAP item 06 and ADR 0005 / 0016.

## What Changes

- **Select a device in the popup list.** Every row, connected or not, can be activated by click, Enter or Space. Activating a row tracks that device and replaces the previous one (ADR 0005). Disconnected devices can be selected; the card then shows S6 (ADR 0016).
- **Row look, from the design mock (`design/tray_popup/`):**
  - A radio indicator at the right edge of each row (`radio_button_checked` when tracked, `radio_button_unchecked` otherwise; both icons are already in `assets/icons/`).
  - The tracked row has the `primaryContainer` fill.
  - Hover state on selectable rows.
  - The keyboard focus ring of the ui-theme capability.
  - The list gets the heading "Track this device".
- **Immediate feedback.** After a selection the card, the list and the tray icon and tooltip show the new device at once, from the snapshot `track()` returns, without waiting for the next poll.
- **Persistence off the UI thread.** `track()` saves `config.json` with `fsync` under the service lock (ADR 0021 forbids the UI thread from waiting on it), so the selection runs on a worker and publishes its snapshot through the poller's existing signal.
- **Not found stays tracked.** A tracked device that Windows no longer lists (S7) stays tracked and shows its card; it has no row to pick, so it is replaced only by picking another device (ADR 0005, unchanged).
- **BREAKING (spec only):** the `tray-popup` requirement "Device rows" no longer says the list offers no way to select a device; the scenario "Read-only" is replaced.

Out of scope: untracking (an empty tracked set is only the first-run state; owner decision needed, see design Open Questions), multi-device tracking, per-device settings, reminders on the tracked device (07–09), changes to the service, config or backend.

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `tray-popup`: "Device rows" is replaced by "Device row content" (radio indicator, selected fill), "Keyboard use" (rows join the Tab order); new requirements "Select a device to track" and "Selection takes effect at once". "Tracked device card per state" is unchanged: S3, S6 and S7 already cover the results.

## Impact

- **Changed code:**
  - `src/budbattery/poller.py`: `track(mac)` runs `DeviceService.track` on a worker thread and emits `snapshot`
  - `src/budbattery/ui/popup.py`: `trackRequested` signal and a `track(mac)` slot for QML
  - `src/budbattery/app.py`: wiring `popup.trackRequested → poller.track`
  - `src/budbattery/ui/qml/DeviceRow.qml` (button behaviour, radio, hover, focus, selected fill) and `Popup.qml` (list heading, Tab order, scroll-to-focus)
  - `src/budbattery/ui/popup_view.py`: list heading text, accessible name of a row
- **Unchanged:** `service.py`, `config.py`, backend, `tray.py` (it already follows `snapshot`).
- **Tests:** poller track tests (off the caller's thread, snapshot emitted, invalid MAC logged and ignored), view model, QML selection in light and dark offscreen, `test_translatable.py` and the no-literal-colour/size tests keep covering the new QML; `tools/fake_tray.py` lets the owner select among fake devices.
- **Docs:** `ROADMAP.md` Status, `design/README.md` (selector row is implemented), ADR 0016 wording line ("Track this device"). No new dependency or asset. No new ADR planned.
- **Hardware checks (the owner, on the owner's Windows 10 machine):** select a connected and a disconnected device in the real popup, restart the app and see the choice persist, rename or remove a tracked device (S7), keyboard use, light and dark.
