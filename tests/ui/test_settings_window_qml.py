"""SettingsWindow.qml created through the controller, offscreen (change 10, task 6.2).

The registry is a dict-backed fake; the real one is never touched."""

import re
from pathlib import Path

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QAccessible
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

from budbattery.autostart import RUN_KEY, VALUE_NAME, Autostart
from budbattery.config import Settings
from budbattery.ui import settings_window
from budbattery.ui.settings_window import SettingsWindowController
from budbattery.ui.theme import Theme, register_fonts, register_theme

REG_SZ = 1
COMMAND = r'"C:\app\.venv\Scripts\budbattery.exe"'
NOTE = "Could not change the startup setting."


class FakeRegistry:
    def __init__(self):
        self.values = {}
        self.fail_write = None

    def read(self, path, name):
        return self.values.get((path, name))

    def write_string(self, path, name, value):
        if self.fail_write:
            raise self.fail_write
        self.values[(path, name)] = (value, REG_SZ)

    def delete(self, path, name):
        if self.fail_write:
            raise self.fail_write
        self.values.pop((path, name), None)


class Env:
    def __init__(self):
        self.theme = Theme(register_fonts())
        register_theme(self.theme)
        self.engine = QQmlApplicationEngine()
        self.warnings: list[str] = []
        self.engine.warnings.connect(lambda ws: self.warnings.extend(w.toString() for w in ws))
        self.registry = FakeRegistry()
        self.controller = SettingsWindowController(
            self.engine, Autostart(self.registry, lambda: COMMAND), Settings()
        )
        self.intervals, self.appearances = [], []
        self.controller.pollIntervalChosen.connect(self.intervals.append)
        self.controller.appearanceChosen.connect(self.appearances.append)

    @property
    def window(self):
        return self.controller.window

    def items(self):
        found, todo = [], [self.window.contentItem()]
        while todo:
            item = todo.pop()
            found.append(item)
            todo.extend(item.childItems())
        return found

    def named(self, name, visible=True):
        found = [
            i for i in self.items() if i.objectName() == name and (i.isVisible() or not visible)
        ]
        found.sort(key=lambda i: (i.mapToScene(QPointF(0, 0)).y(), i.mapToScene(QPointF(0, 0)).x()))
        return found

    def one(self, name):
        found = self.named(name)
        assert len(found) == 1, (name, len(found))
        return found[0]

    def segments(self, control):
        found = [i for i in self.items() if i.objectName() == "segment" and control.isAncestorOf(i)]
        return sorted(found, key=lambda i: i.mapToScene(QPointF(0, 0)).x())

    def segment(self, control, index):
        return self.segments(control)[index]

    def click(self, item):
        centre = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier(0), centre)
        QTest.qWait(30)

    def activate(self):
        self.window.requestActivate()
        for _ in range(40):
            if self.window.isActive():
                break
            QTest.qWait(25)
        QTest.qWait(30)

    def tab_order(self):
        """Names of the focus chain from the title bar's first stop, forward, until it repeats."""
        first = self.one("minimizeButton")
        names, item = [first.objectName()], first
        for _ in range(40):
            item = item.nextItemInFocusChain(True)
            if item is None or item is first:
                break
            if item.activeFocusOnTab():
                names.append(item.objectName() or item.metaObject().className())
        return names


@pytest.fixture(scope="module")
def env(qapp):
    e = Env()
    e.controller.open()
    e.activate()
    yield e
    e.controller.close()
    QTest.qWait(50)
    del e.engine  # QML objects must go before the singletons


@pytest.fixture(autouse=True)
def _clean(env):
    env.registry.fail_write = None
    env.registry.values.clear()
    env.controller.setAutostart(False)
    env.controller.chooseAppearance("system")
    env.controller.choosePollInterval(30)
    env.controller._set_licences_note("")
    env.intervals.clear()
    env.appearances.clear()
    env.window.setProperty("maxHeight", 10000)
    if not env.window.isVisible():
        env.controller.open()
    QTest.qWait(30)
    env.warnings.clear()
    yield
    assert env.warnings == []


def texts(env, name):
    return [i.property("text") for i in env.named(name)]


def test_loads_without_warnings_and_is_titled(env):
    assert env.window.isVisible()
    assert env.window.title() == "budbattery Settings"
    assert env.one("titleBarTitle").property("text") == "budbattery Settings"
    assert env.window.flags() & Qt.WindowType.FramelessWindowHint


def test_the_three_groups_are_in_order_with_their_texts(env):
    groups = [env.one(n) for n in ("groupUpdates", "groupStartup", "groupAppearance")]
    ys = [g.mapToScene(QPointF(0, 0)).y() for g in groups]
    assert ys == sorted(ys)
    assert texts(env, "groupHeading") == ["Updates", "Startup", "Appearance"]
    assert texts(env, "settingLabel") == ["Poll interval", "Start with Windows", "Theme"]
    assert texts(env, "settingHint") == [
        "How often budbattery checks battery levels.",
        "Launch quietly in the system tray when you sign in.",
        "System follows the Windows app theme.",
    ]
    assert texts(env, "trayNote") == ["The tray icon always follows the taskbar theme."]


def test_no_text_names_a_windows_version(env):
    every = [
        i.property("text")
        for i in env.items()
        if i.metaObject().indexOfProperty("text") >= 0 and isinstance(i.property("text"), str)
    ]
    # "Start with Windows" is the setting's name; a version is a number or "Windows 1x"
    assert not any(t for t in every if "Windows 10" in t or "Windows 11" in t)


def test_the_label_column_is_left_and_the_control_right(env):
    for control_name, label_index in (("pollControl", 0), ("autostartToggle", 1)):
        label = env.named("settingLabel")[label_index]
        control = env.one(control_name)
        assert label.mapToScene(QPointF(0, 0)).x() < control.mapToScene(QPointF(0, 0)).x()
        label_y = label.mapToScene(QPointF(0, label.height() / 2)).y()
        assert control.mapToScene(QPointF(0, 0)).y() - 40 < label_y


def test_the_segments_are_labelled(env):
    poll = env.one("pollControl")
    assert [s.property("modelData")["label"] for s in env.segments(poll)] == [
        "15 s",
        "30 s",
        "60 s",
    ]
    theme = env.one("appearanceControl")
    assert [s.property("modelData")["label"] for s in env.segments(theme)] == [
        "System",
        "Light",
        "Dark",
    ]


def test_the_current_values_are_selected_on_open(env):
    other = SettingsWindowController(
        env.engine, Autostart(env.registry, lambda: COMMAND), Settings(60, "dark")
    )
    shared, env.controller = env.controller, other
    try:
        other.open()
        env.activate()
        poll = [s.property("selected") for s in env.segments(env.one("pollControl"))]
        theme = [s.property("selected") for s in env.segments(env.one("appearanceControl"))]
        assert poll == [False, False, True]
        assert theme == [False, False, True]
    finally:
        other.close()
        env.controller = shared
        env.warnings.clear()


def test_choosing_a_segment_calls_the_controller(env):
    env.click(env.segment(env.one("pollControl"), 2))
    assert env.intervals == [60]
    assert env.controller.pollIntervalS == 60
    assert env.segment(env.one("pollControl"), 2).property("selected") is True
    env.click(env.segment(env.one("appearanceControl"), 1))
    assert env.appearances == ["light"]
    assert env.segment(env.one("appearanceControl"), 1).property("selected") is True


def test_choosing_the_current_segment_changes_nothing(env):
    env.click(env.segment(env.one("pollControl"), 1))
    assert env.intervals == []


def test_the_toggle_follows_the_registry_through_the_controller(env):
    toggle = env.one("autostartToggle")
    assert toggle.property("checked") is False
    env.click(toggle)
    assert env.registry.values[(RUN_KEY, VALUE_NAME)] == (COMMAND, REG_SZ)
    assert toggle.property("checked") is True
    env.click(toggle)
    assert (RUN_KEY, VALUE_NAME) not in env.registry.values
    assert toggle.property("checked") is False


def test_a_refused_write_leaves_the_toggle_off_and_shows_the_note(env):
    env.registry.fail_write = PermissionError("denied")
    toggle = env.one("autostartToggle")
    note = env.window.findChild(QQuickItem, "autostartNote")
    assert not note.isVisible()
    env.click(toggle)
    assert toggle.property("checked") is False
    assert note.isVisible()
    assert note.property("text") == NOTE
    assert note.property("color").name().upper() == env.theme.property("color")["error"].upper()


def test_the_note_hides_after_the_next_change(env):
    env.registry.fail_write = PermissionError("denied")
    env.click(env.one("autostartToggle"))
    env.registry.fail_write = None
    env.click(env.one("autostartToggle"))
    assert not env.window.findChild(QQuickItem, "autostartNote").isVisible()


def test_the_note_sits_below_the_toggle_row(env):
    env.registry.fail_write = PermissionError("denied")
    env.click(env.one("autostartToggle"))
    note = env.window.findChild(QQuickItem, "autostartNote")
    toggle = env.one("autostartToggle")
    assert note.mapToScene(QPointF(0, 0)).y() >= toggle.mapToScene(QPointF(0, toggle.height())).y()


def test_the_controls_have_accessible_names(env):
    names = {
        "pollControl": "Poll interval",
        "appearanceControl": "Theme",
        "autostartToggle": "Start with Windows",
    }
    for object_name, expected in names.items():
        item = env.one(object_name)
        interface = QAccessible.queryAccessibleInterface(item)
        assert interface is not None and interface.text(QAccessible.Text.Name) == expected


def test_the_tab_order(env):
    env.window.requestActivate()
    order = env.tab_order()
    print("TAB ORDER:", order)
    assert order == [
        "minimizeButton",
        "closeButton",
        "segment",
        "segment",
        "segment",
        "autostartToggle",
        "segment",
        "segment",
        "segment",
        "licencesLink",
    ]


def test_real_tab_presses_walk_the_same_order(env):
    env.activate()
    env.one("minimizeButton").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    walked = []
    for _ in range(9):
        QTest.keyClick(env.window, Qt.Key.Key_Tab)
        QTest.qWait(10)
        walked.append(env.window.activeFocusItem().objectName())
    assert walked == [
        "closeButton",
        "segment",
        "segment",
        "segment",
        "autostartToggle",
        "segment",
        "segment",
        "segment",
        "licencesLink",
    ]


def test_space_on_a_tabbed_segment_chooses_it(env):
    segment = env.segment(env.one("pollControl"), 2)
    segment.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(env.window, Qt.Key.Key_Space)
    QTest.qWait(30)
    assert env.intervals == [60]


def test_escape_closes_the_window(env):
    env.activate()
    env.one("autostartToggle").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(env.window, Qt.Key.Key_Escape)
    QTest.qWait(50)
    assert not env.window.isVisible()
    env.controller.open()  # the fixture reopens anyway; the window object is reused
    env.activate()


def test_a_small_work_area_scrolls_the_content(env):
    env.window.setProperty("maxHeight", 300)
    QTest.qWait(60)
    flick = env.one("scroll")
    assert env.window.height() <= 300
    assert flick.property("contentHeight") > flick.height()
    assert env.one("scrollBar").isVisible()


def test_a_tall_work_area_needs_no_scroll_bar(env):
    env.window.setProperty("maxHeight", 1040)
    QTest.qWait(60)
    flick = env.one("scroll")
    assert flick.property("contentHeight") <= flick.height() + 1
    assert not env.window.findChild(QQuickItem, "scrollBar").isVisible()
    # no empty space below the groups: the window is as tall as its content
    assert env.window.height() == env.window.property("contentHeight") + 2 * 24


def test_the_theme_switches_live(env):
    env.theme.mode = "dark"
    QTest.qWait(30)
    card = max(env.named("frame"), key=lambda i: i.width())  # the window's card
    dark_card = card.property("color").name()
    env.theme.mode = "light"
    QTest.qWait(30)
    assert card.property("color").name() != dark_card
    env.theme.mode = "system"


def test_every_user_visible_string_in_the_source_is_translated():
    source = (
        Path(__file__).resolve().parents[2] / "src/budbattery/ui/qml/SettingsWindow.qml"
    ).read_text(encoding="utf-8")
    literal = re.findall(r"\b(?:text|label|hint|heading|title|Accessible\.name):\s*\"", source)
    assert literal == []
    assert source.count("qsTr(") == 16


FFMPEG = "This software uses libraries from the FFmpeg project under the LGPLv2.1."


@pytest.fixture
def opener(monkeypatch, tmp_path):
    notices = tmp_path / "THIRD-PARTY-NOTICES.txt"
    notices.write_text("synthetic notices", encoding="utf-8")
    monkeypatch.setattr(settings_window, "notices_file", lambda: notices)
    calls = []
    monkeypatch.setattr(
        settings_window, "open_in_default_program", lambda path: calls.append(path) or True
    )
    return calls


def test_the_ffmpeg_sentence_is_shown_below_the_groups(env):
    note = env.one("ffmpegNote")
    assert note.property("text") == FFMPEG
    appearance = env.one("groupAppearance")
    assert (
        note.mapToScene(QPointF(0, 0)).y()
        >= appearance.mapToScene(QPointF(0, appearance.height())).y()
    )


def test_the_licences_link_is_the_last_tab_stop_after_the_last_theme_segment(env):
    link = env.one("licencesLink")
    assert link.activeFocusOnTab()
    order = env.tab_order()
    assert order[-1] == "licencesLink" and order[-2] == "segment"
    assert order.count("licencesLink") == 1
    ffmpeg = env.one("ffmpegNote")
    assert link.mapToScene(QPointF(0, 0)).y() >= ffmpeg.mapToScene(QPointF(0, ffmpeg.height())).y()


def test_the_licences_link_is_a_link_with_its_text_as_name(env):
    interface = QAccessible.queryAccessibleInterface(env.one("licencesLink"))
    assert interface is not None
    assert interface.role() == QAccessible.Role.Link
    assert interface.text(QAccessible.Text.Name) == "Third-party licences"


def test_enter_and_space_on_the_link_open_the_notices(env, opener):
    env.activate()
    env.one("licencesLink").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(env.window, Qt.Key.Key_Return)
    QTest.keyClick(env.window, Qt.Key.Key_Space)
    QTest.qWait(30)
    assert len(opener) == 2 and opener[0] == opener[1] == settings_window.notices_file()


def test_a_click_on_the_link_opens_the_notices(env, opener):
    env.click(env.one("licencesLink"))
    assert opener == [settings_window.notices_file()]


def test_the_licences_note_shows_only_with_text(env, monkeypatch, tmp_path):
    note = env.window.findChild(QQuickItem, "licencesNote")
    assert not note.isVisible()
    monkeypatch.setattr(settings_window, "notices_file", lambda: tmp_path / "missing.txt")
    env.controller.openLicences()
    QTest.qWait(30)
    assert note.isVisible()
    assert note.property("text") == "The licence file could not be opened."
    assert note.property("color").name().upper() == env.theme.property("color")["error"].upper()
    env.controller._set_licences_note("")
    QTest.qWait(30)
    assert not note.isVisible()
