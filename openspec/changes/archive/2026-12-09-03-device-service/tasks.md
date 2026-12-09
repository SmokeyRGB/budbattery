# Tasks: 03-device-service

Legend: **[MANUAL – owner]** needs the owner's hands on the hardware (connecting or disconnecting devices, toggling Bluetooth). Read-only runs against the real backend on this machine may be done by Claude when the owner agrees. Real output stays in chat and never goes into the repo. All MACs and names in code, tests and docs are synthetic (`02:00:00:00:00:NN`, "Example Buds").

Every group ends with `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` passing.

## 1. Branch

- [x] 1.1 Create branch `feat/03-device-service` from an up-to-date main. Verify with `git branch --show-current`, and check that `openspec/changes/archive/2026-12-09-02-backend-model/` and `src/budbattery/backend/fake.py` exist on the branch.

## 2. Decision records and project docs (design D10)

- [x] 2.1 Write `adr/0019-device-service.md` per D10 and add its row to `adr/README.md`. Add an "Amended by 0019" line and the no-time wording ("Last seen: {percent}") to ADR 0016. Point ADR 0018's de-duplication consequence to 0019. Verify that every link between 0016, 0018, 0019 and the README resolves.
- [x] 2.2 Update CLAUDE.md "Architecture" and the planned layout comments for `service.py` and `config.py` per D10. Update ROADMAP.md:
  - scope of 03 and 04
  - Status (PR #4 merged, 03 proposed)
  - Hazards (last-seen lag after a crash; config single writer only from 04 on)

  Add the two "Not designed yet" items to `design/README.md`. Verify:
  - `grep -n "Qt signals" ROADMAP.md` no longer lists them under 03
  - 04's scope names the worker thread, the signal bridge, `close()` on quit and the conflict-warning filter

## 3. Shared MAC check (`backend/base.py`, design D1)

- [x] 3.1 Add a public `is_valid_mac(text) -> bool` built on the existing regex, and use it in `Reading.__post_init__`. Verify:
  - new tests in `tests/backend/test_base.py` for upper-case valid, lower-case invalid, wrong length and non-string input
  - the existing backend tests pass unchanged

## 4. Configuration file (`config.py`, spec app-config, design D8)

- [x] 4.1 Add `LastSeen`, `Config` (tracked MACs, records, `extra`), `ConfigStore(path)` with `load()`, and `default_config_path()` (`%APPDATA%\budbattery\config.json`, falling back to `~/AppData/Roaming`). Verify with `tests/test_config.py` (all paths under `tmp_path`):
  - "Fresh start": no file gives defaults, and nothing is written
  - "Round trip" and "Record round trip"
  - "Invalid entry" (bad MAC dropped, warning logged via `caplog`)
  - a record with battery 150, or with a naive time, is dropped with a warning
  - "Truncated file": renamed to `config.json.bad`, error logged, defaults used; an existing `.bad` is overwritten
  - `default_config_path()` honours a monkeypatched `APPDATA`
- [x] 4.2 Add `ConfigStore.save(config)`: atomic temp file plus `os.replace`, `version: 1`, unknown keys kept, records of untracked MACs dropped, and the folder created on the first save. Verify:
  - "First save creates the folder"
  - "Foreign key survives" (`poll_interval_s` kept)
  - "Untracked device's record is removed"
  - "Interrupted save": `os.replace` monkeypatched to raise, so `config.json` keeps the old content and no temp file is left
  - "Read-only folder": the write raises `PermissionError`, an error is logged and `save` does not raise

## 5. Snapshot types and state derivation (`service.py`, design D2)

- [x] 5.1 Add `TrackedState` (values `"S1"` to `"S8"`), `DeviceEntry`, `Snapshot` and the pure derivation with the precedence S8 → S5 → S3 → S7 → S6 → S2 → S4 → S1. Verify with table-driven tests in `tests/test_service.py`, built with `FakeBackend` scans:
  - one test per precedence scenario: "Bluetooth off wins", "No devices known", "Nothing tracked", "Tracked device not found" (name from the record; the MAC when there is no record), "Tracked device disconnected", "Connected without a level", "Live level"
  - Bluetooth off together with nothing tracked gives S8
  - no devices together with a tracked MAC gives S5
  - in S7 the tracked entry is not in `devices`
- [x] 5.2 Add `DeviceService(backend, store, clock)` with `poll()`, `snapshot` and the per-device memory from D3. Verify:
  - "First poll" (update time equals the scan timestamp)
  - "Connected and disconnected entries" (live flags)
  - "Radio off returns an older stored value" (100% kept, not 90%)
  - "Never seen connected" (stored value, unknown last-seen time)
  - "Disconnect records the time" (10:00 kept after the 10:01 disconnect)
- [x] 5.3 Add staleness per D3 (`STALE_AFTER = 60 min`, counted from `value_since`). Verify:
  - "Unchanged for 61 minutes" gives S4
  - exactly 60 minutes is not stale
  - "Value changes"
  - "Reconnect restarts the count"
  - a scan timestamp earlier than `value_since` (clock jump back) is not stale
  - a disconnected device or a `None` value is never stale

## 6. Tracking and persisted last-seen records (design D4, D5)

- [x] 6.1 Add `track(mac)`: validate with `is_valid_mac`, replace the set, save at once, and return a snapshot derived from the last scan (or the "no scan yet" snapshot). Load the tracked set from the store in the constructor. If the stored set holds several MACs, use the first and log one warning. Verify:
  - "Track a disconnected device" (S6 and persisted)
  - "Selecting another device replaces the first"
  - "No auto-pick"
  - "Missing device stays tracked" (100 scans)
  - "Invalid MAC" (`ValueError`, set unchanged, nothing saved)
  - a service built on a store holding a tracked MAC starts with it tracked
- [x] 6.2 Add record seeding and the D4 write triggers: `track()`, a live value change, a connected → not connected transition, and `close()`. Never write on other polls. Verify with a store double that counts saves:
  - "Restart while disconnected" (80% and 09:00 shown)
  - "Device used while the app was closed" (40%, unknown time)
  - "Restart while connected" (75% live, record updated)
  - five polls with an unchanged connected value cause no save
  - a disconnect causes exactly one save carrying the last connected scan time
  - `close()` saves the current last-seen time

## 7. Errors, concurrency and runtime constraints (design D5, D7)

- [x] 7.1 Add the `BackendError` handling from D7: keep the previous snapshot, set `error` and `error_since` (from the injected clock, kept across the streak), log once at WARNING per streak and at INFO on recovery. Other exceptions propagate. Verify:
  - "Nothing scanned yet"
  - "Error after a good scan"
  - "Three failures in a row" (`caplog`: one WARNING, one INFO, the fourth snapshot has no error)
  - a `RuntimeError` from the backend propagates out of `poll()`
- [x] 7.2 Add the lock from D5, with `backend.read()` outside it. Verify:
  - a test whose fake backend blocks in `read()` on an `Event` while another thread calls `track()`: `track()` returns before `read()` is released, and the snapshot after the scan reflects the new tracked set
  - `close()` and `poll()` from two threads do not raise
- [x] 7.3 Add a test that `budbattery.service` and `budbattery.config` import nothing from PySide6 or Qt: import them in a subprocess and check `sys.modules`. Verify that the test passes and that `pyproject.toml` `dependencies` is still `[]`.
- [x] 7.4 Check that every new test file uses only synthetic `02:00:00:00:00:NN` MACs and that `tests/test_repo_privacy.py` passes.

## 8. Check against the real backend

- [x] 8.1 With the owner's OK, run one read-only smoke run on this machine. It builds `DeviceService(CfgmgrBackend(), ConfigStore(<scratch path>))`, polls twice 5 s apart and prints the state, the update time and each entry's live/stale flags. Use a scratch config path, not the real `%APPDATA%` file. Verify:
  - both polls return without an exception
  - with nothing tracked, the state is S3 (or S8 or S5 if they apply)
  - the real output stays in chat only
- [x] 8.2 **[MANUAL – owner]** With the usual headset, run the smoke script in a loop (a poll every 30 s, same scratch config). Track the headset, then disconnect it, then restart the script. Verify:
  - the state goes S1 → S6
  - after the disconnect the scratch config holds the last connected time
  - after the restart S6 shows the same value and time
  - Claude records the outcome (states and times only, no names or MACs) in the change folder as `validation.md`

## 9. Code-review fixes (`/code-review high`, approved by the owner on 2026-12-09)

Spec, design (D3, D4, D5, D8) and ADR 0019 were updated before these tasks. Finding 8 (cold start with Bluetooth off) stays accepted as in ADR 0018; the note is in ADR 0019 and needs no code.

- [x] 9.1 Config, findings 3 and 9 (defect class: config input that `load()` treats wrongly). Read the file as `utf-8-sig`, and quarantine on `RecursionError` as well as `ValueError`. Verify tests for "Byte order mark" and "Nesting too deep".
- [x] 9.2 Name-only records, findings 2 and 7 (defect class: the tracked device's name or record is lost, or an outdated one is reused). In `LastSeen`, `battery` and `seen_at` become optional and must be both set or both `None`. Save writes `null`; load drops a record with exactly one of them set. `track()` always writes a record (name from memory, then the record, then the MAC). An outdated record is replaced by a name-only one at seeding. The S7 entry uses memory first, then the record, then the MAC. Verify tests for "Name-only record", "Value without time", "Tracked while disconnected keeps its name", and "Device used while the app was closed" (the next save holds a name-only record). Also verify an S7 test in the same session that shows the memory's name and value after a rejected record.
- [x] 9.3 Seeding, finding 1. Seed from the record only when it has a value. When connected, seed only if the reading has a level. Verify a test for "Restart connected without a level"; "Restart while connected" and "five polls with an unchanged value cause no save" still pass.
- [x] 9.4 Last-seen time, finding 6. A connected scan without a level no longer advances `last_seen`. Verify tests for "Connected without a level does not advance it" and the updated "Disconnect records the time". Update any existing test that expected the old meaning and name it in the report.
- [x] 9.5 Missing from a scan, finding 5 (defect class: device state not updated for MACs absent from a scan). Mark every remembered MAC missing from the scan as not connected. For the tracked device, a connected → missing change triggers the disconnect save. Verify tests for "Device leaves the scan and returns" and "Device leaves the scan while connected".
- [x] 9.6 Overlapping polls, finding 4. Under the lock, ignore a scan strictly older than the last applied one (DEBUG log) and return the current snapshot. Verify a test for "Overlapping polls", using two threads and `Event`s with timeouts.

## 10. Second code-review fixes (`/code-review high`, approved by the owner on 2026-12-09)

Spec, design (D4, D5, D8) and ADRs 0018/0019 plus `adr/README.md` were updated before these tasks; finding 6 (the ADR 0018 "Amended by 0019" line) needed docs only and is done.

- [x] 10.1 Poll ordering, findings 1 and 2 (defect class: ordering or freshness decided by wall-clock time). Replace the timestamp guard with a poll sequence number taken under the lock before `backend.read()`. Sweep `service.py` for any other wall-clock comparison that decides order. Verify tests for "Overlapping polls" (two threads, `Event`s with timeouts) and "Clock set back" (the 11:00 scan is applied, `updated_at` is 11:00, not stale). Rewrite `test_clock_jump_back_is_not_stale` so it asserts the scan is applied.
- [x] 10.2 Config read failure, finding 3. A read `OSError` (not a decoding error) or a failed rename to `.bad` makes the store read-only for the session: `save()` logs an ERROR, returns `False` and does not touch the file. Verify a test for "File locked at startup" (`read_text` monkeypatched to raise `PermissionError`; after `track()` the file bytes are unchanged), plus a test where the rename to `.bad` fails.
- [x] 10.3 S7 value and time, finding 4. The S7 entry takes its value and time from memory only when memory has a live value, otherwise from the record. Verify a test for "Missing after a scan without a level".
- [x] 10.4 Name change trigger, finding 5. A tracked device whose scan name differs from the persisted record's name causes a save. Verify a test for "Name change is saved", and that an unchanged name causes no save (the five-poll test still passes).
- [x] 10.5 MAC normalisation, finding 7 (defect class: valid MACs rejected because of their spelling). On load, apply `upper()` and replace `-` with `:` for tracked entries and record keys before `is_valid_mac`. Verify a test for "Hand-edited MAC", and one for a lower-case record key.

## 11. Third code-review fixes (`/code-review high`, approved by the owner on 2026-12-09)

Spec, design (D8 "Third review") and ADR 0018/README (finding 8, now "partially superseded") were updated before these tasks.

- [x] 11.1 Poll order on the error path, finding 1. `_applied_seq` is set by every finished poll that is not older than it; an older poll's failure or success is ignored. Verify tests for "Older poll fails late" and its reverse (B fails, then the older A succeeds: the error stays).
- [x] 11.2 Config robustness, findings 2, 3, 6 and 7 (defect class: `load()`/`save()` raising or losing data on unusual input). Move the existence check into the `try`; a newer `version` makes the store read-only; `save()` uses `errors="replace"`, catches `Exception` and cleans up the temp file in a `finally`; duplicate normalised keys keep the first, with a warning. Verify tests for "File locked at startup" (with `Path.exists`/`stat` raising `PermissionError`), "Newer format version", "Malformed device name" (no `.tmp` left) and "Lower- and upper-case key".
- [x] 11.3 Bluetooth-off cold start, finding 4. Skip seeding and `_reject_outdated` for Bluetooth-off scans; the first-scan check happens on the first scan with Bluetooth on. Verify a test for "Cold start with Bluetooth off".
- [x] 11.4 Snapshot comment, finding 5. `Snapshot.tracked`: "None when nothing is tracked or before the first successful scan". Verify by reading the line.

## 12. Fourth code-review fixes (`/code-review high`, approved by the owner on 2026-12-09)

Spec, design (D8 "Fourth review"), ADR 0019 and the ROADMAP hazard for finding 9 were updated before these tasks. Finding 1 is not changed (design D3).

- [x] 12.1 Re-tracking before the first scan, finding 2. `track()` adds the MAC to `_seeded` only when it differs from the current tracked MAC. Verify a test for "Tracking the tracked device again before the first scan".
- [x] 12.2 S7 keeps the stored value, finding 3. `_Memory.stored` holds the last not-connected reading's stored value; `_missing_entry` falls back to it with no time. Verify a test for "Missing after an outdated record was rejected".
- [x] 12.3 Config robustness, findings 4-7 (defect class: config load/save edge cases). Unknown `version` values make the store read-only; the first refused save logs an ERROR, later ones DEBUG; an existing `.bad` is kept and the next goes to `.bad.N`; `save()` docstring matches the broad catch. Verify tests for "Unknown version value", "Repeated refusals" and "Second damaged file".
- [x] 12.4 One battery rule, finding 8. `is_valid_battery` in `backend/base.py`, used by `Reading`, `LastSeen` and `_parse_record`. Verify unit tests for the helper and that the three old range checks are gone.

## 13. Final check

- [x] 13.1 Run `/code-review high` on the branch diff (fourth review, 2026-12-09); its findings are handled in group 12 or recorded as decided.
- [x] 13.2 Run `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .` and `openspec validate 03-device-service --strict`; all must pass. No further review round (owner, 2026-12-09).

## Workflow follow-up

- Commit only when the owner asks. Push and open the PR only after the owner's explicit yes. The owner merges.
- Archive with `/opsx:archive` on the branch before merge, as in changes 01 and 02, and update ROADMAP.md Status.
