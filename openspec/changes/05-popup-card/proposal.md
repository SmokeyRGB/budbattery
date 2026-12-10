# Proposal: 05-popup-card

## Why

The app runs and keeps its tray icon current (changes 04 and 04b), but a left click does nothing. The only way to see more than the tooltip is the log file. The popup is the app's main screen: it explains every state (S1–S8, ADR 0016) and lists the devices Windows knows. Change 06 (device selection) adds its selector to this list, so 05 must come first (ADR 0015). In change 04's check 8.3 (2026-12-10), the owner also asked for a custom tray menu to replace the native one. It belongs here because its "Open budbattery" item needs the popup.

## What Changes

- **Popup.** A frameless QML window near the tray icon, built on the change 00 spike (ADR 0010). It opens with a left click on the tray icon and closes when it loses focus, on Esc, or on another click on the icon. It keeps the spike's close sequence (fade out, then hide) so the next open does not flicker. It follows the app theme live.
- **Header:** the app name and a Refresh button that polls at once.
- **Tracked device card** for every state:
  - S1 live: name, `84%`, bar, "Updated 20 s ago"
  - S2 no level yet
  - S3 nothing tracked
  - S4 stale
  - S5 no devices
  - S6 not connected, with and without a last-seen time
  - S7 not found
  - S8 Bluetooth off
  - "Looking for devices…" before the first scan
  - the backend-error look ("Can't read Bluetooth devices right now", last reading kept)

  The wording is ADR 0016's.
- **Read-only device list:**
  - "Connected" and "Not connected" subgroups.
  - "Not connected" is collapsed while any device is connected and expanded when none is.
  - Disconnected rows are muted, with no battery bar, and read "Last seen 2 d: 60%". The owner dropped the planned hollow dashed bar on 2026-12-10.
  - The tracked row reads "Tracked in tray".
  - No "Track this device" selector until change 06 (owner, 2026-12-10).
  - The list is hidden in S5, S8 and before the first scan.
- **Footer:** "Polling every 30 s" (the real interval) and "Quit budbattery" (owner, 2026-12-10). No Settings button until change 10.
- **Custom tray menu.** It replaces 04's native menu with "Open budbattery", a separator and "Quit". The menu is token-styled, with rounded corners, a soft shadow, no check-mark column, and hover and focus states. Its colours follow the **taskbar** theme, like the tray icon (owner, 2026-12-10).
- **Second start.** Starting the app again opens the running instance's popup (owner, 2026-12-10); until now the running instance only logged it.
- **Relative times** ("20 s", "3 h", "2 d") come from one formatter, as ADR 0016 requires.
- **BREAKING (spec only):** the requirements "Left click does nothing yet" and "Tray menu" (native look) in `tray-status` are replaced.
- **Removal:** `spikes/qt_popup/` is deleted. Its positioning logic and close sequence move into shipped code.

Out of scope: "Track this device" (06), sparkline, time left and history (13, 14), the Settings window and the Settings menu item (10), a configurable poll interval (10), translations (English only; strings go through `tr`/`qsTr`).

## Capabilities

### New Capabilities
- `tray-popup`: the popup window. Covers opening, closing, position, state content (S1–S8, looking, error), tracked device card, device list and its subgroups, header and footer actions, keyboard use, and the relative-time format.

### Modified Capabilities
- `tray-status`:
  - "Tray menu" becomes the custom, taskbar-themed menu with "Open budbattery" and "Quit".
  - "Left click does nothing yet" is removed; `tray-popup` now owns the left click.
- `app-runtime`: in "One instance per Windows user", a second start opens the running instance's popup instead of only being logged.

## Impact

- **New code:**
  - `src/budbattery/ui/popup.py`: pure view model from a snapshot, position function, controller that bridges to QML
  - `src/budbattery/ui/tray_menu.py`: custom menu
  - `src/budbattery/ui/qml/`: popup and its components
- **Changed code:**
  - `src/budbattery/ui/tray.py`: left click, menu
  - `src/budbattery/app.py`: wiring, QML engine, `instance.activated`, Refresh
  - `src/budbattery/poller.py`: a poll-now entry point without the 5 s follow-up
- **Tests:**
  - view model, formatter and position as plain unit tests
  - QML loads offscreen in light and dark
  - menu structure
  - `test_no_literal_colours.py` keeps covering the new QML
  - the `spikes/` path disappears from that test's scan
- **Tools:** `tools/fake_tray.py` opens the popup, so the owner can step through every state with fake data.
- **Docs:** `ROADMAP.md` Status; `design/README.md` (tray-menu row, removal of the "spike deleted by 05" note); ADR 0016 if wording is added (see design). No new dependency, asset or ADR is planned; the icons already in `assets/icons/` cover the mocks.
- **Hardware checks (the owner, on the owner's Windows 10 machine):** popup in the real tray (light and dark, 100/125/150% scaling, taskbar edges), flicker, focus loss, the menu's look and keyboard use, second start, and real device states.
