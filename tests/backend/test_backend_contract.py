"""Shared contract: the real backend (synthetic nodes) and the fake return the same Scan."""

from datetime import UTC, datetime

import pytest

from budbattery.backend.base import Reading, Scan
from budbattery.backend.cfgmgr import CfgmgrBackend, Node
from budbattery.backend.fake import FakeBackend

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
MAC1 = "02:00:00:00:00:01"
MAC2 = "02:00:00:00:00:02"

DEV_P1 = r"BTHENUM\DEV_020000000001\8&AAAA0001&0&BLUETOOTHDEVICE_020000000001"
HF_P1 = (
    r"BTHENUM\{0000111E-0000-1000-8000-00805F9B34FB}_VID&0001FFFF_PID&0001"
    r"\8&AAAA0001&0&020000000001_C00000000"
)
HF_P2 = HF_P1.replace("020000000001", "020000000002")
HF_P1_B = HF_P1.replace("_C00000000", "_C00000001")
BLE_P3 = r"BTHLEDevice\{0000180f-0000-1000-8000-00805f9b34fb}_020000000001\9&AAAA0003&0&0050"


def _scan(readings, bluetooth_off=False):
    return Scan(tuple(readings), bluetooth_off, NOW)


def _reading(battery, connected, name="Example Buds", mac=MAC1):
    return Reading(mac, name, battery, connected, NOW)


HF_NAME = "Example Buds Hands-Free AG"

SCENARIOS = {
    "connected_with_stale_ble_node": (
        [
            Node(DEV_P1, True, name="Example Buds", connected_value=True),
            Node(HF_P1, True, name=HF_NAME, battery_value=90),
            Node(BLE_P3, True, name=HF_NAME, battery_value=70),
        ],
        _scan([_reading(90, True)]),
    ),
    "disconnected": (
        [
            Node(DEV_P1, True, name="Example Buds"),
            Node(HF_P1, True, name=HF_NAME, battery_value=100),
        ],
        _scan([_reading(100, False)]),
    ),
    "radio_off": (
        # MAC2 intentionally has no device node: its name "Old Buds" comes from the first
        # named node (rule c of the spec), since it has no battery-supplying node either.
        [
            Node(DEV_P1, False, name="Example Buds"),
            Node(HF_P1, False, name=HF_NAME, battery_value=60),
            Node(HF_P2, False, name="Old Buds"),
        ],
        _scan(
            [_reading(60, False), _reading(None, False, "Old Buds", MAC2)],
            bluetooth_off=True,
        ),
    ),
    "no_nodes": ([], _scan([])),
    "rank_zero_conflict": (
        [
            Node(DEV_P1, True, name="Example Buds", connected_value=True),
            Node(HF_P1, True, name=HF_NAME, battery_value=90),
            Node(HF_P1_B, True, name=HF_NAME, battery_value=80),
        ],
        _scan([_reading(80, True)]),
    ),
}


def _assert_contract(scan):
    macs = [r.mac for r in scan.readings]
    assert macs == sorted(macs)
    assert len(set(macs)) == len(macs)
    assert all(r.timestamp == scan.timestamp for r in scan.readings)
    assert scan.timestamp.tzinfo is UTC
    if scan.bluetooth_off:
        assert not any(r.connected for r in scan.readings)
    assert all(r.battery is None or 0 <= r.battery <= 100 for r in scan.readings)


@pytest.mark.parametrize("name", list(SCENARIOS))
def test_real_and_fake_backend_return_the_same_scan(name):
    nodes, expected = SCENARIOS[name]
    real = CfgmgrBackend(read_nodes=lambda: nodes, clock=lambda: NOW, settle_s=0).read()
    fake = FakeBackend([expected]).read()
    _assert_contract(real)
    _assert_contract(fake)
    assert real == expected
    assert fake == expected
    assert real == fake


def test_fake_two_scan_script_returns_contract_valid_scans_each_time():
    first = _scan([_reading(90, True)])
    second = _scan([_reading(80, True), _reading(None, False, "Old Buds", MAC2)])
    fake = FakeBackend([first, second])
    for expected in (first, second):
        scan = fake.read()
        _assert_contract(scan)
        assert scan == expected
