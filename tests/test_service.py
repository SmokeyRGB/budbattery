"""Device service: states, memory across scans, tracking, persistence, errors, threads."""

import dataclasses
import json
import logging
import subprocess
import sys
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from budbattery.backend.base import BackendError, Reading, Scan
from budbattery.backend.fake import FakeBackend
from budbattery.config import Config, ConfigStore, LastSeen, Settings
from budbattery.reminders import (
    DEFAULT_RULES,
    Action,
    DeviceReminders,
    FollowUp,
    Rule,
    RuleEdit,
)
from budbattery.service import STALE_AFTER, DeviceService, Snapshot, TrackedState

MAC1 = "02:00:00:00:00:01"
MAC2 = "02:00:00:00:00:02"
MAC3 = "02:00:00:00:00:03"
S = TrackedState


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 9, hour, minute, tzinfo=UTC)


def rd(mac: str, battery: int | None, connected: bool, ts: datetime, name: str = "Example Buds"):
    return Reading(mac, name, battery, connected, ts)


def scan(ts: datetime, *readings: Reading, off: bool = False) -> Scan:
    return Scan(tuple(readings), off, ts)


def one(mac: str, battery: int | None, connected: bool, ts: datetime) -> Scan:
    return scan(ts, rd(mac, battery, connected, ts))


class CountingStore(ConfigStore):
    """A real store that records every saved Config."""

    def __init__(self, path: Path) -> None:
        super().__init__(path)
        self.saved: list[Config] = []

    def save(self, config: Config) -> bool:
        self.saved.append(config)
        return super().save(config)


@pytest.fixture
def store(tmp_path):
    return CountingStore(tmp_path / "budbattery" / "config.json")


def prepare(store, tracked=(), records=None):
    """Write a config file, then forget the saves it took."""
    store.save(Config(tracked=tuple(tracked), last_seen=records or {}))
    store.saved.clear()


def make(store, scans, clock=lambda: at(23, 59)):
    return DeviceService(FakeBackend(scans), store, clock)


def run(svc, count):
    snap = None
    for _ in range(count):
        snap = svc.poll()
    return snap


# --- 5.1 state precedence -------------------------------------------------------------------


def test_bluetooth_off_wins_over_a_tracked_connected_looking_device(store):
    prepare(store, [MAC1])
    snap = make(store, [scan(at(10), rd(MAC1, 80, False, at(10)), off=True)]).poll()
    assert snap.state is S.BLUETOOTH_OFF and snap.bluetooth_off is True
    assert snap.tracked is not None and snap.tracked.mac == MAC1


def test_bluetooth_off_with_nothing_tracked_is_s8(store):
    snap = make(store, [scan(at(10), rd(MAC1, 80, False, at(10)), off=True)]).poll()
    assert snap.state is S.BLUETOOTH_OFF and snap.tracked is None


def test_bluetooth_off_with_tracked_device_missing_builds_it_from_the_record(store):
    rec = LastSeen("Example Buds", 80, at(9))
    prepare(store, [MAC1], {MAC1: rec})
    snap = make(store, [scan(at(10), off=True)]).poll()
    assert snap.state is S.BLUETOOTH_OFF
    assert snap.tracked is not None and snap.tracked.name == "Example Buds"
    assert snap.devices == ()


def test_no_devices_known_is_s5(store):
    snap = make(store, [scan(at(10))]).poll()
    assert snap.state is S.NO_DEVICES and snap.devices == () and snap.tracked is None


def test_no_devices_together_with_a_tracked_mac_is_s5(store):
    prepare(store, [MAC1])
    snap = make(store, [scan(at(10))]).poll()
    assert snap.state is S.NO_DEVICES
    assert snap.tracked is not None and snap.tracked.mac == MAC1 and snap.tracked.name == MAC1


def test_nothing_tracked_is_s3(store):
    ts = at(10)
    snap = make(
        store,
        [scan(ts, rd(MAC1, 80, True, ts), rd(MAC2, 60, False, ts), rd(MAC3, 50, False, ts))],
    ).poll()
    assert snap.state is S.NOTHING_TRACKED
    assert snap.tracked is None and len(snap.devices) == 3
    assert snap.tracked_macs == frozenset()


def test_tracked_device_not_found_uses_the_remembered_name(store):
    prepare(store, [MAC1], {MAC1: LastSeen("Remembered Buds", 80, at(9))})
    snap = make(store, [one(MAC2, 60, True, at(10))]).poll()
    assert snap.state is S.NOT_FOUND
    entry = snap.tracked
    assert entry is not None
    assert (entry.mac, entry.name, entry.battery) == (MAC1, "Remembered Buds", 80)
    assert (entry.connected, entry.live, entry.stale, entry.tracked) == (False, False, False, True)
    assert entry.last_seen == at(9)
    assert [d.mac for d in snap.devices] == [MAC2]


def test_tracked_device_not_found_without_a_record_uses_the_mac(store):
    prepare(store, [MAC1])
    entry = make(store, [one(MAC2, 60, True, at(10))]).poll().tracked
    assert entry is not None
    assert (entry.name, entry.battery, entry.last_seen) == (MAC1, None, None)


def test_tracked_device_disconnected_is_s6(store):
    prepare(store, [MAC1])
    snap = make(store, [one(MAC1, 60, False, at(10))]).poll()
    assert snap.state is S.DISCONNECTED
    assert snap.tracked is not None and snap.tracked.live is False


def test_connected_without_a_level_is_s2(store):
    prepare(store, [MAC1])
    snap = make(store, [one(MAC1, None, True, at(10))]).poll()
    assert snap.state is S.NO_LEVEL
    assert snap.tracked is not None and snap.tracked.battery is None and snap.tracked.live is False


def test_live_level_is_s1(store):
    prepare(store, [MAC1])
    snap = make(store, [one(MAC1, 84, True, at(10))]).poll()
    assert snap.state is S.LIVE
    assert snap.tracked is not None and snap.tracked.battery == 84 and snap.tracked.live is True
    assert snap.tracked in snap.devices and snap.tracked.tracked is True


def test_state_codes_are_s1_to_s8():
    assert [s.value for s in S] == ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]


def test_snapshot_is_immutable(store):
    snap = make(store, [one(MAC1, 84, True, at(10))]).poll()
    with pytest.raises(dataclasses.FrozenInstanceError):
        snap.state = S.LIVE  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        snap.devices[0].battery = 1  # type: ignore[misc]
    assert isinstance(snap.devices, tuple)


# --- 5.2 memory across scans ----------------------------------------------------------------


def test_first_poll_lists_devices_and_uses_the_scan_time(store):
    ts = at(10)
    svc = make(store, [scan(ts, rd(MAC1, 80, True, ts), rd(MAC2, 60, False, ts))])
    snap = svc.poll()
    assert len(snap.devices) == 2 and snap.updated_at == ts
    assert svc.snapshot is snap


def test_connected_and_disconnected_entries(store):
    ts = at(10)
    snap = make(store, [scan(ts, rd(MAC1, 70, True, ts), rd(MAC2, 60, False, ts))]).poll()
    first, second = snap.devices
    assert (first.battery, first.live, first.connected) == (70, True, True)
    assert (second.battery, second.live, second.connected) == (60, False, False)


def test_radio_off_returns_an_older_stored_value(store):
    svc = make(
        store,
        [one(MAC1, 100, True, at(10)), scan(at(10, 1), rd(MAC1, 90, False, at(10, 1)), off=True)],
    )
    svc.poll()
    entry = svc.poll().devices[0]
    assert (entry.battery, entry.live, entry.connected) == (100, False, False)
    assert entry.last_seen == at(10)


def test_never_seen_connected_shows_stored_value_and_unknown_time(store):
    entry = make(store, [one(MAC1, 60, False, at(10))]).poll().devices[0]
    assert (entry.battery, entry.live, entry.last_seen) == (60, False, None)


def test_disconnect_records_the_time(store):
    svc = make(store, [one(MAC1, 70, True, at(10)), one(MAC1, 70, False, at(10, 1))])
    assert svc.poll().devices[0].last_seen == at(10)
    assert svc.poll().devices[0].last_seen == at(10)


def test_last_seen_advances_with_every_connected_scan(store):
    svc = make(store, [one(MAC1, 70, True, at(10)), one(MAC1, 70, True, at(10, 5))])
    svc.poll()
    assert svc.poll().devices[0].last_seen == at(10, 5)


def test_memory_survives_a_device_missing_from_a_scan(store):
    svc = make(
        store, [one(MAC1, 80, True, at(10)), scan(at(10, 1)), one(MAC1, 70, False, at(10, 2))]
    )
    svc.poll()
    svc.poll()
    entry = svc.poll().devices[0]
    assert (entry.battery, entry.last_seen) == (80, at(10))


# --- 5.3 staleness --------------------------------------------------------------------------


def test_unchanged_for_61_minutes_is_stale(store):
    prepare(store, [MAC1])
    scans = [one(MAC1, 70, True, at(h, m)) for h, m in [(10, 0), (10, 30), (11, 0), (11, 1)]]
    svc = make(store, scans)
    assert [svc.poll().state for _ in scans] == [S.LIVE, S.LIVE, S.LIVE, S.STALE]
    assert svc.snapshot.tracked is not None and svc.snapshot.tracked.stale is True
    assert svc.snapshot.devices[0].stale is True


def test_stale_after_is_60_minutes():
    assert STALE_AFTER == timedelta(minutes=60)


def test_exactly_60_minutes_is_not_stale(store):
    svc = make(store, [one(MAC1, 70, True, at(10)), one(MAC1, 70, True, at(11))])
    svc.poll()
    assert svc.poll().devices[0].stale is False


def test_value_change_restarts_the_count(store):
    svc = make(
        store,
        [
            one(MAC1, 70, True, at(10)),
            one(MAC1, 60, True, at(10, 59)),
            one(MAC1, 60, True, at(11, 30)),
        ],
    )
    assert [svc.poll().devices[0].stale for _ in range(3)] == [False, False, False]


def test_reconnect_restarts_the_count(store):
    svc = make(
        store,
        [
            one(MAC1, 70, True, at(9)),
            one(MAC1, 70, False, at(9, 50)),
            one(MAC1, 70, True, at(10, 30)),
            one(MAC1, 70, True, at(11)),
        ],
    )
    assert [svc.poll().devices[0].stale for _ in range(4)] == [False] * 4


def test_clock_jump_back_is_applied_and_not_stale(store):
    svc = make(store, [one(MAC1, 70, True, at(12)), one(MAC1, 70, True, at(11))])
    svc.poll()
    snap = svc.poll()
    assert snap.updated_at == at(11)
    assert snap.devices[0].stale is False


def test_disconnected_and_none_values_are_never_stale(store):
    svc = make(
        store,
        [
            one(MAC1, 70, True, at(8)),
            one(MAC1, 70, False, at(12)),
            one(MAC2, None, True, at(8)),
            one(MAC2, None, True, at(12)),
        ],
    )
    svc.poll()
    assert svc.poll().devices[0].stale is False
    svc.poll()
    assert svc.poll().devices[0].stale is False


def test_a_gap_without_a_level_restarts_the_count(store):
    svc = make(
        store,
        [
            one(MAC1, 70, True, at(10)),
            one(MAC1, None, True, at(10, 10)),
            one(MAC1, 70, True, at(10, 20)),
            one(MAC1, 70, True, at(11, 15)),
            one(MAC1, 70, True, at(11, 21)),
        ],
    )
    assert [svc.poll().devices[0].stale for _ in range(5)] == [False, False, False, False, True]


# --- 6.1 tracking ---------------------------------------------------------------------------


def test_track_a_disconnected_device_persists_and_gives_s6(store):
    ts = at(10)
    svc = make(store, [scan(ts, rd(MAC1, 80, True, ts), rd(MAC2, 60, False, ts))])
    assert svc.poll().state is S.NOTHING_TRACKED
    snap = svc.track(MAC2)
    assert snap.state is S.DISCONNECTED and snap.tracked_macs == frozenset({MAC2})
    assert snap.tracked is not None and snap.tracked.mac == MAC2
    assert store.load().tracked == (MAC2,)
    assert svc.snapshot is snap


def test_selecting_another_device_replaces_the_first(store):
    ts = at(10)
    svc = make(store, [scan(ts, rd(MAC1, 80, True, ts), rd(MAC2, 60, False, ts))])
    svc.poll()
    svc.track(MAC1)
    snap = svc.track(MAC2)
    assert snap.tracked_macs == frozenset({MAC2})
    assert [d.tracked for d in snap.devices] == [False, True]
    assert store.load().tracked == (MAC2,)


def test_no_auto_pick(store):
    svc = make(store, [one(MAC1, 80, True, at(10))])
    snap = run(svc, 3)
    assert snap.state is S.NOTHING_TRACKED and snap.tracked_macs == frozenset()
    assert store.saved == [] and not store.path.exists()


def test_missing_device_stays_tracked_for_100_scans(store):
    prepare(store, [MAC1])
    svc = make(store, [one(MAC2, 60, True, at(10))])
    snap = run(svc, 100)
    assert snap.state is S.NOT_FOUND and snap.tracked_macs == frozenset({MAC1})
    assert store.load().tracked == (MAC1,)


def test_invalid_mac_is_rejected_and_nothing_changes(store):
    prepare(store, [MAC1])
    svc = make(store, [one(MAC1, 80, True, at(10))])
    for bad in ["not-a-mac", "02:00:00:00:00:0a", "", None]:
        with pytest.raises(ValueError):
            svc.track(bad)  # type: ignore[arg-type]
    assert svc.snapshot.tracked_macs == frozenset({MAC1})
    assert store.saved == []


def test_track_before_the_first_scan_returns_the_no_scan_snapshot(store):
    snap = make(store, [one(MAC1, 80, True, at(10))]).track(MAC1)
    assert snap.state is None and snap.devices == () and snap.tracked is None
    assert snap.tracked_macs == frozenset({MAC1}) and snap.updated_at is None
    assert store.load().tracked == (MAC1,)


def test_initial_snapshot_has_no_state(store):
    snap = make(store, [one(MAC1, 80, True, at(10))]).snapshot
    assert (snap.state, snap.tracked, snap.devices, snap.updated_at) == (None, None, (), None)
    assert (snap.bluetooth_off, snap.error, snap.error_since) == (False, None, None)


def test_service_starts_with_the_stored_tracked_set(store):
    prepare(store, [MAC2])
    svc = make(store, [one(MAC2, 80, True, at(10))])
    assert svc.snapshot.tracked_macs == frozenset({MAC2})
    assert svc.poll().state is S.LIVE


def test_several_stored_macs_use_the_first_and_warn_once(store, caplog):
    prepare(store, [MAC2, MAC1])
    with caplog.at_level(logging.WARNING, logger="budbattery.service"):
        svc = make(store, [one(MAC1, 60, False, at(10)), one(MAC1, 60, False, at(10, 1))])
        run(svc, 2)
    assert svc.snapshot.tracked_macs == frozenset({MAC2})
    assert len([r for r in caplog.records if r.levelno == logging.WARNING]) == 1


# --- 6.2 persisted records ------------------------------------------------------------------

RECORD_80 = LastSeen("Example Buds", 80, at(9))


def test_restart_while_disconnected_shows_the_record(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    snap = make(store, [one(MAC1, 80, False, at(10))]).poll()
    entry = snap.tracked
    assert snap.state is S.DISCONNECTED and entry is not None
    assert (entry.battery, entry.last_seen, entry.live) == (80, at(9), False)
    assert store.saved == []


def test_device_used_while_the_app_was_closed(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    entry = make(store, [one(MAC1, 40, False, at(10))]).poll().tracked
    assert entry is not None and (entry.battery, entry.last_seen) == (40, None)


def test_restart_while_connected_updates_the_record(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    snap = make(store, [one(MAC1, 75, True, at(10))]).poll()
    assert snap.tracked is not None and (snap.tracked.battery, snap.tracked.live) == (75, True)
    assert len(store.saved) == 1
    assert store.load().last_seen[MAC1] == LastSeen("Example Buds", 75, at(10))


def test_five_polls_with_an_unchanged_value_cause_no_save(store):
    prepare(store, [MAC1], {MAC1: LastSeen("Example Buds", 70, at(9))})
    svc = make(store, [one(MAC1, 70, True, at(10, m)) for m in range(5)])
    run(svc, 5)
    assert store.saved == []


def test_a_first_value_without_a_record_is_saved_once(store):
    prepare(store, [MAC1])
    svc = make(store, [one(MAC1, 70, True, at(10, m)) for m in range(5)])
    run(svc, 5)
    assert len(store.saved) == 1
    assert store.load().last_seen[MAC1] == LastSeen("Example Buds", 70, at(10))


def test_a_value_change_saves_the_new_value_and_time(store):
    prepare(store, [MAC1], {MAC1: LastSeen("Example Buds", 70, at(9))})
    svc = make(store, [one(MAC1, 70, True, at(10)), one(MAC1, 60, True, at(10, 30))])
    run(svc, 2)
    assert len(store.saved) == 1
    assert store.load().last_seen[MAC1] == LastSeen("Example Buds", 60, at(10, 30))


def test_a_disconnect_saves_once_with_the_last_connected_time(store):
    prepare(store, [MAC1], {MAC1: LastSeen("Example Buds", 70, at(9))})
    svc = make(
        store,
        [
            one(MAC1, 70, True, at(10)),
            one(MAC1, 70, True, at(10, 5)),
            one(MAC1, 70, False, at(10, 6)),
            one(MAC1, 70, False, at(10, 7)),
        ],
    )
    run(svc, 4)
    assert len(store.saved) == 1
    assert store.load().last_seen[MAC1] == LastSeen("Example Buds", 70, at(10, 5))


def test_close_saves_the_current_last_seen_time(store):
    prepare(store, [MAC1], {MAC1: LastSeen("Example Buds", 70, at(9))})
    svc = make(store, [one(MAC1, 70, True, at(10)), one(MAC1, 70, True, at(10, 5))])
    run(svc, 2)
    assert store.saved == []
    svc.close()
    assert len(store.saved) == 1
    assert store.load().last_seen[MAC1] == LastSeen("Example Buds", 70, at(10, 5))


def test_close_with_nothing_tracked_writes_nothing(store):
    make(store, [one(MAC1, 70, True, at(10))]).close()
    assert store.saved == [] and not store.path.exists()


def test_other_devices_changes_do_not_save(store):
    prepare(store, [MAC1], {MAC1: LastSeen("Example Buds", 70, at(9))})
    ts = at(10)
    svc = make(store, [scan(ts, rd(MAC1, 70, True, ts), rd(MAC2, 50, True, ts))])
    svc.poll()
    svc2 = make(store, [one(MAC2, 50, True, at(10)), one(MAC2, 40, False, at(10, 1))])
    run(svc2, 2)
    assert store.saved == []


def test_track_saves_the_record_from_memory(store):
    svc = make(store, [one(MAC1, 70, True, at(10)), one(MAC1, 70, False, at(10, 1))])
    run(svc, 2)
    svc.track(MAC1)
    assert store.load().last_seen[MAC1] == LastSeen("Example Buds", 70, at(10))


def test_tracking_another_device_drops_the_old_record_and_writes_a_name_only_one(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    svc = make(store, [one(MAC1, 80, False, at(10))])
    svc.poll()
    svc.track(MAC2)
    assert dict(store.load().last_seen) == {MAC2: LastSeen(MAC2)}


def test_a_failing_save_does_not_stop_the_service(store, monkeypatch):
    monkeypatch.setattr(ConfigStore, "save", lambda self, config: False)
    svc = make(store, [one(MAC1, 70, True, at(10))])
    assert svc.track(MAC1).tracked_macs == frozenset({MAC1})
    assert svc.poll().state is S.LIVE


# --- 9.x code-review fixes ------------------------------------------------------------------


def test_track_while_disconnected_keeps_the_name_across_a_restart(store):
    svc = make(store, [one(MAC1, 60, False, at(10))])
    svc.poll()
    svc.track(MAC1)
    assert store.load().last_seen[MAC1] == LastSeen("Example Buds")
    restarted = make(store, [one(MAC2, 50, True, at(11))])
    snap = restarted.poll()
    assert snap.state is S.NOT_FOUND
    assert snap.tracked is not None and snap.tracked.name == "Example Buds"
    assert snap.tracked.battery is None and snap.tracked.last_seen is None


def test_track_with_nothing_known_uses_the_mac_as_name(store):
    make(store, [one(MAC2, 50, True, at(10))]).track(MAC1)
    assert store.load().last_seen[MAC1] == LastSeen(MAC1)


def test_outdated_record_is_replaced_by_a_name_only_one_at_the_next_save(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    svc = make(store, [one(MAC1, 40, False, at(10)), one(MAC1, 40, False, at(10, 1))])
    run(svc, 2)
    assert store.saved == []
    svc.close()
    assert store.load().last_seen[MAC1] == LastSeen("Example Buds")


def test_s7_in_the_same_session_shows_memory_after_a_rejected_record(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    svc = make(
        store,
        [scan(at(10), rd(MAC1, 40, False, at(10), "Renamed Buds")), one(MAC2, 50, True, at(10, 1))],
    )
    svc.poll()
    snap = svc.poll()
    assert snap.state is S.NOT_FOUND
    entry = snap.tracked
    assert entry is not None and entry.name == "Renamed Buds"
    # the stored 40% shown in S6, with no time; not the rejected 80% at 09:00
    assert (entry.battery, entry.last_seen) == (40, None)


def test_s7_in_the_same_session_shows_memory_value_and_time(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    svc = make(
        store,
        [scan(at(10), rd(MAC1, 70, True, at(10), "Renamed Buds")), one(MAC2, 50, True, at(10, 1))],
    )
    svc.poll()
    snap = svc.poll()
    assert snap.state is S.NOT_FOUND
    entry = snap.tracked
    assert entry is not None and (entry.name, entry.battery, entry.last_seen) == (
        "Renamed Buds",
        70,
        at(10),
    )


def test_tracking_the_tracked_device_again_before_the_first_scan(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    svc = make(store, [one(MAC1, 80, False, at(10))])
    svc.track(MAC1)
    snap = svc.poll()
    entry = snap.tracked
    assert entry is not None and (entry.battery, entry.last_seen) == (80, at(9))


def test_missing_after_an_outdated_record_was_rejected(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    svc = make(store, [one(MAC1, 40, False, at(10)), one(MAC2, 50, True, at(10, 1))])
    snap = svc.poll()
    entry = snap.tracked
    assert snap.state is S.DISCONNECTED
    assert entry is not None and (entry.battery, entry.last_seen) == (40, None)
    snap = svc.poll()
    entry = snap.tracked
    assert snap.state is S.NOT_FOUND
    assert entry is not None and (entry.battery, entry.last_seen) == (40, None)


def test_restart_connected_without_a_level_does_not_use_the_record(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    svc = make(store, [one(MAC1, None, True, at(10)), one(MAC1, 40, False, at(10, 1))])
    first = svc.poll()
    assert first.state is S.NO_LEVEL and store.saved == []
    entry = svc.poll().tracked
    assert entry is not None and (entry.battery, entry.last_seen) == (40, None)
    assert not any(
        r.battery == 80 and r.seen_at != RECORD_80.seen_at
        for c in store.saved
        for r in c.last_seen.values()
    )


def test_outdated_record_is_name_only_after_connected_without_a_level_then_disconnect(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    svc = make(store, [one(MAC1, None, True, at(10)), one(MAC1, 40, False, at(10, 1))])
    run(svc, 2)
    assert len(store.saved) == 1
    data = json.loads(store.path.read_text("utf-8"))
    assert data["last_seen"][MAC1] == {"name": "Example Buds", "battery": None, "seen_at": None}
    restarted = make(store, [one(MAC2, 50, True, at(11))])
    snap = restarted.poll()
    assert snap.state is S.NOT_FOUND
    assert snap.tracked is not None
    assert (snap.tracked.name, snap.tracked.battery) == ("Example Buds", None)


def test_connected_without_a_level_does_not_advance_last_seen(store):
    scans = [one(MAC1, 70, True, at(10))]
    scans += [one(MAC1, None, True, at(h)) for h in (11, 12, 13)]
    scans.append(one(MAC1, 70, False, at(13, 1)))
    svc = make(store, scans)
    snaps = [svc.poll() for _ in scans]
    entry = snaps[-1].devices[0]
    assert (entry.battery, entry.last_seen) == (70, at(10))
    assert snaps[2].devices[0].last_seen == at(10)


def test_a_device_leaving_the_scan_and_returning_is_not_stale(store):
    prepare(store, [MAC1])
    svc = make(
        store,
        [one(MAC1, 70, True, at(9)), scan(at(9, 30)), scan(at(10)), one(MAC1, 70, True, at(10, 30))]
        + [one(MAC1, 70, True, at(10, 31))],
    )
    snaps = [svc.poll() for _ in range(5)]
    assert snaps[3].devices[0].stale is False and snaps[4].devices[0].stale is False
    assert snaps[4].state is S.LIVE


def test_the_tracked_device_leaving_the_scan_while_connected_is_saved(store):
    prepare(store, [MAC1], {MAC1: LastSeen("Example Buds", 70, at(9))})
    svc = make(store, [one(MAC1, 70, True, at(10)), scan(at(10, 1)), scan(at(10, 2))])
    run(svc, 3)
    assert len(store.saved) == 1
    assert store.load().last_seen[MAC1] == LastSeen("Example Buds", 70, at(10))


def test_an_untracked_device_leaving_the_scan_does_not_save(store):
    svc = make(store, [one(MAC1, 70, True, at(10)), scan(at(10, 1))])
    run(svc, 2)
    assert store.saved == []


class GatedBackend:
    """Hands out scans in the order read() is called; each read waits for its own event."""

    def __init__(self, scans):
        self.scans = list(scans)
        self.gates = [threading.Event() for _ in scans]
        self.started = [threading.Event() for _ in scans]
        self._next = 0
        self._guard = threading.Lock()

    def read(self):
        with self._guard:
            i = self._next
            self._next += 1
        self.started[i].set()
        assert self.gates[i].wait(5), "gate never opened"
        return self.scans[i]


def test_clock_set_back_keeps_the_service_updating(store):
    prepare(store, [MAC1])
    svc = make(
        store,
        [one(MAC1, 70, True, at(12)), one(MAC1, 60, True, at(11)), one(MAC1, 50, True, at(11, 1))],
    )
    svc.poll()
    snap = svc.poll()
    assert snap.state is S.LIVE and snap.updated_at == at(11)
    assert snap.tracked is not None and (snap.tracked.battery, snap.tracked.stale) == (60, False)
    assert svc.poll().devices[0].battery == 50


def test_a_poll_that_started_earlier_and_finishes_later_is_ignored(store, caplog):
    # The earlier poll's scan carries the LATER timestamp: order comes from the poll number.
    earlier_poll = Scan((rd(MAC1, 80, True, at(10, 5)),), False, at(10, 5))
    later_poll = Scan((rd(MAC1, 70, True, at(10, 1)),), False, at(10, 1))
    backend = GatedBackend([earlier_poll, later_poll])
    svc = DeviceService(backend, store)
    results: dict[str, Snapshot] = {}
    t1 = threading.Thread(target=lambda: results.update(old=svc.poll()), daemon=True)
    t1.start()
    assert backend.started[0].wait(5)
    t2 = threading.Thread(target=lambda: results.update(new=svc.poll()), daemon=True)
    t2.start()
    assert backend.started[1].wait(5)
    backend.gates[1].set()
    t2.join(5)
    with caplog.at_level(logging.DEBUG, logger="budbattery.service"):
        backend.gates[0].set()
        t1.join(5)
    assert not t1.is_alive() and not t2.is_alive()
    assert results["old"] == results["new"]
    assert svc.snapshot.updated_at == at(10, 1) and svc.snapshot.devices[0].battery == 70
    assert any("ignoring poll" in r.getMessage() for r in caplog.records)


class FailingGate:
    """Two gated reads: the first read is poll A, the second is poll B."""

    def __init__(self, first, second):
        self.results = [first, second]
        self.started = [threading.Event(), threading.Event()]
        self.gates = [threading.Event(), threading.Event()]
        self._n = 0
        self._guard = threading.Lock()

    def read(self):
        with self._guard:
            i = self._n
            self._n += 1
        self.started[i].set()
        assert self.gates[i].wait(5)
        item = self.results[i]
        if isinstance(item, Exception):
            raise item
        return item


def _overlap(store, first, second):
    backend = FailingGate(first, second)
    svc = DeviceService(backend, store, ticking_clock())
    out: dict[str, Snapshot] = {}
    a = threading.Thread(target=lambda: out.update(a=svc.poll()), daemon=True)
    a.start()
    assert backend.started[0].wait(5)
    b = threading.Thread(target=lambda: out.update(b=svc.poll()), daemon=True)
    b.start()
    assert backend.started[1].wait(5)
    return svc, backend, a, b, out


def test_older_poll_fails_late_without_an_error(store, caplog):
    good = one(MAC1, 70, True, at(10))
    svc, backend, a, b, out = _overlap(store, BackendError("late"), good)
    backend.gates[1].set()
    b.join(5)
    with caplog.at_level(logging.DEBUG, logger="budbattery.service"):
        backend.gates[0].set()
        a.join(5)
    assert not a.is_alive() and not b.is_alive()
    assert svc.snapshot.error is None and svc.snapshot.updated_at == at(10)
    assert out["a"] == out["b"]
    assert not [r for r in caplog.records if r.levelno >= logging.INFO]


def test_older_poll_succeeding_late_does_not_clear_a_newer_error(store):
    good = one(MAC1, 70, True, at(10))
    svc, backend, a, b, out = _overlap(store, good, BackendError("newer"))
    backend.gates[1].set()
    b.join(5)
    assert svc.snapshot.error == "newer"
    backend.gates[0].set()
    a.join(5)
    assert not a.is_alive() and not b.is_alive()
    assert svc.snapshot.error == "newer" and svc.snapshot.state is None


def test_a_failed_poll_does_not_block_a_later_one(store):
    good = one(MAC1, 70, True, at(10))
    svc = DeviceService(ScriptedBackend(BackendError("x"), good), store, ticking_clock())
    svc.poll()
    assert svc.poll().state is S.NOTHING_TRACKED


def test_a_scan_with_an_equal_timestamp_is_applied(store):
    svc = make(store, [one(MAC1, 80, True, at(10)), one(MAC1, 70, True, at(10))])
    svc.poll()
    assert svc.poll().devices[0].battery == 70


def test_s7_after_a_scan_without_a_level_matches_the_record(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    svc = make(store, [one(MAC1, None, True, at(10)), one(MAC2, 50, True, at(10, 1))])
    svc.poll()
    snap = svc.poll()
    entry = snap.tracked
    assert snap.state is S.NOT_FOUND and entry is not None
    assert (entry.name, entry.battery, entry.last_seen) == ("Example Buds", 80, at(9))


def test_name_change_is_saved(store):
    svc = make(store, [one(MAC1, 60, False, at(10)), one(MAC1, 60, False, at(10, 1))])
    svc.track(MAC1)
    assert store.load().last_seen[MAC1] == LastSeen(MAC1)
    store.saved.clear()
    run(svc, 2)
    assert len(store.saved) == 1
    assert store.load().last_seen[MAC1] == LastSeen("Example Buds")


def test_a_rename_in_windows_is_saved_once(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    scans = [scan(at(10, m), rd(MAC1, 80, False, at(10, m), "Renamed Buds")) for m in range(3)]
    run(make(store, scans), 3)
    assert len(store.saved) == 1
    assert store.load().last_seen[MAC1] == LastSeen("Renamed Buds", 80, at(9))


def test_a_tracked_device_without_any_record_gets_one(store):
    prepare(store, [MAC1])
    run(make(store, [one(MAC1, 60, False, at(10)), one(MAC1, 60, False, at(10, 1))]), 2)
    assert len(store.saved) == 1
    assert store.load().last_seen[MAC1] == LastSeen("Example Buds")


def test_cold_start_with_bluetooth_off_does_not_reject_the_record(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    svc = make(
        store,
        [
            scan(at(10), rd(MAC1, 90, False, at(10)), off=True),
            one(MAC1, 80, False, at(10, 1)),
        ],
    )
    first = svc.poll()
    assert first.state is S.BLUETOOTH_OFF and store.saved == []
    svc.close()
    assert store.load().last_seen[MAC1] == RECORD_80
    entry = svc.poll().tracked
    assert entry is not None and (entry.battery, entry.last_seen) == (80, at(9))


def test_seeding_runs_once_per_session(store):
    prepare(store, [MAC1], {MAC1: RECORD_80})
    svc = make(
        store,
        [
            one(MAC1, 80, False, at(10)),
            one(MAC1, 70, True, at(10, 1)),
            one(MAC1, 80, False, at(10, 2)),
        ],
    )
    snaps = [svc.poll() for _ in range(3)]
    assert snaps[0].tracked.last_seen == at(9)
    assert snaps[2].tracked.battery == 70 and snaps[2].tracked.last_seen == at(10, 1)


# --- 7.1 backend errors ---------------------------------------------------------------------


class ScriptedBackend:
    """Returns scans or raises exceptions from a list; repeats the last item."""

    def __init__(self, *items):
        self._items = list(items)

    def read(self):
        item = self._items.pop(0) if len(self._items) > 1 else self._items[0]
        if isinstance(item, Exception):
            raise item
        return item


def ticking_clock():
    times = iter(at(12, m) for m in range(60))
    return lambda: next(times)


def test_nothing_scanned_yet_keeps_no_state_and_records_the_error(store):
    svc = DeviceService(ScriptedBackend(BackendError("no enumerator")), store, ticking_clock())
    snap = svc.poll()
    assert snap.state is None and snap.devices == () and snap.updated_at is None
    assert snap.error == "no enumerator" and snap.error_since == at(12, 0)


def test_error_after_a_good_scan_keeps_the_previous_snapshot(store):
    prepare(store, [MAC1])
    good = one(MAC1, 84, True, at(10))
    svc = DeviceService(ScriptedBackend(good, BackendError("boom")), store, ticking_clock())
    before = svc.poll()
    after = svc.poll()
    assert after.state is S.LIVE and after.devices == before.devices
    assert after.updated_at == at(10) and after.error == "boom" and after.error_since == at(12, 0)
    assert before.error is None


def test_three_failures_log_one_warning_and_one_recovery(store, caplog):
    good = one(MAC1, 84, True, at(10))
    err = BackendError("boom")
    svc = DeviceService(ScriptedBackend(good, err, err, err, good), store, ticking_clock())
    with caplog.at_level(logging.DEBUG, logger="budbattery.service"):
        snaps = [svc.poll() for _ in range(5)]
    assert [s.error for s in snaps] == [None, "boom", "boom", "boom", None]
    assert [s.error_since for s in snaps] == [None] + [at(12, 0)] * 3 + [None]
    records = [r for r in caplog.records if r.name == "budbattery.service"]
    assert len([r for r in records if r.levelno == logging.WARNING]) == 1
    assert len([r for r in records if "recovered" in r.getMessage()]) == 1
    assert len([r for r in records if "failed again" in r.getMessage()]) == 2


def test_a_second_streak_logs_a_new_warning(store, caplog):
    good = one(MAC1, 84, True, at(10))
    err = BackendError("boom")
    svc = DeviceService(ScriptedBackend(err, good, err), store, ticking_clock())
    with caplog.at_level(logging.WARNING, logger="budbattery.service"):
        snaps = [svc.poll() for _ in range(3)]
    assert len([r for r in caplog.records if r.levelno == logging.WARNING]) == 2
    assert snaps[2].error_since == at(12, 1)


def test_state_transitions_are_logged_at_info(store, caplog):
    prepare(store, [MAC1])
    svc = make(store, [one(MAC1, 70, True, at(10)), one(MAC1, 70, False, at(10, 1))])
    with caplog.at_level(logging.INFO, logger="budbattery.service"):
        run(svc, 3)
    messages = [r.getMessage() for r in caplog.records]
    assert messages == ["tracked state None -> S1", "tracked state S1 -> S6"]


def test_other_exceptions_propagate(store):
    svc = DeviceService(ScriptedBackend(RuntimeError("bug")), store)
    with pytest.raises(RuntimeError):
        svc.poll()
    assert svc.snapshot.error is None


# --- 7.2 concurrency ------------------------------------------------------------------------


class BlockingBackend:
    def __init__(self, result: Scan) -> None:
        self.result = result
        self.entered = threading.Event()
        self.release = threading.Event()

    def read(self) -> Scan:
        self.entered.set()
        assert self.release.wait(5), "test never released read()"
        return self.result


def test_track_does_not_wait_for_a_running_scan(store):
    ts = at(10)
    backend = BlockingBackend(scan(ts, rd(MAC1, 80, True, ts), rd(MAC2, 60, False, ts)))
    svc = DeviceService(backend, store)
    results: dict[str, object] = {}
    poller = threading.Thread(target=lambda: results.update(poll=svc.poll()), daemon=True)
    poller.start()
    assert backend.entered.wait(5)

    tracker = threading.Thread(target=lambda: results.update(track=svc.track(MAC2)), daemon=True)
    tracker.start()
    tracker.join(5)
    try:
        assert not tracker.is_alive(), "track() waited for read()"
        assert results["track"].state is None  # no scan has finished yet
    finally:
        backend.release.set()
    poller.join(5)
    assert not poller.is_alive()
    after = results["poll"]
    assert after.state is S.DISCONNECTED and after.tracked.mac == MAC2
    assert after.tracked_macs == frozenset({MAC2})
    assert store.load().tracked == (MAC2,)


def test_close_and_poll_from_two_threads_do_not_raise(store):
    prepare(store, [MAC1])
    svc = make(store, [one(MAC1, 80 - i, True, at(10, i)) for i in range(30)])
    errors: list[BaseException] = []

    def hammer(fn):
        try:
            for _ in range(40):
                fn()
        except BaseException as exc:  # noqa: BLE001 - collected and asserted below
            errors.append(exc)

    threads = [
        threading.Thread(target=hammer, args=(f,), daemon=True) for f in (svc.poll, svc.close)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    assert not any(t.is_alive() for t in threads)
    assert errors == []


# --- 7.3 runtime constraints ----------------------------------------------------------------


def test_service_and_config_import_no_qt():
    code = (
        "import sys\n"
        "import budbattery.service, budbattery.config, budbattery.backend.device_events\n"
        "bad = sorted(m for m in sys.modules if m.split('.')[0].startswith(('PySide', 'Qt')))\n"
        "assert not bad, bad\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_service_with_a_locked_config_tracks_in_memory_and_leaves_the_file(tmp_path, monkeypatch):
    path = tmp_path / "budbattery" / "config.json"
    path.parent.mkdir()
    path.write_text('{"tracked": ["02:00:00:00:00:01"]}', encoding="utf-8")
    before = path.read_bytes()
    real = Path.read_text

    def locked(self, *args, **kwargs):
        raise PermissionError("locked")

    monkeypatch.setattr(Path, "read_text", locked)
    store = ConfigStore(path)
    svc = DeviceService(FakeBackend([one(MAC2, 60, False, at(10))]), store)
    monkeypatch.setattr(Path, "read_text", real)
    snap = svc.track(MAC2)
    assert snap.tracked_macs == frozenset({MAC2})
    assert svc.poll().state is S.DISCONNECTED
    assert path.read_bytes() == before


def test_track_during_a_running_poll_wins(store):
    """A poll whose read started before track(B) and ends after it shows B as tracked (06, 2.2)."""
    first = scan(at(10), rd(MAC1, 80, True, at(10)), rd(MAC2, 50, True, at(10), "Example Headset"))
    reading = threading.Event()
    release = threading.Event()

    class SlowBackend:
        def read(self):
            reading.set()
            assert release.wait(5)
            return first

    prepare(store, tracked=(MAC1,))
    svc = DeviceService(SlowBackend(), store, lambda: at(23, 59))
    result = []
    worker = threading.Thread(target=lambda: result.append(svc.poll()))
    worker.start()
    assert reading.wait(5)
    svc.track(MAC2)
    release.set()
    worker.join(5)
    assert result[0].tracked.mac == MAC2
    assert svc.snapshot.tracked.mac == MAC2


def test_snapshot_seq_increases_with_every_poll_and_track(store):
    s1 = one(MAC1, 80, True, at(10))
    prepare(store, tracked=(MAC1,))
    svc = make(store, [s1, s1])
    seqs = [svc.snapshot.seq, svc.poll().seq, svc.track(MAC2).seq, svc.poll().seq]
    assert all(a < b for a, b in zip(seqs, seqs[1:], strict=False))


# --- change 07: reminders in the service (spec reminder-rules, device-service) ----------------

TONE = frozenset({Action.TONE})
TOAST = frozenset({Action.TOAST})


def live(level, minute=0, mac=MAC1, connected=True):
    return one(mac, level, connected, at(10, minute))


def prep_reminders(store, tracked, reminders):
    """Write a config with reminder entries, then forget the saves it took."""
    store.save(Config(tracked=tuple(tracked), reminders=reminders))
    store.saved.clear()


def file_reminders(store):
    return store.load().reminders


def fired_at(snaps):
    return [s.reminder.threshold if s.reminder else None for s in snaps]


def test_config_from_before_reminders_gets_the_default_rule_without_a_save(store):
    prepare(store, [MAC1])
    before = store.path.read_text("utf-8")
    svc = make(store, [live(80)])
    assert store.saved == [] and store.path.read_text("utf-8") == before
    assert "reminders" not in before
    assert svc.snapshot.reminder is None
    svc2 = make(store, [live(10)])
    reminder = svc2.poll().reminder
    assert reminder is not None and (reminder.threshold, reminder.actions) == (15, TONE)
    assert reminder.tone is None


def test_all_rules_deleted_stays_empty_after_a_restart(store):
    prep_reminders(store, [MAC1], {MAC1: DeviceReminders(())})
    assert make(store, [live(5)]).poll().reminder is None
    svc = make(store, [live(5)])
    assert svc.poll().reminder is None
    svc.close()
    assert file_reminders(store)[MAC1] == DeviceReminders(())


def test_loading_a_pre_07_config_does_not_write_the_file(store):
    prepare(store, [MAC1])
    mtime = store.path.stat().st_mtime_ns
    make(store, [live(80)])
    assert store.path.stat().st_mtime_ns == mtime and store.saved == []


def test_reminder_only_in_its_own_poll(store):
    prepare(store, [MAC1])
    svc = make(store, [live(20, 0), live(15, 1), live(14, 2)])
    snaps = [svc.poll(), svc.poll(), svc.poll()]
    assert fired_at(snaps) == [None, 15, None]
    assert svc.snapshot.reminder is None


def test_a_superseded_poll_does_not_hand_out_the_reminder_again(store):
    # Code review finding 2: the stored snapshot never holds the one-off reminder, so neither a
    # superseded poll nor the snapshot property can return it a second time.
    prepare(store, [MAC1])
    backend = GatedBackend([live(20, 0), live(12, 1)])
    svc = DeviceService(backend, store)
    results: dict[str, Snapshot] = {}
    t1 = threading.Thread(target=lambda: results.update(old=svc.poll()), daemon=True)
    t1.start()
    assert backend.started[0].wait(5)
    t2 = threading.Thread(target=lambda: results.update(new=svc.poll()), daemon=True)
    t2.start()
    assert backend.started[1].wait(5)
    backend.gates[1].set()
    t2.join(5)
    backend.gates[0].set()
    t1.join(5)
    assert not t1.is_alive() and not t2.is_alive()
    assert results["new"].reminder is not None and results["new"].reminder.threshold == 15
    assert results["old"].reminder is None and results["old"].seq == results["new"].seq
    assert svc.snapshot.reminder is None


def test_the_reminder_carries_mac_level_and_floor(store):
    prepare(store, [MAC1])
    reminder = make(store, [live(12)]).poll().reminder
    assert reminder is not None
    assert (reminder.mac, reminder.level, reminder.floor) == (MAC1, 12, 0)
    assert reminder.follow_up is False and reminder.rearm_above == 15


def test_stale_value_does_not_fire(store):
    prepare(store, [])
    svc = make(store, [live(10, 0), scan(at(11, 5), rd(MAC1, 10, True, at(11, 5)))])
    assert svc.poll().reminder is None  # not tracked yet: the 10% value ages unnoticed
    svc.track(MAC1)
    snap = svc.poll()
    assert snap.state is S.STALE and snap.reminder is None


def test_disconnected_value_does_not_fire(store):
    prepare(store, [MAC1])
    snap = make(store, [live(10, 0, connected=False)]).poll()
    assert snap.state is S.DISCONNECTED and snap.reminder is None


def test_level_not_confirmed_yet_does_not_fire(store):
    prepare(store, [MAC1])
    snap = make(store, [live(None, 0)]).poll()
    assert snap.state is S.NO_LEVEL and snap.reminder is None


def test_untracked_device_low_does_not_fire(store):
    prepare(store, [MAC1])
    both = scan(at(10), rd(MAC1, 80, True, at(10)), rd(MAC2, 5, True, at(10)))
    assert make(store, [both]).poll().reminder is None


def test_nothing_tracked_never_fires(store):
    snap = make(store, [live(5)]).poll()
    assert snap.state is S.NOTHING_TRACKED and snap.reminder is None
    assert store.saved == []


def test_a_failed_poll_holds_no_reminder_and_keeps_the_state(store):
    prepare(store, [MAC1])
    svc = DeviceService(
        ScriptedBackend(live(10), BackendError("x"), live(10, 2)), store, ticking_clock()
    )
    assert svc.poll().reminder is not None
    failed = svc.poll()
    assert failed.error == "x" and failed.reminder is None
    assert svc.poll().reminder is None  # the rule stays fired


def test_a_failed_poll_before_the_first_scan_does_not_evaluate(store):
    prepare(store, [MAC1])
    svc = DeviceService(ScriptedBackend(BackendError("x"), live(10)), store, ticking_clock())
    assert svc.poll().reminder is None and store.saved == []
    assert svc.poll().reminder is not None


def test_restart_while_low_does_not_repeat_the_reminder(store):
    prepare(store, [MAC1])
    assert make(store, [live(12)]).poll().reminder is not None
    svc = make(store, [live(12, 5)])
    assert svc.poll().reminder is None


def test_restart_after_charging_rearms_the_rule(store):
    prepare(store, [MAC1])
    first = make(store, [live(12)])
    assert first.poll().reminder is not None
    second = make(store, [live(90, 5), live(14, 6)])
    assert second.poll().reminder is None
    assert second.poll().reminder is not None


def test_a_poll_that_fires_saves_once_and_a_poll_that_changes_nothing_saves_nothing(store):
    prepare(store, [MAC1])
    svc = make(store, [live(20, 0), live(20, 1), live(12, 2), live(12, 3), live(12, 4)])
    svc.poll()
    assert len(store.saved) == 1  # the first live value is saved as the record
    store.saved.clear()
    svc.poll()
    assert store.saved == []
    svc.poll()  # fires and the value changed: one save for both
    assert len(store.saved) == 1
    assert store.saved[0].reminders[MAC1].fired == {15}
    store.saved.clear()
    run(svc, 2)
    assert store.saved == []


def test_a_fire_without_a_value_change_saves_the_fired_flag(store):
    prepare(store, [MAC1])
    svc = make(store, [live(12, 0), live(12, 1)])
    svc.poll()
    assert file_reminders(store)[MAC1].fired == {15}
    store.saved.clear()
    svc.poll()
    assert store.saved == []


def test_rearming_is_saved(store):
    prepare(store, [MAC1])
    svc = make(store, [live(12, 0), live(40, 1)])
    svc.poll()
    svc.poll()
    assert file_reminders(store)[MAC1].fired == frozenset()


def test_only_the_lowest_crossed_rule_fires(store):
    rules = DeviceReminders((Rule(40, TOAST), Rule(15, TONE)))
    prep_reminders(store, [MAC1], {MAC1: rules})
    svc = make(store, [live(45, 0), live(10, 1)])
    assert fired_at([svc.poll(), svc.poll()]) == [None, 15]


# -- track ----------------------------------------------------------------------------------


def test_first_device_tracked_saves_the_default_rule(store):
    svc = make(store, [live(80)])
    snap = svc.track(MAC1)
    assert snap.reminder is None
    assert file_reminders(store)[MAC1] == DeviceReminders(DEFAULT_RULES)


def test_switch_back_restores_the_rules(store):
    rules = DeviceReminders((Rule(30, TOAST),))
    prep_reminders(store, [MAC1], {MAC1: rules})
    svc = make(store, [live(80)])
    svc.track(MAC2)
    assert file_reminders(store)[MAC1] == rules
    assert file_reminders(store)[MAC2] == DeviceReminders(DEFAULT_RULES)
    svc.track(MAC1)
    assert file_reminders(store)[MAC1] == rules
    assert file_reminders(store)[MAC2] == DeviceReminders(DEFAULT_RULES)


def test_fresh_judgment_after_tracking(store):
    marked = DeviceReminders(DEFAULT_RULES, frozenset({15}))
    prep_reminders(store, [MAC1], {MAC1: marked, MAC2: marked})
    svc = make(store, [live(10, 0, MAC2)])
    snap = svc.track(MAC2)
    assert snap.reminder is None
    assert file_reminders(store)[MAC2].fired == frozenset()
    reminder = svc.poll().reminder
    assert reminder is not None and (reminder.mac, reminder.threshold) == (MAC2, 15)


def test_tracking_clears_the_follow_up_of_the_new_device_only(store):
    fu = FollowUp(7, 15, TONE, None)
    prep_reminders(
        store,
        [MAC1],
        {
            MAC1: DeviceReminders(DEFAULT_RULES, frozenset({15}), fu),
            MAC2: DeviceReminders(DEFAULT_RULES, frozenset({15}), fu),
        },
    )
    make(store, [live(80)]).track(MAC2)
    entries = file_reminders(store)
    assert entries[MAC2].follow_up is None and entries[MAC2].fired == frozenset()
    assert entries[MAC1].follow_up == fu and entries[MAC1].fired == {15}


def test_re_tracking_the_same_device_changes_nothing(store):
    fu = FollowUp(7, 15, TONE, None)
    state = DeviceReminders(DEFAULT_RULES, frozenset({15}), fu)
    prep_reminders(store, [MAC1], {MAC1: state})
    snap = make(store, [live(80)]).track(MAC1)
    assert snap.reminder is None
    assert file_reminders(store)[MAC1] == state


# -- remind_again ---------------------------------------------------------------------------


def _fired_service(store, level=15, extra=()):
    prepare(store, [MAC1])
    svc = make(store, [live(level, 0), *extra])
    reminder = svc.poll().reminder
    assert reminder is not None
    return svc, reminder


def test_remind_again_saves_the_follow_up_and_a_new_service_loads_it(store):
    svc, reminder = _fired_service(store)
    store.saved.clear()
    assert svc.remind_again(reminder, 7) is True
    assert len(store.saved) == 1
    expected = FollowUp(7, 15, TONE, None)
    assert file_reminders(store)[MAC1].follow_up == expected
    assert file_reminders(store)[MAC1].fired == {15}


def test_remind_again_publishes_no_snapshot(store):
    svc, reminder = _fired_service(store)
    seq = svc.snapshot.seq
    svc.remind_again(reminder, 7)
    assert svc.snapshot.seq == seq


def test_remind_again_after_the_device_was_switched_is_ignored(store, caplog):
    svc, reminder = _fired_service(store)
    svc.track(MAC2)
    store.saved.clear()
    with caplog.at_level(logging.INFO, logger="budbattery.service"):
        assert svc.remind_again(reminder, 7) is False
    assert store.saved == []
    assert file_reminders(store)[MAC1].follow_up is None
    assert file_reminders(store)[MAC2].follow_up is None
    assert any("remind-again" in r.getMessage() for r in caplog.records)


@pytest.mark.parametrize("n", [0, 15, 16, -3, True, 7.0])
def test_remind_again_with_a_bad_level_raises_and_changes_nothing(store, n):
    svc, reminder = _fired_service(store)
    store.saved.clear()
    with pytest.raises(ValueError):
        svc.remind_again(reminder, n)
    assert store.saved == [] and file_reminders(store)[MAC1].follow_up is None


def test_a_follow_up_survives_a_restart_while_the_device_stays_connected(store):
    svc, reminder = _fired_service(store)
    svc.remind_again(reminder, 7)
    restarted = make(store, [live(12, 5)])
    assert restarted.poll().reminder is None
    assert file_reminders(store)[MAC1].follow_up == FollowUp(7, 15, TONE, None)


def test_the_follow_up_fires_through_poll(store):
    svc, reminder = _fired_service(store, 15, extra=[live(9, 1), live(7, 2), live(6, 3)])
    svc.remind_again(reminder, 7)
    assert fired_at([svc.poll(), svc.poll(), svc.poll()]) == [None, 7, None]
    assert file_reminders(store)[MAC1].follow_up is None
    assert file_reminders(store)[MAC1].fired == {15}


def test_the_follow_up_reminder_is_marked_and_keeps_rearm_above(store):
    svc, reminder = _fired_service(store, 15, extra=[live(7, 1)])
    svc.remind_again(reminder, 7)
    follow = svc.poll().reminder
    assert follow is not None and follow.follow_up is True and follow.rearm_above == 15
    assert (follow.threshold, follow.level, follow.actions) == (7, 7, TONE)


def test_a_follow_up_is_dropped_when_the_device_disconnects(store):
    svc, reminder = _fired_service(store, 15, extra=[live(9, 1, connected=False), live(5, 2)])
    svc.remind_again(reminder, 7)
    svc.poll()
    assert file_reminders(store)[MAC1].follow_up is None
    assert svc.poll().reminder is None  # nothing left to fire, the 15% rule stays fired


def test_a_follow_up_is_dropped_when_the_device_is_charged(store):
    svc, reminder = _fired_service(store, 15, extra=[live(30, 1)])
    svc.remind_again(reminder, 7)
    svc.poll()
    entry = file_reminders(store)[MAC1]
    assert entry.follow_up is None and entry.fired == frozenset()


# -- remind_again_after (change 08, ADR 0026, spec reminder-rules "timed follow-up") ----------


class Clock:
    """A settable clock for the service."""

    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def _timed_service(store, scans, rules=None):
    """A service whose first poll (live 14%) fired the 15% rule, plus its clock and reminder."""
    if rules is None:
        prepare(store, [MAC1])
    else:
        prep_reminders(store, [MAC1], {MAC1: rules})
    clock = Clock(at(10, 0))
    svc = make(store, [live(14, 0), *scans], clock=clock)
    reminder = svc.poll().reminder
    assert reminder is not None
    return svc, reminder, clock


def test_remind_again_after_sets_a_due_time_and_saves_nothing(store):
    svc, reminder, clock = _timed_service(store, [])
    store.saved.clear()
    seq = svc.snapshot.seq
    assert svc.remind_again_after(reminder, 10) == at(10, 10)
    assert store.saved == [] and svc.snapshot.seq == seq
    assert file_reminders(store)[MAC1].follow_up is None


def test_remind_again_after_replaces_a_level_follow_up_with_one_save(store, caplog):
    svc, reminder, clock = _timed_service(store, [])
    svc.remind_again(reminder, 7)
    store.saved.clear()
    with caplog.at_level(logging.INFO, logger="budbattery.service"):
        assert svc.remind_again_after(reminder, 5) == at(10, 5)
    assert len(store.saved) == 1 and store.saved[0].reminders[MAC1].follow_up is None
    assert file_reminders(store)[MAC1].follow_up is None
    assert file_reminders(store)[MAC1].fired == {15}
    assert any("follow-up set after 5 min" in r.getMessage() for r in caplog.records)


def test_a_level_request_clears_a_timed_follow_up(store):
    svc, reminder, clock = _timed_service(store, [live(12, 11)])
    svc.remind_again_after(reminder, 10)
    assert svc.remind_again(reminder, 5) is True
    clock.now = at(10, 20)
    assert svc.poll().reminder is None  # the timed one is gone, the level one (5%) not reached
    assert file_reminders(store)[MAC1].follow_up == FollowUp(5, 15, TONE, None)


@pytest.mark.parametrize("minutes", [0, 61, -1, True, 5.0])
def test_remind_again_after_out_of_range_raises_and_changes_nothing(store, minutes):
    svc, reminder, clock = _timed_service(store, [live(12, 11)])
    svc.remind_again(reminder, 7)
    store.saved.clear()
    with pytest.raises(ValueError):
        svc.remind_again_after(reminder, minutes)
    assert store.saved == [] and file_reminders(store)[MAC1].follow_up is not None
    clock.now = at(10, 30)
    assert svc.poll().reminder is None  # no timed follow-up was set; 12% is above the level one


def test_remind_again_after_for_another_device_returns_none(store, caplog):
    svc, reminder, clock = _timed_service(store, [live(12, 11, MAC2)])
    svc.track(MAC2)
    store.saved.clear()
    with caplog.at_level(logging.INFO, logger="budbattery.service"):
        assert svc.remind_again_after(reminder, 5) is None
    assert store.saved == []
    assert any("remind-again" in r.getMessage() for r in caplog.records)
    clock.now = at(10, 30)
    snap = svc.poll()  # MAC2's own rule fires (judged afresh), not a timed follow-up
    assert snap.reminder is None or snap.reminder.after_min is None


def test_timed_follow_up_fires_once_when_due_and_still_low(store, caplog):
    svc, reminder, clock = _timed_service(store, [live(12, 5), live(12, 11), live(12, 12)])
    svc.remind_again_after(reminder, 10)
    clock.now = at(10, 11)
    with caplog.at_level(logging.INFO, logger="budbattery.service"):
        snap = svc.poll()
    fired = snap.reminder
    assert fired is not None
    assert (fired.after_min, fired.follow_up, fired.threshold, fired.level) == (10, True, 15, 12)
    assert fired.actions == TONE
    messages = [r.getMessage() for r in caplog.records]
    assert "timed follow-up after 10 min fired at level 12%" in messages
    assert any(m.startswith("reminder fired: threshold 15% at level 12%") for m in messages)
    assert svc.poll().reminder is None


def test_timed_follow_up_not_yet_due_is_kept(store):
    svc, reminder, clock = _timed_service(store, [live(12, 9), live(12, 11)])
    svc.remind_again_after(reminder, 10)
    clock.now = at(10, 9)
    assert svc.poll().reminder is None
    clock.now = at(10, 10)
    assert svc.poll().reminder is not None


def test_timed_follow_up_due_without_a_level_fires_at_the_next_live_poll(store):
    scans = [live(None, 11), live(12, 12)]
    svc, reminder, clock = _timed_service(store, scans)
    svc.remind_again_after(reminder, 10)
    clock.now = at(10, 11)
    assert svc.poll().reminder is None
    clock.now = at(10, 12)
    assert svc.poll().reminder is not None


def test_timed_follow_up_is_dropped_when_charged(store, caplog):
    svc, reminder, clock = _timed_service(store, [live(30, 5), live(12, 11)])
    svc.remind_again_after(reminder, 10)
    with caplog.at_level(logging.INFO, logger="budbattery.service"):
        svc.poll()
    assert "timed follow-up after 10 min dropped without firing" in [
        r.getMessage() for r in caplog.records
    ]
    clock.now = at(10, 11)
    # The 15% rule re-armed at 30% and fires again at 12%: a plain rule reminder, not the timed one.
    later = svc.poll().reminder
    assert later is not None and later.after_min is None and later.follow_up is False


def test_timed_follow_up_is_dropped_when_disconnected(store):
    scans = [live(12, 5, connected=False), live(12, 11)]
    svc, reminder, clock = _timed_service(store, scans)
    svc.remind_again_after(reminder, 10)
    svc.poll()
    clock.now = at(10, 11)
    after = svc.poll().reminder  # the 15% rule fired at 14% and stays fired: nothing comes
    assert after is None


def test_a_later_reminder_fires_instead_and_the_timed_follow_up_is_gone(store, caplog):
    rules = DeviceReminders((Rule(15, TONE), Rule(10, TOAST)))
    svc, reminder, clock = _timed_service(store, [live(9, 5), live(9, 11)], rules)
    svc.remind_again_after(reminder, 10)
    clock.now = at(10, 5)
    with caplog.at_level(logging.INFO, logger="budbattery.service"):
        later = svc.poll().reminder
    assert later is not None and (later.threshold, later.after_min) == (10, None)
    assert later.actions == TOAST
    assert "timed follow-up after 10 min dropped without firing" in [
        r.getMessage() for r in caplog.records
    ]
    clock.now = at(10, 11)
    assert svc.poll().reminder is None


def test_a_timed_follow_up_does_not_survive_a_restart(store):
    svc, reminder, clock = _timed_service(store, [])
    svc.remind_again_after(reminder, 1)
    svc.close()
    restarted = make(store, [live(12, 5)], clock=Clock(at(10, 30)))
    assert restarted.poll().reminder is None


def test_tracking_another_device_and_back_drops_the_timed_follow_up(store):
    scans = [live(80, 1, MAC2), live(12, 12)]
    svc, reminder, clock = _timed_service(store, scans)
    svc.remind_again_after(reminder, 10)
    svc.track(MAC2)
    svc.track(MAC1)
    clock.now = at(10, 11)
    snap = svc.poll()
    assert snap.reminder is None or snap.reminder.after_min is None


def test_close_keeps_the_timed_follow_up_for_a_cancelled_session_end(store):
    svc, reminder, clock = _timed_service(store, [live(12, 11)])
    svc.remind_again_after(reminder, 1)
    svc.close()  # Windows announced a logoff; the user cancelled it and the app keeps running
    clock.now = at(10, 11)
    fired = svc.poll().reminder
    assert fired is not None and (fired.after_min, fired.follow_up) == (1, True)


def test_service_does_not_load_qt():
    code = (
        "import budbattery.service, sys; "
        "assert not any(m.startswith('PySide6') for m in sys.modules)"
    )
    assert subprocess.run([sys.executable, "-I", "-c", code]).returncode == 0


# -- edit_rules (change 09, design D2) -----------------------------------------------------------


def test_an_added_rule_is_saved_and_in_the_returned_snapshot(store):
    prepare(store, [MAC1])
    svc = make(store, [live(80)])
    svc.poll()
    store.saved.clear()
    new = Rule(40, TOAST)
    snap = svc.edit_rules(MAC1, RuleEdit(None, new))
    assert snap is not None and snap.rules == (*DEFAULT_RULES, new)
    assert len(store.saved) == 1
    assert file_reminders(store)[MAC1].rules == (*DEFAULT_RULES, new)
    assert svc.snapshot == snap and snap.seq > 0


def test_an_edit_for_an_untracked_mac_changes_nothing(store, caplog):
    prepare(store, [MAC1])
    svc = make(store, [live(80)])
    svc.poll()
    store.saved.clear()
    with caplog.at_level(logging.INFO, logger="budbattery.service"):
        assert svc.edit_rules(MAC2, RuleEdit(None, Rule(40, TONE))) is None
    assert store.saved == [] and svc.snapshot.rules == DEFAULT_RULES
    assert "not the tracked device" in caplog.text


def test_an_edit_with_nothing_tracked_returns_none(store):
    prepare(store)
    svc = make(store, [live(80)])
    assert svc.edit_rules(MAC1, RuleEdit(None, Rule(40, TONE))) is None
    assert store.saved == []


def test_a_conflicting_edit_raises_and_changes_nothing(store):
    prepare(store, [MAC1])
    svc = make(store, [live(80)])
    svc.poll()
    store.saved.clear()
    before = svc.snapshot
    with pytest.raises(ValueError):
        svc.edit_rules(MAC1, RuleEdit(None, Rule(15, TOAST)))
    assert store.saved == [] and svc.snapshot == before


def _timed_after_remind(store, scans, extra_rules=()):
    rules = DeviceReminders((*DEFAULT_RULES, *extra_rules))
    svc, reminder, clock = _timed_service(store, scans, rules)
    svc.remind_again_after(reminder, 10)
    return svc, clock


def test_removing_the_rule_drops_the_timed_follow_up(store, caplog):
    svc, clock = _timed_after_remind(store, [live(12, 11), live(12, 12)], (Rule(40, TONE),))
    with caplog.at_level(logging.INFO, logger="budbattery.service"):
        assert svc.edit_rules(MAC1, RuleEdit(15, None)) is not None
    assert "timed follow-up after 10 min dropped: its rule was removed" in caplog.text
    clock.now = at(10, 11)
    assert svc.poll().reminder is None  # the timed follow-up is gone and the 15% rule too


def test_adding_another_rule_keeps_the_timed_follow_up(store):
    svc, clock = _timed_after_remind(store, [live(12, 11)])
    svc.edit_rules(MAC1, RuleEdit(None, Rule(10, TOAST)))  # below the live 12%: stays armed
    clock.now = at(10, 11)
    reminder = svc.poll().reminder
    assert reminder is not None and reminder.after_min == 10


def test_a_level_follow_up_is_dropped_with_its_rule(store, caplog):
    svc, reminder = _fired_service(store)
    svc.remind_again(reminder, 7)
    with caplog.at_level(logging.INFO, logger="budbattery.service"):
        svc.edit_rules(MAC1, RuleEdit(15, None))
    assert "follow-up at 7% dropped: its rule was removed" in caplog.text
    assert file_reminders(store)[MAC1].follow_up is None


def test_a_fired_rule_whose_tone_changed_does_not_fire_again(store):
    prepare(store, [MAC1])
    svc = make(store, [live(14, 0), live(12, 1)])
    assert svc.poll().reminder is not None
    svc.edit_rules(MAC1, RuleEdit(15, Rule(15, TONE, "marimba")))
    assert svc.poll().reminder is None
    assert file_reminders(store)[MAC1].fired == {15}


def test_a_rule_changed_to_a_new_level_fires_at_the_next_poll(store):
    prepare(store, [MAC1])
    svc = make(store, [live(14, 0), live(12, 1)])
    assert svc.poll().reminder is not None
    svc.edit_rules(MAC1, RuleEdit(15, Rule(20, TONE)))
    reminder = svc.poll().reminder
    assert reminder is not None and reminder.threshold == 20


def test_a_rule_added_above_the_live_level_fires_at_the_next_poll(store):
    prepare(store, [MAC1])
    svc = make(store, [live(35, 0), live(35, 1)])
    assert svc.poll().reminder is None
    svc.edit_rules(MAC1, RuleEdit(None, Rule(40, frozenset({Action.DIALOG}))))
    reminder = svc.poll().reminder
    assert reminder is not None and reminder.threshold == 40


def test_snapshot_rules_before_the_first_scan(store):
    prep_reminders(store, [MAC1], {MAC1: DeviceReminders((Rule(30, TOAST),))})
    assert make(store, [live(80)]).snapshot.rules == (Rule(30, TOAST),)
    prepare(store, [MAC1])
    assert make(store, [live(80)]).snapshot.rules == DEFAULT_RULES


def test_snapshot_rules_with_nothing_tracked_is_empty(store):
    prepare(store)
    svc = make(store, [live(80)])
    assert svc.snapshot.rules == () and svc.poll().rules == ()


def test_snapshot_rules_for_a_device_without_an_entry_is_the_default(store):
    prepare(store, [MAC1])
    svc = make(store, [live(80)])
    assert svc.poll().rules == DEFAULT_RULES


# -- remind again needs its rule (change 09, spec reminder-rules) -------------------------------


def test_remind_again_is_refused_after_its_rule_was_deleted(store, caplog):
    svc, reminder = _fired_service(store)
    svc.edit_rules(MAC1, RuleEdit(15, None))
    store.saved.clear()
    with caplog.at_level(logging.INFO, logger="budbattery.service"):
        assert svc.remind_again(reminder, 10) is False
    assert store.saved == [] and file_reminders(store)[MAC1].follow_up is None
    assert any("the 15% rule no longer exists" in r.getMessage() for r in caplog.records)


def test_remind_again_after_is_refused_after_its_rule_moved(store, caplog):
    svc, reminder, clock = _timed_service(store, [live(14, 20)])
    svc.edit_rules(MAC1, RuleEdit(15, Rule(20, TONE)))
    store.saved.clear()
    with caplog.at_level(logging.INFO, logger="budbattery.service"):
        assert svc.remind_again_after(reminder, 5) is None
    assert store.saved == []
    assert any("the 15% rule no longer exists" in r.getMessage() for r in caplog.records)
    clock.now = at(10, 30)
    fired = svc.poll().reminder
    assert fired is None or fired.after_min is None


def test_a_follow_up_reminder_can_remind_again_while_its_rule_exists(store):
    svc, reminder = _fired_service(store, 15, extra=[live(7, 1)])
    svc.remind_again(reminder, 7)
    follow = svc.poll().reminder
    assert follow is not None and follow.follow_up
    assert svc.remind_again(follow, 3) is True
    assert svc.remind_again_after(follow, 5) is not None
    svc.edit_rules(MAC1, RuleEdit(15, None))
    assert svc.remind_again(follow, 3) is False
    assert svc.remind_again_after(follow, 5) is None


# --- change 10: app-wide settings -----------------------------------------------------------


def test_the_loaded_settings_are_returned(store):
    store.save(Config(settings=Settings(60, "dark")))
    assert make(store, [one(MAC1, 70, True, at(10))]).settings == Settings(60, "dark")


def test_set_settings_saves_once_and_keeps_the_rest(store):
    rules = (Rule(30, frozenset({Action.TONE}), None),)
    record = LastSeen("Example Buds", 80, at(9))
    store.save(
        Config(
            tracked=(MAC1,),
            last_seen={MAC1: record},
            reminders={MAC1: DeviceReminders(rules)},
        )
    )
    store.saved.clear()
    svc = make(store, [one(MAC1, 80, False, at(10))])
    svc.set_settings(Settings(15, "light"))
    assert len(store.saved) == 1
    assert svc.settings == Settings(15, "light")
    loaded = store.load()
    assert loaded.settings == Settings(15, "light")
    assert loaded.tracked == (MAC1,)
    assert loaded.last_seen[MAC1] == record
    assert loaded.reminders[MAC1].rules == rules


def test_the_same_settings_save_nothing(store):
    svc = make(store, [one(MAC1, 70, True, at(10))])
    svc.set_settings(Settings())
    svc.set_settings(Settings(30, "system"))
    assert store.saved == []


def test_a_failing_settings_save_is_logged_and_the_value_stays(store, monkeypatch, caplog):
    def failing(self, config):
        logging.getLogger("budbattery.config").error("could not save")
        return False

    monkeypatch.setattr(ConfigStore, "save", failing)
    svc = make(store, [one(MAC1, 70, True, at(10))])
    with caplog.at_level(logging.ERROR):
        svc.set_settings(Settings(60, "dark"))
    assert svc.settings == Settings(60, "dark")
    assert any("could not save" in r.getMessage() for r in caplog.records)
