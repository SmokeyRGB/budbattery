"""MAC extraction and grouping. All IDs and MACs are synthetic (locally administered 02:...)."""

import pytest

from budbattery.backend.cfgmgr import Node, extract_mac, group_nodes

DEVICE_NODE = r"BTHENUM\DEV_020000000001\7&1A2B3C4D&0&BLUETOOTHDEVICE_020000000001"
HF = HF_NODE = (
    r"BTHENUM\{0000111E-0000-1000-8000-00805F9B34FB}_VID&0001FFFF_PID&0001"
    r"\7&1A2B3C4D&0&020000000001_C00000000"
)
SERVICE_NODE = (
    r"BTHENUM\{0000110B-0000-1000-8000-00805F9B34FB}_VID&0001FFFF_PID&0001"
    r"\7&1A2B3C4D&0&020000000001_C00000000"
)
BASE_UUID_ONLY = r"BTHENUM\{0000110B-0000-1000-8000-00805F9B34FB}\NOMAC"
NO_MAC = r"BTHENUM\SOMETHING\ELSE"


@pytest.mark.parametrize("iid", [DEVICE_NODE, HF_NODE, SERVICE_NODE])
def test_extracts_mac_from_known_shapes(iid):
    assert extract_mac(iid) == "02:00:00:00:00:01"


def test_lowercase_id_is_normalised():
    assert extract_mac(DEVICE_NODE.lower()) == "02:00:00:00:00:01"


def test_bluetoothdevice_underscore_shape():
    iid = (
        r"BTHENUM\{0000111E-0000-1000-8000-00805F9B34FB}"
        r"\8&2&0&BLUETOOTHDEVICE_020000000002_C00000000"
    )
    assert extract_mac(iid) == "02:00:00:00:00:02"


def test_base_uuid_tail_is_not_a_mac():
    assert extract_mac(BASE_UUID_ONLY) is None


def test_no_mac_returns_none():
    assert extract_mac(NO_MAC) is None


def test_hex_tail_of_wrong_length_is_ignored():
    assert extract_mac(r"BTHENUM\DEV_0200000000\X") is None


def _node(iid, name=None, battery=None, present=True):
    return Node(instance_id=iid, present=present, name=name, battery_value=battery)


def test_three_nodes_of_one_mac_make_one_device():
    devices, ungrouped = group_nodes([_node(DEVICE_NODE), _node(HF_NODE), _node(SERVICE_NODE)])
    assert ungrouped == []
    assert len(devices) == 1
    assert devices[0].mac == "02:00:00:00:00:01"
    assert [n.instance_id for n in devices[0].nodes] == [DEVICE_NODE, HF_NODE, SERVICE_NODE]


def test_node_without_mac_is_ungrouped_not_dropped():
    devices, ungrouped = group_nodes([_node(DEVICE_NODE), _node(NO_MAC)])
    assert len(devices) == 1
    assert [n.instance_id for n in ungrouped] == [NO_MAC]


def test_devices_keep_order_of_first_appearance():
    other = r"BTHENUM\DEV_020000000002\X"
    devices, _ = group_nodes([_node(other), _node(DEVICE_NODE), _node(other + "2")])
    assert [d.mac for d in devices] == ["02:00:00:00:00:02", "02:00:00:00:00:01"]


def test_name_comes_from_device_node_not_battery_node():
    devices, _ = group_nodes(
        [_node(DEVICE_NODE, name="Synthetic Buds"), _node(HF_NODE, name="Hands-Free", battery=84)]
    )
    assert devices[0].name == "Synthetic Buds"
    assert devices[0].battery == 84
    assert devices[0].battery_node.instance_id == HF_NODE


def test_name_comes_from_battery_node_without_device_node_name():
    devices, _ = group_nodes([_node(DEVICE_NODE), _node(HF_NODE, name="Hands-Free", battery=84)])
    assert devices[0].name == "Hands-Free"
    assert devices[0].battery_node.instance_id == HF_NODE


def test_name_falls_back_to_first_named_node():
    devices, _ = group_nodes([_node(DEVICE_NODE), _node(HF_NODE, name="Synthetic Buds")])
    assert devices[0].name == "Synthetic Buds"
    assert devices[0].battery is None
    assert devices[0].battery_node is None


def test_battery_zero_is_a_value_not_none():
    devices, _ = group_nodes([_node(HF_NODE, battery=0)])
    assert devices[0].battery == 0


def test_boolean_battery_value_is_not_a_percentage():
    devices, _ = group_nodes([_node(HF_NODE, battery=True)])
    assert devices[0].battery is None


def test_find_macs_collects_all_shapes_once_and_skips_base_uuid():
    from budbattery.backend.cfgmgr import find_macs

    text = "\n".join([DEVICE_NODE, HF_NODE, BASE_UUID_ONLY, r"BTHENUM\DEV_020000000009\X"])
    assert find_macs(text) == ["02:00:00:00:00:01", "02:00:00:00:00:09"]


# Real ID shapes seen on the first hardware run (change 01), MACs replaced by synthetic ones.
BLE_SERVICE = r"BTHLEDevice\{0000180f-0000-1000-8000-00805f9b34fb}_020000000002\9&AAAA0001&0&0050"
BLE_DEV_VID = (
    r"BTHLEDevice\{00001801-0000-1000-8000-00805f9b34fb}"
    r"_Dev_VID&01FFFF_PID&0001_REV&0001_020000000003\9&AAAA0002&0&000a"
)
BLE_DEV = r"BTHLE\DEV_020000000002\8&1234abcd&0&020000000002"
HF_AG_AUDIO = r"BTHHFENUM\BthHFPAudio\9&AAAA0003&0&97"


def test_ble_service_node_ends_mac_with_backslash():
    assert extract_mac(BLE_SERVICE) == "02:00:00:00:00:02"


def test_ble_node_with_vid_pid_rev_prefix():
    assert extract_mac(BLE_DEV_VID) == "02:00:00:00:00:03"


def test_ble_dev_shape():
    assert extract_mac(BLE_DEV) == "02:00:00:00:00:02"


def test_hf_audio_endpoint_has_no_mac_and_stays_ungrouped():
    assert extract_mac(HF_AG_AUDIO) is None
    devices, ungrouped = group_nodes([_node(HF_AG_AUDIO)])
    assert devices == [] and len(ungrouped) == 1


def test_present_battery_node_wins_over_stale_node_of_same_mac():
    stale = _node(HF.replace("1A2B3C4D", "OLD00000"), battery=90, present=False)
    live = _node(HF, battery=100, present=True)
    devices, _ = group_nodes([stale, live])
    assert devices[0].battery == 100
    assert devices[0].battery_node is live
    assert devices[0].battery_nodes == [live, stale]


def test_without_present_node_first_battery_node_is_used():
    a = _node(HF.replace("1A2B3C4D", "AAAAAAAA"), battery=90, present=False)
    b = _node(HF, battery=100, present=False)
    devices, _ = group_nodes([a, b])
    assert devices[0].battery_node is a


@pytest.mark.parametrize(
    "iid",
    [
        # BR/EDR hands-free, per local-radio parent token (PARENT1 / PARENT2), anonymised
        r"BTHENUM\{0000111e-0000-1000-8000-00805f9b34fb}_VID&0001XXXX_PID&000a"
        r"\8&PARENT1&0&020000000001_C00000000",
        r"BTHENUM\{0000111e-0000-1000-8000-00805f9b34fb}_LOCALMFG&0002"
        r"\8&PARENT2&0&020000000002_C00000000",
        r"BTHENUM\{0000110b-0000-1000-8000-00805f9b34fb}_VID&0001XXXX_PID&000a"
        r"\8&PARENT1&0&020000000001_C00000000",
        r"BTHENUM\Dev_020000000001\8&PARENT2&0&BluetoothDevice_020000000001",
        # BLE: GATT services and device nodes
        r"BTHLEDevice\{00001801-0000-1000-8000-00805f9b34fb}_020000000001\9&PARENT3&0&0001",
        r"BTHLEDevice\{0000180f-0000-1000-8000-00805f9b34fb}_020000000001\9&PARENT3&0&0050",
    ],
)
def test_real_id_shapes_from_first_hardware_run_group_to_their_mac(iid):
    import re

    expected = re.search(r"0200000000(\d\d)", iid).group(1)
    assert extract_mac(iid) == f"02:00:00:00:00:{expected}"


def test_all_zero_address_is_not_a_mac():
    assert (
        extract_mac(
            r"BTHENUM\{0000110B-0000-1000-8000-00805F9B34FB}_LOCALMFG&0002\7&AAAA&0&000000000000_C0"
        )
        is None
    )


def test_rank_zero_nodes_are_ordered_by_lower_battery_first():
    connected = Node(DEVICE_NODE, True, connected_value=True)
    hf_90 = Node(HF, True, battery_value=90)
    hf_80 = Node(
        HF.replace("_C00000000", "_C00000001"),
        True,
        battery_value=80,
    )
    devices, _ = group_nodes([connected, hf_90, hf_80])
    assert devices[0].battery_node is hf_80
    assert devices[0].battery_nodes == [hf_80, hf_90]
