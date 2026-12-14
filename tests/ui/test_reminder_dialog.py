"""Reminder dialog offers and controller (change 08, design D6, spec reminder-handlers)."""

import logging
from datetime import UTC, datetime

import pytest
from PySide6.QtCore import Qt
from PySide6.QtQml import QQmlApplicationEngine

from budbattery.reminders import Action, Reminder
from budbattery.service import DeviceEntry, Snapshot, TrackedState
from budbattery.ui.reminder_dialog import (
    LEVEL_STEPS,
    MINUTE_CHOICES,
    ReminderDialogController,
    level_choices,
    lowered_live,
    offers_minutes,
)
from budbattery.ui.theme import Theme, register_fonts, register_theme

MAC = "02:00:00:00:00:01"
OTHER = "02:00:00:00:00:02"
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def reminder(**kwargs):
    fields = {
        "mac": MAC,
        "threshold": 15,
        "level": 14,
        "actions": frozenset({Action.DIALOG}),
        "tone": None,
        "follow_up": False,
        "floor": 0,
        "rearm_above": 15,
    }
    fields.update(kwargs)
    return Reminder(**fields)


def entry(mac=MAC, level=14, connected=True):
    return DeviceEntry(mac, "Example Buds", connected, level, connected, False, True, NOW)


def snapshot(state=TrackedState.LIVE, mac=MAC, level=14, connected=True):
    tracked = entry(mac, level, connected)
    return Snapshot(state, tracked, (tracked,), frozenset({mac}), False, NOW, None, None)


# -- 9.1 pure functions ------------------------------------------------------------------------


def test_the_choice_lists():
    assert MINUTE_CHOICES == (1, 2, 5, 10, 15)
    assert LEVEL_STEPS == (10, 20, 30)


def high(floor=0, level=40, **kwargs):
    """The 99% rule fired at `level`; `floor` is the next lower rule (0 for none)."""
    return reminder(threshold=99, level=level, floor=floor, **kwargs)


def test_level_choices_with_only_the_99_rule_at_40():
    assert level_choices(high(), entry(level=40), 40) == (30, 20, 10)


def test_level_choices_with_a_15_rule_at_40():
    assert level_choices(high(floor=15), entry(level=40), 40) == (30, 20)


def test_no_level_choice_at_22_with_a_15_rule():
    assert level_choices(high(floor=15, level=22), entry(level=22), 22) == ()


def test_level_choices_at_12_without_a_lower_rule():
    assert level_choices(high(level=12), entry(level=12), 12) == (2,)


def test_level_choices_when_the_level_drops_while_open():
    rem = high(floor=15)
    live = lowered_live(rem.level, rem, snapshot(level=30))
    assert live == 30
    assert level_choices(rem, entry(level=30), live) == (20,)


def test_a_rise_does_not_add_choices_back():
    rem = high(floor=15)
    live = lowered_live(rem.level, rem, snapshot(level=30))
    live = lowered_live(live, rem, snapshot(level=60))
    assert live == 30
    assert level_choices(rem, entry(level=60), live) == (20,)


@pytest.mark.parametrize("state", [TrackedState.NO_LEVEL, TrackedState.STALE])
def test_s2_and_s4_keep_the_live_bound(state):
    rem = reminder()
    assert lowered_live(9, rem, snapshot(state=state, level=3)) == 9
    assert lowered_live(9, rem, snapshot(state=state, level=None)) == 9


def test_another_device_in_a_snapshot_does_not_lower_the_bound():
    assert lowered_live(14, reminder(), snapshot(mac=OTHER, level=3)) == 14


def test_no_level_choice_still_offers_minutes():
    rem = high(floor=15, level=22)
    assert offers_minutes(rem, entry(level=22)) is True
    assert level_choices(rem, entry(level=22), 22) == ()


def test_no_level_choice_left_at_3_percent():
    rem = reminder(threshold=15, level=3)
    assert offers_minutes(rem, entry(level=3)) is True
    assert level_choices(rem, entry(level=3), 3) == ()


def test_another_tracked_device_offers_nothing():
    other = entry(mac=OTHER)
    assert offers_minutes(reminder(), other) is False
    assert level_choices(high(), other, 40) == ()


def test_nothing_tracked_offers_nothing():
    assert offers_minutes(reminder(), None) is False
    assert level_choices(high(), None, 40) == ()


def test_a_device_that_disconnects_offers_nothing():
    gone = entry(connected=False)
    assert offers_minutes(reminder(), gone) is False
    assert level_choices(high(), gone, 40) == ()


# -- 9.2 controller ----------------------------------------------------------------------------


@pytest.fixture(scope="module")
def engine(qapp):
    register_theme(Theme(register_fonts()))
    e = QQmlApplicationEngine()
    yield e
    del e  # QML objects must go before the singletons


@pytest.fixture
def dialog(engine):
    controller = ReminderDialogController(engine)
    controller.on_snapshot(snapshot())
    controller.answers = []
    controller.remindAfterRequested.connect(lambda r, m: controller.answers.append(("min", r, m)))
    controller.remindAgainRequested.connect(lambda r, n: controller.answers.append(("level", r, n)))
    yield controller
    controller.close()


def test_show_sets_the_content_of_a_rule(dialog):
    dialog.show(reminder(), "Example Buds")
    assert dialog.window.isVisible()
    assert dialog.property("deviceName") == "Example Buds"
    assert dialog.property("level") == 14
    assert dialog.property("levelText") == "14%"
    assert dialog.property("status") == "critical"
    assert dialog.property("reminderText") == "Your 15% reminder"


def test_show_words_a_level_follow_up(dialog):
    dialog.show(reminder(threshold=7, level=7, follow_up=True), "Example Buds")
    assert dialog.property("reminderText") == "Reminding you again at 7%"


@pytest.mark.parametrize("minutes", [1, 10])
def test_show_words_a_timed_follow_up(dialog, minutes):
    dialog.show(reminder(follow_up=True, after_min=minutes), "Example Buds")
    assert dialog.property("reminderText") == f"Reminding you again after {minutes} min"


def test_status_follows_the_level(dialog):
    dialog.show(reminder(threshold=40, level=38), "Example Buds")
    assert dialog.property("status") == "healthy"
    dialog.show(reminder(threshold=30, level=20), "Example Buds")
    assert dialog.property("status") == "warning"


def test_first_step_then_open_the_choices_and_back(dialog):
    dialog.show(reminder(), "Example Buds")
    assert dialog.property("choosing") is False
    assert dialog.property("offerMinutes") is True
    dialog.openChoices()
    assert dialog.property("choosing") is True
    assert dialog.property("mode") == "minutes"
    assert dialog.property("minuteChoices") == [1, 2, 5, 10, 15]
    dialog.back()
    assert dialog.property("choosing") is False


def test_the_mode_switch_shows_whenever_minutes_are_offered(dialog):
    dialog.show(high(), "Example Buds")
    assert dialog.property("showModeSwitch") is True
    assert dialog.property("levelsOffered") is True
    assert dialog.property("levelChoices") == [30, 20, 10]
    dialog.show(high(floor=15, level=22), "Example Buds")
    assert dialog.property("offerMinutes") is True
    assert dialog.property("showModeSwitch") is True
    assert dialog.property("levelsOffered") is False
    assert dialog.property("levelChoices") == []


def test_nothing_offered_for_another_device_or_when_disconnected(dialog):
    dialog.on_snapshot(snapshot(mac=OTHER, level=40))
    dialog.show(high(), "Example Buds")
    assert dialog.property("showModeSwitch") is False
    assert dialog.property("levelsOffered") is False
    assert dialog.property("levelChoices") == []
    dialog.on_snapshot(snapshot(state=TrackedState.DISCONNECTED, level=40, connected=False))
    assert dialog.property("showModeSwitch") is False
    assert dialog.property("levelChoices") == []


def test_setting_the_level_mode(dialog):
    dialog.show(high(), "Example Buds")
    dialog.openChoices()
    dialog.setMode("levels")
    assert dialog.property("mode") == "levels"
    dialog.setMode("minutes")
    assert dialog.property("mode") == "minutes"


def test_the_level_mode_is_refused_without_level_choices(dialog, caplog):
    dialog.show(high(floor=15, level=22), "Example Buds")
    dialog.openChoices()
    with caplog.at_level(logging.WARNING):
        dialog.setMode("levels")
    assert dialog.property("mode") == "minutes"
    assert caplog.records


def test_a_second_reminder_replaces_the_content_and_returns_to_the_first_step(dialog):
    dialog.show(reminder(threshold=40, level=38), "Example Buds")
    dialog.openChoices()
    window = dialog.window
    dialog.show(reminder(), "Example Buds")
    assert dialog.window is window
    assert window.isVisible()
    assert dialog.property("choosing") is False
    assert dialog.property("level") == 14
    assert dialog.property("reminderText") == "Your 15% reminder"


def test_choosing_minutes_emits_and_hides(dialog):
    rem = reminder()
    dialog.show(rem, "Example Buds")
    dialog.openChoices()
    dialog.chooseMinutes(10)
    assert dialog.answers == [("min", rem, 10)]
    assert not dialog.window.isVisible()
    assert dialog.property("choosing") is False


def test_choosing_a_level_emits_and_hides(dialog):
    rem = high()
    dialog.show(rem, "Example Buds")
    dialog.on_snapshot(snapshot(level=40))
    dialog.openChoices()
    dialog.setMode("levels")
    dialog.chooseLevel(20)
    assert dialog.answers == [("level", rem, 20)]
    assert not dialog.window.isVisible()


def test_a_choice_that_is_not_offered_is_ignored_and_logged(dialog, caplog):
    dialog.show(high(floor=15), "Example Buds")
    dialog.on_snapshot(snapshot(level=40))
    dialog.openChoices()
    with caplog.at_level(logging.WARNING):
        dialog.chooseMinutes(7)
        dialog.chooseLevel(10)  # not above the floor 15
        dialog.chooseLevel(25)  # not a step below the live level
    assert dialog.answers == []
    assert dialog.window.isVisible()
    assert len([r for r in caplog.records if r.levelno == logging.WARNING]) == 3


def test_an_answer_with_no_dialog_open_is_ignored(dialog, caplog):
    with caplog.at_level(logging.WARNING):
        dialog.chooseMinutes(5)
    assert dialog.answers == []
    assert caplog.records


def test_got_it_emits_nothing_and_hides(dialog):
    dialog.show(reminder(), "Example Buds")
    dialog.openChoices()
    dialog.gotIt()
    assert dialog.answers == []
    assert not dialog.window.isVisible()
    assert dialog.property("choosing") is False


def test_a_level_drop_while_open_removes_choices_but_a_rise_does_not_add_them(dialog):
    dialog.show(high(floor=15), "Example Buds")
    assert dialog.property("levelChoices") == [30, 20]
    dialog.on_snapshot(snapshot(level=30))
    assert dialog.property("levelChoices") == [20]
    dialog.on_snapshot(snapshot(level=60))
    assert dialog.property("levelChoices") == [20]


def test_losing_the_last_level_choice_while_in_the_level_mode_switches_to_minutes(dialog):
    dialog.show(high(floor=15), "Example Buds")
    dialog.openChoices()
    dialog.setMode("levels")
    dialog.on_snapshot(snapshot(level=22))
    assert dialog.property("levelChoices") == []
    assert dialog.property("levelsOffered") is False
    assert dialog.property("choosing") is True
    assert dialog.property("mode") == "minutes"


def test_losing_the_offer_while_choosing_returns_to_the_first_step(dialog):
    dialog.show(reminder(), "Example Buds")
    dialog.openChoices()
    dialog.on_snapshot(snapshot(state=TrackedState.DISCONNECTED, connected=False))
    assert dialog.property("offerMinutes") is False
    assert dialog.property("choosing") is False
    assert dialog.window.isVisible()  # "Got it" is still offered
    dialog.openChoices()  # nothing to open
    assert dialog.property("choosing") is False


def test_nothing_is_offered_before_the_first_snapshot(engine):
    controller = ReminderDialogController(engine)
    try:
        controller.show(reminder(), "Example Buds")
        assert controller.property("offerMinutes") is False
        assert controller.window.isVisible()
        controller.on_snapshot(snapshot())  # the next snapshot brings the offer
        assert controller.property("offerMinutes") is True
    finally:
        controller.close()


def test_the_dialog_does_not_take_focus_until_activated(dialog):
    dialog.show(reminder(), "Example Buds")
    window = dialog.window
    assert window.flags() & Qt.WindowType.WindowDoesNotAcceptFocus
    dialog.activateForKeyboard()
    assert not window.flags() & Qt.WindowType.WindowDoesNotAcceptFocus
    dialog.gotIt()  # hidden again: the next appearance must not take focus
    assert window.flags() & Qt.WindowType.WindowDoesNotAcceptFocus
    dialog.show(reminder(), "Example Buds")
    assert window.flags() & Qt.WindowType.WindowDoesNotAcceptFocus


def test_the_window_is_centred_in_the_available_area(dialog):
    from PySide6.QtGui import QGuiApplication

    dialog.show(reminder(), "Example Buds")
    window = dialog.window
    avail = QGuiApplication.primaryScreen().availableGeometry()
    assert abs(window.x() + window.width() // 2 - avail.center().x()) <= 1
    assert abs(window.y() + window.height() // 2 - avail.center().y()) <= 1


def test_the_engine_can_be_given_as_a_callable(engine):
    controller = ReminderDialogController(lambda: engine)
    try:
        controller.show(reminder(), "Example Buds")
        assert controller.window.isVisible()
    finally:
        controller.close()


def test_close_hides_without_an_answer_and_show_does_nothing_after(dialog):
    dialog.show(reminder(), "Example Buds")
    dialog.close()
    assert dialog.answers == []
    assert dialog.window is None
    dialog.show(reminder(), "Example Buds")  # no window comes back
    assert dialog.window is None


def test_close_releases_the_engine_and_the_component(dialog):
    dialog.show(reminder(), "Example Buds")
    assert dialog._engine is not None and dialog._component is not None
    dialog.close()
    assert dialog._engine is None and dialog._component is None
    dialog.show(reminder(), "Example Buds")  # does nothing and does not raise
    assert dialog.window is None


def test_a_broken_engine_is_logged_and_does_not_raise(qapp, caplog):
    controller = ReminderDialogController(lambda: None)
    with caplog.at_level(logging.ERROR):
        controller.show(reminder(), "Example Buds")
    assert caplog.records
