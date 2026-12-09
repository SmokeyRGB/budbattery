# Tasks: 01-backend-spike

Legend: **[MANUAL – owner]** needs the owner's hands on the hardware (connecting, disconnecting, toggling Bluetooth, comparing with the owner's PowerShell script). Read-only probe runs on tthe owner's machine may be done by Claude when the owner agrees; real output stays in chat and is never written to the repo. All IDs, MACs and names in code, tests and docs are synthetic.

## 1. Project skeleton

- [x] 1.1 Create branch `feat/01-backend-spike` from main; verify with `git branch --show-current`.
- [x] 1.2 Add `pyproject.toml` (D1: package `budbattery`, src layout, `uv_build`, `requires-python = ">=3.12"`, dev group `ruff` + `pytest`, ruff and pytest config), `.python-version` (`3.12`), `src/budbattery/__init__.py`, `src/budbattery/backend/__init__.py`, `tests/__init__.py`; verify `uv sync` succeeds, `uv run python -c "import budbattery.backend"` exits 0, `uv run ruff check .` and `uv run ruff format --check .` pass, and `uv.lock` exists.
- [x] 1.3 Look up the licence of each package in the `spike` group (D2) on PyPI/GitHub and add the group to `pyproject.toml`; verify `uv sync --group spike` succeeds and the licences (expected MIT, unverified) are written into design.md D2 with source URLs. If any licence is not on the accepted list, stop and ask the owner.

## 2. cfgmgr32 access layer (`backend/cfgmgr.py`)

- [x] 2.1 Implement MAC extraction per D5 (`DEV_<hex>`, `&<hex>_` and `_<hex>\` shapes, base-UUID tail excluded, normalised `AA:BB:CC:DD:EE:FF`, `None` when unmatched); verify with `tests/backend/test_cfgmgr_parsing.py` covering device node, service node, hands-free node, base-UUID-only ID and an ID without MAC, all synthetic.
- [x] 2.2 Implement grouping of nodes by MAC with an "ungrouped" bucket and name selection per D4; verify with unit tests: three nodes of one MAC → one entry; a node without MAC → ungrouped; name taken from the battery node, else the first named node.
- [x] 2.3 Implement `DEVPROPTYPE` decoding from raw bytes per D6 (BYTE, BOOLEAN, UINT16/32/64, INT32, STRING, STRING_LIST, GUID, FILETIME, fallback hex with type code); verify with unit tests for every listed type plus one unknown type and one array type.
- [x] 2.4 Implement the ctypes layer per D3/D4: lazy load of `cfgmgr32.dll`, ID list per Bluetooth enumerator without the present-only filter (fallback: unfiltered list filtered by prefix), phantom and normal locate for presence, devnode status and problem code, property read with two-call sizing (missing value → none), property-key enumeration; verify `uv run pytest` still passes on import without touching the DLL, and a read-only smoke call on tthe owner's machine (with the owner's ok) returns a non-empty node list without an exception.

## 3. WinRT connection-status probe (`backend/winrt_status.py`)

- [x] 3.1 Implement per-MAC `BluetoothDevice.from_bluetooth_address_async` lookup with lazy imports, 5 s timeout and results `connected` / `disconnected` / `not found` / `error: …` / `unavailable` (D7); verify with unit tests that cover the `unavailable` path (import failure simulated) and the MAC-string to integer conversion, all synthetic.
- [x] 3.2 Verify the real call once on tthe owner's machine (with the owner's ok) after `uv sync --group spike`: each known MAC returns a status without hanging; if any device Windows lists returns `not found`, implement the paired-device fallback from D7 and repeat.

## 4. Probe CLI (`backend/probe.py`)

- [x] 4.1 Implement default output per D9 (one block per MAC: name, nodes, battery with source node, `cfgmgr {83DA..} 15` per node, `present` per node, `winrt`; "ungrouped" section; `84%` format; UTF-8 stdout with replacement); verify with a rendering unit test on synthetic grouped data that checks field order, `battery: none` vs `battery: 0%`, and the `unavailable` WinRT text.
- [x] 4.2 Implement `--redact` per D8 (consistent `02:00:00:00:00:NN` mapping over the whole rendered text in all MAC notations, names → `Device N`, unknown separated MACs replaced with a masked stderr note, MAC bytes inside raw `hex=` dumps replaced in both byte orders); verify with unit tests: one MAC in three notations and inside an instance ID maps to one placeholder, the original appears nowhere, an unknown separated MAC is replaced and noted without leaking it, raw hex blobs are redacted forward and reversed.
- [x] 4.3 Implement `--dump` (all property keys and decoded values per node, D6) and `--watch N` (timestamped change lines, `N ≥ 1`, Ctrl+C exits 0 without traceback); verify with a unit test of the snapshot diff on synthetic snapshots, and a manual Ctrl+C check in a terminal.
- [x] 4.4 Add a short "Development" section to README.md (`uv sync`, `uv sync --group spike`, `uv run python -m budbattery.backend.probe [--redact] [--dump] [--watch N]`, `uv run pytest`); verify each documented command runs as written.

## 5. Runbook on the owner's machine

- [x] 5.1 **[MANUAL – owner]** With the owner's headset connected, run the owner's PowerShell battery script and `probe --redact`; compare battery values per device. Verify: every device with a battery value in PowerShell shows the same value in the probe, and previously connected devices are listed. The owner pastes redacted output in chat.
- [x] 5.2 Replace or extend the synthetic ID fixtures from 2.1 with the redacted real ID shapes from 5.1; verify `uv run pytest` passes and no device lands in "ungrouped" unless it truly has no MAC.
- [x] 5.3 **[MANUAL – owner]** Run `probe --redact --watch 10`, then disconnect and reconnect the headset three times each (case in/out), noting each time what Windows Settings shows. Verify: the watch log and Settings notes are pasted in chat; Claude fills the D10 pass/fail table per signal.
- [x] 5.4 **[MANUAL – owner]** Turn the Bluetooth radio off, run `probe --redact`, turn it back on. Verify: output pasted; Claude records which signals and battery values change (input for S8 in change 03).
- [x] 5.5 **[MANUAL – owner]** A2DP-only session: play music without a call for at least 30 min with `probe --redact --watch 60`, then start a short call. Verify: log pasted; Claude records whether the battery value changed, duration observed, and marks "inconclusive" if nothing changed.
- [x] 5.6 **[MANUAL – owner]** Run `probe --redact --dump` once while connected and once right after putting the buds in the case. Verify: Claude searches both dumps for any key whose value differs in a way that could mean charging and records "no charging flag observed" or the candidate key.

## 6. Record results

- [x] 6.1 Write `openspec/changes/01-backend-spike/findings.md` (redacted excerpts, devices and transition counts, D10 table, Bluetooth-off, A2DP-only and charging results, "verified on Windows 10 19045 only"); verify a scan of the file for MAC-like tokens finds only `02:00:00:00:00:NN` placeholders.
- [x] 6.2 Show findings.md to the owner and get their confirmation of the result before writing decisions; verify their explicit yes in chat.
- [x] 6.3 Add `adr/0017-connected-check-method.md` (chosen signal, evidence link, rejected signals, Win10-only verification), point ADR 0004's status line to it, add the charging result to ADR 0008's consequences, add 0017 to `adr/README.md`; verify links resolve.
- [x] 6.4 Update ROADMAP.md (Status: 01 done pending merge; open question 3 answered; Hazards: remove or rephrase the undocumented-property hazard, add Win11-unverified), CLAUDE.md backend section (candidate list replaced by the chosen method), and the 02 roadmap row if the method changes its scope; verify by reading each changed section against ADR 0017.

## 7. Integration checks

- [x] 7.1 Run `uv run ruff check .`, `uv run ruff format --check .`, `uv run pytest` and `openspec validate 01-backend-spike --strict`; verify all pass.
- [x] 7.2 Check `git status` for untracked files and that no real MAC or device name is staged (scan staged diff for MAC-like tokens); verify only intended files are listed. Report unknown files instead of staging them.
- [x] 7.3 Run `/code-review high` on the branch and fix confirmed findings (whole defect class per finding); verify the re-run reports no open important findings.

## Workflow follow-up

- Commit only when the owner asks; push and open the PR only after their explicit yes. The owner merges.
- After merge: archive the change with `/opsx:archive`, and tell change 00 that its Qt spike is unblocked.
