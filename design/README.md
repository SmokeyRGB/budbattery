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
| Reminder rules | A rule = level + a set of actions (tone, dialog, toast). Rules are edited in the Reminders window (`settings/reminder_settings.html`, change 09). No rule names and no on/off switch (owner, 2026-12-15): a rule that is not wanted is deleted. The window has the app's own frame (rounded corners, shadow, title bar with minimize and close, fixed width, height follows its content, no manual resizing, themed scroll bar) instead of the native frame in the mock, and uploaded tones have a delete button (owner, 2026-12-15). |
| Dialog buttons | "Remind again" and "Got it". "Remind again" opens the choices and hides "Got it": minutes (default; 1, 2, 5, 10, 15 min) or levels (levels are the live level minus 10, 20 and 30, above the next lower rule and at least 1%; the switch always shows while minutes are offered; levels are disabled when none is left), one-time ([ADR 0026](../adr/0026-reminder-handlers.md)). Removed: "Snooze 30 min", "Mute today". |
| Time left, sparkline, history | Non-MVP. Mocks show them; the MVP popup card and dialog render without them. |
| Detail and Settings windows | Ordinary windows: no "Back to popup" arrow, no theme toggle (Settings → Appearance has System/Light/Dark). Reminders have their own window, opened from the bell on the tracked device's card (change 09); Settings holds app-wide settings only (change 10). The Settings window has the app's own frame, as the Reminders window (title bar with minimize and close, no maximize, no resizing), instead of the native title bar in `settings/budbattery_settings.html`. |
| Percent format | `84%` everywhere, no space. |
| Tray icon | The final design is `tray_icon/approved.png` ([ADR 0020](../adr/0020-design-system-in-code.md)): one bordered tile for every state, Segoe UI digits, `100` condensed, a level bar at every size. `tray_icon_states_32px_64px/` is superseded by it. The icon is rendered at the device-pixel size for the current DPI and follows the **taskbar** theme, not the app theme. |
| Fonts and icons | Must be bundled and allow private and commercial use (OFL and Apache are fine), recorded in `assets/LICENSES.md`. Two families ship: Plus Jakarta Sans (display, headline, title) and Instrument Sans (body, label, mono with `tnum`). Source Code Pro is dropped; older mocks still load it, ignore that. |
| Tray icon content | Shows the tracked device's level as a number (`84`), painted at runtime. No per-percent assets. |
| Component states | Default, hover, focus and disabled states of button, toggle, list row, battery bar, subgroup header and the "Track this device" selector are in `components/code.html`. |
| Designed in 00 | Empty/error states (S2–S8, no scan yet, backend error) in `popup_states/`. Device-list subgroups, the disconnected row style and rows without a last-seen time in `tray_popup/`. Keyboard focus styling, hover and disabled states in `components/`. Tray right-click menu in `tray_menu/`. |
| Disconnected bar | Devices that are not connected show **no** battery bar, in rows and on the S6 card. The mocks still show a hollow dashed bar; ignore it (owner, 2026-12-10, change 05; [ADR 0023](../adr/0023-no-bar-for-disconnected-devices.md)). |
| Reminder dialog | `reminder_modal_dialog/reminder_modal_dialog.html` (the owner's mock) is the source of truth; `code.html` there is superseded. Its subtitle is the reminder text (e.g. "Your 15% reminder"); time left and the tone name are not shown. The dialog opens centred in the primary screen's work area. |
| Designed in 09 | Rule editor, rule rows, tone list and upload states including rejections, in `settings/reminder_settings.html` (00b was merged into 09, owner, 2026-12-15). Component states of the toggle chip, radio row and segmented control are in `components/code.html`. The Settings window mock `settings/budbattery_settings.html` belongs to change 10. The "Remind again" picker is designed in change 08. |

## Files

- `budbattery_design_system.md` — tokens (colours, type, spacing, radii, motion) and voice. Source for `tokens.py` and the QML theme.
- `tray_popup/` — flyout: tracked device card, device list grouped Connected / Not connected, with "Track this device".
- `device_detail_history/` — Detail window (non-MVP content: chart, time left).
- `settings/reminder_settings.html` — Reminders window: rule list, rule editor, tone list and upload states (change 09).
- `settings/budbattery_settings.html` — Settings window: poll interval, autostart, appearance (change 10). Not in the mock: below the Appearance group, the sentence "This software uses libraries from the FFmpeg project under the LGPLv2.1." and a "Third-party licences" link that opens the notices file (change 11, owner, 2026-12-17; FFmpeg's licence checklist). Controls use the Basic style on every Windows version (change 11).
- `reminder_modal_dialog/` — modal reminder dialog.
- `popup_states/` — popup states S1–S8, "Looking for devices…" and the backend-error look, light and dark.
- `components/` — component states (default, hover, focus, disabled), light and dark.
- `tray_menu/` — tray right-click menu. Shipped by change 05 as a custom, token-styled menu following the taskbar theme (owner, 2026-12-10).
- `tray_icon/approved.png` — the approved tray icon design (ADR 0020).
- `tray_icon_states_32px_64px/` — **superseded** by `tray_icon/approved.png`; kept for history.
