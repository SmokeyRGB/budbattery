# Design: 04b-event-based-updates

## Status

- 2026-12-10: proposed. Owner decisions in the proposal round (2026-12-10):
  - the spike ends in an approval gate before app code
  - a change during a running poll queues one poll
  - any Bluetooth device (and the radio) triggers
  - WinRT packages may become runtime dependencies if the fallback is needed
- 2026-12-10: spike run and gate passed (tasks 2.2–3.2; evidence in `validation.md`, ADR 0022 Accepted). The owner chose:
  - sources (c) `HCI_EVENT` on the radio handle and (b) Bluetooth-filtered device-instance events
  - (a) narrowed to the radio interface class, only to re-open the radio
  - a follow-up delay of 5 s
  - closing the radio handle on removal and re-opening it on arrival

  WinRT is not needed. D2, D3, D5–D8 below are revised for this (task 3.3, `/opsx:update`).
- 2026-12-10: owner checks done (7.6 and 7.7 skipped). The code review (high) found that D5 cancelled the radio subscription on the removal request, so a cancelled removal was never seen, plus races in opening and stopping. D5 and D7 were corrected with the owner's approval (task 8.1).
- Still open: sleep and resume (spike step 7, task 7.6), a real radio removal (task 7.7), Windows 11.

## Context

See proposal.md (Why). Current state:
- `Poller` ([poller.py](../../../src/budbattery/poller.py)): a `QTimer` in the UI thread starts one daemon thread per poll. `_busy` is touched only in the UI thread, and a tick during a running poll is skipped. `stop()` and `wait()` are used by `app.run()`'s shutdown.
- `app.run(backend, store, ...)` wires service, poller and tray. Tests and `tools/fake_tray.py` call it with `FakeBackend`; `main()` passes `CfgmgrBackend`.
- `backend/cfgmgr.py` loads `cfgmgr32` through `ctypes.WinDLL`. It has `BLUETOOTH_ENUMERATORS = ("BTHENUM", "BTHHFENUM", "BTHLE", "BTHLEDEVICE")` and `read_nodes()`.
- The connected signal is the undocumented node property `{83DA…} 15` (ADR 0017), read by polling. The spike confirmed that paired devices' nodes do not arrive or leave on connect and disconnect. Only the radio's `HCI_EVENT` marks them (`validation.md`, finding 2).
- `ui/taskbar_theme.py` already shows the pattern of a Windows notification feeding a Qt signal.
- `spikes/device_events/watch.py` holds working ctypes definitions for `CM_NOTIFY_FILTER`, the callback type, event-data parsing and opening the radio. They were verified on the owner's machine; D3 reuses them.

## Goals / Non-Goals

**Goals:**
- The tray reflects a connect or disconnect within about 2 s plus scan time. The battery value appears within the 5 s follow-up, or at the next 30 s tick if Windows stores it later.
- No change to `Backend`, `DeviceService`, snapshots or the tray.
- Notifications are an accelerator only: with none, the app behaves exactly as in change 04.

**Non-Goals:**
- No reading of battery values or connection state from notification payloads. The poll stays the only source of truth, so the battery-node rule (ADR 0018) is applied in one place. The HCI event's address and connected flag are ignored.
- No retry of a subscription that failed at start. Re-opening the radio after it returns is in scope (owner, 2026-12-10). Re-subscribing after sleep and resume is not, unless task 7.6 shows it is needed; that would be its own change.
- No support for more than one Bluetooth radio: the first present one is used, and a second one is logged at INFO.
- No change to the fake runner (`tools/fake_tray.py`).

## Decisions

### D1. Spike: `spikes/device_events/watch.py` (not shipped)

A console script with no Qt and no app code changes. It subscribes to every candidate source at once and prints one timestamped line per notification:
- (a) `CM_Register_Notification` with `CM_NOTIFY_FILTER_TYPE_DEVICEINTERFACE` and `CM_NOTIFY_FILTER_FLAG_ALL_INTERFACE_CLASSES`: arrival and removal, interface class GUID, symbolic link.
- (b) `CM_Register_Notification` with `CM_NOTIFY_FILTER_TYPE_DEVICEINSTANCE` and `CM_NOTIFY_FILTER_FLAG_ALL_DEVICE_INSTANCES`: enumerated, started and removed, with instance ID.
- (c) `CM_Register_Notification` with `CM_NOTIFY_FILTER_TYPE_DEVICEHANDLE` on the Bluetooth radio, opened through its `GUID_BTHPORT_DEVICE_INTERFACE` interface. Logs `CM_NOTIFY_ACTION_DEVICECUSTOMEVENT` with `GUID_BLUETOOTH_HCI_EVENT` (documented per-address connect and disconnect for classic Bluetooth). If opening the radio fails without admin rights, the script logs that and continues; that alone rules (c) out.
- (d) A sampler thread reads `read_nodes()` every 250 ms and prints when a node's connected property or battery value changes. This gives the latency from notification to connected flag to battery value.
- (e) WinRT, only with `--winrt`, and only run if (a)–(c) give no usable signal: a `DeviceWatcher` for Bluetooth devices with `System.Devices.Aep.IsConnected`, or `ConnectionStatusChanged` per known device.

Every line is marked as Bluetooth or not by the D3 filter, so the filter is tested on real data. Real MACs and names appear only on the console. The owner pastes the output in chat, and `validation.md` records a summary with synthetic IDs.

The owner runs these steps (each 3 times where noted):
1. headset connects (3×)
2. headset disconnects by power-off (3×)
3. earbuds go into the case
4. earbuds come out of the case
5. Bluetooth off, then on, in Settings
6. a USB stick is plugged in (negative check)

Alternative: guess at one source and build it directly. Rejected: (a) and (b) may stay silent for a paired device that only changes its connection state. Only the spike shows which source works.

### D2. Choosing the source at the gate

A source qualifies when, on every run of steps 1–4:
- it fires within 1 s for connect and disconnect
- the D3 filter can tell its events are Bluetooth
- it needs no admin rights
- it opens no window

Preference among qualifying sources: the fewest sources that cover steps 1–5, then cfgmgr over WinRT (no new dependency, same DLL as the backend). Combining (a)/(b) with (c) is allowed if each covers different steps.

Radio on/off counts only when it fires in step 5. Otherwise the spec's fallback applies (the scheduled poll picks it up, ADR 0022 says so).

The follow-up delay is the slowest observed time from notification to battery value in step 1, plus 1 s, rounded up to whole seconds, at least 2 s. It is recorded in ADR 0022 and as a constant in `poller.py`. If that time is above 20 s or varies by more than 10 s between runs, the gate decides instead whether one follow-up is enough (spec "Poll on a device change" says one).

**Result (gate, 2026-12-10):**
- (c) is the only source that qualifies for steps 1–4.
- (b) covers step 5, also with nothing connected. (a) and (b) are silent for Bluetooth on steps 1–4.
- The battery delay could not be measured (no value changed), so the delay rule could not be applied. The owner set **5 s**, which covers the measured connected-flag lag of up to about 0.4 s.

Chosen: (c) and (b), plus (a) narrowed to the radio interface for recovery (D3, D5).

### D3. Module: `backend/device_events.py`, Qt-free

Subscriptions held by `CfgmgrDeviceEvents`, each on its own (a failure of one does not stop the others; spec "Subscription failure does not stop the app"):
- **Radio events, from (c).** `CM_NOTIFY_FILTER_TYPE_DEVICEHANDLE` on the radio handle. The handle is opened with `CreateFileW` on the first present `GUID_BTHPORT_DEVICE_INTERFACE` path, with access 0 and shared read/write.
  - A report is made only for `CM_NOTIFY_ACTION_DEVICECUSTOMEVENT` with `GUID_BLUETOOTH_HCI_EVENT`. The spike saw about 15 L2CAP and other custom events per connect, and the HCI event already covers each transition.
  - The removal actions are handled per D5.
- **Bluetooth on/off, from (b).** `CM_NOTIFY_FILTER_TYPE_DEVICEINSTANCE` with `CM_NOTIFY_FILTER_FLAG_ALL_DEVICE_INSTANCES`. A report is made when `is_bluetooth_instance(instance_id)` is true.
- **Radio arrival, (a) narrowed.** `CM_NOTIFY_FILTER_TYPE_DEVICEINTERFACE` with `ClassGuid = GUID_BTHPORT_DEVICE_INTERFACE` and no "all classes" flag, so no other device class wakes it. On `INTERFACE_ARRIVAL` while no radio is open, it asks the worker (D5) to open the radio. This also covers "no radio at start".

Module contents:
- `CfgmgrDeviceEvents`, with `start(on_change: Callable[[], None]) -> bool` and `stop()`. `start()` returns True when at least one subscription is active. A radio that is missing at start is not a failure as long as the arrival subscription is active.
- `is_bluetooth_instance(instance_id: str) -> bool`: a pure filter, moved from the spike's `is_bluetooth`. It matches when the instance ID, case-insensitive, starts with `<enumerator>\` for one of `BLUETOOTH_ENUMERATORS`, which is imported from `cfgmgr.py`, not copied. The interface-path and class-GUID forms of the spike filter are not needed: the radio subscriptions are already Bluetooth-only.
- `_Win32`, a thin class around the ctypes calls (register, unregister, find the radio path, open, close). The constructor takes it, so tests can pass a fake and drive callbacks without hardware. Justification: the removal and re-open logic (D5) cannot be tested otherwise. It is one class with no interface hierarchy.
- `DeviceEvents`, a `Protocol` with `start`/`stop` in `backend/base.py`, next to `Backend`. Justification: tests need a fake, and the BLE or Linux backend later needs its own source. It is two methods, with no registry and no factory.

Why a new module instead of `cfgmgr.py`: `cfgmgr.py` reads state (about 600 lines). Subscribing has its own lifecycle (register, callback, unregister, radio removal), so it is a separate responsibility. Why under `backend/`: it is Windows-API specific and swaps together with the backend.

Wiring: `app.run(..., events: DeviceEvents | None = None)`. `None` (tests, fake runner) means timer-only, exactly as in 04. `main()` passes `CfgmgrDeviceEvents()`. A small `QObject` bridge in `app.py` with `changed = Signal()` is what `on_change` emits. The signal is connected to `poller.request_poll`, which Qt delivers queued to the UI thread. No new Qt module is needed.

Alternative: let `Poller` own the watcher. Rejected because it would tie a Windows source to the Qt scheduling class, and `poller.py` would need a Windows import.

### D4. `Poller.request_poll()`: immediate, queued, follow-up

All of this runs in the UI thread only, like `_busy` today.
- `request_poll()`:
  - if stopped, return
  - (re)start a single-shot `QTimer` `_follow_up` with the D2 delay (5 s, `FOLLOW_UP_MS = 5_000`)
  - if a poll is running, set `_pending = True`; otherwise start a poll now
- `_follow_up` timeout: if a poll is running, set `_pending = True`; otherwise start a poll. It does not restart itself.
- `_on_done`: clear `_busy`; if `_pending`, clear it and start a poll.
- `_tick` (timer): unchanged. It skips while busy, warns about a hang, and does not touch `_pending`.
- `stop()`: also stops `_follow_up` and clears `_pending`.
- Start-a-poll logic moves from `_tick` into `_start_poll()`, used by all three paths (DRY).

Coalescing follows from this: one running poll plus at most one queued poll, and each report pushes the follow-up back, so a burst ends in one follow-up (spec "Bursts of changes collapse").

Alternative: debounce reports by about 300 ms before the first poll. Rejected: the queued poll already absorbs a burst, and a debounce adds latency to every change. Revisit only if the spike shows scans are expensive.

Alternative: reset the 30 s timer after an event poll. Rejected: it is not needed, and keeping the schedule unchanged keeps "Poll schedule" untouched.

### D5. Callback thread, radio removal and re-open, shutdown order

**Callbacks.**
- Windows calls every `CM_Register_Notification` callback on a thread-pool thread. Each callback object (`WINFUNCTYPE`) is held on the watcher for as long as it is registered.
- A callback:
  - returns at once if the watcher is stopping
  - filters
  - calls `on_change()`, which emits a Qt signal and posts it without waiting
  - returns `ERROR_SUCCESS`
- It catches every exception and logs it, because an exception in a ctypes callback would otherwise only go to stderr, which is absent in a `--noconsole` build.
- No callback calls `CM_Unregister_Notification` or `CM_Register_Notification`. Microsoft documents unregistering from inside a callback as a deadlock. Registering is kept off callbacks for the same reason.

**Radio removal and re-open.** One daemon worker thread (`threading.Thread` fed by a `queue.Queue`) owns every open, register and unregister of the radio subscription, including the first open at start: `start()` queues "open" and waits for its result for at most 2 s (code review, 2026-12-10, finding 2). This serialises the radio's state (closed / open) without callbacks waiting on each other. The state is guarded by a lock that is held only for the state change itself, never during a Windows call. A registration is stored only if, under that lock, the watcher is not stopping and holds no other radio registration; otherwise the worker unregisters it and closes its handle (findings 2 and 3).

What happens on each radio-handle action (Microsoft's documented sequence; corrected after the code review, 2026-12-10, finding 1):
- `DEVICEQUERYREMOVE`: close the radio handle inside the callback (`CloseHandle` is allowed there; Microsoft's sample does the same). Windows can then remove the radio (spec "Never block removal of the radio"). The registration is **kept**, so Windows can still deliver the outcome.
- `DEVICEQUERYREMOVEFAILED`: the removal was cancelled and the radio stays. The worker gets "unregister, then open again" (a new handle and registration).
- `DEVICEREMOVEPENDING` / `DEVICEREMOVECOMPLETE`: close the handle if it is still open, the worker gets "unregister, then open again", and a change is reported (the radio is gone, so the poll shows Bluetooth off). Opening again picks up another radio that is still present, or finds none and waits for an arrival (finding 5).
- Radio interface arrival, from narrowed (a): the worker gets "open". If no radio is open, it opens one, registers (c) and reports a change, because devices may have reconnected while the radio was away. On failure it logs one warning per arrival.

**Callback lifetime.** `_Win32` keeps a callback object for as long as Windows may call it. If `CM_Unregister_Notification` fails, the callback is kept for the rest of the run, not freed (finding 4).

Why a worker thread rather than the UI thread: the module stays Qt-free (D3), and the UI thread may be inside `poller.wait()` during quit.

Alternative: one short-lived thread per action. Rejected: two quick removals and arrivals could then run out of order.

**Stop and quit.** `stop()`, called from the UI thread:
1. set "stopping"
2. send the worker a stop marker and join it (2 s at most; a stuck worker is logged and left behind as a daemon)
3. unregister (a), (b) and (c) from the calling thread
4. close the radio handle

It is idempotent. ctypes releases the GIL during each Windows call, so a callback that is running at that moment can finish.

Shutdown order in `app.run()`:
1. `poller.stop()`
2. `events.stop()`
3. `poller.wait(5 s)`
4. the rest as in 04 (spec "Clean quit")

After `poller.stop()`, any report still in flight reaches a stopped poller and does nothing.

### D6. Logging

- INFO at start: which subscriptions are active. WARNING, once per failed subscription, with its `CR_*` code or Windows error.
- INFO when the radio is released (removal) and when it is opened again. INFO when a second radio is present and ignored.
- DEBUG per accepted report: the source and the instance ID or event kind, so the owner can trace a delayed update with `--debug`. The log is local. MACs already appear there at debug level (backend candidates, ADR 0018).
- DEBUG per poll started from a request, marked as immediate, queued or follow-up.

### D7. Tests

- `tests/test_poller.py`, with `qapp` and a `FakeBackend` whose scan can block on an event:
  - a request while idle starts a poll
  - a request while busy queues exactly one
  - five requests in a burst lead to at most two polls, plus one follow-up
  - the follow-up fires after the delay (short delay injected)
  - `stop()` cancels a pending follow-up and a queued poll
  - a timer tick still skips while busy
- `tests/backend/test_device_events.py`, with a fake `_Win32` that records calls and lets the test invoke callbacks:
  - `is_bluetooth_instance` on synthetic instance IDs: each Bluetooth enumerator → true; USB storage and audio endpoints (`SWD\MMDEVAPI`) → false; case-insensitive
  - an HCI custom event reports; L2CAP and unknown custom events do not
  - partial and full subscription failure → one warning each, and `start()` returns False only when nothing is active
  - `DEVICEQUERYREMOVE` closes the handle within the callback and keeps the registration; a following `DEVICEQUERYREMOVEFAILED` unregisters on the worker thread (not the callback thread) and re-opens the radio
  - `DEVICEREMOVECOMPLETE` reports a change; a later radio arrival re-opens the radio, re-registers and reports a change; with a second radio present, it is opened right after the drop
  - an arrival during `start()` leads to exactly one open and one registration; a slow open during `stop()` leaves nothing registered
  - a failed unregister keeps the callback object
  - no radio at start → `start()` is True, and a later arrival opens it
  - `stop()` twice → no error; `stop()` while a re-open is queued → nothing is registered afterwards; callbacks after `stop()` report nothing
  - a callback that raises → the exception is logged and `ERROR_SUCCESS` is returned
  - Windows only (`skipif` not win32): a real `start()`/`stop()` round trip with the real `_Win32` returns True and leaves no worker thread behind
- `tests/test_app.py`: `run()` with a fake `DeviceEvents` calls start and stop exactly once, stop after `poller.stop()`. A fake report leads to a poll. `events=None` behaves as before.
- Real connect, disconnect and radio-removal timing is a manual check on the owner's machine (tasks group 7).

### D8. Documentation

- ADR 0022 Accepted at the gate (done in task 3.2), with the chosen source, the follow-up delay, the radio result and the rejected sources with evidence. ADR 0002's partial supersession stays as written.
- `adr/README.md`: status of 0022 (done in task 3.2).
- CLAUDE.md:
  - the Architecture diagram gains "Device change events → Poller (immediate + follow-up poll)"
  - the planned layout gains `backend/device_events.py`
  - the Priorities row names `CM_Register_Notification` and gets the precise sources: radio `HCI_EVENT`, Bluetooth instance events, radio re-open
- ROADMAP.md: Status for 04b. Hazards gain "Device-change notification behaviour is unverified on Windows 11" and, until task 7.7 passes, "Radio re-open after removal is unverified on real hardware".
- No dependency change (WinRT not chosen).

## Pre-mortem

Assume 04b shipped and failed. Likely causes and what the plan does about each:
- **No usable cfgmgr signal for a paired device's connect or disconnect.** Ruled out by the spike: (c) fired on every transition (`validation.md`).
- **The connected flag lags the notification** (up to about 0.4 s measured), so the immediate poll still reads the old state. The queued poll and the 5 s follow-up cover it.
- **The battery value arrives later than 5 s** (not measurable in the spike). The next 30 s tick shows it. Task 7.1 checks it on real use; a longer delay would be a small follow-up change.
- **An event storm** (114 instance events when Bluetooth turns on) causes many scans. D4 allows at most one running and one queued poll at a time, plus one follow-up. A burst that lasts seconds still gives back-to-back polls: task 7.3 measured about 23 polls in 8 s after Bluetooth on, which the owner accepted (2026-12-10, rare event, cheap polls).
- **The app blocks disabling the adapter**, because its open radio handle makes Windows ask for a restart. The handle is closed on `DEVICEQUERYREMOVE` (D5), and task 7.7 checks it in Device Manager.
- **A deadlock** between unregistering and a running callback, either on quit or on radio removal. No callback registers or unregisters (D5); that work runs on the worker or in `stop()`. ctypes releases the GIL, and the callbacks never wait on the UI thread or a held lock. Tests check unregistering on the worker thread; the owner's checks quit during a connect and disable the adapter.
- **A crash in a callback goes unseen.** Each callback catches and logs every exception (D5).
- **The subscription is silently lost after sleep and resume.** The 30 s timer still updates. Task 7.6 checks it; a fix would be its own change.
- **Real MACs leak into the repo** through spike output. Output stays in chat and a local scratch file. `validation.md` uses synthetic IDs, and `tests/test_repo_privacy.py` runs in every task group.

## Risks / Trade-offs (hazards)

- [Undocumented behaviour: which notifications Windows sends on a Bluetooth connection change] → measured on the owner's Windows 10 machine with one headset; Windows 11 and BLE-only devices are unverified (added to ROADMAP hazards).
- [`HCI_EVENT` is documented for classic Bluetooth; a BLE-only device may not raise it] → its connect then shows at the next 30 s tick. The owner's headset connects over classic Bluetooth. A BLE source would be part of the later `ble-backend` item.
- [More polls during connect, disconnect and Bluetooth on/off] → bounded by D4. The service saves only on value changes (ADR 0019), so there are no extra disk writes per poll.
- [One 5 s follow-up may be too early for a late battery value] → the 30 s tick catches it; task 7.1 records what the owner sees.
- [The radio-removal path is only exercised by fakes until task 7.7] → task 7.7 checks it in Device Manager. Until then, a failure there degrades to timer-only updates, not a crash.

## Migration Plan

No data or config change. Rollback is passing `events=None` in `main()` (timer-only, the behaviour of 04), or reverting the change.

## Open Questions

- Whether the subscriptions survive sleep and resume (task 7.6). The result changes no task in this change; a fix would be its own change.
