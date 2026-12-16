"""Reminder rules: types, evaluation, follow-ups, default N (change 07, spec reminder-rules)."""

import subprocess
import sys
from datetime import UTC, datetime, timedelta

import pytest

from budbattery.reminders import (
    DEFAULT_RULES,
    Action,
    DeviceReminders,
    FollowUp,
    Reminder,
    Rule,
    RuleEdit,
    TimedFollowUp,
    apply_edit,
    evaluate,
    evaluate_timed,
    lower_rule_floor,
    replace_rules,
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


# --- 4.1 lower rule floor -------------------------------------------------------------------


@pytest.mark.parametrize(
    "level, rules, expected",
    [
        (15, [15], 0),  # A rule equal to the level is not below it
        (15, [], 0),  # No rules
        (40, [99], 0),  # No lower rule
        (40, [99, 15], 15),  # The lower rule
        (40, [30, 15, 20, 99], 30),  # The highest of several lower rules
        (1, [15], 0),
        (0, [15], 0),
    ],
)
def test_lower_rule_floor(level, rules, expected):
    assert lower_rule_floor(level, [Rule(n, TONE) for n in rules]) == expected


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
    assert reminder is not None and reminder.threshold == 15 and reminder.floor == 0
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
        floor=0,
        rearm_above=15,
    )


def test_a_lower_rule_sets_the_floor():
    _, reminder = step(dr(40, 15), 38)
    assert reminder is not None and reminder.threshold == 40 and reminder.floor == 15


def test_a_follow_up_reminder_carries_the_floor():
    fu = FollowUp(30, 99, TONE, None)
    state = DeviceReminders((Rule(99, TONE), Rule(15, TONE)), frozenset({99}), fu)
    _, reminder = step(state, 28)
    assert reminder is not None and reminder.follow_up is True and reminder.floor == 15


# --- 4.3 with_follow_up ---------------------------------------------------------------------


def _reminder(**changes):
    base = dict(
        mac=MAC,
        threshold=15,
        level=15,
        actions=TOAST,
        tone="chime",
        follow_up=False,
        floor=0,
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


# --- change 08: timed follow-up (ADR 0026, spec reminder-rules) --------------------------------

T0 = datetime(2026, 12, 14, 10, 0, tzinfo=UTC)


def timed(minutes=10, rearm_above=15, actions=TONE, tone=None, due=None):
    return TimedFollowUp(
        due or T0 + timedelta(minutes=minutes), minutes, rearm_above, actions, tone
    )


def step_timed(pending, level, now=T0, connected=True, fired=False, rules=DEFAULT_RULES):
    return evaluate_timed(pending, rules, MAC, level, connected, now, fired)


@pytest.mark.parametrize("minutes", [0, 61, -1, True, 5.0, "5"])
def test_timed_follow_up_minutes_are_validated(minutes):
    with pytest.raises(ValueError):
        TimedFollowUp(T0, minutes, 15, TONE, None)


@pytest.mark.parametrize("above", [0, 100, True, 15.0])
def test_timed_follow_up_rearm_above_is_validated(above):
    with pytest.raises(ValueError):
        TimedFollowUp(T0, 10, above, TONE, None)


def test_timed_follow_up_boundaries_and_other_fields_are_validated():
    assert TimedFollowUp(T0, 1, 1, TONE, None).minutes == 1
    assert TimedFollowUp(T0, 60, 99, TONE, None).rearm_above == 99
    with pytest.raises(ValueError):
        TimedFollowUp(T0, 10, 15, frozenset(), None)
    with pytest.raises(ValueError):
        TimedFollowUp(T0, 10, 15, TONE, 3)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        TimedFollowUp("soon", 10, 15, TONE, None)  # type: ignore[arg-type]


def test_reminder_after_min_is_the_last_field_and_defaults_to_none():
    reminder = Reminder(MAC, 15, 12, TONE, None, False, 6, 15)
    assert reminder.after_min is None


def test_timed_none_gives_nothing():
    assert step_timed(None, 10) == (None, None)


def test_timed_disconnected_is_dropped():
    assert step_timed(timed(), 10, now=T0 + timedelta(minutes=20), connected=False) == (None, None)


def test_timed_is_dropped_when_another_reminder_fired():
    assert step_timed(timed(), 10, now=T0 + timedelta(minutes=20), fired=True) == (None, None)


def test_timed_without_a_level_is_kept_even_when_due():
    pending = timed()
    assert step_timed(pending, None, now=T0 + timedelta(minutes=20)) == (pending, None)


def test_timed_above_the_threshold_is_dropped():
    assert step_timed(timed(), 16, now=T0 + timedelta(minutes=20)) == (None, None)


def test_timed_at_the_threshold_is_not_dropped():
    pending = timed()
    assert step_timed(pending, 15, now=T0) == (pending, None)


def test_timed_not_yet_due_is_kept():
    pending = timed()
    assert step_timed(pending, 12, now=T0 + timedelta(minutes=9)) == (pending, None)


def test_timed_due_and_low_fires_and_is_removed():
    pending = timed(10, actions=DIALOG, tone="chime")
    left, reminder = step_timed(pending, 12, now=T0 + timedelta(minutes=11))
    assert left is None
    assert reminder == Reminder(MAC, 15, 12, DIALOG, "chime", True, 0, 15, after_min=10)


def test_timed_fires_exactly_at_the_due_time():
    left, reminder = step_timed(timed(), 12, now=T0 + timedelta(minutes=10))
    assert left is None and reminder is not None and reminder.after_min == 10


def test_timed_due_without_a_level_fires_at_the_next_poll_with_one():
    pending = timed()
    due = T0 + timedelta(minutes=10)
    kept, reminder = step_timed(pending, None, now=due)
    assert (kept, reminder) == (pending, None)
    left, reminder = step_timed(kept, 12, now=due + timedelta(seconds=30))
    assert left is None and reminder is not None and reminder.level == 12


def test_timed_floor_is_zero_without_a_lower_rule():
    _, reminder = step_timed(timed(), 14, now=T0 + timedelta(minutes=10))
    assert reminder is not None and reminder.floor == 0


def test_timed_floor_is_the_highest_lower_rule():
    rules = (Rule(15, TONE), Rule(10, TONE))
    _, reminder = step_timed(timed(), 14, now=T0 + timedelta(minutes=10), rules=rules)
    assert reminder is not None and reminder.floor == 10


# --- change 09: rule edits (design D1) ---------------------------------------------------------


def rules_of(*levels):
    return tuple(Rule(n, TONE) for n in levels)


def test_edit_add_appends():
    new = Rule(30, TOAST)
    assert apply_edit(rules_of(15), RuleEdit(None, new)) == (Rule(15, TONE), new)


def test_edit_change_replaces_in_place_and_keeps_the_position():
    new = Rule(20, DIALOG, "chime")
    assert apply_edit(rules_of(40, 15, 10), RuleEdit(15, new)) == (
        Rule(40, TONE),
        new,
        Rule(10, TONE),
    )


def test_edit_change_may_keep_the_level():
    new = Rule(15, TOAST)
    assert apply_edit(rules_of(15), RuleEdit(15, new)) == (new,)


def test_edit_remove_drops_the_rule():
    assert apply_edit(rules_of(40, 15), RuleEdit(40, None)) == rules_of(15)


def test_edit_returns_a_new_tuple_and_leaves_the_input_alone():
    rules = rules_of(15)
    result = apply_edit(rules, RuleEdit(None, Rule(30, TONE)))
    assert rules == rules_of(15) and result is not rules


def test_edit_remove_of_the_last_rule_gives_an_empty_tuple():
    assert apply_edit(rules_of(15), RuleEdit(15, None)) == ()


def test_edit_change_of_a_missing_level_raises():
    with pytest.raises(ValueError):
        apply_edit(rules_of(15), RuleEdit(20, Rule(25, TONE)))


def test_edit_remove_of_a_missing_level_raises():
    with pytest.raises(ValueError):
        apply_edit(rules_of(15), RuleEdit(20, None))


def test_edit_with_nothing_raises():
    with pytest.raises(ValueError):
        RuleEdit(None, None)


@pytest.mark.parametrize("old", [0, 100, True, 15.0, "15"])
def test_edit_old_level_must_be_an_int_1_to_99(old):
    with pytest.raises(ValueError):
        RuleEdit(old, None)


def test_edit_rule_must_be_a_rule():
    with pytest.raises(ValueError):
        RuleEdit(None, "rule")  # type: ignore[arg-type]


def test_edit_add_with_a_duplicate_level_raises():
    with pytest.raises(ValueError):
        apply_edit(rules_of(15, 30), RuleEdit(None, Rule(30, TOAST)))


def test_edit_change_onto_another_rules_level_raises():
    with pytest.raises(ValueError):
        apply_edit(rules_of(15, 30), RuleEdit(15, Rule(30, TOAST)))


def test_replace_rules_keeps_fired_for_a_surviving_level():
    state = dr(15, 30, fired={15, 30})
    new = replace_rules(state, rules_of(15, 40))
    assert new.rules == rules_of(15, 40) and new.fired == {15}


def test_replace_rules_drops_fired_for_a_changed_level():
    state = dr(15, fired={15})
    new = replace_rules(state, apply_edit(state.rules, RuleEdit(15, Rule(20, TONE))))
    assert new.fired == frozenset()


def test_replace_rules_keeps_a_follow_up_when_its_rule_survives():
    follow_up = FollowUp(7, 15, TONE, None)
    state = dr(15, fired={15}, follow_up=follow_up)
    assert replace_rules(state, rules_of(15, 40)).follow_up == follow_up


def test_replace_rules_keeps_a_follow_up_when_only_the_tone_changed():
    follow_up = FollowUp(7, 15, TONE, None)
    state = dr(15, fired={15}, follow_up=follow_up)
    new = replace_rules(state, (Rule(15, TONE, "marimba"),))
    assert new.follow_up == follow_up and new.fired == {15}


def test_replace_rules_drops_a_follow_up_when_its_rule_is_removed():
    state = dr(15, 30, fired={15}, follow_up=FollowUp(7, 15, TONE, None))
    assert replace_rules(state, rules_of(30)).follow_up is None


def test_replace_rules_drops_a_follow_up_when_its_rule_changed_level():
    state = dr(15, fired={15}, follow_up=FollowUp(7, 15, TONE, None))
    assert replace_rules(state, rules_of(20)).follow_up is None


def test_replace_rules_accepts_an_empty_list():
    state = dr(15, fired={15}, follow_up=FollowUp(7, 15, TONE, None))
    new = replace_rules(state, ())
    assert new == DeviceReminders(())


def test_replace_rules_rejects_duplicate_levels():
    with pytest.raises(ValueError):
        replace_rules(dr(15), rules_of(20, 20))
