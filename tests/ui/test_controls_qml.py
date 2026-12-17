"""Toggle and SegmentedControl (change 10, design D8), loaded offscreen."""

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QAccessible, QColor
from PySide6.QtQml import QQmlProperty
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest

from budbattery.ui import tokens
from budbattery.ui.theme import Theme, register_fonts, register_theme

QML_DIR = Path(__file__).resolve().parents[2] / "src" / "budbattery" / "ui" / "qml"
SETTLE_MS = 250  # longer than the state-change motion (120 ms)

HARNESS = """
import QtQuick
import "{qml_dir}"

Item {{
    id: root
    width: 480
    height: 200
    property int toggledCount: 0
    property int disabledCount: 0
    property string chosenValues: ""
    property int disabledChosen: 0

    Toggle {{
        id: toggle
        objectName: "toggle"
        x: 20
        y: 20
        onToggled: {{ root.toggledCount++; checked = !checked }}
    }}
    Toggle {{
        objectName: "disabledToggle"
        x: 100
        y: 20
        enabled: false
        checked: true
        onToggled: root.disabledCount++
    }}
    SegmentedControl {{
        objectName: "seg"
        x: 20
        y: 80
        model: [
            {{ value: "system", label: "System" }},
            {{ value: "light", label: "Light" }},
            {{ value: "dark", label: "Dark" }}
        ]
        current: "light"
        onChosen: (value) => root.chosenValues += value + ","
    }}
    SegmentedControl {{
        objectName: "disabledSeg"
        x: 20
        y: 140
        enabled: false
        model: [{{ value: "a", label: "A" }}, {{ value: "b", label: "B" }}]
        current: "a"
        onChosen: root.disabledChosen++
    }}
}}
"""


class Env:
    def __init__(self, tmp_path):
        self.theme = Theme(register_fonts())
        register_theme(self.theme)
        self.warnings: list[str] = []
        path = tmp_path / "Harness.qml"
        path.write_text(HARNESS.format(qml_dir=QML_DIR.as_uri()), encoding="utf-8")
        self.view = QQuickView()
        self.view.engine().warnings.connect(
            lambda ws: self.warnings.extend(w.toString() for w in ws)
        )
        self.view.setSource(path.as_uri())
        assert self.view.status() == QQuickView.Status.Ready, self.view.errors()
        self.root = self.view.rootObject()
        self.view.show()
        self.view.requestActivate()
        for _ in range(40):
            if self.view.isActive():
                break
            QTest.qWait(25)
        QTest.qWait(30)

    def find(self, name, parent=None):
        found, todo = [], [parent or self.root]
        while todo:
            item = todo.pop()
            if item.objectName() == name:
                found.append(item)
            todo.extend(item.childItems())
        assert len(found) == 1, (name, len(found))
        return found[0]

    def segments(self, name):
        control = self.find(name)
        found, todo = [], [control]
        while todo:
            item = todo.pop()
            if item.objectName() == "segment":
                found.append(item)
            todo.extend(item.childItems())
        found.sort(key=lambda i: i.mapToScene(QPointF(0, 0)).x())
        return found

    def centre(self, item):
        return item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()

    def click(self, item):
        QTest.mouseClick(
            self.view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, self.centre(item)
        )
        QTest.qWait(20)

    def key(self, key):
        QTest.keyClick(self.view, key)
        QTest.qWait(20)

    def focused(self):
        return self.view.activeFocusItem()

    def ring(self, item):
        return self.find("focusRing", item).isVisible()

    def chosen(self):
        return [v for v in self.root.property("chosenValues").split(",") if v]

    def reset(self):
        self.root.setProperty("toggledCount", 0)
        self.root.setProperty("disabledCount", 0)
        self.root.setProperty("chosenValues", "")
        self.root.setProperty("disabledChosen", 0)
        self.find("toggle").setProperty("checked", False)
        self.find("toggle").setProperty("mouseFocused", False)
        self.find("seg").setProperty("current", "light")
        self.find("toggle").forceActiveFocus()
        self.find("toggle").setProperty("focus", False)
        self.view.contentItem().forceActiveFocus()
        QTest.qWait(20)


@pytest.fixture(scope="module")
def env(qapp, tmp_path_factory):
    e = Env(tmp_path_factory.mktemp("controls"))
    yield e
    e.view.close()
    QTest.qWait(30)
    e.view.setSource("")
    del e.view  # QML objects must go before the singletons


@pytest.fixture(autouse=True)
def _clean(env):
    env.theme.mode = "light"
    env.reset()
    env.warnings.clear()
    yield
    env.theme.mode = "light"
    assert env.warnings == []


def border_colour(item):
    return QQmlProperty(item, "border.color").read()


def token(env, name):
    return QColor(env.theme.color[name])


# -- toggle -------------------------------------------------------------------------------------


def test_the_toggle_has_the_token_size(env):
    toggle = env.find("toggle")
    assert (toggle.width(), toggle.height()) == (
        tokens.SIZES["toggle_width"],
        tokens.SIZES["toggle_height"],
    )
    knob = env.find("knob", toggle)
    assert knob.width() == knob.height() == tokens.SIZES["toggle_knob"]


def test_a_click_emits_toggled_once_and_the_owner_switches_it(env):
    toggle = env.find("toggle")
    env.click(toggle)
    assert env.root.property("toggledCount") == 1
    assert toggle.property("checked") is True
    env.click(toggle)
    assert env.root.property("toggledCount") == 2
    assert toggle.property("checked") is False


@pytest.mark.parametrize("key", [Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter])
def test_space_and_enter_emit_toggled_once(env, key):
    toggle = env.find("toggle")
    toggle.forceActiveFocus()
    QTest.qWait(20)
    env.key(key)
    assert env.root.property("toggledCount") == 1
    assert toggle.property("checked") is True


def test_the_toggle_does_not_flip_itself(env):
    # controlled: without an `onToggled` that sets `checked`, the state stays as the owner set it
    toggle = env.find("disabledToggle")
    assert toggle.property("checked") is True
    env.click(toggle)
    assert toggle.property("checked") is True


@pytest.mark.parametrize("dark", [False, True])
def test_off_and_on_use_the_colour_tokens(env, dark):
    env.theme.mode = "dark" if dark else "light"
    toggle = env.find("toggle")
    track, knob = env.find("track", toggle), env.find("knob", toggle)
    QTest.qWait(SETTLE_MS)
    assert track.property("color") == token(env, "surfaceContainerHighest")
    assert border_colour(track) == token(env, "outline")
    assert knob.property("color") == token(env, "outline")
    assert knob.x() == (tokens.SIZES["toggle_height"] - tokens.SIZES["toggle_knob"]) / 2

    toggle.setProperty("checked", True)
    QTest.qWait(SETTLE_MS)
    assert track.property("color") == token(env, "primary")
    assert border_colour(track).alpha() == 0
    assert knob.property("color") == token(env, "onPrimary")
    assert knob.x() == tokens.SIZES["toggle_width"] - tokens.SIZES["toggle_knob"] - 4  # knob right


def test_hover_changes_the_track(env):
    toggle = env.find("toggle")
    track = env.find("track", toggle)
    QTest.mouseMove(env.view, env.centre(toggle))
    QTest.qWait(SETTLE_MS)
    assert track.property("color") == token(env, "surfaceContainerHigh")
    QTest.mouseMove(env.view, QPoint(env.view.width() - 2, env.view.height() - 2))
    QTest.qWait(SETTLE_MS)
    assert track.property("color") == token(env, "surfaceContainerHighest")


def test_a_disabled_toggle_ignores_input_and_is_dimmed(env):
    toggle = env.find("disabledToggle")
    assert toggle.opacity() == pytest.approx(tokens.SIZES["disabled_opacity"])
    env.click(toggle)
    toggle.forceActiveFocus()
    env.key(Qt.Key.Key_Space)
    env.key(Qt.Key.Key_Return)
    assert env.root.property("disabledCount") == 0
    assert env.focused() is not toggle


def test_the_focus_ring_shows_on_tab_and_not_on_click(env):
    toggle = env.find("toggle")
    env.key(Qt.Key.Key_Tab)
    assert env.focused() is toggle
    assert env.ring(toggle)
    # a click moves the focus there without a ring
    env.key(Qt.Key.Key_Tab)  # leaves the toggle
    env.click(toggle)
    assert env.focused() is toggle
    assert not env.ring(toggle)
    env.key(Qt.Key.Key_Tab)
    env.key(Qt.Key.Key_Backtab)
    assert env.focused() is toggle and env.ring(toggle)


def test_the_toggle_is_a_checkable_accessible_checkbox(env):
    QAccessible.setActive(True)
    toggle = env.find("toggle")
    interface = QAccessible.queryAccessibleInterface(toggle)
    assert interface.role() == QAccessible.Role.CheckBox
    assert not interface.state().checked
    toggle.setProperty("checked", True)
    assert QAccessible.queryAccessibleInterface(toggle).state().checked
    assert interface.state().checkable


# -- segmented control --------------------------------------------------------------------------


def test_three_segments_with_the_current_one_selected(env):
    segments = env.segments("seg")
    assert [s.property("value") for s in segments] == ["system", "light", "dark"]
    assert [s.property("selected") for s in segments] == [False, True, False]


@pytest.mark.parametrize("dark", [False, True])
def test_the_selected_segment_is_filled_and_the_others_are_plain(env, dark):
    env.theme.mode = "dark" if dark else "light"
    QTest.qWait(SETTLE_MS)
    frame = env.find("frame", env.find("seg"))
    assert frame.property("color") == token(
        env, "surfaceContainer" if dark else "surfaceContainerLow"
    )
    assert border_colour(frame) == token(env, "outlineVariant")
    fills = [env.find("segmentFill", s) for s in env.segments("seg")]
    labels = [env.find("segmentLabel", s) for s in env.segments("seg")]
    assert fills[1].property("color") == token(env, "primary")
    assert labels[1].property("color") == token(env, "onPrimary")
    for i in (0, 2):
        assert fills[i].property("color").alpha() == 0
        assert labels[i].property("color") == token(env, "onSurfaceVariant")


def test_a_hovered_segment_is_tinted(env):
    segments = env.segments("seg")
    fill = env.find("segmentFill", segments[0])
    QTest.mouseMove(env.view, env.centre(segments[0]))
    QTest.qWait(SETTLE_MS)
    assert fill.property("color") == token(env, "surfaceContainer")
    env.theme.mode = "dark"
    QTest.qWait(SETTLE_MS)
    assert fill.property("color") == token(env, "surfaceContainerHighest")


def test_a_click_emits_chosen_with_the_value(env):
    segments = env.segments("seg")
    env.click(segments[2])
    env.click(segments[0])
    assert env.chosen() == ["dark", "system"]
    # controlled: `current` stays until the owner changes it
    assert [s.property("selected") for s in segments] == [False, True, False]
    env.find("seg").setProperty("current", "dark")
    assert [s.property("selected") for s in segments] == [False, False, True]


@pytest.mark.parametrize("key", [Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter])
def test_space_and_enter_choose_the_focused_segment(env, key):
    segments = env.segments("seg")
    segments[2].forceActiveFocus()
    QTest.qWait(20)
    env.key(key)
    assert env.chosen() == ["dark"]


def test_each_segment_is_its_own_tab_stop(env):
    segments = env.segments("seg")
    env.find("toggle").forceActiveFocus()
    QTest.qWait(20)
    order = []
    for _ in range(3):
        env.key(Qt.Key.Key_Tab)
        order.append(env.focused())
        assert env.ring(order[-1])  # the focused segment shows the ring, the others do not
        assert [env.ring(s) for s in segments].count(True) == 1
    assert order == segments
    env.key(Qt.Key.Key_Tab)  # the disabled control is skipped: back to the toggle
    assert env.focused() is env.find("toggle")


def test_the_focus_ring_of_a_segment_does_not_show_on_click(env):
    segment = env.segments("seg")[0]
    env.click(segment)
    assert env.focused() is segment
    assert not env.ring(segment)


def test_a_disabled_control_ignores_input_and_is_dimmed(env):
    control = env.find("disabledSeg")
    assert control.opacity() == pytest.approx(tokens.SIZES["disabled_opacity"])
    segments = env.segments("disabledSeg")
    env.click(segments[1])
    segments[1].forceActiveFocus()
    env.key(Qt.Key.Key_Space)
    assert env.root.property("disabledChosen") == 0
    assert not any(s.property("activeFocusOnTab") for s in segments)


def test_the_segments_are_accessible_radio_buttons(env):
    QAccessible.setActive(True)
    interfaces = [QAccessible.queryAccessibleInterface(s) for s in env.segments("seg")]
    assert [i.role() for i in interfaces] == [QAccessible.Role.RadioButton] * 3
    assert [i.text(QAccessible.Text.Name) for i in interfaces] == ["System", "Light", "Dark"]
    assert [i.state().checked for i in interfaces] == [False, True, False]
