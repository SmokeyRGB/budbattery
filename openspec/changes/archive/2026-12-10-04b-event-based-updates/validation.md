# Validation: 04b-event-based-updates

## Spike run (tasks 2.2 and 2.3), 2026-12-10

Machine: the owner's Windows 10 (build 19045), one headset ("Example Buds", synthetic name), normal user rights. Script: `spikes/device_events/watch.py`, sources (a)–(d) as in design D1; (e) WinRT was not run, because (c) gave a usable signal. Raw output stayed in chat and in a local scratch file; it is not in the repo. Times are relative to the owner's note before each step; the note is typed by hand, so they show order and lag between sources, not the owner's reaction time.

Subscribing worked for (a), (b) and (c) on the first try, without admin rights; the radio handle for (c) opened with access 0.

### Runs

- Run 1 (ended 12:41): steps 1–6. Its console output was cut off by the terminal's scrollback; only the end of step 5 and all of step 6 were recovered. Step 6 is taken from this run. The owner's first try of step 5 had a Bluetooth driver problem and is ignored (owner, 2026-12-10).
- Run 2 (12:44–12:47): output written to a file. Steps, in order: disconnect, connect, disconnect (the headset reconnected by itself about 11 s later), disconnect, connect, earbuds into case, earbuds out of case, Bluetooth off, Bluetooth on. The run started with the headset connected, so it has 2 deliberate connects (plus 1 automatic reconnect and the case-out connect), not 3.
- Step 7 (sleep and resume) was not run: the owner did not want to put the PC to sleep (owner, 2026-12-10). Still open; also task 7.6.

### Results per source

| Step | (a) interfaces, BT-marked | (b) instances, BT-marked | (c) radio handle | (d) sampler: connected flag |
|---|---|---|---|---|
| Disconnect (3×) | 0 (only non-Bluetooth audio endpoints, 3–6 lines) | 0 (same) | `HCI_EVENT connected=0` every time, with the device address; also `L2CAP_EVENT` and `RADIO_IN_RANGE`; 6–21 events per disconnect | flips 0.18–0.26 s after the HCI event |
| Connect (2× + 1 automatic) | 0 | 0 | `HCI_EVENT connected=1` every time; 15 events per connect | flips 0.10–0.41 s after the HCI event |
| Earbuds into case | 0 | 0 | `HCI_EVENT connected=0` | flips 0.18 s after |
| Earbuds out of case | 0 | 0 | `HCI_EVENT connected=1` | flips 0.27 s after |
| Bluetooth off | 122 | 57 | 8 events (one event GUID not in the known table, then `HCI_EVENT connected=0`) | all Bluetooth nodes go not present 0.1–0.9 s after the first (c) event |
| Bluetooth on | 122 | 114 | 24 events; the radio handle survived off/on | nodes return within about 6 s; device-level `connected` flags flicker (true, then false about 3 s later) before the headset reconnects about 6 s after the first event |
| USB stick in/out (run 1) | 0 (all non-Bluetooth) | 0 | none | none |

Battery value: the sampler saw **no battery value change in any step**. The value Windows stored stayed the same across every disconnect and connect, so the delay from a connect to a new battery value could not be measured in this run.

### Findings

1. (c) `GUID_BLUETOOTH_HCI_EVENT` on the radio handle is the only source that fires on every connect and disconnect, and it fires first: the connected flag that the backend reads follows it within 0.1–0.4 s.
2. (a) and (b) see no Bluetooth-marked event on a connect or disconnect. Windows adds or removes only audio endpoints (`SWD\MMDEVAPI`), which are not Bluetooth by the filter and also fire for non-Bluetooth audio. They do fire, in large numbers, when Bluetooth is turned off or on.
3. Radio off/on: (c) also fires (the headset's HCI disconnect and connect, and an unknown event), and (b) fires for every Bluetooth node.
4. The filter marked every USB line and every audio-endpoint line as not Bluetooth (spec "Ignore unrelated devices").
5. An immediate poll can come too early: the connected flag lags the HCI event by up to about 0.4 s (at the sampler's 250 ms resolution).
6. Unknown: the battery delay (finding above), behaviour after sleep and resume (step 7), and what happens to the radio handle when the Bluetooth driver restarts or the adapter is removed (the owner's first try of step 5 had a driver problem, not logged).

## Gate (task 3.1): approved by the owner on 2026-12-10

- **Sources:** (c) `GUID_BLUETOOTH_HCI_EVENT` on the radio handle for connect and disconnect, plus (b) device-instance events filtered to Bluetooth enumerators for Bluetooth off and on (also when no device is connected). (a) is used only to see the radio interface (`GUID_BTHPORT_DEVICE_INTERFACE`) arrive again, see below. WinRT (e) is not needed and stays a spike-only dependency.
- **Follow-up delay: 5 s**, set by the owner (D2 escalation: the battery delay could not be measured, finding above). It covers the measured connected-flag lag (up to about 0.4 s) with margin; a battery value that arrives later shows at the next 30 s tick. Task 7.1 checks it on real use.
- **Radio handle lost (driver restart, adapter re-plugged):** close the handle when Windows reports the radio being removed, and re-open it when the radio interface arrives again (owner, 2026-12-10). This adds scope to design D3/D5, so task 3.3 revises the artifacts before group 4.
- **Radio on/off is covered** (spec "Report the Bluetooth radio turning on or off": signal available, through (b) and (c)).
- Rejected: (a) and (b) as the connect/disconnect signal (silent for Bluetooth on connect and disconnect, finding 2); WinRT (not needed).
## Artifact revision (task 3.3), 2026-12-10

The gate added scope (radio re-open, narrowed (a)), so the artifacts were revised with `/opsx:update` before group 4, with the owner's confirmation:

- design: Status, Non-Goals, D2 result, D3, D5 to D8, pre-mortem, risks
- spec `device-change-events`: radio on/off made unconditional; new requirements "Recover when the Bluetooth radio returns" and "Never block removal of the radio"; per-subscription failure
- proposal: no WinRT or `pyproject.toml` change
- tasks: 5.1 to 5.4, 6.2, 7.1, 7.3, new 7.7 (Device Manager), 7.8

`openspec validate 04b-event-based-updates --strict` passes.

## Out-of-scope finding: `run_app` test helper (2026-12-10)

Found while writing task 6.1's tests: the `run_app` helper in `tests/test_app.py` (change 04) removed `quit_when` from its arguments before the app ran, so three existing app tests quit about 120 ms after the first tray instead of waiting for their condition. Fixed in two lines; all 11 app tests pass with the conditions active. The owner decided on 2026-12-10 to keep the fix on this branch as its own commit (`fix: honour quit_when in the run_app test helper`), named in the PR description as an out-of-scope finding.

## Checks on the owner's machine (group 7), 2026-12-10

Two app runs with `--debug` (13:12–13:15 and 13:15–13:16). Evidence: the app log, read by Claude with MACs replaced by labels ("Example Buds" is the tracked headset), plus what the owner saw on the icon.

| Check | Result |
|---|---|
| 7.1 connect | Pass. Each connect raised `HCI_EVENT`; the poll started within 2 ms and the tracked state changed to S1 in the same second. Battery value shown within the 5 s follow-up (owner). |
| 7.2 disconnect | Pass. Same timing, state S6 in the same second. |
| 7.3 case, Bluetooth off/on | Pass with notes. Case in/out as 7.1/7.2. Bluetooth off → S8 within 1 s, on → S1 within 1 s. Notes: (1) Bluetooth on produced device events for about 8 s and about 23 polls (one running plus one queued at a time, but back to back), above the "2 polls plus 1 follow-up" in the task text; the owner accepted this on 2026-12-10 (rare event, polls are cheap). (2) About 3 s after Bluetooth on, Windows reported the headset not connected for about 3 s (S1 → S6 → S1), the flicker the spike saw; the owner accepted it. |
| 7.4 USB stick | Pass. Only scheduled polls in that window. |
| 7.5 quit | Pass per the owner (app closed, `stopped` logged, no poll after it). The log shows the quits 1.3 s after the menu click, but not within 1 s of a connect, so quit-during-a-poll was not exercised on hardware (it is covered by tests). |
| 7.6 sleep/resume | Not run (owner, 2026-12-10). Open. |
| 7.7 radio removal | Skipped (owner, 2026-12-10), result inconclusive. First try: the owner stopped the Bluetooth service, which restarted itself; the radio was not removed, and notifications kept working through it. Second try (13:35–13:37): disabling "Intel(R) Wireless Bluetooth(R)" in Device Manager made Windows ask for a restart ("Die Hardwareeinstellungen wurden verändert …"); the owner declined. The app received **no notification** in that run (no query-remove, no removal, no device events), so Windows chose the restart without asking the app to release the radio. This points away from the app as the blocker, but is not proof: only disabling the adapter with the app not running would settle it. The re-open path stays untested on hardware; the ROADMAP hazard stays. |

### Battery shows 70%, then 90%, after Bluetooth on (owner's observation)

Timeline of the tracked headset (log, 13:13:52–13:14:00):
1. 13:13:52.96: Windows marks the headset's **BLE** device node connected first. Its stored value is 70%. The hands-free node (90%) is present, but its device node is not connected yet, so it does not qualify. The rule (ADR 0018) shows **70%** live.
2. 13:13:53.11: the classic device node is connected too. Both nodes qualify and disagree (70 vs 90). The tie-break "lower value" keeps **70%** and logs the conflict warning.
3. 13:13:56.3: Windows reports the headset not connected (the flicker): the last stored 90% is shown as not live.
4. 13:13:59.9: reconnected over classic Bluetooth only: **90%** live.

Which value is right: the hands-free node's value changed during the day (20% → 100% → 90%), so it is live. The BLE node kept 70% all day while its link was down. In the second run, after its BLE link had been up for a few seconds, it changed to 90%. So the 70% was a stale value that Windows keeps until the BLE link reads a fresh one. **90% was right.**

This is normal Windows behaviour, and the app followed ADR 0018 as written. It hits both cases the ROADMAP hazard lists as unverified: a device whose BLE link is the connected one, and two disagreeing nodes on the connected device, where "lower value" chose the stale one. Change 04b did not cause it; it made it visible, because it polls at the moment the links come up, where the 30 s timer would usually miss the 3 s window. Risk for later changes: a stale low value could fire a reminder (change 07). The fix belongs in its own change (owner's decision pending).
## Code review (task 8.1), 2026-12-10

`/code-review high` reported 7 findings, all confirmed against the code. The owner approved fixing all of them, by class:
- **A. Radio lifecycle** (findings 1, 2, 3, 5):
  - On a removal request the subscription was cancelled at once, so a cancelled removal was never seen. Design D5 had the wrong sequence; it was corrected to Microsoft's documented one.
  - The first radio open ran on the UI thread, in parallel with the worker.
  - A slow open during `stop()` could leak a registration.
  - A second radio was not picked up after a removal.

  Fixed: all opens run on the worker, the store is checked under the lock, and every release is followed by an open attempt.
- **B. Callback lifetime** (finding 4): a failed `CM_Unregister_Notification` freed the callback. Now kept.
- **C. Hard-coded interval in a log text** (finding 6): it was the only one in `src/`. Removed.
- **D. Timing-sensitive tests** (finding 7): the poller burst and follow-up tests no longer depend on wall-clock margins. The sweep of `test_device_events.py` and `test_app.py` found no other upper-bound timing assertion.

Each fix has a test that reproduces it. After the fixes: 561 tests pass, `ruff check` and `ruff format --check` are clean, and `openspec validate --strict` passes. Commits, when the owner asks: one per class, naming the sweep.