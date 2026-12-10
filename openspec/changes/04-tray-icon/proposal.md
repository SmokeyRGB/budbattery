# Proposal: 04-tray-icon

## Why

Changes 00 to 03 built the pieces separately: a backend that scans Bluetooth devices, a Qt-free `DeviceService` that turns scans into states S1–S8, and a tray icon painter that the owner approved. Nothing runs them yet. There is no app to start, nothing in the tray, and nobody calls `poll()` or `close()`. Change 04 is the first runnable app: a tray icon that shows the tracked device's level and keeps it current. Changes 05 (popup), 07/08 (reminders) and 10 (settings) all build on this process.

## What Changes

- **Runnable app** (`python -m budbattery`, later the packaged exe):
  - creates the `QApplication` with no main window
  - registers the fonts
  - wires `CfgmgrBackend` → `DeviceService` → tray
  - starts polling at once, then every 30 s
- **Single instance.** A second start exits at once and tells the running instance that it was launched. In 04 the running instance only logs this; 05 opens the popup on it. The single-instance check also makes 04 the point where `config.json` gets a single writer (ROADMAP hazard).
- **Polling off the UI thread.** A worker thread calls `DeviceService.poll()`, and each snapshot reaches the UI through a Qt signal. The UI never reads `DeviceService.snapshot`, because that property can wait for a disk save (ROADMAP hazard, 03 review finding 9). A tick that comes while a poll is still running is skipped.
- **Tray icon and tooltip for every state.**
  - S1–S8 map to the painter variants per ADR 0020; S4 shows the level and S5 shows "no device".
  - "No scan yet" and "backend error" use ADR 0016 wording; an error keeps the last icon and adds "· can't update" to the tooltip.
  - The icon is repainted only when what it shows changes.
- **Taskbar theme.** The tray follows `SystemUsesLightTheme`, not the app theme. Windows notifies the app when the setting changes (a registry change notification, no timer), and the icon is repainted within 1 s. If the notification cannot be set up, the theme is re-read with every poll.
- **Sizes for the tray's screen.** Besides 16/20/24/32 px, the icon carries `16 × device pixel ratio` of the primary screen (for example 28 px at 175%, 40 px at 250%), the only screen whose taskbar shows tray icons. It is rebuilt when Qt reports a scaling or primary-screen change. Windows then never scales a smaller image.
- **Tray menu** (native `QMenu`): only "Quit", in the menu's standard text colour (owner, 2026-12-10; the red Quit of change 00 design D11 was dropped). "Open budbattery" comes with 05, "Settings…" with 10. Left-clicking the icon does nothing yet.
- **Clean shutdown.** On Quit and on Windows session end (log off, shutdown, restart):
  - polling stops
  - an in-flight poll finishes (bounded wait)
  - `DeviceService.close()` runs once
  - the tray icon is removed
- **Logging.**
  - Rotating log file at `%LOCALAPPDATA%\budbattery\logs\budbattery.log`; INFO by default, DEBUG with `--debug`.
  - Uncaught exceptions are logged.
  - The backend's per-scan "battery conflict" warning is logged once per distinct conflict, not every 30 s (ADR 0019).
- **Fake-backend runner** (`tools/fake_tray.py`, not shipped). It drives the real tray through a scripted cycle of every state, with a temporary config file and a short poll interval. 04 is checked on fake data first, then on the real backend.
- **Wording.** ADR 0016 has no tray tooltip for S5 or for an error before the first scan. Proposed: "budbattery — no Bluetooth devices found" and "budbattery — can't read Bluetooth devices". ADR 0016 is amended once the owner approves them.

Out of scope: the popup and the left-click action (05), choosing the tracked device (06; for now the owner edits `config.json` by hand to test with real hardware), reminders (07/08), configurable poll interval, appearance and autostart (10), `.ts` extraction and translations, packaging (11), event-based updates (04b, owner, 2026-12-10).

## Capabilities

### New Capabilities

- `tray-status`: what the notification-area icon shows for each service snapshot:
  - variant and level
  - tooltip text
  - taskbar-theme following
  - icon sizes for the primary screen
  - the tray menu
- `app-runtime`: the process around the service:
  - single instance
  - poll cadence and worker thread
  - snapshot delivery to the UI
  - shutdown and session-end persistence
  - logging, including the conflict-warning de-duplication

### Modified Capabilities

- `app-config`: "Defaults when no file exists" changes. Loading still never creates the file, but the app now writes the default file once at its first start, so the owner can add a tracked MAC by hand before change 06 (owner, 2026-12-10).

`tray-icon-rendering` (the painter) and `device-service` are used as specified; their requirements do not change.

## Impact

- **New code:**
  - `src/budbattery/__main__.py`
  - `src/budbattery/instance.py` (single instance)
  - `src/budbattery/poller.py` (timer, worker thread, signal bridge)
  - `src/budbattery/logs.py` (logging setup, de-duplication filter)
  - `src/budbattery/ui/tray.py` (snapshot → look, tray controller, menu)
  - `src/budbattery/ui/taskbar_theme.py` (taskbar-theme change notification)
  - `tools/fake_tray.py`
  - tests for each, under `tests/` and `tests/ui/`
- **Changed code:** none planned in `service.py`, `config.py`, the backend or `tray_icon.py`.
- **Dependencies:** none new. `PySide6-Essentials` already contains `QtNetwork` (`QLocalServer`) and `QtWidgets`.
- **Docs:**
  - ADR 0016 (two tooltip texts, after approval)
  - ROADMAP.md (Status; the hazards on config single writer, snapshot reads and `close()` are resolved)
  - CLAUDE.md layout (the three new modules)
- **Manual checks by the owner** on the Windows 10 machine:
  - the real tray in each state
  - a taskbar theme switch and a scaling change
  - a second launch
  - Quit, then a log off with a connected device (the last-seen record must be saved)
