# Design: 06b-battery-freshness

## Status

- 2026-12-11: proposed. Owner decisions in the proposal round (2026-12-11):
  - While a connected device's value is not confirmed, show no number: the backend reports `None`, which is the existing S2.
  - Roadmap items 06b (`battery-node-freshness`) and 06c (`battery-refresh-after-connect`) are merged into this change, with one shared spike.
  - Nodes are chosen by freshness only, never by a fixed transport preference (CLAUDE.md).
- 2026-12-11: spike run and gate passed (tasks 2.2–3.1, evidence in `validation.md`). The owner approved a settle time of **15 s**, follow-ups at **5 s and 17 s**, and **no WinRT**, although WinRT met the D2 escalation for battery-change notifications. No Windows timestamp moves with the battery value, so D3's memory stays. Revised in task 3.3: D5 also runs the follow-up schedule once at app start (found while recording the gate: without it, an app start waits for the 30 s tick).
- 2026-12-13: the owner's checks (group 7) passed without log times. `/code-review high` found 4 important and 3 minor defects; the owner approved fixing all 7 and a third follow-up at **22 s** (2026-12-13). Changes: D3 (a failed connected read keeps the link; the view is a snapshot), D4 (only changes since the current link-up count; the name comes from the node that supplies the value), D5 (22 s, precise timer, schedule from the end of the first poll). Findings and fixes in `validation.md`.
- 2026-12-13: a second `/code-review high` found 2 important and 3 minor defects; the owner approved fixing all 5. Changes: D3 (a failed read keeps a link only if no node of it read the flag cleanly; a wall-clock gap over 90 s forgets every link-up), D4 (during the wait the name comes from the best qualifying node), D5 (the poller rejects an unsorted schedule).

## Context

See proposal.md (Why). Current state:
- `backend/cfgmgr.py` computes each scan on its own. `Device._battery_rank` ranks battery nodes 0–3 (qualifying and present, qualifying, present, other). `battery_nodes` sorts by rank, then by the lower value within ranks 0 and 1. `live_battery`, `battery_conflict` and `_log_device` all build on that order ([cfgmgr.py:213-290](../../../src/budbattery/backend/cfgmgr.py), [cfgmgr.py:631-657](../../../src/budbattery/backend/cfgmgr.py)). The probe (`backend/probe.py`) uses the same `Device`.
- `CfgmgrBackend(read_nodes=None, clock=None)` already takes injectable node and clock sources. Tests in `tests/backend/test_cfgmgr_backend.py`, `test_backend_contract.py` and `tests/test_logs.py` read a single scan and expect a value from it.
- `Poller` has one follow-up `QTimer` (`FOLLOW_UP_MS = 5_000`, ADR 0022), restarted by each `request_poll()` ([poller.py:32](../../../src/budbattery/poller.py)). Only one poll runs at a time.
- The service already handles a connected reading with `battery=None`: S2, no last-seen advance, no persisted value (device-service spec). The tray paints S2 as "no level", and change 07's rules will never fire on `None`. So the backend can hold a value back without any change above it.
- Evidence so far (04b `validation.md`): per-transport device nodes carry their own connected flag (the BLE node connected 0.15 s before the classic one). The stored BLE value changed from 70% to 90% "after its BLE link had been up for a few seconds". The hands-free value was not seen changing on reconnect at all (no battery change happened in the 04b spike).

## Goals / Non-Goals

**Goals:**
- No stale value is ever reported as live after a connect, in either measured case (disagreeing nodes, unrefreshed node).
- A value that is not confirmed by a change appears no later than the last follow-up poll after a connect, not at the 30 s tick.
- `Backend`, `Scan`, `Reading`, `FakeBackend`, the service and the UI stay unchanged.

**Non-Goals:**
- No change to the value of a **disconnected** device (static ranking, ADR 0018). It is already marked not live.
- No persisted node history: memory lasts one run. An app start treats every link as just up (the spec scenario "App start while the headset is connected").
- No new S2 wording (see Open Questions).
- No battery-change notification at runtime unless the gate approves one (D2).
- No support for Windows 11 or BLE-only devices beyond what the rule gives for free. Neither can be tested.

## Decisions

### D1. Spike: `spikes/battery_freshness/watch.py` (not shipped)

A console script with no Qt and no `src/` changes. It reuses the app's code rather than copying it:
- **Sampler:** `budbattery.backend.cfgmgr.read_nodes()` every 250 ms. For every node of a MAC that has a battery value or is a device-level node, it prints a timestamped line when the value, connected flag, presence or parent token changes. It also prints the device's per-token **link state** (up or down, from the connected flags), so link-up times can be read straight off the output.
- **Events:** `budbattery.backend.device_events.CfgmgrDeviceEvents` prints an `[event]` line on each report. This shows where the app's immediate and follow-up polls would fall.
- **Property diff:** on each battery or connected change of a node, it re-reads that node's properties with `dump_node_properties()` and prints every property whose value changed since the last dump of that node. This looks for a Windows timestamp that moves with a battery report. Such a timestamp could replace the settle time (D2).
- **`--winrt` (06c's question):** a WinRT `DeviceWatcher` over device nodes (`DeviceInformationKind.Device`), with the battery key `{104EA319-…} 2` as an additional property. It prints each `Updated` event that carries it, so the gate learns whether Windows can notify a battery change, and how fast. It imports lazily from the `spike` dependency group (as in 04b).
- **Notes:** the owner types a note and presses Enter before each step. The script echoes it as a timestamped `--- note ---` line. Ctrl+C unsubscribes and exits cleanly.

The owner runs these steps:
1. Headset connected and idle for 2 minutes (baseline: do values move without a connect?).
2. Disconnect by power-off, then connect (3 times).
3. Earbuds into the case for at least 15 minutes, so the real level rises, then out. This is the 06c case: the stored value is from before the disconnect, so the time to the first fresh value can be measured.
4. Bluetooth off, then on, in Settings (3 times). This is the 06b case: does the BLE node come up first with a stale value, and when does it change?
5. Optional, if the headset supports it: a short hands-free call (does the value refresh on its own?).
6. Start the spike while the headset has been connected for over 10 minutes. Do nodes disagree at the first sample?

The output holds real MACs and names. It stays in chat and in a local scratch file, never in the repo. `validation.md` records per step and node, with synthetic IDs:
- link-up time
- the value at link-up, and whether it equals the value before the disconnect
- the time from link-up to the first change
- how long qualifying nodes disagreed
- any property that moved with the battery value
- the WinRT result

Alternative: decide the rule from the 04b log alone. Rejected: that log has one Bluetooth-on sequence and no battery change on reconnect, so the refresh delay, which sets the settle time, is unknown.

### D2. The gate: settle time, follow-ups, and what would change the design

From `validation.md`, Claude proposes these values and the owner approves them:
- **Settle time:** the slowest observed time from link-up to the first change, over every node that changed in steps 2–4, plus 2 s. It is rounded up to whole seconds and is at least 5 s.
- **Follow-up schedule:** keep 5 s (ADR 0022), and add one more poll at settle time + 2 s. Add more steps only if the spike shows refreshes clustering between them.
- **Rule check:** replay the steps 2–4 timelines (synthetic IDs) through the rule on paper. No step may yield a stale value, and no step may show S2 longer than the settle time plus one follow-up.

Escalate to the owner instead of choosing when any of these hold:
- **A refresh slower than 30 s.** S2 would show that long after every connect. The options are a longer settle time, or accepting the stale-value risk for that case.
- **A node that never refreshed.** If in step 3 the stored value stayed at its pre-case level for minutes although the real level changed, the settle time confirms a stale value. Then the rule cannot fix 06c by waiting, and the gate decides what to show.
- **A usable Windows timestamp in the property diff.** That would allow a stateless rule (value newer than link-up). D3 and D4 would be revised with `/opsx:update` before group 4.
- **A WinRT notification that reports battery changes within 1 s.** Polling on it needs WinRT as a runtime dependency. CLAUDE.md calls WinRT "not a runtime requirement", so this is the owner's choice, with a new ADR line. The default is follow-up polls (no new dependency).

The gate's result goes into ADR 0024. If it changes a number in the specs, the spec scenarios are revised (tasks 3.3).

### D3. Where the memory lives: a pure `NodeHistory` in `backend/freshness.py`

The backend is the only layer that sees nodes, so it keeps the memory. `CfgmgrBackend` owns one `NodeHistory` and calls `history.observe(devices, now)` once per scan, before computing readings. The history holds:
- per `(MAC, parent token)`: the monotonic time the link was first seen up in the current connection. It is cleared when a scan sees that link down. A scan that could not read the connected flag of a node on that link (a failed property read or a node that could not be located) leaves the link as it was: one failed read must not restart the settle time (review, 2026-12-13). This holds only if no node of that link read its flag cleanly: a clean "not connected" on the device node takes the link down even when a sibling node failed (second review).
- **Long gaps:** `CfgmgrBackend` remembers the wall-clock time of the last successful scan. If more than `MAX_SCAN_GAP_S = 90` s passed (above any poll interval of 30–60 s), or the clock went backwards, it calls `NodeHistory.forget_links()`: a link may have dropped and come back unseen, for example during sleep. The wall clock is used for this because it is not known whether the monotonic clock advances during sleep on Windows. The cost is S2 for up to 22 s after resume (second review, owner, 2026-12-13).
- per node instance ID: the last value seen, and the monotonic time of the last observed change. A change counts only if the node was seen with a different value in an earlier scan. The first sighting is no change.
- entries for instance IDs missing from a scan are dropped, so memory is bounded by the nodes Windows knows.

`view(now, settle_s)` returns a snapshot (`FreshnessView`), copied under the lock, that answers `confirmed`, `link_up_since` and `change_since_link_up`. The lock and the snapshot keep one scan's ranking consistent if polls ever overlap; today they run one at a time.

Why a new module: the history is pure state with its own unit tests, and `cfgmgr.py` (657 lines) already mixes pure rules with the ctypes layer. Keeping it apart also lets the probe use `Device` without history (single scan).

**Clock:** durations use an injectable monotonic clock (`time.monotonic` by default), not the scan timestamp. A wall-clock jump, such as an NTP correction, must not hold S2 for an hour or confirm a value early. The scan timestamp stays as it is for `Reading`.

**`settle_s` constructor argument:** defaults to the gate's value. Tests of the single-scan rule pass `settle_s=0`: every link is then confirmed at once, and the existing single-scan tests and contract tests keep their meaning unchanged.

Alternatives:
- **Memory in the service.** Rejected: `Reading` carries no nodes, and passing them up would break the layering (ADR 0002).
- **A `confirmed` flag on `Reading`, decided above.** Rejected: confirmation needs the same per-node history, so the flag would only move the problem. The owner also chose "no number", which `None` already expresses.
- **A fixed transport preference** (hands-free before BLE). Rejected by the owner (2026-12-11) and by CLAUDE.md.

### D4. Ranking with freshness

`Device` gains a ranking that takes an optional history. Without one (the probe), it behaves exactly as today.

With a history, the live value of a connected device is chosen like this:
1. Candidates are qualifying nodes (ADR 0018 parent-token rule, unchanged) with a battery value that `confirmed()` accepts.
2. Present before not-present.
3. A node with a change observed since its current link came up before one without. A change from an earlier link does not count: the node may have frozen since (review, 2026-12-13).
4. The later change first.
5. The lower value.
6. Discovery order.

If no candidate remains, the battery is `None`. When no device-level node has a name, the name comes from the node that supplies this value (`Device.name_from(fresh)`), so name and value never come from different nodes. While no node is confirmed, the name comes from the best qualifying node (`live_nodes(None)`), so it does not switch when the value gets confirmed. The conflict warning compares only present, confirmed, qualifying nodes, and keeps its message format, so app-runtime's de-duplication ("Conflict warning once per distinct conflict") still works.

`_log_device` adds `confirmed=` and `link_up_s=` to each candidate line (spec "Candidate logging"). The probe keeps its single-scan output and gains a line saying that the app may hold an unconfirmed value back. Its `--watch` mode stays single-scan per tick: it is a diagnostic tool, and the spike covers timelines.

Alternative: keep "lower value" as the main tie-break and only add the settle time. Rejected: after a cold start or a long-lived stale BLE node, "lower" picks the frozen value as soon as both are confirmed. Recency is the only signal that tells a live node from a frozen one.

### D5. Poller: a follow-up schedule

`FOLLOW_UP_MS = 5_000` becomes `FOLLOW_UPS_MS = (5_000, 17_000, 22_000)`: offsets from the last report (gate, owner, 2026-12-11: 5 and 17; owner, 2026-12-13: 22 added). The connected flag goes up 0.15–0.27 s after the report (spike step 2), so the immediate poll often sees the link down and the backend first sees it at the 5 s poll; its value is then confirmed by waiting at 5 + 15 = 20 s, so the last offset is 22 s. The constructor argument `follow_up_ms` becomes `follow_ups_ms`.
- One single-shot `QTimer` walks the schedule. `request_poll()` resets it to the first offset.
- Each timeout starts a poll (or queues one, as today) and arms the next offset minus the current one.
- `stop()` stops the timer, as today.
- The timer is a `PreciseTimer`: Qt's default coarse timer may fire up to 5% early, which eats into the 2 s margin.
- The schedule runs once from the end of the first poll (spec "Follow-ups after start"), not from `start()`: the first scan can be delayed by the popup's QML load and a cold cfgmgr read, and the backend counts a link already up at its first scan as just up. A report before the first poll ends restarts the schedule itself, and the end of the first poll then does not restart it again.

Coalescing and the running-poll queue are unchanged (D4 of 04b).

Alternative: the backend reports when its next confirmation is due, and the poller schedules exactly then. Rejected: that couples the backend to the poller and to Qt timing. A fixed schedule derived from the evidence is simpler, and the 30 s tick stays the safety net.

### D6. Tests

- `tests/backend/test_freshness.py` (new):
  - link up and down per token
  - change detection, with the first sighting not counted as a change
  - pruning
  - every scenario of "Confirmed battery value after a link comes up" and "Most recently changed value wins a disagreement", with a fake monotonic clock
- **Replay test:** the 04b Bluetooth-on timeline and the spike's step 2–4 timelines, as synthetic node sequences with timestamps, through `CfgmgrBackend`. Asserts no stale value is reported and the S2 duration is bounded.
- **Existing tests:** single-scan tests construct `CfgmgrBackend(..., settle_s=0)`. The modified scenarios of "Live battery value while connected" get tests over several scans.
- `tests/test_poller.py`: the schedule runs in order, a report restarts it, `stop()` cancels it, and a follow-up during a running poll is queued.
- `tests/backend/test_probe.py`: the probe's existing scenarios unchanged, plus "Unconfirmed value is still shown".

### D7. Documentation

- **ADR 0024 "Battery value freshness after a connect":** the context and evidence, the rule (D3, D4), the gate's numbers and the follow-up schedule.
  - It partly supersedes ADR 0018 (the "Battery while connected" tie-break) and ADR 0022 (the single 5 s follow-up). Their Status lines get "Partially superseded by 0024".
  - `adr/README.md` is updated.
- **CLAUDE.md, "Backend facts and decisions":** the battery rule bullet gains confirmation and recency; the layout gains `backend/freshness.py`.
- **ROADMAP.md:**
  - Status
  - 06c merged into 06b (row removed, scope moved, 07's dependency kept)
  - Hazards: the two unverified cases ("BLE link is the connected one", "two disagreeing nodes") are updated with the spike's evidence
- **design/README.md:** no change (no visual change).

## Pre-mortem

Imagined failures, and what covers them:
- **The settle time is shorter than a real BLE refresh.** Both nodes become confirmed while the BLE value is still stale. Without an observed change on either, "lower" picks the stale value. Covered:
  - the gate sizes the settle time on the slowest measured refresh, plus a margin
  - once the app has seen the live node change in this run, recency picks it
  - the replay test pins the measured timelines

  Residual: an app start right after Bluetooth on, with a BLE refresh slower than measured.
- **The hands-free node does not refresh on reconnect at all (06c).** Waiting cannot fix a value Windows never updates. The gate escalates this (D2); the spike's step 3 is the test for it.
- **S2 after every connect annoys the owner.** It lasts at most the settle time plus one follow-up interval, and only when the value does not change sooner. The owner checks this in group 7; the copy question is open.
- **The link-up is first seen late** (the flag lags the event by up to 0.4 s, or the immediate poll misses it). The settle time then ends after the last follow-up, and the value shows at the 30 s tick. Covered by the queued poll (04b) and the 2 s margin. If the first sighting is at the 5 s follow-up, the margin is not enough. The code review (2026-12-13) showed this is the usual case (the flag lags the event by 0.15–0.27 s); fixed by the 22 s follow-up.
- **The S1 → S6 → S1 flicker after Bluetooth on** (04b 7.3) restarts the settle time, because a reconnect starts over. This prolongs S2 by about 3 s in that case. Accepted: it is rare, and it is the safe direction.
- **Memory grows or leaks between devices.** Entries are keyed by instance ID and pruned per scan. Tokens are compared only within one MAC (ADR 0018).
- **A wall-clock jump confirms early or holds S2.** Covered by the monotonic clock (D3).
- **Tests silently change meaning.** Existing single-scan tests pass `settle_s=0`, which keeps the old single-scan semantics. New multi-scan tests cover the rule.
- **Real MACs leak through spike output.** Output stays in chat and a scratch file. `validation.md` uses synthetic IDs, and `tests/test_repo_privacy.py` runs in every task group.

## Risks / Trade-offs (hazards)

- [Measured on one headset, Windows 10] → The settle time may not fit other devices. The rule itself uses no device-specific constant except the settle time. Windows 11 and BLE-only devices stay listed as hazards.
- [S2 is shown briefly after each connect without a value change] → This is the owner's choice ("no number until confirmed"). The duration is bounded by the gate.
- [Recency depends on the app having seen a change] → After an app start, the last resort is "lower value" (spec scenario "Memory lasts for one run"). Persisting history was rejected (YAGNI) unless the owner's checks show the case in practice.
- [Extra follow-up polls] → One more scan per connect burst, which is cheap (ADR 0022's owner note on poll cost).

## Migration Plan

No data migration: the memory is in-process only. Rollback is reverting the commits. The config file and `Reading` are untouched.

## Open Questions

- **S2 wording during confirmation.** The S2 body says "Some devices only do this while hands-free calling is active" (ADR 0016), which is misleading for a few seconds after a connect. The owner may want a short "Checking battery…" variant. That would be its own change (wording in ADR 0016 and `ui/text.py`). It does not affect this change's specs.
