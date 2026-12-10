# Tasks: 04-tray-icon

Legend: **[MANUAL – owner]** needs the owner on the Windows 10 machine (real tray, real headset, log off, taskbar settings). Claude may run the app against the real backend read-only when the owner agrees; real names and MACs stay in chat and never go into the repo. All MACs and names in code, tests and docs are synthetic (`02:00:00:00:00:NN`, "Example Buds", "Example Headset").

Every group ends with `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` passing.

## 1. Branch and decision records (design D11)

- [x] 1.1 Create branch `feat/04-tray-icon` from an up-to-date main. Verify with `git branch --show-current`, and check that `src/budbattery/ui/tray_icon.py` and `src/budbattery/service.py` exist on the branch.
- [x] 1.2 Ask the owner to approve or reword the two new tooltips: S5 "budbattery — no Bluetooth devices found" and error before the first scan "budbattery — can't read Bluetooth devices". Then:
  - record the approved wording in ADR 0016 (tooltip column and the "Added in change 04" note)
  - if reworded, update `specs/tray-status/spec.md`
  - add the "no scan yet → no device" row to ADR 0020's S-state mapping

  Verify that `grep -n "no Bluetooth devices found\|can't read Bluetooth devices" adr/0016-*.md` shows the approved text and matches the spec.
- [x] 1.3 Write `adr/0021-app-runtime.md` (Status: Proposed until the owner checks in group 8) per D3, D4, D5, D6 and D8, with the 30 s default and the rejected alternatives, and add its row to `adr/README.md`. Update:
  - CLAUDE.md: the planned layout gets `app.py`, `instance.py`, `poller.py`, `logs.py` and `ui/taskbar_theme.py`; the `service.py` comment points to `poller.py`
  - ROADMAP.md Status: 04 in progress
  - ROADMAP.md Hazards: add "`WM_QUERYENDSESSION` delivery to a tray-only Qt app unverified"

  Verify that every link in the ADR and in `adr/README.md` resolves.

## 2. Test fixture

- [x] 2.1 Move the `qapp` fixture from `tests/ui/conftest.py` to `tests/conftest.py`:
  - it creates a `QApplication` (import inside the fixture)
  - it keeps `os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")` at module top
  - it stays non-autouse
  - `tests/ui/conftest.py` keeps only what is UI-specific, or is deleted if nothing is left

  Verify:
  - the whole suite passes unchanged
  - the existing subprocess test that `budbattery.service` and `budbattery.config` import no Qt still passes

## 3. Logging (`logs.py`, spec app-runtime "Log file", "Conflict warning once", design D8)

- [x] 3.1 Add `setup_logging(path, debug)`:
  - rotating file handler: 1 MB, 3 backups, UTF-8, folder created
  - the D8 format
  - level INFO, or DEBUG with `debug`
  - a stderr handler only when `sys.stderr` is not `None`
  - `sys.excepthook` and `threading.excepthook` that log with the traceback
  - Qt messages routed to logger `qt`
  - `default_log_path()` = `%LOCALAPPDATA%\budbattery\logs\budbattery.log`, falling back to `~/AppData/Local`

  Make it callable twice in tests without stacking handlers (it removes the handlers it added before). Verify with tests on `tmp_path`:
  - "Log folder missing"
  - an INFO line lands in the file and a DEBUG line only with `debug=True` ("Debug flag")
  - an exception raised in a `threading.Thread` is logged with its traceback
  - the stderr handler is skipped with `sys.stderr` monkeypatched to `None`
  - `default_log_path()` honours a monkeypatched `LOCALAPPDATA`
- [x] 3.2 Add `ConflictDedupFilter` and attach it to `budbattery.backend.cfgmgr` in `setup_logging`. Verify with `caplog`:
  - "Same conflict on every scan": 10 reads of a `CfgmgrBackend` with injected synthetic nodes that produce a conflict give one WARNING
  - "Conflict values change": a second node set with other values gives a second WARNING
  - another WARNING from the same logger passes every time

## 4. Snapshot → look (`ui/tray.py` pure part, spec tray-status, design D2)

- [x] 4.1 Add `TrayLook(variant, level, tooltip)` and `tray_look(snapshot | None)` with the ADR 0020 mapping, `QCoreApplication.translate("Tray", …)` literals, the one-pass `%N` fill and the `84%` format. Verify table-driven tests built with `FakeBackend` scans through a real `DeviceService` (temporary `ConfigStore`):
  - "Live level", "Stale keeps the level" (S4 look equal to S1 at 40)
  - "No devices known", "Not scanned yet"
  - every row of the tooltip table, including "Live tooltip" (`Example Buds — 10%`) and "Not found tooltip"
  - "Disconnected icon shows the last level", both scenarios
  - a device named `100%2 %1` produces its name literally
- [x] 4.2 Add the error suffix and the 127-character limit. Verify tests for:
  - "Error after success" (tooltip and unchanged variant/level)
  - "Error before any scan"
  - "Recovery"
  - "Very long device name" (≤ 127, ends in `50% · can't update`, name part ends in `…`)
  - every name-free tooltip ≤ 127 characters

## 5. Tray controller (`ui/tray.py`, spec tray-status, design D2, D6, D7)

- [x] 5.1 Add `TrayController(app, quit_callback)`:
  - owns `QSystemTrayIcon`
  - `apply(look)` sets the icon (`make_tray_qicon(variant, level, light, sizes=...)`) and the tooltip only on change
  - `on_snapshot(snapshot)` calls `apply(tray_look(snapshot))`
  - activation (left click, double click) is connected to nothing but a DEBUG log

  Verify with the `qapp` fixture (offscreen), counting `setIcon`/`setToolTip` through a thin subclass or monkeypatch:
  - "Unchanged poll" sets the icon once
  - a level change sets it again
  - a tooltip-only change (error suffix) sets the tooltip but not the icon
  - "Left click" changes nothing
- [x] 5.2 Add `TaskbarThemeWatcher` (`ui/taskbar_theme.py`) and the screen-size handling per D6. The registry calls sit behind an injectable interface; the controller takes the watcher and a primary-screen DPR reader. Verify tests:
  - "Taskbar switched to light": a fake registration fires `activated`, the reader returns light, and the icon is repainted with `light_taskbar=True`; the re-arm is called before the read
  - "Other setting in the same place changes": `activated` with an unchanged value causes no repaint
  - "Notification unavailable": a fake whose setup fails logs one WARNING, the watcher is inactive, and the next snapshot re-reads the theme and repaints
  - "175% scaling": DPR 1.75 gives sizes `(16, 20, 24, 28, 32)`; DPR 1.0 adds nothing
  - "Scaling changed while running": emitting the screen signal after the DPR reader changes to 2.5 rebuilds the icon with a 40-px image
  - `stop()` closes the event and the key (fake records the calls)
  - **on Windows, Claude checks the real registration:** `RegOpenKeyExW` and `RegNotifyChangeKeyValue` succeed and the watcher reports active; an event signalled with `SetEvent` reaches the handler (repeatedly, re-armed each time); `stop()` releases the key and the event. The first plan (rewrite `SystemUsesLightTheme` with its current value) does not work: Windows sends no notification for an unchanged value (observed three times on 2026-12-10). A real registry-originated notification is proven only by the owner's theme switch in 8.3 (owner decision, 2026-12-10).
- [x] 5.3 Add the native menu with "Quit" per D7. Verify:
  - triggering the action calls `quit_callback`
  - (first version: a red Quit through `QuitColourStyle`, checked on `windowsvista` on 2026-12-10; replaced by 5.4)
- [x] 5.4 Remove the red Quit (owner, 2026-12-10, design D7): delete `QuitColourStyle`, `quit_text_colour` and their tests; the menu gets no style of its own. Change the two Quit items in `design/tray_menu/code.html` from the `error` classes to `text-light-on-surface dark:text-dark-on-surface`. Verify:
  - `grep -rn "QuitColourStyle\|quit_text_colour" src tests tools` finds nothing
  - a test asserts the tray menu's `style()` is the application's style, not a proxy
  - the "Quit from the menu" test still passes
- [x] 5.5 Re-show after Explorer's rebuild (design D6 "Explorer restores an old icon", spec tray-status "Windows restores the old icon after the switch"; found in 8.3 on 2026-12-10). In `TrayController`: after `_on_theme_changed` renders, start the re-show check (1-s `QTimer`, 60-s limit, restarted by a new theme change, stopped by `hide()`); on missing-then-present, or at the limit, force-send the current icon and tooltip once and stop. Injectable `presence_reader` (default: the tray icon's geometry wider and taller than 1 px) and module constants for both intervals. Verify with fakes: missing, missing, present gives exactly one forced icon with the new theme and one tooltip set, then no more; always present gives one forced send at the limit; a second theme change during the check restarts it; `hide()` stops it; a theme change with the watcher inactive is unaffected (no check started without a `changed` signal).

## 6. Polling, single instance and wiring (`poller.py`, `instance.py`, `app.py`, `__main__.py`, spec app-runtime, design D3, D4, D5)

- [x] 6.1 Add `Poller(service, interval_ms)` per D3:
  - `start()`, `stop()`, `wait(timeout_s)`
  - signals `snapshot(object)`, `failed()`, `done()`
  - the busy-skip with a DEBUG log, and the 120-s WARNING once per running poll
  - `_stopped` checked before each emit

  Verify with `qapp` and a fake service whose `poll()` blocks on an `Event` (all waits with timeouts, `QTest.qWait` or a `QEventLoop` with timer):
  - "Slow scan": ticks during a blocked poll are skipped and one poll runs after release
  - the snapshot slot runs in the main thread (`threading.get_ident()` compared)
  - "Programming error in a poll": a `RuntimeError` is logged with its traceback, `failed` is emitted and the next tick polls again
  - after `stop()` a poll that finishes late emits nothing
  - `wait(0.2)` returns `False` while the poll is blocked
- [x] 6.2 Add `SingleInstance(lock_dir)` per D5:
  - `acquire() -> bool`; the folder is created
  - `notify_running()` for the loser
  - `activated` signal
  - pipe name derived from the hash of the lock path

  Verify with `qapp` on `tmp_path`:
  - a second `SingleInstance` on the same dir fails to acquire, and its notify makes the first emit `activated`
  - a different dir does not conflict
  - "Start after a crash": a subprocess acquires and is killed, then a new instance acquires
  - two subprocesses started together leave exactly one holder (repeat 5 times)
- [x] 6.3 Add `app.run(backend, store, *, poll_interval_ms=30_000, lock_dir=None, log_path=None, debug=False, clock=None, on_ready=None) -> int` and `__main__.py` (`--debug`). The wiring:
  1. single instance first
  2. then logging, the `QApplication` (`setQuitOnLastWindowClosed(False)`), `register_fonts()`, `DeviceService`
  3. then `TaskbarThemeWatcher`, `TrayController`, `Poller` and `shutdown()` per D4 (`aboutToQuit`; `commitDataRequest` → `close()` only; `shutdown()` also stops the watcher)

  Verify:
  - a test runs `app.run` in-process with `FakeBackend`, `poll_interval_ms=50`, and quits via `QTimer` after the first snapshot: exit code 0, `close()` called exactly once (spy store), tray hidden, log file has "stopped"
  - "Quit during a poll": the record is saved after that poll's result
  - a second `run` with the same `lock_dir` returns 0 without creating a tray
  - **on Windows, Claude checks session end without logging off:** start `python -m budbattery` with a scratch `APPDATA`/`LOCALAPPDATA` and a fake-tracked config, send `WM_QUERYENDSESSION` then `WM_ENDSESSION(FALSE)` to the process's top-level windows with `ctypes` (`EnumWindows` + `GetWindowThreadProcessId`), and check the log for the close and that the app is still running ("Session end cancelled"). If no handler fires, add the hidden `QWindow` from D4, record it in ADR 0021, and check again.
- [x] 6.4 Verify that `service.py`, `config.py` and `backend/` are unchanged (`git diff --stat main -- src/budbattery/service.py src/budbattery/config.py src/budbattery/backend/` is empty) and that the Qt-free import test still passes.
- [x] 6.5 Config file on first start (spec app-runtime "Config file created on first start", app-config "Defaults when no file exists", design D10; owner, 2026-12-10). In `app.run`, right after `log.info("starting")` and before the `DeviceService` is built: if `store.path` does not exist, call `store.save(Config())` (import `Config` from `budbattery.config`). Nothing else changes; `config.py` stays unchanged. Verify in `tests/test_app.py`:
  - "First start": with a `ConfigStore` on a missing `tmp_path` file, after `run` the file exists, its JSON is `{"version": 1, "tracked": [], "last_seen": {}}`
  - "Existing file": a file holding a synthetic tracked MAC is not rewritten before the first poll (its bytes are unchanged when `on_ready` runs) and the MAC stays tracked
  - the second-start test still shows no file written by the losing instance
  - task 6.4's check still passes

## 7. Fake runner (`tools/fake_tray.py`, design D9)

- [x] 7.1 Add `tools/fake_tray.py` with `CyclingBackend`, the D9 script (synthetic MACs and names), the S4 clock jump, `on_ready` tracking, a temporary config dir, its own `lock_dir`, and `--step-ms` (default 3000). Verify:
  - a test imports the tool's script builder and checks that, driven through `DeviceService` alone, the steps produce exactly the D9 state sequence including S4 and the error step
  - `uv run python tools/fake_tray.py --step-ms 300` runs one full cycle on this machine without an exception in the log; Claude reports the logged state sequence

## 8. Checks on the owner's machine

- [x] 8.1 **[MANUAL – owner]** Run `uv run python tools/fake_tray.py`, watch one cycle in the real tray at the owner's usual scaling. Verify, recorded in `validation.md` (states only):
  - each step's icon and tooltip match the spec table
  - the icon stays centred and legible
  - Quit works
- [x] 8.2 **[MANUAL – owner]** With the app closed, put the usual headset's MAC into `%APPDATA%\budbattery\config.json` as `"tracked": ["<MAC>"]` (design D10), run `uv run python -m budbattery`, then connect and disconnect the headset. Verify:
  - S1 with the right level within 30 s of connecting
  - S6 with the last level after disconnecting
  - tooltip texts as specified
  - the log shows no repeated conflict warning
- [x] 8.3 **[MANUAL – owner]** While the app runs:
  - switch the Windows taskbar between light and dark ("Taskbar switched to light", "Windows restores the old icon after the switch": the icon shows the new theme at the latest 2 s after it reappears). First run on 2026-12-10 failed: Explorer restored the old icon after its 15-s rebuild; fixed by task 5.5
  - change the primary screen's scaling in Windows display settings, for example 100% → 125% ("Scaling changed while running": the icon stays sharp right away; if it only sharpens after up to 30 s, the Qt signal did not fire and Claude records that in ADR 0021)
  - start the app a second time ("Second start": still one icon, the log shows the activation)
  - open the menu ("Native look": Quit in the standard text colour)
- [x] 8.4 **[MANUAL – owner]** Restart Windows Explorer from Task Manager ("Explorer restarted": the icon comes back with the current state). If it does not, Claude adds a re-show on `TaskbarCreated` in this change and the owner checks again.
- [x] 8.5 **[MANUAL – owner]** With the tracked headset connected, log off and log on again. Verify ("Log off with a connected device") that `config.json` holds a last-seen time from just before the log off. Then set ADR 0021 to Accepted, remove the `WM_QUERYENDSESSION` hazard from ROADMAP.md (or keep it with the observed result), and record the outcome in `validation.md`.

## 9. Review

- [x] 9.1 Run `/code-review high` on the branch. Present the findings to the owner; fix the approved ones, each fix sweeping its whole defect class and naming the sweep in the commit message.
- [x] 9.3 Fix the review findings the owner approved on 2026-12-10 (all ten), each fix sweeping its defect class:
  1. unexpected poll failure marks the tooltip " · can't update" (`TrayController.on_poll_failed`, wired to `Poller.failed`; spec app-runtime "Unexpected poll failures do not stop the app")
  2. one theme memory: the watcher emits `notified(light)` on every notification, the controller compares; a change found by the per-poll re-read also starts the re-show check (design D6)
  3. "budbattery is already running." through `QCoreApplication.translate`
  4. any error while setting up the theme notification counts as "unavailable" and releases the handles
  5. the tooltip limit counts UTF-16 units and cuts the name at a code-point boundary
  6. no lock release when a poll outlives the 5-s shutdown wait (design D5)
  7. ADR 0022 for event-triggered polls (04b); ADR 0002 marked partially superseded
  8. design D3 (`done`) and D6 (`Registration` interface) match the code
  9. ADR 0021 D5 names the `ok` reply
  10. `PERSONALIZE_KEY` public in `tray_icon.py` (one-line exception to the 04 freeze, owner 2026-12-10)
- [x] 9.2 Update ROADMAP.md Status (04 implemented, pending archive) and mark the three hazards resolved by 04 (snapshot read from the signal; config single writer; `close()` on quit and session end). Verify with `grep -n "Change 04 must" ROADMAP.md` (no remaining open "must" for 04).

## Workflow follow-up

- Commit and open the PR only when the owner asks (`git push` and the PR need the owner's explicit yes).
- Archive the change on its branch and push into the open PR before merge (project memory).
