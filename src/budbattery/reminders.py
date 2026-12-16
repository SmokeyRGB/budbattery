"""Reminder rules: pure logic, no Qt, no I/O, no clock (change 07, ADR 0025).

``evaluate`` takes the tracked device's per-device state and the latest confirmed live level and
returns the next state plus at most one ``Reminder``. ``DeviceService`` runs it on every
successful poll and persists the state; change 08 acts on the reminders. Change 08 adds the timed
follow-up ("Remind again after N minutes", ADR 0026): ``evaluate_timed`` takes ``now`` as an
argument, so the engine still has no clock of its own.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum


class Action(StrEnum):
    TONE = "tone"
    DIALOG = "dialog"
    TOAST = "toast"


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_actions(owner: str, actions: object) -> frozenset[Action]:
    if isinstance(actions, str):
        raise ValueError(f"{owner}: actions must be a collection of Action, got {actions!r}")
    try:
        result = frozenset(actions)  # type: ignore[call-overload]
    except TypeError:
        raise ValueError(f"{owner}: actions must be a collection of Action") from None
    if not result:
        raise ValueError(f"{owner}: at least one action is required")
    if not all(isinstance(a, Action) for a in result):
        raise ValueError(f"{owner}: every action must be an Action")
    return result


def _check_tone(owner: str, tone: object) -> None:
    if tone is not None and not isinstance(tone, str):
        raise ValueError(f"{owner}: tone must be a string or None, got {tone!r}")


@dataclass(frozen=True)
class Rule:
    level: int  # 1..99
    actions: frozenset[Action]  # non-empty
    tone: str | None = None  # tone id; None = the app's default tone (change 08)

    def __post_init__(self) -> None:
        if not _is_int(self.level) or not 1 <= self.level <= 99:
            raise ValueError(f"rule level must be an int 1..99, got {self.level!r}")
        object.__setattr__(self, "actions", _check_actions("rule", self.actions))
        _check_tone("rule", self.tone)


@dataclass(frozen=True)
class FollowUp:
    level: int  # 1..rearm_above-1
    rearm_above: int  # threshold of the rule it came from
    actions: frozenset[Action]
    tone: str | None

    def __post_init__(self) -> None:
        if not _is_int(self.level) or not _is_int(self.rearm_above):
            raise ValueError("follow-up levels must be ints")
        if not 1 <= self.level < self.rearm_above <= 99:
            raise ValueError(
                f"follow-up needs 1 <= level < rearm_above <= 99, "
                f"got {self.level!r} and {self.rearm_above!r}"
            )
        object.__setattr__(self, "actions", _check_actions("follow-up", self.actions))
        _check_tone("follow-up", self.tone)


@dataclass(frozen=True)
class TimedFollowUp:
    """ "Remind again after N minutes": in memory only, never saved (ADR 0026)."""

    due: datetime
    minutes: int  # 1..60
    rearm_above: int  # threshold of the rule it came from, 1..99
    actions: frozenset[Action]
    tone: str | None

    def __post_init__(self) -> None:
        if not isinstance(self.due, datetime):
            raise ValueError(f"timed follow-up due must be a datetime, got {self.due!r}")
        if not _is_int(self.minutes) or not 1 <= self.minutes <= 60:
            raise ValueError(f"timed follow-up minutes must be an int 1..60, got {self.minutes!r}")
        if not _is_int(self.rearm_above) or not 1 <= self.rearm_above <= 99:
            raise ValueError(
                f"timed follow-up rearm_above must be an int 1..99, got {self.rearm_above!r}"
            )
        object.__setattr__(self, "actions", _check_actions("timed follow-up", self.actions))
        _check_tone("timed follow-up", self.tone)


@dataclass(frozen=True)
class DeviceReminders:
    """Everything the engine remembers about one MAC."""

    rules: tuple[Rule, ...]  # distinct levels, stored order kept
    fired: frozenset[int] = frozenset()  # levels of fired rules
    follow_up: FollowUp | None = None

    def __post_init__(self) -> None:
        rules = tuple(self.rules)
        levels = [r.level for r in rules]
        if len(set(levels)) != len(levels):
            raise ValueError(f"rule levels must be distinct, got {levels!r}")
        object.__setattr__(self, "rules", rules)
        # A fired level without a rule means nothing; drop it silently.
        object.__setattr__(self, "fired", frozenset(self.fired) & frozenset(levels))


@dataclass(frozen=True)
class RuleEdit:
    """One change to a device's rules (change 09).

    Add: ``old_level`` is None. Change: both set. Remove: ``rule`` is None.
    """

    old_level: int | None
    rule: Rule | None

    def __post_init__(self) -> None:
        if self.old_level is None and self.rule is None:
            raise ValueError("a rule edit needs an old level, a rule, or both")
        if self.old_level is not None and (
            not _is_int(self.old_level) or not 1 <= self.old_level <= 99
        ):
            raise ValueError(f"old level must be an int 1..99, got {self.old_level!r}")
        if self.rule is not None and not isinstance(self.rule, Rule):
            raise ValueError(f"rule must be a Rule, got {self.rule!r}")


def apply_edit(rules: tuple[Rule, ...], edit: RuleEdit) -> tuple[Rule, ...]:
    """Return ``rules`` with ``edit`` applied (a change keeps the rule's position).

    Raises ValueError when ``old_level`` has no rule or the result has duplicate levels.
    """
    result = list(rules)
    if edit.old_level is not None:
        index = next((i for i, r in enumerate(result) if r.level == edit.old_level), None)
        if index is None:
            raise ValueError(f"no rule at level {edit.old_level}")
        if edit.rule is None:
            del result[index]
        else:
            result[index] = edit.rule
    elif edit.rule is not None:
        result.append(edit.rule)
    levels = [r.level for r in result]
    if len(set(levels)) != len(levels):
        raise ValueError(f"rule levels must be distinct, got {levels!r}")
    return tuple(result)


def replace_rules(state: DeviceReminders, rules: tuple[Rule, ...]) -> DeviceReminders:
    """``state`` with new rules: fired flags of gone levels drop out (the constructor does it);
    a level follow-up stays only while a rule at its ``rearm_above`` still exists."""
    follow_up = state.follow_up
    if follow_up is not None and not any(r.level == follow_up.rearm_above for r in rules):
        follow_up = None
    return DeviceReminders(rules, state.fired, follow_up)


@dataclass(frozen=True)
class Reminder:
    """What fired. It carries no text; the handlers word it."""

    mac: str
    threshold: int
    level: int
    actions: frozenset[Action]
    tone: str | None
    follow_up: bool
    floor: int  # highest rule threshold below the level, 0 if none (bounds the level choices)
    rearm_above: int  # threshold of the originating rule (for a follow-up)
    after_min: int | None = None  # minutes of a timed follow-up; None otherwise


DEFAULT_RULES = (Rule(15, frozenset({Action.TONE})),)


def lower_rule_floor(level: int, rules: Iterable[Rule]) -> int:
    """The highest rule threshold strictly below ``level``, or 0 when there is none."""
    return max((r.level for r in rules if r.level < level), default=0)


def evaluate(
    state: DeviceReminders, mac: str, level: int | None, connected: bool
) -> tuple[DeviceReminders, Reminder | None]:
    """One poll's decision (design D3). Returns the same ``state`` object when nothing changed.

    ``level`` is the confirmed live level, or None when there is none (S2, S4, S5-S8).
    """
    if not connected:
        if state.follow_up is None:
            return state, None
        return replace(state, follow_up=None), None
    if level is None:
        return state, None

    fired = frozenset(f for f in state.fired if f >= level)
    follow_up = state.follow_up
    if follow_up is not None and level > follow_up.rearm_above:
        follow_up = None

    candidates = [r for r in state.rules if r.level not in fired and r.level >= level]
    fu_candidate = follow_up is not None and level <= follow_up.level
    reminder: Reminder | None = None
    if candidates or fu_candidate:
        floor = lower_rule_floor(level, state.rules)
        lowest_rule = min(candidates, key=lambda r: r.level) if candidates else None
        if lowest_rule is not None and (
            not fu_candidate or follow_up is None or lowest_rule.level <= follow_up.level
        ):
            reminder = Reminder(
                mac,
                lowest_rule.level,
                level,
                lowest_rule.actions,
                lowest_rule.tone,
                False,
                floor,
                lowest_rule.level,
            )
        elif follow_up is not None:
            reminder = Reminder(
                mac,
                follow_up.level,
                level,
                follow_up.actions,
                follow_up.tone,
                True,
                floor,
                follow_up.rearm_above,
            )
        fired = fired | {r.level for r in candidates}
        if fu_candidate:
            follow_up = None

    if fired == state.fired and follow_up is state.follow_up:
        return state, reminder
    return replace(state, fired=fired, follow_up=follow_up), reminder


def with_follow_up(state: DeviceReminders, reminder: Reminder, level: int) -> DeviceReminders:
    """Set the one pending follow-up from ``reminder`` at ``level`` (replaces any pending one)."""
    if not _is_int(level) or not 1 <= level <= reminder.level - 1:
        raise ValueError(f"follow-up level must be an int 1..{reminder.level - 1}, got {level!r}")
    return replace(
        state,
        follow_up=FollowUp(level, reminder.rearm_above, reminder.actions, reminder.tone),
    )


def evaluate_timed(
    timed: TimedFollowUp | None,
    rules: Iterable[Rule],
    mac: str,
    level: int | None,
    connected: bool,
    now: datetime,
    fired: bool,
) -> tuple[TimedFollowUp | None, Reminder | None]:
    """One poll's decision for the pending timed follow-up (design D12).

    ``fired`` is True when another reminder fired in this poll. Returns the follow-up that is
    still pending (None when dropped or fired) and the reminder it fired, if any.
    """
    if timed is None:
        return None, None
    if not connected or fired:
        return None, None
    if level is None:
        return timed, None
    if level > timed.rearm_above:
        return None, None
    if now >= timed.due:
        reminder = Reminder(
            mac,
            timed.rearm_above,
            level,
            timed.actions,
            timed.tone,
            True,
            lower_rule_floor(level, rules),
            timed.rearm_above,
            after_min=timed.minutes,
        )
        return None, reminder
    return timed, None
