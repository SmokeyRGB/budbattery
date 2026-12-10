"""Backend contract: the types every battery backend returns (change 02, ADR 0018).

Windows-free and Qt-free. Must not import from ``cfgmgr`` or any other budbattery module, so
the fake and later backends depend on the contract only.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

_MAC_RE = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){5}$")


def is_valid_mac(text: object) -> bool:
    """True only for a ``str`` in the form ``AA:BB:CC:DD:EE:FF`` (upper-case hex)."""
    return isinstance(text, str) and _MAC_RE.fullmatch(text) is not None


def is_valid_battery(value: object) -> bool:
    """True for an int 0..100 (not a bool). ``None`` is handled by callers."""
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 100


class BackendError(Exception):
    """Raised by ``Backend.read()`` when nothing can be read; the cause is chained."""


def _utc(value: datetime, label: str) -> datetime:
    """Return ``value`` as UTC; naive datetimes are rejected."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{label} must be timezone-aware, got {value!r}")
    return value.astimezone(UTC)


@dataclass(frozen=True)
class Reading:
    mac: str
    name: str
    battery: int | None
    connected: bool
    timestamp: datetime

    def __post_init__(self) -> None:
        if not is_valid_mac(self.mac):
            raise ValueError(f"invalid MAC {self.mac!r}; expected upper-case AA:BB:CC:DD:EE:FF")
        b = self.battery
        if b is not None and not is_valid_battery(b):
            raise ValueError(f"battery must be None or an int 0..100, got {b!r}")
        object.__setattr__(self, "timestamp", _utc(self.timestamp, "timestamp"))


@dataclass(frozen=True)
class Scan:
    readings: tuple[Reading, ...]
    bluetooth_off: bool
    timestamp: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "readings", tuple(self.readings))
        object.__setattr__(self, "timestamp", _utc(self.timestamp, "timestamp"))
        seen: set[str] = set()
        for reading in self.readings:
            if reading.mac in seen:
                raise ValueError(f"duplicate MAC {reading.mac} in scan")
            seen.add(reading.mac)
            if reading.timestamp != self.timestamp:
                raise ValueError(
                    f"reading {reading.mac} has timestamp {reading.timestamp!r}, "
                    f"scan has {self.timestamp!r}"
                )


class Backend(Protocol):
    def read(self) -> Scan:
        """One synchronous scan; raises BackendError when nothing can be read."""
        ...


class DeviceEvents(Protocol):
    """Tells the app when Bluetooth devices or the radio change (change 04b, ADR 0022)."""

    def start(self, on_change: Callable[[], None]) -> bool: ...

    def stop(self) -> None: ...
