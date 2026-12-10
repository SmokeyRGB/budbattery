"""Device-change watcher: filter, parsing, subscriptions and radio lifecycle with a fake Win32."""

import logging
import struct
import sys
import threading
import time

import pytest

from budbattery.backend import device_events as de
from budbattery.backend.device_events import (
    CfgmgrDeviceEvents,
    DeviceEventsError,
    guid_from_bytes,
    guid_to_bytes,
    is_bluetooth_instance,
    parse_event,
)

L2CAP = "7EAE4030-B709-4AA8-AC55-E953829C9DAA"
UNKNOWN = "11111111-2222-3333-4444-555555555555"
BT_ID = "BTHENUM\\DEV_020000000001\\7&1&0&BLUETOOTHDEVICE_020000000001"
USB_ID = "USBSTOR\\Disk&Ven_Example\\1&2&0"


# --- pure ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "instance",
    [
        "BTHENUM\\DEV_020000000001\\7&1&0&BLUETOOTHDEVICE_020000000001",
        "BTHHFENUM\\BTHHFPAUDIO\\8&2&0&97",
        "BTHLE\\DEV_020000000001\\7&1&0&020000000001",
        "BTHLEDEVICE\\{00001800-0000-1000-8000-00805F9B34FB}_DEV_VID&01\\7&1&0&0000",
        "bthenum\\dev_020000000001\\7&1&0",
    ],
)
def test_bluetooth_instances_match(instance):
    assert is_bluetooth_instance(instance) is True


@pytest.mark.parametrize(
    "instance",
    [
        USB_ID,
        "SWD\\MMDEVAPI\\{0.0.0.00000000}.{11111111-2222-3333-4444-555555555555}",
        "BTHENUMX\\foo",
    ],
)
def test_other_instances_do_not_match(instance):
    assert is_bluetooth_instance(instance) is False


def instance_raw(iid):
    return struct.pack("<II", 2, 0) + iid.encode("utf-16-le") + b"\0\0"


def custom_raw(guid):
    return struct.pack("<II", 1, 0) + guid_to_bytes(guid) + struct.pack("<iI", -1, 10) + bytes(10)


def interface_raw(guid, link):
    return struct.pack("<II", 0, 0) + guid_to_bytes(guid) + link.encode("utf-16-le") + b"\0\0"


def test_guid_round_trip():
    text = de.HCI_EVENT
    raw = guid_to_bytes(text)
    assert len(raw) == 16
    assert guid_from_bytes(raw) == text
    assert guid_to_bytes(guid_from_bytes(raw)) == raw
    assert guid_to_bytes("{" + text.lower() + "}") == raw


def test_parse_event_layouts():
    assert parse_event(instance_raw(BT_ID)) == {"instance": BT_ID}
    assert parse_event(custom_raw(de.HCI_EVENT)) == {"guid": de.HCI_EVENT}
    link = "\\\\?\\BTH#MS_BTHBRB#0"
    assert parse_event(interface_raw(de.BTHPORT_INTERFACE, link)) == {
        "guid": de.BTHPORT_INTERFACE,
        "link": link,
    }


def test_parse_event_short_input():
    assert parse_event(b"") == {}
    assert parse_event(b"\x01\x00\x00") == {}
    assert parse_event(struct.pack("<II", 1, 0) + b"\0" * 4) == {}


def test_device_events_error_carries_the_code():
    err = DeviceEventsError("CM_Register_Notification", 0x1F)
    assert err.code == 0x1F
    assert str(err) == "CM_Register_Notification failed: 0x1F"


# --- fake Win32 ------------------------------------------------------------------------------


class FakeWin32:
    def __init__(self):
        self.calls = []  # (name, arg, thread ident)
        self.fns = {}  # kind -> fn
        self.kinds = {}  # registration -> kind
        self.radio_paths_list = ["\\\\?\\radio0"]
        self.fail_instances = False
        self.fail_interface = False
        self.fail_radio_register = False
        self.fail_open = False
        self.open_gate: threading.Event | None = None
        self._next = 100

    def _record(self, name, arg=None):
        self.calls.append((name, arg, threading.get_ident()))

    def _handle(self):
        self._next += 1
        return self._next

    def _register(self, kind, fail, fn):
        self._record("register_" + kind)
        if fail:
            raise DeviceEventsError("CM_Register_Notification", 0x1F)
        self.fns[kind] = fn
        reg = self._handle()
        self.kinds[reg] = kind
        return reg

    def register_instances(self, fn):
        return self._register("instances", self.fail_instances, fn)

    def register_radio_interface(self, fn):
        return self._register("interface", self.fail_interface, fn)

    def register_handle(self, handle, fn):
        return self._register("radio", self.fail_radio_register, fn)

    def unregister(self, registration):
        self._record("unregister", self.kinds[registration])

    def radio_paths(self):
        return list(self.radio_paths_list)

    def open_radio(self, path):
        self._record("open_radio", path)
        if self.open_gate is not None:
            self.open_gate.wait(5)
        if self.fail_open:
            raise DeviceEventsError("CreateFileW", 5)
        return self._handle()

    def close(self, handle):
        self._record("close", handle)

    def names(self, name):
        return [c for c in self.calls if c[0] == name]


class Harness:
    def __init__(self, stop_timeout_s=2.0, **flags):
        self.win32 = FakeWin32()
        for key, value in flags.items():
            setattr(self.win32, key, value)
        self.reports = 0
        self.raises = False
        self.events = CfgmgrDeviceEvents(self.win32, stop_timeout_s=stop_timeout_s)

    def on_change(self):
        self.reports += 1
        if self.raises:
            raise RuntimeError("boom")

    def start(self):
        return self.events.start(self.on_change)

    def fire(self, kind, action, raw=b""):
        t = threading.Thread(target=self.win32.fns[kind], args=(action, raw))
        t.start()
        t.join()
        return t.ident


def wait_for(predicate, what="condition"):
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError(f"timed out waiting for {what}")


def settle(h):
    """Wait until the worker has drained its queue."""
    wait_for(lambda: h.events._queue.empty(), "worker queue")
    time.sleep(0.05)


@pytest.fixture
def make():
    made = []

    def factory(**flags):
        h = Harness(**flags)
        made.append(h)
        return h

    yield factory
    for h in made:
        h.events.stop()


# --- reports ---------------------------------------------------------------------------------


def test_hci_event_reports_and_others_do_not(make):
    h = make()
    assert h.start() is True
    h.fire("radio", de.CUSTOMEVENT, custom_raw(de.HCI_EVENT))
    assert h.reports == 1
    h.fire("radio", de.CUSTOMEVENT, custom_raw(L2CAP))
    h.fire("radio", de.CUSTOMEVENT, custom_raw(UNKNOWN))
    assert h.reports == 1


def test_bluetooth_instance_events_report(make):
    h = make()
    h.start()
    h.fire("instances", de.INSTANCE_STARTED, instance_raw(BT_ID))
    assert h.reports == 1
    h.fire("instances", de.INSTANCE_REMOVED, instance_raw(USB_ID))
    h.fire("instances", de.INTERFACE_ARRIVAL, instance_raw(BT_ID))
    assert h.reports == 1


def test_one_failed_subscription_warns_once_and_the_rest_work(make, caplog):
    h = make(fail_instances=True)
    with caplog.at_level(logging.INFO, logger="budbattery.backend.device_events"):
        assert h.start() is True
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1 and "Bluetooth on/off" in warnings[0].getMessage()
    h.fire("radio", de.CUSTOMEVENT, custom_raw(de.HCI_EVENT))
    assert h.reports == 1


def test_all_subscriptions_failing_returns_false(make, caplog):
    h = make(fail_instances=True, fail_interface=True, fail_open=True)
    with caplog.at_level(logging.INFO, logger="budbattery.backend.device_events"):
        assert h.start() is False
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 3
    assert any("connect/disconnect subscription failed" in w.getMessage() for w in warnings)
    infos = [r.getMessage() for r in caplog.records if r.levelno == logging.INFO]
    assert any("none" in m for m in infos)


def test_no_radio_at_start_then_arrival_opens_once(make):
    h = make(radio_paths_list=[])
    assert h.start() is True
    assert h.win32.names("open_radio") == []
    h.win32.radio_paths_list = ["\\\\?\\radio0"]
    h.fire("interface", de.INTERFACE_ARRIVAL, interface_raw(de.BTHPORT_INTERFACE, "x"))
    wait_for(lambda: h.reports == 1, "report after arrival")
    assert len(h.win32.names("register_radio")) == 1
    h.fire("interface", de.INTERFACE_ARRIVAL, interface_raw(de.BTHPORT_INTERFACE, "x"))
    settle(h)
    assert len(h.win32.names("open_radio")) == 1
    assert h.reports == 1


# --- radio lifecycle -------------------------------------------------------------------------


def test_query_remove_only_closes_then_failed_reopens_on_the_worker(make):
    """Merges the old query-remove and query-remove-failed tests (design D5)."""
    h = make()
    h.start()
    callback_thread = h.fire("radio", de.QUERYREMOVE)
    settle(h)
    closes = h.win32.names("close")
    assert len(closes) == 1 and closes[0][2] == callback_thread
    assert h.win32.names("unregister") == []  # the registration stays
    assert h.reports == 0
    h.fire("radio", de.QUERYREMOVEFAILED)
    wait_for(lambda: len(h.win32.names("open_radio")) == 2, "second open")
    wait_for(lambda: h.reports == 1, "report")
    unregisters = h.win32.names("unregister")
    worker = next(t for t in threading.enumerate() if t.name == "device-events")
    assert [c[1] for c in unregisters] == ["radio"]
    assert unregisters[0][2] == worker.ident != callback_thread
    assert len(h.win32.names("register_radio")) == 2


def test_remove_complete_opens_a_second_radio(make):
    h = make(radio_paths_list=["\\\\?\\radio0", "\\\\?\\radio1"])
    h.start()
    h.win32.radio_paths_list = ["\\\\?\\radio1"]
    h.fire("radio", de.REMOVECOMPLETE)
    wait_for(
        lambda: ("open_radio", "\\\\?\\radio1") in [c[:2] for c in h.win32.calls],
        "open of the second radio",
    )
    wait_for(lambda: h.reports == 2, "removal and opened reports")
    assert len(h.win32.names("register_radio")) == 2
    assert len(h.win32.names("unregister")) == 1


def test_arrival_during_start_opens_once(make):
    h = make()
    h.win32.open_gate = threading.Event()
    result = []
    t = threading.Thread(target=lambda: result.append(h.start()))
    t.start()
    wait_for(lambda: h.win32.names("open_radio"), "first open")
    h.fire("interface", de.INTERFACE_ARRIVAL, interface_raw(de.BTHPORT_INTERFACE, "x"))
    h.win32.open_gate.set()
    t.join(5)
    settle(h)
    assert result == [True]
    assert len(h.win32.names("register_radio")) == 1


def test_slow_open_during_stop_leaves_nothing_registered(make):
    h = make(radio_paths_list=[], stop_timeout_s=0.1)
    h.start()
    h.win32.radio_paths_list = ["\\\\?\\radio0"]
    gate = h.win32.open_gate = threading.Event()
    h.fire("interface", de.INTERFACE_ARRIVAL, interface_raw(de.BTHPORT_INTERFACE, "x"))
    wait_for(lambda: h.win32.names("open_radio"), "blocked open")
    began = time.monotonic()
    h.events.stop()
    assert time.monotonic() - began < 1
    gate.set()
    time.sleep(0.3)
    registered = len(h.win32.names("register_radio"))
    unregistered = [c for c in h.win32.names("unregister") if c[1] == "radio"]
    assert registered == len(unregistered)
    opened = len(h.win32.names("open_radio"))
    assert opened == len(h.win32.names("close"))


@pytest.mark.parametrize(("code", "kept"), [(5, True), (0, False)])
def test_failed_unregister_keeps_the_callback(code, kept):
    w = object.__new__(de._Win32)

    class Cfg:
        CM_Unregister_Notification = staticmethod(lambda handle: code)

    w._cfg = Cfg()
    w._callbacks = {7: object()}
    w.unregister(7)
    assert (7 in w._callbacks) is kept


def test_remove_complete_reports_and_arrival_recovers(make):
    h = make()
    h.start()
    h.fire("radio", de.REMOVECOMPLETE)
    assert h.reports == 1
    wait_for(lambda: len(h.win32.names("unregister")) == 1, "unregister")
    h.fire("interface", de.INTERFACE_ARRIVAL, interface_raw(de.BTHPORT_INTERFACE, "x"))
    wait_for(lambda: h.reports == 2, "report after re-open")
    assert len(h.win32.names("register_radio")) == 2


def test_arrival_while_the_drop_is_still_queued_reopens(make):
    """Regression (04b review): an arrival that comes before the worker has dropped the old
    radio must still re-open it (quick driver restart)."""
    h = make()
    h.start()
    gate = threading.Event()
    original_drop = h.events._drop_radio

    def gated_drop():
        gate.wait(2)
        original_drop()

    h.events._drop_radio = gated_drop
    h.fire("radio", de.REMOVECOMPLETE)  # the worker now waits inside the drop
    h.fire("interface", de.INTERFACE_ARRIVAL, interface_raw(de.BTHPORT_INTERFACE, "x"))
    gate.set()
    wait_for(lambda: len(h.win32.names("open_radio")) == 2, "re-open after the drop")
    wait_for(lambda: h.reports == 2, "report after re-open")
    assert len(h.win32.names("register_radio")) == 2


# --- stop ------------------------------------------------------------------------------------


def test_stop_twice_unregisters_once_and_silences_callbacks(make):
    h = make()
    h.start()
    h.events.stop()
    h.events.stop()
    kinds = sorted(c[1] for c in h.win32.names("unregister"))
    assert kinds == ["instances", "interface", "radio"]
    assert len(h.win32.names("close")) == 1
    h.fire("radio", de.CUSTOMEVENT, custom_raw(de.HCI_EVENT))
    h.fire("instances", de.INSTANCE_STARTED, instance_raw(BT_ID))
    assert h.reports == 0


def test_stop_with_open_queued_registers_nothing_afterwards(make):
    h = make(radio_paths_list=[])
    h.start()
    h.win32.radio_paths_list = ["\\\\?\\radio0"]
    h.fire("interface", de.INTERFACE_ARRIVAL, interface_raw(de.BTHPORT_INTERFACE, "x"))
    h.events.stop()
    registered = len(h.win32.names("register_radio"))
    unregistered = [c for c in h.win32.names("unregister") if c[1] == "radio"]
    assert registered == len(unregistered)  # nothing left registered
    time.sleep(0.05)
    assert len(h.win32.names("register_radio")) == registered


def test_raising_on_change_is_logged_and_callback_returns(make, caplog):
    h = make()
    h.raises = True
    h.start()
    with caplog.at_level(logging.ERROR, logger="budbattery.backend.device_events"):
        h.fire("radio", de.CUSTOMEVENT, custom_raw(de.HCI_EVENT))
    assert h.reports == 1
    assert any(r.levelno == logging.ERROR for r in caplog.records)


@pytest.mark.skipif(sys.platform != "win32", reason="needs cfgmgr32")
def test_real_start_and_stop_round_trip():
    events = CfgmgrDeviceEvents()
    try:
        assert events.start(lambda: None) is True
    finally:
        events.stop()
    assert not [t for t in threading.enumerate() if t.name == "device-events"]
