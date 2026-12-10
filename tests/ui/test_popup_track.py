"""PopupController.track: which selections are forwarded (change 06, design D2)."""

from datetime import UTC, datetime, timedelta

from budbattery.service import DeviceEntry, Snapshot, TrackedState
from budbattery.ui.popup import PopupController

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
MAC1 = "02:00:00:00:00:01"
MAC2 = "02:00:00:00:00:02"


def entry(mac, name, tracked):
    return DeviceEntry(
        mac=mac, name=name, connected=True, battery=50, live=True, stale=False,
        tracked=tracked, last_seen=None,
    )  # fmt: skip


def snapshot(tracked_mac=MAC1):
    a = entry(MAC1, "Example Buds", tracked_mac == MAC1)
    b = entry(MAC2, "Example Headset", tracked_mac == MAC2)
    return Snapshot(
        state=TrackedState.LIVE, tracked=a if tracked_mac == MAC1 else b, devices=(a, b),
        tracked_macs=frozenset({tracked_mac}),
        bluetooth_off=False, updated_at=NOW - timedelta(seconds=1), error=None, error_since=None,
    )  # fmt: skip


def make(qapp):
    c = PopupController(interval_s=30, clock=lambda: NOW)
    sent = []
    c.trackRequested.connect(sent.append)
    return c, sent


def test_a_listed_other_device_is_forwarded_once(qapp):
    c, sent = make(qapp)
    c.on_snapshot(snapshot())
    c.track(MAC2)
    assert sent == [MAC2]


def test_the_tracked_device_is_not_forwarded(qapp):
    c, sent = make(qapp)
    c.on_snapshot(snapshot())
    c.track(MAC1)
    assert sent == []


def test_an_unlisted_device_is_not_forwarded(qapp):
    c, sent = make(qapp)
    c.on_snapshot(snapshot())
    c.track("02:00:00:00:00:09")
    assert sent == []


def test_nothing_is_forwarded_before_the_first_snapshot(qapp):
    c, sent = make(qapp)
    c.track(MAC2)
    assert sent == []


def test_two_quick_requests_for_the_same_device_emit_once(qapp):
    c, sent = make(qapp)
    c.on_snapshot(snapshot())
    c.track(MAC2)
    c.track(MAC2)
    assert sent == [MAC2]


def test_choosing_back_the_shown_tracked_device_before_a_new_snapshot_emits_both(qapp):
    c, sent = make(qapp)
    c.on_snapshot(snapshot())
    c.track(MAC2)
    c.track(MAC1)
    assert sent == [MAC2, MAC1]


def test_after_the_new_snapshot_arrives_requests_compare_with_it(qapp):
    c, sent = make(qapp)
    c.on_snapshot(snapshot())
    c.track(MAC2)
    c.on_snapshot(snapshot(MAC2))
    c.track(MAC2)
    assert sent == [MAC2]
    c.track(MAC1)
    assert sent == [MAC2, MAC1]
