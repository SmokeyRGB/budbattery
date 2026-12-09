# Design: 03-device-service

## Context

Motivation and scope: [proposal.md](proposal.md). Required behaviour: [specs/device-service/spec.md](specs/device-service/spec.md) and [specs/app-config/spec.md](specs/app-config/spec.md).

Current state (main after PR #4, commit `8077a75`):
- `backend/base.py`: frozen `Reading` and `Scan` with invariants, the `Backend` protocol (`read() -> Scan`, synchronous) and `BackendError`. The MAC check is the private `_MAC_RE`.
- `backend/fake.py`: `FakeBackend(scans)` replays scans in order and repeats the last one.
- `backend/cfgmgr.py`: `CfgmgrBackend` is stateless. It logs a battery-conflict warning on every scan while the conflict lasts (ADR 0018 leaves de-duplication to 03).
- A real scan takes about 0.1 s (validation of change 02, `validation.md` lines 9 and 56).
- `pyproject.toml`: `dependencies = []`, no PySide6 (change 00 adds it, ADR 0015).
- Tests live in `tests/backend/`, plus `tests/test_repo_privacy.py`.

Owner decisions on 2026-12-09:
- The service is Qt-free, and change 04 adds the timer, the worker thread and the Qt signals.
- Last-seen data of tracked devices is persisted.
- The stale threshold is 60 minutes unchanged.
- The S1–S8 precedence is S8 → S5 → S3 → S7 → S6 → S2 → S4 → S1.

## Goals / Non-Goals

**Goals:**
- One place that turns scans into what the UI shows, so the tray (04), the popup (05) and the reminders (07) cannot disagree.
- Pure, deterministic logic: every time comes from a scan timestamp or an injected clock, so tests need no sleeps, no Qt and no hardware.
- A configuration file that survives crashes, damaged content and later additions (change 10).

**Non-Goals:**
- No scheduling. The service never starts a timer or a thread. Change 04 calls `poll()` from its worker thread.
- No listener or callback registry. `poll()` and `track()` return the new snapshot, and change 04 emits it as a Qt signal. (In the clarifying questions I mentioned "listeners as plain callbacks". A returned value does the same job with less code, so no listeners are added.)
- No user-visible text. The service publishes state codes, values and times. Wording stays in the UI through `tr`/`qsTr` (ADR 0016).
- No history beyond one last-seen record per tracked device (change 12).

## Decisions

### D1. Two new modules: `service.py` and `config.py`

- `service.py`:
  - `DeviceService`
  - the snapshot types (`TrackedState`, `DeviceEntry`, `Snapshot`)
  - the pure state derivation
- `config.py`:
  - `Config` and `LastSeen` (frozen)
  - `ConfigStore(path)` with `load()` and `save()`
  - `default_config_path()`
- Why two modules: config has a second consumer coming (change 10: poll interval, appearance, autostart), and its file handling (atomic replace, `.bad` recovery) is unrelated to state logic. Both modules are in CLAUDE.md's planned layout.
- Why not a separate `state.py` for the derivation: it has one caller, so a split now is speculative (YAGNI). The split point, if `service.py` grows, is the pure derivation versus the stateful class.
- `backend/base.py` gets two public helpers: `is_valid_mac(text) -> bool`, built on the existing regex, and `is_valid_battery(value) -> bool` (fourth review). `Reading` uses both; `config.py` and `DeviceService.track()` call them too. One rule each (DRY) instead of copies in `config.py`. These are the only changes to `backend/`.

### D2. Snapshot types

```python
class TrackedState(StrEnum):
    LIVE = "S1"; NO_LEVEL = "S2"; NOTHING_TRACKED = "S3"; STALE = "S4"
    NO_DEVICES = "S5"; DISCONNECTED = "S6"; NOT_FOUND = "S7"; BLUETOOTH_OFF = "S8"

@dataclass(frozen=True)
class DeviceEntry:
    mac: str
    name: str
    connected: bool
    battery: int | None        # display value: live if connected, else last live / stored
    live: bool                 # == connected and battery is not None
    stale: bool
    tracked: bool
    last_seen: datetime | None # UTC; None = unknown

@dataclass(frozen=True)
class Snapshot:
    state: TrackedState | None     # None = no successful scan yet
    tracked: DeviceEntry | None    # None when nothing is tracked
    devices: tuple[DeviceEntry, ...]   # order of the scan (by MAC)
    tracked_macs: frozenset[str]
    bluetooth_off: bool
    updated_at: datetime | None    # timestamp of the last successful scan
    error: str | None              # str(BackendError) for diagnostics, not for display
    error_since: datetime | None
```

- `StrEnum` with values `"S1"` to `"S8"`, so logs and ADR 0016 use the same codes.
- In S7 the tracked device is not in the scan, so `tracked` is built from the persisted record: name, last value, `connected=False`, last-seen time if the record matches. It is never added to `devices`, because `devices` holds what Windows lists. If there is no record (tracked by a newer version, or the record was dropped as invalid), the name is the MAC.
- `devices` keeps the backend's order (sorted by MAC). Grouping into "Connected" / "Not connected" and sorting are UI decisions (05).
- When the stored set holds more than one MAC (only possible in a file written by a later multi-device version), the first in stored order is the tracked device. The service logs this once at warning level. No multi-device logic is added (ADR 0005).

### D3. Per-device memory across scans

The service keeps one `_Memory` per MAC it has ever seen in this process. Its fields are `last_live`, `last_seen`, `value_since` and `was_connected`. Each scan updates the memory of every reading:

| Reading | Update |
|---|---|
| connected, battery `b` | `last_seen = ts`. If `not was_connected` or `b != last_live` or `value_since is None`: `value_since = ts`. Then `last_live = b`. |
| connected, battery `None` | `value_since = None`; `last_seen` does **not** move |
| not connected | nothing changes; `last_seen` stays the last scan with a live level |
| MAC missing from the scan | `was_connected = False` (a return is a new connection); for the tracked device a connected → missing change is a disconnect (D4 save trigger) |

Then `was_connected = connected`.

- `last_seen` is the time of the last scan with a live level, not the last connected scan. That way "Last seen {time}: {percent}" always shows a pair that belongs together (owner, 2026-12-09, after `/code-review high` finding 6). The price: a device that was connected without a level for hours shows an older time than its last connection.

- Display value of a disconnected device: `last_live` if set, else the reading's stored value (spec "Last live value is kept across scans").
- `stale = connected and battery is not None and value_since is not None and ts - value_since > 60 min`. `STALE_AFTER = timedelta(minutes=60)` is a module constant, not a setting. A backwards clock jump makes the difference negative, which counts as not stale.
- Memory entries for MACs missing from a scan are kept, so a device that disappears and comes back keeps its last value. The number of entries is bounded by the devices Windows has ever listed during the run (six on the owner's machine).
- Why the service's memory beats a newer stored value: the stored value can only be newer than the memory if the device connected and disconnected between two polls (30–60 s). The radio-off case, where the stored value is *older* (ADR 0018), happens far more often.

### D4. Persisted record: seeding and write triggers

- A record always holds the name; its value and time are optional and present together (`LastSeen(name, battery: int | None, seen_at: datetime | None)`). `track()` always writes a record. It takes the name from this session's memory, then from the existing record, then the MAC. This lets S7 show the name of a device that was tracked while disconnected (owner, 2026-12-09, after `/code-review high` findings 2 and 7).
- Seeding happens the first time a tracked MAC appears in a scan in this process, and only when the record has a value.
  - Not connected, and the stored value equals `record.battery`: the memory starts with `last_live = record.battery` and `last_seen = record.seen_at`.
  - Not connected, and the values differ: the record is outdated. The in-memory config record is replaced by a name-only record, saved with the next save, so it cannot resurface later in S7 or through `close()`.
  - Connected with a level: `record.battery` only becomes the baseline for "did the value change", so an unchanged value causes no save. The reading's value sets `last_live` in the same scan. A different value updates the record (spec "Restart while connected").
  - Connected without a level: no seeding. The record's value never becomes the display value (spec "Restart connected without a level", finding 1).
- The S7 entry (tracked device missing from the scan) takes its name from this session's memory, then from the record, then from the MAC. It takes value and time from memory when memory has a live value, otherwise from the record. This is the same order `_record_for` uses for saving, so the card and the file agree (second review, finding 4).
- The equality check guards against a device that was used while the app was closed. Windows then holds a newer value than the record, and showing the old time would be wrong. A false match is possible (the device ended at the same value) and is accepted: only the last-seen time is too old, never the percentage.
- Writes happen on these triggers only:
  - `track()`
  - a change of the tracked device's live value
  - a connected → not connected transition of the tracked device, including leaving the scan while connected
  - the tracked device's scan name differs from the persisted record's name (rare: after tracking before the device was listed, or after a rename in Windows; second review, finding 5)
  - `close()`

  There is no write per poll: `last_seen` advances on every connected scan, and writing it every 30 s would mean about 2,900 disk writes a day for nothing. The cost: after a crash while connected, the persisted time can lag by up to one value step (typically under an hour). A normal quit calls `close()`.
- Records of MACs that are no longer tracked are dropped on the next save (spec app-config "Last-seen records").

### D5. Concurrency

- `poll()` calls `backend.read()` **outside** the lock (about 0.1 s), then takes a `threading.Lock` to update memory, derive the snapshot and save if a trigger fired. `track()` and `close()` take the same lock. The GUI thread calling `track()` therefore waits at most for a derivation and possibly one small file write, never for a scan.
- A `track()` that lands while a scan is running is honoured: the derivation after the scan reads the current tracked set.
- Two overlapping `poll()` calls can finish out of order (first review, finding 4).
  - Each poll takes a sequence number under the lock *before* `backend.read()`.
  - After the read, under the lock, a scan whose poll number is lower than that of the last applied scan is ignored (logged at DEBUG), and the current snapshot is returned.
  - Scan timestamps are not used for ordering. An earlier version compared them, and the second review (finding 1) showed that a clock set back then froze the app until the clock caught up.
  - Failed polls do not change the last applied number.
- `track()` returns a snapshot derived from the last scan, so the UI updates at once without waiting for the next poll. Before the first scan it returns the "no scan yet" snapshot with the new tracked set.
- Snapshots are frozen and safe to hand across threads.
- Alternative rejected: an `asyncio` or `threading.Timer` loop inside the service. Change 04 needs a Qt-owned thread anyway (owner, 2026-12-09), and two scheduling mechanisms would compete.

### D6. Times and clock

- Observation times (`last_seen`, `value_since`, `updated_at`) come from `scan.timestamp`, the one time the backend took for the scan. They are always UTC (ADR 0018).
- `DeviceService(backend, store, clock=lambda: datetime.now(UTC))`. The clock is used only where no scan exists: `error_since`. Tests inject a fixed clock.
- "Updated 20 s ago" is computed by the UI from `updated_at` with its own clock. The service does not tick.

### D7. Backend errors

- `poll()` catches `BackendError` only. Any other exception is a bug and propagates, so change 04's worker logs it with a traceback.
- On failure:
  - the previous snapshot is kept with `error` and `error_since` set
  - `error_since` is set on the first failure of a streak and kept until a poll succeeds
  - the first failure logs at WARNING, with the cause
  - later failures log at DEBUG
  - the first success after a streak logs at INFO with the streak length
- Before the first success the snapshot has `state=None` and no devices. How the tray and popup show "no data yet" or a persistent error is open for 00/04/05 (see Open Questions). Possible cause: the missing-enumerator issue in ROADMAP "Later".

### D8. Config file

```json
{
  "version": 1,
  "tracked": ["02:00:00:00:00:01"],
  "last_seen": {
    "02:00:00:00:00:01": {"name": "Example Buds", "battery": 80, "seen_at": "2026-12-09T09:00:00+00:00"}
  }
}
```

A name-only record is written as `{"name": "Example Buds", "battery": null, "seen_at": null}`. On load, a record with exactly one of `battery` and `seen_at` set is invalid and is dropped with a warning.

- Path: `%APPDATA%\budbattery\config.json`. If `APPDATA` is unset (not Windows), it falls back to `~/AppData/Roaming`, so developers can run it elsewhere. Tests always pass a `tmp_path`.
- Why JSON and not `QSettings`: the service is Qt-free (D5, owner decision). `QSettings` on Windows writes to the registry, which is harder to inspect and reset. CLAUDE.md allows either.
- Save:
  - serialise the known fields plus every unknown top-level key kept from load (`Config.extra`)
  - write to `tempfile.NamedTemporaryFile(dir=folder, delete=False)`, then `flush` and `os.fsync`
  - replace the file with `os.replace(tmp, config.json)`
  - if anything fails, delete the temp file and log at ERROR; no exception reaches the caller
- Load:
  - a missing file gives the defaults
  - the file is read as `utf-8-sig`, so a byte order mark written by Notepad or PowerShell 5.1 is not damage (finding 3)
  - invalid JSON (`ValueError`, or `RecursionError` from deep nesting, finding 9), or a top level that is not an object: `os.replace(config.json, config.json.bad)` (or the first free `config.json.bad.N`, fourth review), then log at ERROR and use the defaults
  - tracked entries and record keys are normalised first: `str.upper()`, with `-` replaced by `:` (second review, finding 7)
  - invalid entries (a bad MAC, a battery outside 0..100, a naive or unparsable time) are dropped one by one, each with a WARNING
  - read-only for the session (owner, 2026-12-09; second review, finding 3): if the file exists but reading it raises an `OSError` other than a decoding error, or the rename to `.bad` fails, the store logs an ERROR and returns the defaults. From then on `save()` refuses every write with an ERROR and returns `False`, so a brief lock by antivirus or OneDrive cannot lead to the real file being overwritten with defaults.
  - `version` is read and ignored. There is no migration code until a version 2 exists (YAGNI). A newer file's unknown keys survive through `extra`.
- Third review (owner, 2026-12-09):
  - The existence check is inside the read `try`. `FileNotFoundError` means defaults; any other `OSError` means read-only.
  - A loaded `version` higher than 1 makes the store read-only, and the known keys are still read.
  - `save()` encodes with `errors="replace"` and deletes the temp file in a `finally` whenever the replace did not happen. It catches every `Exception`, not just `OSError`.
  - Duplicate normalised record keys: the first is kept, with a warning.
  - In the service, the poll-order check also covers the error branch: an older poll's failure does not set the error. An older poll's success after a newer failure is ignored too. `_applied_seq` is set by every finished poll that is not older than it, success or failure.
  - Seeding and `_reject_outdated` are skipped for Bluetooth-off scans, and the first-scan check waits for a scan with the radio on.
- Fourth review (owner, 2026-12-09):
  - A `version` that is present but not an `int` (not `bool`) of 1 or lower makes the store read-only, like a newer version. Strings and floats count as unknown.
  - A read-only store logs the first refused save at ERROR and later ones at DEBUG.
  - An existing `config.json.bad` is kept; the damaged file goes to the first free `config.json.bad.N` (N = 1, 2, ...).
  - `save()` docstring: it returns `False` after logging when the write fails for any reason. The broad `except Exception` stays (third review).
  - One battery rule: `is_valid_battery(value) -> bool` in `backend/base.py` (an `int`, not `bool`, 0..100), used by `Reading`, `LastSeen` and `_parse_record`, like `is_valid_mac`.
  - In the service, `_Memory.stored` holds the stored value of the last not-connected reading. `_missing_entry` falls back to it (with no time) when there is no live value and the record has no value, so S7 keeps the value S6 showed a moment earlier.
  - `track()` marks the MAC as checked only when it differs from the current tracked MAC. Tracking the tracked device again must not skip the pending first-scan check of its record.
  - Not changed: a disconnected device keeps showing `last_live` over a different stored value (D3). The reviewer's idea of limiting that to Bluetooth-off scans would bring back the node-disagreement case from change 02 with the radio on.
  - Deferred to change 04: `save()` runs under the service lock, so a UI-thread `snapshot` read can wait for an fsync (ROADMAP hazard).
- Why `.bad` rather than deleting the file: the owner can look at it, and a later good save cannot destroy the evidence.

### D9. Logging

- `logging.getLogger("budbattery.service")` and `"budbattery.config"`. No handlers are configured; change 04 sets up logging.
- The tracked device's state transitions log at INFO (`tracked state S1 -> S6`). Device names and MACs appear in local logs only, as in change 02.
- The cfgmgr conflict-warning de-duplication moves to change 04. It belongs in a logging filter on the handler 04 configures, not in the service. ADR 0019 records this, and ADR 0018's consequence line gets a pointer.

### D10. Documentation

- New ADR `0019-device-service.md`, which adds to 0016 and 0018. It records:
  - the service is Qt-free; change 04 owns the timer, the worker thread, the Qt signals and the conflict-warning filter
  - the state precedence
  - `STALE_AFTER = 60 min`
  - last-seen persistence with the equality check
  - errors keep the last snapshot
  - JSON config in `%APPDATA%`
- ADR 0016 gets an "Amended by 0019" line and the no-time wording: hint "Last seen: {percent}", list label "Last seen: {percent}". `adr/README.md` row.
- ADR 0018 consequences: the conflict-warning de-duplication now sits in 04, per 0019.
- CLAUDE.md "Architecture": the diagram arrow says the service returns snapshots and change 04 bridges them to Qt signals. The `service.py` comment loses "polling" and becomes "state, tracked set, snapshots". `config.py` is listed as the JSON settings file.
- ROADMAP.md:
  - 03 scope: no Qt signals or polling loop
  - 04 scope: QTimer, worker thread, Qt signal bridge, logging setup, conflict-warning filter, `close()` on quit
  - Status: PR #4 merged, 03 proposed
  - Hazards: a crash while connected makes the persisted last-seen time lag; the config has a single writer only once 04's single-instance check exists
- `design/README.md` "Not designed yet" gets: S6 and list rows without a known last-seen time, and a "no data yet / backend error" look.

## Risks / Trade-offs

Pre-mortem: "Change 05 is live, and the card or tray shows something wrong or nothing at all. Why?"

- [The backend fails on every scan, for example a missing enumerator on a machine without BLE (ROADMAP "Later"). `state` stays `None` forever.] → The error and `error_since` are in the snapshot and logged once. Changes 04/05 must render this case (Open Questions). The missing-enumerator fix is already its own roadmap item.
- [The S6 card shows a last-seen time that is too old because the device ended at the same value while the app was closed] → Only the time is wrong, never the percentage. Accepted (D4).
- [A crash while connected leaves an old last-seen time] → It lags by at most one value step. Change 04 must call `close()` on `aboutToQuit` and on Windows session end. That is in 04's scope line.
- [An idle connected headset shows "Battery data may be outdated" after an hour] → The hint is muted and says "may". `STALE_AFTER` is one constant, and a new value is a one-line change plus an ADR line.
- [Antivirus or indexing holds `config.json` open and `os.replace` fails with `PermissionError` on Windows] → It is logged, the values stay in memory, and the next trigger retries (spec "Write failures do not stop the app"). No retry loop (YAGNI) until it is seen.
- [Two app instances write the config at the same time and one save loses the other's tracked device] → Atomic replace prevents a corrupt file, but last write wins. Change 04's single-instance check removes the case. Hazard until then. Nobody runs the app before 04 exists.
- [A `track()` call blocks the GUI thread behind a slow disk write] → One small JSON file, written only on the D4 triggers. If it ever shows, the fix is to move saves out of the lock.
- [Real MACs leak into the repo through fixtures] → Synthetic `02:00:00:00:00:NN` only, and `tests/test_repo_privacy.py` runs with every `uv run pytest`.

## Migration Plan

No data to migrate: the config file is new. Rollback means reverting the change's commits and optionally deleting `%APPDATA%\budbattery\config.json`. Nothing outside this change uses the service yet.

## Open Questions

- How the tray and popup show "no scan yet" and a persistent backend error. The service already exposes both (`state=None`, `error`), so the answer does not change this change. It belongs to 00 (design), 04 (tray) and 05 (popup).
