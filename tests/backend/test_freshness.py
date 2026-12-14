"""NodeHistory on synthetic nodes with a fake clock (change 06b, ADR 0024; no Qt, no hardware)."""

import subprocess
import sys

import pytest

from budbattery.backend.cfgmgr import LOCATE_FAILED, Node, group_nodes
from budbattery.backend.freshness import NodeHistory

SETTLE = 15.0


def _hf(token, mac="020000000001", suffix="C00000000"):
    return (
        r"BTHENUM\{0000111E-0000-1000-8000-00805F9B34FB}_VID&0001FFFF_PID&0001"
        rf"\8&{token}&0&{mac}_{suffix}"
    )


C1 = _hf("AAAA0001")
L1 = r"BTHLE\Dev_020000000001\8&AAAA0002&0&020000000001"
NO_TOKEN = r"BTHENUM\DEV_020000000001\BLUETOOTHDEVICE_020000000001"


def _devices(*nodes):
    devices, _ = group_nodes(list(nodes))
    return devices


def _node(iid, battery=None, connected=False):
    return Node(iid, True, battery_value=battery, connected_value=connected)


def _scan(history, now, *nodes):
    devices = _devices(*nodes)
    history.observe(devices, now)
    return devices, history.view(now, SETTLE)


def test_link_up_down_and_up_again_gets_a_new_up_time():
    h = NodeHistory()
    devices, view = _scan(h, 0.0, _node(C1, 90, True))
    node = devices[0].nodes[0]
    assert view.link_up_since(devices[0], node) == 0.0
    devices, view = _scan(h, 5.0, _node(C1, 90, True))
    assert view.link_up_since(devices[0], devices[0].nodes[0]) == 0.0
    devices, view = _scan(h, 6.0, _node(C1, 90, False))
    assert view.link_up_since(devices[0], devices[0].nodes[0]) is None
    devices, view = _scan(h, 40.0, _node(C1, 90, True))
    assert view.link_up_since(devices[0], devices[0].nodes[0]) == 40.0


def test_first_sighting_is_not_a_change_and_a_change_is_detected():
    h = NodeHistory()
    devices, view = _scan(h, 0.0, _node(C1, 90, True))
    assert view.last_change(devices[0].nodes[0]) is None
    devices, view = _scan(h, 3.0, _node(C1, 90, True))
    assert view.last_change(devices[0].nodes[0]) is None
    devices, view = _scan(h, 4.0, _node(C1, 80, True))
    assert view.last_change(devices[0].nodes[0]) == 4.0


def test_a_missing_value_is_not_a_change():
    h = NodeHistory()
    _scan(h, 0.0, _node(C1, 90, True))
    devices, view = _scan(h, 1.0, _node(C1, None, True))
    assert view.last_change(devices[0].nodes[0]) is None
    devices, view = _scan(h, 2.0, _node(C1, 90, True))
    assert view.last_change(devices[0].nodes[0]) is None  # same value as the last one seen


def test_confirmed_by_a_change_before_the_settle_time():
    h = NodeHistory()
    _scan(h, 0.0, _node(L1, 70, True))
    devices, view = _scan(h, 2.0, _node(L1, 70, True))
    assert not view.confirmed(devices[0], devices[0].nodes[0])
    devices, view = _scan(h, 3.0, _node(L1, 90, True))
    assert view.confirmed(devices[0], devices[0].nodes[0])


def test_a_change_before_the_link_came_up_does_not_confirm():
    h = NodeHistory()
    _scan(h, 0.0, _node(L1, 70, False))
    _scan(h, 1.0, _node(L1, 90, False))  # changed while the link was down
    devices, view = _scan(h, 2.0, _node(L1, 90, True))
    assert not view.confirmed(devices[0], devices[0].nodes[0])


def test_confirmed_by_the_settle_time_without_a_change():
    h = NodeHistory()
    _scan(h, 0.0, _node(C1, 80, True))
    devices, view = _scan(h, 14.9, _node(C1, 80, True))
    assert not view.confirmed(devices[0], devices[0].nodes[0])
    devices, view = _scan(h, 15.0, _node(C1, 80, True))
    assert view.confirmed(devices[0], devices[0].nodes[0])


def test_a_link_already_up_at_the_first_observation_counts_as_up_then():
    h = NodeHistory()
    devices, view = _scan(h, 1000.0, _node(C1, 80, True))
    node = devices[0].nodes[0]
    assert view.link_up_since(devices[0], node) == 1000.0
    assert not view.confirmed(devices[0], node)


def test_a_node_on_a_down_link_is_never_confirmed():
    h = NodeHistory()
    devices, view = _scan(h, 0.0, _node(C1, 80, False))
    assert not view.confirmed(devices[0], devices[0].nodes[0])
    devices, view = _scan(h, 100.0, _node(C1, 80, False))
    assert not view.confirmed(devices[0], devices[0].nodes[0])


def test_nodes_sharing_a_token_share_the_link():
    h = NodeHistory()
    dev = r"BTHENUM\DEV_020000000001\8&AAAA0001&0&BLUETOOTHDEVICE_020000000001"
    devices, view = _scan(h, 7.0, _node(dev, None, True), _node(C1, 80, False))
    assert view.link_up_since(devices[0], devices[0].nodes[1]) == 7.0


def test_tokens_are_compared_only_within_one_mac():
    h = NodeHistory()
    other = _hf("AAAA0001", mac="020000000002")  # the same token on another MAC
    devices, view = _scan(h, 0.0, _node(C1, 80, True), _node(other, 60, False))
    by_mac = {d.mac: d for d in devices}
    mac1, mac2 = by_mac["02:00:00:00:00:01"], by_mac["02:00:00:00:00:02"]
    assert view.link_up_since(mac1, mac1.nodes[0]) == 0.0
    assert view.link_up_since(mac2, mac2.nodes[0]) is None
    devices, view = _scan(h, 5.0, _node(C1, 80, False), _node(other, 60, True))
    by_mac = {d.mac: d for d in devices}
    mac1, mac2 = by_mac["02:00:00:00:00:01"], by_mac["02:00:00:00:00:02"]
    assert view.link_up_since(mac1, mac1.nodes[0]) is None
    assert view.link_up_since(mac2, mac2.nodes[0]) == 5.0


def test_a_node_without_a_parent_token_is_its_own_link():
    h = NodeHistory()
    other = _node(r"BTHENUM\DEV_020000000001\XYZ&0&BLUETOOTHDEVICE_020000000001", 50, False)
    assert other.parent_token is None and _node(NO_TOKEN).parent_token is None
    devices, view = _scan(h, 2.0, _node(NO_TOKEN, 80, True), other)
    d = devices[0]
    assert view.link_up_since(d, d.nodes[0]) == 2.0
    assert view.link_up_since(d, d.nodes[1]) is None  # not tied to the first node's link


def test_vanished_ids_are_pruned():
    h = NodeHistory()
    _scan(h, 0.0, _node(C1, 90, True), _node(L1, 70, True))
    _scan(h, 1.0, _node(C1, 80, True), _node(L1, 60, True))
    devices, _ = _scan(h, 2.0, _node(C1, 80, True))
    assert set(h._last_value) == {C1} and set(h._changed) == {C1}
    assert len(h._link_up) == 1
    # The vanished node comes back as a first sighting: no change remembered.
    devices, view = _scan(h, 3.0, _node(C1, 80, True), _node(L1, 50, True))
    assert view.last_change(devices[0].nodes[1]) is None
    assert view.last_change(devices[0].nodes[0]) == 1.0


def test_a_link_missing_from_a_scan_is_forgotten():
    h = NodeHistory()
    _scan(h, 0.0, _node(C1, 90, True))
    _scan(h, 1.0)  # nothing known
    devices, view = _scan(h, 2.0, _node(C1, 90, True))
    assert view.link_up_since(devices[0], devices[0].nodes[0]) == 2.0


def _unknown(iid, battery, error):
    return Node(iid, True, battery_value=battery, connected_value=None, errors=(error,))


@pytest.mark.parametrize("error", ["connected: test", LOCATE_FAILED])
def test_a_failed_connected_read_keeps_the_link_and_its_up_time(error):
    h = NodeHistory()
    _scan(h, 0.0, _node(C1, 80, True))
    devices, view = _scan(h, 5.0, _unknown(C1, 80, error))
    assert view.link_up_since(devices[0], devices[0].nodes[0]) == 0.0
    devices, view = _scan(h, 15.0, _node(C1, 80, True))
    node = devices[0].nodes[0]
    assert view.link_up_since(devices[0], node) == 0.0
    assert view.confirmed(devices[0], node)  # the settle time counts from the original link-up


@pytest.mark.parametrize("error", ["connected: test", LOCATE_FAILED])
def test_an_unknown_connected_flag_adds_no_link_up(error):
    h = NodeHistory()
    devices, view = _scan(h, 0.0, _unknown(C1, 80, error))
    assert view.link_up_since(devices[0], devices[0].nodes[0]) is None
    assert h._link_up == {}


DEV_T1 = r"BTHENUM\DEV_020000000001\8&AAAA0001&0&BLUETOOTHDEVICE_020000000001"


def test_a_clean_false_on_one_node_drops_the_link_although_a_sibling_read_failed():
    h = NodeHistory()
    _scan(h, 0.0, _node(DEV_T1, None, True), _node(C1, 80, False))
    devices, view = _scan(h, 5.0, _node(DEV_T1, None, False), _unknown(C1, 80, "connected: test"))
    assert view.link_up_since(devices[0], devices[0].nodes[0]) is None
    devices, view = _scan(h, 40.0, _node(DEV_T1, None, True), _node(C1, 80, False))
    node = devices[0].nodes[1]
    assert view.link_up_since(devices[0], node) == 40.0
    assert not view.confirmed(devices[0], node)
    devices, view = _scan(h, 55.0, _node(DEV_T1, None, True), _node(C1, 80, False))
    assert view.confirmed(devices[0], devices[0].nodes[1])


def test_forget_links_clears_link_up_times_but_keeps_change_times():
    h = NodeHistory()
    _scan(h, 0.0, _node(C1, 90, True))
    devices, view = _scan(h, 4.0, _node(C1, 80, True))
    node = devices[0].nodes[0]
    assert view.link_up_since(devices[0], node) == 0.0
    h.forget_links()
    view = h.view(5.0, SETTLE)
    assert view.link_up_since(devices[0], node) is None
    assert view.last_change(node) == 4.0
    assert not view.confirmed(devices[0], node)


def test_a_clean_scan_with_connected_false_drops_the_link():
    h = NodeHistory()
    _scan(h, 0.0, _node(C1, 80, True))
    devices, view = _scan(h, 1.0, _node(C1, 80, False))
    assert view.link_up_since(devices[0], devices[0].nodes[0]) is None


def test_a_view_is_a_snapshot_of_the_history():
    h = NodeHistory()
    devices, view = _scan(h, 0.0, _node(C1, 80, True))
    node = devices[0].nodes[0]
    _scan(h, 20.0, _node(C1, 80, False))  # the link drops after the view was taken
    _scan(h, 21.0, _node(C1, 70, False))
    assert view.link_up_since(devices[0], node) == 0.0
    assert view.last_change(node) is None
    assert not view.confirmed(devices[0], node)  # at 0.0 the settle time had not passed
    later = h.view(20.0, SETTLE)
    assert later.link_up_since(devices[0], node) is None
    assert not later.confirmed(devices[0], node)


def test_a_view_keeps_its_confirmed_result_when_the_link_drops_later():
    h = NodeHistory()
    _scan(h, 0.0, _node(C1, 80, True))
    devices, view = _scan(h, 15.0, _node(C1, 80, True))
    node = devices[0].nodes[0]
    assert view.confirmed(devices[0], node)
    _scan(h, 16.0, _node(C1, 80, False))
    assert view.confirmed(devices[0], node)
    assert view.link_up_since(devices[0], node) == 0.0


def test_change_since_link_up_ignores_a_change_before_the_current_link():
    h = NodeHistory()
    _scan(h, 0.0, _node(L1, 70, True))
    _scan(h, 1.0, _node(L1, 90, True))  # changed during the first link
    _scan(h, 2.0, _node(L1, 90, False))  # link down
    devices, view = _scan(h, 10.0, _node(L1, 90, True))  # new link
    node = devices[0].nodes[0]
    assert view.last_change(node) == 1.0
    assert view.change_since_link_up(devices[0], node) is None
    devices, view = _scan(h, 12.0, _node(L1, 80, True))
    assert view.change_since_link_up(devices[0], devices[0].nodes[0]) == 12.0


def test_change_since_link_up_is_none_without_a_link():
    h = NodeHistory()
    _scan(h, 0.0, _node(L1, 70, False))
    devices, view = _scan(h, 1.0, _node(L1, 90, False))
    assert view.last_change(devices[0].nodes[0]) == 1.0
    assert view.change_since_link_up(devices[0], devices[0].nodes[0]) is None


def test_importing_freshness_loads_no_qt_module():
    code = (
        "import sys\n"
        "import budbattery.backend.freshness\n"
        "bad = sorted(m for m in sys.modules if m.split('.')[0].startswith(('PySide', 'Qt')))\n"
        "assert not bad, bad\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
