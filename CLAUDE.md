# budbattery — Bluetooth headphone battery tracker (Windows)

Tray icon + small popup that shows the battery level of connected Bluetooth headphones. Personal desktop tool. Global working agreements live in `~/.claude/CLAUDE.md`; this file only adds project specifics.

## Hard constraints

- **Windows 10 and 11 must both work.** The owner's machine is Windows 10 (build 19045). No Win11-only features: no Mica/acrylic/DWM system backdrop, no Win11 DWM rounded corners, no Segoe UI Variable. Surfaces are solid or ~95 % opaque; we draw our own rounded corners and shadows.
- **Function first, design second.** Where a design detail endangers legibility or function (notably tray icons), function wins. Within that, the UI should look as modern as possible.
- **Every shipped asset (fonts, icons, tones) must allow private and commercial use.** Accepted: CC0/public domain, OFL, Apache 2.0, MIT; CC-BY only with the attribution recorded and shown in the app. Not accepted: NonCommercial, NoDerivatives, share-alike/GPL, custom "free for personal use" terms. Prefer CC0 where choice exists. Record source URL, author and licence of each asset in `assets/LICENSES.md` before adding it. (the owner confirmed OFL and Apache are fine; the CC-BY rule is my reading of "private and commercial use" and was not explicitly confirmed.)
- Percent format is `84%` (no space) everywhere, including prose, tooltips and tests.

## Workflow (OpenSpec)

- Planning and implementation go through OpenSpec: `/opsx:explore` → `/opsx:propose` → `/opsx:apply` → `/opsx:archive`. Specs live in `openspec/`.
- The feature breakdown, one OpenSpec change per item, is in [ROADMAP.md](ROADMAP.md). Keep its Status section current.
- Architecture decisions are recorded in [adr/](adr/README.md). A changed decision gets a new ADR (mark the old one superseded) and must also update this file, ROADMAP.md and design/README.md.
- One change per roadmap item. Do not start code before the change's proposal, design and tasks are approved by the owner. Out-of-scope findings become their own change.
- Start with 01 (backend spike). 00 can start in parallel with design and licence work; its Qt spike and `tokens.py` wait for 01's `pyproject.toml`. Do not scaffold app UI before 00 is approved.

## Visual source of truth: `./design/`

- Read [design/README.md](design/README.md) **first**. It lists where the mocks were deliberately changed or must be ignored. The HTML mocks and `design/budbattery_design_system.md` have been adapted to those decisions; if anything still disagrees, `design/README.md` and this file win.
- Tokens (colours, type, spacing, radii, motion) in `design/budbattery_design_system.md` map 1:1 to a `tokens.py` / QML theme singleton. UI code uses tokens, never ad-hoc colours or sizes.
- The mocks are Tailwind HTML for reference only. Nothing from them is shipped. Preview-only controls (state switchers, theme toggles, fake taskbar) are not part of the UI.

## Architecture

Three layers, so the backend can be swapped (BLE, Linux later) and the UI tested with fake data:

```
Backend (cfgmgr32 / WinRT) --poll 15, 30 or 60 s (Settings)--> DeviceService (state, history, alerts) --snapshots--> UI (tray + popup)
                                                      |                                 (change 04 bridges them to Qt signals)
                                                SQLite (history)

Device change events (radio HCI_EVENT, Bluetooth on/off) --> Poller (immediate poll + follow-ups at 5, 17 and 22 s, also after start)   (change 04b, ADR 0022/0024)
```

```python
@dataclass(frozen=True)
class Reading:
    mac: str                 # "AA:BB:CC:DD:EE:FF"
    name: str
    battery: int | None      # live only if connected; otherwise the last value Windows stored
    connected: bool
    timestamp: datetime      # UTC, equal to the Scan's

@dataclass(frozen=True)
class Scan:                  # what Backend.read() returns (ADR 0018)
    readings: tuple[Reading, ...]
    bluetooth_off: bool      # Bluetooth nodes known, none present (S8)
    timestamp: datetime
```

`Backend.read()` raises `BackendError` when nothing can be read; it never returns an empty scan in that case. `backend/fake.py` (`FakeBackend`) replays scripted scans for tests and UI work.

Planned layout (create files only when a change needs them, YAGNI):

```
pyproject.toml
assets/ (fonts, icons as SVG, tones/) + LICENSES.md
src/budbattery/
  __main__.py        # entry point (`--debug`), calls app.main()
  app.py             # run(): single instance, logging, QApplication, wiring, shutdown
  instance.py        # single instance (QLockFile + QLocalServer/QLocalSocket)
  poller.py          # QTimer + worker thread per poll, snapshot signal
  autostart.py       # "Start with Windows": HKCU Run value + Task Manager's disabled mark (change 10, ADR 0028)
  logs.py            # log file, exception hooks, conflict-warning de-duplication
  backend/ base.py cfgmgr.py winrt_status.py fake.py
           device_events.py  # Windows device-change notifications → immediate polls (DeviceEvents protocol in base.py)
           freshness.py      # per-run node history: link-up times, value changes (ADR 0024)
  service.py         # state, tracked set, S1–S8 snapshots (Qt-free; timer/thread/signals are in `poller.py`)
  reminders.py       # pure rule logic (no Qt)
  storage.py         # SQLite history (non-MVP)
  ui/ tokens.py theme.py app_icon.py tray_icon.py tray.py tray_menu.py taskbar_theme.py popup.py popup_view.py text.py
     reminder_actions.py tones.py reminder_dialog.py (change 08)
     reminders_window.py custom_tones.py (change 09)
     framed_window.py settings_window.py (change 10; the app-drawn frame shared by both windows)
     + qml/ (popup, detail, settings, ReminderDialog.qml, RemindersWindow.qml, FramedWindow.qml, SettingsWindow.qml, Toggle.qml, SegmentedControl.qml, components)
  config.py          # JSON settings in %APPDATA%\budbattery\config.json
tests/
spikes/                # not shipped (e.g. device_events/)
tools/                 # not shipped (tray icon render sheet and demo; build.py and render_app_icon.py, change 11)
packaging/             # budbattery.spec (PyInstaller), licenses/ and THIRD-PARTY-NOTICES.txt that ship with the build (change 11)
```

## UI toolkit (decided)

- **QML (Qt Quick) for the popup, Detail and Settings windows and the reminder dialog.** The design needs many custom components (toggle, segmented control, battery bar, rule row, sparkline, chart) plus live light/dark switching and animations, which are shorter in QML. Tokens are exposed to QML as a theme singleton backed by `tokens.py`.
- **Qt Widgets only for** `QSystemTrayIcon`, its menu, and the `QPainter` tray icon rendering.
- Change 00 must include a spike on Windows 10 before committing: frameless transparent popup with self-drawn rounded corners and shadow, positioned near the taskbar, containing the hero card and a toggle. If the spike fails, fall back to Widgets and record why.
- Tabular numerals (`tnum`) and bundled fonts work with PySide6 6.12.1 (verified in change 00): `font.features: { "tnum": 1 }` gives `11%` and `88%` equal widths. Two families ship (Plus Jakarta Sans, Instrument Sans); Segoe UI comes from Windows. The popup must hide only after its content has faded to transparent, or the next open flickers (change 00 spike).
- Qt Quick Controls use the Basic style everywhere: `ui/theme.py` `pin_controls_style()` runs in `app.run()` before any QML (change 11, ADR 0029). Without it Qt picks "Windows" on Windows 10 and "FluentWinUI3" on Windows 11, and the packaged app ships only Basic.

## Backend facts and decisions

- Battery value: device property `{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2`.
- Read it via `ctypes` + `cfgmgr32.dll` (`CM_Get_Device_ID_List`, `CM_Locate_DevNode`, `CM_Get_DevNode_PropertyW`). Never shell out to PowerShell (about 1 s per call, flashes a console window). `wmi` is only a fallback.
- Windows keeps the last battery value after disconnect, so a separate "connected" check is required. Only show a live value when connected; otherwise "Disconnected · Last seen 3 h ago: 90%".
  - Method (ADR 0017, verified on Windows 10 in change 01): property `{83DA6326-97A6-4088-9453-A1923F573B29} 15` on the Bluetooth device node, read through `cfgmgr32`. It is undocumented, so Windows 11 is unverified.
  - WinRT `BluetoothDevice.ConnectionStatus` (`winrt-Windows.Devices.Bluetooth`, `winrt-Windows.Devices.Enumeration`) is an optional cross-check and fallback, not a runtime requirement. Node `present` is not a connected signal. Bluetooth off: all nodes not present, WinRT HRESULT `0x800710DF`; never match localised message text.
- Group nodes by Bluetooth MAC (part of the HF device instance ID): one device = one entry. The candidate list contains every device Windows knows (previously connected/paired), most of them disconnected, each possibly with a stale battery value. The two headset entries seen in change 01 are one physical device that was renamed: one MAC, several nodes under different parent tokens, some stale and disagreeing (hands-free 90%, BLE 70%). The connected check is essential, and the battery value must not be read from "the first node" or by a fixed transport preference (Microsoft does not document one). Rule (validated in change 02, ADR 0018; freshness in ADR 0024):
  - While connected, use only a battery-bearing node that is connected or shares a parent token with a connected node of the same MAC, and only once its value is confirmed: it changed after that link came up, or the link has been up for 15 s (ADR 0024, change 06b). Present nodes come first, then the value that changed most recently since its link came up, then the lower value. If none qualifies or none is confirmed, the battery is `None` (S2).
  - While disconnected, report the last stored value (present node first) as not live.
  - The name comes from the device-level node (`…\Dev_…`), not a service node.
  - Every candidate is logged at debug level.
  - A parent token identifies the local radio's enumeration instance, so tokens are compared only within one MAC.
- **Charging state is not tracked.** Earbuds disconnect in the case, so charging cannot be observed. No charging UI, no "fully charged" or "charging ended" rules or events. Change 01 dumped all node properties connected and in the case: no charging flag observed (ADR 0008); only a reliable flag would justify a separate change.
- Pitfalls: show "Battery data may be outdated" when a connected device's value is stale for long (the old claim that A2DP-only connections do not update the value was not confirmed: the value updated during game audio in change 01); earbuds often report in 10% steps (smooth the time-left estimate); no admin rights needed.

## Device selection

- On opening the UI, list **all candidate devices** the backend finds (every known device, connected or not), grouped by MAC. The user selects which one is tracked. Live levels may be shown for untracked devices in the list, but only the tracked device gets tray display, reminders, history and visualization.
- **MVP: exactly one tracked device.** Selecting another replaces the current one. The model is a set of tracked MACs so multi-device can be added later without migration; no multi-device UI or logic now (YAGNI).
- The selection persists across restarts. If the tracked device is not found, show it as disconnected/not found; never silently untrack it.
- An empty tracked set means nothing is tracked; never auto-pick a device. Disconnected devices can be selected.

## Reminders

- A **rule** = battery level threshold + a set of **actions**: signal tone, popup (modal dialog), toast (Windows notification). Each action is optional within a rule, at least one required. One handler per action kind in the UI layer; the set must be extensible. Several rules per tracked device; users can add, edit (level and actions) and remove them. Rule colour (green/amber/red) is derived from the level, not stored.
- **Signal tone:** chosen per rule from the seven CC0 tones shipped with the app (chime, synth, marimba, bird, ethereal, hum, chord; no alarm; ADR 0026; licences per the hard constraint above) or a user-uploaded WAV, OGG, FLAC or MP3 file of at most 5 s and 5 MB (copied into `%APPDATA%\budbattery\tones\` so it survives the original being moved, and can be deleted in the Reminders window; change 09, ADR 0027). "No sound" is the absence of the tone action.
- **Default rule on first run: signal tone at 15%.** The user can edit or delete it. Default tone: chime (change 08).
- A rule is armed until it fires. The first confirmed live level at or below its threshold fires it once, also right after start, reconnect or tracking; it re-arms when a live level rises above the threshold. Fired flags are saved, so a restart does not repeat a reminder. Only the lowest crossed rule fires, at most one reminder per poll. Never fire from stale, unconfirmed or disconnected values. No rules that fire on rising levels (ADR 0025).
- Rules, fired flags and the follow-up are stored per device and kept when another device is tracked; tracking a device judges it afresh (ADR 0025).
- **Dialog buttons: "Remind again" and "Got it".** "Remind again" opens two modes (ADR 0025, ADR 0026): minutes (default; 1, 2, 5, 10 or 15 min) or levels (one-time threshold below the current level). There is no "Mute today". Level mode: levels are the live level minus 10, 20 and 30, above the next lower rule and at least 1%; the switch always shows while minutes are offered; levels are disabled when none is left; the follow-up is dropped on charge or disconnect and saved otherwise. Timed follow-up: fires once at the first poll at or after the due time whose confirmed live level is at or below the rule's threshold, with the rule's actions and tone; the app polls at the due time; not saved; dropped on disconnect, charge above the threshold, a later reminder, tracking another device and quit. One pending follow-up per device across both kinds. The dialog is designed in change 08 (`design/reminder_modal_dialog/reminder_modal_dialog.html`).
- The dialog is modal but must not steal keyboard focus (show always-on-top without activation) so a stray Enter during a call or game cannot dismiss it.
- Reminder logic (crossing, re-arm, follow-up thresholds) lives in `reminders.py`, pure and unit-tested with fake readings. Handlers (sound, dialog, toast) live in the UI layer.

## UI decisions

- **The tray icon shows the tracked device's level as a number (e.g. `84`).** There are no per-percent image assets: the icon is a `QPixmap` painted at runtime with `QPainter` each time the level or state changes, set via `QSystemTrayIcon.setIcon`, as a `QIcon` with the pixmap sizes for the current DPI (16/20/24/32 px). The design is fixed in ADR 0020: one bordered tile for every state (level, no level, disconnected, no device, not found, Bluetooth off), Segoe UI digits, `100` condensed, a level bar at every size.
- **Tray icon is function first.** Windows shows tray icons at 16 px logical (20/24/32 px at higher scaling), so render at the actual device-pixel size for the current DPI (`QPainter`, multiple sizes in a `QIcon`), not a scaled 32 px tile. The same design is used at every size, including 16 px (approved from real renders and the real tray, ADR 0020). Follow the **taskbar** theme (registry `SystemUsesLightTheme`), not the app theme. Verify with real renders at 100/125/150/200% scaling before approving the tray design. Tooltip: `Example Buds — 10%`.
- Popup (frameless flyout near the taskbar): tracked device card (name, big percent, battery bar, "Updated 20 s ago"); device list with "Track this device" selector; disconnected and stale states; states S1–S8 with self-explanatory messages; device list in "Connected" / "Not connected" subgroups ("Not connected" collapsed when any device is connected); disconnected rows muted, without a battery bar, with "Last seen" (ADR 0023). Sparkline and time-left are non-MVP and absent until history exists.
- Detail and Settings are ordinary windows (no back arrow, no theme toggle in the header). The Reminders window is drawn by the app (own frame with rounded corners and shadow, own title bar with minimize and close, fixed width, height follows its content, no manual resizing, a token-styled scroll bar), edits the tracked device's rules and opens from a bell on the tracked device's card (change 09, ADR 0027). Uploaded tones can be deleted there. Detail: battery history chart, estimated time left, average drain, next reminder, recent activity (connect/disconnect only). Time left is non-MVP, planned from per-device discharge data.
- Settings holds app-wide settings only (change 10, ADR 0028): poll interval (15, 30 or 60 s), start with Windows (`HKCU\...\Run`), appearance (System/Light/Dark). The window has the same app-drawn frame as the Reminders window and opens from the gear in the popup and from the tray menu. "Start with Windows" from source starts the uv launcher `budbattery.exe`, with the signed `pythonw.exe` as fallback under Smart App Control.
- **Localisation:** every user-visible string goes through `qsTr()` (QML) or `self.tr()` (Python/Widgets), extracted with `pyside6-lupdate` into `.ts` files; `%1` placeholders and `%n` plurals, no concatenation. English only for now. Wording of states S1–S8 is in ADR 0016.
- Notifications: `QSystemTrayIcon.showMessage` (Windows toast).
- Settings storage: `QSettings` or a small JSON in `%APPDATA%`. History: stdlib `sqlite3`.
- Designed in change 09 and `design/components/`: the rule editor, tone list and upload states (including a bad upload), segmented control, toggle chip and radio row states. The other empty/error states, device-list subgroups, tray menu and focus styling were designed in change 00 (see `design/README.md`).

## Priorities

| Prio | Feature |
|---|---|
| MVP | cfgmgr32 backend, connected check, tray icon with number, tooltip |
| MVP | Device list + select one tracked device (persisted); popup with its card; polling |
| MVP | Immediate update when a device connects or disconnects (`CM_Register_Notification`, change 04b, ADR 0022: the radio's `HCI_EVENT`, Bluetooth instance events for on/off, radio re-opened after removal; poll at once plus follow-ups at 5, 17 and 22 s (ADR 0024); the poll timer stays as a safety net) |
| 2 | Reminder rules (level + actions), default 15% tone, remind-again; settings + autostart |
| 3 | SQLite history, chart, per-device time-left estimate; connect/disconnect notifications |
| later | Multi-device tracking; BLE backend (`bleak`, Battery Service 0x2A19) |

## Tooling and conventions

- Dependencies: `PySide6-Essentials` and `PySide6-Addons` (same version; only QtMultimedia is imported from Addons, for tone playback, ADR 0026).
- Python with `uv`; lint/format `ruff`; tests `pytest`. Packaging (change 11, ADR 0029): PyInstaller, one folder (not `--onefile`), no console, unsigned, distributed as a zip: `uv run --group build python tools/build.py` writes `dist/budbattery/` and `dist/budbattery-<version>-win64.zip`. The spec bundles only the Qt modules, QML modules and plugins on its allowlists; a new Qt import needs an allowlist entry and a licence-inventory review. The build fails when the bundled PySide6 version differs from `packaging/THIRD-PARTY-NOTICES.txt`. The Settings window carries FFmpeg's LGPL sentence and the "Third-party licences" link (FFmpeg's checklist).
- Backend, service and reminder logic must be testable without Qt and without hardware (use `fake.py`).
- Device names and MACs in tests, fixtures, docs and mocks are synthetic. Real MACs from the owner's machine never go into the repo. No personal names, emails or local paths either: the repo says "the owner". `tests/test_repo_privacy.py` enforces this; its name check reads a local, git-ignored `.privacy-denylist.txt` (one term per line; `allow: <text>` lines mark exact text that may contain a term, such as the README's clone URL), so create that file on a fresh clone.
- Hardware-dependent checks are manual steps for the owner unless they run them.
