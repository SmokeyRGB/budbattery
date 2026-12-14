"""Reminder action registry and toast text (change 08, design D2, spec reminder-handlers)."""

import logging
from datetime import UTC, datetime

import pytest

from budbattery.reminders import Action, Reminder
from budbattery.service import DeviceEntry, Snapshot, TrackedState
from budbattery.ui.reminder_actions import ReminderActions, toast_text

MAC = "02:00:00:00:00:01"


def reminder(actions=(Action.TONE,), **kwargs):
    fields = {
        "mac": MAC,
        "threshold": 15,
        "level": 14,
        "actions": frozenset(actions),
        "tone": None,
        "follow_up": False,
        "floor": 0,
        "rearm_above": 15,
    }
    fields.update(kwargs)
    return Reminder(**fields)


def snapshot(rem, mac=MAC, name="Example Buds"):
    entry = DeviceEntry(
        mac, name, True, rem.level, True, False, True, datetime(2026, 1, 1, tzinfo=UTC)
    )
    return Snapshot(
        TrackedState.LIVE,
        entry,
        (entry,),
        frozenset({mac}),
        False,
        None,
        None,
        None,
        reminder=rem,
    )


class Recorder:
    def __init__(self):
        self.calls = []

    def handler(self, kind, fail=False):
        def run(rem, name):
            self.calls.append((kind, name))
            if fail:
                raise RuntimeError(f"{kind} broke")

        return run


def test_default_rule_runs_only_the_tone():
    rec = Recorder()
    actions = ReminderActions(
        {Action.TONE: rec.handler("tone"), Action.DIALOG: rec.handler("dialog")}
    )
    actions.on_reminder(snapshot(reminder()))
    assert rec.calls == [("tone", "Example Buds")]


def test_all_three_actions_run_in_declaration_order():
    rec = Recorder()
    # registered in a different order than declared
    actions = ReminderActions(
        {
            Action.TOAST: rec.handler("toast"),
            Action.DIALOG: rec.handler("dialog"),
            Action.TONE: rec.handler("tone"),
        }
    )
    actions.on_reminder(snapshot(reminder(actions=(Action.TOAST, Action.TONE, Action.DIALOG))))
    assert [kind for kind, _ in rec.calls] == ["tone", "dialog", "toast"]


def test_a_failing_sound_output_does_not_stop_the_dialog(caplog):
    rec = Recorder()
    actions = ReminderActions(
        {Action.TONE: rec.handler("tone", fail=True), Action.DIALOG: rec.handler("dialog")}
    )
    with caplog.at_level(logging.ERROR):
        actions.on_reminder(snapshot(reminder(actions=(Action.TONE, Action.DIALOG))))
    assert [kind for kind, _ in rec.calls] == ["tone", "dialog"]
    assert any(r.exc_info and "tone broke" in str(r.exc_info[1]) for r in caplog.records)


def test_a_missing_handler_is_a_warning_and_the_rest_run(caplog):
    rec = Recorder()
    actions = ReminderActions({Action.DIALOG: rec.handler("dialog")})
    with caplog.at_level(logging.WARNING):
        actions.on_reminder(snapshot(reminder(actions=(Action.TONE, Action.DIALOG))))
    assert rec.calls == [("dialog", "Example Buds")]
    assert any(r.levelno == logging.WARNING and "tone" in r.getMessage() for r in caplog.records)


def test_the_name_is_the_mac_when_the_tracked_device_differs():
    rec = Recorder()
    actions = ReminderActions({Action.TONE: rec.handler("tone")})
    actions.on_reminder(snapshot(reminder(), mac="02:00:00:00:00:02"))
    assert rec.calls == [("tone", MAC)]


def test_a_snapshot_without_a_tracked_device_uses_the_mac():
    rec = Recorder()
    actions = ReminderActions({Action.TONE: rec.handler("tone")})
    snap = snapshot(reminder())
    actions.on_reminder(Snapshot(**{**snap.__dict__, "tracked": None}))
    assert rec.calls == [("tone", MAC)]


def test_a_snapshot_without_a_reminder_runs_nothing():
    rec = Recorder()
    actions = ReminderActions({Action.TONE: rec.handler("tone")})
    snap = snapshot(reminder())
    actions.on_reminder(Snapshot(**{**snap.__dict__, "reminder": None}))
    assert rec.calls == []


# -- toast text -----------------------------------------------------------------------------------


def test_toast_text_for_a_rule(qapp):
    assert toast_text(reminder(), "Example Buds") == ("Example Buds — 14%", "Your 15% reminder")


def test_toast_text_for_a_level_follow_up(qapp):
    rem = reminder(threshold=7, level=7, follow_up=True)
    assert toast_text(rem, "Example Buds") == ("Example Buds — 7%", "Reminding you again at 7%")


@pytest.mark.parametrize("minutes", [1, 10])
def test_toast_text_for_a_timed_follow_up(qapp, minutes):
    rem = reminder(threshold=15, level=12, follow_up=True, after_min=minutes)
    assert toast_text(rem, "Example Buds") == (
        "Example Buds — 12%",
        f"Reminding you again after {minutes} min",
    )
