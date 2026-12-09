# Tasks: 02-backend-model

Legend: **[MANUAL – owner]** needs the owner's hands on the hardware: connecting devices, toggling Bluetooth, comparing with Windows Settings. Read-only probe or backend runs on this machine may be done by Claude when the owner agrees. Real output stays in chat and never goes into the repo. All IDs, MACs and names in code, tests and docs are synthetic (`02:00:00:00:00:NN`, hex parent tokens such as `8&AAAA0001`, "Example Buds").

Every group ends with `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` passing.

## 1. Branch

- [x] 1.1 Create branch `feat/02-backend-model` from an up-to-date main (PR #3 merged); verify with `git branch --show-current` and that `openspec/changes/archive/2026-12-09-01-backend-spike/` exists on the branch.

## 2. Contract types (`backend/base.py`)

- [x] 2.1 Add `Reading`, `Scan`, `Backend` (Protocol) and `BackendError` per design D2, with `__post_init__` checks for the MAC format, battery `None` or 0..100, tz-aware timestamps, and reading timestamps equal to the scan's. No import from `cfgmgr`. Verify with `tests/backend/test_base.py`:
  - valid objects build
  - each invariant violation raises `ValueError`
  - two scans built from equal data compare equal
  - `base.py` has no `cfgmgr` import (checked by a test that reads the module's imports)

## 3. Shared ranking and reading construction (`backend/cfgmgr.py`, pure part)

- [x] 3.1 Change the `Device` sort key per D3: within rank 0, lower battery first, then discovery order; ranks 1 and 2 unchanged. Verify:
  - a new test: two rank-0 nodes with 90 and 80 → `battery_node` is the 80 node
  - existing `test_cfgmgr_parsing.py` and `test_probe.py` pass unchanged
- [x] 3.2 Add `Device.connected`, `live_battery`, `last_known_battery` and `battery_conflict` per D3. Verify with unit tests on synthetic nodes, one per spec scenario:
  - "Stale value on an unconnected transport is ignored" (90 vs BLE 70)
  - "Two qualifying nodes disagree"
  - "Connected without a qualifying node" (`None`)
  - "Stale value is kept"
  - "Present node preferred"
  - "No value anywhere"
  - "Zero is a value"
  - "Out-of-range value"
- [x] 3.3 Add `device_reading(device, timestamp) -> Reading` with the name rule from the spec (supplying node → named rank-0 node → first named node → MAC). Verify with tests for "Renamed device shows its current name" ("Example Buds" vs "Old Buds") and "No name at all".
- [x] 3.4 Update the probe test for the modified probe scenario "Two nodes on the connected transport disagree". Verify `battery: 80%` is printed and `90%` appears as `battery also on:`.
- [x] 3.5 Replace the name rule from 3.3 with the device-level-node rule from the revised spec "Device name" (design D3; found by the task 6.1 real scan). Verify:
  - tests for "Service node names are not used", "Renamed device shows its current name", "Classic name before BLE name", "No device-level name" and "No name at all"
  - the contract scenarios use realistic names (device node "Example Buds", hands-free node "Example Buds Hands-Free AG")
  - the full suite passes

## 4. Real backend (`CfgmgrBackend` in `backend/cfgmgr.py`)

- [x] 4.1 Implement `CfgmgrBackend(read_nodes=..., clock=...)` per D4: one clock read per scan, readings sorted by MAC, ungrouped nodes produce no reading, `bluetooth_off = bool(nodes) and not any(n.present for n in nodes)`, and `CfgmgrError`/`RuntimeError` from the node source wrapped in `BackendError`. Verify with tests using a stub node source and a fixed clock:
  - "Radio off" (still one reading per MAC, with last-known values)
  - "No devices known"
  - "Node without MAC"
  - "Disconnected devices are included"
  - "Readings share the scan time"
  - "Enumeration fails"
  - "One node unreadable" (a node with `errors` and no battery value)
  - the module still imports on a non-Windows platform simulation, i.e. `cfgmgr32` is not loaded at import
- [x] 4.2 Add logging per D5 (`logging.getLogger(__name__)`): debug lines per candidate (value, rank, connected flag, presence, parent token, instance ID) and the chosen value, and one warning per device with `battery_conflict`. Verify with `caplog` tests for "Candidates are logged" and the conflict warning.

## 5. Fake backend and contract tests

- [x] 5.1 Add `backend/fake.py` with `FakeBackend(scans)` per D6: scans returned in order, the last one repeated, an empty sequence raises `ValueError`. Verify with a test for the "Scripted sequence" scenario (80% connected → Bluetooth off → Bluetooth off again).
- [x] 5.2 Add `tests/backend/test_backend_contract.py` with the five scenario pairs from D6. Each pair runs through `CfgmgrBackend` (stub nodes, fixed clock) and `FakeBackend`, and both must return the same expected `Scan`. Verify:
  - `uv run pytest tests/backend/test_backend_contract.py` passes
  - the test file contains only `02:00:00:00:00:NN` MACs
  - `tests/test_repo_privacy.py` passes

## 6. Validation on the owner's machine

- [x] 6.1 With the owner's OK, run one real scan on this machine with debug logging (`uv run python -c "import logging, time; logging.basicConfig(level=logging.DEBUG); from budbattery.backend.cfgmgr import CfgmgrBackend; t=time.perf_counter(); s=CfgmgrBackend().read(); print(time.perf_counter()-t, s.bluetooth_off, len(s.readings))"`). Verify:
  - it returns without an exception
  - it prints the scan duration
  - real output stays in chat only
- [x] 6.2 **[MANUAL – owner]** With the usual headset connected, run `uv run python -m budbattery.backend.probe --redact` and note the battery and connection state Windows Settings shows. Verify the probe's `battery:` value for the connected device equals Settings. Claude records the result in `openspec/changes/02-backend-model/validation.md` (redacted).
- [x] 6.3 **[MANUAL – owner]** Repeat 6.2 with a second device that reports battery (Device 1 from change 01), connected while the headset is off. Verify the same match, or record the mismatch with redacted candidates.
- [x] 6.4 **[MANUAL – owner]** Disconnect the headset, run the probe again, then turn the radio off and run task 6.1's command again. Verify:
  - after the disconnect, the device reads not connected and keeps a value
  - with the radio off, `bluetooth_off` is `True`
  - Claude records both in `validation.md`
- [x] 6.5 **[MANUAL – owner]** Charge-and-reconnect check for the tie-break risk: charge the buds in the case for a while, take them out and run `probe --redact --watch 10` until the value settles. Verify whether more than one rank-0 node appears and whether the shown value follows the charge. Claude records the result.
- [x] 6.6 Decide with the owner from `validation.md`:
  - If every check passes, the rule is validated.
  - If any check fails, stop, record the evidence, and propose a rule change as a new ADR before continuing.
  - Verify the owner's decision is written at the top of `validation.md` with the date.

## 7. Decision records and project docs

- [x] 7.1 Write `adr/0018-backend-scan-contract.md` per D7 (contract, last-known value semantics, tie-break, `None` without a qualifying node, the dongle-unplugged note) and add it to `adr/README.md`. Add a "See also 0018" line to ADR 0002. Move ADR 0017's battery section to Accepted, or leave it Proposed with the 6.6 outcome. Verify the links resolve and the ADR statuses match the 6.6 decision.
- [x] 7.2 Update CLAUDE.md: `Scan` next to `Reading` in "Architecture", and the rule as decided in "Backend facts", replacing "Proposed rule, to be validated in change 02". Update ROADMAP.md: Status line for 02, Hazards (BLE-connected case and Windows 11 still unverified), open question 3. Verify by grepping for "to be validated in change 02": no hits remain outside archived changes.
- [x] 7.4 Apply the `/code-review high` fixes approved by the owner on 2026-12-09:
  - Ranks 0 and 1 split into present and not-present qualifying nodes (spec "Live battery value while connected", design D3).
  - The name rule moves into `Device.name`, so the probe headline and the app's `Reading.name` agree.
  - Any timezone-aware timestamp is accepted and normalised to UTC.
  - ADR 0018 limitation and ADR index text fixed; the missing-enumerator finding becomes a ROADMAP item.
  - Verify: new tests for "Frozen value on a not-present qualifying node" and "Only a not-present node qualifies"; a test that a Europe/London summer timestamp is accepted and stored as UTC; a probe test that the headline shows the device-node name; the full suite passes.
- [x] 7.5 Apply the second `/code-review high` nits approved by the owner on 2026-12-09:
  - Off-Windows raises an `OSError` subclass, and `read()` catches only `OSError`.
  - The contract test checks the contract rules on both backends' results.
  - `Scan` rejects duplicate MACs.
  - The "chosen" log line shows `connected=` and `live=` separately.
  - One `Device.reported_battery` replaces the two copies of the live/last-known choice.
  - ADR 0002 is marked partially superseded by 0018.
  - Verify: new or updated tests for each code item; the full suite passes.
- [x] 7.3 Final check: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .` and `openspec validate 02-backend-model --strict` all pass. Run `/code-review high` on the branch diff. Verify there are no open findings, or each finding is fixed with its defect class swept and named in the commit message.

## Workflow follow-up

- Commit only when the owner asks. Push and PR only after the owner's explicit yes. The owner merges.
- Archive with `/opsx:archive` on the branch before merge (as in change 01, commit `c6c13ee`), and update ROADMAP.md Status. Done on 2026-12-09.
