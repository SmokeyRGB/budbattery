"""Device service: turns stateless backend scans into application state (change 03, ADR 0019).

Qt-free and Windows-free. ``poll()`` and ``track()`` return an immutable ``Snapshot``; change 04
adds the timer, the worker thread and the Qt signals around them.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from budbattery.backend.base import Backend, BackendError, Reading, Scan, is_valid_mac
from budbattery.config import Config, ConfigStore, LastSeen, Settings
from budbattery.reminders import (
    DEFAULT_RULES,
    DeviceReminders,
    Reminder,
    Rule,
    RuleEdit,
    TimedFollowUp,
    apply_edit,
    evaluate,
    evaluate_timed,
    replace_rules,
    with_follow_up,
)

log = logging.getLogger("budbattery.service")

STALE_AFTER = timedelta(minutes=60)


class TrackedState(StrEnum):
    LIVE = "S1"
    NO_LEVEL = "S2"
    NOTHING_TRACKED = "S3"
    STALE = "S4"
    NO_DEVICES = "S5"
    DISCONNECTED = "S6"
    NOT_FOUND = "S7"
    BLUETOOTH_OFF = "S8"


@dataclass(frozen=True)
class DeviceEntry:
    mac: str
    name: str
    connected: bool
    battery: int | None  # display value: live if connected, else last live / stored
    live: bool  # == connected and battery is not None
    stale: bool
    tracked: bool
    last_seen: datetime | None  # UTC; None = unknown


@dataclass(frozen=True)
class Snapshot:
    state: TrackedState | None  # None = no successful scan yet
    tracked: DeviceEntry | None  # None when nothing is tracked or before the first successful scan
    devices: tuple[DeviceEntry, ...]  # order of the scan (by MAC)
    tracked_macs: frozenset[str]
    bluetooth_off: bool
    updated_at: datetime | None  # timestamp of the last successful scan
    error: str | None  # str(BackendError) for diagnostics, not for display
    error_since: datetime | None
    seq: int = 0  # set by DeviceService._publish; higher = newer (change 06)
    reminder: Reminder | None = None  # fired in this poll only (change 07, ADR 0025)
    # The tracked device's rules (change 09); () when nothing is tracked.
    rules: tuple[Rule, ...] = ()


@dataclass
class _Memory:
    """What the service remembers about one MAC across scans (design D3)."""

    name: str
    last_live: int | None = None
    stored: int | None = None  # stored value of the last not-connected reading
    last_seen: datetime | None = None
    value_since: datetime | None = None
    was_connected: bool = False


class DeviceService:
    def __init__(
        self,
        backend: Backend,
        store: ConfigStore,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._backend = backend
        self._store = store
        self._clock = clock
        self._lock = threading.Lock()
        self._config: Config = store.load()
        if len(self._config.tracked) > 1:
            log.warning(
                "config tracks %d devices; only the first is used (multi-device is not supported)",
                len(self._config.tracked),
            )
        initial = self._tracked_mac()
        if initial is not None and initial not in self._config.reminders:
            # In memory only: a pre-07 config is not rewritten at start (ADR 0025).
            self._config = replace(
                self._config,
                reminders={**self._config.reminders, initial: DeviceReminders(DEFAULT_RULES)},
            )
        self._timed: TimedFollowUp | None = None  # in memory only (ADR 0026)
        self._memory: dict[str, _Memory] = {}
        self._last_scan: Scan | None = None
        self._error: str | None = None
        self._error_since: datetime | None = None
        self._failures = 0
        self._poll_seq = 0  # numbers polls in start order; decides which scan is newer
        self._applied_seq = 0
        self._seeded: set[str] = set()  # tracked MACs whose record was checked (once per session)
        self._logged_state: TrackedState | None = None
        self._seq = 0
        self._snapshot = self._build()

    @property
    def snapshot(self) -> Snapshot:
        with self._lock:
            return self._snapshot

    def poll(self) -> Snapshot:
        """Read the backend once (outside the lock) and return the new snapshot."""
        with self._lock:
            self._poll_seq += 1
            seq = self._poll_seq
        try:
            scan = self._backend.read()
        except BackendError as exc:
            with self._lock:
                if self._is_superseded(seq):
                    return self._snapshot
                self._failures += 1
                if self._error_since is None:
                    self._error_since = self._clock()
                    log.warning("backend read failed: %s", exc, exc_info=exc)
                else:
                    log.debug("backend read failed again (%d in a row): %s", self._failures, exc)
                self._error = str(exc)
                return self._publish()
        with self._lock:
            if self._is_superseded(seq):
                return self._snapshot
            if self._error_since is not None:
                log.info("backend recovered after %d failed polls", self._failures)
            self._error = None
            self._error_since = None
            self._failures = 0
            self._last_scan = scan
            save = self._apply(scan)
            reminder, reminders_changed = self._evaluate_reminder()
            if save or reminders_changed:
                self._store.save(self._config)
            return self._publish(reminder)

    def _is_superseded(self, seq: int) -> bool:
        """True when a newer poll finished first; otherwise mark ``seq`` as the newest."""
        if seq < self._applied_seq:
            log.debug("ignoring poll %d: poll %d finished first", seq, self._applied_seq)
            return True
        self._applied_seq = seq
        return False

    def track(self, mac: str) -> Snapshot:
        """Make ``mac`` the one tracked device, persist it at once, return the new snapshot."""
        if not is_valid_mac(mac):
            raise ValueError(f"invalid MAC {mac!r}; expected upper-case AA:BB:CC:DD:EE:FF")
        with self._lock:
            if mac != self._tracked_mac():
                # A newly tracked device's record comes from memory, so it is consistent. Tracking
                # the tracked device again must not skip the pending first-scan check of its record.
                self._seeded.add(mac)
            record = self._record_for(mac) or LastSeen(mac)  # MAC as name: nothing else known
            reminders = self._config.reminders
            if mac != self._tracked_mac():
                # Rules are kept per device; fired flags and follow-up are cleared, so the first
                # live level of the newly tracked device is judged afresh (ADR 0025).
                existing = reminders.get(mac)
                rules = existing.rules if existing is not None else DEFAULT_RULES
                reminders = {**reminders, mac: DeviceReminders(rules)}
                self._timed = None
            self._config = replace(
                self._config, tracked=(mac,), last_seen={mac: record}, reminders=reminders
            )
            self._store.save(self._config)
            return self._publish()

    def remind_again(self, reminder: Reminder, level: int) -> bool:
        """Set the one-time follow-up "Remind again at ``level``%" for ``reminder`` and save it.

        Returns False and changes nothing when ``reminder`` is not for the tracked device or its
        rule no longer exists (refused before the level is checked).
        Raises ValueError when ``level`` is not an int from 1 to the reminder's level minus 1.
        Publishes no snapshot: nothing visible changes until the next poll.
        Saves the config under the service lock, so call it from a worker thread, not the UI
        thread (as ``Poller.track`` does for ``track``).
        """
        with self._lock:
            mac = self._tracked_mac()
            if reminder.mac != mac or mac is None:
                log.info("ignoring remind-again for %s: it is not the tracked device", reminder.mac)
                return False
            entry = self._config.reminders.get(mac)
            if entry is None:
                entry = DeviceReminders(DEFAULT_RULES)
            if not self._has_rule(entry, reminder):
                return False
            updated = with_follow_up(entry, reminder, level)
            self._config = replace(self._config, reminders={**self._config.reminders, mac: updated})
            self._store.save(self._config)
            self._timed = None  # one pending follow-up per device (ADR 0026)
            log.info("follow-up set at %d%% (from the %d%% reminder)", level, reminder.threshold)
            return True

    @staticmethod
    def _has_rule(entry: DeviceReminders | None, reminder: Reminder) -> bool:
        """False (and a log line) when the rule the reminder came from was deleted or moved."""
        rules = entry.rules if entry is not None else DEFAULT_RULES
        if any(r.level == reminder.rearm_above for r in rules):
            return True
        log.info("ignoring remind-again: the %d%% rule no longer exists", reminder.rearm_above)
        return False

    def remind_again_after(self, reminder: Reminder, minutes: int) -> datetime | None:
        """Set the timed follow-up "Remind again after ``minutes``" and return its due time.

        Returns None and changes nothing when ``reminder`` is not for the tracked device or its
        rule no longer exists (refused before ``minutes`` is checked).
        Raises ValueError when ``minutes`` is not an int from 1 to 60 (before any change).
        A pending saved level follow-up is removed (one save). The timed one is not saved.
        Publishes no snapshot. Call it from a worker thread like ``remind_again``: it can save
        the config under the service lock.
        """
        with self._lock:
            mac = self._tracked_mac()
            if reminder.mac != mac or mac is None:
                log.info("ignoring remind-again for %s: it is not the tracked device", reminder.mac)
                return None
            if not self._has_rule(self._config.reminders.get(mac), reminder):
                return None
            if isinstance(minutes, bool) or not isinstance(minutes, int) or not 1 <= minutes <= 60:
                raise ValueError(f"minutes must be an int 1..60, got {minutes!r}")
            due = self._clock() + timedelta(minutes=minutes)
            self._timed = TimedFollowUp(
                due, minutes, reminder.rearm_above, reminder.actions, reminder.tone
            )
            entry = self._config.reminders.get(mac)
            if entry is not None and entry.follow_up is not None:
                updated = replace(entry, follow_up=None)
                self._config = replace(
                    self._config, reminders={**self._config.reminders, mac: updated}
                )
                self._store.save(self._config)
            log.info(
                "follow-up set after %d min (from the %d%% reminder)", minutes, reminder.threshold
            )
            return due

    def edit_rules(self, mac: str, edit: RuleEdit) -> Snapshot | None:
        """Apply one rule edit to the tracked device's rules, save at once, return the snapshot.

        Returns None and changes nothing when ``mac`` is not the tracked device (change 09,
        design D2). Raises ValueError, before any change, when the edit conflicts with the rules.
        Saves the config under the service lock, so call it from a worker thread.
        """
        with self._lock:
            tracked = self._tracked_mac()
            if tracked is None or mac != tracked:
                log.info("ignoring a rule edit for %s: it is not the tracked device", mac)
                return None
            entry = self._config.reminders.get(mac) or DeviceReminders(DEFAULT_RULES)
            new_rules = apply_edit(entry.rules, edit)
            updated = replace_rules(entry, new_rules)
            if entry.follow_up is not None and updated.follow_up is None:
                log.info("follow-up at %d%% dropped: its rule was removed", entry.follow_up.level)
            if self._timed is not None and not any(
                r.level == self._timed.rearm_above for r in new_rules
            ):
                log.info(
                    "timed follow-up after %d min dropped: its rule was removed",
                    self._timed.minutes,
                )
                self._timed = None
            self._config = replace(self._config, reminders={**self._config.reminders, mac: updated})
            self._store.save(self._config)
            log.info("rules edited: %s", sorted(r.level for r in new_rules))
            return self._publish()

    @property
    def settings(self) -> Settings:
        with self._lock:
            return self._config.settings

    def set_settings(self, settings: Settings) -> None:
        """Replace the app-wide settings and save, only when they differ (change 10, D2).

        Saves under the service lock, so call it from a worker thread."""
        with self._lock:
            if settings == self._config.settings:
                return
            self._config = replace(self._config, settings=settings)
            self._store.save(self._config)
            log.info(
                "settings changed: poll %d s, appearance %s",
                settings.poll_interval_s,
                settings.appearance,
            )

    def close(self) -> None:
        """Persist the tracked device's current record (call on quit and session end).

        The timed follow-up is kept: it is never saved, so a real quit drops it anyway, and a
        session end the user cancels leaves the app running with it."""
        with self._lock:
            mac = self._tracked_mac()
            if mac is None:
                return
            self._set_record(mac)
            self._store.save(self._config)

    # -- state, all under the lock ------------------------------------------------------------

    def _tracked_mac(self) -> str | None:
        return self._config.tracked[0] if self._config.tracked else None

    def _record_for(self, mac: str) -> LastSeen | None:
        mem = self._memory.get(mac)
        if mem is not None and mem.last_live is not None and mem.last_seen is not None:
            return LastSeen(mem.name, mem.last_live, mem.last_seen)
        record = self._config.last_seen.get(mac)
        if record is not None:
            return replace(record, name=mem.name) if mem is not None else record
        return LastSeen(mem.name) if mem is not None else None

    def _set_record(self, mac: str) -> None:
        record = self._record_for(mac)
        if record is not None:
            self._config = replace(self._config, last_seen={**self._config.last_seen, mac: record})

    def _evaluate_reminder(self) -> tuple[Reminder | None, bool]:
        """Run the reminder engine for the tracked device; return (reminder, state changed)."""
        mac = self._tracked_mac()
        if mac is None:
            return None, False
        snap = self._build()
        tracked = snap.tracked
        level = tracked.battery if tracked is not None and snap.state is TrackedState.LIVE else None
        connected = tracked is not None and tracked.connected
        old = self._config.reminders.get(mac) or DeviceReminders(DEFAULT_RULES)
        new, reminder = evaluate(old, mac, level, connected)
        timed_before = self._timed
        timed_reminder: Reminder | None = None
        if timed_before is not None:  # the clock is read only for a pending follow-up
            self._timed, timed_reminder = evaluate_timed(
                timed_before,
                new.rules,
                mac,
                level,
                connected,
                self._clock(),
                fired=reminder is not None,
            )
        if timed_reminder is not None:
            reminder = timed_reminder
            log.info(
                "timed follow-up after %d min fired at level %d%%",
                timed_before.minutes if timed_before is not None else 0,
                timed_reminder.level,
            )
        elif timed_before is not None and self._timed is None:
            log.info("timed follow-up after %d min dropped without firing", timed_before.minutes)
        if reminder is not None:
            log.info(
                "reminder fired: threshold %d%% at level %d%%%s",
                reminder.threshold,
                reminder.level,
                " (follow-up)" if reminder.follow_up else "",
            )
        if old.follow_up is not None and new.follow_up is None:
            if reminder is None or not reminder.follow_up:
                log.info("follow-up at %d%% dropped without firing", old.follow_up.level)
        if old.fired - new.fired:
            log.debug("rules re-armed: %s", sorted(old.fired - new.fired))
        if new == old and mac in self._config.reminders:
            return reminder, False
        self._config = replace(self._config, reminders={**self._config.reminders, mac: new})
        return reminder, True

    def _apply(self, scan: Scan) -> bool:
        """Update memory from a scan; return True when the config must be saved (D4 triggers)."""
        tracked = self._tracked_mac()
        save = False
        for reading in scan.readings:
            mem = self._memory.get(reading.mac)
            if mem is None:
                mem = self._memory[reading.mac] = _Memory(name=reading.name)
            mem.name = reading.name
            if reading.mac == tracked and not scan.bluetooth_off:
                # With Bluetooth off Windows may hold older values, so the record is not judged.
                if tracked not in self._seeded:
                    self._seeded.add(tracked)
                    self._seed(mem, reading, tracked)
                self._reject_outdated(mem, reading)
            changed, disconnected = self._update(mem, reading, scan.timestamp)
            record = self._config.last_seen.get(reading.mac)
            renamed = reading.mac == tracked and (record is None or record.name != reading.name)
            if reading.mac == tracked and (changed or disconnected or renamed):
                self._set_record(reading.mac)
                save = True
        # A device missing from the scan counts as not connected; its return is a new connection.
        present = {r.mac for r in scan.readings}
        for mac, mem in self._memory.items():
            if mac not in present and mem.was_connected:
                mem.was_connected = False
                if mac == tracked:
                    self._set_record(mac)
                    save = True
        return save

    def _seed(self, mem: _Memory, reading: Reading, tracked: str | None) -> None:
        """Use the persisted record for a tracked device on its first scan (design D4).

        A connected reading ignores the record for display. Its value only becomes the baseline
        for "did the live value change", so an unchanged value does not cause a needless save.
        """
        record = self._config.last_seen.get(reading.mac) if reading.mac == tracked else None
        if record is None or record.battery is None:
            return
        if reading.connected:
            if reading.battery is not None:
                mem.last_live = record.battery
        elif reading.battery == record.battery:
            mem.last_live = record.battery
            mem.last_seen = record.seen_at
        else:
            self._reject_outdated(mem, reading)

    def _reject_outdated(self, mem: _Memory, reading: Reading) -> None:
        """Replace an outdated record by a name-only one (no save by itself).

        Applies to the tracked device's disconnected scan while this session has no live value
        for it and Windows' stored value differs from the record's: the record is outdated, so it
        must not resurface later in S7 or through a save.
        """
        record = self._config.last_seen.get(reading.mac)
        if (
            reading.connected
            or mem.last_live is not None
            or record is None
            or record.battery is None
            or record.battery == reading.battery
        ):
            return
        self._config = replace(
            self._config,
            last_seen={**self._config.last_seen, reading.mac: LastSeen(record.name)},
        )

    @staticmethod
    def _update(mem: _Memory, reading: Reading, ts: datetime) -> tuple[bool, bool]:
        """Apply design D3; return (live value changed, went from connected to not connected)."""
        was_connected = mem.was_connected
        changed = False
        if reading.connected:
            battery = reading.battery
            if battery is None:
                mem.value_since = None  # last_seen stays the last scan with a live level
            else:
                mem.last_seen = ts
                # value_since is None after a gap without a level: the count restarts.
                if not was_connected or battery != mem.last_live or mem.value_since is None:
                    mem.value_since = ts
                changed = battery != mem.last_live
                mem.last_live = battery
        else:
            mem.stored = reading.battery
        mem.was_connected = reading.connected
        return changed, was_connected and not reading.connected

    def _entry(self, reading: Reading, scan: Scan, tracked: str | None) -> DeviceEntry:
        mem = self._memory[reading.mac]
        if reading.connected:
            battery = reading.battery
            live = battery is not None
            stale = (
                live
                and mem.value_since is not None
                and scan.timestamp - mem.value_since > STALE_AFTER
            )
        else:
            battery = mem.last_live if mem.last_live is not None else reading.battery
            live = stale = False
        return DeviceEntry(
            mac=reading.mac,
            name=reading.name,
            connected=reading.connected,
            battery=battery,
            live=live,
            stale=stale,
            tracked=reading.mac == tracked,
            last_seen=mem.last_seen,
        )

    def _missing_entry(self, mac: str) -> DeviceEntry:
        """Entry for a tracked device that is not in the scan (S7, S8 or S5).

        Name: memory, then record, then the MAC. Value and time: memory when it has a live value,
        otherwise the record, in the same order ``_record_for`` saves them, so card and file agree.
        The record's time is shown because there is no stored value to compare it with.
        Without either, the last stored value seen this session is shown with no time.
        """
        mem = self._memory.get(mac)
        record = self._config.last_seen.get(mac)
        if mem is not None:
            name = mem.name
        else:
            name = record.name if record is not None else mac
        if mem is not None and mem.last_live is not None:
            battery, last_seen = mem.last_live, mem.last_seen
        elif record is not None and record.battery is not None:
            battery, last_seen = record.battery, record.seen_at
        elif mem is not None and mem.stored is not None:
            battery, last_seen = mem.stored, None  # shown in S6 a moment ago; its time is unknown
        else:
            battery, last_seen = None, None
        return DeviceEntry(
            mac=mac,
            name=name,
            connected=False,
            battery=battery,
            live=False,
            stale=False,
            tracked=True,
            last_seen=last_seen,
        )

    def _build(self) -> Snapshot:
        tracked = self._tracked_mac()
        tracked_macs = frozenset({tracked}) if tracked is not None else frozenset()
        scan = self._last_scan
        if tracked is None:
            rules: tuple[Rule, ...] = ()
        elif tracked in self._config.reminders:
            rules = self._config.reminders[tracked].rules
        else:
            rules = DEFAULT_RULES
        if scan is None:
            return Snapshot(
                state=None,
                tracked=None,
                devices=(),
                tracked_macs=tracked_macs,
                bluetooth_off=False,
                updated_at=None,
                error=self._error,
                error_since=self._error_since,
                rules=rules,
            )
        devices = tuple(self._entry(r, scan, tracked) for r in scan.readings)
        entry = next((d for d in devices if d.mac == tracked), None)
        not_found = tracked is not None and entry is None
        if tracked is not None and entry is None:
            entry = self._missing_entry(tracked)

        if scan.bluetooth_off:
            state = TrackedState.BLUETOOTH_OFF
        elif not devices:
            state = TrackedState.NO_DEVICES
        elif tracked is None:
            state = TrackedState.NOTHING_TRACKED
        elif entry is None or not_found:
            state = TrackedState.NOT_FOUND
        elif not entry.connected:
            state = TrackedState.DISCONNECTED
        elif entry.battery is None:
            state = TrackedState.NO_LEVEL
        elif entry.stale:
            state = TrackedState.STALE
        else:
            state = TrackedState.LIVE
        return Snapshot(
            state=state,
            tracked=entry,
            devices=devices,
            tracked_macs=tracked_macs,
            bluetooth_off=scan.bluetooth_off,
            updated_at=scan.timestamp,
            error=self._error,
            error_since=self._error_since,
            rules=rules,
        )

    def _publish(self, reminder: Reminder | None = None) -> Snapshot:
        """Store and return a new snapshot; ``reminder`` goes only on the returned one.

        The stored snapshot never holds a reminder, so the ``snapshot`` property and a superseded
        poll (which return the stored one) cannot hand out the same reminder twice.
        """
        self._seq += 1
        snapshot = replace(self._build(), seq=self._seq)
        if snapshot.state != self._logged_state:
            log.info("tracked state %s -> %s", self._logged_state, snapshot.state)
            self._logged_state = snapshot.state
        self._snapshot = snapshot
        return snapshot if reminder is None else replace(snapshot, reminder=reminder)
