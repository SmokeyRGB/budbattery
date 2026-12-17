"""User configuration in one JSON file (change 03, ADR 0019).

Qt-free. Holds the tracked MAC set and, for each tracked device, its last-seen record.
Unknown top-level keys survive a save so later settings extend the same file. App-wide settings
(poll interval, appearance) live in one ``settings`` object (change 10, design D1).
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
from budbattery.reminders import Action, DeviceReminders, FollowUp, Rule

log = logging.getLogger("budbattery.config")

_VERSION = 1
_KNOWN_KEYS = frozenset({"version", "tracked", "last_seen", "reminders", "settings"})
POLL_INTERVALS_S = (15, 30, 60)
APPEARANCES = ("system", "light", "dark")
_DEFAULT_POLL_INTERVAL_S = 30
_DEFAULT_APPEARANCE = "system"
_SETTINGS_FIELDS = frozenset({"poll_interval_s", "appearance"})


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
class Settings:
    """App-wide settings (change 10, design D1). Invalid values raise ValueError."""

    poll_interval_s: int = _DEFAULT_POLL_INTERVAL_S
    appearance: str = _DEFAULT_APPEARANCE
    extra: Mapping[str, Any] = field(default_factory=dict)  # unknown fields, preserved

    def __post_init__(self) -> None:
        if not _is_int(self.poll_interval_s) or self.poll_interval_s not in POLL_INTERVALS_S:
            raise ValueError(f"poll_interval_s must be one of {POLL_INTERVALS_S}")
        if self.appearance not in APPEARANCES:
            raise ValueError(f"appearance must be one of {APPEARANCES}")


@dataclass(frozen=True)
class Config:
    tracked: tuple[str, ...] = ()
    last_seen: Mapping[str, LastSeen] = field(default_factory=dict)  # key = MAC
    reminders: Mapping[str, DeviceReminders] = field(default_factory=dict)  # key = MAC (change 07)
    settings: Settings = field(default_factory=Settings)  # change 10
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


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _parse_actions(mac: str, what: str, raw: object) -> frozenset[Action] | None:
    """Known actions of a list; unknown ones are dropped with a warning. None if not a list."""
    if not isinstance(raw, list):
        log.warning("dropping %s for %s: actions is not a list", what, mac)
        return None
    actions: set[Action] = set()
    for item in raw:
        try:
            actions.add(Action(item))
        except ValueError:
            log.warning("dropping unknown action %r from %s for %s", item, what, mac)
    return frozenset(actions)


def _parse_rule(mac: str, raw: object) -> Rule | None:
    if not isinstance(raw, dict):
        log.warning("dropping reminder rule for %s: not an object", mac)
        return None
    level, tone = raw.get("level"), raw.get("tone")
    if not _is_int(level) or not 1 <= level <= 99:
        log.warning("dropping reminder rule for %s: level is not an int 1..99", mac)
        return None
    if tone is not None and not isinstance(tone, str):
        log.warning("dropping reminder rule for %s: tone is not a string or null", mac)
        return None
    actions = _parse_actions(mac, f"the rule at {level}%", raw.get("actions"))
    if not actions:
        if actions is not None:
            log.warning("dropping reminder rule for %s at %d%%: no actions left", mac, level)
        return None
    return Rule(level, actions, tone)


def _parse_fired(mac: str, raw: object, rule_levels: frozenset[int]) -> frozenset[int]:
    """Fired levels that are ints and match a rule; each other item is dropped with a warning."""
    if raw is None:
        return frozenset()
    if not isinstance(raw, list):
        log.warning("dropping fired levels for %s: not a list", mac)
        return frozenset()
    fired: set[int] = set()
    for item in raw:
        if not _is_int(item):
            log.warning("dropping fired level %r for %s: not an int", item, mac)
        elif item not in rule_levels:
            log.warning("dropping fired level %r for %s: no rule at that level", item, mac)
        else:
            fired.add(item)
    return frozenset(fired)


def _parse_follow_up(mac: str, raw: object) -> FollowUp | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        log.warning("dropping follow-up for %s: not an object", mac)
        return None
    level, above, tone = raw.get("level"), raw.get("rearm_above"), raw.get("tone")
    if not _is_int(level) or not _is_int(above) or not 1 <= level < above <= 99:
        log.warning(
            "dropping follow-up for %s: levels must be ints with 1 <= level < rearm_above <= 99",
            mac,
        )
        return None
    if tone is not None and not isinstance(tone, str):
        log.warning("dropping follow-up for %s: tone is not a string or null", mac)
        return None
    actions = _parse_actions(mac, "the follow-up", raw.get("actions"))
    if not actions:
        if actions is not None:
            log.warning("dropping follow-up for %s: no actions left", mac)
        return None
    return FollowUp(level, above, actions, tone)


def _parse_reminders_entry(mac: str, raw: object) -> DeviceReminders | None:
    """Return the entry, or None (after a warning) when it is not an object with a rule list."""
    if not isinstance(raw, dict):
        log.warning("dropping reminder entry %s: not an object", mac)
        return None
    raw_rules = raw.get("rules")
    if not isinstance(raw_rules, list):
        log.warning("dropping reminder entry %s: rules is not a list", mac)
        return None
    rules: list[Rule] = []
    for item in raw_rules:
        rule = _parse_rule(mac, item)
        if rule is None:
            continue
        if any(r.level == rule.level for r in rules):
            log.warning("dropping reminder rule for %s at %d%%: duplicate level", mac, rule.level)
            continue
        rules.append(rule)
    return DeviceReminders(
        tuple(rules),
        _parse_fired(mac, raw.get("fired"), frozenset(r.level for r in rules)),
        _parse_follow_up(mac, raw.get("follow_up")),
    )


def _parse_settings(raw: object) -> Settings:
    """Parse field by field; an invalid field falls back to its default with a warning."""
    if not isinstance(raw, dict):
        log.warning("config 'settings' is not an object; using the defaults")
        return Settings()
    interval = raw.get("poll_interval_s", _DEFAULT_POLL_INTERVAL_S)
    if not _is_int(interval) or interval not in POLL_INTERVALS_S:
        log.warning(
            "config poll_interval_s %r is not one of %s; using %d s",
            interval,
            POLL_INTERVALS_S,
            _DEFAULT_POLL_INTERVAL_S,
        )
        interval = _DEFAULT_POLL_INTERVAL_S
    appearance = raw.get("appearance", _DEFAULT_APPEARANCE)
    if not isinstance(appearance, str) or appearance not in APPEARANCES:
        log.warning(
            "config appearance %r is not one of %s; using %s",
            appearance,
            APPEARANCES,
            _DEFAULT_APPEARANCE,
        )
        appearance = _DEFAULT_APPEARANCE
    extra = {k: v for k, v in raw.items() if k not in _SETTINGS_FIELDS}
    return Settings(interval, appearance, extra)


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
            reminders=self._parse_reminders(data.get("reminders", {})),
            settings=_parse_settings(data["settings"]) if "settings" in data else Settings(),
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

    @staticmethod
    def _parse_reminders(raw: object) -> dict[str, DeviceReminders]:
        if not isinstance(raw, dict):
            log.warning("config 'reminders' is not an object; treating it as empty")
            return {}
        entries: dict[str, DeviceReminders] = {}
        for key, item in raw.items():
            mac = _normalise_mac(key)
            if not is_valid_mac(mac):
                log.warning("dropping reminder entry with invalid MAC %r", key)
                continue
            if mac in entries:
                log.warning("dropping duplicate reminder entry for %s (keeping the first)", mac)
                continue
            entry = _parse_reminders_entry(mac, item)
            if entry is not None:
                entries[mac] = entry
        return entries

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
        document["settings"] = {
            **{k: v for k, v in config.settings.extra.items() if k not in _SETTINGS_FIELDS},
            "poll_interval_s": config.settings.poll_interval_s,
            "appearance": config.settings.appearance,
        }
        if config.reminders:
            document["reminders"] = {
                mac: {
                    "rules": [
                        {"level": r.level, "actions": sorted(r.actions), "tone": r.tone}
                        for r in entry.rules
                    ],
                    "fired": sorted(entry.fired),
                    "follow_up": (
                        {
                            "level": entry.follow_up.level,
                            "rearm_above": entry.follow_up.rearm_above,
                            "actions": sorted(entry.follow_up.actions),
                            "tone": entry.follow_up.tone,
                        }
                        if entry.follow_up is not None
                        else None
                    ),
                }
                for mac, entry in config.reminders.items()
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
