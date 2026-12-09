# Design: 02-backend-model

## Context

Motivation and scope: [proposal.md](proposal.md). Required behaviour: [specs/battery-backend/spec.md](specs/battery-backend/spec.md) and the probe delta [specs/bluetooth-device-probe/spec.md](specs/bluetooth-device-probe/spec.md).

Current state (main after PR #3):
- `src/budbattery/backend/cfgmgr.py` (496 lines) has two parts:
  - pure: `extract_mac`, `decode_property`, `battery_percent`, `Node`, `Device`, `group_nodes`
  - ctypes: `read_nodes`, `dump_node_properties`; `cfgmgr32.dll` is loaded on first use
- `Device._battery_rank` already ranks candidates as connected transport → present → rest; the tie-break inside the first rank is discovery order.
- `probe.py` renders `Device` objects directly. `winrt_status.py` is probe-only.
- Tests (`tests/backend/`) build `Node` objects from synthetic instance IDs (`test_cfgmgr_parsing.py`, `test_probe.py`).
- `pyproject.toml`: `dependencies = []`; WinRT only in the `spike` group.

Evidence behind the rule: one machine, Windows 10 19045, one connected device whose qualifying set was one node (findings of change 01, "What the dump says about which node is stale").

## Goals / Non-Goals

**Goals:**
- A backend contract change 03 can code against and fake, and that does not change when a BLE or Linux backend arrives.
- One implementation of the battery-node rule, shared by the app and the probe, so the probe shows what the app will show.
- A validation run by the owner that moves the rule in ADR 0017 from Proposed to Accepted, or stops the change with evidence.

**Non-Goals:**
- No polling loop, threading or Qt. `read()` is a synchronous call; change 03 decides where it runs.
- No caching between scans. The backend is stateless; history, "last seen" times and staleness live in change 03.
- No rework of the probe beyond the shared ranking.

## Decisions

### D1. Module layout: `base.py` and `fake.py` new; the cfgmgr backend stays in `cfgmgr.py`

- `backend/base.py`: `Reading`, `Scan`, `Backend` (a `typing.Protocol` with `read() -> Scan`), `BackendError`. No Windows code, no imports from `cfgmgr`.
- `backend/cfgmgr.py`:
  - gains a `CfgmgrBackend` class
  - gains a pure `device_reading(device, timestamp) -> Reading`
  - the ranking in `Device` changes in place
- `backend/fake.py`: `FakeBackend`.
- Why not a new `model.py` or `rules.py`: the rule works on `Node`/`Device`, which live in `cfgmgr.py`, and the probe already imports them from there. A separate module would need these types or a copy of them. The planned layout in CLAUDE.md lists exactly `base.py cfgmgr.py winrt_status.py fake.py`. If `cfgmgr.py` grows past what reads well, the split point is pure part vs ctypes part, and that is its own refactoring change.
- Why `base.py` imports nothing from `cfgmgr`: change 03 and the fake depend only on the contract, and a later BLE backend implements it without touching cfgmgr.

### D2. The contract types

```python
@dataclass(frozen=True)
class Reading:
    mac: str            # "AA:BB:CC:DD:EE:FF", upper case
    name: str
    battery: int | None # 0..100; live only if connected
    connected: bool
    timestamp: datetime # tz-aware UTC, equal to the Scan's

@dataclass(frozen=True)
class Scan:
    readings: tuple[Reading, ...]
    bluetooth_off: bool
    timestamp: datetime

class Backend(Protocol):
    def read(self) -> Scan: ...   # raises BackendError when nothing can be read
```

- `Reading` keeps the five fields from CLAUDE.md and ADR 0002. Disconnected devices carry the last-known value; `connected` says whether it is live. The owner chose this over an extra field on 2026-12-09.
- `Scan` is the wrapper the owner chose on 2026-12-09: S8 and S5 need radio state and a reading list from the same moment. Two calls (`read()` and `bluetooth_off()`) could disagree within one poll.
- Frozen dataclasses with tuples: scans are values that change 03 compares between polls. Equality and hashing come for free.
- `__post_init__` checks the invariants: MAC format, battery `None` or 0..100, tz-aware timestamps, every reading's timestamp equal to the scan's. A broken fake script then fails at the line that builds it, not three layers later in the UI. The cost is a few comparisons per device per poll.
- `BackendError(Exception)` wraps the cause (`raise … from exc`). Change 03 catches one type, whatever the backend.
- Alternative rejected: `read() -> list[Reading]` plus a sentinel reading for "radio off". It is a fake device in a device list, and every consumer would have to filter it out.

### D3. Ranking and the live/last-known split in `Device`

The probe and the app share one ranking, the sort key on `Device.battery_nodes`:

| Rank | Nodes | Order within rank |
|---|---|---|
| 0 | qualifying (connected, or shares a parent token with a connected node) and present | battery value ascending (lower wins, owner's choice 2026-12-09), then discovery order |
| 1 | qualifying and not present | battery value ascending, then discovery order |
| 2 | present | discovery order |
| 3 | rest | discovery order |

Ranks 0 and 1 are the "qualifying" ranks. The present/not-present split was added after `/code-review high` (owner, 2026-12-09). A parent token identifies the local radio's enumeration instance, so a not-present leftover node of the same MAC on the current radio also qualifies. Its frozen value must not beat the present node that is receiving updates.

New `Device` properties, all pure:
- `connected`: any node connected.
- `live_battery`: the head's value if `connected` and the head is in a qualifying rank (0 or 1), else `None`. A connected device with no qualifying node gets `None`, never a rank-2 value (spec "Connected without a qualifying node").
- `last_known_battery`: the head of the ranking, used only when not connected.
- `battery_conflict`: true when rank 0 (present qualifying nodes) holds more than one distinct value. It drives the warning log. Not-present leftovers differ often and are only logged at debug level.

`device_reading()` picks `live_battery` or `last_known_battery` by `connected`. The name follows the spec. It comes from a named device-level node (`BTHENUM\Dev_…` or `BTHLE\Dev_…`, recognised by a `\Dev_` segment after the enumerator, case-insensitive), ordered by connected, then present, then `BTHENUM` before `BTHLE`, then discovery order. If there is none, the supplying node's name is used, then the first named node, then the MAC.

- Why (task 6.1 real scan, 2026-12-09): service nodes carry names such as "… Hands-Free AG", "… AVRCP-Transport" and "CDP Proximal Transport-Dienst", while every device had a device-level node with the plain name. The first rule (supplying node first) showed the service names. For the renamed device, the classic device node carries the name Windows Settings shows ("_ME …"; confirmed by the owner, 2026-12-09), and the BLE device node keeps the old one. That is why classic comes before BLE.

- The existing `Device.battery` / `battery_node` stay for the probe and now follow the new order. That changes the probe's output only when two rank-0 nodes disagree, which is the modified probe scenario. `battery_confirmed` is unchanged.
- Alternative rejected: a separate rule function next to the probe's ranking. Two rankings drift apart, and the probe could then no longer validate the app.

### D4. `CfgmgrBackend`: injected node source and clock

```python
class CfgmgrBackend:
    def __init__(self, read_nodes=cfgmgr.read_nodes, clock=lambda: datetime.now(UTC)): ...
    def read(self) -> Scan
```

- `read()` takes the clock time once, calls `read_nodes()`, groups the nodes, builds one `Reading` per device and sets `bluetooth_off = bool(nodes) and not any(n.present for n in nodes)`. Ungrouped nodes count for `bluetooth_off` (they are Bluetooth nodes) but produce no reading.
- Injecting `read_nodes` lets the same class run on synthetic `Node` lists in tests on any OS. This is what makes D6's contract tests possible. Injecting `clock` makes timestamps deterministic.
- `CfgmgrError`, and the `RuntimeError` raised off Windows, become `BackendError`. Per-node read failures are already contained in `Node.errors` (change 01). They are logged at debug level and the node counts as not carrying the property, as the spec requires.
- Readings are ordered by MAC, so scans compare equal regardless of discovery order. Discovery order matters only inside the ranking.

### D5. Logging

`logging.getLogger(__name__)` in `cfgmgr.py`. Per device, at DEBUG:
- one line per battery-bearing node: value, rank, connected flag, presence, parent token and instance ID
- one line with the chosen value and whether it is live

One WARNING per scan per device when `battery_conflict` is true. No handler is configured in the library; the app (change 03/04) configures logging.

- Real MACs and names reach the log. Logs are local files or stderr and never go into the repo. The probe's `--redact` stays the tool for sharing output.
- A warning on every poll while a conflict lasts is noisy. Deduplicating it needs state across scans, so it belongs in change 03 (non-goal: stateless backend).

### D6. `FakeBackend` and shared contract tests

- `FakeBackend(scans: Sequence[Scan])` returns them in order and repeats the last; an empty sequence raises `ValueError`. `FakeBackend.failing(exc)` is not added; a test that needs a failure uses a stub `read_nodes` that raises on `CfgmgrBackend`. YAGNI.
- `tests/backend/test_backend_contract.py` defines scenario pairs, each made of (a) synthetic nodes and (b) the expected `Scan`:
  1. connected device with a stale BLE node
  2. disconnected device
  3. radio off
  4. no nodes
  5. rank-0 conflict
- Each pair runs through `CfgmgrBackend(read_nodes=stub, clock=fixed)` and through `FakeBackend([expected])`, and both must return the same `Scan`. This is the ROADMAP "done when": the real and fake backends return the same `Reading`.
- Scenario nodes reuse the anonymised ID shapes from change 01 (`02:00:00:00:00:NN`), with hex-only parent tokens such as `8&AAAA0001`: `Node.parent_token` matches `\d+&[0-9a-f]+`, so the `8&PARENT1` placeholders in the change 01 findings do not parse as tokens.

### D7. Documentation

- New ADR `0018-backend-scan-contract.md`, added to ADR 0002 and replacing nothing in it, the same pattern as 0016 → 0005. It records:
  - the `Scan` wrapper
  - last-known values on disconnected readings
  - lower-value tie-break
  - `None` when connected without a qualifying node
  - status: Accepted for the contract; the rule part follows ADR 0017's status
- ADR 0017's "Battery value per device (Proposed)" becomes Accepted after validation, or stays Proposed with the failure recorded (task group 6). ADR 0002 gets a "See also 0018" line.
- CLAUDE.md "Architecture" gets `Scan` next to `Reading`. "Backend facts" gets the rule as decided, replacing "Proposed rule, to be validated in change 02".
- ROADMAP.md: Status, Hazards (BLE-connected case still unverified), open question 3.

## Risks / Trade-offs

Pre-mortem: "Change 05 is live, and the card shows a wrong battery level for the tracked device. Why?"

- [The lower-value tie-break pins a stale low value after charging: buds charged from 30% to 100%, one rank-0 node updates, a second rank-0 node stays at 30%] → Not observed: change 01's qualifying set was one node. Every conflict logs a warning with both values. The validation (task 6) includes a charge-and-reconnect run. If it happens, the fix is a new ADR, not a silent rule change.
- [The parent-token regex does not match on some device, so a connected device always gets `None` (S2 "No battery level yet")] → This fails safe: no wrong number is shown, and the debug log lists every candidate with `parent token: none`. A connected node with no token still qualifies itself (existing behaviour, `test_connected_node_without_parent_token_still_wins`).
- [The BLE transport is the connected one, and the flag sits on a BLE node whose token differs from the battery-bearing GATT node] → Unverified (ADR 0017). Result: `None` while connected, not a wrong value. Recorded as a hazard; the BLE-backend change owns it.
- [The connected property behaves differently on Windows 11] → Cannot test. Already a recorded hazard; WinRT remains the documented fallback, and switching to it would be its own change.
- [A USB Bluetooth dongle is unplugged, all nodes go not-present, and the app says "Bluetooth is off"] → The message is close enough ("Turn on Bluetooth"). Accepted and noted in ADR 0018.
- [A scan is too slow for a 30–60 s poll: 117 nodes, two locates and four property reads each] → The owner reports scan duration in the validation run. Over 1 s, a follow-up change trims reads, for example names only for battery-bearing nodes.
- [The repo leaks real MACs through new fixtures or validation notes] → Synthetic IDs only. Validation output is posted redacted (`--redact`), and `tests/test_repo_privacy.py` runs with every `uv run pytest` (there is no CI).

## Migration Plan

No data or users to migrate. The probe's battery headline changes only for devices with two disagreeing rank-0 nodes. Rollback is reverting the change's commits; change 03 has not started.

## Open Questions

- None that affect the specs or tasks. Whether `{2BD67D8B-…} 11` is a usable "last connected" time is left to a later change (owner, 2026-12-09).
