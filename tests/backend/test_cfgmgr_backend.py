"""CfgmgrBackend on a stub node source and a fixed clock (no hardware, no Windows API)."""

import logging
from datetime import UTC, datetime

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
    return CfgmgrBackend(read_nodes=lambda: nodes, clock=_clock).read()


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
        CfgmgrBackend(read_nodes=failing, clock=_clock).read()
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
        CfgmgrBackend(read_nodes=buggy, clock=_clock).read()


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
