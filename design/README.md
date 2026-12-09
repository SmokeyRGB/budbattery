# design/ — how to read this folder

These files are **visual reference** (Tailwind HTML mocks plus a token document), not shippable code. The app is built with PySide6 (QML for popup, windows and dialog; Widgets for the tray). Open any `code.html` in a browser to look at it.

Product decisions in `CLAUDE.md` and `ROADMAP.md` take precedence over everything here. The mocks were edited on 2026-12-08 to match them. This file lists what changed and what to ignore, so a new session does not "restore" removed things.

## Ignore in every mock

- Preview-only controls: the state switcher ("Live / Stale / Disconnected"), the level switcher, every `theme-toggle` button, and the fake Windows taskbar strip in `tray_popup`. They are not part of the UI.
- The Tailwind setup, CDN links and Material Symbols font. Nothing is shipped from them; icons are exported as SVG files with licences recorded.
- Sample data (device names, `v1.4.0`, dates). Synthetic.

## Deliberate deviations from the original mocks

| Topic | Rule |
|---|---|
| Windows version | Windows 10 and 11. No Mica, acrylic, backdrop blur or Win11-only effects. "Translucent" surfaces in the mocks are solid or ~95% opaque in the app. We draw rounded corners and shadows ourselves. |
| Charging | Not tracked (earbuds disconnect in the case). Removed: the "100% Fully charged" rule, the "Charging session ended" activity row. Do not add charging UI. |
| Reminder rules | A rule = level + a set of actions (tone, dialog, toast). The mocks show the tone as a dropdown plus text; the real rule row also needs level editing and per-action toggles (design in change 00). |
| Dialog buttons | "Remind again at N%" and "Got it". Removed: "Snooze 30 min", "Mute today". "Remind again" is a one-time lower threshold, not a timer. |
| Time left, sparkline, history | Non-MVP. Mocks show them; the MVP popup card and dialog render without them. |
| Detail and Settings windows | Ordinary windows: no "Back to popup" arrow, no theme toggle (Settings → Appearance has System/Light/Dark). |
| Percent format | `84%` everywhere, no space. |
| Tray icon | The mock's 32px tile (border, number, bar) is the large-size variant only. Windows shows 16px icons at 100% scaling, so the real icon is rendered at the device-pixel size and may simplify to a bold number on a status colour at small sizes. Final design is decided in change 00 from real renders. Tray icon follows the **taskbar** theme, not the app theme. |
| Fonts and icons | Must be bundled and allow private and commercial use (OFL and Apache are fine), recorded in `assets/LICENSES.md`. |
| Tray icon content | Shows the tracked device's level as a number (`84`), painted at runtime. No per-percent assets. |
| Missing components | `components/*.html` sticker sheets referenced by the design doc do not exist. Derive hover/focus/disabled states from the screens and add them in change 00. |
| Not designed yet | Rule editor, empty/error states (no devices, Bluetooth off, tracked device not found, bad upload, nothing tracked (S3), device-list subgroups, disconnected row style), tray right-click menu, keyboard focus styling, segmented control states, S6 and list rows without a known last-seen time ("Last seen: 90%"), a "no data yet / backend error" look. |

## Files

- `budbattery_design_system.md` — tokens (colours, type, spacing, radii, motion) and voice. Source for `tokens.py` and the QML theme.
- `tray_popup/` — flyout: tracked device card, device list grouped Connected / Not connected, with "Track this device".
- `device_detail_history/` — Detail window (non-MVP content: chart, time left).
- `settings/` — reminder rules, poll interval, autostart, appearance.
- `reminder_modal_dialog/` — modal reminder dialog.
- `tray_icon_states_32px_64px/` — tray icon states (see tray icon rule above).
