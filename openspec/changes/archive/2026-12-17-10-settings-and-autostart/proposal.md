# Proposal: 10-settings-and-autostart

## Why

Three app-wide settings can only be changed in code or not at all. The poll interval is the constant `POLL_INTERVAL_MS` in `app.py` (30 s). The appearance (System/Light/Dark) exists in `Theme.mode` but has no UI and is not saved. The app cannot start with Windows. The owner confirmed in the PR #7 review (2026-12-10) that the poll interval should be adjustable. ADR 0027 (2026-12-15) moved app-wide settings out of the Reminders window into a separate Settings window that this change builds, with the gear in the popup, "Settings" in the tray menu, menu icons and the segmented control.

The owner decided on 2026-12-16 (questions before this proposal):
- poll interval choices 15 s, 30 s and 60 s; 30 s stays the default
- "Start with Windows" also works when the app runs from source (before packaging in change 11)
- "Start with Windows" is off until the user turns it on; nothing is written to the registry before that
- the toggle respects Task Manager: an entry disabled in Task Manager's Startup tab shows as off, and turning it on enables it again

## What Changes

- **Settings window** (mock `design/settings/budbattery_settings.html`), with the same app-drawn frame as the Reminders window: rounded corners, shadow, its own title bar "budbattery Settings" with minimize and close, a fixed width, a height that follows its content, no manual resizing, a themed scroll bar. There is one window. It opens centred on the primary screen and closes with Esc. Settings apply at once; there is no Save button.
  - **Updates:** poll interval as a segmented control: 15 s, 30 s, 60 s.
  - **Startup:** "Start with Windows" toggle.
  - **Appearance:** theme as a segmented control: System, Light, Dark. The hints are "System follows the Windows app theme." and "The tray icon always follows the taskbar theme." (neither names a Windows version).
- **Entry points:**
  - a gear button next to Refresh in the popup header (closes the popup, opens the window)
  - a "Settings" item in the tray menu between "Open budbattery" and the separator
  - the tray menu items get icons (open, settings, quit), per the mock
- **Poll interval:** stored in `config.json`, read at start, applied at once when changed: the timer restarts with the new interval, without an extra poll. The popup footer ("Polling every 30 s") follows. Event-triggered polls and their follow-ups (5, 17, 22 s) are unchanged.
- **Appearance:** stored in `config.json` and applied at start; all app-themed windows switch at once. The tray icon and the tray menu keep following the taskbar theme.
- **Start with Windows:** a value named `budbattery` under `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`. Its command is the executable when packaged, and `pythonw.exe -m budbattery` from the running environment otherwise. The toggle shows on only when the value exists and Task Manager has not disabled it (`…\Explorer\StartupApproved\Run`). Turning it on writes the value and clears Task Manager's "disabled" mark; turning it off deletes the value. The registry is the source of truth, not `config.json`. A failed write puts the toggle back and says so.
- **New components:** `Toggle.qml` (switch) and `SegmentedControl.qml`, with the states in `design/components/code.html`. The window frame shared with the Reminders window moves into one component, so both windows use the same code (design D2).
- Docs: ADR 0028 (settings storage, autostart method), ROADMAP.md status, CLAUDE.md (poll interval no longer a constant), design/README.md (Settings window frame).

Out of scope:
- packaging, and checking the Run command of the packaged exe (change 11)
- a custom poll interval or other values than 15, 30 and 60 s
- settings per device, reminder settings (change 09's window)
- language selection, notification settings, Detail window (later changes)
- rewriting a Run value that points to an older path at start (design D6)

## Capabilities

### New Capabilities
- `app-settings`: the Settings window (how it opens, one instance, frame, size, theme, keyboard, text), and the poll interval and appearance settings: choices, defaults, applying them at once.
- `autostart`: starting the app when the user signs in to Windows: the Run value, its command when packaged and from source, Task Manager's disabled mark, default off, failure handling.

### Modified Capabilities
- `app-config`: added "App settings storage" (poll interval and appearance, defaults, invalid values); "Defaults when no file exists" includes the default settings.
- `app-runtime`: "Poll schedule" uses the configured interval and changes at runtime; "UI never waits for a scan or a save" covers settings saves.
- `ui-theme`: "Appearance follows the system by default" adds that the chosen appearance is saved and applied at start.
- `tray-status`: "Tray menu items" adds "Settings"; "Tray menu look" gives the items icons instead of no icon column.
- `tray-popup`: added "Settings button in the header"; "Footer" follows a changed interval; "Keyboard use" puts the gear after Refresh.

## Impact

- New code:
  - `src/budbattery/autostart.py` (Run and StartupApproved values through `winreg`; Qt-free)
  - `src/budbattery/ui/settings_window.py` (controller)
  - `src/budbattery/ui/qml/SettingsWindow.qml`, `Toggle.qml`, `SegmentedControl.qml`, `FramedWindow.qml` (frame shared with the Reminders window)
- Changed code:
  - `config.py`: a `Settings` value with parsing and saving
  - `service.py`: settings read at start and saved under the service lock (the service stays the only config writer, ADR 0025)
  - `poller.py`: change the interval at runtime; save settings on the worker chain
  - `ui/popup.py`, `ui/qml/Popup.qml`: the gear, the footer interval as a property
  - `ui/tray_menu.py`, `ui/tray.py`: the Settings item, icons
  - `ui/qml/RemindersWindow.qml`, `ui/reminders_window.py`: use the shared frame and placement code (no behaviour change)
  - `app.py`: wiring; `POLL_INTERVAL_MS` becomes the default only
- Assets: two Material Symbols SVGs (`open_in_new`, `power_settings_new`; Apache 2.0, recorded in `assets/LICENSES.md` first). `settings.svg` already ships.
- Dependencies: none new (`winreg` is in the standard library).
- Tests: settings parsing and round trip; the service save; the poller interval change; autostart with a fake registry; the window controller; the popup gear and footer; the tray menu items; a regression test that the Reminders window keeps its frame.
- Hardware checks: owner only (the window on Windows 10; sign out and in with autostart on, from source; Task Manager disable and re-enable).
