"""Battery rule and Reading construction on synthetic nodes (change 02, no hardware)."""

from datetime import UTC, datetime

import pytest

from budbattery.backend.cfgmgr import Node, _is_device_node, device_reading, group_nodes

TS = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
MAC = "02:00:00:00:00:01"

# Hex-only synthetic parent tokens (the parser needs hex): P1 8&AAAA0001, P2 8&AAAA0002,
# P3 9&AAAA0003.
DEV_P1 = r"BTHENUM\DEV_020000000001\8&AAAA0001&0&BLUETOOTHDEVICE_020000000001"
DEV_P2 = r"BTHENUM\DEV_020000000001\8&AAAA0002&0&BLUETOOTHDEVICE_020000000001"
HF_P1 = (
    r"BTHENUM\{0000111E-0000-1000-8000-00805F9B34FB}_VID&0001FFFF_PID&0001"
    r"\8&AAAA0001&0&020000000001_C00000000"
)
HF_P1_B = HF_P1.replace("_C00000000", "_C00000001")
HF_P2 = HF_P1.replace("AAAA0001", "AAAA0002")
BLE_DEV_P4 = r"BTHLE\Dev_020000000001\8&AAAA0004&0&020000000001"
BLE_P3 = r"BTHLEDevice\{0000180f-0000-1000-8000-00805f9b34fb}_020000000001\9&AAAA0003&0&0050"


def _device(*nodes):
    devices, _ = group_nodes(list(nodes))
    assert len(devices) == 1
    return devices[0]


def test_reported_battery_matches_the_reading_battery():
    live = _device(
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, True, battery_value=90),
    )
    no_qualifying = _device(
        Node(DEV_P1, True, connected_value=True),
        Node(BLE_P3, True, battery_value=70),
    )
    disconnected = _device(Node(HF_P1, True, battery_value=60))
    for device, expected in ((live, 90), (no_qualifying, None), (disconnected, 60)):
        assert device.reported_battery == expected
        assert device.reported_battery == device_reading(device, TS).battery


def test_stale_value_on_an_unconnected_transport_is_ignored():
    d = _device(
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, True, battery_value=90),
        Node(BLE_P3, True, battery_value=70),
    )
    assert d.connected and d.live_battery == 90 and not d.battery_conflict


def test_two_qualifying_nodes_disagree():
    d = _device(
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, True, battery_value=90),
        Node(HF_P1_B, True, battery_value=80),
    )
    assert d.live_battery == 80
    assert d.battery_conflict


def test_frozen_value_on_a_not_present_qualifying_node():
    d = _device(
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, True, battery_value=100),
        Node(HF_P1_B, False, battery_value=30),
    )
    assert d.live_battery == 100 and not d.battery_conflict


def test_only_a_not_present_node_qualifies():
    d = _device(
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, False, battery_value=60),
        Node(BLE_P3, True, battery_value=70),
    )
    assert d.connected and d.live_battery == 60 and d.battery_confirmed


def test_connected_without_a_qualifying_node():
    d = _device(
        Node(DEV_P2, True, connected_value=True),
        Node(HF_P1, True, battery_value=90),
    )
    assert d.connected and d.live_battery is None


def test_stale_value_is_kept():
    d = _device(Node(HF_P1, False, battery_value=100))
    assert not d.connected and d.live_battery is None and d.last_known_battery == 100


def test_present_node_preferred():
    d = _device(Node(HF_P1, False, battery_value=60), Node(HF_P2, True, battery_value=70))
    assert d.last_known_battery == 70


def test_no_value_anywhere():
    d = _device(Node(HF_P1, False), Node(HF_P2, True))
    assert d.last_known_battery is None and d.live_battery is None


def test_zero_is_a_value():
    d = _device(Node(DEV_P1, True, connected_value=True), Node(HF_P1, True, battery_value=0))
    assert d.live_battery == 0


def test_out_of_range_value_is_ignored():
    d = _device(
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, True, battery_value=150),
        Node(HF_P1_B, True, battery_value=40),
    )
    assert d.live_battery == 40


# --- device_reading ---


def test_service_node_names_are_not_used():
    d = _device(
        Node(HF_P1, True, name="Example Buds Hands-Free AG", battery_value=80),
        Node(DEV_P1, True, name="Example Buds", connected_value=True),
    )
    reading = device_reading(d, TS)
    assert reading.battery == 80 and reading.name == "Example Buds"


def test_renamed_device_shows_its_current_name():
    d = _device(
        Node(DEV_P1, False, name="Old Buds"),  # first in discovery order, but not present
        Node(DEV_P2, True, name="Example Buds", connected_value=True),
    )
    assert device_reading(d, TS).name == "Example Buds"


def test_classic_name_before_ble_name():
    d = _device(
        Node(BLE_DEV_P4, True, name="Example Buds"),  # BLE first in discovery order
        Node(DEV_P1, True, name="_ME Example Buds"),
    )
    reading = device_reading(d, TS)
    assert not reading.connected and reading.name == "_ME Example Buds"


def test_no_device_level_name():
    d = _device(
        Node(DEV_P1, True),
        Node(HF_P1, True, name="Example Buds Hands-Free AG", battery_value=80),
    )
    assert device_reading(d, TS).name == "Example Buds Hands-Free AG"


@pytest.mark.parametrize(
    ("instance_id", "expected"),
    [
        (DEV_P1, True),
        (DEV_P1.replace("BTHENUM", "bthenum").replace("DEV_", "Dev_"), True),
        (BLE_DEV_P4, True),
        (HF_P1, False),
        (BLE_P3, False),
        (
            r"BTHLEDevice\{0000180f-0000-1000-8000-00805f9b34fb}_Dev_VID&0001_020000000001\9&A&0",
            False,
        ),
        (r"BTHENUM", False),
    ],
)
def test_is_device_node(instance_id, expected):
    assert _is_device_node(instance_id) is expected


def test_no_name_at_all_uses_the_mac():
    mac = "02:00:00:00:00:05"
    d = _device(Node(HF_P1.replace("020000000001", "020000000005"), True))
    assert device_reading(d, TS).name == mac


def test_connected_without_qualifying_node_reading_has_no_battery():
    d = _device(
        Node(DEV_P2, True, name="Example Buds", connected_value=True),
        Node(HF_P1, True, battery_value=90),
    )
    reading = device_reading(d, TS)
    assert reading.connected and reading.battery is None and reading.name == "Example Buds"
    assert reading.mac == MAC and reading.timestamp == TS
