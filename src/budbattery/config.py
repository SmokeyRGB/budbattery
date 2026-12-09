"""User configuration in one JSON file (change 03, ADR 0019).

Qt-free. Holds the tracked MAC set and, for each tracked device, its last-seen record.
Unknown top-level keys survive a save so later settings (change 10) extend the same file.
Saves are atomic (temporary file in the same folder, then ``os.replace``).
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from budbattery.backend.base import is_valid_battery, is_valid_mac

log = logging.getLogger("budbattery.config")

_VERSION = 1
_KNOWN_KEYS = frozenset({"version", "tracked", "last_seen"})


@dataclass(frozen=True)
class LastSeen:
    """A tracked device's name and, once known, its last live value and when it was seen.

    ``battery`` and ``seen_at`` are both set or both ``None`` (a name-only record).
    """

    name: str
    battery: int | None = None  # 0..100
    seen_at: datetime | None = None  # tz-aware, normalised to UTC

    def __post_init__(self) -> None:
        if (self.battery is None) != (self.seen_at is None):
            raise ValueError("battery and seen_at must both be set or both be None")
        b = self.battery
        if b is not None and not is_valid_battery(b):
            raise ValueError(f"battery must be an int 0..100, got {b!r}")
        if self.seen_at is not None:
            if self.seen_at.tzinfo is None or self.seen_at.utcoffset() is None:
                raise ValueError(f"seen_at must be timezone-aware, got {self.seen_at!r}")
            object.__setattr__(self, "seen_at", self.seen_at.astimezone(UTC))


@dataclass(frozen=True)
class Config:
    tracked: tuple[str, ...] = ()
    last_seen: Mapping[str, LastSeen] = field(default_factory=dict)  # key = MAC
    extra: Mapping[str, Any] = field(default_factory=dict)  # unknown top-level keys, preserved

    def __post_init__(self) -> None:
        object.__setattr__(self, "tracked", tuple(self.tracked))


def default_config_path() -> Path:
    """``%APPDATA%\\budbattery\\config.json``; ``~/AppData/Roaming`` when APPDATA is unset."""
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
    return base / "budbattery" / "config.json"


def _normalise_mac(value: object) -> object:
    """Accept hand-edited spellings: lower case and ``-`` separators."""
    return value.upper().replace("-", ":") if isinstance(value, str) else value


def _parse_record(mac: str, raw: object) -> LastSeen | None:
    """Return the record, or None (after a warning) when any field is invalid."""
    if not isinstance(raw, dict):
        log.warning("dropping last-seen record %s: not an object", mac)
        return None
    name, battery, seen_at = raw.get("name"), raw.get("battery"), raw.get("seen_at")
    if not isinstance(name, str):
        log.warning("dropping last-seen record %s: name is not a string", mac)
        return None
    if battery is not None and not is_valid_battery(battery):
        log.warning("dropping last-seen record %s: battery is not null or an int 0..100", mac)
        return None
    if (battery is None) != (seen_at is None):
        log.warning(
            "dropping last-seen record %s: battery and seen_at must both be set or both be null",
            mac,
        )
        return None
    if seen_at is None:
        return LastSeen(name=name)
    if not isinstance(seen_at, str):
        log.warning("dropping last-seen record %s: seen_at is not a string", mac)
        return None
    try:
        when = datetime.fromisoformat(seen_at)
    except ValueError:
        log.warning("dropping last-seen record %s: seen_at is not an ISO-8601 time", mac)
        return None
    if when.tzinfo is None or when.utcoffset() is None:
        log.warning("dropping last-seen record %s: seen_at has no UTC offset", mac)
        return None
    return LastSeen(name=name, battery=battery, seen_at=when)


class ConfigStore:
    def __init__(self, path: Path) -> None:
        self._path = Path(path)
        self._read_only = False
        self._refusal_logged = False

    @property
    def path(self) -> Path:
        return self._path

    @property
    def read_only(self) -> bool:
        """True when the file could not be read or quarantined: saves are refused."""
        return self._read_only

    def load(self) -> Config:
        """Read the file. Never raises for a missing, unreadable or damaged file."""
        path = self._path
        try:
            text = path.read_text(encoding="utf-8-sig")
        except FileNotFoundError:
            return Config()
        except UnicodeDecodeError:
            return self._quarantine("not valid UTF-8")
        except OSError:
            log.exception("cannot read %s; using defaults and not saving this session", path)
            self._read_only = True
            return Config()
        try:
            data = json.loads(text)
        except (ValueError, RecursionError):
            return self._quarantine("not valid JSON")
        if not isinstance(data, dict):
            return self._quarantine("top level is not an object")
        version = data.get("version", _VERSION)
        if isinstance(version, bool) or not isinstance(version, int) or version > _VERSION:
            log.error(
                "%s has format version %r, newer or unknown (this app writes %d); "
                "not saving this session",
                path,
                version,
                _VERSION,
            )
            self._read_only = True
        return Config(
            tracked=self._parse_tracked(data.get("tracked", [])),
            last_seen=self._parse_last_seen(data.get("last_seen", {})),
            extra={k: v for k, v in data.items() if k not in _KNOWN_KEYS},
        )

    def _quarantine(self, reason: str) -> Config:
        try:
            bad = self._free_bad_name()
            os.replace(self._path, bad)
        except OSError:
            log.exception(
                "%s is damaged (%s) and could not be renamed; not saving this session",
                self._path,
                reason,
            )
            self._read_only = True
        else:
            log.error("%s is damaged (%s); moved to %s, using defaults", self._path, reason, bad)
        return Config()

    def _free_bad_name(self) -> Path:
        """First of ``name.bad``, ``name.bad.1``, ``name.bad.2``, ... that does not exist."""
        candidate = self._path.with_name(self._path.name + ".bad")
        n = 0
        while candidate.exists():
            n += 1
            candidate = self._path.with_name(f"{self._path.name}.bad.{n}")
        return candidate

    @staticmethod
    def _parse_tracked(raw: object) -> tuple[str, ...]:
        if not isinstance(raw, list):
            log.warning("config 'tracked' is not a list; treating it as empty")
            return ()
        macs: list[str] = []
        for entry in raw:
            item = _normalise_mac(entry)
            if not is_valid_mac(item):
                log.warning("dropping invalid tracked entry %r", entry)
            elif item not in macs:
                macs.append(item)
        return tuple(macs)

    @staticmethod
    def _parse_last_seen(raw: object) -> dict[str, LastSeen]:
        if not isinstance(raw, dict):
            log.warning("config 'last_seen' is not an object; treating it as empty")
            return {}
        records: dict[str, LastSeen] = {}
        for key, item in raw.items():
            mac = _normalise_mac(key)
            if not is_valid_mac(mac):
                log.warning("dropping last-seen record with invalid MAC %r", key)
                continue
            if mac in records:
                log.warning("dropping duplicate last-seen record for %s (keeping the first)", mac)
                continue
            record = _parse_record(mac, item)
            if record is not None:
                records[mac] = record
        return records

    def save(self, config: Config) -> bool:
        """Write atomically.

        Returns False (after logging) if the write fails for any reason; never raises from it.
        """
        if self._read_only:
            message = (
                "not saving %s: it could not be read at startup; it stays untouched this session"
            )
            if self._refusal_logged:
                log.debug(message, self._path)
            else:
                self._refusal_logged = True
                log.error(message, self._path)
            return False
        tracked = set(config.tracked)
        document: dict[str, Any] = {
            "version": _VERSION,
            "tracked": list(config.tracked),
            "last_seen": {
                mac: {
                    "name": rec.name,
                    "battery": rec.battery,
                    "seen_at": rec.seen_at.astimezone(UTC).isoformat() if rec.seen_at else None,
                }
                for mac, rec in config.last_seen.items()
                if mac in tracked
            },
        }
        for key, value in config.extra.items():
            if key not in _KNOWN_KEYS:
                document[key] = value
        text = json.dumps(document, indent=2, ensure_ascii=False) + "\n"

        folder = self._path.parent
        data = text.encode("utf-8", errors="replace")  # a lone surrogate in a name becomes "?"
        tmp_name: str | None = None
        replaced = False
        try:
            folder.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=folder, delete=False, suffix=".tmp"
            ) as tmp:
                tmp_name = tmp.name
                tmp.write(data)
                tmp.flush()
                os.fsync(tmp.fileno())
            os.replace(tmp_name, self._path)
            replaced = True
        except Exception:
            log.exception("could not save %s", self._path)
            return False
        finally:
            if tmp_name is not None and not replaced:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
        return True
