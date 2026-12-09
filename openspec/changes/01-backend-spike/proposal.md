# Proposal: 01-backend-spike

## Why

Every later change depends on two unproven facts: that we can read the headset battery level directly via `cfgmgr32` (ADR 0003), and that we can tell the one connected device apart from the many previously connected devices that keep a stale battery value (ADR 0004, method still "Proposed"). The connected candidate `{83DA6326-97A6-4088-9453-A1923F573B29} 15` is undocumented. If it fails we need to know now, before change 02 builds the `Reading` model on it. Change 00's Qt spike is also blocked until this change puts `pyproject.toml` on main (ADR 0015).

## What Changes

- Create the Python project: `pyproject.toml` (uv, ruff, pytest, src layout, package `budbattery`), `.python-version`. No runtime dependencies; WinRT packages only in an optional `spike` dependency group.
- Add `src/budbattery/backend/cfgmgr.py`: `ctypes` + `cfgmgr32.dll` access that lists every Bluetooth device node Windows knows (present or not), extracts the MAC, reads the battery property, the undocumented connected property, node presence/status, and can enumerate all properties of a node.
- Add `src/budbattery/backend/winrt_status.py`: a minimal probe of WinRT `BluetoothDevice.ConnectionStatus` per MAC, loaded only when the `spike` group is installed.
- Add a diagnostic CLI `python -m budbattery.backend.probe`: prints devices grouped by MAC with name, battery, and every connected signal side by side; `--dump` prints all properties of every node; `--redact` replaces MACs and names with synthetic placeholders; `--watch N` re-polls every N seconds and prints changes.
- Unit tests for the pure parts (MAC extraction, grouping, property decoding, redaction) with synthetic instance IDs only.
- A manual runbook for the owner: compare with the owner's PowerShell output; connect/disconnect transitions; Bluetooth radio off; A2DP-only (music, no call) session; one full property dump to look for a charging flag.
- Record the outcome: findings file in this change (redacted), a new ADR for the connected-check method, and updates to ROADMAP.md (open question 3, Status, Hazards), CLAUDE.md and ADR 0004/0008 status lines as the results require.

Out of scope: `Reading` dataclass, `Backend` protocol, `fake.py`, the final connected-check logic (all change 02); Qt and PySide6 (change 00 adds it); any handling of Bluetooth-off or stale states in code (03); a charging feature (separate change only if a flag is found).

## Capabilities

### New Capabilities

- `bluetooth-device-probe`: a Qt-free diagnostic command that enumerates known Bluetooth devices via `cfgmgr32`, groups them by MAC, and reports battery level and all connected-state signals, with property dump, redaction and watch modes.

### Modified Capabilities

None (no specs exist yet).

## Impact

- New files: `pyproject.toml`, `.python-version`, `uv.lock`, `src/budbattery/__init__.py`, `src/budbattery/backend/{__init__,cfgmgr,winrt_status,probe}.py`, `tests/backend/test_cfgmgr_parsing.py` (and probe/redaction tests), `openspec/changes/01-backend-spike/findings.md`, a new ADR.
- Dependencies: dev group `ruff`, `pytest`; optional `spike` group `winrt-runtime`, `winrt-Windows.Devices.Bluetooth`, `winrt-Windows.Devices.Enumeration`, `winrt-Windows.Foundation` (licences checked when added; they are dev-only and not shipped).
- Unblocks: change 00's Qt spike (pyproject on main) and change 02 (connected-check method chosen with evidence).
- Hardware: results can only be produced by the owner on the owner's Windows 10 machine.
