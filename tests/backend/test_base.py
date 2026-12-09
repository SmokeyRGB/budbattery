"""Contract types: invariants and independence from cfgmgr."""

import ast
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from budbattery.backend import base
from budbattery.backend.base import Reading, Scan, is_valid_battery, is_valid_mac

TS = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
MAC = "02:00:00:00:00:01"


def _reading(**kw):
    args = {"mac": MAC, "name": "Example Buds", "battery": 84, "connected": True, "timestamp": TS}
    args.update(kw)
    return Reading(**args)


def test_valid_reading_and_scan_build():
    r = _reading()
    s = Scan((r,), False, TS)
    assert s.readings == (r,) and s.bluetooth_off is False


@pytest.mark.parametrize("mac", ["02:00:00:00:00:0a", "02:00:00:00:00", "garbage", "020000000001"])
def test_bad_mac_raises(mac):
    with pytest.raises(ValueError):
        _reading(mac=mac)


def test_is_valid_mac_accepts_upper_case_only():
    assert is_valid_mac(MAC) is True
    assert is_valid_mac("02:00:00:00:00:0a") is False


@pytest.mark.parametrize(
    "text", ["02:00:00:00:00", "02:00:00:00:00:01:02", "", "02-00-00-00-00-01"]
)
def test_is_valid_mac_rejects_wrong_length_and_form(text):
    assert is_valid_mac(text) is False


@pytest.mark.parametrize("value", [None, 123, b"02:00:00:00:00:01", ["02:00:00:00:00:01"]])
def test_is_valid_mac_rejects_non_strings(value):
    assert is_valid_mac(value) is False


@pytest.mark.parametrize("battery", [-1, 101, True, 50.0])
def test_bad_battery_raises(battery):
    with pytest.raises(ValueError):
        _reading(battery=battery)


@pytest.mark.parametrize("battery", [0, None, 100])
def test_zero_none_and_hundred_are_accepted(battery):
    assert _reading(battery=battery).battery == battery


@pytest.mark.parametrize("value", [0, 100, 50])
def test_is_valid_battery_accepts_ints_in_range(value):
    assert is_valid_battery(value) is True


@pytest.mark.parametrize("value", [-1, 101, True, 50.0, "50", None])
def test_is_valid_battery_rejects_everything_else(value):
    assert is_valid_battery(value) is False


def test_naive_timestamp_raises():
    with pytest.raises(ValueError):
        _reading(timestamp=datetime(2026, 1, 1, 12, 0))
    with pytest.raises(ValueError):
        Scan((), False, datetime(2026, 1, 1, 12, 0))


def test_non_utc_offset_timestamp_is_normalised_to_utc():
    plus_one = datetime(2026, 1, 1, 13, 0, tzinfo=timezone(timedelta(hours=1)))
    r = _reading(timestamp=plus_one)
    s = Scan((r,), False, plus_one)
    assert r.timestamp.tzinfo is UTC and r.timestamp == TS
    assert s.timestamp.tzinfo is UTC and s.timestamp == TS


def test_london_summer_offset_timestamp_is_stored_as_utc():
    london = datetime(2026, 7, 1, 12, 0, tzinfo=timezone(timedelta(hours=1)))  # BST; no tzdata here
    r = _reading(timestamp=london)
    assert r.timestamp == datetime(2026, 7, 1, 11, 0, tzinfo=UTC)
    assert r.timestamp.tzinfo is UTC
    assert Scan((r,), False, london).timestamp == datetime(2026, 7, 1, 11, 0, tzinfo=UTC)


def test_reading_timestamp_must_equal_scan_timestamp():
    with pytest.raises(ValueError):
        Scan((_reading(timestamp=TS + timedelta(seconds=1)),), False, TS)


def test_duplicate_mac_raises():
    with pytest.raises(ValueError, match=MAC):
        Scan((_reading(), _reading(name="Other")), False, TS)


def test_list_of_readings_becomes_tuple():
    s = Scan([_reading()], False, TS)
    assert isinstance(s.readings, tuple)


def test_scans_from_equal_data_are_equal():
    assert Scan([_reading()], False, TS) == Scan((_reading(),), False, TS)


def test_base_module_imports_nothing_from_cfgmgr_or_budbattery():
    tree = ast.parse(Path(base.__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""]
        else:
            continue
        for name in names:
            assert "cfgmgr" not in name and "budbattery" not in name
