"""CfgmgrBackend on a stub node source and a fixed clock (no hardware, no Windows API)."""

import logging
from datetime import UTC, datetime, timedelta

import pytest

from budbattery.backend import cfgmgr
from budbattery.backend.base import BackendError
from budbattery.backend.cfgmgr import CfgmgrBackend, CfgmgrError, CfgmgrUnavailable, Node

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def _clock():
    return NOW


def _dev(n, token="8&AAAA0001"):
    return rf"BTHENUM\DEV_0200000000{n:02d}\{token}&0&BLUETOOTHDEVICE_0200000000{n:02d}"


def _hf(n, token="8&AAAA0001", suffix="C00000000"):
    return (
        r"BTHENUM\{0000111E-0000-1000-8000-00805F9B34FB}_VID&0001FFFF_PID&0001"
        rf"\{token}&0&0200000000{n:02d}_{suffix}"
    )


def _scan(nodes):
    return CfgmgrBackend(read_nodes=lambda: nodes, clock=_clock, settle_s=0).read()


def test_radio_off_keeps_one_reading_per_mac_with_last_known_values():
    nodes = [
        Node(_hf(1), False, name="Example Buds Hands-Free AG", battery_value=90),
        Node(_dev(2), False, name="Old Buds"),
    ]
    scan = _scan(nodes)
    assert scan.bluetooth_off is True
    assert [r.mac for r in scan.readings] == ["02:00:00:00:00:01", "02:00:00:00:00:02"]
    assert [r.connected for r in scan.readings] == [False, False]
    assert [r.battery for r in scan.readings] == [90, None]


def test_no_devices_known():
    scan = _scan([])
    assert scan.bluetooth_off is False and scan.readings == ()


def test_node_without_mac_adds_no_reading_and_no_error():
    scan = _scan([Node(r"BTHHFENUM\BthHFPAudio\9&AAAA0003&0&97", True)])
    assert scan.readings == () and scan.bluetooth_off is False


def test_disconnected_devices_are_included():
    nodes = [
        Node(_dev(1), True, connected_value=True),
        Node(_hf(1), True, battery_value=80),
        Node(_hf(2), False, battery_value=50),
        Node(_hf(3), False, battery_value=40),
    ]
    scan = _scan(nodes)
    assert len(scan.readings) == 3
    assert [r.connected for r in scan.readings].count(False) == 2


def test_readings_share_the_scan_time():
    scan = _scan([Node(_hf(1), True), Node(_hf(2), True), Node(_hf(3), True)])
    assert scan.timestamp == NOW
    assert all(r.timestamp == NOW for r in scan.readings)
    assert NOW.utcoffset().total_seconds() == 0


def test_readings_are_sorted_by_mac_whatever_the_discovery_order():
    scan = _scan([Node(_hf(3), True), Node(_hf(1), True), Node(_hf(2), True)])
    assert [r.mac for r in scan.readings] == [f"02:00:00:00:00:0{i}" for i in (1, 2, 3)]


def test_enumeration_failure_becomes_backend_error():
    error = CfgmgrError("CM_Get_Device_ID_ListW", 0x1A)

    def failing():
        raise error

    with pytest.raises(BackendError) as info:
        CfgmgrBackend(read_nodes=failing, clock=_clock, settle_s=0).read()
    assert info.value.__cause__ is error


def test_off_windows_read_raises_backend_error(monkeypatch):
    monkeypatch.setattr(cfgmgr.sys, "platform", "linux")
    monkeypatch.setattr(cfgmgr, "_dll", None)
    with pytest.raises(BackendError) as info:
        CfgmgrBackend().read()
    assert isinstance(info.value.__cause__, CfgmgrUnavailable)


def test_programming_error_in_node_source_is_not_wrapped():
    def buggy():
        raise RuntimeError("bug")

    with pytest.raises(RuntimeError, match="bug"):
        CfgmgrBackend(read_nodes=buggy, clock=_clock, settle_s=0).read()


def test_one_unreadable_node_does_not_stop_the_scan():
    broken = Node(_hf(1, suffix="C00000001"), True, errors=("battery: read failed",))
    fine = Node(_hf(1), True, battery_value=77)
    scan = _scan([broken, fine])
    assert scan.readings[0].battery == 77


def test_constructing_the_backend_does_not_load_the_dll(monkeypatch):
    monkeypatch.setattr(cfgmgr, "_dll", None)
    CfgmgrBackend()
    assert cfgmgr._dll is None


# --- logging (4.2) ---


def test_candidates_are_logged(caplog):
    caplog.set_level(logging.DEBUG, logger="budbattery.backend.cfgmgr")
    nodes = [
        Node(_dev(1), True, connected_value=True),
        Node(_hf(1), True, battery_value=90),
        Node(_hf(1, suffix="C00000001"), False, battery_value=85),
        Node(_hf(1, token="9&AAAA0003"), False, battery_value=70),
    ]
    _scan(nodes)
    candidates = [r.getMessage() for r in caplog.records if " candidate " in r.getMessage()]
    assert len(candidates) == 3
    first = next(c for c in candidates if "90%" in c)
    assert "connected=False" in first and "parent=8&aaaa0001" in first and "present=True" in first
    stale = next(c for c in candidates if "70%" in c)
    assert "present=False" in stale and "parent=9&aaaa0003" in stale and "rank=3" in stale
    chosen = [r.getMessage() for r in caplog.records if " chosen " in r.getMessage()]
    assert len(chosen) == 1 and "battery=90" in chosen[0]
    assert "connected=True live=True" in chosen[0]
    # the not-present qualifying node (85%) is rank 1 and no conflict with the present 90%
    frozen = next(c for c in candidates if "85%" in c)
    assert "rank=1" in frozen and "rank=0" in first
    assert not [r for r in caplog.records if r.levelno == logging.WARNING]


def test_connected_device_without_qualifying_node_logs_not_live(caplog):
    caplog.set_level(logging.DEBUG, logger="budbattery.backend.cfgmgr")
    _scan([Node(_dev(1), True, connected_value=True)])
    chosen = [r.getMessage() for r in caplog.records if " chosen " in r.getMessage()]
    assert len(chosen) == 1
    assert "battery=None connected=True live=False" in chosen[0]


def test_conflict_logs_exactly_one_warning_with_both_values(caplog):
    caplog.set_level(logging.DEBUG, logger="budbattery.backend.cfgmgr")
    nodes = [
        Node(_dev(1), True, connected_value=True),
        Node(_hf(1), True, battery_value=90),
        Node(_hf(1, suffix="C00000001"), True, battery_value=80),
    ]
    _scan(nodes)
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "80" in warnings[0].getMessage() and "90" in warnings[0].getMessage()


# --- replays over several scans (change 06b, ADR 0024; settle time 15 s) ---

BLE_DEV = r"BTHLE\Dev_020000000001\8&AAAA0002&0&020000000001"


def _timeline(steps, settle_s=15.0):
    """Run one backend over (time, nodes) steps with a fake monotonic clock; return the readings."""
    state = {"t": 0.0, "nodes": []}
    backend = CfgmgrBackend(
        read_nodes=lambda: state["nodes"],
        clock=_clock,
        settle_s=settle_s,
        monotonic=lambda: state["t"],
    )
    readings = []
    for t, nodes in steps:
        state["t"], state["nodes"] = t, nodes
        readings.append(backend.read().readings[0])
    return readings


def _hf_link(battery, up=True):
    """The classic link C1: a device node (carries the connected flag) and a hands-free node."""
    return [
        Node(_dev(1), True, connected_value=up),
        Node(_hf(1), True, battery_value=battery),
    ]


def test_replay_bluetooth_on_with_a_stale_ble_value():
    def nodes(ble, classic_up):
        return [
            Node(BLE_DEV, True, connected_value=True, battery_value=ble),
            Node(_hf(1), True, battery_value=90),
            Node(_dev(1), True, connected_value=classic_up),
        ]

    steps = [
        (0.0, nodes(70, False)),
        (0.15, nodes(70, True)),
        (0.4, nodes(70, True)),
        (5.0, nodes(90, True)),
        (17.0, nodes(90, True)),
    ]
    batteries = [r.battery for r in _timeline(steps)]
    assert 70 not in batteries
    assert batteries == [None, None, None, 90, 90]


def test_replay_bluetooth_on_with_links_dropping_and_returning():
    def step(t):
        classic = t < 1.2 or t >= 4.5
        ble = t < 3.7
        return [
            Node(_hf(1), True, battery_value=100),  # first in discovery order
            Node(BLE_DEV, True, connected_value=ble, battery_value=90),
            Node(_dev(1), True, connected_value=classic),
        ]

    times = [i * 0.5 for i in range(0, 51)]  # 0 s to 25 s
    readings = [
        (t, r) for t, r in zip(times, _timeline([(t, step(t)) for t in times]), strict=True)
    ]
    # Only live (connected) readings are in scope (ADR 0024); while the whole device is
    # disconnected the reading is the stored value, which is not live (ADR 0018).
    connected = [(t, r.battery) for t, r in readings if r.connected]
    assert all(b != 90 for _, b in connected)
    assert all(b is None for t, b in connected if t < 4.5 + 15)
    assert all(b == 100 for t, b in connected if t >= 4.5 + 15)
    assert any(t >= 4.5 + 15 for t, _ in connected)


def test_replay_case_out_after_a_value_change():
    def hf(value):
        return _hf_link(value)

    steps = [(0.0, hf(90)), (5.0, hf(90)), (13.0, hf(100)), (17.0, hf(100))]
    assert [r.battery for r in _timeline(steps)] == [None, None, 100, 100]


def test_replay_cold_start_with_an_unchanged_value():
    steps = [(0.0, _hf_link(100)), (14.9, _hf_link(100)), (15.0, _hf_link(100))]
    assert [r.battery for r in _timeline(steps)] == [None, None, 100]


def test_replay_reconnect_starts_over():
    steps = [
        (0.0, _hf_link(100)),
        (3600.0, _hf_link(100)),
        (3601.0, _hf_link(100, up=False)),
        (3602.0, _hf_link(100)),
        (3616.0, _hf_link(100)),
        (3617.0, _hf_link(100)),
    ]
    readings = _timeline(steps)
    assert [r.battery for r in readings] == [None, 100, 100, None, None, 100]
    assert [r.connected for r in readings] == [True, True, False, True, True, True]


def _gap_backend():
    """A backend with fake wall and monotonic clocks (default settle time); returns it and a step
    function (wall seconds since NOW, monotonic seconds) -> battery of the first reading."""
    state = {"wall": NOW, "t": 0.0}
    backend = CfgmgrBackend(
        read_nodes=lambda: _hf_link(80),
        clock=lambda: state["wall"],
        monotonic=lambda: state["t"],
    )

    def step(wall_s, mono_s):
        state["wall"] = NOW + timedelta(seconds=wall_s)
        state["t"] = mono_s
        return backend.read().readings[0].battery

    return step


def test_a_long_wall_clock_gap_makes_values_unconfirmed_again(caplog):
    step = _gap_backend()
    assert step(0, 0.0) is None
    assert step(20, 20.0) == 80
    with caplog.at_level(logging.INFO, logger=cfgmgr.logger.name):
        assert step(7200, 50.0) is None  # slept 2 h; the monotonic clock moved only 30 s
    assert any("7180 s since the previous scan" in r.getMessage() for r in caplog.records)
    assert step(7222, 72.0) == 80


def test_a_short_wall_clock_gap_keeps_the_confirmation():
    step = _gap_backend()
    step(0, 0.0)
    assert step(20, 20.0) == 80
    assert step(80, 80.0) == 80


def test_a_backwards_wall_clock_jump_forgets_the_links():
    step = _gap_backend()
    step(0, 0.0)
    assert step(20, 20.0) == 80
    assert step(-100, 30.0) is None
    assert step(-78, 52.0) == 80


def test_a_failed_scan_does_not_update_the_last_scan_time():
    state = {"wall": NOW, "fail": False}

    def source():
        if state["fail"]:
            raise OSError("boom")
        return _hf_link(80)

    backend = CfgmgrBackend(read_nodes=source, clock=lambda: state["wall"], max_gap_s=90.0)
    backend.read()
    state["fail"] = True
    state["wall"] = NOW + timedelta(seconds=60)
    with pytest.raises(BackendError):
        backend.read()
    assert backend._last_scan_ts == NOW


def test_replay_link_comes_up_after_the_immediate_poll():
    # The immediate poll at t=0 sees the link still down; it comes up before the 5 s poll. The
    # settle time then counts from t=5, so the value is confirmed only at t=22: this is why
    # FOLLOW_UPS_MS ends at 22 s (5 + 15 + 2; ADR 0024).
    steps = [
        (0.0, _hf_link(100, up=False)),
        (5.0, _hf_link(100)),
        (17.0, _hf_link(100)),
        (22.0, _hf_link(100)),
    ]
    readings = _timeline(steps)
    assert [r.connected for r in readings] == [False, True, True, True]
    assert [r.battery for r in readings] == [100, None, None, 100]  # 100 at t=0 is the stored value
