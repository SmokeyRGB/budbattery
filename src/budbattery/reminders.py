"""Reminder rules: pure logic, no Qt, no I/O, no clock (change 07, ADR 0025).

``evaluate`` takes the tracked device's per-device state and the latest confirmed live level and
returns the next state plus at most one ``Reminder``. ``DeviceService`` runs it on every
successful poll and persists the state; change 08 acts on the reminders.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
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
class Reminder:
    """What fired. It carries no text; the handlers word it."""

    mac: str
    threshold: int
    level: int
    actions: frozenset[Action]
    tone: str | None
    follow_up: bool
    suggested: int | None  # default N for "Remind again at N%"
    rearm_above: int  # threshold of the originating rule (for a follow-up)


DEFAULT_RULES = (Rule(15, frozenset({Action.TONE})),)


def suggested_remind_again(level: int, rules: Iterable[Rule]) -> int | None:
    """Half the level, rounded down, at least 1; None at 1% or when a lower rule exists."""
    if level <= 1 or any(r.level < level for r in rules):
        return None
    return max(1, level // 2)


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
        suggested = suggested_remind_again(level, state.rules)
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
                suggested,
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
                suggested,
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
