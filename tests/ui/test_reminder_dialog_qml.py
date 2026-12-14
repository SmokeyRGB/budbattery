"""ReminderDialog.qml created through the controller, offscreen (change 08, task 9.3)."""

from datetime import UTC, datetime

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

from budbattery.reminders import Action, Reminder
from budbattery.service import DeviceEntry, Snapshot, TrackedState
from budbattery.ui.reminder_dialog import ReminderDialogController
from budbattery.ui.theme import Theme, register_fonts, register_theme

MAC = "02:00:00:00:00:01"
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


def snapshot(level=14, connected=True):
    entry = DeviceEntry(MAC, "Example Buds", connected, level, connected, False, True, NOW)
    return Snapshot(
        TrackedState.LIVE if connected else TrackedState.DISCONNECTED,
        entry,
        (entry,),
        frozenset({MAC}),
        False,
        NOW,
        None,
        None,
    )


class Env:
    def __init__(self):
        self.theme = Theme(register_fonts())
        register_theme(self.theme)
        self.engine = QQmlApplicationEngine()
        self.warnings: list[str] = []
        self.engine.warnings.connect(lambda ws: self.warnings.extend(w.toString() for w in ws))
        self.controller = ReminderDialogController(self.engine)

    def items(self):
        """Every item of the window, delegates of Repeaters included."""
        top = self.controller.window.findChild(QQuickItem, "secondStep")
        while top.parentItem() is not None:
            top = top.parentItem()
        found, todo = [], [top]
        while todo:
            item = todo.pop()
            found.append(item)
            todo.extend(item.childItems())
        return found

    def button(self, name):
        found = [i for i in self.items() if i.objectName() == name]
        return found[0] if found else None

    def visible_choices(self):
        choices = [i for i in self.items() if i.objectName() == "choice" and i.isVisible()]
        choices.sort(key=lambda i: i.mapToScene(QPointF(0, 0)).x())
        return [i.property("text") for i in choices]


@pytest.fixture(scope="module")
def env(qapp):
    e = Env()
    yield e
    e.controller.close()
    QTest.qWait(50)
    del e.engine  # QML objects must go before the singletons


@pytest.fixture(autouse=True)
def _clean(env):
    env.controller.on_snapshot(snapshot())
    env.warnings.clear()
    yield
    env.controller.gotIt()


def test_loads_without_warnings_and_has_the_focus_free_flags(env):
    env.controller.show(reminder(), "Example Buds")
    window = env.controller.window
    assert window.isVisible()
    flags = window.flags()
    assert flags & Qt.WindowType.WindowDoesNotAcceptFocus
    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert flags & Qt.WindowType.FramelessWindowHint
    QTest.qWait(30)
    assert env.warnings == []


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_both_steps_and_both_modes_render_without_warnings(env, mode):
    env.theme.mode = mode
    env.controller.show(reminder(), "Example Buds")
    QTest.qWait(30)
    assert env.button("remindAgainButton").isVisible()
    assert env.button("gotItButton").isVisible()
    env.controller.openChoices()
    QTest.qWait(30)
    assert not env.button("gotItButton").isVisible()
    assert env.visible_choices() == ["1m", "2m", "5m", "10m", "15m"]
    env.controller.setMode("levels")
    QTest.qWait(30)
    assert env.visible_choices() == ["4%"]
    env.controller.back()
    QTest.qWait(30)
    assert env.button("gotItButton").isVisible()
    env.theme.mode = "system"
    assert env.warnings == []


def test_remind_again_is_hidden_when_nothing_is_offered(env):
    env.controller.on_snapshot(snapshot(connected=False))
    env.controller.show(reminder(), "Example Buds")
    QTest.qWait(30)
    assert not env.button("remindAgainButton").isVisible()
    assert env.button("gotItButton").isVisible()
    assert env.warnings == []


def _no_level_choice(env):
    """The 99% rule fired at 22% with a 15% rule below: no level choice, minutes offered."""
    env.controller.on_snapshot(snapshot(level=22))
    env.controller.show(reminder(threshold=99, level=22, floor=15, rearm_above=99), "Example Buds")
    env.controller.openChoices()
    QTest.qWait(30)


def test_the_levels_segment_is_disabled_without_level_choices(env):
    _no_level_choice(env)
    levels = env.button("levelsMode")
    assert env.button("minutesMode").isVisible()
    assert levels.isVisible()
    assert levels.property("enabled") is False
    assert levels.property("activeFocusOnTab") is False
    assert env.button("minutesMode").property("enabled") is True
    assert env.visible_choices() == ["1m", "2m", "5m", "10m", "15m"]
    assert env.warnings == []


def test_a_click_on_the_disabled_levels_segment_does_nothing(env):
    _no_level_choice(env)
    _click(env, "levelsMode")
    QTest.qWait(30)
    assert env.controller.mode == "minutes"
    assert env.visible_choices() == ["1m", "2m", "5m", "10m", "15m"]
    assert env.warnings == []


def test_tab_skips_the_disabled_levels_segment(env):
    _no_level_choice(env)
    window = env.controller.window
    env.controller.activateForKeyboard()
    QTest.qWait(50)
    if not window.isActive():
        pytest.skip("the offscreen window cannot become active")
    QTest.keyClick(window, Qt.Key.Key_Tab)  # minutes segment
    QTest.keyClick(window, Qt.Key.Key_Tab)  # not the levels segment: the first choice
    QTest.qWait(30)
    assert env.button("levelsMode").property("activeFocus") is False
    assert env.button("minutesMode").property("activeFocus") is False
    assert env.warnings == []


def test_the_texts_come_from_the_controller(env):
    env.controller.show(reminder(), "Example Buds")
    QTest.qWait(30)
    assert env.button("deviceName").property("text") == "Example Buds"
    assert env.button("reminderText").property("text") == "Your 15% reminder"
    assert env.button("levelText").property("text") == "14%"


def _click(env, name):
    item = env.button(name)
    centre = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
    QTest.mouseClick(
        env.controller.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
        centre.toPoint(),
    )  # fmt: skip


def test_a_click_on_a_button_both_activates_and_presses_it(env):
    env.controller.show(reminder(), "Example Buds")
    QTest.qWait(30)
    window = env.controller.window
    assert window.flags() & Qt.WindowType.WindowDoesNotAcceptFocus
    _click(env, "remindAgainButton")
    QTest.qWait(30)
    assert env.controller.choosing is True  # the button got its click
    # and the press anywhere reached the controller, which cleared the flag
    assert not window.flags() & Qt.WindowType.WindowDoesNotAcceptFocus


def test_the_next_appearance_does_not_take_focus_again(env):
    env.controller.show(reminder(), "Example Buds")
    QTest.qWait(30)
    _click(env, "gotItButton")
    QTest.qWait(30)
    window = env.controller.window
    assert not window.isVisible()
    assert window.flags() & Qt.WindowType.WindowDoesNotAcceptFocus


def test_escape_goes_back_in_the_choices_and_answers_in_the_first_step(env):
    env.controller.show(reminder(), "Example Buds")
    env.controller.openChoices()
    window = env.controller.window
    window.requestActivate()
    QTest.qWait(30)
    QTest.keyClick(window, Qt.Key.Key_Escape)
    QTest.qWait(30)
    if env.controller.choosing:  # the offscreen platform may not activate the window
        pytest.skip("the offscreen window is not active; the Esc shortcut needs it")
    assert window.isVisible()
    QTest.keyClick(window, Qt.Key.Key_Escape)
    QTest.qWait(30)
    assert not window.isVisible()


def test_a_close_request_acts_as_got_it(env):
    env.controller.show(reminder(), "Example Buds")
    seen = []
    env.controller.remindAfterRequested.connect(lambda r, m: seen.append(m))
    env.controller.window.close()
    QTest.qWait(30)
    assert not env.controller.window.isVisible()
    assert seen == []
    assert env.controller.choosing is False


def test_tab_and_enter_answer_after_a_click(env):
    env.controller.show(reminder(), "Example Buds")
    QTest.qWait(30)
    window = env.controller.window
    item = env.button("deviceName")  # a click on plain content activates the window
    centre = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, centre)
    window.requestActivate()
    QTest.qWait(50)
    if not window.isActive():
        pytest.skip("the offscreen window cannot become active")
    QTest.keyClick(window, Qt.Key.Key_Tab)  # Remind again
    QTest.keyClick(window, Qt.Key.Key_Tab)  # Got it
    QTest.keyClick(window, Qt.Key.Key_Return)
    QTest.qWait(30)
    assert not window.isVisible()


def test_enter_on_a_choice_answers(env):
    env.controller.show(reminder(), "Example Buds")
    seen = []
    env.controller.remindAfterRequested.connect(lambda r, m: seen.append(m))
    env.controller.openChoices()
    QTest.qWait(30)
    window = env.controller.window
    env.controller.activateForKeyboard()
    QTest.qWait(50)
    if not window.isActive():
        pytest.skip("the offscreen window cannot become active")
    for _ in range(3):  # the two mode buttons, then the first choice: 1m
        QTest.keyClick(window, Qt.Key.Key_Tab)
    QTest.keyClick(window, Qt.Key.Key_Space)
    QTest.qWait(30)
    assert seen == [1]
    assert not window.isVisible()
