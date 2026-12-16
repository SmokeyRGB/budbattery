"""Snapshot -> popup view (change 05, spec tray-popup)."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from budbattery.service import DeviceEntry, Snapshot, TrackedState
from budbattery.ui.popup_view import format_age, popup_view, view_to_dict

MAC1 = "02:00:00:00:00:01"
MAC2 = "02:00:00:00:00:02"
MAC3 = "02:00:00:00:00:03"
MAC4 = "02:00:00:00:00:04"
NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


def entry(
    mac=MAC1,
    name="Example Buds",
    connected=True,
    battery=84,
    stale=False,
    tracked=False,
    last_seen=None,
):
    return DeviceEntry(
        mac=mac,
        name=name,
        connected=connected,
        battery=battery,
        live=connected and battery is not None,
        stale=stale,
        tracked=tracked,
        last_seen=last_seen,
    )


def snap(state, tracked=None, devices=(), *, updated_ago=20, error=None):
    return Snapshot(
        state=state,
        tracked=tracked,
        devices=tuple(devices),
        tracked_macs=frozenset({tracked.mac}) if tracked is not None else frozenset(),
        bluetooth_off=state is TrackedState.BLUETOOTH_OFF,
        updated_at=NOW - timedelta(seconds=updated_ago) if updated_ago is not None else None,
        error=error,
        error_since=NOW if error else None,
    )


def view(snapshot, *, failing=False, interval_s=30):
    return popup_view(snapshot, failing=failing, now=NOW, interval_s=interval_s)


# --- relative times ---


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        (0, "0 s"),
        (59, "59 s"),
        (60, "1 min"),
        (3599, "59 min"),
        (3600, "1 h"),
        (86399, "23 h"),
        (86400, "1 d"),
        (59.9, "59 s"),
        (-5, "0 s"),
    ],
)
def test_format_age(seconds, text):
    assert format_age(seconds) == text


# --- card per state ---


def test_s1_live_healthy():
    e = entry(tracked=True)
    v = view(snap(TrackedState.LIVE, e, [e]))
    c = v.card
    assert v.kind == "state" and v.state == "S1"
    assert (c.icon, c.headline, c.percent_text, c.level) == (
        "headphones",
        "Example Buds",
        "84%",
        84,
    )
    assert c.status == "healthy" and c.updated_text == "Updated 20 s ago" and c.hint == ""
    assert not c.muted


def test_s1_status_warning_at_25():
    e = entry(battery=25, tracked=True)
    c = view(snap(TrackedState.LIVE, e, [e])).card
    assert c.status == "warning" and c.percent_text == "25%"


def test_s2_no_level():
    e = entry(battery=None, tracked=True)
    c = view(snap(TrackedState.NO_LEVEL, e, [e])).card
    assert c.headline == "No battery level yet"
    assert c.hint.startswith("Your device is connected but hasn't reported its battery.")
    assert "hands-free calling" in c.hint
    assert c.percent_text == "" and c.level is None and c.status == ""


def test_s3_nothing_tracked_nothing_connected():
    e = entry(connected=False, battery=None)
    c = view(snap(TrackedState.NOTHING_TRACKED, None, [e])).card
    assert c.headline == "No device tracked"
    assert c.hint == "Pick a device from the list to see its battery here."
    assert c.extra_hint == "Connect a device to see its live level"


def test_s3_nothing_tracked_one_connected():
    e = entry()
    c = view(snap(TrackedState.NOTHING_TRACKED, None, [e])).card
    assert c.extra_hint == ""


def test_s4_stale():
    e = entry(battery=68, stale=True, tracked=True)
    c = view(snap(TrackedState.STALE, e, [e])).card
    assert c.headline == "Example Buds" and c.percent_text == "68%"
    assert c.hint == "Battery data may be outdated" and c.updated_text == ""
    assert c.status == "healthy"


def test_s5_no_devices():
    v = view(snap(TrackedState.NO_DEVICES))
    assert v.card.icon == "search_off"
    assert v.card.headline == "No Bluetooth devices found"
    assert v.card.hint == (
        "Pair a headset or earbuds in Windows Bluetooth settings, then it will appear here."
    )
    assert v.show_list is False


def test_s6_with_last_seen_time():
    e = entry(connected=False, battery=90, tracked=True, last_seen=NOW - timedelta(hours=3))
    c = view(snap(TrackedState.DISCONNECTED, e, [e])).card
    assert c.icon == "bluetooth_disabled"
    assert c.headline == "Example Buds"
    assert c.status_line == "Not connected \u00b7 Last seen 3 h ago: 90%"
    assert c.hint == "" and c.percent_text == "" and c.level == 90
    assert c.status == "disconnected" and c.muted


def test_s6_without_last_seen_time():
    e = entry(connected=False, battery=90, tracked=True)
    c = view(snap(TrackedState.DISCONNECTED, e, [e])).card
    assert c.headline == "Example Buds"
    assert c.status_line == "Not connected \u00b7 Last seen: 90%"
    assert c.hint == "" and c.percent_text == ""


def test_s6_without_value():
    e = entry(connected=False, battery=None, tracked=True)
    c = view(snap(TrackedState.DISCONNECTED, e, [e])).card
    assert c.headline == "Example Buds" and c.status_line == "Not connected"
    assert c.hint == "" and c.percent_text == "" and c.level is None
    assert c.status == "disconnected"


def test_s6_with_a_long_name_keeps_the_name_alone_in_the_headline():
    name = "Example Wireless Noise Cancelling Headphones Pro Max Ultra 2"
    e = entry(
        name=name, connected=False, battery=40, tracked=True, last_seen=NOW - timedelta(minutes=5)
    )
    c = view(snap(TrackedState.DISCONNECTED, e, [e])).card
    assert c.headline == name
    assert c.status_line == "Not connected \u00b7 Last seen 5 min ago: 40%"


def test_s7_not_found():
    e = entry(connected=False, battery=None, tracked=True)
    c = view(snap(TrackedState.NOT_FOUND, e, [entry(MAC2, "Example Speaker")])).card
    assert c.icon == "search_off" and c.headline == "Example Buds"
    assert c.status_line == "Not found"
    assert c.hint == (
        "Windows no longer lists this device. It stays tracked until you pick another one."
    )
    assert "not found" not in c.headline


def test_s8_bluetooth_off():
    e = entry(connected=False, tracked=True)
    v = view(snap(TrackedState.BLUETOOTH_OFF, e, [e]))
    assert v.card.icon == "bluetooth_disabled" and v.card.headline == "Bluetooth is off"
    assert v.card.hint == "Turn on Bluetooth in Windows to see your device's battery."
    assert v.show_list is False


# --- before the first scan and errors ---


def test_before_first_scan():
    v = view(None)
    assert (v.kind, v.card, v.show_list, v.error_banner) == ("looking", None, False, "")
    assert view(snap(None, updated_ago=None)).kind == "looking"


def test_error_after_success_keeps_card_and_list():
    e = entry(tracked=True)
    v = view(snap(TrackedState.LIVE, e, [e], updated_ago=120, error="boom"))
    assert v.kind == "state" and v.card is not None and v.show_list
    assert v.error_banner == "Can't read Bluetooth devices right now"
    assert v.error_detail == "Showing the last reading from 2 min ago."
    assert len(v.connected_rows) == 1


def test_error_before_any_success():
    v = view(snap(None, updated_ago=None, error="boom"))
    assert v.kind == "error_only" and v.card is None and not v.show_list
    assert v.error_banner == "Can't read Bluetooth devices right now"
    assert v.error_detail == ""
    assert view(None, failing=True).kind == "error_only"


def test_recovery_removes_the_error_look():
    e = entry(tracked=True)
    v = view(snap(TrackedState.LIVE, e, [e]))
    assert v.error_banner == "" and v.error_detail == ""


def test_failing_from_the_poller_with_a_clean_snapshot():
    e = entry(tracked=True)
    v = view(snap(TrackedState.LIVE, e, [e], updated_ago=45), failing=True)
    assert v.error_banner == "Can't read Bluetooth devices right now"
    assert v.error_detail == "Showing the last reading from 45 s ago."
    assert v.card is not None


# --- device list and rows ---


def test_grouping_and_sorting():
    devices = [
        entry(MAC4, "Example Speaker", connected=False, battery=None),
        entry(MAC1, "Example Buds", tracked=True),
        entry(MAC3, "Example Earphones", connected=False, battery=None),
    ]
    v = view(snap(TrackedState.LIVE, devices[1], devices))
    assert [r.name for r in v.connected_rows] == ["Example Buds"]
    assert [r.name for r in v.not_connected_rows] == ["Example Earphones", "Example Speaker"]
    assert v.show_list and v.any_connected
    assert v.no_connected_text == "No devices connected"


def test_equal_names_sort_by_mac():
    devices = [
        entry(MAC2, "Example Buds", connected=False, battery=None),
        entry(MAC1, "example buds", connected=False, battery=None),
    ]
    v = view(snap(TrackedState.NOTHING_TRACKED, None, devices))
    assert [r.mac for r in v.not_connected_rows] == [MAC1, MAC2]
    assert not v.any_connected


def test_list_hidden_in_s5_and_s8():
    assert view(snap(TrackedState.NO_DEVICES)).show_list is False
    e = entry(connected=False, tracked=True)
    assert view(snap(TrackedState.BLUETOOTH_OFF, e, [e])).show_list is False


def test_tracked_connected_row():
    e = entry(tracked=True)
    row = view(snap(TrackedState.LIVE, e, [e])).connected_rows[0]
    assert (row.secondary, row.percent_text, row.level) == ("Tracked in tray", "84%", 84)
    assert row.status == "healthy" and not row.muted and row.tracked


def test_untracked_connected_row():
    e = entry(MAC2, "Example Speaker", battery=10)
    row = view(snap(TrackedState.NOTHING_TRACKED, None, [e])).connected_rows[0]
    assert (row.secondary, row.percent_text, row.status) == ("Connected", "10%", "critical")
    assert not row.tracked


def test_connected_row_without_level():
    e = entry(battery=None)
    row = view(snap(TrackedState.NOTHING_TRACKED, None, [e])).connected_rows[0]
    assert row.percent_text == "—" and row.level is None and row.status == ""


def test_not_connected_row_with_time():
    e = entry(connected=False, battery=60, last_seen=NOW - timedelta(days=2))
    row = view(snap(TrackedState.NOTHING_TRACKED, None, [e])).not_connected_rows[0]
    assert row.secondary == "Last seen 2 d: 60%" and row.percent_text == ""
    assert row.muted and row.status == "disconnected" and row.level == 60


def test_not_connected_row_without_time():
    e = entry(connected=False, battery=60)
    row = view(snap(TrackedState.NOTHING_TRACKED, None, [e])).not_connected_rows[0]
    assert row.secondary == "Last seen: 60%" and row.percent_text == ""


def test_not_connected_row_without_value():
    e = entry(connected=False, battery=None)
    row = view(snap(TrackedState.NOTHING_TRACKED, None, [e])).not_connected_rows[0]
    assert row.secondary == "Not connected" and row.percent_text == "" and row.muted


# --- footer and dict ---


def test_footer():
    assert view(None).footer_text == "Polling every 30 s"
    assert view(None, interval_s=60).footer_text == "Polling every 60 s"


def test_view_to_dict_uses_camel_case_keys():
    e = entry(tracked=True)
    d = view_to_dict(view(snap(TrackedState.LIVE, e, [e])))
    assert d["connectedRows"][0]["percentText"] == "84%"
    assert d["card"]["updatedText"] == "Updated 20 s ago"
    assert "headlineDetail" not in d["card"]
    assert isinstance(d["connectedRows"], list) and d["notConnectedRows"] == []
    assert d["showList"] is True and d["errorBanner"] == ""
    assert view_to_dict(view(None))["card"] is None


def test_views_are_frozen():
    v = view(None)
    with pytest.raises(AttributeError):
        replace(v).kind = "x"  # type: ignore[misc]


def test_the_dash_for_a_missing_level_goes_through_translation(qapp):
    from pathlib import Path

    from PySide6.QtCore import QCoreApplication, QTranslator

    class Dash(QTranslator):
        def translate(self, context, source_text, disambiguation=None, n=-1):
            return "n/a" if (context, source_text) == ("Popup", "—") else ""

    source = Path(popup_view.__code__.co_filename).read_text(encoding="utf-8")
    assert '"—"' not in source.replace('translate("Popup", "—")', "")

    e = entry(battery=None)
    translator = Dash()
    QCoreApplication.installTranslator(translator)
    try:
        row = view(snap(TrackedState.NOTHING_TRACKED, None, [e])).connected_rows[0]
    finally:
        QCoreApplication.removeTranslator(translator)
    assert row.percent_text == "n/a"


def test_list_heading_and_row_identity():
    on = entry(MAC1, "Example Buds", tracked=True)
    off = entry(MAC2, "Example Speaker", connected=False, battery=60, tracked=False)
    v = view(snap(TrackedState.LIVE, on, [on, off]))
    assert v.list_heading == "Track this device"
    assert (v.connected_rows[0].mac, v.connected_rows[0].tracked) == (MAC1, True)
    assert (v.not_connected_rows[0].mac, v.not_connected_rows[0].tracked) == (MAC2, False)
    assert view(None).list_heading == "Track this device"


def test_tracked_not_connected_row_is_marked_tracked():
    off = entry(MAC2, "Example Speaker", connected=False, battery=60, tracked=True)
    row = view(snap(TrackedState.DISCONNECTED, off, [off])).not_connected_rows[0]
    assert row.tracked and row.muted


# --- the Reminders button (change 09, task 8.1) ---


@pytest.mark.parametrize(
    "state",
    [
        TrackedState.LIVE,
        TrackedState.NO_LEVEL,
        TrackedState.STALE,
        TrackedState.DISCONNECTED,
        TrackedState.NOT_FOUND,
        TrackedState.BLUETOOTH_OFF,
    ],
)
def test_the_card_offers_reminders_in_every_state_with_a_tracked_device(state):
    e = entry(tracked=True, connected=state in (TrackedState.LIVE, TrackedState.STALE))
    card = view(snap(state, e, [e])).card
    assert card.can_remind is True
    assert card.device_name == "Example Buds"


def test_the_card_offers_reminders_when_the_tracked_device_is_not_listed():
    snapshot = replace(
        snap(TrackedState.BLUETOOTH_OFF), tracked=None, tracked_macs=frozenset({MAC1})
    )
    card = view(snapshot).card
    assert card.can_remind is True
    assert card.device_name == MAC1  # no name yet: the MAC stands in


@pytest.mark.parametrize("state", [TrackedState.NOTHING_TRACKED, TrackedState.NO_DEVICES])
def test_the_card_has_no_reminders_without_a_tracked_device(state):
    card = view(snap(state, None, [entry()])).card
    assert card.can_remind is False
    assert card.device_name == ""


def test_the_view_dict_carries_the_reminders_keys():
    e = entry(tracked=True)
    data = view_to_dict(view(snap(TrackedState.LIVE, e, [e])))
    assert data["card"]["canRemind"] is True
    assert data["card"]["deviceName"] == "Example Buds"
