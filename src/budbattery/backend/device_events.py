"""Tell the app when Bluetooth devices or the radio change (change 04b, ADR 0022).

Windows signals a connect or disconnect of a paired device only on the Bluetooth radio's
device handle (``HCI_EVENT``). Three ``CM_Register_Notification`` subscriptions run
independently (design D3):

- the radio handle: reports ``HCI_EVENT`` custom events (connect and disconnect)
- device instances: reports Bluetooth instance events (Bluetooth turned on or off)
- the radio interface class: no report, only asks the worker to open the radio again

A report carries no data: the app polls the backend for the state. One worker thread owns every
open, register and unregister of the radio subscription, including the first open in
``start()``; callbacks never register or unregister (design D5).
Qt-free; all ctypes use is in ``_Win32`` and loads lazily, so importing this module works on any
OS.
"""

from __future__ import annotations

import ctypes
import logging
import queue
import struct
import sys
import threading
from collections.abc import Callable
from ctypes import wintypes
from typing import Any

from budbattery.backend.cfgmgr import BLUETOOTH_ENUMERATORS

log = logging.getLogger(__name__)

BTHPORT_INTERFACE = "0850302A-B344-4FDA-9BE9-90576B8D46F0"  # GUID_BTHPORT_DEVICE_INTERFACE
HCI_EVENT = "FC240062-1541-49BE-B463-84C4DCD7BF7F"  # GUID_BLUETOOTH_HCI_EVENT

FILTER_DEVICEINTERFACE = 0
FILTER_DEVICEHANDLE = 1
FILTER_DEVICEINSTANCE = 2
FLAG_ALL_DEVICE_INSTANCES = 0x2

INTERFACE_ARRIVAL = 0
QUERYREMOVE = 2
QUERYREMOVEFAILED = 3
REMOVEPENDING = 4
REMOVECOMPLETE = 5
CUSTOMEVENT = 6
INSTANCE_ENUMERATED = 7
INSTANCE_STARTED = 8
INSTANCE_REMOVED = 9

_INSTANCE_ACTIONS = (INSTANCE_ENUMERATED, INSTANCE_STARTED, INSTANCE_REMOVED)
_FILE_SHARE_READ_WRITE = 3
_OPEN_EXISTING = 3
_STOP = object()  # worker stop marker
_OPENED = "opened"  # _open_radio results: a new registration is held
_ALREADY = "already"  # a registration was already held, nothing done
_FAILED = "failed"  # no registration is held because of this attempt

# --- Pure helpers ---------------------------------------------------------------------------

_ENUMERATOR_PREFIXES = tuple(f"{e.upper()}\\" for e in BLUETOOTH_ENUMERATORS)


def is_bluetooth_instance(instance_id: str) -> bool:
    """True when the device instance ID starts with a Bluetooth enumerator (case-insensitive)."""
    return instance_id.upper().startswith(_ENUMERATOR_PREFIXES)


def guid_from_bytes(b: bytes) -> str:
    """Format 16 GUID bytes (Windows layout) as ``XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX``."""
    data1, data2, data3 = struct.unpack("<IHH", b[:8])
    d4 = b[8:16].hex().upper()
    return f"{data1:08X}-{data2:04X}-{data3:04X}-{d4[:4]}-{d4[4:]}"


def guid_to_bytes(text: str) -> bytes:
    """Inverse of ``guid_from_bytes``; braces and case are accepted."""
    h = text.strip().strip("{}").replace("-", "")
    if len(h) != 32:
        raise ValueError(f"not a GUID: {text!r}")
    return struct.pack(
        "<IHH", int(h[0:8], 16), int(h[8:12], 16), int(h[12:16], 16)
    ) + bytes.fromhex(h[16:])


def _wstr(data: bytes) -> str:
    return data.decode("utf-16-le", errors="replace").split("\x00", 1)[0]


def parse_event(raw: bytes) -> dict:
    """Decode the ``CM_NOTIFY_EVENT_DATA`` bytes: ``instance``, or ``guid`` (and ``link``)."""
    if len(raw) < 8:
        return {}
    filter_type = int.from_bytes(raw[0:4], "little")
    if filter_type == FILTER_DEVICEINSTANCE:
        return {"instance": _wstr(raw[8:])}
    if filter_type == FILTER_DEVICEINTERFACE and len(raw) >= 24:
        return {"guid": guid_from_bytes(raw[8:24]), "link": _wstr(raw[24:])}
    if filter_type == FILTER_DEVICEHANDLE and len(raw) >= 24:
        return {"guid": guid_from_bytes(raw[8:24])}
    return {}


class DeviceEventsError(OSError):
    """A cfgmgr32 or kernel32 call failed; ``code`` is the CONFIGRET or Win32 error."""

    def __init__(self, call: str, code: int) -> None:
        super().__init__(f"{call} failed: 0x{code:02X}")
        self.code = code


# --- ctypes layer (the only code that touches Windows) ---------------------------------------


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def from_string(cls, text: str) -> _GUID:
        g = cls()
        ctypes.memmove(ctypes.byref(g), guid_to_bytes(text), 16)
        return g


class _DeviceInterface(ctypes.Structure):
    _fields_ = [("ClassGuid", _GUID)]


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


class _NotifyFilter(ctypes.Structure):  # CM_NOTIFY_FILTER
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("Flags", wintypes.DWORD),
        ("FilterType", wintypes.DWORD),
        ("Reserved", wintypes.DWORD),
        ("u", _FilterUnion),
    ]


EventFn = Callable[[int, bytes], None]


class _Win32:
    """cfgmgr32 and kernel32 calls. Loads the DLLs when constructed, not at import."""

    def __init__(self) -> None:
        if sys.platform != "win32":
            raise DeviceEventsError("load cfgmgr32", 0)
        self._callback_type = ctypes.WINFUNCTYPE(
            wintypes.DWORD,
            wintypes.HANDLE,
            ctypes.c_void_p,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
        )
        cfg = ctypes.WinDLL("cfgmgr32")
        cfg.CM_Register_Notification.argtypes = [
            ctypes.POINTER(_NotifyFilter),
            ctypes.c_void_p,
            self._callback_type,
            ctypes.POINTER(wintypes.HANDLE),
        ]
        cfg.CM_Register_Notification.restype = wintypes.DWORD
        cfg.CM_Unregister_Notification.argtypes = [wintypes.HANDLE]
        cfg.CM_Unregister_Notification.restype = wintypes.DWORD
        cfg.CM_Get_Device_Interface_List_SizeW.argtypes = [
            ctypes.POINTER(wintypes.ULONG),
            ctypes.POINTER(_GUID),
            wintypes.LPCWSTR,
            wintypes.ULONG,
        ]
        cfg.CM_Get_Device_Interface_List_SizeW.restype = wintypes.DWORD
        cfg.CM_Get_Device_Interface_ListW.argtypes = [
            ctypes.POINTER(_GUID),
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
        self._cfg = cfg
        self._k32 = k32
        self._invalid_handle = wintypes.HANDLE(-1).value
        self._callbacks: dict[int, Any] = {}  # callback objects must outlive the registration

    def _register(self, filt: _NotifyFilter, fn: EventFn) -> int:
        def handler(hnotify, context, action, event_data, event_size):
            try:
                raw = ctypes.string_at(event_data, event_size) if event_data and event_size else b""
                fn(action, raw)
            except Exception:
                log.exception("device-change callback failed")
            return 0  # ERROR_SUCCESS

        callback = self._callback_type(handler)
        filt.cbSize = ctypes.sizeof(_NotifyFilter)
        handle = wintypes.HANDLE()
        cr = self._cfg.CM_Register_Notification(
            ctypes.byref(filt), None, callback, ctypes.byref(handle)
        )
        if cr != 0:
            raise DeviceEventsError("CM_Register_Notification", cr)
        key = int(handle.value)
        self._callbacks[key] = callback
        return key

    def register_instances(self, fn: EventFn) -> object:
        filt = _NotifyFilter(FilterType=FILTER_DEVICEINSTANCE, Flags=FLAG_ALL_DEVICE_INSTANCES)
        return self._register(filt, fn)

    def register_radio_interface(self, fn: EventFn) -> object:
        filt = _NotifyFilter(FilterType=FILTER_DEVICEINTERFACE, Flags=0)
        filt.u.DeviceInterface.ClassGuid = _GUID.from_string(BTHPORT_INTERFACE)
        return self._register(filt, fn)

    def register_handle(self, handle: int, fn: EventFn) -> object:
        filt = _NotifyFilter(FilterType=FILTER_DEVICEHANDLE, Flags=0)
        filt.u.DeviceHandle.hTarget = handle
        return self._register(filt, fn)

    def unregister(self, registration: object) -> None:
        key = int(registration)  # type: ignore[call-overload]
        cr = self._cfg.CM_Unregister_Notification(wintypes.HANDLE(key))
        if cr != 0:
            log.warning("CM_Unregister_Notification failed: 0x%02X", cr)
            return  # Windows may still call it, so the callback object must stay alive
        self._callbacks.pop(key, None)

    def radio_paths(self) -> list[str]:
        guid = _GUID.from_string(BTHPORT_INTERFACE)
        size = wintypes.ULONG(0)
        cr = self._cfg.CM_Get_Device_Interface_List_SizeW(
            ctypes.byref(size), ctypes.byref(guid), None, 0
        )
        if cr != 0 or size.value <= 1:
            return []
        buf = ctypes.create_unicode_buffer(size.value)
        cr = self._cfg.CM_Get_Device_Interface_ListW(ctypes.byref(guid), None, buf, size.value, 0)
        if cr != 0:
            return []
        return [p for p in ctypes.wstring_at(buf, size.value).split("\x00") if p]

    def open_radio(self, path: str) -> int:
        handle = self._k32.CreateFileW(
            path, 0, _FILE_SHARE_READ_WRITE, None, _OPEN_EXISTING, 0, None
        )
        if handle is None or handle == self._invalid_handle:
            raise DeviceEventsError("CreateFileW", ctypes.get_last_error())
        return handle

    def close(self, handle: int) -> None:
        self._k32.CloseHandle(handle)


# --- Watcher ---------------------------------------------------------------------------------


class CfgmgrDeviceEvents:
    """``DeviceEvents`` on cfgmgr32 (see the module docstring)."""

    def __init__(self, win32: _Win32 | None = None, stop_timeout_s: float = 2.0) -> None:
        self._win32 = win32
        self._stop_timeout_s = stop_timeout_s
        self._lock = threading.Lock()
        self._stopping = threading.Event()
        self._queue: queue.Queue = queue.Queue()
        self._worker: threading.Thread | None = None
        self._on_change: Callable[[], None] = lambda: None
        self._instances_reg: object | None = None
        self._interface_reg: object | None = None
        self._radio_handle: int | None = None
        self._radio_reg: object | None = None
        self._started = False
        self._stopped = False

    # -- lifecycle --

    def start(self, on_change: Callable[[], None]) -> bool:
        if self._win32 is None:
            try:
                self._win32 = _Win32()
            except Exception as exc:
                log.warning("device-change notifications unavailable: %s", exc)
                return False
        win32 = self._win32
        self._on_change = on_change
        self._started = True
        self._worker = threading.Thread(target=self._work, name="device-events", daemon=True)
        self._worker.start()

        try:
            self._instances_reg = win32.register_instances(self._on_instance_event)
        except Exception as exc:
            log.warning("device-change subscription %s failed: %s", "Bluetooth on/off", exc)
        try:
            self._interface_reg = win32.register_radio_interface(self._on_radio_interface)
        except Exception as exc:
            log.warning("device-change subscription %s failed: %s", "radio arrival", exc)

        done = threading.Event()
        self._queue.put(("open", False, done))
        if not done.wait(self._stop_timeout_s):
            log.warning(
                "opening the Bluetooth radio did not finish within %.0f s", self._stop_timeout_s
            )
        with self._lock:
            radio_ok = self._radio_reg is not None

        parts = []
        if radio_ok:
            parts.append("connect/disconnect")
        if self._instances_reg is not None:
            parts.append("Bluetooth on/off")
        if self._interface_reg is not None:
            parts.append("radio arrival")
        log.info(
            "device-change notifications: %s",
            ", ".join(parts) if parts else "none (scheduled polls only)",
        )
        return bool(parts)

    def stop(self) -> None:
        if not self._started or self._stopped:
            return
        self._stopped = True
        with self._lock:
            self._stopping.set()
        self._queue.put(_STOP)
        worker = self._worker
        if worker is not None:
            worker.join(self._stop_timeout_s)
            if worker.is_alive():
                log.warning("device-change worker did not stop within %.0f s", self._stop_timeout_s)
        win32 = self._win32
        with self._lock:
            instances, self._instances_reg = self._instances_reg, None
            interface, self._interface_reg = self._interface_reg, None
            radio_reg, self._radio_reg = self._radio_reg, None
            handle, self._radio_handle = self._radio_handle, None
        for reg in (instances, interface, radio_reg):
            if reg is not None:
                win32.unregister(reg)
        if handle is not None:
            win32.close(handle)

    # -- radio --

    def _open_radio(self) -> str:
        """Open the first radio and subscribe to it. Worker thread only (design D5)."""
        with self._lock:
            if self._radio_reg is not None:
                return _ALREADY
        win32 = self._win32
        try:
            paths = win32.radio_paths()
        except Exception as exc:
            log.warning("connect/disconnect subscription failed: %s", exc)
            return _FAILED
        if not paths:
            log.info("no Bluetooth radio present; waiting for one")
            return _FAILED
        if len(paths) > 1:
            log.info("%d Bluetooth radios present; using the first", len(paths))
        try:
            handle = win32.open_radio(paths[0])
        except Exception as exc:
            log.warning("connect/disconnect subscription failed: %s", exc)
            return _FAILED
        try:
            reg = win32.register_handle(handle, self._on_radio_event)
        except Exception as exc:
            win32.close(handle)
            log.warning("connect/disconnect subscription failed: %s", exc)
            return _FAILED
        with self._lock:
            lost = self._stopping.is_set() or self._radio_reg is not None
            if not lost:
                self._radio_handle = handle
                self._radio_reg = reg
            held = self._radio_reg is not None and not self._stopping.is_set()
        if lost:
            win32.unregister(reg)
            win32.close(handle)
            return _ALREADY if held else _FAILED
        return _OPENED

    def _close_handle_now(self) -> None:
        with self._lock:
            handle, self._radio_handle = self._radio_handle, None
        if handle is not None:
            self._win32.close(handle)

    def _drop_radio(self) -> None:
        with self._lock:
            reg, self._radio_reg = self._radio_reg, None
            handle, self._radio_handle = self._radio_handle, None
        if reg is not None:
            self._win32.unregister(reg)
        if handle is not None:
            self._win32.close(handle)
        log.info("Bluetooth radio released")

    # -- callbacks (Windows thread-pool threads) --

    def _on_instance_event(self, action: int, raw: bytes) -> None:
        if self._stopping.is_set() or action not in _INSTANCE_ACTIONS:
            return
        instance = parse_event(raw).get("instance", "")
        if is_bluetooth_instance(instance):
            log.debug("device change: %s %s", action, instance)
            self._report()

    def _on_radio_interface(self, action: int, raw: bytes) -> None:
        if self._stopping.is_set() or action != INTERFACE_ARRIVAL:
            return
        # Always queue: a "drop" for the previous radio may still be waiting in the queue, and
        # the worker decides in order whether a radio is open (04b review).
        self._queue.put(("open", True, None))

    def _on_radio_event(self, action: int, raw: bytes) -> None:
        if self._stopping.is_set():
            return
        if action == CUSTOMEVENT:
            if parse_event(raw).get("guid") == HCI_EVENT:
                log.debug("device change: radio HCI event")
                self._report()
        elif action == QUERYREMOVE:
            # Only release the handle; the registration stays so Windows can still report
            # the outcome (design D5).
            self._close_handle_now()
        elif action == QUERYREMOVEFAILED:
            self._queue.put(("drop",))
            self._queue.put(("open", True, None))
        elif action in (REMOVEPENDING, REMOVECOMPLETE):
            self._close_handle_now()
            self._queue.put(("drop",))
            self._queue.put(("open", True, None))
            self._report()

    def _report(self) -> None:
        try:
            self._on_change()
        except Exception:
            log.exception("device-change report failed")

    # -- worker --

    def _work(self) -> None:
        while True:
            item = self._queue.get()
            if item is _STOP:
                return
            try:
                if item[0] == "drop":
                    self._drop_radio()
                elif item[0] == "open":
                    _, report, _done = item
                    if not self._stopping.is_set():
                        result = self._open_radio()
                        if result == _OPENED and report:
                            log.info("Bluetooth radio opened again")
                            self._report()
            except Exception:
                log.exception("device-change worker failed")
            finally:
                if item[0] == "open" and item[2] is not None:
                    item[2].set()
