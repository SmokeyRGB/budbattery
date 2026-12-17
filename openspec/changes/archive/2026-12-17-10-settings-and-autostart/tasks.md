# Tasks: 10-settings-and-autostart

Legend:
- **[MANUAL – owner]** needs the owner's machine. Real device names, MACs and user paths stay in chat.
- **[GATE]** stops the work until the owner approves.

All MACs, names and paths in code, tests and docs are synthetic (`02:00:00:00:00:NN`, "Example Buds", `C:\app\…`). No test touches the real registry: every autostart test uses the fake registry of D4.

Every group that changes code ends with `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` passing.

## 1. Branch and approval

- [x] 1.1 Create `feat/10-settings-and-autostart` from an up-to-date main (`11fdf29` or later, PR #15 merged) and move the untracked `openspec/changes/10-settings-and-autostart/` onto it. Verify: `git status` shows only the change folder as new, and `openspec validate 10-settings-and-autostart --strict` passes.
- [x] 1.2 **[GATE]** **[MANUAL – owner]** Approve proposal, specs, design and tasks. Verify: the approval and any changes are recorded in design.md Status.

## 2. Settings storage, service and poller (design D1–D3; specs app-config, app-runtime)

- [x] 2.1 Add `Settings`, `POLL_INTERVALS_S`, `APPEARANCES` and `Config.settings` to `config.py` per D1, with parsing and saving. Verify with `tests/test_config.py`:
  - round trip of 60 s and `dark`
  - no `settings` object: defaults, no warning
  - `poll_interval_s: 45`: 30 s with a warning, appearance kept; `appearance: "blue"`: `system` with a warning; `settings: "x"`: defaults with a warning; `true` as an interval is invalid
  - an unknown field inside `settings` survives a save
  - the existing "unknown key" test uses `future_option` instead of `poll_interval_s`
  - a fresh `Config()` saved writes both fields
- [x] 2.2 Set `ui/theme.py`'s `MODES` from `config.APPEARANCES` (D1). Verify: `uv run pytest tests/ui/test_theme.py` passes and `grep -n "MODES = " src/budbattery/ui/theme.py` shows the import, not a literal tuple.
- [x] 2.3 Add `DeviceService.settings` and `set_settings` per D2. Verify with `tests/test_service.py` (in-memory store): the loaded settings are returned; `set_settings` saves once with the new value and keeps tracked, last-seen and reminders; the same value saves nothing; a save failure is logged and the value stays in memory.
- [x] 2.4 Add `Poller.set_interval(ms)` and `Poller.save_settings(settings)` per D2 and D3. Verify with `tests/test_poller.py`:
  - `set_interval` starts no poll; with a 60 s timer changed 10 s after a tick to 15 s, the next tick comes 15 s after the change (fake or measured with short intervals)
  - the follow-up schedule after a device change is unchanged by `set_interval`
  - `save_settings` runs on the serial chain after an earlier `edit_rules`, and a `stop()` plus `wait()` right after `save_settings` still saves (the file holds the new value)

## 3. Autostart (design D4–D6; spec autostart)

- [x] 3.1 Write `src/budbattery/autostart.py` per D4 and D5: `startup_command`, `smart_app_control_active`, `current_command`, the `Registry` protocol, `WinRegistry`, a fake registry in the test module, `Autostart` and `AutostartError`; add `[project.gui-scripts] budbattery = "budbattery.app:main"` to `pyproject.toml` and run `uv sync`. Verify with `tests/test_autostart.py`:
  - commands: frozen `C:\Programs\budbattery\budbattery.exe` gives the quoted path; source `C:\app\.venv\Scripts\python.exe` with `budbattery.exe` present and Smart App Control off gives `"C:\app\.venv\Scripts\budbattery.exe"`; launcher missing, or Smart App Control on, gives `"C:\app\.venv\Scripts\pythonw.exe" -m budbattery`; missing `pythonw.exe` on the fallback path raises `AutostartError` (temporary folder)
  - `smart_app_control_active`: missing key or value → False; `0` → False; `1`, `2` or any other non-zero → True; a read `OSError` → True with a log line (fake reader, no real HKLM read in tests)
  - `enabled()`: no Run value → False; Run value, no approval value → True; approval first byte `0x03` → False; `0x02` → True; approval value not binary → True with a debug log
  - `enable()` writes the Run value and deletes a disabling approval value; `disable()` deletes both, and is quiet when they are missing
  - an `OSError` from the registry becomes `AutostartError` and is logged
  - nothing is written by constructing `Autostart` or calling `enabled()`
  - after `uv sync`, `.venv\Scripts\budbattery.exe` exists
- [x] 3.2 Write `spikes/autostart_probe/probe.py` (not shipped): prints the `budbattery` Run value, `Smart App Control: on/off` (from `smart_app_control_active`) and the `StartupApproved\Run` bytes in hex, `Autostart.enabled()`, and, with `--enable` / `--disable`, calls the module. Verify: `uv run python spikes/autostart_probe/probe.py` prints "Run value: none" on a machine without the entry and writes nothing.
- [x] 3.3 **[GATE]** **[MANUAL – owner]** On Windows 10, with the probe:
  1. `--enable`, then open Task Manager → Startup: the entry is listed as "budbattery.exe" (not "Python") and enabled; the probe shows the command `"…\.venv\Scripts\budbattery.exe"`, `Smart App Control: off` and `enabled: True`.
  2. Disable it in Task Manager; the probe shows the approval bytes (record the first byte) and `enabled: False`.
  3. `--enable` again; reopen Task Manager: enabled.
  4. `--disable`; Task Manager no longer lists it; the probe shows no values.

  Record the bytes and results in design.md Status (no user paths). If the first byte does not follow D5's rule, stop and take it back to the owner.
- [x] 3.4 Write `adr/0028-settings-and-autostart.md` per D12 with the gate 3.3 evidence, and its row in `adr/README.md`. Verify: the links in ADR 0028 and the README row resolve, and `uv run pytest tests/test_repo_privacy.py` passes.

## 4. Shared window frame (design D7; regression of spec reminder-settings)

- [x] 4.1 Move the frame into `ui/qml/FramedWindow.qml` and `ui/framed_window.py` (`FramedWindowController`) per D7, and port `RemindersWindow.qml` and `RemindersWindowController` onto them. Esc goes through `controller.escape()` (Reminders: editor first, then close). Verify:
  - `tests/ui/test_reminders_window.py`, `test_reminders_window_qml.py` and `test_reminders_window_view.py` pass; every edit to them is an import or a moved object name, and each is listed in design.md Status
  - `git diff --stat` shows `RemindersWindow.qml` shrinking by the frame part
  - new `tests/ui/test_framed_window.py` with a minimal test window: centred on first open, moved up when it grows past the work area bottom, `maxHeight` from the window's screen, `startMove` and `minimize` reach the window, `close()` deletes it and later `open()` does nothing

## 5. Assets, tokens and components (design D8, D10; specs app-settings, asset-licensing)

- [x] 5.1 Add the rows for `open_in_new` and `power_settings_new` (Material Symbols, Apache 2.0, same source form as the other icons) to `assets/LICENSES.md` **before** adding the SVGs to `assets/icons/`. Verify: `uv run pytest tests/test_asset_licences.py` passes.
- [x] 5.2 Add `toggle_width` 40, `toggle_height` 24, `toggle_knob` 16 and `settings_window_width` 520 to `design/budbattery_design_system.md` and `ui/tokens.py`, exposed through the QML theme. Verify: `uv run pytest tests/ui/test_tokens.py tests/ui/test_theme.py` passes.
- [x] 5.3 Write `Toggle.qml` and `SegmentedControl.qml` per D8 and `design/components/code.html`. Verify with offscreen tests in `tests/ui/test_controls_qml.py`:
  - toggle: click, Space and Enter switch it and emit once; off and on use the colour tokens of D8 in light and dark; disabled ignores input; the focus ring shows on Tab, not on click
  - segmented control: three segments, the current one in the selected look; click, Space and Enter emit `chosen` with the value; each segment is its own Tab stop; disabled ignores input
  - `tests/ui/test_no_literal_colours.py` and `test_no_literal_sizes.py` pass with both files

## 6. Settings window (design D9; spec app-settings, autostart)

- [x] 6.1 Write `SettingsWindowController` per D9 with an injected `Autostart` (fake registry). Verify with `tests/ui/test_settings_window.py`:
  - `choosePollInterval(60)` emits `pollIntervalChosen(60)` once; the same value emits nothing; a value outside 15/30/60 is ignored with a warning
  - `chooseAppearance("dark")` emits once; the same value or an unknown one emits nothing
  - `open` reads the registry each time: on after enabling outside, off after disabling outside
  - `setAutostart(True)` with a failing registry: `autostartOn` is the read-back state, the note reads "Could not change the startup setting.", the error is logged; the note clears on the next change and on hide
  - a second `open` reuses the window
- [x] 6.2 Write `SettingsWindow.qml` on `FramedWindow` per the mock and D9. Verify with offscreen tests:
  - title "budbattery Settings"; the three groups in order with the spec's hints; no text names a Windows version
  - current values are selected on open; choosing a segment calls the controller
  - Tab order: minimize, close, 15 s, 30 s, 60 s, toggle, System, Light, Dark (or the order the frame gives, recorded in Status); Esc closes
  - with a 300 px work area the content scrolls; on a 1040 px work area no scroll bar shows
  - `test_translatable.py` covers the new QML and Python files

## 7. Entry points, wiring and project docs (design D3, D10–D12; specs tray-popup, tray-status, ui-theme, app-runtime)

- [x] 7.1 Popup: the gear button right of Refresh, `PopupController.settingsRequested` (closes the popup), and `set_interval_s` with a footer change signal. Verify with `tests/ui/test_popup_qml.py` and `test_popup_view.py`: the gear in every state including S3; activating it closes the popup and emits once; Tab goes Refresh → Settings → Reminders; after `set_interval_s(60)` the footer reads "Polling every 60 s" without reopening.
- [x] 7.2 Tray menu: "Settings" between "Open budbattery" and the separator, icons per D10. Verify with `tests/ui/test_tray_menu.py`: order and texts; each action has an icon with pixmaps at 16, 20, 24 and 32 px; the icon colour is `on_surface_variant` of the light and of the dark palette after `set_light`; "Settings" calls its callback once; the stylesheet no longer hides `QMenu::icon`.
- [x] 7.3 Wire D3 and D11 in `app.py`; remove `POLL_INTERVAL_MS`; `run(poll_interval_ms=None, autostart=None)`. Verify with `tests/test_app.py` and a `FakeBackend`:
  - a config with 60 s and `dark`: the poller interval is 60 s, the footer says 60 s, `Theme.dark` is True before the popup loads
  - choosing 15 s in the controller changes the poller interval and the footer, starts no poll, and the file holds 15 after the save
  - choosing "Dark" then quitting at once leaves `"appearance": "dark"` in the file
  - the tray menu's Settings and the popup gear open the one Settings window; Quit closes it
  - the run with an explicit `poll_interval_ms` still uses that value (fake runner)
- [x] 7.4 Update CLAUDE.md, ROADMAP.md and design/README.md per D12; add the follow-up `tray-icon-missing-svg` (the tray icon painter `tray_icon._draw_icon_svg` raises on a missing or invalid SVG instead of drawing without the glyph; found in change 10's review) to ROADMAP.md's later items; add the Windows 11 hazard of D4 (Smart App Control and the unsigned launcher; code signing for change 11) to ROADMAP.md's hazards and row 11. Verify: `grep -n "30-60 s\|POLL_INTERVAL_MS" CLAUDE.md ROADMAP.md` shows no stale mention, and `uv run pytest tests/test_repo_privacy.py` passes.

## 8. Owner checks on hardware

Run from source on the owner's Windows 10 machine (100% scaling unless a step says otherwise).

- [x] 8.1 **[MANUAL – owner]** Open Settings from the popup gear and from the tray menu.
  - The window comes to the front with focus; a second open reuses it.
  - Frame, light and dark match the mock (except the native title bar).
  - Drag and snap work, there is no resize, minimize and restore work, and Esc and close hide it with the tray staying.
- [x] 8.2 **[MANUAL – owner]** Poll interval: choose 60 s; the popup footer says 60 s; the log shows scheduled polls 60 s apart and no extra poll at the change. Restart: still 60 s. Connect the headset: the immediate poll and its follow-ups still come.
- [x] 8.3 **[MANUAL – owner]** Start with Windows (from source): turn it on; sign out and in; the app starts with its tray icon, no console window and no window. Disable it in Task Manager; open Settings: the toggle is off. Turn it on: Task Manager shows it enabled. Turn it off: Task Manager no longer lists it.
- [x] 8.4 **[MANUAL – owner]** Appearance: with Windows apps in light, choose Dark: the popup, the Reminders window and the Settings window switch at once; the tray icon and the tray menu do not. Trigger a reminder dialog (a 99% rule) and switch the appearance while it is open: it switches too. Restart: Dark from the start. Choose System: back to the Windows theme.
- [x] 8.5 **[MANUAL – owner]** Tray menu: three items with icons, crisp at 100% and at one other scaling the owner uses (125% or 150%), in a light and a dark taskbar.
- [x] 8.6 **[MANUAL – owner]** Reminders window after the frame move (D7): repeat 09's frame checks: rounded corners and shadow, drag and snap, the height grows with the editor and shrinks after Save, moves up near the screen bottom, Esc closes the editor first, the themed scroll bar.

## 9. Review

- [x] 9.1 Run `/code-review high` on the branch. Fix findings only with the owner's approval, sweep the whole defect class for each, and name the sweep in the commit message. Update design.md Status with the outcome.

## Workflow follow-up

- Commit only when the owner asks. Push and open the PR only with the owner's explicit yes.
- Archive the change on its branch and push it into the open PR before merge (owner's standing practice for this project).
- The owner merges.
