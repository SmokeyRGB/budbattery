"""Read Bluetooth device nodes and their properties through cfgmgr32 (ctypes).

Spike code (change 01). The pure functions (MAC extraction, grouping, property decoding)
have no Windows dependency and are unit-tested. The ctypes layer loads ``cfgmgr32.dll``
on first use, so importing this module works on any OS.

No child processes, no administrator rights.
"""

from __future__ import annotations

import ctypes
import re
import sys
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TypeVar

# --- Property keys -----------------------------------------------------------------------

PropKey = tuple[str, int]

BATTERY_KEY: PropKey = ("{104EA319-6EE2-4701-BD47-8DDBF425BBE5}", 2)
# Undocumented; "connected" candidate 1 (ADR 0004). Meaning is what the spike verifies.
CONNECTED_KEY: PropKey = ("{83DA6326-97A6-4088-9453-A1923F573B29}", 15)

NAME_KEYS: tuple[PropKey, ...] = (
    ("{A45C254E-DF1C-4EFD-8020-67D146A850E0}", 14),  # DEVPKEY_Device_FriendlyName
    ("{B725F130-47EF-101A-A5F1-02608C9EEBAC}", 10),  # DEVPKEY_NAME
    ("{A45C254E-DF1C-4EFD-8020-67D146A850E0}", 2),  # DEVPKEY_Device_DeviceDesc
)

BLUETOOTH_ENUMERATORS = ("BTHENUM", "BTHHFENUM", "BTHLE", "BTHLEDEVICE")

# --- Pure: MAC extraction -----------------------------------------------------------------

_BASE_UUID_TAIL = "00805F9B34FB"
T = TypeVar("T")
_NOT_A_MAC = {_BASE_UUID_TAIL, "000000000000"}  # base UUID tail, all-zero address
_PARENT_RE = re.compile(r"^(\d+&[0-9a-f]+)&", re.IGNORECASE)
_DEV_RE = re.compile(r"DEV_([0-9A-F]{12})(?![0-9A-F])", re.IGNORECASE)
_SERVICE_RE = re.compile(r"[&_]([0-9A-F]{12})[_\\]", re.IGNORECASE)


def _format_mac(hex12: str) -> str:
    h = hex12.upper()
    return ":".join(h[i : i + 2] for i in range(0, 12, 2))


def extract_mac(instance_id: str) -> str | None:
    """Return the Bluetooth MAC (``AA:BB:CC:DD:EE:FF``) in a device instance ID, or None.

    Known shapes only (design D5): ``...\\DEV_<12 hex>\\...`` and a 12-hex token that follows
    ``&`` or ``_`` and ends at ``_`` or a backslash (service, hands-free and BLE node IDs).
    The Bluetooth base UUID tail and the all-zero address are never a MAC.
    """
    m = _DEV_RE.search(instance_id)
    if m and m.group(1).upper() not in _NOT_A_MAC:
        return _format_mac(m.group(1))
    for m in _SERVICE_RE.finditer(instance_id):
        if m.group(1).upper() not in _NOT_A_MAC:
            return _format_mac(m.group(1))
    return None


def find_macs(text: str) -> list[str]:
    """Every MAC in ``text`` that appears in a known instance-ID shape (see extract_mac)."""
    found: dict[str, None] = {}
    for regex in (_DEV_RE, _SERVICE_RE):
        for m in regex.finditer(text):
            if m.group(1).upper() not in _NOT_A_MAC:
                found.setdefault(_format_mac(m.group(1)), None)
    return list(found)


# --- Pure: property decoding --------------------------------------------------------------

DEVPROP_TYPE_BYTE = 0x03
DEVPROP_TYPE_UINT16 = 0x05
DEVPROP_TYPE_INT32 = 0x06
DEVPROP_TYPE_UINT32 = 0x07
DEVPROP_TYPE_UINT64 = 0x09
DEVPROP_TYPE_GUID = 0x0D
DEVPROP_TYPE_FILETIME = 0x10
DEVPROP_TYPE_BOOLEAN = 0x11
DEVPROP_TYPE_STRING = 0x12
DEVPROP_TYPE_STRING_LIST = 0x2012  # DEVPROP_TYPE_STRING | DEVPROP_TYPEMOD_LIST


@dataclass(frozen=True)
class RawValue:
    """A property value of a type we do not decode."""

    type_code: int
    data: bytes

    def __str__(self) -> str:
        return f"type=0x{self.type_code:04X} hex={self.data.hex()}"


PropValue = int | bool | str | list[str] | datetime | RawValue

_FILETIME_EPOCH = datetime(1601, 1, 1, tzinfo=UTC)


def _decode_utf16(data: bytes) -> str:
    return data.decode("utf-16-le", errors="replace")


def decode_property(type_code: int, data: bytes) -> PropValue:
    """Decode raw DEVPROP bytes. Unknown or malformed values come back as RawValue."""
    try:
        if type_code == DEVPROP_TYPE_BYTE and len(data) == 1:
            return data[0]
        if type_code == DEVPROP_TYPE_BOOLEAN and len(data) == 1:
            return data[0] != 0
        if type_code == DEVPROP_TYPE_UINT16 and len(data) == 2:
            return int.from_bytes(data, "little")
        if type_code == DEVPROP_TYPE_UINT32 and len(data) == 4:
            return int.from_bytes(data, "little")
        if type_code == DEVPROP_TYPE_UINT64 and len(data) == 8:
            return int.from_bytes(data, "little")
        if type_code == DEVPROP_TYPE_INT32 and len(data) == 4:
            return int.from_bytes(data, "little", signed=True)
        if type_code == DEVPROP_TYPE_STRING:
            return _decode_utf16(data).rstrip("\x00")
        if type_code == DEVPROP_TYPE_STRING_LIST:
            parts = _decode_utf16(data).split("\x00")
            while parts and parts[-1] == "":
                parts.pop()
            return parts
        if type_code == DEVPROP_TYPE_GUID and len(data) == 16:
            return "{" + str(uuid.UUID(bytes_le=data)).upper() + "}"
        if type_code == DEVPROP_TYPE_FILETIME and len(data) == 8:
            ticks = int.from_bytes(data, "little")
            return _FILETIME_EPOCH + timedelta(microseconds=ticks // 10)
    except (OverflowError, ValueError):
        pass
    return RawValue(type_code, bytes(data))


def format_value(value: PropValue | None) -> str:
    """Human-readable text for a decoded value; None reads ``none``."""
    if value is None:
        return "none"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return "[" + ", ".join(value) + "]"
    return str(value)


def battery_percent(value: PropValue | None) -> int | None:
    """The battery value as an int 0..100, or None if absent, not an integer or out of range."""
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 100:
        return value
    return None


# --- Pure: nodes and grouping -------------------------------------------------------------


@dataclass(frozen=True)
class Node:
    instance_id: str
    present: bool
    status: int | None = None
    problem: int | None = None
    name: str | None = None
    battery_value: PropValue | None = None
    connected_value: PropValue | None = None
    errors: tuple[str, ...] = ()  # reads that failed, so "none" is never a silent failure

    @property
    def mac(self) -> str | None:
        return extract_mac(self.instance_id)

    @property
    def battery(self) -> int | None:
        return battery_percent(self.battery_value)

    @property
    def connected(self) -> bool:
        v = self.connected_value  # a bool here; accept 0/1 integers in case another build differs
        return v is True or (isinstance(v, int) and not isinstance(v, bool) and v != 0)

    @property
    def parent_token(self) -> str | None:
        """The ``8&xxxxxxx`` prefix of the last instance-ID segment, shared by the nodes of one
        transport (ADR 0017), or None."""
        m = _PARENT_RE.match(self.instance_id.rsplit("\\", 1)[-1])
        return m.group(1).lower() if m else None


@dataclass
class Device:
    mac: str
    nodes: list[Node] = field(default_factory=list)

    def _battery_rank(self, node: Node) -> int:
        """0: shares a parent token with a node whose connected flag is true; 1: present only;
        2: neither. ``present`` is a tie-break, not a connected signal (ADR 0017)."""
        if node.connected:
            return 0
        tokens = {n.parent_token for n in self.nodes if n.connected and n.parent_token}
        if node.parent_token is not None and node.parent_token in tokens:
            return 0
        return 1 if node.present else 2

    @property
    def battery_nodes(self) -> list[Node]:
        """Nodes with a valid battery value, best candidate first, then discovery order."""
        with_battery = [n for n in self.nodes if n.battery is not None]
        return sorted(with_battery, key=self._battery_rank)  # stable

    @property
    def battery_node(self) -> Node | None:
        """The node whose value is shown (see ``_battery_rank``), or None."""
        nodes = self.battery_nodes
        return nodes[0] if nodes else None

    @property
    def battery_confirmed(self) -> bool:
        """True if the shown value comes from a node on a connected transport."""
        node = self.battery_node
        return node is not None and self._battery_rank(node) == 0

    @property
    def battery(self) -> int | None:
        node = self.battery_node
        return node.battery if node else None

    @property
    def name(self) -> str | None:
        node = self.battery_node
        if node is not None and node.name:
            return node.name
        return next((n.name for n in self.nodes if n.name), None)


def group_nodes(nodes: list[Node]) -> tuple[list[Device], list[Node]]:
    """Group nodes by MAC (order of first appearance); nodes without MAC go to ungrouped."""
    devices: dict[str, Device] = {}
    ungrouped: list[Node] = []
    for node in nodes:
        mac = node.mac
        if mac is None:
            ungrouped.append(node)
        else:
            devices.setdefault(mac, Device(mac)).nodes.append(node)
    return list(devices.values()), ungrouped


# --- ctypes layer -------------------------------------------------------------------------

CR_SUCCESS = 0x00
CR_BUFFER_SMALL = 0x1A
CR_NO_SUCH_VALUE = 0x25

CM_GETIDLIST_FILTER_ENUMERATOR = 0x00000001
CM_LOCATE_DEVNODE_NORMAL = 0x00000000
CM_LOCATE_DEVNODE_PHANTOM = 0x00000001


class _DevPropKey(ctypes.Structure):
    _fields_ = [("fmtid", ctypes.c_ubyte * 16), ("pid", ctypes.c_ulong)]


def _to_devpropkey(key: PropKey) -> _DevPropKey:
    return _DevPropKey((ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(key[0]).bytes_le), key[1])


def _from_devpropkey(key: _DevPropKey) -> PropKey:
    return ("{" + str(uuid.UUID(bytes_le=bytes(key.fmtid))).upper() + "}", key.pid)


_dll = None


def _cfgmgr():
    """Load cfgmgr32.dll once, on first use."""
    global _dll
    if _dll is not None:
        return _dll
    if sys.platform != "win32":
        raise RuntimeError("cfgmgr32 is only available on Windows")
    from ctypes import wintypes

    dll = ctypes.WinDLL("cfgmgr32")
    ulong_p = ctypes.POINTER(wintypes.ULONG)
    dll.CM_Get_Device_ID_List_SizeW.argtypes = [ulong_p, wintypes.LPCWSTR, wintypes.ULONG]
    dll.CM_Get_Device_ID_ListW.argtypes = [
        wintypes.LPCWSTR,
        ctypes.c_void_p,
        wintypes.ULONG,
        wintypes.ULONG,
    ]
    dll.CM_Locate_DevNodeW.argtypes = [ulong_p, wintypes.LPCWSTR, wintypes.ULONG]
    dll.CM_Get_DevNode_Status.argtypes = [
        ulong_p,
        ulong_p,
        wintypes.DWORD,
        wintypes.ULONG,
    ]
    dll.CM_Get_DevNode_PropertyW.argtypes = [
        wintypes.DWORD,
        ctypes.POINTER(_DevPropKey),
        ulong_p,
        ctypes.c_void_p,
        ulong_p,
        wintypes.ULONG,
    ]
    dll.CM_Get_DevNode_Property_Keys.argtypes = [
        wintypes.DWORD,
        ctypes.POINTER(_DevPropKey),
        ulong_p,
        wintypes.ULONG,
    ]
    for fn in (
        dll.CM_Get_Device_ID_List_SizeW,
        dll.CM_Get_Device_ID_ListW,
        dll.CM_Locate_DevNodeW,
        dll.CM_Get_DevNode_Status,
        dll.CM_Get_DevNode_PropertyW,
        dll.CM_Get_DevNode_Property_Keys,
    ):
        fn.restype = wintypes.ULONG
    _dll = dll
    return dll


class CfgmgrError(OSError):
    """A cfgmgr32 call returned an unexpected CONFIGRET code."""

    def __init__(self, function: str, code: int):
        super().__init__(f"{function} failed with CONFIGRET 0x{code:02X}")
        self.function = function
        self.code = code


def _id_list(filter_: str | None, flags: int) -> list[str]:
    dll = _cfgmgr()
    for _ in range(3):  # the list can grow between the size call and the read
        size = ctypes.c_ulong(0)
        ret = dll.CM_Get_Device_ID_List_SizeW(ctypes.byref(size), filter_, flags)
        if ret != CR_SUCCESS:
            raise CfgmgrError("CM_Get_Device_ID_List_SizeW", ret)
        buf = ctypes.create_unicode_buffer(size.value)
        ret = dll.CM_Get_Device_ID_ListW(filter_, buf, size.value, flags)
        if ret == CR_SUCCESS:
            return [s for s in ctypes.wstring_at(buf, size.value).split("\x00") if s]
        if ret != CR_BUFFER_SMALL:
            raise CfgmgrError("CM_Get_Device_ID_ListW", ret)
    raise CfgmgrError("CM_Get_Device_ID_ListW", CR_BUFFER_SMALL)


def list_bluetooth_instance_ids() -> list[str]:
    """Instance IDs of all Bluetooth nodes Windows knows, present or not (design D4).

    No present-only filter is passed, so nodes of disconnected devices are included. If the
    enumerator filter yields nothing at all, fall back to the unfiltered list filtered by
    enumerator prefix.
    """
    seen: dict[str, None] = {}
    for enumerator in BLUETOOTH_ENUMERATORS:
        for iid in _id_list(enumerator, CM_GETIDLIST_FILTER_ENUMERATOR):
            seen.setdefault(iid, None)
    if not seen:
        prefixes = tuple(e + "\\" for e in BLUETOOTH_ENUMERATORS)
        for iid in _id_list(None, 0):
            if iid.upper().startswith(prefixes):
                seen.setdefault(iid, None)
    return list(seen)


def _locate(instance_id: str, flags: int) -> int | None:
    devinst = ctypes.c_ulong(0)
    ret = _cfgmgr().CM_Locate_DevNodeW(ctypes.byref(devinst), instance_id, flags)
    return devinst.value if ret == CR_SUCCESS else None


def _status(devinst: int) -> tuple[int, int] | None:
    status, problem = ctypes.c_ulong(0), ctypes.c_ulong(0)
    ret = _cfgmgr().CM_Get_DevNode_Status(ctypes.byref(status), ctypes.byref(problem), devinst, 0)
    return (status.value, problem.value) if ret == CR_SUCCESS else None


def _read_property(devinst: int, key: PropKey) -> PropValue | None:
    """Read and decode one property; None if the node does not carry it."""
    dll = _cfgmgr()
    dkey = _to_devpropkey(key)
    ptype = ctypes.c_ulong(0)
    size = ctypes.c_ulong(0)
    ret = dll.CM_Get_DevNode_PropertyW(devinst, ctypes.byref(dkey), ctypes.byref(ptype), None,
                                       ctypes.byref(size), 0)  # fmt: skip
    if ret == CR_NO_SUCH_VALUE:
        return None
    if ret not in (CR_BUFFER_SMALL, CR_SUCCESS):
        raise CfgmgrError("CM_Get_DevNode_PropertyW(size)", ret)
    if size.value == 0:
        return decode_property(ptype.value, b"")
    for _ in range(3):  # the value can grow between the sizing call and the read
        buf = (ctypes.c_ubyte * size.value)()
        ret = dll.CM_Get_DevNode_PropertyW(devinst, ctypes.byref(dkey), ctypes.byref(ptype), buf,
                                           ctypes.byref(size), 0)  # fmt: skip
        if ret == CR_NO_SUCH_VALUE:
            return None
        if ret != CR_BUFFER_SMALL:
            break
    if ret != CR_SUCCESS:
        raise CfgmgrError("CM_Get_DevNode_PropertyW", ret)
    return decode_property(ptype.value, bytes(buf[: size.value]))


def _property_keys(devinst: int) -> list[PropKey]:
    dll = _cfgmgr()
    count = ctypes.c_ulong(0)
    ret = dll.CM_Get_DevNode_Property_Keys(devinst, None, ctypes.byref(count), 0)
    if ret not in (CR_BUFFER_SMALL, CR_SUCCESS):
        raise CfgmgrError("CM_Get_DevNode_Property_Keys(size)", ret)
    if count.value == 0:
        return []
    arr = (_DevPropKey * count.value)()
    ret = dll.CM_Get_DevNode_Property_Keys(devinst, arr, ctypes.byref(count), 0)
    if ret != CR_SUCCESS:
        raise CfgmgrError("CM_Get_DevNode_Property_Keys", ret)
    return [_from_devpropkey(arr[i]) for i in range(count.value)]


def _node_name(devinst: int) -> str | None:
    for key in NAME_KEYS:
        value = _read_property(devinst, key)
        if isinstance(value, str) and value:
            return value
    return None


def _read_node(iid: str, devinst: int, present: bool) -> Node:
    """One node's values. A node can be removed or re-enumerated mid-read: every other value
    is kept and each failed read is recorded in ``errors`` with its reason."""
    errors: list[str] = []

    def attempt(label: str, read: Callable[[], T]) -> T | None:
        try:
            return read()
        except CfgmgrError as exc:
            errors.append(f"{label}: {exc}")
            return None

    st = _status(devinst) if present else None
    name = attempt("name", lambda: _node_name(devinst))
    battery = attempt("battery", lambda: _read_property(devinst, BATTERY_KEY))
    connected = attempt("connected", lambda: _read_property(devinst, CONNECTED_KEY))
    return Node(
        instance_id=iid,
        present=present,
        status=st[0] if st else None,
        problem=st[1] if st else None,
        name=name,
        battery_value=battery,
        connected_value=connected,
        errors=tuple(errors),
    )


def read_nodes() -> list[Node]:
    """Read every known Bluetooth node: presence, status, name, battery and connected props."""
    nodes: list[Node] = []
    for iid in list_bluetooth_instance_ids():
        devinst = _locate(iid, CM_LOCATE_DEVNODE_PHANTOM)
        if devinst is None:
            nodes.append(
                Node(instance_id=iid, present=False, errors=("CM_Locate_DevNodeW failed",))
            )
            continue
        present = _locate(iid, CM_LOCATE_DEVNODE_NORMAL) is not None
        nodes.append(_read_node(iid, devinst, present))
    return nodes


def dump_node_properties(instance_id: str) -> list[tuple[PropKey, PropValue | None]]:
    """Every property key of a node with its decoded value (RawValue for unknown types)."""
    devinst = _locate(instance_id, CM_LOCATE_DEVNODE_PHANTOM)
    if devinst is None:
        return []
    props: list[tuple[PropKey, PropValue | None]] = []
    for key in _property_keys(devinst):
        try:
            props.append((key, _read_property(devinst, key)))
        except CfgmgrError as exc:  # one odd key must not hide the rest of the node
            props.append((key, f"error: {exc}"))
    return props
