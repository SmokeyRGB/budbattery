# Proposal: 06b-battery-freshness

## Why

The app can show a stale battery value as live right after a connect. Two cases were found on the owner's headset on 2026-12-10:

- **Two nodes disagree (06b).** After Bluetooth was turned on, the headset's BLE node connected first and still held a stored 70%. Then the hands-free node (live 90%) qualified too. ADR 0018's tie-break ("lower value") kept the stale 70% (`openspec/changes/archive/2026-12-10-04b-event-based-updates/validation.md`, "Battery shows 70%, then 90%").
- **One node is not refreshed yet (was 06c).** Reconnected buds show as connected at once, but Windows keeps the value from before the disconnect until the headset sends a new report. No event signals that report, so it shows up only at the next 30 s tick, and until then the old value is shown as live (ADR 0018, ADR 0022).

Both cases put a wrong number in the tray icon. Change 07 would then fire reminders from it: a stale low value fires a reminder too early, and a stale high value misses one. 07 depends on this change.

The owner merged roadmap items 06b (`battery-node-freshness`) and 06c (`battery-refresh-after-connect`) into this change on 2026-12-11: both need the same evidence, which is when each node's value becomes fresh after a connect.

## What Changes

- **Spike first (on the owner's machine), then an approval gate.** A script under `spikes/battery_freshness/` (not shipped) logs, every 250 ms and on each device-change event, every battery node of the headset: its value, connected flag, presence and parent token. It also records which other node properties change along with the battery value. The owner runs it through connect, disconnect, earbuds in and out of the case (with a battery change while in the case), Bluetooth off and on, and an app start while connected. An optional WinRT check answers 06c's question: can Windows notify a change of the battery property? From that evidence the owner approves the rule's numbers at the gate. No app code is written before then.
- **The backend no longer reports an unconfirmed value as live** (owner, 2026-12-11: "no number until confirmed"). While connected, a node's value counts only once it is **confirmed**: it changed after the node's link came up, or the link has been up for the **settle time** set at the gate. Until a qualifying node is confirmed, the battery is `None`, so the app shows its existing S2 state ("No battery level yet") for those seconds, and no reminder can fire.
- **Disagreeing nodes are decided by freshness, not by value or transport** (owner, 2026-12-11). Among confirmed qualifying nodes, the one whose value the backend last saw change wins. ADR 0018's "lower value" stays only as the last resort, when no value has been seen changing (for example right after an app start). No fixed transport preference, as CLAUDE.md requires.
- **The backend remembers per-node history across scans.** Today each scan is computed on its own. The rule needs to know when each link came up and when each value last changed, so `CfgmgrBackend` keeps that memory, with an injectable clock. The `Backend` protocol, `Scan`, `Reading` and `FakeBackend` do not change.
- **Follow-up polls cover the settle time.** Today a device change triggers one follow-up poll after 5 s (ADR 0022). That becomes a short schedule of follow-up polls, ending just after the settle time, so a value is confirmed and shown without waiting for the 30 s tick. If the spike shows that Windows can notify a battery change without a new runtime dependency, the gate may choose that instead. A WinRT runtime dependency would need the owner's approval.
- **Docs.** New ADR 0024: it partly supersedes ADR 0018 (the battery rule while connected) and ADR 0022 (the single follow-up). CLAUDE.md (Backend facts), ROADMAP.md (06c merged into 06b, Status, Hazards) and `adr/README.md` are updated.

Out of scope:
- The value shown for a **disconnected** device. It is already not live, and the service keeps the last live value it saw (device-service spec).
- New wording for S2. The existing copy is kept; see design, Open Questions.
- Charging (ADR 0008), the time-left estimate and history (12–14).
- Windows 11 and BLE-only devices, which the owner cannot test (no hardware). They stay hazards.

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `battery-backend`:
  - "Live battery value while connected" now uses only confirmed values, and its tie-break is "most recently changed".
  - New requirement for when a value counts as confirmed, with memory across scans.
  - New requirements "A failed connected read keeps the link state" and "Links are confirmed again after a long gap" (code reviews, owner, 2026-12-13).
  - "Candidate logging" now also logs whether each candidate is confirmed and how long its link has been up.
- `app-runtime`:
  - "Poll on a device change" gets a schedule of follow-up polls instead of a single one.
  - "Bursts of changes collapse" restarts that schedule on each report.
  - New "Follow-ups after start": the schedule also runs once at app start (added at the gate, 2026-12-11).
- `bluetooth-device-probe`: "Report battery level per device" now states that the one-shot probe uses the single-scan part of the ranking. Confirmation needs scans over time, so the probe can show a value the app still holds back. Its existing scenarios still hold.

## Impact

- Changed: `src/budbattery/backend/cfgmgr.py` (ranking takes freshness into account; `CfgmgrBackend` keeps per-node memory). This may add a small pure module, decided in design D3.
- Changed: `src/budbattery/poller.py` (a follow-up schedule instead of `FOLLOW_UP_MS`).
- Changed: the probe (`backend/probe.py`) shows the same choice as the app.
- Tests: `tests/backend/`, `tests/test_poller.py`.
- New (not shipped): `spikes/battery_freshness/`.
- Unchanged: `service.py`, the UI, `Reading`, `Scan`, `FakeBackend`. S2 already exists end to end.
- Docs: `adr/0024-*.md`, `adr/0018-*.md` and `adr/0022-*.md` (status lines), `adr/README.md`, CLAUDE.md, ROADMAP.md.
- Hardware: the spike and the final checks need the owner's Windows 10 machine and the real headset.
