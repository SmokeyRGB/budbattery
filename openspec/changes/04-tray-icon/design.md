# Design: 04-tray-icon

## Context

See proposal.md for why. The current state that shapes the approach:

- **`DeviceService`** (`service.py`, ADR 0019):
  - thread-safe (one lock) and Qt-free
  - `poll()` reads the backend outside the lock, then applies the scan and may save `config.json` (with `fsync`) inside it
  - `close()` persists the tracked device's record
  - the `snapshot` property takes the same lock, so a UI-thread read can wait for a disk save (ROADMAP hazard)
- **`CfgmgrBackend.read()`** is plain `ctypes` + `cfgmgr32` with no COM or WinRT, so any thread can call it. It logs `"%s battery conflict on connected transport: %s"` at WARNING on every scan that has a conflict (`backend/cfgmgr.py:655`, logger `budbattery.backend.cfgmgr`).
- **The painter** (`ui/tray_icon.py`, ADR 0020) offers:
  - `make_tray_qicon(variant, level, light_taskbar, sizes=SIZES)`
  - `taskbar_uses_light_theme()` (registry; dark when unreadable)
  - `TrayVariant`
- **`tools/tray_icon_demo.py`** and **`spikes/qt_popup/main.py`** already show `QSystemTrayIcon` with this painter on Windows 10 and PySide6 6.12.1.
- **The menu mock** (`design/tray_menu/`, design D11 of change 00) shows "Open budbattery", a separator and "Quit" (first in the `error` colour; changed to the standard text colour by the owner on 2026-12-10, see D7). "Open budbattery" needs the popup (05), so 04 ships "Quit" alone.
- `tests/ui/conftest.py` runs Qt headless (`QT_QPA_PLATFORM=offscreen`) with a `QGuiApplication`. The tray tests need a `QApplication`, and only one application object can exist per process. The `qapp` fixture therefore moves to `tests/conftest.py` and creates a `QApplication`, which is also a `QGuiApplication`, so the existing UI tests keep working. It stays non-autouse, and Qt is imported inside the fixture, so the Qt-free tests still import no Qt.

## Goals / Non-Goals

**Goals:**
- Every rule in `specs/tray-status` and `specs/app-runtime`, testable without hardware: the snapshot-to-look mapping is a pure function, and polling, single instance and logging are tested with fakes.
- One wiring function that the real entry point and the fake runner both use, so the fake run exercises the code that ships.
- No change to `service.py`, `config.py`, the backend or the painter.

**Non-Goals:**
- Popup, left-click action, "Open budbattery" (05). The activation message from a second start is only logged until 05.
- Configurable poll interval (10). It is a constant here, and `run()` takes it as a parameter for the fake runner.
- `.ts` extraction (`pyside6-lupdate`). Strings use `QCoreApplication.translate` with literal source text, so the later extraction needs no code change.
- Watching every screen's scaling: the notification area exists only on the primary screen's taskbar (D6).

## Decisions

### D1. Modules

| Module | Holds | Why a separate module |
|---|---|---|
| `src/budbattery/__main__.py` | Parses `--debug`, calls `app.main()`; about 10 lines | Entry point for `python -m budbattery` and PyInstaller |
| `src/budbattery/app.py` | `run(backend, store, *, poll_interval_ms, lock_dir, debug) -> int`: QApplication, fonts, single instance, logging, wiring, shutdown | Lets `tools/fake_tray.py` and tests reuse the wiring without argv parsing |
| `src/budbattery/instance.py` | `SingleInstance` (lock file + local server/socket) | Process-level concern with its own tests; 05 connects to its `activated` signal |
| `src/budbattery/poller.py` | `Poller`: QTimer, per-poll worker thread, `snapshot`/`failed` signals | Qt plumbing around the Qt-free service; keeps `service.py` Qt-free (ADR 0019) |
| `src/budbattery/logs.py` | `setup_logging(path, debug)`, `ConflictDedupFilter`, exception hooks | Pure logging; testable with `caplog` and `tmp_path` |
| `src/budbattery/ui/tray.py` | `TrayLook`, `tray_look(snapshot)` (pure), `TrayController` (QSystemTrayIcon, menu, screen-size watch) | The path named in CLAUDE.md |
| `src/budbattery/ui/taskbar_theme.py` | `TaskbarThemeWatcher`: registry change notification for the taskbar theme (D6) | Keeps Windows-only `ctypes` code out of `tray.py`; the controller gets the watcher injected, so its tests need no registry |
| `tools/fake_tray.py` | Scripted cycling backend + `app.run(...)` | Not shipped; lets the owner check every state |

Alternative: everything in `__main__.py`. Rejected: the fake runner and the tests would have to import `__main__`, and single instance, logging and polling would not be testable alone.

### D2. Snapshot → look: one pure function

`tray_look(snapshot: Snapshot | None) -> TrayLook(variant, level, tooltip)`. `None` stands for "no poll result yet".

- Variant per ADR 0020; "no scan yet" maps to `NO_DEVICE` (new; recorded in ADR 0020).
- Level:
  - LEVEL: `tracked.battery`
  - DISCONNECTED: `tracked.battery` (may be `None`, painted as `–`)
  - otherwise: `None`
- Tooltip:
  - Each template is a literal `QCoreApplication.translate("Tray", "...")` with `%1`/`%2` placeholders, filled in one regex pass (`%(\d)`), so a `%` or `%2` inside a device name is never re-expanded.
  - The percent template is `%1 — %2%`.
  - Error suffix: the template `%1 · can't update` wraps the state text.
  - Error with `state is None`: its own text.
- Length:
  - If the result is over 127 characters, the name is cut to `127 - len(rest) - 1` characters plus `…`.
  - Applies only to templates with a name; the others are short by construction (a test asserts it).

`TrayController.apply(look)` compares with the last applied look and calls `setIcon` / `setToolTip` only on change (spec "Icon updates only on change").

Alternative: map inside the controller. Rejected: the mapping is the part with the most cases, and a pure function tests them all without a tray.

### D3. Polling: QTimer in the UI thread, one daemon thread per poll

- `Poller.start()` runs the first poll at once (`QTimer.singleShot(0)`) and starts a repeating `QTimer(poll_interval_ms)`, default 30 000.
- On each tick, if `_busy` is set, the tick is skipped:
  - logged at debug
  - one WARNING once a poll has run for more than 120 s, so a hung `cfgmgr32` call shows up in the log
- Otherwise the tick sets `_busy` and starts `threading.Thread(target=self._work, daemon=True)`.
- `_work` calls `service.poll()` and emits `snapshot(object)`.
  - Any other exception: `log.exception` and `failed` is emitted instead.
  - It emits `done` at the end unless `stop()` was called (then it emits nothing).
  - `failed` reaches `TrayController.on_poll_failed`, which re-applies the last snapshot's look marked as not updating (code review, owner 2026-12-10).
- The signals belong to a QObject that lives in the UI thread. PySide6 delivers emissions from a foreign thread queued, so the slots (`TrayController.on_snapshot`, `_on_done` clearing `_busy`) run in the UI thread. `_busy` is touched only there and needs no lock.
- The UI gets snapshots only from the signal; nothing calls `DeviceService.snapshot`. Until the first emission the tray shows `tray_look(None)`.
- **Exit safety.** `stop()` sets `_stopped` (a `threading.Event`), and `_work` checks it before each emit. A poll still running after shutdown therefore never emits into objects that are being destroyed. `app.run` keeps the `Poller` referenced until the process exits.

Alternatives:
- `QThread` + worker object: at quit, a poll stuck in `cfgmgr32` keeps the thread running. Destroying a running `QThread` aborts the process ("Destroyed while thread is still running"). A daemon thread cannot block exit.
- `QThreadPool`: its global instance waits for running tasks at exit, with the same problem.
- One long-lived worker thread with a queue: more code for the same result. Starting one thread every 30 s costs nothing.

### D4. Shutdown and session end

`app.run` owns a `shutdown()` that runs once (guard flag):
1. `poller.stop()`: stops the timer; no new polls
2. `poller.wait(5.0)`: joins the running worker thread, if any, with a timeout; on timeout it logs a WARNING and continues (the daemon thread dies with the process)
3. `service.close()`
4. `tray.hide()`
5. log "stopped"

Triggers:
- The "Quit" action calls `app.quit()`, and `QCoreApplication.aboutToQuit` → `shutdown()`. One path, so a Quit and a Qt-initiated quit behave the same.
- `QGuiApplication.commitDataRequest` (Windows sends `WM_QUERYENDSESSION`) → `service.close()` only, with no stop. If another app cancels the log-off, polling continues (spec scenario "Session end cancelled"). If the session ends, the record is already on disk however Windows ends the process.
- Calling `close()` twice (session end, then quit) is harmless: it writes the same record again.

**Risk:** Windows sends `WM_QUERYENDSESSION` to top-level windows. With only a tray icon, Qt may have no window that turns it into `commitDataRequest`.
- Task 6.3 checks this without logging off: it sends `WM_QUERYENDSESSION`/`WM_ENDSESSION` to the process's top-level windows with `ctypes` and checks the config and the log.
- If no signal fires, `app.run` creates one hidden, never-shown `QWindow` (`create()` only), which gives Qt a top-level HWND that receives the broadcast. 05's popup window would do the same later.
- The owner confirms with a real log off (task 8.5).

### D5. Single instance: lock file plus local socket

- **Exclusivity:** `QLockFile(%LOCALAPPDATA%\budbattery\budbattery.lock).tryLock(0)`.
  - Atomic, so two simultaneous starts leave one winner.
  - Per user, because it sits in the user's profile.
  - Crash-safe: on Windows the lock holds an open handle that the OS releases when the process dies. Qt also detects stale locks by PID.
  - If a poll is still running when `shutdown()` gives up waiting (5 s), the lock is not released: that poll could still save `config.json`, and a new instance must not start writing meanwhile. The OS releases the lock when the process ends (code review, owner 2026-12-10).
- **Activation:**
  - The winner listens on `QLocalServer` with name `budbattery-<first 16 hex digits of sha256(lock path)>`. The hash makes the name per user without putting a user name in a pipe name; Windows pipe names are machine-wide.
  - The loser connects with `QLocalSocket` (500 ms timeout), writes `activate\n`, waits for the write (500 ms) and exits 0.
  - If it cannot connect (the winner is still starting), it exits 0 anyway: one instance is running either way.
- `SingleInstance.activated` (Signal) is logged at INFO in 04; 05 opens the popup on it.
- The lock is taken before logging writes anything and before `ConfigStore.load()`, so a second instance never touches `config.json`. The loser does not configure the file log. It logs one line to stderr when a console exists.

Alternatives:
- `QLocalServer` alone. The roadmap first named it, but `listen()` on Windows does not reliably refuse a second server with the same name, so two near-simultaneous starts could both run.
- A Win32 named mutex through `ctypes`. Equivalent but Windows-only and untestable headless; `QLockFile` is Qt and is tested on `tmp_path`.

### D6. Taskbar theme and icon sizes: change notifications, no timer

The app learns of both changes from Windows or Qt, so it never wakes up just to check. Every snapshot (one per poll) also re-reads both. That costs nothing, because the app is awake for the poll anyway, and it catches a missed notification at the latest one poll later.

**Taskbar theme: `TaskbarThemeWatcher` (`ui/taskbar_theme.py`).**
- **Setup:** on the UI thread, `RegOpenKeyExW(HKCU, Software\Microsoft\Windows\CurrentVersion\Themes\Personalize, KEY_NOTIFY | KEY_QUERY_VALUE)`, then `CreateEventW` (auto-reset) and `RegNotifyChangeKeyValue(key, False, REG_NOTIFY_CHANGE_LAST_SET, event, True)`, all through `ctypes`.
- **Delivery:** a `QWinEventNotifier(event)` turns the signalled event into `activated` on the UI thread. No extra thread, no window.
- **On `activated`:**
  1. re-arm `RegNotifyChangeKeyValue` first, so a change during the read is not lost (the registration is one-shot)
  2. read `SystemUsesLightTheme` through the existing `taskbar_uses_light_theme()`
  3. emit `notified(bool)` with the value read, every time. The tray controller alone remembers the theme shown and ignores an unchanged value (code review, owner 2026-12-10: a watcher-side copy went stale when the per-poll re-read caught a change first, so a later switch back was dropped).
  4. A theme change found by the per-poll re-read takes the same path as one from the watcher: set the icon, then start the re-show check below.
- **Other values in the key.** The key holds other values (`AppsUseLightTheme`, `EnableTransparency`, `ColorPrevalence`), so most notifications are for other settings. The controller's compare drops them (spec scenario "Other setting in the same place changes").
- **Thread lifetime.** Windows cancels an asynchronous registration when the thread that made it exits. The UI thread lives as long as the app, which is why setup and re-arm both run there.
- **Fallback.** If any setup call fails (or the platform is not Windows, as in the headless tests), the watcher logs one WARNING and reports itself inactive. The tray then relies on the per-snapshot re-read (spec "Theme fallback without change notifications").
- **Cleanup.** `stop()` disables the notifier and closes the event and the key. It is called from `shutdown()`.
- **Testing.** The `ctypes` calls sit behind a small injectable interface, `Registration` (`start`, `rearm`, `stop`). Tests drive `activated` with a fake, and the real registration is checked on Windows in task 5.2.

**Explorer restores an old icon after a theme switch (found in check 8.3, 2026-12-10).**
- **Observed on the owner's Windows 10:** after a switch of the Windows mode, Explorer removes every tray icon for about 15 s (`QSystemTrayIcon.geometry()` is empty, so Windows reports no position) and then shows its own stored copy of each icon. It does not ask the app again: Qt would have re-sent the current icon on `TaskbarCreated`, so no such broadcast comes. Every `setIcon` during those 15 s is lost: the one at the switch and test re-sends at +5 s and +10 s. The next poll sees an unchanged key and sends nothing, so the old icon stays until the state changes. A test icon swapped between light and dark without a theme switch showed every swap.
- **Re-test (8.3, 2026-12-10, `--debug`).** The owner noted the icon might only have sat in the hidden-icons area during the first 15 s. The re-test ruled that out: both switches logged "tray icon shown again after a theme change", none "no tray rebuild seen", so Windows did remove and restore the icon, and the re-send fixed the colour. The icon now changes about 15 s after a switch; almost all of that is Explorer's rebuild, the app adds at most one check interval (1 s). The owner kept the 1 s interval; 0.25 s would save under 1 s (2026-12-10).
- **Fix: re-show after the rebuild.** On a theme change (from the watcher or the per-poll re-read), the controller sets the icon at once (as before), then starts a short check: a `QTimer` every 1 s reads whether the icon has a position (`geometry()` wider and taller than 1 px). Once it has seen the icon missing and then present again, it sends the current icon and tooltip again (forced, ignoring the last-shown key) and stops. If it never sees that, it sends them once after 60 s and stops. A new theme change restarts the check; `hide()` stops it. The presence read and both intervals are injectable for tests.
- **Why a timer here.** Windows gives no signal when the rebuild is over, and Qt gets none either. The check runs only after a theme change and ends within 60 s, so the app still never wakes up on its own in normal running.
- Alternatives (rejected): re-sending on a fixed delay (the rebuild time is not documented and the +5 s/+10 s re-sends were lost); forcing a re-send on every poll (one `NIM_MODIFY` every 30 s for something that changes a few times a year, and up to 30 s late); `WM_SETTINGCHANGE` (arrives at the start of the rebuild, not its end).

**Icon sizes: Qt screen signals.**
- Sizes are `SIZES` plus `round(16 × primaryScreen().devicePixelRatio())` when that is at least 16 and not already in `SIZES`.
- Only the primary screen counts: Windows 10 and 11 show the notification area only on the primary screen's taskbar; secondary taskbars have no tray icons.
- The controller connects to `QGuiApplication.primaryScreenChanged`, and to the current primary screen's `logicalDotsPerInchChanged` (reconnected when the primary screen changes). With Qt 6's per-monitor DPI awareness, a scaling change updates the screen's logical DPI and emits that signal. That is not yet observed on the owner's machine: task 8.3 checks it, and the per-snapshot re-read covers it if it does not fire.
- A repaint happens only when the light flag or the size tuple differs from the last one used.

**Alternatives (rejected):**
- **A 2-second `QTimer`** (the first draft): simple, but it wakes a background utility every 2 s for something that changes a few times a year. Rejected by the owner on 2026-12-09.
- **`WM_SETTINGCHANGE` with `"ImmersiveColorSet"`:**
  - needs a top-level window that receives broadcasts (the same open question as D4)
  - fires for other apps' setting changes too
  - would still need the registry read
- **`QStyleHints.colorSchemeChanged`:** follows the app theme (`AppsUseLightTheme`). It does not fire when only the taskbar changes (Windows' "custom" mode: apps light, taskbar dark).
- **`RegNotifyChangeKeyValue` on a waiting thread:** works, but needs a thread and its shutdown. `QWinEventNotifier` (PySide6 6.12.1 provides it; checked 2026-12-09) does the same on the UI thread.
- **Sizes for every connected screen:** paints images Windows never uses.

### D7. Native menu, standard text colour

- The tray menu is a plain `QMenu` with the app's default style: no proxy style, no stylesheet, no per-item colour. "Quit" looks like every other native tray menu item.
- **History.** The first implementation drew "Quit" in the `error` token through a `QProxyStyle` (change 00 design D11). It worked on the `windowsvista` style (pixel check, 2026-12-10), but in the real tray a red item in the native menu looked out of place. On 2026-12-10 the owner chose the standard text colour, and the style code was removed. The mock `design/tray_menu/` was changed to match.
- **Custom menu moves to 05.** In check 8.3 (2026-12-10) the owner found the native menu's empty check-mark column too wide and asked for a custom, token-styled menu like the ones other tray apps draw. Decision (owner, 2026-12-10): 04 keeps the native menu; change 05 builds the custom menu together with its "Open budbattery" item. Notes for 05: a token-styled `QMenu` (Widgets, per CLAUDE.md) without the check-mark column; rounded corners need a frameless see-through menu window; Windows' square menu shadow must be turned off and a soft shadow drawn instead; colours follow the taskbar theme like the icon (to be confirmed in 05); hover and keyboard-focus states from `design/components/`; checked in the real tray, light and dark.

Alternatives (rejected):
- Red "Quit" through a `QProxyStyle`: built and checked, then rejected by the owner on 2026-12-10.
- A stylesheet on `QMenu::item`: switches the whole menu to stylesheet rendering and cannot target one item.
- A self-drawn menu in 04: more code and a design step for a menu with one item; moved to 05 by the owner on 2026-12-10 (see above).

### D8. Logging

`setup_logging(path, debug)`:
- `RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")`, folder created.
- Format: `%(asctime)s %(levelname)s [%(threadName)s] %(name)s: %(message)s`.
- Root level INFO, or DEBUG with `--debug`.
- A `StreamHandler(sys.stderr)` is added only when `sys.stderr` is not `None` (PyInstaller `--noconsole` sets it to `None`).
- Qt messages go to the logger `qt` through `qInstallMessageHandler`.
- `sys.excepthook` and `threading.excepthook` log uncaught exceptions with their traceback. The `sys.excepthook` also matters inside Qt slots: PySide6 prints slot exceptions via `sys.excepthook`.

`ConflictDedupFilter` is attached to the logger `budbattery.backend.cfgmgr`. For a WARNING whose `record.msg` contains `"battery conflict"`, it keys on `record.getMessage()` (MAC plus values) and passes only the first record per key; everything else passes. The key set is per run and tiny.
- The coupling to the message text is pinned by a test that produces the warning through `CfgmgrBackend` with synthetic nodes, so a reworded message fails the test, not the user.
- Alternative: add a structured `extra` key in `cfgmgr.py`. Rejected for 04 because it changes the backend; this is noted as a possible later cleanup.

Log files hold real MACs and names at DEBUG. They live in `%LOCALAPPDATA%` and never in the repo, like `config.json`.

### D9. Fake runner (`tools/fake_tray.py`)

- **`CyclingBackend`:** loops over a script of scans (and `BackendError`s) instead of stopping at the last one. It lives in the tool, not in `backend/fake.py`, because only the tool needs looping (YAGNI).
- **Script.** About 3 s per step, synthetic MACs `02:00:00:00:00:0N` and "Example Buds"/"Example Headset":
  1. no scan yet
  2. S3
  3. S1 84
  4. S1 25
  5. S1 10
  6. S1 100
  7. S2
  8. S6 60
  9. S7
  10. S8
  11. S5
  12. error after success
- **Tracking.** The tool calls `service.track(MAC)` itself between steps 2 and 3. It reaches the service through a hook that `app.run` accepts (`on_ready(service)`), used only by tools and tests.
- **Isolation.**
  - The config lives in a `TemporaryDirectory`, so the owner's real `config.json` is never touched.
  - The tool passes its own `lock_dir`, so it can run next to the real app.
- S4 needs 60 minutes without change. The tool reaches it with a service clock that advances 61 min on the step before; `run()` accepts `clock` for this.

### D10. Real-hardware check without a selection UI

Before change 06 nothing can set the tracked device from the UI. The owner, with the app closed:
1. finds the device's MAC in the log (DEBUG lists every candidate)
2. adds `"tracked": ["<MAC>"]` to `%APPDATA%\budbattery\config.json`
3. starts the app

No CLI flag is added for this: it would be shipped code for a two-change gap.

The file has to exist for step 2. `ConfigStore` writes only when something is saved, and with nothing tracked nothing is, so after the first start there was no file to edit (owner, 8.2 on 2026-12-10). `run()` therefore writes the defaults (`store.save(Config())`) after the single-instance check and before the `DeviceService` is built, if `store.path` does not exist. `ConfigStore.load()` keeps its rule of never creating the file (`config.py` stays unchanged); a failed save is logged by `save()` and the app runs on. A damaged file is not affected: it exists, so `load()` quarantines it as before.

### D11. Documentation

- **ADR 0021** "App runtime: single instance, polling, shutdown, logging" records D3, D4, D5, D6 and D8 with their alternatives, plus the 30 s default. Add its row to `adr/README.md`.
- **ADR 0016:** add the S5 tooltip and the error-before-first-scan tooltip once the owner approves the wording (task 1.2).
- **ADR 0020:** add the row "no scan yet → no device" to the S-state mapping.
- **CLAUDE.md:** add `app.py`, `instance.py`, `poller.py` and `logs.py` to the planned layout; fix the `service.py` comment ("04 adds timer/thread/signals" → "in `poller.py`").
- **ROADMAP.md:**
  - Status: 04's state
  - Hazards: mark three as resolved by 04 (snapshot read from the signal; config single writer; `close()` on quit and session end)
  - add the hazard on `WM_QUERYENDSESSION` delivery until it is verified

## Risks / Trade-offs

- [`commitDataRequest` never fires for a tray-only app] → D4: checked with synthetic messages (task 6.3), fallback hidden `QWindow`, owner log-off check (8.5). The worst case if all fail is the ADR 0019 lag: last-seen time off by up to one value step.
- [A poll hangs forever inside `cfgmgr32`] → the busy flag stops new polls, a WARNING after 120 s, the icon keeps its last state, and Quit still works (daemon thread). No auto-restart of polling, because a second concurrent call into a hung `cfgmgr32` would not help.
- [The registry notification cannot be set up, or a notification is missed] → one WARNING; the per-snapshot re-read shows the change at the latest one poll (30 s) later.
- [`logicalDotsPerInchChanged` does not fire on a scaling change] → the per-snapshot re-read rebuilds the icon within one poll; the owner checks the signal in task 8.3.
- [Explorer not ready at login (relevant with autostart, change 10)] → `QSystemTrayIcon` is shown regardless and Qt re-adds it on `TaskbarCreated`; checked through an Explorer restart (task 8.4). If it fails, a retry is added in this change.
- [The dedup filter keys on message text] → pinned by a test through the real `CfgmgrBackend`.
- [A Windows 11 tray or menu looks different] → unverified, no machine (existing hazard); nothing here is Windows 11 specific.
- [The log file holds real MACs] → user profile only; `tests/test_repo_privacy.py` keeps them out of the repo.
- [Two instances during the window between `tryLock` and `listen`] → the loser exits 0 even if it cannot connect, so at most one instance runs; only the activation message is lost.

## Migration Plan

Nothing to migrate: this is the first runnable app. `config.json` written by 03's validation runs is read as is. Rollback is reverting the change; no data format changes.

## Open Questions

- Wording of the two new tooltips (S5, error before the first scan): proposed in the spec; the owner approves or rewords them in task 1.2. A rewording changes only strings.
- Whether `commitDataRequest` arrives without a Qt window (D4): settled by task 6.3. Either outcome is covered by the planned fallback.
