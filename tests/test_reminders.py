"""Reminder rules: types, evaluation, follow-ups, default N (change 07, spec reminder-rules)."""

import subprocess
import sys

import pytest

from budbattery.reminders import (
    DEFAULT_RULES,
    Action,
    DeviceReminders,
    FollowUp,
    Reminder,
    Rule,
    evaluate,
    suggested_remind_again,
    with_follow_up,
)

MAC = "02:00:00:00:00:01"
TONE = frozenset({Action.TONE})
TOAST = frozenset({Action.TOAST})
DIALOG = frozenset({Action.DIALOG})


def dr(*levels, fired=(), follow_up=None):
    return DeviceReminders(tuple(Rule(n, TONE) for n in levels), frozenset(fired), follow_up)


def step(state, level, connected=True):
    return evaluate(state, MAC, level, connected)


def play(state, *levels):
    """Evaluate a series of live levels; return the final state and the thresholds that fired."""
    fired = []
    for level in levels:
        state, reminder = step(state, level)
        if reminder is not None:
            fired.append(reminder.threshold)
    return state, fired


# --- 3.1 types ------------------------------------------------------------------------------


def test_valid_rule():
    rule = Rule(40, frozenset({Action.TONE, Action.TOAST}))
    assert rule.level == 40 and rule.actions == {Action.TONE, Action.TOAST} and rule.tone is None


def test_rule_coerces_actions_to_a_frozenset():
    assert Rule(40, {Action.TONE}).actions == frozenset({Action.TONE})  # type: ignore[arg-type]


def test_no_actions():
    with pytest.raises(ValueError):
        Rule(40, frozenset())


@pytest.mark.parametrize("level", [0, 100, -1, True, 15.0, "15", None])
def test_level_out_of_range(level):
    with pytest.raises(ValueError):
        Rule(level, TONE)


def test_boundary_levels_are_accepted():
    assert Rule(1, TONE).level == 1 and Rule(99, TONE).level == 99


@pytest.mark.parametrize("actions", ["tone", {"tone"}, {Action.TONE, "toast"}, 5])
def test_actions_must_be_actions(actions):
    with pytest.raises(ValueError):
        Rule(40, actions)


def test_tone_must_be_a_string_or_none():
    with pytest.raises(ValueError):
        Rule(40, TONE, tone=3)  # type: ignore[arg-type]


def test_duplicate_level_is_rejected():
    with pytest.raises(ValueError):
        DeviceReminders((Rule(15, TONE), Rule(15, TOAST)))


def test_fired_levels_without_a_rule_are_dropped():
    state = DeviceReminders((Rule(15, TONE),), frozenset({15, 40}))
    assert state.fired == {15}


def test_rules_are_stored_as_a_tuple_in_order():
    state = DeviceReminders([Rule(40, TOAST), Rule(15, TONE)])  # type: ignore[arg-type]
    assert [r.level for r in state.rules] == [40, 15]


def test_default_rules_are_one_tone_rule_at_15_with_the_default_tone():
    assert DEFAULT_RULES == (Rule(15, frozenset({Action.TONE}), None),)
    assert DEFAULT_RULES[0].tone is None


@pytest.mark.parametrize(
    "level, above",
    [(0, 15), (15, 15), (16, 15), (7, 100), (True, 15), (7, True), (7.0, 15)],
)
def test_follow_up_levels_are_validated(level, above):
    with pytest.raises(ValueError):
        FollowUp(level, above, TONE, None)


def test_follow_up_needs_actions():
    with pytest.raises(ValueError):
        FollowUp(7, 15, frozenset(), None)
    assert FollowUp(1, 2, TONE, None).level == 1 and FollowUp(98, 99, TONE, None).rearm_above == 99


# --- 4.1 suggested N ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "level, rules, expected",
    [
        (15, [15], 7),  # Half the level
        (38, [40, 15], None),  # Lower rule exists
        (2, [15], 1),  # Floor
        (1, [15], None),  # Nothing below
        (0, [15], None),
        (10, [15], 5),
        (3, [15], 1),
        (15, [], 7),
        (15, [15, 15 + 20], 7),
    ],
)
def test_suggested_remind_again(level, rules, expected):
    assert suggested_remind_again(level, [Rule(n, TONE) for n in rules]) == expected


# --- 4.2 evaluation -------------------------------------------------------------------------


def test_downward_crossing():
    state, fired = play(dr(15), 20, 15)
    assert fired == [15] and state.fired == {15}


def test_no_repeat_while_low():
    state, _ = step(dr(15), 15)
    state, fired = play(state, 15, 14, 10)
    assert fired == []


def test_already_low_at_first_reading():
    state, reminder = step(dr(15), 12)
    assert reminder is not None and reminder.threshold == 15 and reminder.level == 12
    assert state.fired == {15}


def test_charged_and_drained_again():
    state, fired = play(dr(15), 15, 80, 15)
    assert fired == [15, 15]


def test_rise_to_the_threshold_only():
    state, fired = play(dr(15), 10, 15)
    assert fired == [15] and state.fired == {15}


def test_rearm_needs_a_level_strictly_above():
    state, _ = step(dr(15, fired={15}), 15)
    assert state.fired == {15}
    state, _ = step(state, 16)
    assert state.fired == frozenset()


def test_big_drop_fires_only_the_lowest_rule():
    state, reminder = step(dr(40, 15), 10)
    assert reminder is not None and reminder.threshold == 15 and reminder.rearm_above == 15
    assert state.fired == {40, 15}


def test_one_rule_crossed():
    state, reminder = step(dr(40, 15), 38)
    assert reminder is not None and reminder.threshold == 40
    assert state.fired == {40}


def test_the_other_rule_fires_after_the_first():
    state, fired = play(dr(40, 15), 45, 38, 30, 14)
    assert fired == [40, 15]


def test_follow_up_reached():
    fu = FollowUp(7, 15, TOAST, "chime")
    state, reminder = step(dr(15, fired={15}, follow_up=fu), 7)
    assert reminder is not None
    assert (reminder.threshold, reminder.level, reminder.follow_up) == (7, 7, True)
    assert reminder.actions == TOAST and reminder.tone == "chime" and reminder.rearm_above == 15
    assert state.follow_up is None and state.fired == {15}


def test_follow_up_does_not_fire_above_its_level():
    fu = FollowUp(7, 15, TOAST, None)
    state, reminder = step(dr(15, fired={15}, follow_up=fu), 8)
    assert reminder is None and state.follow_up == fu


def test_rule_below_the_follow_up():
    fu = FollowUp(7, 15, TOAST, None)
    state, reminder = step(dr(15, 5, fired={15}, follow_up=fu), 4)
    assert reminder is not None and reminder.threshold == 5 and reminder.follow_up is False
    assert state.follow_up is None and state.fired == {15, 5}


def test_a_tie_goes_to_the_rule_and_removes_the_follow_up():
    fu = FollowUp(7, 15, TOAST, None)
    state = DeviceReminders((Rule(15, TONE), Rule(7, DIALOG)), frozenset({15}), fu)
    state, reminder = step(state, 7)
    assert reminder is not None and reminder.threshold == 7 and reminder.follow_up is False
    assert reminder.actions == DIALOG
    assert state.follow_up is None and state.fired == {15, 7}


def test_follow_up_below_a_rule_wins_and_the_rule_counts_as_fired():
    fu = FollowUp(3, 15, TOAST, None)
    state = DeviceReminders((Rule(15, TONE), Rule(7, DIALOG)), frozenset({15}), fu)
    state, reminder = step(state, 3)
    assert reminder is not None and reminder.threshold == 3 and reminder.follow_up is True
    assert state.follow_up is None and state.fired == {15, 7}


def test_charged_drops_the_follow_up():
    fu = FollowUp(7, 15, TONE, None)
    state, reminder = step(dr(15, fired={15}, follow_up=fu), 20)
    assert reminder is None and state.follow_up is None and state.fired == frozenset()


def test_a_level_at_rearm_above_keeps_the_follow_up():
    fu = FollowUp(7, 15, TONE, None)
    state, _ = step(dr(15, fired={15}, follow_up=fu), 15)
    assert state.follow_up == fu


def test_disconnected_drops_the_follow_up_and_keeps_fired():
    fu = FollowUp(7, 15, TONE, None)
    state, reminder = step(dr(15, fired={15}, follow_up=fu), 10, connected=False)
    assert reminder is None and state.follow_up is None and state.fired == {15}


def test_disconnected_without_a_follow_up_returns_the_same_state():
    state = dr(15, fired={15})
    assert step(state, 10, connected=False) == (state, None)
    assert step(state, 10, connected=False)[0] is state


def test_no_level_while_connected_changes_nothing():
    fu = FollowUp(7, 15, TONE, None)
    state = dr(15, fired={15}, follow_up=fu)
    new, reminder = step(state, None)
    assert new is state and reminder is None


def test_level_zero_fires_the_lowest_rule():
    state, reminder = step(dr(40, 15), 0)
    assert reminder is not None and reminder.threshold == 15 and reminder.suggested is None
    assert state.fired == {40, 15}


def test_nothing_to_do_returns_the_same_state_object():
    state = dr(15)
    new, reminder = step(state, 50)
    assert new is state and reminder is None
    state = dr(15, fired={15})
    new, reminder = step(state, 10)
    assert new is state and reminder is None


def test_no_rules_never_fire():
    state = DeviceReminders(())
    assert play(state, 80, 10, 0) == (state, [])


def test_default_rule_fires():
    state = DeviceReminders(DEFAULT_RULES)
    _, reminder = step(state, 10)
    assert reminder == Reminder(
        mac=MAC,
        threshold=15,
        level=10,
        actions=TONE,
        tone=None,
        follow_up=False,
        suggested=5,
        rearm_above=15,
    )


def test_a_lower_rule_removes_the_suggestion():
    _, reminder = step(dr(40, 15), 38)
    assert reminder is not None and reminder.suggested is None


# --- 4.3 with_follow_up ---------------------------------------------------------------------


def _reminder(**changes):
    base = dict(
        mac=MAC,
        threshold=15,
        level=15,
        actions=TOAST,
        tone="chime",
        follow_up=False,
        suggested=7,
        rearm_above=15,
    )
    return Reminder(**{**base, **changes})


def test_valid_request():
    state = with_follow_up(dr(15, fired={15}), _reminder(), 7)
    assert state.follow_up == FollowUp(7, 15, TOAST, "chime")
    assert state.fired == {15}


@pytest.mark.parametrize("n", [15, 16, 0, -1, True, 7.0, "7", None])
def test_invalid_n_raises(n):
    with pytest.raises(ValueError):
        with_follow_up(dr(15), _reminder(), n)


def test_n_just_below_the_level_is_accepted_and_one_is_the_floor():
    assert with_follow_up(dr(15), _reminder(), 14).follow_up.level == 14  # type: ignore[union-attr]
    assert with_follow_up(dr(15), _reminder(level=2), 1).follow_up.level == 1  # type: ignore[union-attr]
    with pytest.raises(ValueError):
        with_follow_up(dr(15), _reminder(level=1), 1)


def test_the_level_not_the_threshold_bounds_n():
    reminder = _reminder(threshold=15, level=10)
    assert with_follow_up(dr(15), reminder, 9).follow_up.level == 9  # type: ignore[union-attr]
    with pytest.raises(ValueError):
        with_follow_up(dr(15), reminder, 10)


def test_a_second_request_replaces_the_first():
    first = with_follow_up(dr(15), _reminder(), 7)
    second = with_follow_up(first, _reminder(), 5)
    assert second.follow_up is not None and second.follow_up.level == 5


def test_a_follow_up_made_from_a_follow_up_keeps_the_first_rules_rearm_above():
    first = with_follow_up(dr(15, fired={15}), _reminder(), 7)
    _, reminder = step(first, 7)
    assert reminder is not None and reminder.follow_up is True and reminder.rearm_above == 15
    second = with_follow_up(first, reminder, 3)
    assert second.follow_up == FollowUp(3, 15, TOAST, "chime")


# --- 4.4 no Qt ------------------------------------------------------------------------------


def test_reminder_logic_runs_without_qt():
    code = (
        "import budbattery.reminders, sys; "
        "assert not any(m.startswith('PySide6') for m in sys.modules)"
    )
    result = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
