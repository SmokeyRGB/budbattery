# Architecture Decision Records

Decisions made with the owner on 2026-12-08 (planning session). Format: Status, Context, Decision, Consequences. A new decision that changes an old one gets a new ADR; the old one is marked `Superseded by NNNN`.

Statuses: **Accepted** (confirmed by the owner), **Proposed** (agreed direction, must be validated by a named change before it is final).

| # | Decision | Status |
|---|---|---|
| [0001](0001-openspec-workflow.md) | Plan and build through OpenSpec, one change per roadmap item | Partially superseded by 0015 |
| [0002](0002-layered-architecture.md) | Backend / service / UI layers with a fake backend | Accepted; return type partially superseded by 0018, "event-based updates later" by 0022 |
| [0003](0003-cfgmgr32-backend.md) | Read battery via ctypes + cfgmgr32, not PowerShell | Accepted |
| [0004](0004-connected-check.md) | A separate connected check is mandatory | Accepted; method partially superseded by 0017 |
| [0005](0005-single-tracked-device.md) | MVP tracks exactly one device | Accepted |
| [0006](0006-reminder-rules.md) | Reminder rules: level + set of actions, fire once per downward crossing | Accepted; amended by 0025 |
| [0007](0007-remind-again-and-modal-dialog.md) | "Remind again at N%" and a non-focus-stealing modal dialog | Accepted; amended by 0025 and 0026 |
| [0008](0008-no-charging-state.md) | Charging state is not tracked | Accepted |
| [0009](0009-windows-10-compat-function-first.md) | Windows 10 + 11, function first, design second | Accepted |
| [0010](0010-qml-ui-toolkit.md) | QML for windows, Widgets for the tray | Accepted |
| [0011](0011-runtime-painted-tray-icon.md) | Tray icon is a runtime-painted number, DPI and taskbar-theme aware | Accepted; details in 0020 |
| [0012](0012-design-folder-source-of-truth.md) | `./design` is the visual source of truth, adapted to decisions | Accepted |
| [0013](0013-asset-licensing-and-tones.md) | Assets must allow private and commercial use; shipped tones (seven since 0026) | Accepted; amended by 0026 |
| [0014](0014-time-left-non-mvp.md) | Time-left estimate is non-MVP and per-device | Accepted |
| [0015](0015-change-order-and-pyproject-ownership.md) | 01 creates pyproject.toml; 00's Qt spike waits for it; popup-card before device-selection | Accepted |
| [0016](0016-tracked-set-and-device-list-states.md) | Empty tracked set means nothing tracked; states S1–S8; device-list subgroups | Accepted; amended by 0019; row style and S6/S7 headlines superseded by 0023 |
| [0017](0017-connected-check-method.md) | Connected check reads node property `{83DA…} 15`; WinRT is a cross-check; battery-node rule settled in 0018 | Accepted (battery-node rule settled in 0018) |
| [0018](0018-backend-scan-contract.md) | Backend returns a `Scan` (readings + Bluetooth-off); battery and name rules per device | Accepted; partially superseded by 0019 and 0024 |
| [0019](0019-device-service.md) | Device service is Qt-free; state precedence, staleness (60 min) and last-seen persistence | Accepted |
| [0020](0020-design-system-in-code.md) | Design system in code: tokens with a drift test, two font families, tray painter in change 00 | Accepted |
| [0021](0021-app-runtime.md) | App runtime: single instance (lock file + local socket), poll thread, shutdown and session end, logging | Accepted (2026-12-10, change 04 group 8) |
| [0022](0022-event-triggered-polls.md) | Event-triggered polls on connect and disconnect (MVP, change 04b); partially supersedes 0002 | Accepted (2026-12-10, change 04b spike); partially superseded by 0024 |
| [0023](0023-no-bar-for-disconnected-devices.md) | Devices that are not connected: no bar, no percent, name and status line separate; supersedes parts of 0016 | Accepted (2026-12-10, change 05) |
| [0024](0024-battery-freshness-after-connect.md) | Battery value freshness after a connect: confirmed values only (15 s settle), most recent change wins, follow-ups at 5, 17 and 22 s (change 06b; 22 s added 2026-12-13); partially supersedes 0018 and 0022 | Accepted (2026-12-11, change 06b gate) |
| [0025](0025-reminder-engine.md) | Reminder engine in the device service: latch with saved fired flags, lowest wins, rules per device, follow-up lifetime, default N; amends 0006 and 0007 | Accepted (2026-12-14, owner answers in change 07 planning); partly superseded by 0026 (time-based follow-up) |
| [0026](0026-reminder-handlers.md) | Reminder handlers: separate reminder signal, QtMultimedia tones, dialog not activated until clicked, timed follow-up ("Remind again" in minutes or levels); amends 0007 and 0013, partly supersedes 0025 | Accepted (2026-12-14, owner answers in change 08 planning) |
| [0027](0027-reminder-settings.md) | Reminders window opened from the bell on the tracked card (Settings window in change 10); rule edits as single operations through the service; fired flags and follow-ups after an edit; uploaded tones (WAV/OGG/FLAC/MP3, at most 5 s and 5 MB, copy then probe; deletable); the window drawn by the app (own title bar, fixed width, themed scroll bar); no rule switch or names; 00b merged into 09; amends 0025 | Accepted (2026-12-15, owner answers in change 09 planning) |
| [0028](0028-settings-and-autostart.md) | Settings in `config.json` (poll interval, appearance), saved by the service; "Start with Windows" in the per-user Run key with the `budbattery.exe` launcher (signed `pythonw.exe` fallback with Smart App Control); Task Manager's disabled mark = odd first byte; one frame for both windows | Accepted (2026-12-16, owner, change 10 gate 3.3) |
| [0029](0029-packaging.md) | Packaging: PyInstaller one folder in a zip, only the Qt parts the app uses, Basic Controls style pinned, licence texts and notices with FFmpeg's checklist (mention in Settings), version resource, exe icon, unsigned | Accepted (2026-12-18, owner, change 11 checks 6.1–6.5) |
