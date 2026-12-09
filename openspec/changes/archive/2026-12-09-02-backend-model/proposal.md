# Proposal: 02-backend-model

## Why

Change 01 showed how to read battery and connected state through `cfgmgr32` (ADR 0017), but only as a diagnostic probe that prints raw signals. The device service (change 03) and every UI change after it need a small, stable backend contract they can rely on and fake in tests: one `Reading` per device with a verdict on "connected" and a battery value chosen by a rule, not by discovery order. The rule from ADR 0017 is still Proposed and has an open tie-break; it has to become code and be checked on more hardware before anything is built on it.

## What Changes

- New `backend/base.py`: the `Reading` dataclass (`mac`, `name`, `battery`, `connected`, `timestamp`, as in CLAUDE.md), a `Scan` result (`readings`, `bluetooth_off`, `timestamp`) and the `Backend` protocol (`read() -> Scan`). `Scan` is new: a list of readings alone cannot tell "Bluetooth is off" (S8) from "no devices" (S5). Decided by the owner on 2026-12-09.
- New cfgmgr `Backend` built on the existing `cfgmgr.py` node reader and MAC grouping. Per device:
  - `connected` is true when any node of the MAC has property `{83DA6326-…} 15` true (ADR 0017).
  - `battery` while connected: the value of a battery-bearing node that shares a parent token with a connected node. When two such nodes disagree, the lower value wins and a warning is logged. If no node qualifies, `battery` is `None` (S2). A value from a transport that is not connected is never reported as live.
  - `battery` while disconnected: the last value Windows stored (present node first). `connected=False` marks it as not live; change 03 uses it for "Last seen …: 90%" before any own history exists.
  - Bluetooth off: the node list is not empty and no Bluetooth node is present.
  - Every battery candidate (value, node, connected flag, parent token, presence) is logged at debug level, so the rule can be checked on more devices.
- New `backend/fake.py`: a scripted `Backend` for tests and UI work, no hardware and no Windows needed.
- The probe uses the same battery rule as the app, so probe output can be used to check what the app will show (modified spec below).
- New ADR 0018 records the `Scan` contract, the disconnected-value semantics and the tie-break. It adds to ADR 0002 and settles the Proposed section of ADR 0017 once the owner has run the validation. CLAUDE.md and ROADMAP.md are updated to match.
- `winrt_status.py` stays a probe-only cross-check. It does not become a runtime dependency (ADR 0017); the `spike` dependency group is unchanged.

Out of scope:
- polling, state S1–S8, staleness and persistence (change 03)
- the `{2BD67D8B-…} 11` "last connected" timestamp (not read by the backend; the owner can check it with the probe's `--dump`; decided by the owner on 2026-12-09)
- BLE-only connected detection (later `ble-backend` change)
- Windows 11 verification (no machine available)

## Capabilities

### New Capabilities
- `battery-backend`: The contract between the backend layer and the rest of the app (`Reading`, `Scan`, `Backend`), the real cfgmgr implementation (connected verdict, battery-node rule, Bluetooth-off detection, candidate logging) and the fake backend.

### Modified Capabilities
- `bluetooth-device-probe`: "Report battery level per device" changes its tie-break. Among nodes on a connected transport, the lower value is shown, the same rule the app uses. The probe still lists every other value.

## Impact

- Code: new `src/budbattery/backend/base.py`, `fake.py`, and a backend class in `cfgmgr.py` (or a small module beside it, see design). Small change to the battery ranking used by `probe.py`. No Qt, no new runtime dependencies (`dependencies = []` stays).
- Tests: new hardware-free tests for the rule, the `Scan` result, the fake, and one test that runs the real and fake backends through the same contract checks.
- Docs: new ADR 0018; ADR 0002 and ADR 0017 get status/consequence lines; CLAUDE.md "Architecture" and "Backend facts" sections; ROADMAP.md Status, Hazards and open question 3.
- Consumers: change 03 (`service.py`) codes against `Backend` / `Scan` / `Reading`.
- Hardware: the owner validates the rule on the owner's machine with a second device connected (manual task).
