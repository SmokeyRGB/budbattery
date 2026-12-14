# Validation: 06b-battery-freshness

## Spike run (tasks 2.2 and 2.3), 2026-12-11

Machine: the owner's Windows 10 (build 19045), normal user rights. One headset ("Example Buds", synthetic name). Script: `spikes/battery_freshness/watch.py --winrt`, sampler every 250 ms. Two runs: 11:04–11:43 (steps 1–4) and 11:49–11:50 (step 6). The raw output stayed in local files outside the repo. Times are local; the step notes were typed by hand, so they mark order, not reaction time.

Labels used here:
- **HF**: the headset's hands-free node on the current classic token (**C1**)
- **BLE**: its BLE device node on the current BLE token (**L1**)
- **old nodes**: two not-present nodes on older tokens (90% and 60%), which never qualified

At the start, HF held 100%, BLE 90%, and only the classic link (C1) was up.

### Results per step

| Step | What happened | Battery values |
|---|---|---|
| 1. Idle 2 min, connected | No change. | HF 100% throughout |
| 2. Power off/on (3×) | Each connect: `[event]` and then C1 up 0.15–0.27 s after the event. The BLE link stayed down. | HF stayed 100% after each reconnect; no change and no WinRT update for 9 min after the last connect. At 11:19:44 HF dropped 100% → 90% during normal use. |
| 3. Earbuds in the case for 11 min, then out (out not noted; seen as the connect at 11:35:05) | C1 up at 11:35:05.75. | HF kept the pre-case **90% for 12.7 s** after link-up, then changed to 100% (11:35:18.46). This is the 06c case. |
| 4. Bluetooth off, then on (3×) | Every run looks the same. C1 and L1 come up together, about 40 s after "off". About 1.2–1.4 s later C1 goes down, and L1 goes down about 2.5 s after that. C1 comes back about 4.5 s after the first link-up. 175 device events per run. | **No value changed in any run.** While both links were up, HF (100%) and BLE (90%) disagreed for about 1.2–2.5 s per run. BLE's 90% is stale: it never changed all session while HF went 100 → 90 → 100. This reproduces 04b's case: "lower value" would show the stale 90%. |
| 5. Hands-free call | Not run (optional). | — |
| 6. Spike started with the headset connected for 10+ min | Only C1 up; L1 down. | HF 100%; BLE 90% does not qualify. Nothing disagreed at the first sample. |

### Findings

1. **Refresh delay after a connect:** one measurement only, **12.7 s** (step 3, from link-up to the first change). No other connect produced a change: either the headset reported the same 10%-step value, or it reported nothing. The data cannot tell these apart.
2. **The BLE value is not refreshed during Bluetooth on.** In all three runs the BLE link was up for only about 3.5 s, and its value stayed at a stale 90%. The disagreement window is short (about 1–2.5 s), but a poll in that window under ADR 0018 shows the stale lower value. The 04b check saw exactly that.
3. **No Windows timestamp moves with the battery value.** On both battery changes, the property diff showed only the battery property itself. Other properties changed only on connect, disconnect and presence (for example `{83DA6326-…} 15` and 102, `{2BD67D8B-…} 11`). The stateless option from design D2 is ruled out.
4. **WinRT can notify a battery change.** A `DeviceWatcher` over device nodes, with the battery key as an additional property, raised `Updated` for both changes 0.1–0.3 s before the 250 ms sampler saw them. There were no `Updated` events without a battery change (9 WinRT lines: the subscription, 6 `Added` at the start, 2 `Updated`). The spike printed the value as an object rather than a number (a display bug of the spike only).
5. **Sampling during Bluetooth on is coarse.** One sampler pass took up to about 1.2 s while many nodes changed, so link times in step 4 are accurate to about 1 s.
6. **Link flicker after Bluetooth on** (seen in 04b too): C1 goes down about 1.2 s after coming up and returns about 3 s later, in every run.

## Gate (task 3.1): approved by the owner on 2026-12-11

- **Settle time: 15 s.** The slowest observed refresh (12.7 s, step 3) plus 2 s, rounded up (design D2). It rests on one measurement; a headset that reports later than 15 s would still have its old value confirmed by waiting.
- **Follow-up schedule: 5 s and 17 s** after the last device-change report (the settle time plus 2 s).
- **WinRT: not used** (owner, 2026-12-11), although finding 4 meets the D2 escalation "a WinRT notification that reports battery changes within 1 s". It would show a refreshed value at once (12.7 s instead of the 17 s follow-up in step 3), and normal drops at once instead of up to 30 s later. It would not shorten S2 for unchanged values, and it would need four runtime packages. It can be its own change later.
- **Paper replay with these numbers:**
  - Step 2: S2 from the connect until the 17 s follow-up, then 100%.
  - Step 3: S2 until the 17 s follow-up, then 100%. The pre-case 90% is never shown. Before this change, it showed for up to 30 s.
  - Step 4: the classic link flickers and restarts the count, so S2 lasts about 20 s after Bluetooth on, then 100%. The stale BLE 90% is never confirmed: its link is down again after about 3.5 s.
  - Step 6: S2 for 15–17 s after the app starts, then 100%. This needs the follow-up schedule to run once at app start as well: without a device-change report there is no follow-up, and the value would wait for the 30 s tick. Claude found this while recording the gate and added it to the app-runtime spec in task 3.3 ("Follow-ups after start").
- Escalations not met: no refresh slower than 30 s, no Windows timestamp (finding 3). A node that never refreshed was not observed; step 2 cannot tell "same value" from "no report" (finding 1).
- Owner question at the gate: can Windows request a battery report instead of waiting for one? Answered in chat (no documented way for classic Bluetooth; BLE only with GATT over WinRT); no change to this change.

## Artifact revision (task 3.3), 2026-12-11

The gate changed the numbers, and recording it showed one gap, so the artifacts were revised before group 4:
- specs battery-backend and app-runtime: 15 s settle, follow-ups at 5 s and 17 s, all scenarios moved to these numbers
- app-runtime: new requirement "Follow-ups after start"
- design: Status and D5 (`FOLLOW_UPS_MS = (5_000, 17_000)`, schedule at start)
- tasks: header note and 6.1 test for the start schedule
- proposal: the new requirement

ADR 0024 is Accepted; ADR 0018, ADR 0022 and `adr/README.md` are updated (task 3.2). `openspec validate 06b-battery-freshness --strict` passes.

## Owner checks (tasks 7.1–7.3), 2026-12-13

The owner ran all three checks extensively on the Windows 10 machine with the tracked headset: Bluetooth off and on, earbuds in the case and out, disconnect and connect, and an app restart while connected.

- **Result:** the app never showed a stale value on a connect or reconnect. It showed the "no level yet" state, then the live value.
- **Not verified:** the app ran without `--debug` and no times were noted, so there are no log lines and no measured durations. Unchecked therefore: the `confirmed=` field per candidate, the absence of a conflict warning while values are unconfirmed, and that the value arrived by the 17 s follow-up rather than the 30 s tick. Unit and replay tests cover these (`tests/backend/test_freshness.py`, `tests/backend/test_cfgmgr_backend.py`, `tests/test_poller.py`).
- The owner marked the checks complete on 2026-12-13.

## Code review (task 8.1), 2026-12-13

`/code-review high` found 4 important and 3 minor defects. The owner approved fixing all 7, with a third follow-up at 22 s (2026-12-13). Specs, design, ADR 0024 and CLAUDE.md were revised to match.

| # | Finding | Fix |
|---|---|---|
| 1 | The connected flag goes up 0.15–0.27 s after the device-change report (step 2), so the immediate poll often sees the link down. The settle time then starts at the 5 s follow-up, and at 17 s only about 12 s have passed: the value waited for the 30 s tick. The gate's paper replay had assumed link-up at the report. | `FOLLOW_UPS_MS = (5_000, 17_000, 22_000)` (5 + 15 + 2). Replay test `test_replay_link_comes_up_after_the_immediate_poll`; a poller test pins the last offset at least the settle time plus 1 s after the first. |
| 2 | The start schedule counted from `start()`, before the first poll (delayed by the QML load and a cold first scan). | The schedule runs once from the end of the first poll; a report before then restarts it, and the first poll's end does not restart it again. |
| 3 | Qt's default coarse timer may fire up to 5% early. | The follow-up timer is a `PreciseTimer`. |
| 4 | One failed read of a connected flag counted as "link down" and restarted the settle time; with no device change, no follow-ups ran, so S2 could last about 60 s. | `Node.connected_unknown`; `NodeHistory.observe()` keeps the state of such a link. New spec requirement "A failed connected read keeps the link state". |
| 5 | A change seen during an earlier link still counted for "most recently changed", so a node that refreshed once and then froze could win. | Only changes since the node's current link-up count (`FreshnessView.change_since_link_up`). |
| 6 | Without a named device-level node, the name and the confirmed value could come from different nodes. | `Device.name_from(fresh)`, used by `device_reading`. |
| 7 | The view read the live history piece by piece, so overlapping polls could see mixed state. | `view()` copies the history under the lock. |

The fixing agent found an error in my spec scenario for finding 5: with no change since link-up on either node, the lower value wins, so the scenario now uses a hands-free value of 80% (expected 80; before the fix the old BLE change made 90 win). Out of scope and not changed: in the scan with the failed read, `Device.connected` can still be False, so that one reading may show the device as disconnected (behaviour before this change).

Checks after the fixes: `uv run pytest` 808 passed; `ruff check` and `ruff format --check` clean; `openspec validate 06b-battery-freshness --strict` valid.

## Second code review (task 8.1), 2026-12-13

A second `/code-review high` on the fixed code found 2 important and 3 minor defects. The owner approved fixing all 5 (2026-12-13).

| # | Finding | Fix |
|---|---|---|
| 1 | A failed read on any node kept a link up, even when the device node cleanly read "not connected"; a quick reconnect then confirmed the old value at once. | A failed read keeps a link only if no node of that link read its flag cleanly. |
| 2 | A disconnect and reconnect with no scan in between (for example during sleep) kept the old link-up time, so the old value counted as confirmed right after resume. | `MAX_SCAN_GAP_S = 90`: after more than 90 s of wall-clock time since the last successful scan, or a backwards clock jump, every link counts as just up (`NodeHistory.forget_links()`). New spec requirement "Links are confirmed again after a long gap". Not checked on hardware (sleep/resume was also skipped in 04b, check 7.6). |
| 3 | The probe note said "this value", but the probe may print a different node's value than the app would choose. | Reworded: "the app shows a connected value only once it is confirmed …; it may pick another node than this probe". |
| 4 | For a device without a named device-level node, the name could switch when the value became confirmed. | During the wait the name comes from the best qualifying node. |
| 5 | The poller accepted an unsorted or non-positive follow-up schedule. | `ValueError` in the constructor. |

Checks after the fixes: `uv run pytest` 820 passed; `ruff check` and `ruff format --check` clean; `openspec validate 06b-battery-freshness --strict` valid. The only changed existing assertion is the probe note text (finding 3).
