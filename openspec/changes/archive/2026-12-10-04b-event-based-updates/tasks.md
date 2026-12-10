# Tasks: 04b-event-based-updates

Legend:
- **[MANUAL – owner]** needs the owner on the Windows 10 machine (real headset, Bluetooth settings, USB stick, sleep). Claude may run the spike or the app against real hardware (read-only) only when the owner agrees.
- Real names and MACs stay in chat and never go into the repo. All MACs and names in code, tests and docs are synthetic (`02:00:00:00:00:NN`, "Example Buds", "Example Headset").
- **No app code (`src/`) before task 3.1 is approved** (owner, 2026-12-10).

Every group ends with `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` passing.

## 1. Branch and records (design D8)

- [x] 1.1 Create branch `feat/04b-event-based-updates` from an up-to-date main (the 04 archive PR #8 was merged on 2026-12-10). This change folder is untracked and carries over when the branch is created. Verify:
  - `git branch --show-current` names the new branch
  - `openspec status --change 04b-event-based-updates` lists all four artifacts as done
- [x] 1.2 Update ROADMAP.md Status: 04b in progress, spike first. Update ADR 0022 Status: "Proposed; spike running (change 04b)". Verify that the ROADMAP Status line and the ADR Status line say the same.

## 2. Spike (`spikes/device_events/watch.py`, design D1)

- [x] 2.1 Write `spikes/device_events/watch.py`:
  - sources (a), (b) and (c) from D1, each started on its own, with one line per source saying "subscribed" or "failed: <code>"
  - the 250 ms sampler (d), built on `budbattery.backend.cfgmgr.read_nodes()`
  - an optional `--winrt` flag for (e), with lazy imports from the `spike` group
  - a Bluetooth/other mark per line, from a filter function the spike defines here and task 5.1 moves into the app
  - timestamps in local time with milliseconds
  - a step marker: any line the owner types (Enter) is echoed as a timestamped `--- note ---` line
  - unregistering on Ctrl+C
  - a module docstring with the D1 run steps

  No `src/` file changes. Verify:
  - `uv run python spikes/device_events/watch.py --help` prints the steps
  - `uv run ruff check spikes` passes
  - with the owner's OK, a 10 s run without device changes prints the "subscribed"/"failed" lines and exits cleanly on Ctrl+C
- [x] 2.2 **[MANUAL – owner]** Run `uv run python spikes/device_events/watch.py` (and with `--winrt` only if (a)–(c) show nothing for steps 1–2). Go through D1 steps 1–6, plus one resume from sleep, and paste the output into chat. Verify that the output covers every step, separated by the step markers the owner types.
- [x] 2.3 Write `openspec/changes/04b-event-based-updates/validation.md` with the spike summary, real IDs replaced by synthetic ones. Per step and source, record:
  - whether it fired, and how often
  - the delay from the notification to the connected flag change and to the battery value (min, max)
  - whether the radio fired on/off
  - whether the subscription survived sleep

  Verify that `uv run pytest tests/test_repo_privacy.py` passes.

## 3. Gate: owner approves the mechanism (design D2)

- [x] 3.1 Propose in chat, from `validation.md` and the D2 criteria:
  - the source or sources
  - the Bluetooth filter inputs
  - the follow-up delay
  - whether radio on/off is covered

  If any D2 escalation applies (no qualifying cfgmgr source, delay above 20 s or spread above 10 s), state it. **Wait for the owner's explicit approval.** Verify that the approval and its date are recorded in `validation.md`.
- [x] 3.2 Set ADR 0022 to Accepted, with the source, delay, radio result and rejected sources with evidence, and update its row in `adr/README.md`. Verify that every link in ADR 0022 and `adr/README.md` resolves.
- [x] 3.3 If the gate chose WinRT, or more than one follow-up, or changed any spec number: stop and revise design D3/D5 (and specs) with `/opsx:update` before group 4. Otherwise record "no revision needed" in `validation.md`. Verify that `openspec validate 04b-event-based-updates --strict` passes.

## 4. Triggered polls in `Poller` (`poller.py`, spec app-runtime "Poll on a device change", "A change during a running poll is not lost", "Bursts of changes collapse", design D4)

- [x] 4.1 Extract `_start_poll()` from `_tick` with no behaviour change. Verify that the existing `tests/test_poller.py` passes unchanged.
- [x] 4.2 Add the pieces from D4:
  - `FOLLOW_UP_MS` (the value approved in 3.1) as a constructor argument with that default
  - the `request_poll()` slot
  - the `_follow_up` single-shot timer
  - `_pending`, with `_on_done` starting the queued poll
  - `stop()` cancelling both
  - DEBUG lines per D6 (immediate, queued, follow-up)

  Add tests in `tests/test_poller.py`, using `FakeBackend` with a scan that blocks on a `threading.Event`:
  - idle request → one poll
  - request while busy → exactly one queued poll after it ends
  - 5 requests within 100 ms → at most 2 polls, plus 1 follow-up
  - the follow-up fires after an injected 50 ms delay, and a new request pushes it back
  - `stop()` with a pending follow-up and a queued poll → no further polls
  - a timer tick while busy is still skipped and does not set a pending poll

  Verify that `uv run pytest tests/test_poller.py` passes.

## 5. Device-change watcher (`backend/device_events.py`, `backend/base.py`, spec device-change-events, design D3, D5, D6, D7)

- [x] 5.1 Add the `DeviceEvents` protocol (`start(on_change) -> bool`, `stop()`) to `backend/base.py`. Add `is_bluetooth_instance(instance_id)` to the new `backend/device_events.py`, moved from the spike's `is_bluetooth` and narrowed to instance IDs (design D3). It reuses `BLUETOOTH_ENUMERATORS` from `cfgmgr.py`.

  Tests in `tests/backend/test_device_events.py` with synthetic IDs cover:
  - each Bluetooth enumerator → true
  - a USB storage instance and an audio endpoint (`SWD\MMDEVAPI\...`) → false
  - case-insensitive matching

  Verify that the tests pass and that `budbattery.backend.device_events` imports no Qt (extend the existing subprocess import test).
- [x] 5.2 Implement `_Win32` and the subscriptions of `CfgmgrDeviceEvents` per D3 and D5:
  - `_Win32`: the ctypes layer (register, unregister, find the radio path, open with access 0, close), taken over from the spike's verified definitions
  - the subscriptions, each independent, with the callback objects held on the instance:
    - the radio handle: reports only `HCI_EVENT`
    - device instances: reports when `is_bluetooth_instance` matches
    - the radio interface class: no report, re-opens the radio
  - callbacks return at once when stopping; otherwise they filter, call `on_change`, catch and log every exception, and return `ERROR_SUCCESS`; they never register or unregister
  - `start()`: one INFO line naming the active subscriptions, one WARNING per failed one; returns False only when none is active; a missing radio is not a failure while the arrival subscription is active

  Tests with a fake `_Win32` (design D7, first five groups):
  - the filter
  - HCI reports while L2CAP and unknown events do not
  - partial and full failure
  - a raising callback
  - no radio at start, then arrival

  Verify that `uv run pytest tests/backend/test_device_events.py` passes.
- [x] 5.3 Implement the radio lifecycle and `stop()` per D5:
  - the worker thread with its queue
  - the radio state (closed / open) under a lock that is never held during a Windows call
  - removal actions: `DEVICEQUERYREMOVE` closes the handle in the callback and queues "unregister"; `DEVICEQUERYREMOVEFAILED` queues "unregister, then open again"; `DEVICEREMOVEPENDING` and `DEVICEREMOVECOMPLETE` close if open, queue "unregister" and report a change
  - arrival while closed queues "open"; on success it registers and reports a change
  - an idempotent `stop()` (stopping flag, worker stop marker and join of at most 2 s, then unregister everything and close the handle from the calling thread)
  - the INFO and WARNING lines of D6

  Tests with the fake `_Win32` (design D7, the remaining groups):
  - query-remove closes the handle in the callback, and the unregister runs on the worker thread (record `threading.get_ident()`)
  - query-remove-failed re-opens the radio
  - remove-complete reports a change, and a later arrival re-opens, re-registers and reports
  - `stop()` twice; `stop()` with a re-open queued → nothing is registered afterwards; callbacks after `stop()` report nothing
  - Windows only (`skipif` not win32): a real `start()`/`stop()` round trip returns True and leaves no worker thread alive

  Verify that `uv run pytest tests/backend/test_device_events.py` passes.
- [x] 5.4 Update CLAUDE.md:
  - the planned layout gains `backend/device_events.py`, and `base.py` is noted with `DeviceEvents`
  - the Priorities row "Immediate update…" names the sources: the radio `HCI_EVENT`, Bluetooth instance events, and the radio re-open (design D8)

  Verify by `git diff CLAUDE.md` review that only those lines changed.

## 6. Wiring (`app.py`, spec app-runtime "Clean quit", "Timer-only polling without notifications", design D3, D5)

- [x] 6.1 Add `events: DeviceEvents | None = None` to `run()`, and a bridge `QObject` with `changed = Signal()` connected to `poller.request_poll`. Call `events.start(bridge.changed.emit)` after `poller.start()`. Shutdown order: `poller.stop()`, `events.stop()`, `poller.wait()`, then the rest unchanged. `main()` passes `CfgmgrDeviceEvents()`.

  Tests in `tests/test_app.py` with a fake `DeviceEvents`:
  - start and stop are called exactly once each, and stop comes after `poller.stop()` (call-order recorder)
  - a fake report triggers a poll
  - `start()` returning False → the app runs and polls on the timer, and the tooltip has no error mark
  - `events=None` → behaviour as in 04 (existing tests pass unchanged)

  Verify that `uv run pytest` passes.
- [x] 6.2 Update the CLAUDE.md Architecture diagram: "Device change events → Poller (immediate + follow-up poll)". Add the ROADMAP.md Hazards "Device-change notification behaviour is unverified on Windows 11" and "Radio re-open after removal is unverified on real hardware (until task 7.7)". Verify by `git diff` review that the texts match design D8.

## 7. Checks on the owner's machine

- [x] 7.1 **[MANUAL – owner]** Start `uv run python -m budbattery --debug`. Connect the tracked headset 5–10 s after a scheduled poll. Verify:
  - the icon shows the connected state within about 2 s
  - it shows the battery value within the 5 s follow-up, or at the latest at the next 30 s tick; record which in `validation.md`
  - the log shows an immediate poll, then a follow-up poll
- [x] 7.2 **[MANUAL – owner]** Power off the headset. Verify that the icon shows disconnected within about 2 s plus scan time, without waiting for the 30 s tick.
- [x] 7.3 **[MANUAL – owner]** Earbuds into the case and out again. Then Bluetooth off and on in Settings. Verify:
  - each transition updates the icon at once
  - each transition's burst leads to at most 2 polls plus 1 follow-up in the log
- [x] 7.4 **[MANUAL – owner]** Plug in a USB stick. Verify that the log shows no triggered poll.
- [x] 7.5 **[MANUAL – owner]** Choose Quit within 1 s of connecting the headset. Verify:
  - the process exits with code 0 within 5 s
  - the log shows "stopped" and no poll after the quit
- [ ] 7.6 **[MANUAL – owner]** Put the PC to sleep, resume it, then connect the headset. Verify that the update is immediate. If it is not, the 30 s tick still updates the icon: record that in `validation.md` and propose a re-subscribe change in ROADMAP.md "Later" (out of scope here).
- [ ] 7.7 **[MANUAL – owner]** With the app running and `--debug`, disable the Bluetooth adapter in Device Manager (needs admin rights), wait 10 s, enable it again, then connect the headset. Verify:
  - disabling completes without Windows asking for a restart or naming the app
  - the log shows the radio released, then opened again
  - the icon shows Bluetooth off while the adapter is disabled
  - the connect after re-enabling updates the icon within about 2 s
- [x] 7.8 Record the results of 7.1–7.7 in `validation.md` with synthetic IDs, and remove the ROADMAP.md Hazard "Radio re-open after removal is unverified" if 7.7 passed. Update ROADMAP.md Status: 04b checks passed. Verify that `uv run pytest tests/test_repo_privacy.py` passes.

## 8. Review

- [x] 8.1 Run `/code-review high` on the branch diff. For each finding, propose the fix of its whole defect class to the owner. Apply only the approved fixes, each commit naming its sweep. Verify that the full suite, `ruff check` and `ruff format --check` pass after the fixes.

## Workflow follow-up

- Commit only when the owner asks. Push and open the PR only after the owner's explicit yes. No `Co-Authored-By` trailer and no "Generated with Claude Code" line.
- Archive the change on this branch and push it into the open PR before merge (`/opsx:archive`).
- `spikes/device_events/` stays after this change. Whether and when to delete it is the owner's call; record the decision in ROADMAP.md.
