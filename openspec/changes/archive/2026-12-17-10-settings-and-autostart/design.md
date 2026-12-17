# Design: 10-settings-and-autostart

## Status

- 2026-12-16: proposed. Owner answers before the proposal: poll intervals 15, 30 and 60 s (30 s default); "Start with Windows" works from source too; off by default; Task Manager's disabled mark is respected and cleared when the user turns the toggle on. Waiting for the owner's approval of proposal, specs, design and tasks before any code (CLAUDE.md).
- 2026-12-16: gate 1.2 passed: the owner reviewed and approved proposal, specs, design and tasks without changes. Apply started on `feat/10-settings-and-autostart` (task 1.1, planner); implementation by Sonnet subagents, reviewed by the planner.
- 2026-12-16: tasks 2.1–2.4, 3.1 and 3.2 done by Sonnet subagent A, reviewed by the planner (diff of `config.py`, `service.py`, `poller.py`, `theme.py`, new `autostart.py` and the probe; no deleted behaviour). Matches D1–D6. Accepted deviations: `enabled()` also turns an `OSError` into `AutostartError` (the spec's read-failure case); `test_app.py::test_first_start_writes_the_default_config_file` expects the `settings` object (spec app-runtime "Config file created on first start"); `test_file_locked_at_startup_is_never_overwritten` keeps a top-level `poll_interval_s` as an opaque unknown key. Probe read-only on the planner's run: no Run value, no approval bytes, `enabled: False`. `.venv\Scripts\pythonw.exe` exists. Rerun by the planner: the six affected test files, 434 passed.
- 2026-12-16: tasks 4.1 and 5.1–5.3 done by Sonnet subagent B, reviewed by the planner. Every method removed from `reminders_window.py` reappears unchanged in `framed_window.py` (only the log label is now `window_label`); `RemindersWindowController` overrides `open` (nothing-tracked guard), `close` (clears the editor), `escape` (editor first) and `_on_hidden`. `RemindersWindow.qml` frame lines 1–200 are `FramedWindow.qml` with `titleIcon`, `contentWidth` and `escape()` as the only changes; the body moved unchanged. The Reminders tests were not edited (D7 gate met). Accepted deviations: `Toggle` and `SegmentedControl` are controlled components (input only emits `toggled()` / `chosen(value)`; the owner sets `checked` / `current`), so a failed registry write can show the read-back state (D9); `SegmentedControl` emits `chosen` for the current segment too, the controller de-duplicates; `Accessible.name` is set by the user of each control; one sentence added to the design system's sizes prose; the LICENSES.md "Planned" line names change 10's icons. Planner fix: `SegmentedControl.qml` used a bare `+ 2` / `+ 1` for its 1 px border; now `border.width`. Rerun by the planner: the window, control, token, literal, licence and translation tests, 212 passed; controls 24 passed after the fix.
- 2026-12-16: gate 3.3, first run by the owner: `--enable` wrote `"…\.venv\Scripts\pythonw.exe" -m budbattery`, `enabled: True`; `--disable` removed it. Task Manager listed the entry as "Python", which the owner found not descriptive. The Task Manager disable step (approval bytes) is still open. Owner decision: the source run starts through a uv GUI-script launcher `budbattery.exe` (D4), and Windows 11 must not break: with Smart App Control on, fall back to the signed `pythonw.exe`. Spec autostart "Startup command" and tasks 3.1–3.3 and 7.4 updated; task 3.1 reopened.
- 2026-12-16: tasks 3.1 and 3.2 redone by Sonnet subagent C, reviewed by the planner: `[project.gui-scripts] budbattery = "budbattery.app:main"` in `pyproject.toml` (`uv sync` builds `.venv\Scripts\budbattery.exe`; `uv.lock` unchanged); `startup_command(frozen, executable, smart_app_control)`, `smart_app_control_active` (HKLM read-only, injectable reader) and `current_command` per D4; the probe prints `Smart App Control: on/off`. Tests use temporary files instead of literal `C:\app\…` paths (accepted). Planner rerun: `tests/test_autostart.py` 35 passed; probe read-only: no Run value, Smart App Control off. Subagent full suite: 1546 passed, ruff clean.
- 2026-12-16: gate 3.3, second run by the owner: `--enable` wrote `"…\.venv\Scripts\budbattery.exe"`, Smart App Control off, `enabled: True`; Task Manager lists the entry as "budbattery.exe" (spec scenario corrected from "budbattery"); `--disable` removed it. Still open: steps 2 and 3 (disable in Task Manager, approval bytes, re-enable through the probe), which verify D5.
- 2026-12-16: gate 3.3 passed (owner, Windows 10). Disabled in Task Manager: approval bytes `01 00 00 00` + an 8-byte FILETIME, probe `enabled: False` (the enabled line was missing from the pasted output; the planner ran `Autostart.enabled()` on the exact bytes: False). `--enable` deleted the mark (`Approval bytes: none`); after reopening, Task Manager wrote `02 00 00 00 00 00 00 00 00 00 00 00` itself, read as enabled (planner check: True), and showed the entry enabled. `--disable` removed both values. Finding: the disabled first byte on this machine is `0x01`, not the `0x03` the secondary sources name; D5's odd-byte rule covers both. Task Manager rewrites the approval value when it opens, so an absent value and `02…` both mean enabled.
- 2026-12-16: tasks 3.4, 6.1 and 6.2 done by Sonnet subagent D, reviewed by the planner (ADR 0028 and its README row; `ui/settings_window.py`; `SettingsWindow.qml`; 50 new tests, `settings_window.py` added to `test_translatable.py`). Setting labels use `labelLg` (13 px, weight 500): the tokens have `bodyMd` at weight 400 only (D9). Tab order observed: minimize, close, 15 s, 30 s, 60 s, toggle, System, Light, Dark. Accepted deviations: a write that succeeds but whose read-back fails also shows the note (an unreadable state counts as a failure); the choice lists are constant properties; the card colours, the divider and the tray hint inside the Appearance card follow the mock; inline QML components (`Styled`, `Group`, `SettingRow`) instead of new files. Subagent full suite: 1619 passed, ruff clean; the new tests 3 of 3 runs.
- 2026-12-16: tasks 7.1 and 7.2 done by Sonnet subagent E, reviewed by the planner. `PopupController.settings()` dismisses, then emits `settingsRequested` (as `remind()`); `set_interval_s` reuses the existing rebuild/`viewChanged` path, since the footer is part of the view. Refresh and the gear share a right-anchored `Row`. `tinted_icon` renders 16/20/24/32 px pixmaps; `icon-size` is the `icon_sm` token. Edited existing tests (spec Tab order, the new menu item): the two popup Tab-order tests, `test_focus_does_not_carry_over_between_opens` (one more Tab stop), `make_menu`, `test_items_and_order`, `test_menu_strings_use_the_traymenu_context`, the tray controller's menu test. Accepted deviation: the tint test compares the most opaque pixel (alpha ≥ 240, RGB within 3), because the 16 px glyph never reaches alpha 255. Planner fix: a missing or invalid menu SVG raised `FileNotFoundError` from the menu's constructor, which would stop the tray at start; it now logs a warning and leaves the item without an icon (function first). Regression test `test_a_missing_icon_leaves_the_item_without_one_and_logs`. Sweep: the only other Python SVG loader, `tray_icon._draw_icon_svg` (change 00), raises the same way; out of scope, recorded for ROADMAP.md as its own change (task 7.4). Subagent full suite: 1619 passed, ruff clean; popup tests 3 of 3 runs.
- 2026-12-16: tasks 7.3 and 7.4 done by Sonnet subagent F, reviewed by the planner. `app.run`: `POLL_INTERVAL_MS` removed; `poll_interval_ms=None` uses the configured interval; the service is now created before the theme (after the single-instance check and the first-start save, so it stays the only writer), and `theme.mode` is set before `register_theme` and the popup's QML. The tray menu's Settings calls `popup.settings`, the same path as the gear (dismiss, then `settingsRequested`). The Settings window closes after the Reminders window and before the player stops. Tests pass a dict-backed `Autostart`; no test builds `WinRegistry`. Accepted additions: `tools/fake_tray.py` passes an in-memory `Autostart`, so the demo never writes the Run key; two extra app tests (tray menu closes the popup; shutdown order). Known test-only difference: with an explicit `poll_interval_ms` the Settings window still shows the configured value. Docs: CLAUDE.md (diagram, layout, Settings bullet), ROADMAP.md (Status, row 10 wording, row 11, Windows 11 hazard, `tray-icon-missing-svg`), design/README.md (Settings frame). Planner rerun: full suite 1627 passed, ruff clean, the change validates.
- 2026-12-17: owner checks 8.1–8.6 passed on Windows 10, running from source (Settings window opening and frame, poll interval 60 s with restart and device events, start with Windows including the Task Manager disabled mark, live appearance switching, tray menu icons, Reminders window frame). Code review 9.1 started.
- 2026-12-17: `/code-review high` returned 4 findings, checked by the planner. (1) "a minimized framed window stays minimized when reopened" rejected: a probe showed `show()` on a minimized frameless `QQuickWindow` returns it to `Windowed` (Qt's `show()` calls `showNormal()` on Windows), and `minimize()` uses `showMinimized` (framed_window.py:112-113). (2) Nuitka is not detected as packaged (`current_command` reads only `sys.frozen`, autostart.py:82) is real but belongs to change 11 (packaging). (3) two app tests flaky (test_app.py:743, :797) not reproduced: 3 of 3 runs of the reviewer's command passed (223 passed each). (4) the `poll_interval_ms` override is not shown in the Settings window (app.py:93-96 vs :151-153) is confirmed; it affects only tests and tools/fake_tray.py. Fixes wait for the owner's decision.
- 2026-12-17: owner approved fixes for findings 2–4, applied by the planner. (2) ROADMAP row 11 notes the Nuitka detection gap. (3) sweep of lost errors in app tests: `run_app` now keeps an exception raised by any `quit_when` step, quits and re-raises it after `run()` (it used to be printed and dropped by the Qt slot, leaving a later IndexError); the 15 s test stops the poller's follow-up polls before counting and reads the config through `saved_while_running`, which treats a file being replaced (PermissionError, partial JSON) as not saved yet. (4) a comment in `app.run()` says the `poll_interval_ms` override is for tests and tools only. Planner rerun: 1627 passed; the reviewer's command 223 passed; ruff clean; change valid. All tasks done.

## Context

Motivation and scope: [proposal.md](proposal.md). Required behaviour: the specs in [specs/](specs/). Visual source: `design/settings/budbattery_settings.html` (the "How it opens" and "Control states" panels to its right are reference, not UI; the native title bar with maximize in the mock is replaced by the app's frame, ROADMAP row 10). Component states: `design/components/code.html` ("Segmented control (change 10)", "Toggle").

Current state (main at `11fdf29`):
- The poll interval is `POLL_INTERVAL_MS = 30_000` in `app.py:41`, passed to `Poller(service, poll_interval_ms)` and, as seconds, to `PopupController(interval_s=…)`, which bakes it into the footer at construction (`popup.py:184`).
- `Theme` (`ui/theme.py`) already has `mode` (`system`/`light`/`dark`, `MODES`) with live switching; nothing sets it or saves it.
- `config.py` stores `tracked`, `last_seen`, `reminders`; other top-level keys survive in `Config.extra`. `DeviceService` is the only config writer (ADR 0025): every change replaces `self._config` under its lock and saves.
- `Poller._run_serial` runs work (`track`, `edit_rules`, …) on short daemon threads in call order; `Poller.wait()` joins them on shutdown, so work queued before Quit still finishes (`poller.py:115-122`, `238-251`).
- The Reminders window (change 09) owns its frame: `RemindersWindow.qml` lines 1–200 (shadow, card, title bar, Flickable, scroll bar, focus-scroll) and the placement code in `reminders_window.py:596-685` (work area, centre, keep on screen, max height, `startMove`, `minimize`, window creation).
- `TrayMenu` (`ui/tray_menu.py`) has two actions and hides the icon column in its stylesheet (`QMenu::indicator, QMenu::icon { width: 0; height: 0; }`).
- `assets/icons/settings.svg` ships; `open_in_new` and `power_settings_new` do not.

## Goals / Non-Goals

**Goals:**
- One place for each settings value at runtime and one writer of `config.json`.
- Settings window and Reminders window share one frame implementation.
- The registry state of "Start with Windows" is never cached: the toggle shows what Windows will do.

**Non-Goals:**
- A settings framework (registry of setting descriptors, generic rows). Three fixed settings do not justify it (YAGNI).
- An uninstall step that removes the Run value (change 11).
- Showing a message when the config file is read-only (the existing "Refused saves are logged once" covers it).

## Decisions

### D1. Settings value and storage

`config.py` gets a frozen `Settings(poll_interval_s=30, appearance="system", extra={})` and the constants `POLL_INTERVALS_S = (15, 30, 60)` and `APPEARANCES = ("system", "light", "dark")`. `Config.settings: Settings` defaults to `Settings()`. On load, a `settings` object is parsed field by field (an invalid field falls back with a warning; unknown fields go to `Settings.extra`); a non-object loads as defaults with a warning; a missing object loads as defaults silently. Every save writes `"settings": {"poll_interval_s": …, "appearance": …, **extra}`. `settings` joins `_KNOWN_KEYS`. `ui/theme.py` takes `MODES = APPEARANCES` from `config.py`, so the two lists cannot drift.

- Rejected: a second file `settings.json` (two files to keep consistent; the owner edits one file).
- Rejected: `QSettings` (registry storage on Windows; the owner reads and edits `config.json` by hand).
- Rejected: top-level `poll_interval_s` and `appearance` keys. One object keeps app-wide settings apart from device data; the existing "Unknown keys" scenario that used `poll_interval_s` as its example gets a neutral key.

### D2. One writer: the service saves settings

`DeviceService` gets `settings` (read under the lock; the value it loaded) and `set_settings(settings)`: under the lock, replace `self._config.settings` and save, only when the value differs. Settings are not part of `Snapshot`: they are app state, not device state, and nothing downstream of a poll needs them. `Poller.save_settings(settings)` runs `set_settings` on the serial chain like `edit_rules`, so the UI thread never waits for a scan or a save. Because `Poller.wait()` joins the serial threads at shutdown, a change made just before Quit is saved (spec app-runtime "A settings change is not lost on quit").

- Rejected: the Settings window saves through `ConfigStore` directly. The service's in-memory `Config` would not see the change and its next save would write the old settings back (lost update); ADR 0025 made the service the only writer for this reason.

### D3. Applying a change at once

`SettingsWindowController` (D9) holds the current `Settings` for the UI and emits `pollIntervalChosen(int)` and `appearanceChosen(str)` only when the value changes. `app.py` wires them:

- interval → `Poller.set_interval(ms)` (UI thread: `QTimer.start(ms)` restarts the countdown, so the next tick is one new interval later; no poll is started), `PopupController.set_interval_s(s)` (new: footer property with a change signal), then `Poller.save_settings(…)`
- appearance → `theme.mode = …`, then `Poller.save_settings(…)`

Event-triggered polls and the follow-up schedule (`Poller._follow_up`) are separate timers and stay untouched.

At start `app.run` reads `service.settings` after constructing the service, sets `theme.mode` before the popup's QML is loaded, and passes the interval to `Poller` and `PopupController`. `run(poll_interval_ms=…)` stays as an optional override (the fake runner and tests use short intervals); `None` means "use the configuration". `POLL_INTERVAL_MS` is removed; the default lives in `Settings`.

### D4. Autostart module

New `src/budbattery/autostart.py`, Qt-free, justified as the only Windows-registry writer of the app and testable without Windows:

- `startup_command(frozen: bool, executable: Path, smart_app_control: bool) -> str`: pure apart from file-existence checks. Frozen: `"<executable>"`. From source: `"<executable's folder>\budbattery.exe"` (the GUI-script launcher uv builds from `[project.gui-scripts] budbattery = "budbattery.app:main"` in `pyproject.toml`) when it exists and `smart_app_control` is False; otherwise `"<executable's folder>\pythonw.exe" -m budbattery`. It raises `AutostartError` when the chosen fallback `pythonw.exe` does not exist, so a console window can never start at sign-in.
  - Why the launcher (owner, 2026-12-16, after the first run of gate 3.3): Task Manager's Startup tab names an entry by the started file's version-info description, not by the Run value's name. `pythonw.exe` says "Python". uv's launcher has no version info (checked: FileDescription, ProductName and OriginalFilename empty), so Task Manager falls back to the file name. The launcher is unsigned (`pythonw.exe` is signed); it carries no download mark, so SmartScreen does not check it, and Defender does not block a file for being unsigned.
  - Why the fallback: Windows 11's Smart App Control can block unsigned programs it does not know, so with it on, the launcher could silently fail at sign-in. The app must work on Windows 11 too (owner, 2026-12-16), so with Smart App Control on or evaluating the signed `pythonw.exe` is used (Task Manager then says "Python"). `smart_app_control_active()` reads `HKLM\SYSTEM\CurrentControlSet\Control\CI\Policy` value `VerifiedAndReputablePolicyState` (0 off, 1 on, 2 evaluation; read-only, no admin needed); a missing key or value (Windows 10) counts as off; a read error or any non-zero value counts as on (the safe side). Source: Microsoft Learn names this DWORD under that key ([App Control for Business](https://learn.microsoft.com/windows/security/application-security/application-control/app-control-for-business/appcontrol), [Test your app with Smart App Control](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/test-your-app-with-smart-app-control)); the 0/1/2 mapping comes from secondary sources and, like the value itself, is unverified on a real Windows 11 machine. Any value other than 0 therefore counts as on.
  - `current_command()` combines both for the running process.
- A small `Registry` protocol (`read(path, name) -> (value, type) | None`, `write_string`, `delete`) with `WinRegistry` (`winreg`, `HKEY_CURRENT_USER` only) and a dict-backed fake for tests.
- `Autostart(registry, command_factory)` with `enabled() -> bool`, `enable()`, `disable()`. Errors from `winreg` (`OSError`) become `AutostartError` with the original logged.

The calls run on the UI thread: each is one or two local `HKCU` value operations. A worker thread would need a pending state in the toggle for no visible gain. If a call blocks in practice, this is the first thing the code review and the owner checks would show.

### D5. Task Manager's disabled mark

Task Manager keeps its Startup-tab state in `HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run`, a `REG_BINARY` value with the Run value's name. The commonly documented format is 12 bytes, first byte `0x02` (enabled) or `0x03` (disabled), followed by a FILETIME. Rule used here: **disabled when the value exists, is binary, and its first byte is odd**; a missing value means enabled. Not documented by Microsoft, so gate 3.3 checks it on the owner's Windows 10 before the UI uses it.

- `enabled()` = Run value `budbattery` exists **and** not disabled by that rule.
- `enable()` = write the Run value with the current command, then delete the `StartupApproved` value if it exists (absence = enabled).
- `disable()` = delete the Run value and the `StartupApproved` value; a missing value is not an error.

- Rejected: writing `02 00 …` instead of deleting. It leaves a value of ours behind and needs a FILETIME we would invent.
- Rejected: a Startup-folder shortcut or a scheduled task. A shortcut needs COM (`IShellLink`); a task needs `schtasks` (shelling out) or COM. The Run key is one value, per user, without admin rights.

### D6. The Run value is not rewritten at start

The app never changes the Run value on its own (spec autostart "Existing entries are not rewritten at start"). The toggle shows on whenever the value exists and is not disabled, whatever command it holds. Turning it off and on writes the current command.

- Rejected: rewrite at start when the command differs. During development a source run would take over the packaged exe's entry (or the reverse) without the user asking.
- Consequence: when the repo or venv moves, the old command silently fails at sign-in. Recorded under Risks; change 11 decides what an installed copy does.

### D7. One frame for both windows

The frame moves out of the Reminders window into:

- `ui/qml/FramedWindow.qml`: a `Window` with the shadow, rounded card, title bar (icon, title, minimize, close, drag to move), the scrolling body (`Flickable` + `ThemedScrollBar`), focus-scroll-into-view, the height binding to content within `maxHeight`, and the fixed width. Properties: `controller`, `titleIcon`, `contentWidth` (token), and a default property alias for the body content. Esc calls `controller.escape()`, so each window decides what Esc does (Reminders: close the editor first; Settings: close).
- `ui/framed_window.py`: `FramedWindowController(QObject)`, the lifecycle and placement code now in `reminders_window.py:312-357` and `596-685` (create on first `open`, show and activate, centre once on the primary work area, keep on screen, `maxHeight` per screen, `startMove`, `minimize`, `escape`, shutdown `close`). Subclasses give the QML file and hook `_on_hidden`.

`RemindersWindowController` and `RemindersWindow.qml` are ported onto them with no behaviour change; the debug line in `_keep_on_screen` stays but names the window. The existing tests in `tests/ui/test_reminders_window*.py` are the regression gate: they pass without edits except imports and object names that moved (each such edit is listed in Status).

- Rejected: copy the frame into `SettingsWindow.qml`. About 330 lines twice; change 09's review fix 3 (move up at the screen bottom) would have had to be found and fixed twice.
- Rejected: composition (a frame helper object the controller owns). The QML calls `controller.startMove()` etc.; with a base class both windows expose the same slots without forwarding code.

### D8. Toggle and segmented control

- `Toggle.qml`: a 40 × 24 px track with a 16 px knob (mock `w-10 h-6`, `w-4 h-4`), `checked`, `toggled()`; off: `surfaceContainerHighest` track, `outline` border and knob; on: `primary` track, `onPrimary` knob; hover and pressed per `components/code.html`; focus ring on keyboard focus only (as `IconButton`); `Accessible.role: Accessible.CheckBox` with `checkable`. Space and Enter toggle.
- `SegmentedControl.qml`: `model` of `{value, label}`, `current`, `chosen(value)`; one segment per entry, each its own tab stop, Enter and Space choose; selected segment filled as in the mock; `Accessible.RadioButton` per segment.
- New size tokens (design system document and `tokens.py`): `toggle_width` 40, `toggle_height` 24, `toggle_knob` 16, `settings_window_width` 520 (the mock's window). Colours, radii and motion come from existing tokens.
- `DialogButton`'s `segment` kind (the dialog's mode switch, change 08) stays as it is: different size and type style, and changing it is out of scope.

### D9. Settings window

`ui/settings_window.py`: `SettingsWindowController(FramedWindowController)` with properties `pollIntervalS`, `appearance`, `autostartOn`, `autostartNote`, `pollChoices` (15/30/60 with `qsTr`-able labels "%1 s") and slots `choosePollInterval(int)`, `chooseAppearance(str)`, `setAutostart(bool)`. On every `open` it reads `Autostart.enabled()` (spec "Toggle shows the real state"); a read error shows off plus the note. `setAutostart` calls `enable()`/`disable()`, then reads the state back; on `AutostartError` it logs, sets the note "Could not change the startup setting." and shows the read-back state. The note clears on the next toggle change and when the window hides.

`SettingsWindow.qml` = `FramedWindow` with the three groups of the mock (heading, label, one-line hint, control on the right), `titleIcon: "headphones"` and title "budbattery Settings". Text styles as in the mock: group headings `titleMd` in `onSurface`; setting labels `bodyMd` at medium weight in `onSurface`; hints `bodySm` in `onSurfaceVariant`. If `bodyMd` has no medium-weight variant in the tokens, use `labelLg` (weight 500) and record it in Status.

### D10. Entry points

- **Popup:** a gear `IconButton` (`settings` icon, accessible name "Settings") right of Refresh; `PopupController.settingsRequested` closes the popup first, like `remindersRequested`. Tab order: Refresh, Settings, Reminders, …
- **Tray menu:** `TrayMenu(on_open, on_settings, on_quit, light=…)`; order Open, Settings, separator, Quit. Choosing Settings closes the popup (right-click opens it, change 05) and opens the window.
- **Menu icons:** `tray_menu.tinted_icon(svg_path, colour)` renders the SVG with `QSvgRenderer` into pixmaps of 16, 20, 24 and 32 px (100–200% scaling) with the colour applied (`CompositionMode_SourceIn`), and returns a `QIcon` holding all four. Colour: the palette's `on_surface_variant` (mock: `text-…-on-surface-variant`). The icons are rebuilt in `set_light`. The stylesheet drops `QMenu::icon { width: 0 }` and keeps the indicator hidden. Icons: `open_in_new`, `settings`, `power_settings_new`.

### D11. Wiring and shutdown

`app.run` creates `Autostart(WinRegistry(), …)` and `SettingsWindowController(engine, autostart, settings)` after the Reminders controller, connects D3, `popup.settingsRequested` and the tray menu. Shutdown closes the Settings window next to the Reminders window, before the player stops. `run` gets an optional `autostart` parameter so tests pass a fake registry and never touch the real one.

### D12. Docs

- `adr/0028-settings-and-autostart.md`: D1–D2 (settings in `config.json`, one writer), D3 (live apply, no extra poll), D4–D6 (Run key, StartupApproved rule, command from source and packaged, off by default, no rewrite at start), D7 (shared frame). Row in `adr/README.md`.
- CLAUDE.md: the architecture diagram's "poll 30-60 s" becomes "poll 15, 30 or 60 s (Settings)"; "Settings holds app-wide settings only" names the window's frame; `framed_window.py`, `settings_window.py`, `autostart.py` in the layout.
- ROADMAP.md: Status line for 10; row 11 notes "check the Run command of the packaged exe (ADR 0028)".
- design/README.md: Settings row: the app's frame instead of the mock's native title bar, no maximize.

## Risks / Trade-offs

Pre-mortem: "Change 10 shipped and failed. Why?"

- [The StartupApproved rule is wrong on the owner's Windows; the toggle says on but Windows does not start the app] → gate 3.3 before the UI: the owner disables and enables in Task Manager while a script prints the bytes; then sign out and in (check 8.3).
- [`pythonw.exe` in the uv venv is a launcher that still opens a console, or does not exist] → `startup_command` refuses when the fallback is missing (message in the window); check 8.3 signs in with autostart from source and watches for a console window.
- [The uv launcher `budbattery.exe` is missing because `uv sync` was not run after the `pyproject.toml` change] → `startup_command` falls back to `pythonw.exe` (spec scenario "Launcher missing"); gate 3.3 checks the launcher path.
- [Windows 11 Smart App Control blocks the unsigned launcher at sign-in] → fallback to the signed `pythonw.exe` while it is on or evaluating (D4). Unverified on Windows 11: the policy value's name and whether Smart App Control also blocks unsigned DLLs of the source run (PySide6), which would stop a source run with Smart App Control on regardless of the command. Recorded as a Windows 11 hazard in ROADMAP.md; change 11 decides on code signing for the packaged exe.
- [Defender flags uv's launcher as a false positive] → not known for uv's launcher; check 8.3 watches for a Defender notice at sign-in, and the `pythonw.exe` fallback stays in the code.
- [Autostart from source breaks when the repo or venv moves; the toggle still shows on] → accepted for a development setup (D6); ADR 0028 records it; change 11 decides for the packaged exe.
- [The frame extraction regresses the Reminders window: Esc order, focus scrolling, move-up at the screen bottom, shrink after upload] → the unchanged Reminders tests are the gate (D7), and check 8.6 repeats the frame checks of 09 (9.6, 10.2b) on Windows 10.
- [`QTimer.start(ms)` on a running timer does not restart the countdown as assumed] → poller test with a fake clock: change at t=10 s of a 60 s timer, next tick at t=25 s for 15 s.
- [A settings save is lost because Quit stops the poller before the serial thread runs] → serial threads start at once and `wait()` joins them (`poller.py:115-122`); a test quits right after a change and reads the file.
- [Appearance switched from Settings while the reminder dialog is open was never checked (change 08 left it open)] → included in check 8.4.
- [The menu icons are blurry at 125% or 150%] → four pixmap sizes in one `QIcon` (D10); check 8.5 at the owner's scaling; the renders at 125/150/200% are a test of pixmap sizes only.
- [A 15 s interval doubles background work] → a poll is a few `cfgmgr32` calls (change 01, ~ms); 30 s stays the default.
- [Read-only config: the setting applies but is lost at restart, silently] → accepted; the existing one-time error log covers it (Non-Goals).

Hazards for the apply phase:
- Do not touch the real `HKCU\…\Run` from tests: every test uses the fake registry; `run()` gets the fake through its `autostart` parameter. The only real-registry runs are gate 3.3 and check 8.3, by the owner.
- `tests/test_repo_privacy.py`: example paths in specs and tests stay generic (`C:\app\…`), no user names.

## Migration Plan

Existing `config.json` files have no `settings` object: they load with the defaults, and the first save (any change, a poll's last-seen save, or quit) adds it. An older build reading a newer file keeps `settings` as an unknown key. No registry entry exists until the user turns the toggle on. Rollback: reverting the change leaves at most a `budbattery` Run value pointing at the source run, which the owner removes in Task Manager or by turning the toggle off before the revert.
