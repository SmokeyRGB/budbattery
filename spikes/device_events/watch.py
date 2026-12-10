"""Spike for change 04b: which Windows notifications fire when a Bluetooth device changes?

Run:  uv run python spikes/device_events/watch.py [--winrt] [--sample-ms N]

Sources (one line each when started: "subscribed" or "failed: ..."):
  [a] CM_Register_Notification, all device interfaces (arrival and removal)
  [b] CM_Register_Notification, all device instances (enumerated, started, removed)
  [c] CM_Register_Notification on the Bluetooth radio handle (custom events, HCI connect/disconnect)
  [d] sampler: read_nodes() every --sample-ms, prints changes of connected flag and battery value
  [e] WinRT DeviceWatcher for Bluetooth devices (only with --winrt; needs `uv sync --group spike`)
Each line: local time, source tag, BT (Bluetooth) or -- (other), details.

Owner run steps. Type a short note and press Enter before each step (it is echoed as a
[note] line). End with Ctrl+C.
  1. Connect the headset (3 times).
  2. Disconnect the headset by powering it off (3 times).
  3. Put the earbuds into the case.
  4. Take the earbuds out of the case.
  5. Switch Bluetooth off, then on, in Windows Settings.
  6. Plug in a USB stick (negative check).
  7. Put the PC to sleep, resume it, then connect the headset.

Paste the console output into chat. It contains real MACs and names: never commit it.
"""

from __future__ import annotations

import argparse
import ctypes
import sys
import threading
import traceback
from ctypes import wintypes
from datetime import datetime

from budbattery.backend.cfgmgr import BLUETOOTH_ENUMERATORS, read_nodes

BTHPORT_GUID = "0850302A-B344-4FDA-9BE9-90576B8D46F0"  # GUID_BTHPORT_DEVICE_INTERFACE

FILTER_DEVICEINTERFACE = 0
FILTER_DEVICEHANDLE = 1
FILTER_DEVICEINSTANCE = 2
FLAG_ALL_INTERFACE_CLASSES = 0x1
FLAG_ALL_DEVICE_INSTANCES = 0x2

ACTIONS = {
    0: "INTERFACE_ARRIVAL",
    1: "INTERFACE_REMOVAL",
    2: "QUERYREMOVE",
    3: "QUERYREMOVEFAILED",
    4: "REMOVEPENDING",
    5: "REMOVECOMPLETE",
    6: "CUSTOMEVENT",
    7: "INSTANCE_ENUMERATED",
    8: "INSTANCE_STARTED",
    9: "INSTANCE_REMOVED",
}

KNOWN_EVENTS = {
    "FC240062-1541-49BE-B463-84C4DCD7BF7F": "HCI_EVENT",
    "7EAE4030-B709-4AA8-AC55-E953829C9DAA": "L2CAP_EVENT",
    "EA3B5B82-26EE-450E-B0D8-D26FE30A3869": "RADIO_IN_RANGE",
    "E28867C9-C2AA-4CED-B969-4570866037C4": "RADIO_OUT_OF_RANGE",
    "547247E6-45BB-4C33-AF8C-C00EFE15A71D": "HCI_VENDOR_EVENT",
}

FILE_SHARE_READ_WRITE = 3
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = wintypes.HANDLE(-1).value

# --- Pure helpers -------------------------------------------------------------------------


def _norm_guid(text: str) -> str:
    return text.strip().strip("{}").upper()


def is_bluetooth(text: str | None = None, class_guid: str | None = None) -> bool:
    """True for the Bluetooth radio interface class, or text (instance ID or interface path)
    that starts with a Bluetooth enumerator."""
    if class_guid is not None and _norm_guid(class_guid) == BTHPORT_GUID:
        return True
    if text:
        t = text[4:] if text.startswith("\\\\?\\") else text
        t = t.replace("#", "\\").upper()
        return any(t.startswith(f"{e}\\") for e in BLUETOOTH_ENUMERATORS)
    return False


def format_mac(value: int) -> str:
    h = f"{value & 0xFFFFFFFFFFFF:012X}"
    return ":".join(h[i : i + 2] for i in range(0, 12, 2))


# --- ctypes -------------------------------------------------------------------------------


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def from_string(cls, text: str) -> GUID:
        h = _norm_guid(text).replace("-", "")
        return cls(
            int(h[0:8], 16),
            int(h[8:12], 16),
            int(h[12:16], 16),
            (ctypes.c_ubyte * 8)(*bytes.fromhex(h[16:])),
        )

    @classmethod
    def from_bytes(cls, data: bytes) -> GUID:
        g = cls()
        ctypes.memmove(ctypes.byref(g), data[:16], 16)
        return g

    def __str__(self) -> str:
        d4 = bytes(self.Data4).hex().upper()
        return f"{self.Data1:08X}-{self.Data2:04X}-{self.Data3:04X}-{d4[:4]}-{d4[4:]}"


class _DeviceInterface(ctypes.Structure):
    _fields_ = [("ClassGuid", GUID)]


class _DeviceHandle(ctypes.Structure):
    _fields_ = [("hTarget", wintypes.HANDLE)]


class _DeviceInstance(ctypes.Structure):
    _fields_ = [("InstanceId", ctypes.c_wchar * 200)]


class _FilterUnion(ctypes.Union):
    _fields_ = [
        ("DeviceInterface", _DeviceInterface),
        ("DeviceHandle", _DeviceHandle),
        ("DeviceInstance", _DeviceInstance),
    ]


class CM_NOTIFY_FILTER(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("Flags", wintypes.DWORD),
        ("FilterType", wintypes.DWORD),
        ("Reserved", wintypes.DWORD),
        ("u", _FilterUnion),
    ]


CALLBACK = ctypes.WINFUNCTYPE(
    wintypes.DWORD,
    wintypes.HANDLE,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
)

_cfg = None
_k32 = None
_callbacks: list = []  # callback objects must stay referenced for the whole run
_registrations: list[wintypes.HANDLE] = []
_radio_handle: int | None = None
_print_lock = threading.Lock()


def _load() -> None:
    global _cfg, _k32
    cfg = ctypes.WinDLL("cfgmgr32")
    cfg.CM_Register_Notification.argtypes = [
        ctypes.POINTER(CM_NOTIFY_FILTER),
        ctypes.c_void_p,
        CALLBACK,
        ctypes.POINTER(wintypes.HANDLE),
    ]
    cfg.CM_Register_Notification.restype = wintypes.DWORD
    cfg.CM_Unregister_Notification.argtypes = [wintypes.HANDLE]
    cfg.CM_Unregister_Notification.restype = wintypes.DWORD
    cfg.CM_Get_Device_Interface_List_SizeW.argtypes = [
        ctypes.POINTER(wintypes.ULONG),
        ctypes.POINTER(GUID),
        wintypes.LPCWSTR,
        wintypes.ULONG,
    ]
    cfg.CM_Get_Device_Interface_List_SizeW.restype = wintypes.DWORD
    cfg.CM_Get_Device_Interface_ListW.argtypes = [
        ctypes.POINTER(GUID),
        wintypes.LPCWSTR,
        ctypes.c_wchar_p,
        wintypes.ULONG,
        wintypes.ULONG,
    ]
    cfg.CM_Get_Device_Interface_ListW.restype = wintypes.DWORD
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.CloseHandle.restype = wintypes.BOOL
    _cfg, _k32 = cfg, k32


# --- Output -------------------------------------------------------------------------------


def emit(tag: str, text: str, bt: bool | None = None) -> None:
    """One output line: local time, [tag], BT/-- (if bt is not None), text."""
    now = datetime.now()
    stamp = now.strftime("%H:%M:%S.") + f"{now.microsecond // 1000:03d}"
    mark = "" if bt is None else ("BT " if bt else "-- ")
    with _print_lock:
        print(f"{stamp} [{tag}] {mark}{text}", flush=True)


# --- Notification sources -----------------------------------------------------------------


def _wstr(data: bytes) -> str:
    text = data.decode("utf-16-le", errors="replace")
    return text.split("\x00", 1)[0]


def _parse_event(ptr: int, size: int) -> dict:
    raw = ctypes.string_at(ptr, size) if ptr and size else b""
    out: dict = {"filter_type": int.from_bytes(raw[0:4], "little") if len(raw) >= 4 else None}
    ft = out["filter_type"]
    if ft == FILTER_DEVICEINTERFACE and len(raw) >= 24:
        out["guid"] = str(GUID.from_bytes(raw[8:24]))
        out["link"] = _wstr(raw[24:])
    elif ft == FILTER_DEVICEINSTANCE:
        out["instance"] = _wstr(raw[8:])
    elif ft == FILTER_DEVICEHANDLE and len(raw) >= 32:
        out["guid"] = str(GUID.from_bytes(raw[8:24]))
        data_size = int.from_bytes(raw[28:32], "little")
        out["data"] = raw[32 : 32 + data_size]
        out["data_size"] = data_size
    return out


def _describe_a(action: str, ev: dict) -> tuple[str, bool]:
    guid, link = ev.get("guid", "?"), ev.get("link", "")
    return f"{action} class={guid} {link}", is_bluetooth(link, guid)


def _describe_b(action: str, ev: dict) -> tuple[str, bool]:
    iid = ev.get("instance", "")
    return f"{action} {iid}", is_bluetooth(iid)


def _describe_c(action: str, ev: dict) -> tuple[str, bool]:
    if action != "CUSTOMEVENT":
        return action, True
    guid = ev.get("guid", "?")
    data: bytes = ev.get("data", b"")
    name = KNOWN_EVENTS.get(guid, "unknown")
    text = f"{action} {guid} ({name}) size={ev.get('data_size')} data={data.hex()}"
    if name == "HCI_EVENT" and len(data) >= 10:
        addr = format_mac(int.from_bytes(data[0:8], "little"))
        text += f" -> addr={addr} connectionType={data[8]} connected={data[9]}"
    return text, True


def _make_callback(tag: str, describe) -> CALLBACK:
    def handler(hnotify, context, action, event_data, event_size):
        try:
            name = ACTIONS.get(action, f"ACTION_{action}")
            ev = _parse_event(event_data, event_size)
            text, bt = describe(name, ev)
            emit(tag, text, bt)
        except Exception:
            emit("x", f"callback {tag} raised: " + traceback.format_exc().replace("\n", " | "))
        return 0  # ERROR_SUCCESS

    cb = CALLBACK(handler)
    _callbacks.append(cb)
    return cb


def _register(tag: str, filt: CM_NOTIFY_FILTER, describe) -> bool:
    try:
        filt.cbSize = ctypes.sizeof(CM_NOTIFY_FILTER)
        handle = wintypes.HANDLE()
        cb = _make_callback(tag, describe)
        cr = _cfg.CM_Register_Notification(ctypes.byref(filt), None, cb, ctypes.byref(handle))
        if cr != 0:
            emit(tag, f"failed: CR=0x{cr:02X}")
            return False
        _registrations.append(handle)
        emit(tag, "subscribed")
        return True
    except Exception as exc:
        emit(tag, f"failed: {exc!r}")
        return False


def start_a() -> None:
    filt = CM_NOTIFY_FILTER(FilterType=FILTER_DEVICEINTERFACE, Flags=FLAG_ALL_INTERFACE_CLASSES)
    _register("a", filt, _describe_a)


def start_b() -> None:
    filt = CM_NOTIFY_FILTER(FilterType=FILTER_DEVICEINSTANCE, Flags=FLAG_ALL_DEVICE_INSTANCES)
    _register("b", filt, _describe_b)


def _first_radio_interface() -> str | None:
    guid = GUID.from_string(BTHPORT_GUID)
    size = wintypes.ULONG(0)
    cr = _cfg.CM_Get_Device_Interface_List_SizeW(ctypes.byref(size), ctypes.byref(guid), None, 0)
    if cr != 0 or size.value <= 1:
        return None
    buf = ctypes.create_unicode_buffer(size.value)
    cr = _cfg.CM_Get_Device_Interface_ListW(ctypes.byref(guid), None, buf, size.value, 0)
    if cr != 0:
        return None
    paths = [p for p in ctypes.wstring_at(buf, size.value).split("\x00") if p]
    return paths[0] if paths else None


def start_c() -> None:
    global _radio_handle
    try:
        path = _first_radio_interface()
        if path is None:
            emit("c", "failed: no Bluetooth radio interface")
            return
        handle = _k32.CreateFileW(path, 0, FILE_SHARE_READ_WRITE, None, OPEN_EXISTING, 0, None)
        if handle is None or handle == INVALID_HANDLE_VALUE:
            emit("c", f"failed: CreateFile error {ctypes.get_last_error()}")
            return
        _radio_handle = handle
        filt = CM_NOTIFY_FILTER(FilterType=FILTER_DEVICEHANDLE, Flags=0)
        filt.u.DeviceHandle.hTarget = handle
        _register("c", filt, _describe_c)
    except Exception as exc:
        emit("c", f"failed: {exc!r}")


def _sampler(interval: float, stop: threading.Event) -> None:
    previous: dict[str, tuple] | None = None
    while not stop.is_set():
        try:
            current = {
                n.instance_id: (n.present, n.connected_value, n.battery_value) for n in read_nodes()
            }
            if previous is None:
                emit("d", f"baseline: {len(current)} nodes")
            else:
                labels = ("present", "connected", "battery")
                for iid, new in current.items():
                    old = previous.get(iid)
                    if old == new:
                        continue
                    if old is None:
                        emit("d", f"{iid} appeared: {dict(zip(labels, new, strict=True))}")
                        continue
                    changes = [
                        f"{label} {o} -> {n}"
                        for label, o, n in zip(labels, old, new, strict=True)
                        if o != n
                    ]
                    emit("d", f"{iid} " + "; ".join(changes))
                for iid in previous.keys() - current.keys():
                    emit("d", f"{iid} gone")
            previous = current
        except Exception:
            emit("x", "sampler raised: " + traceback.format_exc().replace("\n", " | "))
        stop.wait(interval)


def start_e() -> object | None:
    try:
        from winrt.windows.devices.enumeration import (
            DeviceInformation,
            DeviceInformationKind,
        )
    except ImportError:
        emit("e", "failed: install with uv sync --group spike")
        return None
    try:
        aqs = 'System.Devices.Aep.ProtocolId:="{e0cbf06c-cd8b-4647-bb8a-263b43f0f974}"'
        prop = "System.Devices.Aep.IsConnected"
        watcher = DeviceInformation.create_watcher(
            aqs, [prop], DeviceInformationKind.ASSOCIATION_ENDPOINT
        )

        def connected(props) -> object:
            try:
                return props.get(prop)
            except Exception:
                return "?"

        def on_added(sender, info):
            emit("e", f"added id={info.id} IsConnected={connected(info.properties)}", True)

        def on_updated(sender, update):
            emit("e", f"updated id={update.id} IsConnected={connected(update.properties)}", True)

        def on_removed(sender, update):
            emit("e", f"removed id={update.id}", True)

        watcher.add_added(on_added)
        watcher.add_updated(on_updated)
        watcher.add_removed(on_removed)
        watcher.start()
        emit("e", "subscribed")
        return watcher
    except Exception as exc:
        emit("e", f"failed: {exc!r}")
        return None


# --- Main ---------------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--winrt", action="store_true", help="also run source (e)")
    parser.add_argument("--sample-ms", type=int, default=250, help="sampler interval for (d)")
    args = parser.parse_args()

    _load()
    emit("note", f"watch.py started {datetime.now():%Y-%m-%d}")
    start_a()
    start_b()
    start_c()
    stop = threading.Event()
    threading.Thread(
        target=_sampler, args=(args.sample_ms / 1000, stop), daemon=True, name="sampler"
    ).start()
    watcher = start_e() if args.winrt else None

    try:
        for line in sys.stdin:
            emit("note", f"--- {line.strip()} ---")
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        for handle in _registrations:
            _cfg.CM_Unregister_Notification(handle)
        _registrations.clear()
        if _radio_handle is not None:
            _k32.CloseHandle(_radio_handle)
        if watcher is not None:
            try:
                watcher.stop()
            except Exception:
                pass
        emit("note", "stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
