"""Battery rule and Reading construction on synthetic nodes (change 02, no hardware)."""

import logging
from datetime import UTC, datetime

import pytest

from budbattery.backend.cfgmgr import (
    CfgmgrBackend,
    Node,
    _is_device_node,
    device_reading,
    group_nodes,
)
from budbattery.backend.freshness import NodeHistory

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


# --- freshness over several scans (change 06b, ADR 0024; settle time 15 s) ---

BATTERY_LOGGER = "budbattery.backend.cfgmgr"


def _replay(steps, settle_s=15.0):
    """Run one backend over (time, nodes) steps with a fake monotonic clock; return the readings."""
    state = {"t": 0.0, "nodes": []}
    backend = CfgmgrBackend(
        read_nodes=lambda: state["nodes"],
        clock=lambda: TS,
        settle_s=settle_s,
        monotonic=lambda: state["t"],
    )
    readings = []
    for t, nodes in steps:
        state["t"], state["nodes"] = t, nodes
        readings.append(backend.read().readings[0])
    return readings


def _batteries(steps, settle_s=15.0):
    return [r.battery for r in _replay(steps, settle_s)]


def _conflicts(caplog):
    return [
        r.getMessage()
        for r in caplog.records
        if r.levelno == logging.WARNING and r.name == BATTERY_LOGGER
    ]


def test_stale_value_on_an_unconnected_transport_is_ignored_after_the_settle_time(caplog):
    nodes = [
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, True, battery_value=90),
        Node(BLE_P3, True, battery_value=70),
    ]
    assert _batteries([(0, nodes), (16, nodes)]) == [None, 90]
    assert _conflicts(caplog) == []


def test_two_qualifying_nodes_disagree_after_the_settle_time(caplog):
    caplog.set_level(logging.WARNING, logger=BATTERY_LOGGER)
    nodes = [
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, True, battery_value=90),
        Node(HF_P1_B, True, battery_value=80),
    ]
    assert _batteries([(0, nodes), (16, nodes)]) == [None, 80]
    assert _conflicts(caplog) == [f"{MAC} battery conflict on connected transport: [80, 90]"]


def test_frozen_value_on_a_not_present_qualifying_node_after_the_settle_time(caplog):
    caplog.set_level(logging.WARNING, logger=BATTERY_LOGGER)
    nodes = [
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, True, battery_value=100),
        Node(HF_P1_B, False, battery_value=30),
    ]
    assert _batteries([(0, nodes), (16, nodes)]) == [None, 100]
    assert _conflicts(caplog) == []


def test_only_a_not_present_node_qualifies_after_the_settle_time():
    nodes = [
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, False, battery_value=60),
        Node(BLE_P3, True, battery_value=70),
    ]
    assert _batteries([(0, nodes), (16, nodes)]) == [None, 60]


def test_connected_without_a_qualifying_node_stays_none():
    nodes = [Node(DEV_P2, True, connected_value=True), Node(HF_P1, True, battery_value=90)]
    readings = _replay([(0, nodes), (16, nodes)])
    assert [(r.connected, r.battery) for r in readings] == [(True, None), (True, None)]


def test_no_confirmed_value_yet_and_no_warning_for_unconfirmed_values(caplog):
    caplog.set_level(logging.DEBUG, logger=BATTERY_LOGGER)
    nodes = [
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, True, battery_value=70),
        Node(HF_P1_B, True, battery_value=90),
    ]
    readings = _replay([(0.0, nodes), (2.0, nodes)])
    assert [(r.connected, r.battery) for r in readings] == [(True, None), (True, None)]
    assert _conflicts(caplog) == []
    candidates = [r.getMessage() for r in caplog.records if " candidate " in r.getMessage()]
    assert candidates[-1].endswith(" confirmed=False link_up_s=2.0")


def test_candidates_log_confirmed_and_link_age(caplog):
    caplog.set_level(logging.DEBUG, logger=BATTERY_LOGGER)
    nodes = [Node(DEV_P1, True, connected_value=True), Node(HF_P1, True, battery_value=80)]
    _replay([(0.0, nodes), (15.0, nodes)])
    candidates = [r.getMessage() for r in caplog.records if " candidate " in r.getMessage()]
    assert candidates[-1].endswith(" confirmed=True link_up_s=15.0")


def test_value_changes_soon_after_the_link_comes_up():
    def ble(value):
        return [Node(BLE_DEV_P4, True, connected_value=True, battery_value=value)]

    assert _batteries([(0, ble(70)), (2, ble(70)), (3, ble(90))]) == [None, None, 90]


def test_value_unchanged_until_the_settle_time():
    nodes = [Node(DEV_P1, True, connected_value=True), Node(HF_P1, True, battery_value=80)]
    steps = [(0, nodes), (5, nodes), (14.9, nodes), (15, nodes)]
    assert _batteries(steps) == [None, None, None, 80]


def test_a_value_that_changed_before_the_link_came_up_is_not_confirmed():
    down = [Node(DEV_P1, True, connected_value=False), Node(HF_P1, True, battery_value=70)]
    changed = [Node(DEV_P1, True, connected_value=False), Node(HF_P1, True, battery_value=90)]
    up = [Node(DEV_P1, True, connected_value=True), Node(HF_P1, True, battery_value=90)]
    assert _batteries([(0, down), (1, changed), (2, up), (3, up)]) == [70, 90, None, None]


def test_live_node_beats_a_frozen_one_and_warns(caplog):
    caplog.set_level(logging.WARNING, logger=BATTERY_LOGGER)

    def nodes(live):
        return [
            Node(DEV_P1, True, connected_value=True),
            Node(HF_P1, True, battery_value=live),
            Node(HF_P1_B, True, battery_value=70),
        ]

    steps = [(0, nodes(95)), (60, nodes(90)), (120, nodes(90))]
    assert _batteries(steps) == [None, 90, 90]
    assert "battery conflict on connected transport: [70, 90]" in _conflicts(caplog)[-1]


def test_the_later_change_wins_over_the_lower_value():
    def nodes(a, b):
        return [
            Node(DEV_P1, True, connected_value=True),
            Node(HF_P1, True, battery_value=a),
            Node(HF_P1_B, True, battery_value=b),
        ]

    steps = [(0, nodes(50, 60)), (20, nodes(40, 60)), (30, nodes(40, 70))]
    # Scan 2: only HF_P1 has changed. Scan 3: HF_P1_B changed later, although its value is higher.
    assert _batteries(steps) == [None, 40, 70]


def test_memory_lasts_for_one_run(caplog):
    caplog.set_level(logging.WARNING, logger=BATTERY_LOGGER)
    nodes = [
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, True, battery_value=90),
        Node(HF_P1_B, True, battery_value=70),
    ]
    assert _batteries([(0, nodes), (14.9, nodes), (15, nodes)]) == [None, None, 70]
    assert "battery conflict on connected transport: [70, 90]" in _conflicts(caplog)[-1]


def test_disconnected_device_keeps_the_last_stored_value_without_waiting():
    nodes = [Node(HF_P1, True, battery_value=60)]
    readings = _replay([(0, nodes)])
    assert (readings[0].connected, readings[0].battery) == (False, 60)


def test_a_change_during_an_earlier_link_does_not_beat_a_node_that_never_changed():
    # BLE changed 70 -> 90 during an earlier BLE link; that link went down; later both links are up
    # for longer than the settle time and the hands-free value (80, lower than the BLE 90) never
    # changed. The old change no longer ranks BLE first, so the lower value decides.
    def nodes(ble_up, ble, hf_up):
        return [
            Node(DEV_P1, True, connected_value=hf_up),
            Node(HF_P1, True, battery_value=80),
            Node(BLE_DEV_P4, True, connected_value=ble_up, battery_value=ble),
        ]

    steps = [
        (0, nodes(True, 70, False)),
        (2, nodes(True, 90, False)),  # the change happens during the first BLE link
        (3, nodes(False, 90, False)),  # the link goes down
        (100, nodes(True, 90, True)),  # both links come up
        (116, nodes(True, 90, True)),  # more than the settle time later
    ]
    assert _batteries(steps)[-1] == 80


def test_the_name_comes_from_the_node_that_supplies_the_value():
    # No device-level node. The static ranking prefers the lower value (A); the freshness rule
    # prefers the later change (B).
    nodes_a = [
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, True, name="Example Buds A", battery_value=50),
        Node(HF_P1_B, True, name="Example Buds B", battery_value=60),
    ]
    nodes_b = [
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, True, name="Example Buds A", battery_value=50),
        Node(HF_P1_B, True, name="Example Buds B", battery_value=70),
    ]
    history = NodeHistory()
    for t, nodes in ((0, nodes_a), (20, nodes_b)):
        devices, _ = group_nodes(nodes)
        history.observe(devices, t)
    device = _device(*nodes_b)
    assert device.name == "Example Buds A"  # static ranking: lower value
    reading = device_reading(device, TS, history.view(20, 15.0))
    assert (reading.name, reading.battery) == ("Example Buds B", 70)


def test_the_name_during_the_wait_comes_from_the_best_qualifying_node():
    # Nothing is confirmed yet (the link just came up). The first discovered node does not
    # qualify (other parent token); the qualifying node supplies the name.
    nodes = [
        Node(HF_P2, True, name="Example Buds", battery_value=40),
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, True, name="Example Headset", battery_value=80),
    ]
    history = NodeHistory()
    devices, _ = group_nodes(nodes)
    history.observe(devices, 0)
    device = devices[0]
    view = history.view(1, 15.0)
    assert device.live_nodes(view) == []
    assert device.name_from(view) == "Example Headset"
    reading = device_reading(device, TS, view)
    assert (reading.name, reading.battery) == ("Example Headset", None)


def test_name_from_without_freshness_equals_the_name_property():
    connected = _device(
        Node(DEV_P1, True, connected_value=True),
        Node(HF_P1, True, name="Example Buds A", battery_value=50),
        Node(HF_P1_B, True, name="Example Buds B", battery_value=60),
    )
    disconnected = _device(
        Node(HF_P1, True, name="Example Buds A", battery_value=60),
        Node(HF_P1_B, False, name="Example Buds B", battery_value=50),
    )
    nameless = _device(Node(HF_P1, True, battery_value=60))
    for device in (connected, disconnected, nameless):
        assert device.name_from() == device.name
    assert connected.name == "Example Buds A"
    assert disconnected.name == "Example Buds A"
