"""Probe rendering, redaction and watch diff on synthetic data (no hardware, no Qt)."""

import argparse
from datetime import datetime

from budbattery.backend import cfgmgr, probe
from budbattery.backend.cfgmgr import Node

HF = (
    r"BTHENUM\{0000111E-0000-1000-8000-00805F9B34FB}_VID&0001FFFF_PID&0001"
    r"\7&1A2B3C4D&0&020000000001_C00000000"
)
DEV = r"BTHENUM\DEV_020000000001\7&1A2B3C4D&0&BLUETOOTHDEVICE_020000000001"
OTHER = r"BTHENUM\DEV_020000000002\7&AAAA&0&BLUETOOTHDEVICE_020000000002"
NO_MAC = r"BTHENUM\SOMETHING\ELSE"


def _snap(battery=84, connected=True, winrt="connected", extra_nodes=()):
    nodes = [
        Node(DEV, True, 0x180200A, 0, "Synthetic Buds", None, None),
        Node(HF, True, 0x180200A, 0, "Synthetic Buds Hands-Free", battery, connected),
        *extra_nodes,
    ]
    snap = probe.collect(nodes, with_winrt=False)
    snap.winrt["02:00:00:00:00:01"] = winrt
    return snap


# --- 4.1 rendering ---


def test_render_field_order_and_percent_format():
    text = probe.render(_snap())
    lines = [ln.strip() for ln in text.splitlines()]
    assert lines[0] == "Synthetic Buds  [02:00:00:00:00:01]"
    assert "battery: 84% (node: " + HF + ")" in lines
    order = [
        lines.index("battery: 84% (node: " + HF + ")"),
        lines.index("nodes:"),
        next(i for i, ln in enumerate(lines) if ln.startswith("cfgmgr {83DA6326")),
        next(i for i, ln in enumerate(lines) if ln.startswith("present:")),
        lines.index("winrt: connected"),
    ]
    assert order == sorted(order)
    assert "84 %" not in text


def test_battery_none_is_not_zero_percent():
    none_snap = probe.collect([Node(DEV, True, name="X")], with_winrt=False)
    zero_snap = probe.collect([Node(HF, True, name="X", battery_value=0)], with_winrt=False)
    assert "battery: none" in probe.render(none_snap)
    assert "battery: 0%" in probe.render(zero_snap)
    assert "battery: none" not in probe.render(zero_snap)


def test_missing_connected_property_shows_none_and_absent_node_shows_no():
    snap = probe.collect([Node(HF, False, name="X", battery_value=50)], with_winrt=False)
    text = probe.render(snap)
    assert "cfgmgr {83DA6326-97A6-4088-9453-A1923F573B29} 15: none" in text
    assert "present: no" in text


def test_unavailable_winrt_text_is_shown():
    text = probe.render(_snap(winrt=probe.winrt_status.UNAVAILABLE))
    assert "winrt: unavailable (install with: uv sync --group spike)" in text


def test_ungrouped_section_lists_node_without_mac():
    text = probe.render(_snap(extra_nodes=[Node(NO_MAC, True, name="Mystery")]))
    assert "ungrouped" in text
    assert NO_MAC in text


def test_empty_snapshot_message():
    assert "No Bluetooth device nodes found." in probe.render(probe.collect([], with_winrt=False))


def test_dump_renders_unknown_types_with_type_code_and_hex():
    dump = {HF: [(("{AAAAAAAA-0000-0000-0000-000000000000}", 7), cfgmgr.RawValue(0x0A, b"\x01"))]}
    text = probe.render_dump(dump)
    assert "{AAAAAAAA-0000-0000-0000-000000000000} 7: type=0x000A hex=01" in text


# --- 4.2 redaction ---


def test_one_mac_in_all_notations_maps_to_one_placeholder():
    r = probe.Redactor()
    r.learn_macs(["AA:BB:CC:DD:EE:FF"])
    text = "aa:bb:cc:dd:ee:ff AA-BB-CC-DD-EE-FF AABBCCDDEEFF BTHENUM\\DEV_aabbccddeeff\\X"
    out = r.redact(text)
    assert out == ("02:00:00:00:00:01 02-00-00-00-00-01 020000000001 BTHENUM\\DEV_020000000001\\X")
    assert "BBCC" not in out.upper()
    assert r.warnings == []


def test_mac_in_instance_id_is_learnt_without_being_told():
    r = probe.Redactor()
    out = r.redact(r"BTHENUM\DEV_AABBCCDDEEFF\X and AA:BB:CC:DD:EE:FF")
    assert "AABBCC" not in out.upper()
    assert out.count("02:00:00:00:00:01") == 1 and "020000000001" in out


def test_distinct_macs_get_distinct_placeholders_in_order_of_appearance():
    r = probe.Redactor()
    r.learn_macs(["AA:BB:CC:DD:EE:01", "AA:BB:CC:DD:EE:02"])
    out = r.redact("AA:BB:CC:DD:EE:02 then AA:BB:CC:DD:EE:01 then AA:BB:CC:DD:EE:02")
    assert out == "02:00:00:00:00:01 then 02:00:00:00:00:02 then 02:00:00:00:00:01"


def test_mapping_is_stable_across_calls():
    r = probe.Redactor()
    r.learn_macs(["AA:BB:CC:DD:EE:01", "AA:BB:CC:DD:EE:02"])
    assert r.redact("AA:BB:CC:DD:EE:01") == "02:00:00:00:00:01"
    assert r.redact("AA:BB:CC:DD:EE:02 AA:BB:CC:DD:EE:01") == "02:00:00:00:00:02 02:00:00:00:00:01"


def test_names_become_numbered_placeholders_longest_first():
    r = probe.Redactor()
    r.learn_names(["Earbuds", "Earbuds Hands-Free"])
    assert r.redact("Earbuds Hands-Free / Earbuds") == "Device 1 / Device 2"


def test_unknown_separated_mac_is_replaced_and_warned_without_leaking_it():
    r = probe.Redactor()
    out = r.redact("value AA:BB:CC:DD:EE:FF here")
    assert "AA:BB:CC:DD:EE:FF" not in out
    assert out == "value 02:00:00:00:00:01 here"
    assert len(r.warnings) == 1
    assert "AA:BB" not in r.warnings[0].upper() and "02:00:00:00:00:01" in r.warnings[0]


def test_unknown_mac_and_listed_device_get_different_placeholders():
    r = probe.Redactor()
    r.learn_macs(["11:22:33:44:55:66"])
    out = r.redact("AA:BB:CC:DD:EE:FF-11:22:33:44:55:66")
    assert out == "02:00:00:00:00:01-02:00:00:00:00:02"


def test_mac_bytes_inside_raw_hex_dump_are_replaced_forward_and_reversed():
    r = probe.Redactor()
    r.learn_macs(["AA:BB:CC:DD:EE:FF"])
    forward = "01" + "aabbccddeeff" + "02"
    reverse = "ffeeddccbbaa" + "99"
    out = r.redact(f"type=0x1003 hex={forward}{reverse}")
    assert out == "type=0x1003 hex=01" + "020000000001" + "02" + "010000000002" + "99"


def test_raw_hex_dump_uses_same_number_as_colon_form_and_keeps_other_bytes():
    r = probe.Redactor()
    r.learn_macs(["AA:BB:CC:DD:EE:FF"])
    out = r.redact("AA:BB:CC:DD:EE:FF hex=deadbeef")
    assert out == "02:00:00:00:00:01 hex=deadbeef"


def test_odd_looking_blob_without_mac_is_untouched():
    r = probe.Redactor()
    r.learn_macs(["AA:BB:CC:DD:EE:FF"])
    assert r.redact("hex=0123456789abcdef0123") == "hex=0123456789abcdef0123"


def test_placeholders_do_not_trigger_warning():
    r = probe.Redactor()
    r.redact("02:00:00:00:00:07")
    assert r.warnings == []


def test_redacted_report_contains_no_original_mac_or_name():
    snap = probe.collect(
        [Node(DEV.replace("020000000001", "AABBCCDDEEFF"), True, name="Secret Buds")],
        with_winrt=False,
    )
    r = probe.Redactor()
    r.learn(snap)
    out = r.redact(probe.render(snap))
    assert "AABBCC" not in out.upper() and "Secret" not in out


# --- 4.3 watch diff and CLI ---


def test_diff_reports_only_changed_fields():
    old = _snap(connected=True, winrt="connected")
    new = _snap(connected=False, winrt="disconnected")
    changes = probe.diff_snapshots(old, new)
    fields = {c.field.split(" ", 1)[-1] if " " in c.field else c.field: c for c in changes}
    assert len(changes) == 2
    assert fields["winrt"].old == "connected" and fields["winrt"].new == "disconnected"
    cfg = next(c for c in changes if "83DA6326" in c.field)
    assert (cfg.old, cfg.new) == ("true", "false")


def test_diff_battery_change_and_new_device():
    old = _snap(battery=84)
    new = _snap(battery=83, extra_nodes=[Node(OTHER, True, name="Other")])
    changes = probe.diff_snapshots(old, new)
    battery = next(c for c in changes if c.field == "battery" and c.mac == "02:00:00:00:00:01")
    assert (battery.old, battery.new) == ("84%", "83%")
    assert any(c.mac == "02:00:00:00:00:02" and c.old == "(absent)" for c in changes)


def test_no_changes_no_lines():
    assert probe.diff_snapshots(_snap(), _snap()) == []


def test_format_change_line():
    c = probe.Change("02:00:00:00:00:01", "battery", "84%", "83%")
    line = probe.format_change(c, datetime(2026, 1, 1, 9, 5, 7))
    assert line == "09:05:07 02:00:00:00:00:01 battery: 84% -> 83%"


def test_watch_prints_changes_and_exits_cleanly_on_ctrl_c():
    snaps = iter([_snap(battery=84), _snap(battery=83)])
    out, err = [], []

    def sleeper(_seconds):
        if len(out) >= 2:
            raise KeyboardInterrupt

    args = argparse.Namespace(redact=False, dump=False, watch=10)
    code = probe.run(
        args,
        out.append,
        err.append,
        sleep=sleeper,
        now=lambda: datetime(2026, 1, 1, 12, 0, 0),
        collector=lambda: next(snaps),
    )
    assert code == 0
    assert out[1] == "12:00:00 02:00:00:00:00:01 battery: 84% -> 83%\n"
    assert err == []


def test_run_with_redact_never_prints_real_mac():
    real = DEV.replace("020000000001", "AABBCCDDEEFF")
    snap = probe.collect([Node(real, True, name="Secret Buds", battery_value=1)], with_winrt=False)
    out, err = [], []
    args = argparse.Namespace(redact=True, dump=False, watch=None)
    assert probe.run(args, out.append, err.append, collector=lambda: snap) == 0
    joined = "".join(out)
    assert "AABBCC" not in joined.upper() and "Secret" not in joined
    assert err == []


def test_conflicting_battery_values_on_one_mac_are_all_reported():
    stale = Node(HF.replace("1A2B3C4D", "OLD00000"), False, name="X", battery_value=90)
    live = Node(HF, True, name="X", battery_value=100)
    text = probe.render(probe.collect([stale, live], with_winrt=False))
    assert f"battery: 100% (node: {HF})" in text
    assert "battery also on: 90% (not present, node: " in text


# --- code-review fixes: ADR 0017 battery rule, bounds, redaction, ungrouped rendering ---

_PAR1 = r"\7&1A2B3C4D&0&"
_PAR2 = r"\7&5E6F7A8B&0&"


def _two_transport_device():
    """Connected classic transport (90%) and a present BLE node with a stale 70%."""
    classic_dev = Node(DEV, True, connected_value=True)
    classic_hf = Node(HF, True, name="X", battery_value=90, connected_value=False)
    ble = Node(
        r"BTHLE\DEV_020000000001" + _PAR2 + "020000000001", True, battery_value=70,
        connected_value=False,
    )  # fmt: skip
    return [ble, classic_dev, classic_hf]  # BLE first in discovery order


def test_battery_prefers_node_on_connected_transport_not_discovery_order():
    snap = probe.collect(_two_transport_device(), with_winrt=False)
    (d,) = snap.devices
    assert d.battery == 90 and d.battery_confirmed
    assert "battery also on: 70%" in probe.render(snap)
    assert "battery note" not in probe.render(snap)


def test_battery_headline_is_flagged_when_nothing_is_connected_and_nodes_disagree():
    nodes = [Node(n.instance_id, n.present, name=n.name, battery_value=n.battery_value)
             for n in _two_transport_device()]  # fmt: skip
    snap = probe.collect(nodes, with_winrt=False)
    assert not snap.devices[0].battery_confirmed
    assert "battery note: no node on a connected transport; nodes disagree" in probe.render(snap)


def test_parent_token_comes_from_the_last_segment():
    assert Node(HF, True).parent_token == "7&1a2b3c4d"
    assert Node(NO_MAC, True).parent_token is None


def test_out_of_range_or_wrong_type_battery_values_are_not_percentages():
    for bad in (255, -1, 101, True, "84"):
        assert cfgmgr.battery_percent(bad) is None
    assert cfgmgr.battery_percent(0) == 0 and cfgmgr.battery_percent(100) == 100


def test_ungrouped_node_prints_battery_once_with_percent():
    snap = probe.collect([Node(NO_MAC, True, battery_value=5)], with_winrt=False)
    assert probe.render(snap).count("battery:") == 1
    assert "battery: 5%" in probe.render(snap)


def test_redactor_learns_every_name_property_and_matches_case_insensitively():
    old, new = "Old Name", "New Name"
    dump = {HF: [(cfgmgr.NAME_KEYS[0], new), (probe._BUS_DESC_KEY, old)], DEV: "error: x"}
    r = probe.Redactor()
    r.learn_dump(dump)
    out = r.redact("old name / OLD NAME / New Name")
    assert "old name" not in out.lower() and "new name" not in out.lower()
    assert out.split(" / ")[0] == out.split(" / ")[1]  # same placeholder for both spellings


def test_read_nodes_survives_one_unreadable_node(monkeypatch):
    ids = [HF, DEV]
    monkeypatch.setattr(cfgmgr, "list_bluetooth_instance_ids", lambda: ids)
    monkeypatch.setattr(cfgmgr, "_locate", lambda iid, flags: 1)
    monkeypatch.setattr(cfgmgr, "_status", lambda devinst: (0x180200A, 0))

    def fake_name(devinst):
        fake_name.calls += 1
        if fake_name.calls == 1:
            raise cfgmgr.CfgmgrError("CM_Get_DevNode_PropertyW", 0x0D)
        return "Fine"

    fake_name.calls = 0
    monkeypatch.setattr(cfgmgr, "_node_name", fake_name)
    monkeypatch.setattr(cfgmgr, "_read_property", lambda devinst, key: None)
    nodes = cfgmgr.read_nodes()
    assert [n.instance_id for n in nodes] == ids
    assert nodes[0].name is None and nodes[1].name == "Fine"


def test_failed_property_read_is_recorded_and_shown_not_silent(monkeypatch):
    monkeypatch.setattr(cfgmgr, "list_bluetooth_instance_ids", lambda: [HF])
    monkeypatch.setattr(cfgmgr, "_locate", lambda iid, flags: 1)
    monkeypatch.setattr(cfgmgr, "_status", lambda devinst: (0x180200A, 0))
    monkeypatch.setattr(cfgmgr, "_node_name", lambda devinst: "Fine")

    def fake_read(devinst, key):
        if key == cfgmgr.BATTERY_KEY:
            raise cfgmgr.CfgmgrError("CM_Get_DevNode_PropertyW", 0x0D)
        return True

    monkeypatch.setattr(cfgmgr, "_read_property", fake_read)
    (node,) = cfgmgr.read_nodes()
    assert node.name == "Fine" and node.connected_value is True  # others are kept
    assert node.battery_value is None and node.errors and node.errors[0].startswith("battery:")
    assert "unavailable: battery:" in probe.render(probe.collect([node], with_winrt=False))


def test_connected_node_without_parent_token_still_wins():
    live = Node(r"BTHENUM\DEV_020000000001\NOPARENT", True, battery_value=70, connected_value=True)
    stale = Node(HF, True, battery_value=90, connected_value=False)
    (d,) = probe.collect([stale, live], with_winrt=False).devices
    assert d.battery == 70 and d.battery_confirmed


def test_redactor_replaces_a_mac_stored_as_a_decimal_integer():
    mac = "02:00:00:00:00:09"
    r = probe.Redactor()
    r.learn_macs([mac])
    forward, little = (
        int("020000000009", 16),
        int.from_bytes(bytes.fromhex("020000000009"), "little"),
    )
    out = r.redact(f"a: {forward} b: {little} c: 1234567890123")
    assert str(forward) not in out and str(little) not in out and "1234567890123" in out


def test_watch_survives_a_failing_poll():
    calls = {"n": 0}

    def collector():
        calls["n"] += 1
        if calls["n"] == 2:
            raise cfgmgr.CfgmgrError("CM_Get_Device_ID_ListW", 0x0D)
        if calls["n"] >= 4:
            raise KeyboardInterrupt
        return _snap()

    out, err = [], []
    args = argparse.Namespace(redact=False, dump=False, watch=1)
    rc = probe.run(args, out.append, err.append, sleep=lambda s: None, collector=collector)
    assert rc == 0 and calls["n"] == 4 and any("poll failed" in e for e in err)


def test_integer_connected_flag_counts_as_connected():
    assert Node(HF, True, connected_value=1).connected
    assert not Node(HF, True, connected_value=0).connected
    assert not Node(HF, True, connected_value=False).connected


def test_generic_or_short_names_are_not_redacted_and_names_need_word_boundaries():
    r = probe.Redactor()
    r.learn_names(["Audio", "Bu", "Synth Buds"])
    out = r.redact("Audio Bu Synth Buds Synth Budsy battery")
    assert out.startswith("Audio Bu Device 1 ") and "Synth Budsy" in out


def test_two_nodes_on_the_connected_transport_disagree():
    connected = Node(DEV, True, connected_value=True)
    hf_90 = Node(HF, True, name="X", battery_value=90)
    hf_80 = Node(HF.replace("_C00000000", "_C00000001"), True, name="X", battery_value=80)
    text = probe.render(probe.collect([connected, hf_90, hf_80], with_winrt=False))
    assert "battery: 80%" in text
    assert "battery also on: 90%" in text


def test_headline_shows_the_device_node_name_not_the_battery_node_name():
    nodes = [
        Node(DEV, True, name="Example Buds", connected_value=True),
        Node(HF, True, name="Example Buds Hands-Free AG", battery_value=80),
    ]
    text = probe.render(probe.collect(nodes, with_winrt=False))
    assert text.splitlines()[0].strip().startswith("Example Buds  [")


def test_unconfirmed_value_is_still_shown_with_a_note_for_connected_devices():
    text = probe.render(_snap(battery=70, connected=True))
    assert "  battery: 70% (node: " + HF + ")" in text
    assert (
        "  note: the app shows a connected value only once it is confirmed "
        "(changed after connect, or 15 s; ADR 0024); it may pick another node than this probe"
    ) in text.splitlines()


def test_no_confirmation_note_for_a_disconnected_device():
    text = probe.render(_snap(battery=70, connected=False))
    assert "ADR 0024" not in text
