# Roadmap

Each item is one OpenSpec change (`/opsx:propose <change-name>`), sized to be designed, implemented and verified on its own. Order follows dependencies. Scope source: [CLAUDE.md](CLAUDE.md). Visual source: [design/README.md](design/README.md).

## Status

- `01-backend-spike`: implemented and archived (`openspec/changes/archive/2026-12-09-01-backend-spike/`); PR #3 merged; findings approved by the owner on 2026-12-09. Result: ADR 0017 (connected check via node property `{83DA…} 15`, WinRT as cross-check; no charging flag observed). Main spec: `openspec/specs/bluetooth-device-probe/`. `00` design and licence work can run in parallel; its Qt spike is unblocked (01's pyproject is on main).
- `02-backend-model`: implemented and archived (`openspec/changes/archive/2026-12-09-02-backend-model/`); PR #4 merged on 2026-12-09. Adds `Reading`, `Scan`, `Backend`, `CfgmgrBackend` and `FakeBackend`. The owner validated the battery-node rule on 2026-12-09 (`openspec/changes/archive/2026-12-09-02-backend-model/validation.md`); ADR 0018 records the contract and the rules. Main specs: `openspec/specs/battery-backend/` (new) and `bluetooth-device-probe` (ranking). Carry-over for 03: keep the last value seen per device across scans (a scan with the radio off can return an older stored value).
- `03-device-service`: implemented and archived (`openspec/changes/archive/2026-12-09-03-device-service/`); PR #5 merged on 2026-12-09. Adds the Qt-free `DeviceService` (states S1–S8, per-device memory, persisted last-seen record) and `ConfigStore` (`%APPDATA%\budbattery\config.json`); ADR 0019. Validated against the real backend on 2026-12-09 (`validation.md` in the archive). Main specs: `openspec/specs/device-service/` and `openspec/specs/app-config/` (both new). Next: change 00 (owner, 2026-12-09).
- `00-design-system-adoption`: implemented and archived (`openspec/changes/archive/2026-12-09-00-design-system-adoption/`); PR #6. The owner split it on 2026-12-09 into 00 (MVP) and 00b (reminder screens); the tray icon painter moved into 00. Owner approvals on 2026-12-09: tray icon, Qt popup spike on Windows 10, MVP screen mocks (`validation.md` in the archive). ADR 0010 and ADR 0020 Accepted. Main specs: `openspec/specs/ui-theme/`, `openspec/specs/tray-icon-rendering/` and `openspec/specs/asset-licensing/` (all new). Next: 04 (tray) or 00b (reminder screens).
- `04-tray-icon`: implemented and archived (`openspec/changes/archive/2026-12-10-04-tray-icon/`); PR #7 merged on 2026-12-10, archive in its own PR because #7 was merged before the archive. Main specs: `openspec/specs/app-runtime/` and `openspec/specs/tray-status/` (new), `openspec/specs/app-config/` ("Defaults when no file exists" modified). The owner's checks passed on 2026-12-10 (`openspec/changes/archive/2026-12-10-04-tray-icon/validation.md`); ADR 0021 Accepted; code review (high) findings fixed with the owner's approval. Found in the checks: Explorer restores a stale tray icon about 15 s after a theme switch (fixed by re-sending it), and the custom tray menu moves to 05. Adds the runnable app: single instance, polling off the UI thread, tray icon and tooltip for every state, taskbar-theme following, logging. Owner check 8.2 on 2026-12-10 added task 6.5 (write the default `config.json` at first start) and the new change 04b (`event-based-updates`), which comes next.
- `04b-event-based-updates`: implemented and archived (`openspec/changes/archive/2026-12-10-04b-event-based-updates/`); PR #9, reviewed by the owner on 2026-12-10, archived in the same PR before merge. Spike and gate done (ADR 0022 Accepted: the radio's `HCI_EVENT`, Bluetooth instance events, radio re-open, 5 s follow-up). The owner's checks passed for connect, disconnect, case, Bluetooth off/on, USB and quit (`openspec/changes/archive/2026-12-10-04b-event-based-updates/validation.md`). Two checks were skipped by the owner: sleep/resume (7.6) and adapter removal (7.7: Windows asked for a restart without notifying the app, so the result is inconclusive). Found in the checks: after Bluetooth on, a stale BLE battery value (70%) can show for a few seconds before the live one (90%), because of ADR 0018's "lower value" tie-break. Code review (high): 7 findings fixed. Main specs: `openspec/specs/device-change-events/` (new) and `openspec/specs/app-runtime/` (triggered polls, "Clean quit" modified). Next: 05 (popup-card).
- `05-popup-card`: implemented and archived (`openspec/changes/archive/2026-12-10-05-popup-card/`); PR #10, archived in the same PR before merge. Planned on 2026-12-10; owner answers: Refresh + footer, read-only rows, menu follows the taskbar theme, a second start opens the popup. The owner's checks passed in five rounds on 2026-12-10 (`openspec/changes/archive/2026-12-10-05-popup-card/validation.md`); not checked on hardware: auto-hidden taskbar and other taskbar edges (unit tests only). Code review (high): five rounds, findings fixed with the owner's approval. ADR 0023 Accepted (no bar for devices that are not connected; S6 card shows a status line instead of the percent). Main specs: `openspec/specs/tray-popup/` (new), `openspec/specs/tray-status/` (custom tray menu; "Tray menu" and "Left click does nothing yet" removed) and `openspec/specs/app-runtime/` ("One instance per Windows user" modified). Follow-ups: 05b (`tray-icon-digit-spacing`), 06c (`battery-refresh-after-connect`, found after the checks) and `popup-cleanups` (later). Next: 06 (device-selection).
- `06-device-selection`: implemented and archived (`openspec/changes/archive/2026-12-11-06-device-selection/`); PR #11, archived in the same PR before merge. Planned on 2026-12-10; assumption to confirm: no way to untrack from the UI. Code, tests and the owner's checks done (2026-12-10, `openspec/changes/archive/2026-12-11-06-device-selection/validation.md`). Code review (high): two runs, 1 important and 8 nits fixed (tasks group 8), recheck verified by the owner. Main spec: `openspec/specs/tray-popup/` ("Device rows" removed; "Device row content", "Select a device to track", "Selection takes effect at once" and "Selection cannot target a removed device" added; "Keyboard use" modified).
- `06b-battery-freshness`: implemented and archived (`openspec/changes/archive/2026-12-14-06b-battery-freshness/`); PR #12, archived in the same PR before merge. Planned 2026-12-11. The owner merged 06c (`battery-refresh-after-connect`) into 06b on 2026-12-11: both need the same evidence (when each node's value is fresh after a connect). Owner decisions: no number until a value is confirmed (S2 meanwhile), nodes chosen by freshness only, no transport preference. Spike and gate done on 2026-12-11 (ADR 0024 Accepted: settle time 15 s, follow-ups at 5 s and 17 s, no WinRT; `validation.md` in the change). Code done 2026-12-13. The owner's checks (7.1–7.3) passed on 2026-12-13 without log times: no stale value on any reconnect. Code review (high), two rounds on 2026-12-13: 7 and 5 findings fixed with the owner's approval, including a third follow-up at 22 s (the link often comes up after the immediate poll) and re-confirmation after a scan gap over 90 s (sleep). Main specs: `openspec/specs/battery-backend/` ("Live battery value while connected" and "Candidate logging" modified; four requirements added), `openspec/specs/app-runtime/` ("Poll on a device change" and "Bursts of changes collapse" modified; "Follow-ups after start" added) and `openspec/specs/bluetooth-device-probe/` ("Report battery level per device" modified).
- `07-reminder-rules-engine`: planned and approved on 2026-12-14; in implementation on `feat/07-reminder-rules-engine`. Owner answers (2026-12-14): a rule fires once from the first live level at or below its threshold (fired flag saved), only the lowest crossed rule fires, rules are stored per device and kept after a switch, a "Remind again" follow-up is dropped on charge or disconnect. ADR 0025.
- All decisions below were confirmed by the owner on 2026-12-08. The task breakdown itself is not yet approved.

## Hazards

- The "connected" property `{83DA6326-...} 15` is undocumented. Verified on Windows 10 only (one machine, one connected device); **Windows 11 is unverified**. WinRT is the fallback.
- Previously connected devices keep stale battery values, and Windows Settings shows them too. The connected check (0017) is what keeps them from being shown as live.
- One MAC can have several nodes with conflicting battery values (renamed or re-paired devices, BLE leftovers). No documented transport preference. The node rule (ADR 0018) was validated in 02 on two headsets. Change 06b's spike (2026-12-11) saw both on the owner's headset after Bluetooth on: the BLE link was up for about 3.5 s with a stale value, and the two nodes disagreed for 1–2.5 s. ADR 0024 now shows only confirmed values (changed after link-up, or 15 s) and prefers the most recent change; the lower value is the last resort. Still open: the settle time rests on one measured refresh (12.7 s), a headset that refreshes slower than 15 s would have its old value confirmed by waiting; Windows 11 and BLE-only devices are unverified; sleep/resume is covered by unit tests only.
- Stale values on connected devices: the "A2DP-only does not update" claim was not confirmed (value updated during game audio). The UI still shows "Battery data may be outdated" for values unchanged for long.
- Tray icon legibility: Windows shows 16 px icons at 100% scaling; the mock's 32 px tile design will not read at that size. Decided in 00 with real renders.
- The owner's machine is Windows 10: no Mica/acrylic/Win11 DWM features anywhere.
- QML transparent frameless popup on Windows 10 is unproven; spike in 00, fallback is Qt Widgets.
- Hardware-dependent checks (01, 04) can only be verified on the owner's machine; tasks must say so.
- Real MACs/names from the owner's machine must not be committed.
- Every shipped asset needs a recorded open licence (`assets/LICENSES.md`).
- 00's Qt spike is blocked until 01's `pyproject.toml` is on main.
- The persisted last-seen time lags after a crash while the tracked device is connected (it is written only on value changes, disconnects, tracking and `close()`; ADR 0019). Resolved by change 04: `close()` runs on quit and on session end (ADR 0021).
- `DeviceService` saves `config.json` (with `fsync`) while holding its lock, so a UI-thread `snapshot` read can wait for the disk. Resolved by change 04: the UI reads snapshots only from the poller's signal (03 fourth review, finding 9; ADR 0021).
- The config file has a single writer: resolved by change 04's single-instance check (ADR 0021); the lock is also kept while a poll outlives shutdown.
- `WM_QUERYENDSESSION` delivery to a tray-only Qt app is unverified (change 04, ADR 0021). Checked with synthetic messages on a test instance in task 6.3, and on the owner's real running app in task 8.5 (2026-12-10): the save fired and the app kept running. A real sign-out or shutdown was not run (the owner chose the simulated check on 2026-12-10); confirm on the next natural sign-out or shutdown.
- The popup's QML files are found next to `ui/popup.py` at runtime (change 05). Packaging (11) must ship `src/budbattery/ui/qml/` as data files, or the popup will not load. A failed load is logged, and the app keeps running with the tray only.
- LGPL Qt (PySide6) with PyInstaller `--onefile` makes replacing the Qt libraries hard; change 11 must handle it.
- Windows 11 tray icon rendering and transparent windows are unverified (no machine).
- Device-change notification behaviour is unverified on Windows 11 (change 04b measured Windows 10 with one classic-Bluetooth headset; BLE-only devices may not raise `HCI_EVENT` and then update on the 30 s tick).
- Radio re-open after removal is unverified on real hardware (change 04b task 7.7 skipped: disabling the Intel adapter in Device Manager asked for a restart, and the app got no notification; a run without the app would show whether the app plays any part).
- Device-change notifications after sleep and resume are unverified (change 04b task 7.6 skipped); the 30 s timer still updates if they stop.

## Decisions so far

- MVP tracks exactly one device; model stores a set of tracked MACs so multi-device is an addition.
- Rule = level + set of actions (tone, modal dialog, toast), at least one. Fires once per drop while connected (made precise by ADR 0025 below: a latch that also fires on the first live level at or below the threshold); re-arms when level rises above it. No rules on rising levels.
- Default rule on first run: tone at 15%.
- Reminder engine semantics (owner, 2026-12-14, ADR 0025): a rule fires once from the first live level at or below its threshold (fired flag saved, so a restart does not repeat it); only the lowest crossed rule fires; rules are stored per device and kept after switching; a "Remind again" follow-up is dropped on charge or disconnect.
- Tones: five shipped (licence per assets rule) or a user-uploaded file copied into app data.
- Dialog buttons: "Remind again at N%" (one-time lower threshold, not a timer) and "Got it". No "Snooze 30 min", no "Mute today". Dialog is modal but shown without taking keyboard focus.
- Charging state is not tracked (earbuds disconnect in the case). No "fully charged" or "charging ended" rules/events. Revisit only if the spike finds a reliable flag.
- Time-left estimate is non-MVP, planned from per-device discharge data. MVP card and dialog render without it.
- Windows 10 and 11 compatible; function first, design second.
- UI toolkit: QML for popup, windows and dialog; Widgets only for the tray. Validated by a spike in 00.
- `./design` is the visual source of truth, adapted to these decisions (see design/README.md).
- Percent format `84%` everywhere.
- All assets must allow private and commercial use (CC0, OFL, Apache 2.0, MIT; CC-BY with attribution). Five shipped tones.
- Changes 01 and 02 stay separate.
- 01 creates `pyproject.toml`; 00 starts with design and licence work, its Qt spike and `tokens.py` wait for it (ADR 0015).
- Popup-card (05) comes before device-selection (06) (ADR 0015).
- The persisted tracked MAC set lives in change 03 (`config.py`), not in the selection change (ADR 0015).
- An empty tracked set means nothing is tracked; no auto-pick, and disconnecting never untracks (ADR 0016).
- Disconnected devices can be selected; the card then opens in S6 (ADR 0016).
- The popup has states S1–S8 with self-explanatory messages; 03 publishes them (ADR 0016).
- UI strings go through Qt `qsTr`/`tr` with `.ts` files; English only for now, translations can be added later (ADR 0016).
- Device list has "Connected" / "Not connected" subgroups; disconnected rows are muted, with no battery bar, and read "Last seen 2 d: 60%" (ADR 0016; no bar per ADR 0023, owner, 2026-12-10, change 05).
- "Not connected" is collapsed when at least one device is connected, expanded when none is (ADR 0016).
- Change 00 is split into 00 (MVP: tokens, theme, fonts, icons, tray painter, spike, MVP screens) and 00b (reminder screens); 08 and 09 depend on 00b (owner, 2026-12-09).
- Two font families: Plus Jakarta Sans and Instrument Sans. Source Code Pro is dropped; fall back to three families only if `tnum` fails in Qt (owner, 2026-12-09).
- The tray icon painter is shipped code from 00 (`ui/tray_icon.py`); 04 only wires it (owner, 2026-12-09).

## Phase 0: Foundation

| # | Change | Scope | Done when |
|---|---|---|---|
| 00 | `design-system-adoption` | MVP part only (owner split, 2026-12-09). PySide6 dependency; `tokens.py` + QML theme singleton; bundle two font families (Plus Jakarta Sans, Instrument Sans) and SVG icons with licences in `assets/LICENSES.md`; shipped tray icon painter (`ui/tray_icon.py`) with real renders at 100/125/150/200% scaling and light/dark taskbar; Qt spike on Windows 10 (frameless transparent popup, self-drawn corners and shadow, hero card, toggle, `tnum` support); design the MVP screens (states S1–S8, device-list subgroups (collapsible), disconnected row style (hollow dashed bar), tray menu, focus styling). Update `design/` accordingly. | The owner approves the spike result, tray icon renders and the MVP screens. |
| 00b | `reminder-ui-design` | Design the reminder-only screens: rule editor and rule-row level editing, segmented control states, tone upload states (including a bad upload), the "Remind again at N%" picker. Depends on 00. | The owner approves the screens. |
| 01 | `backend-spike` | Creates `pyproject.toml` (uv, ruff, pytest; 00 depends on it) and `backend/cfgmgr.py`: list Bluetooth device nodes, read battery and connected candidate properties, print grouped by MAC. Dump all node properties once to confirm no charging flag. CLI only, no Qt. | The owner runs it; output matches the owner's PowerShell; we know whether the connected property works and separates the connected device from stale previously connected ones, and that no charging flag exists. |
| 02 | `backend-model` | `Reading`, `Backend` protocol, `fake.py`, MAC grouping, connected check (cfgmgr property `{83DA…} 15`, ADR 0017; `winrt_status.py` only if the cross-check proves useful) and the battery-node rule (log all candidates). Unit tests with fake data. | Real and fake backends return the same `Reading`; tests pass without hardware. |

## Phase 1: MVP (single tracked device)

| # | Change | Scope | Depends on |
|---|---|---|---|
| 03 | `device-service` | `service.py`: latest state per device across scans, staleness (60 min), last-seen value and time, persisted tracked MAC set and tracked devices' last-seen records (`config.py`, JSON; empty means nothing tracked), publishes S1–S8 as immutable snapshots. Qt-free (ADR 0019). | 02 |
| 04 | `tray-icon` | `__main__.py` with single-instance check; `tray.py`: wires the 00 painter (`ui/tray_icon.py`) into `QSystemTrayIcon`, listens for taskbar-theme changes, tooltip, basic menu (quit); renders S1–S3 and S6–S8 in the icon and tooltip; QTimer polling and worker thread calling the service, Qt signal bridge for its snapshots, logging setup incl. de-duplicating the backend conflict warning, `close()` on quit and session end (ADR 0019). Fake backend first, then real. | 03, 00 |
| 04b | `event-based-updates` | ADR 0022 (Proposed). Poll at once when Windows reports a Bluetooth device connecting or disconnecting, instead of waiting up to 30 s (owner, 2026-12-10, after 04's check 8.2). Starts with a spike on the owner's machine: log which `CM_Register_Notification` events (device interface arrival and removal) arrive on connect and disconnect, and how long until the battery property holds the level; fall back to WinRT `BluetoothDevice.ConnectionStatusChanged` only if cfgmgr gives no usable signal. Then: one poll on the event, a follow-up poll a few seconds later, the 30 s timer kept as a safety net. | 04 |
| 05 | `popup-card` | Frameless QML popup near the taskbar: renders S1–S8, the tracked device card (name, percent, bar, "Updated Ns ago"), stale and disconnected states, and the read-only grouped device list. Custom, token-styled tray menu with "Open budbattery" and "Quit", replacing 04's native menu (owner, 2026-12-10; notes in design D7 of `openspec/changes/archive/2026-12-10-04-tray-icon/design.md`). No sparkline, no time-left. Deletes `spikes/qt_popup/` (the 00 spike). | 04, 00 |
| 05b | `tray-icon-digit-spacing` | Found in change 05's round-2 check (owner, 2026-12-10): the tray icon's `10` does not look centred. Measured with the change 00 painter (`ui/tray_icon.py`, ADR 0020): at 20, 24 and 32 px two-digit numbers fill the digit box edge to edge (0 px gap on one or both sides, the box is only 2 px inside the tile), and an odd ink width sits half a pixel off centre (16 px `10`: gaps 1 px left, 0 px right). The current test allows 1 px. Decide the inner padding (a minimum gap per side) and whether odd widths shrink by one pixel to centre exactly; re-render the sheet; the owner approves in the real tray. | 00 |
| 06 | `device-selection` | Adds only the "Track this device" selector to the popup list; persistence sits in 03. Missing tracked device shown as not found. Tray follows the tracked device. | 05 |
| 06b | `battery-freshness` | Found in change 04b's checks (owner, 2026-12-10; `openspec/changes/archive/2026-12-10-04b-event-based-updates/validation.md`). After Bluetooth on, the headset's BLE link connected first with a stale stored 70%, then both nodes qualified, and ADR 0018's "lower value" tie-break kept the stale 70% while the live hands-free value was 90%. Decide which node wins when a node's value is stale after a connect, and when two qualifying nodes disagree, so neither the icon nor a reminder uses a stale value. New ADR, partly superseding 0018. Needs evidence first (which node refreshes when, on the owner's headset). Merged with 06c (owner, 2026-12-11): also the delay until a fresh value after a connect, and whether Windows can notify a battery change; follow-up polls cover the settle time. Change folder `06b-battery-freshness`, ADR 0024. | 03, 04b |

## Phase 2: Reminders and settings

| # | Change | Scope | Depends on |
|---|---|---|---|
| 07 | `reminder-rules-engine` | `reminders.py`, pure: rule = level + actions; downward crossing while connected, re-arm on rise, never on stale/disconnected values; one-time follow-up threshold for "Remind again at N%"; default 15% tone rule. Heavily unit-tested. | 03, 06b |
| 08 | `reminder-handlers` | UI-layer handlers: tone (five shipped tones, user upload copied to app data), modal dialog with "Remind again at N%" / "Got it" shown without taking focus, toast. Extensible registry. Source and license the tones. From change 07's code review (owner, 2026-12-14): deliver `Snapshot.reminder` so `Poller._deliver` dropping an older snapshot cannot lose it; call `DeviceService.remind_again` on a worker thread like `track`; the picker keeps N below the current live level, updated while the dialog is open. | 07, 04, 00, 00b |
| 09 | `reminder-settings-ui` | Settings section: add, edit (level, actions, tone with preview and upload) and remove rules, per tracked device. | 08, 06, 00b |
| 10 | `settings-and-autostart` | Poll interval (adjustable in Settings; confirmed by the owner in the PR #7 review, 2026-12-10; today a constant, `POLL_INTERVAL_MS` in `app.py`), appearance (system/light/dark), start with Windows (`HKCU\...\Run`). | 04 |
| 11 | `packaging` | PyInstaller or Nuitka exe (`--noconsole`) including fonts, icons, tones; verified on the owner's Windows 10 machine. | 10 |

## Phase 3: History and insight (non-MVP)

| # | Change | Scope | Depends on |
|---|---|---|---|
| 12 | `history-storage` | `storage.py`: SQLite readings per device, retention. | 03 |
| 13 | `history-chart` | Detail window: chart, sparkline on the card, device rename, recent activity (connect/disconnect only). | 12, 05 |
| 14 | `time-left-estimate` | Per-device estimate from that device's own discharge data (linear fit over recent discharge, smoothing for 10% steps), shown only with enough points; feeds card, detail and dialog. | 12 |
| 15 | `connection-notifications` | Toast on connect/disconnect of the tracked device. | 08 |

## Later (not scheduled)

- `multi-device-tracking`: several tracked devices, tray choice, per-device rules.
- `ble-backend`: `bleak`, Battery Service 0x2A19, for devices without HFP. Not scheduled because Windows already stores BLE battery values on device nodes, which the cfgmgr backend reads; the owner's headset keeps its BLE link up only briefly (change 06b spike: about 3.5 s after Bluetooth on); and reading GATT directly needs WinRT or `bleak` at runtime. Needs a device that reports only over BLE to justify it (owner, 2026-12-13).
- `charging-state`: only if the spike finds a reliable flag.
- `popup-cleanups` (found by change 05's fifth code review, 2026-12-10; the owner chose to record them, not fix them in 05):
  - A second start whose `pid?` query times out sends `activate` on the same socket and can then read the stale `pid N` line as the answer. The popup opens, but `notify_running()` returns False and logs "did not answer". Fix: skip answer lines that don't match the question.
  - `Popup.qml` still holds two literals: the 100 ms hide delay (a motion token) and the `maxHeight: 10000` sentinel. `test_no_literal_sizes.py` checks neither `interval` nor `maxHeight`.
  - The singleton registration (holder, flag, factory with C++ ownership, `register_*`) exists twice, in `theme.py` and `popup.py`. Fix: one shared helper.
- `missing-enumerator-tolerance` (found by the change 02 code review, 2026-12-09): `list_bluetooth_instance_ids` asks for each of `BTHENUM`, `BTHHFENUM`, `BTHLE`, `BTHLEDEVICE`. If Windows returns an error for an enumerator that does not exist on a machine (e.g. no BLE radio), every scan fails with `BackendError`. Unverified: needs the CONFIGRET Windows returns for an unknown enumerator, from a machine without one. Fix: treat that code as an empty list. Should land before packaging (11).

## Resolved on 2026-12-08

- "Remind again at N%": default N approved as roughly half the current level, never below 1%, hidden if a lower rule already exists. Exact picker UI is part of change 00 / 08.
- Licences: OFL and Apache 2.0 are fine for fonts and icons; goal is private and commercial use. Same rule for tones. See CLAUDE.md hard constraints.
- Tones: five ship with the app: 1–2 chimes, one nature (bird), one deep xylophone/marimba-like, one alarm. Sourcing and licence recording happen in change 08.
- The two headset entries are one physical device that was renamed (confirmed in change 01, 2026-12-09): one MAC, several nodes. The device list is all known devices, most disconnected; the connected check is essential.
- Tray icon: the number is painted at runtime, no per-percent assets (see CLAUDE.md).

## Open questions

1. ~~How does the tray icon render `100` and keep a status cue at 16 px (colour only, or colour plus a minimal bar)? Decided by real renders in change 00.~~ Answered in change 00 (ADR 0020): one bordered tile for every state, Segoe UI digits, `100` condensed, level bar at every size.
2. Which tone is the default for the 15% rule? Suggestion: the first chime. Rules store "default tone" (`null`); change 08 picks it (change 07).
3. ~~Does the connected property work?~~ Answered by change 01 on Windows 10: yes (ADR 0017). The battery-node rule was validated in change 02 on two headsets (ADR 0018). Still open: Windows 11, BLE-connected devices.
4. ~~Which exact fonts/icons ship (three font families or fewer)?~~ Answered in change 00: two families (Plus Jakarta Sans SemiBold/Bold, Instrument Sans Regular/Medium, OFL) and 15 Material Symbols icons (Apache 2.0), all in `assets/LICENSES.md`. `tnum` works, so no third family is needed.
