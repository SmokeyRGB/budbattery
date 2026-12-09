# Design: 01-backend-spike

## Context

The repository has no code yet: only docs, ADRs, design mocks and `assets/LICENSES.md`. Tooling on the owner's machine: Windows 10 build 19045, Python 3.12.1, uv 0.10.12. Motivation and scope: see [proposal.md](proposal.md). Required behaviour: see [specs/bluetooth-device-probe/spec.md](specs/bluetooth-device-probe/spec.md).

Facts we rely on, and how sure we are:

| Fact | Source | Confidence |
|---|---|---|
| Battery lives in `{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2` | CLAUDE.md, the owner's PowerShell script | High (his script reads it) |
| MAC is part of the hands-free node's instance ID | CLAUDE.md, ADR 0003 | Medium: exact ID shapes not yet seen in this repo |
| `{83DA6326-97A6-4088-9453-A1923F573B29} 15` means "connected" | CLAUDE.md, ADR 0004 | Low: undocumented, unverified |
| WinRT `BluetoothDevice.ConnectionStatus` reflects the live connection | ADR 0004 | Medium: documented API, untested here |
| Windows keeps stale battery values after disconnect | CLAUDE.md | High (observed by the owner) |

## Goals / Non-Goals

**Goals:**
- Answer, with evidence from the owner's machine, which connected signal (if any) separates the connected device from stale previously connected ones, and whether a charging flag exists.
- Leave behind code change 02 can build on: `cfgmgr.py` as the real cfgmgr32 access layer, not a throwaway script.
- Put a minimal, correct `pyproject.toml` on main so change 00 can add PySide6.

**Non-Goals:**
- No combined "is connected" verdict in code. The probe shows raw signals; the verdict is a human judgement recorded in an ADR, and its code lives in 02.
- No stable public API for `cfgmgr.py` yet. 02 may rename or reshape functions.
- No Windows 11 verification (no Win11 machine available; recorded as a hazard).

## Decisions

### D1. Project skeleton: uv, src layout, `uv_build`, Python ≥ 3.12, zero runtime dependencies

`pyproject.toml` declares package `budbattery` under `src/`, `requires-python = ">=3.12"`, build backend `uv_build`, `.python-version` = `3.12`. Dev dependency group: `ruff`, `pytest`. Ruff: `target-version = "py312"`, line length 100, rule sets `E,F,I,UP,B`. Pytest: `testpaths = ["tests"]`. `uv.lock` is committed.

- Why src layout: tests import the installed package, so a missing `__init__` or packaging mistake shows up now rather than in change 11.
- Why `uv_build` over hatchling: native to uv, no extra build dependency. Hatchling is the fallback if `uv_build` cannot handle a later need (e.g. bundling QML in 00).
- Why 3.12: it is what the owner has; PySide6 supports it. Not pinning higher avoids forcing an install.
- No `[project.scripts]` entry: the probe is a developer tool, run as `uv run python -m budbattery.backend.probe`.

### D2. WinRT in an optional `spike` dependency group, imported lazily

`[dependency-groups] spike = ["winrt-runtime", "winrt-Windows.Devices.Bluetooth", "winrt-Windows.Devices.Enumeration", "winrt-Windows.Foundation"]`. `winrt_status.py` imports them inside a function; `ImportError` yields "unavailable: install with `uv sync --group spike`".

- Why a group, not a runtime dependency: 02 decides whether WinRT becomes a runtime dependency. Until then the app's dependency set stays empty.
- Alternative rejected: separate `scripts/` file for WinRT. It would duplicate MAC handling and not be reusable in 02, where the planned layout already has `backend/winrt_status.py`.
- Licences checked on 2026-12-08 via PyPI metadata (`license_expression`): `winrt-runtime` 4.2.1 and `winrt-Windows.Devices.Bluetooth`, `.Devices.Enumeration`, `.Foundation` 10.0.28000.2957 are all MIT. Sources: https://pypi.org/project/winrt-runtime/ and https://github.com/pywinrt/pywinrt (the `winrt-Windows.*` projection packages are on PyPI under their own names). They are dev-only and never shipped; the record avoids surprises if 02 promotes them.

### D3. Module split: pure functions and a thin ctypes layer in `cfgmgr.py`; probe CLI separate

- `cfgmgr.py` holds (a) pure functions: MAC extraction, grouping, `DEVPROPTYPE` decoding from raw bytes; (b) a thin ctypes layer: `CM_Get_Device_ID_List_SizeW`, `CM_Get_Device_ID_ListW`, `CM_Locate_DevNodeW`, `CM_Get_DevNode_Status`, `CM_Get_DevNode_PropertyW`, `CM_Get_DevNode_Property_Keys`. `cfgmgr32.dll` is loaded on first use, not at import, so tests import the module on any OS.
- `probe.py` holds argument parsing, rendering, redaction and the watch loop. It is the only place that knows about output text.
- Why not a separate `parsing.py`: one consumer, YAGNI. 02 can split if the `Backend` implementation needs it.
- Why `probe.py` stays in the package rather than `scripts/`: it is a lasting debugging tool (spec Purpose) and imports both backend modules.

### D4. Enumeration: filter by Bluetooth enumerators, include non-present nodes

For each enumerator `BTHENUM`, `BTHHFENUM`, `BTHLE`, `BTHLEDEVICE`: call the ID-list functions with the enumerator filter and **without** the present-only filter, so nodes of disconnected devices are included. Each ID is located with the phantom flag (to get a handle for non-present nodes) and again with the normal flag; success of the normal locate means "present". For present nodes, `CM_Get_DevNode_Status` adds status flags and problem code.

- Node presence becomes a third connected candidate at no extra cost. Whether it tracks the connection is exactly what the runbook tests.
- Assumption to verify on the first run: the enumerator filter returns non-present nodes. If it does not, fall back to the unfiltered list and filter by instance-ID prefix (task 2.4 handles both).
- Device name: `DEVPKEY_Device_FriendlyName`, falling back to `DEVPKEY_NAME`, then `DEVPKEY_Device_DeviceDesc`; the entry uses the name of the node that carries the battery value, else the first node with a name.

### D5. MAC extraction by known ID shapes, anything else goes to "ungrouped"

Patterns, tried in order: `DEV_<12 hex>` (device nodes), then a 12-hex token bounded by `&` or `_` before and `_` or `\` after (service, hands-free and BLE GATT nodes; BLE IDs end the MAC at a backslash). The match is normalised to upper-case `AA:BB:CC:DD:EE:FF`. The Bluetooth base UUID tail (`00805F9B34FB`) is excluded explicitly because it is also 12 hex digits. No guessing beyond these shapes: unmatched nodes go to "ungrouped" (spec), so a wrong assumption is visible instead of silently merging devices.

- Test fixtures start from synthetic IDs in the documented shapes. After the owner's first redacted run, the real shapes (redacted) replace or extend them (task 4.3).

### D6. Property reading and decoding

Two-call pattern (query size, then read) for `CM_Get_DevNode_PropertyW`. Missing value is a normal result ("none"), not an error. Decoded types: `BYTE`, `BOOLEAN` (`0xFF` true, `0x00` false), `UINT16/32/64`, `INT32`, `STRING`, `STRING_LIST`, `GUID`, `FILETIME` (as UTC ISO time). Anything else, and array types, print as `type=0x.... hex=...`. The dump (`--dump`) uses `CM_Get_DevNode_Property_Keys` to enumerate keys, so unknown keys are printed too (needed for the charging-flag search).

### D7. WinRT probe per MAC from cfgmgr, not a separate WinRT enumeration

For each MAC found via cfgmgr, `BluetoothDevice.from_bluetooth_address_async(int(mac_hex, 16))` and read `connection_status`. Run under `asyncio.run` with a 5 s timeout per device. Result per MAC: `connected`, `disconnected`, `not found`, or `error: <message>`.

- Why per MAC: gives a one-to-one comparison with the cfgmgr signals and avoids a second grouping logic.
- Alternative kept as a fallback: enumerate paired devices with `DeviceInformation.find_all_async(BluetoothDevice.get_device_selector_from_pairing_state(True))` and match by address, used only if address lookup returns `not found` for devices Windows clearly knows.
- Classic (BR/EDR) only. BLE devices are out of scope (roadmap "later: ble-backend"); if `BTHLE` nodes appear, they are listed with cfgmgr signals and WinRT reads "n/a (BLE)".

### D8. Redaction at the output layer, over the whole rendered text

`--redact` collects every MAC known in the run (grouped device MACs, MACs seen in any instance ID, any separated `AA:BB:..` / `AA-BB-..` MAC in the text) and maps each to a locally administered placeholder `02:00:00:00:00:NN` in order of first appearance. The placeholder keeps the notation of what it replaces (bare, colon, dash), so redacted instance IDs keep their real shape and can serve as test fixtures. Names map to `Device N`, longest name first.

- Why on the rendered text: dumps contain MACs inside arbitrary property values. First run on the owner's machine showed two cases structured redaction would have missed: a property value embedding the local adapter's MAC (not a listed device), and raw binary properties printed as `hex=` where the MAC bytes sit next to other hex digits, in forward and reversed byte order. The redactor therefore (a) replaces unknown separated MACs too and notes it on stderr with the placeholder only, never the real value, and (b) scans `hex=` blobs at byte offsets in both orders.
- Trade-off: a bare 12-hex MAC outside the known instance-ID shapes and outside `hex=` blobs cannot be told from other hex and is not replaced. Findings committed to the repo are reviewed by me and the owner before commit (task 6.1/6.2).

### D9. Output and console encoding

Plain text, one block per device, connected signals in a fixed order: `cfgmgr {83DA..} 15`, `present`, `winrt`. Percent as `84%`. `sys.stdout` is reconfigured to UTF-8 with `errors="replace"` so device names with non-ASCII characters cannot crash the probe on a cp1252/cp850 console. Watch mode prints `HH:MM:SS <mac> <field>: <old> -> <new>`, local time.

### D10. Pass/fail criteria for a connected signal, fixed before the run

Ground truth is the "Connected" label in Windows Settings → Bluetooth & other devices. A signal **passes** if, in every snapshot of the runbook, it reads connected exactly for the device(s) Settings shows as connected, and in watch mode it flips within one interval (10 s) on each of at least three connect and three disconnect transitions. Anything else is a **fail**, recorded with the observed values. If more than one signal passes, the ADR prefers cfgmgr-only signals (no extra dependency, same call path as battery); WinRT is chosen only if no cfgmgr signal passes.

### D11. Where results go

- `openspec/changes/01-backend-spike/findings.md`: redacted probe output excerpts, the pass/fail table per signal, Bluetooth-off and A2DP-only observations, charging-flag search result. Archived with the change, stays in the repo.
- New ADR `0017-connected-check-method.md` (Accepted once the owner confirms) records the chosen signal; ADR 0004's status line is changed to point to it. ADR 0008 gets a one-line consequence with the charging-flag result. ROADMAP.md (Status, Hazards, open question 3) and CLAUDE.md (backend section) are updated per the project rule for changed decisions.
- Real, unredacted output stays on the owner's machine and in chat only; it is never written into the repo.

## Risks / Trade-offs

Pre-mortem: "Change 02 is half built and the connected check turns out wrong. Why?"

- [Property 15 looked right only because we tested with one headset] → D10 requires three connect and three disconnect transitions and a snapshot with several known devices; findings state the sample (which devices, how many).
- [The battery value sits on a different node type for some devices] → the probe names the node the battery was read from; 02 reads it per node type, not by assumption.
- [Non-present nodes were never listed, so "stale devices" were invisible and the separation looked trivially perfect] → D4's verification step: the runbook checks that previously connected devices appear (spec scenario).
- [MAC not in the HF instance ID for some device, so two nodes of one device became two devices] → "ungrouped" section and fixtures from real (redacted) shapes.
- [WinRT call hangs in a plain console process (COM apartment, async)] → per-call timeout; result shows `error: timeout` rather than blocking.
- [Real MAC committed to the repo via findings] → D8 redaction plus stderr scan, and review before commit.
- [Behaviour differs on Windows 11] → cannot test; recorded in ROADMAP hazards; ADR 0017 states "verified on Windows 10 19045 only".
- [A2DP-only run shows no change within the observed time, which proves nothing] → findings record duration and whether the value changed; "no change in N min" is reported as inconclusive, not as "A2DP does not update".
- [Charging flag search misses a flag because earbuds disconnect in the case] → expected (ADR 0008); the dump is taken once while connected and once right after putting the buds in the case, and findings say "no flag observed", not "no flag exists".

## Migration Plan

None: first code in the repository. Rollback is reverting the change's commits. Change 00 starts its Qt spike after this change's `pyproject.toml` is on main.

## Open Questions

- Whether `probe.py` keeps its current output format after 02 (02 may switch it to print `Reading` objects). Does not affect this change.
- Whether `BTHLE` nodes appear on the owner's machine at all. The probe lists them if they do; BLE support remains a later change.
