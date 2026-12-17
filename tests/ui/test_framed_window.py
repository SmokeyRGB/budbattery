"""The shared window frame (change 10, design D7), with a minimal test window."""

from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import QMetaObject, QRect, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

from budbattery.ui.framed_window import FramedWindowController
from budbattery.ui.theme import Theme, register_fonts, register_theme

QML_DIR = Path(__file__).resolve().parents[2] / "src" / "budbattery" / "ui" / "qml"
SHADOW = 24  # `Theme.space.gutterXl`, the shadow margin on each side
WORK = QRect(0, 0, 1920, 1040)

TEST_WINDOW = """
import QtQuick
import "{qml_dir}"

FramedWindow {{
    title: "Test window"
    contentWidth: 300

    Item {{
        objectName: "filler"
        width: parent.width
        height: 120
    }}
}}
"""


class TestController(FramedWindowController):
    __test__ = False  # not a test class
    window_label = "Test window"

    def __init__(self, engine, qml_file):
        super().__init__(engine)
        self.qml_file = qml_file
        self.hidden = 0
        self.calls = []

    def _qml_file(self):
        return self.qml_file

    def _on_hidden(self):
        self.hidden += 1

    def _call_window(self, method, *args):
        self.calls.append(method)
        super()._call_window(method, *args)


class Env:
    def __init__(self, tmp_path):
        self.theme = Theme(register_fonts())
        register_theme(self.theme)
        self.engine = QQmlApplicationEngine()
        self.warnings: list[str] = []
        self.engine.warnings.connect(lambda ws: self.warnings.extend(w.toString() for w in ws))
        self.qml = tmp_path / "TestWindow.qml"
        self.qml.write_text(TEST_WINDOW.format(qml_dir=QML_DIR.as_uri()), encoding="utf-8")


@pytest.fixture(scope="module")
def env(qapp, tmp_path_factory):
    e = Env(tmp_path_factory.mktemp("framed"))
    yield e
    QTest.qWait(50)
    del e.engine  # QML objects must go before the singletons


@pytest.fixture
def ctl(env):
    controller = TestController(env.engine, env.qml)
    env.warnings.clear()
    yield controller
    controller.close()
    assert env.warnings == []


def grow(window, height):
    filler = window.findChild(QQuickItem, "filler")
    assert filler is not None
    filler.setProperty("height", height)
    QTest.qWait(50)


def test_the_window_is_created_on_the_first_open_with_a_fixed_width(ctl):
    assert ctl.window is None
    ctl.open()
    window = ctl.window
    assert window is not None and window.isVisible()
    assert window.width() == 300 + 2 * SHADOW
    assert window.minimumWidth() == window.maximumWidth() == window.width()
    ctl.open()
    assert ctl.window is window  # reused


def test_the_window_is_centred_on_the_first_open_only(ctl):
    ctl.open()
    window = ctl.window
    area = QGuiApplication.primaryScreen().availableGeometry()
    assert abs(window.x() + window.width() // 2 - area.center().x()) <= 2
    window.setPosition(window.x() + 7, window.y())
    moved = window.x()
    window.hide()
    ctl.open()
    assert window.x() == moved


def test_max_height_comes_from_the_work_area_of_the_windows_screen(ctl, monkeypatch):
    ctl.open()
    window = ctl.window
    area = window.screen().availableGeometry()
    assert window.property("maxHeight") == area.height()
    # after a drag to another screen the work area of that screen counts
    small = QRect(0, 0, 1000, 400)
    monkeypatch.setattr(ctl, "_work_area", lambda w: small)
    ctl._on_screen_changed()
    assert window.property("maxHeight") == 400


def test_a_window_that_grows_past_the_bottom_moves_up(ctl, monkeypatch):
    monkeypatch.setattr(ctl, "_work_area", lambda w: WORK)
    ctl.open()
    window = ctl.window
    window.setPosition(200, 700)
    QTest.qWait(30)
    grow(window, 600)
    assert window.height() > 600
    assert window.y() + window.height() <= WORK.bottom() + 1
    assert window.y() >= WORK.y()
    assert window.x() == 200  # only moved up


def test_a_window_taller_than_the_work_area_is_capped_and_sits_at_its_top(ctl, monkeypatch):
    small = QRect(0, 40, 1920, 300)
    monkeypatch.setattr(ctl, "_work_area", lambda w: small)
    ctl.open()
    ctl.window.setPosition(200, 200)
    grow(ctl.window, 900)
    assert ctl.window.height() == 300 and ctl.window.y() == 40


def test_start_move_and_minimize_reach_the_window(ctl):
    ctl.open()
    ctl.calls.clear()
    ctl.startMove()
    ctl.minimize()
    assert ctl.calls == ["startSystemMove", "showMinimized"]


def test_the_title_bar_drag_and_the_buttons_call_the_controller(ctl):
    ctl.open()
    QTest.qWait(30)
    window = ctl.window
    root = window.contentItem()

    def named(name):
        found, todo = [], [root]
        while todo:
            item = todo.pop()
            if item.objectName() == name:
                found.append(item)
            todo.extend(item.childItems())
        assert len(found) == 1, name
        return found[0]

    assert named("titleBarTitle").property("text") == "Test window"
    ctl.calls.clear()
    QMetaObject.invokeMethod(named("minimizeButton"), "clicked")
    assert ctl.calls == ["showMinimized"]
    QMetaObject.invokeMethod(named("closeButton"), "clicked")
    QTest.qWait(30)
    assert not window.isVisible()
    assert ctl.hidden == 1  # the hook ran on hide


def test_esc_hides_the_window_by_default_and_a_subclass_can_take_it(ctl):
    ctl.open()
    QTest.qWait(30)
    window = ctl.window
    window.requestActivate()
    QTest.keyClick(window, Qt.Key.Key_Escape)
    QTest.qWait(30)
    assert not window.isVisible()

    seen = []
    ctl.escape = lambda: seen.append("esc")
    ctl.open()
    QTest.qWait(30)
    QTest.keyClick(ctl.window, Qt.Key.Key_Escape)
    assert seen == ["esc"] and ctl.window.isVisible()


def test_close_deletes_the_window_and_a_later_open_does_nothing(ctl):
    ctl.open()
    window = ctl.window
    ctl.close()
    assert ctl.window is None
    assert not shiboken6.isValid(window)
    ctl.open()
    assert ctl.window is None


def test_a_failed_load_is_logged_and_nothing_opens(ctl, env, caplog):
    import logging

    ctl.qml_file = env.qml.with_name("Nope.qml")
    with caplog.at_level(logging.ERROR):
        ctl.open()
    assert ctl.window is None
    assert "failed to load" in caplog.text
    env.warnings.clear()
