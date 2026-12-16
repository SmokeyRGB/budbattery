"""RemindersWindow.qml created through the controller, offscreen (change 09, task 7.3)."""

from datetime import UTC, datetime

import pytest
from PySide6.QtCore import QMetaObject, QPointF, Qt
from PySide6.QtGui import QAccessible
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

from budbattery.reminders import DEFAULT_RULES, Action, Rule
from budbattery.service import DeviceEntry, Snapshot, TrackedState
from budbattery.ui.reminders_window import RemindersWindowController
from budbattery.ui.theme import Theme, register_fonts, register_theme

MAC = "02:00:00:00:00:01"
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
TONE, DIALOG, TOAST = Action.TONE, Action.DIALOG, Action.TOAST
RULES = (
    Rule(40, frozenset({TOAST, TONE}), "bird"),
    Rule(30, frozenset({DIALOG, TOAST})),
    Rule(15, frozenset({TONE, DIALOG, TOAST}), "custom/gone.wav"),
)


def snapshot(rules=DEFAULT_RULES, name="Example Buds"):
    entry = DeviceEntry(MAC, name, True, 50, True, False, True, NOW)
    return Snapshot(
        TrackedState.LIVE, entry, (entry,), frozenset({MAC}), False, NOW, None, None, rules=rules
    )


class NoPlayer:
    def __init__(self):
        self.released = 0

    def play(self, tone_id):
        pass

    def release(self):
        self.released += 1


class NoUploader:
    def __init__(self):
        from PySide6.QtCore import QObject, Signal

        class Signals(QObject):
            started = Signal(str)
            accepted = Signal(str)
            rejected = Signal(str, str, str)
            deleted = Signal(str)
            deleteFailed = Signal(str)

            def upload(self):
                pass

        self.inner = Signals()
        self.started, self.accepted, self.rejected = (
            self.inner.started,
            self.inner.accepted,
            self.inner.rejected,
        )
        self.deleted, self.deleteFailed = self.inner.deleted, self.inner.deleteFailed
        self.deletes = []
        self.busy = False  # like ToneUploader.busy
        self.started.connect(lambda _: setattr(self, "busy", True))
        self.accepted.connect(lambda _: setattr(self, "busy", False))
        self.rejected.connect(lambda *_: setattr(self, "busy", False))

    def upload(self):
        pass

    def delete(self, tone_id):
        self.deletes.append(tone_id)


class Env:
    def __init__(self, tmp_path):
        self.theme = Theme(register_fonts())
        register_theme(self.theme)
        self.engine = QQmlApplicationEngine()
        self.warnings: list[str] = []
        self.engine.warnings.connect(lambda ws: self.warnings.extend(w.toString() for w in ws))
        self.uploader = NoUploader()
        self.player = NoPlayer()
        self.tones = tmp_path / "tones"
        self.controller = RemindersWindowController(
            self.engine, self.player, self.tones, self.uploader
        )

    @property
    def window(self):
        return self.controller.window

    def items(self):
        top = self.window.contentItem()
        found, todo = [], [top]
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

    def click(self, item):
        QMetaObject.invokeMethod(item, "clicked")
        QTest.qWait(10)

    def activate(self):
        self.window.requestActivate()
        for _ in range(40):
            if self.window.isActive():
                break
            QTest.qWait(25)
        QTest.qWait(30)

    def focus_chain(self, start):
        """The names of the focus chain from `start` until it comes back, forward."""
        names, item = [], start
        for _ in range(80):
            item = item.nextItemInFocusChain(True)
            if item is start or item is None:
                break
            names.append(item.objectName() or item.metaObject().className())
        return names


@pytest.fixture(scope="module")
def env(qapp, tmp_path_factory):
    e = Env(tmp_path_factory.mktemp("tones-parent"))
    e.controller.on_snapshot(snapshot(RULES))
    e.controller.open()
    e.activate()
    yield e
    e.controller.close()
    QTest.qWait(50)
    del e.engine  # QML objects must go before the singletons


@pytest.fixture(autouse=True)
def _clean(env):
    env.controller.__dict__.pop("_call_window", None)  # a test's WindowSpy
    env.controller.cancelEdit()
    env.controller.on_snapshot(snapshot(RULES))
    env.window.setProperty("maxHeight", 10000)
    env.window.showNormal()
    if not env.window.isVisible():
        env.controller.open()
    QTest.qWait(30)
    env.warnings.clear()
    yield
    assert env.warnings == []


def texts(item_list, name):
    return [i.property("text") for i in item_list if i.objectName() == name]


def test_loads_without_warnings_and_is_titled_after_the_device(env):
    QTest.qWait(30)
    assert env.window.isVisible()
    assert env.window.title() == "Reminders — Example Buds"
    assert env.one("headerTitle").property("text") == "Reminders — Example Buds"
    assert env.window.flags() & Qt.WindowType.Window
    assert env.window.flags() & Qt.WindowType.FramelessWindowHint
    assert env.window.flags() & Qt.WindowType.WindowMinimizeButtonHint


def test_the_header_texts(env):
    assert env.one("headerAppliesTo").property("text") == (
        "Applies only to this tracked device. Tracking another device switches this window."
    )
    assert env.one("headerNote").property("text") == (
        "A reminder comes once when the battery drops to a rule's level."
    )


def test_the_rows_render_the_view_model(env):
    rows = env.named("ruleRow")
    assert len(rows) == 3
    assert texts(env.named("ruleLevel"), "ruleLevel") == ["40%", "30%", "15%"]
    assert texts(env.named("ruleActions"), "ruleActions") == [
        "Tone · Toast",
        "Dialog · Toast",
        "Tone · Dialog · Toast",
    ]
    assert texts(env.named("ruleTone"), "ruleTone") == ["Bird", "No tone", "gone (missing)"]
    assert not env.named("emptyState")


def test_the_empty_state_shows_with_no_rules(env):
    env.controller.on_snapshot(snapshot(()))
    QTest.qWait(30)
    assert not env.named("ruleRow")
    assert env.one("emptyState")
    assert env.one("emptyTitle").property("text") == "No rules for Example Buds"
    assert env.one("emptyText").property("text") == (
        "Add a rule to get a quiet reminder when the battery drops to a level you care about."
    )
    env.click(env.one("emptyAddButton"))
    assert env.controller.editing == "new"


def test_the_title_follows_the_tracked_device(env):
    env.controller.on_snapshot(snapshot(RULES, name="Example Headset"))
    QTest.qWait(30)
    assert env.window.title() == "Reminders — Example Headset"


def test_add_rule_opens_the_editor_under_the_toolbar(env):
    env.click(env.one("addRuleButton"))
    editor = env.one("newRuleEditor")
    assert env.controller.editing == "new"
    assert editor.height() > 0
    assert env.one("editorHeading").property("text") == "Add rule"
    assert env.one("levelInput").property("text") == "20"
    assert env.one("levelBadge").property("text") == "20%"
    assert env.one("toneChip").property("checked") is True
    assert env.one("dialogChip").property("checked") is False
    assert not env.named("editorError")
    rows = env.named("toneRow")
    assert len(rows) == 7
    assert [r.property("text") for r in rows][:2] == ["Chime (default)", "Synth"]
    assert rows[0].property("selected") is True
    assert env.one("toneHint").property("text") == "WAV, OGG, FLAC or MP3; at most 5 s and 5 MB."


def test_edit_rule_shows_the_editor_in_place_of_its_row(env):
    rows = env.named("ruleRow")
    env.click(env.named("editButton")[1])  # the 30% rule
    assert env.controller.editing == 30
    assert len(env.named("ruleRow")) == len(rows) - 1
    assert env.one("editorHeading").property("text") == "Edit rule"
    assert env.one("levelInput").property("text") == "30"
    assert env.one("toneChip").property("checked") is False
    assert not env.named("toneSection")  # the tone list is hidden while the tone action is off


def test_toggling_chips_shows_the_error_and_disables_save(env):
    env.click(env.one("addRuleButton"))
    env.click(env.one("toneChip"))
    assert env.one("editorErrorText").property("text") == (
        "Keep at least one action selected (Tone, Dialog, or Toast)."
    )
    assert env.one("saveButton").property("enabled") is False
    assert not env.named("toneSection")
    env.click(env.one("toastChip"))
    assert not env.named("editorError")
    assert env.one("saveButton").property("enabled") is True


def test_the_stepper_and_the_level_field(env):
    env.click(env.one("addRuleButton"))
    env.click(env.one("increaseButton"))
    assert env.one("levelInput").property("text") == "21"
    env.click(env.one("decreaseButton"))
    env.click(env.one("decreaseButton"))
    assert env.one("levelInput").property("text") == "19"
    assert env.one("levelBadge").property("text") == "19%"
    env.controller.setLevelText("15")
    QTest.qWait(10)
    assert env.one("editorErrorText").property("text") == (
        "A rule at 15% already exists for this device."
    )


def test_typing_in_the_level_field_reaches_the_controller(env):
    env.click(env.one("addRuleButton"))
    field = env.one("levelInput")
    field.forceActiveFocus()
    QTest.keyClick(env.window, Qt.Key.Key_Backspace)
    QTest.keyClick(env.window, Qt.Key.Key_Backspace)
    QTest.keyClick(env.window, Qt.Key.Key_3)
    QTest.keyClick(env.window, Qt.Key.Key_3)
    assert env.controller.levelText == "33"
    assert field.property("text") == "33"
    QTest.keyClick(env.window, Qt.Key.Key_A)  # not a digit
    assert env.controller.levelText == "33"


def test_typing_0_shows_the_range_message(env):
    # spec reminder-settings "Level out of range"
    env.click(env.one("addRuleButton"))
    env.one("levelInput").forceActiveFocus()
    QTest.keyClick(env.window, Qt.Key.Key_Backspace)
    QTest.keyClick(env.window, Qt.Key.Key_Backspace)
    QTest.keyClick(env.window, Qt.Key.Key_0)
    QTest.qWait(10)
    assert env.controller.levelText == "0"
    assert env.one("editorErrorText").property("text") == (
        "Battery level must be between 1% and 99%."
    )
    assert env.one("saveButton").property("enabled") is False


def test_a_third_digit_is_not_taken(env):
    # spec reminder-settings "At most two digits"
    env.click(env.one("addRuleButton"))
    field = env.one("levelInput")
    field.forceActiveFocus()
    QTest.keyClick(env.window, Qt.Key.Key_Backspace)
    QTest.keyClick(env.window, Qt.Key.Key_Backspace)
    for key in (Qt.Key.Key_9, Qt.Key.Key_9, Qt.Key.Key_5):
        QTest.keyClick(env.window, key)
    assert field.property("text") == "99"
    assert env.controller.levelText == "99"


def test_selecting_a_tone_and_preview(env, monkeypatch):
    played = []
    monkeypatch.setattr(env.player, "play", played.append)
    env.click(env.one("addRuleButton"))
    env.click(env.named("toneRow")[3])  # bird
    assert env.controller.tone == "bird"
    assert env.named("toneRow")[3].property("selected") is True
    env.click(env.one("previewButton"))
    assert played == ["bird"]


def test_the_copying_line_and_the_rejection_box(env):
    env.click(env.one("addRuleButton"))
    assert not env.named("uploadCopying") and not env.named("uploadRejection")
    env.controller.upload()
    env.uploader.started.emit("trail.wav")
    QTest.qWait(10)
    assert env.one("uploadCopying").property("text") == "Copying trail.wav…"
    assert env.one("saveButton").property("enabled") is False
    env.uploader.rejected.emit("length", "loop.mp3", "8.2")
    QTest.qWait(10)
    assert not env.named("uploadCopying")
    assert env.one("uploadRejectionTitle").property("text") == "Audio too long"
    assert env.one("uploadRejectionMessage").property("text") == (
        "loop.mp3 is 8.2 s. Uploaded tones must be 5 s or shorter."
    )
    assert env.one("saveButton").property("enabled") is True
    # no dismiss control inside the box
    box = env.one("uploadRejection")
    assert [i for i in env.items() if i.activeFocusOnTab() and box.isAncestorOf(i)] == []


def test_save_and_cancel_buttons(env):
    edits = []
    env.controller.editRequested.connect(lambda mac, edit: edits.append(edit))
    env.click(env.one("addRuleButton"))
    env.click(env.one("cancelButton"))
    assert env.controller.editing is None and edits == []
    env.click(env.one("addRuleButton"))
    env.controller.setLevelText("35")
    env.click(env.one("saveButton"))
    assert env.controller.editing is None
    assert [e.rule.level for e in edits] == [35]
    env.click(env.one("addRuleButton"))
    env.click(env.one("saveButton"))  # level 20 is free
    assert len(edits) == 2


def test_delete_button_emits_a_removal(env):
    edits = []
    env.controller.editRequested.connect(lambda mac, edit: edits.append(edit))
    env.click(env.named("deleteButton")[0])
    assert [(e.old_level, e.rule) for e in edits] == [(40, None)]


def test_esc_closes_the_editor_first_then_the_window(env):
    env.activate()
    env.click(env.one("addRuleButton"))
    assert env.controller.editing == "new"
    QTest.keyClick(env.window, Qt.Key.Key_Escape)
    assert env.controller.editing is None
    assert env.window.isVisible()
    QTest.keyClick(env.window, Qt.Key.Key_Escape)
    assert not env.window.isVisible()


def test_closing_hides_the_window_and_keeps_the_object(env):
    window = env.window
    window.close()
    assert not window.isVisible()
    env.controller.open()
    assert env.window is window and window.isVisible()


def test_the_height_follows_the_content_and_is_capped(env):
    window = env.window
    height = window.height()
    env.click(env.one("addRuleButton"))
    QTest.qWait(30)
    assert window.height() > height
    window.setProperty("maxHeight", 300)
    QTest.qWait(30)
    assert window.height() == 300
    flick = env.one("scroll")
    assert flick.property("contentHeight") > flick.height()
    window.setProperty("maxHeight", 10000)
    QTest.qWait(30)
    assert window.width() == 520 + 2 * 24  # the mock's width plus the shadow margin


def test_both_themes_render_without_warnings(env):
    env.click(env.one("addRuleButton"))
    env.controller.upload()
    env.uploader.rejected.emit("copy", "a.wav", "")
    for mode in ("dark", "light"):
        env.theme.mode = mode
        QTest.qWait(30)
        assert env.window.isVisible()
    env.theme.mode = "system"


def test_tab_reaches_every_control_in_reading_order(env):
    env.click(env.one("addRuleButton"))
    env.controller.upload()
    env.uploader.rejected.emit("type", "x.aac", "")
    start = env.one("addRuleButton")
    chain = env.focus_chain(start)
    names = [n for n in chain if n]
    wanted = [
        "decreaseButton",
        "levelInput",
        "increaseButton",
        "toneChip",
        "dialogChip",
        "toastChip",
        "previewButton",
        "uploadButton",
        *["toneRow"] * 7,
        "cancelButton",
        "saveButton",
        "editButton",
        "deleteButton",
        "editButton",
        "deleteButton",
        "editButton",
        "deleteButton",
    ]
    interesting = [n for n in names if n in set(wanted)]
    assert interesting == wanted
    assert names.index("decreaseButton") < names.index("levelInput") < names.index("increaseButton")


def test_every_interactive_item_shows_the_focus_indicator_when_tabbed_to(env):
    env.click(env.one("addRuleButton"))
    for name in ("toneChip", "toneRow", "decreaseButton", "saveButton", "editButton"):
        items = env.named(name)
        assert items, name
        item = items[0]
        item.forceActiveFocus(Qt.FocusReason.TabFocusReason)
        assert item.property("activeFocus") is True
        assert item.property("mouseFocused") is False


def test_enter_and_space_activate_a_focused_chip(env):
    env.activate()
    env.click(env.one("addRuleButton"))
    chip = env.one("dialogChip")
    chip.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(env.window, Qt.Key.Key_Space)
    assert env.controller.dialogAction is True
    QTest.keyClick(env.window, Qt.Key.Key_Return)
    assert env.controller.dialogAction is False


def test_items_are_qquickitems(env):
    assert all(isinstance(i, QQuickItem) for i in env.items())


def _active(env, loader_name):
    # every rule row has an editor Loader; only the open one is active
    (loader,) = [i for i in env.named(loader_name) if i.property("active")]
    return loader


def _editor_fits(env, loader_name):
    """The editor's loader and the editor inside it have the editor's content height."""
    loader = _active(env, loader_name)
    editor = loader.property("item")
    return editor.property("height") == editor.property("implicitHeight") and loader.property(
        "height"
    ) == editor.property("implicitHeight")


@pytest.mark.parametrize(
    ("open_editor", "loader_name"),
    [
        (lambda env: env.click(env.one("addRuleButton")), "newRuleEditor"),
        (lambda env: env.controller.editRule(15), "ruleEditor"),
    ],
)
def test_the_editor_follows_its_content_height(env, open_editor, loader_name):
    # owner check 9.3/9.4: the editor kept its first height (a Loader with an explicit height
    # overrides the item's own height binding), so content overflowed or left a gap.
    # Waits poll for the settled layout instead of a fixed time (it lagged more than 10 ms
    # under full-suite load, review run 2026-12-15).
    def height():
        return _active(env, loader_name).property("item").property("height")

    open_editor(env)
    assert _settled(lambda: _editor_fits(env, loader_name))
    tall = height()
    env.click(env.one("toneChip"))  # Tone off: the tone list goes away
    assert _settled(lambda: _editor_fits(env, loader_name) and height() < tall)
    env.click(env.one("toneChip"))  # Tone on again
    assert _settled(lambda: _editor_fits(env, loader_name) and height() == tall)


def _settled(condition, timeout_ms=3000):
    """Pump events until `condition()` holds; False after `timeout_ms`."""
    waited = 0
    while not condition():
        if waited >= timeout_ms:
            return False
        QTest.qWait(10)
        waited += 10
    return True


# --- the frame, task 7.4 (design D10) ---------------------------------------------------------

GUTTER_XL = 24  # the shadow margin (Theme.space.gutterXl)


class WindowSpy:
    """Replaces the controller's window calls: records what QML asks the window system for."""

    def __init__(self, env):
        self.calls = []
        env.controller._call_window = lambda method, *args: self.calls.append((method, *args))


def press_at(env, item, dx=0.5, dy=0.5):
    """A real mouse press and release in the middle of `item` (window coordinates)."""
    point = item.mapToScene(QPointF(item.width() * dx, item.height() * dy)).toPoint()
    QTest.mousePress(env.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    QTest.mouseRelease(env.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    QTest.qWait(10)


def test_the_title_bar_names_the_device_and_follows_it(env):
    assert env.one("titleBarTitle").property("text") == "Reminders — Example Buds"
    env.controller.on_snapshot(snapshot(RULES, name="Example Headset"))
    QTest.qWait(30)
    assert env.one("titleBarTitle").property("text") == "Reminders — Example Headset"


def test_the_window_buttons_are_named(env):
    QAccessible.setActive(True)
    names = {
        n: QAccessible.queryAccessibleInterface(env.one(n)).text(QAccessible.Text.Name)
        for n in ("minimizeButton", "closeButton")
    }
    assert names == {"minimizeButton": "Minimize", "closeButton": "Close"}


def test_minimize_asks_the_window_to_minimize(env):
    spy = WindowSpy(env)
    env.click(env.one("minimizeButton"))
    assert spy.calls == [("showMinimized",)]


def test_minimize_really_minimizes_and_the_window_comes_back(env):
    from PySide6.QtGui import QWindow

    env.click(env.one("minimizeButton"))
    assert env.window.visibility() == QWindow.Visibility.Minimized
    env.window.showNormal()
    assert env.window.visibility() == QWindow.Visibility.Windowed


def test_the_close_button_hides_the_window(env):
    env.click(env.one("closeButton"))
    assert not env.window.isVisible()


def test_a_press_on_the_title_bar_starts_the_system_move(env):
    spy = WindowSpy(env)
    press_at(env, env.one("titleBarDrag"), dx=0.4)
    assert spy.calls == [("startSystemMove",)]


def test_pressing_a_window_button_does_not_move_the_window(env):
    spy = WindowSpy(env)
    press_at(env, env.one("minimizeButton"))
    assert ("startSystemMove",) not in spy.calls


def test_no_resize_handle_exists(env):
    from PySide6.QtCore import QObject

    names = [o.objectName() for o in env.window.findChildren(QObject) if o.objectName()]
    assert not [n for n in names if n.startswith("resize")]


def test_the_size_limits(env):
    window = env.window
    # the title bar plus one rule row, never smaller
    assert 100 < window.minimumHeight() - 2 * GUTTER_XL < 200
    window.setProperty("maxHeight", 640)
    QTest.qWait(10)
    assert window.maximumHeight() == 640


def test_the_width_is_fixed(env):
    window = env.window
    width = 520 + 2 * GUTTER_XL
    assert window.minimumWidth() == window.maximumWidth() == width
    assert window.width() == width


def test_the_window_grows_with_the_editor_and_shrinks_after_an_upload_and_save(env):
    env.tones.mkdir(parents=True, exist_ok=True)
    bell = env.tones / "bell.wav"
    bell.write_bytes(b"RIFF")
    try:
        window = env.window
        h0 = window.height()
        env.click(env.one("addRuleButton"))
        QTest.qWait(30)
        h1 = window.height()
        assert h1 > h0
        env.uploader.started.emit("bell.wav")
        env.uploader.accepted.emit("custom/bell.wav")
        QTest.qWait(30)
        env.controller.setLevelText("33")
        env.click(env.one("saveButton"))
        QTest.qWait(30)
        assert window.height() == h0
    finally:
        bell.unlink()  # the tones folder is shared with the other tests, also on a failure


def test_a_small_work_area_caps_the_height_and_the_content_scrolls(env):
    window = env.window
    window.setProperty("maxHeight", 300)
    QTest.qWait(30)
    assert window.height() == 300
    flick = env.one("scroll")
    assert flick.property("contentHeight") > flick.height()
    assert env.one("scrollBar").isVisible()


def test_the_scroll_bar_shows_only_when_the_content_is_taller(env):
    bar = env.window.findChild(QQuickItem, "scrollBar")
    assert bar is not None
    assert not bar.isVisible()  # the window is as tall as its content
    env.window.setProperty("maxHeight", 300)
    QTest.qWait(30)
    assert bar.isVisible()
    env.window.setProperty("maxHeight", 10000)
    QTest.qWait(30)
    assert not bar.isVisible()


def test_the_scroll_bar_has_hover_and_pressed_colours_from_the_theme(env):
    env.window.setProperty("maxHeight", 300)
    QTest.qWait(30)
    bar = env.window.findChild(QQuickItem, "scrollBar")
    handle = bar.property("contentItem")
    normal = handle.property("color")
    bar.setProperty("pressed", True)
    pressed = handle.property("color")
    assert normal != pressed
    assert pressed == env.theme.color["onSurface"]
    assert normal == env.theme.color["outline"]


def test_the_scroll_bar_scrolls_the_content(env):
    env.window.setProperty("maxHeight", 300)
    QTest.qWait(30)
    flick = env.one("scroll")
    bar = env.window.findChild(QQuickItem, "scrollBar")
    assert bar.property("position") == 0
    flick.setProperty("contentY", 40)
    QTest.qWait(10)
    assert bar.property("position") > 0
    flick.setProperty("contentY", 0)


# --- deleting uploaded tones, task 7.5 (design D11) -------------------------------------------


@pytest.fixture
def doorbell(env):
    env.tones.mkdir(exist_ok=True)
    path = env.tones / "doorbell.wav"
    path.write_bytes(b"x")
    yield path
    path.unlink(missing_ok=True)


def tone_row(env, text):
    return next(r for r in env.named("toneRow") if r.property("text") == text)


def delete_button(env, row):
    return next(
        i for i in env.items() if i.objectName() == "trailingButton" and row.isAncestorOf(i)
    )


def test_only_uploaded_tone_rows_have_a_delete_button(env, doorbell):
    env.click(env.one("addRuleButton"))
    rows = env.named("toneRow")
    assert len(rows) == 8
    with_button = [r.property("text") for r in rows if r.property("trailingIcon") == "delete"]
    assert with_button == ["doorbell"]
    visible = [i for i in env.named("trailingButton")]
    assert len(visible) == 1


def test_the_delete_button_is_named_after_the_tone(env, doorbell):
    QAccessible.setActive(True)
    env.click(env.one("addRuleButton"))
    button = delete_button(env, tone_row(env, "doorbell"))
    assert QAccessible.queryAccessibleInterface(button).text(QAccessible.Text.Name) == (
        "Delete doorbell"
    )


def test_the_delete_button_asks_the_controller_and_does_not_select_the_row(env, doorbell):
    env.click(env.one("addRuleButton"))
    env.click(delete_button(env, tone_row(env, "doorbell")))
    assert env.uploader.deletes == ["custom/doorbell.wav"]
    assert env.player.released >= 1
    assert env.controller.tone is None  # clicking the button did not select the tone


def test_pressing_the_delete_button_with_the_mouse_does_not_select_the_row(env, doorbell):
    env.uploader.deletes.clear()
    env.click(env.one("addRuleButton"))
    press_at(env, delete_button(env, tone_row(env, "doorbell")))
    assert env.uploader.deletes == ["custom/doorbell.wav"]
    assert env.controller.tone is None


def test_selecting_the_row_still_works_beside_the_button(env, doorbell):
    env.click(env.one("addRuleButton"))
    row = tone_row(env, "doorbell")
    press_at(env, row, dx=0.2)
    assert env.controller.tone == "custom/doorbell.wav"


def test_a_deleted_tone_leaves_the_list_and_the_default_is_selected(env, doorbell):
    env.click(env.one("addRuleButton"))
    env.controller.selectTone("custom/doorbell.wav")
    doorbell.unlink()
    env.uploader.deleted.emit("custom/doorbell.wav")
    QTest.qWait(20)
    rows = env.named("toneRow")
    assert len(rows) == 7
    assert [r.property("text") for r in rows if r.property("selected")] == ["Chime (default)"]
    assert not env.named("trailingButton")


def test_a_rule_naming_the_deleted_tone_shows_it_as_missing(env, doorbell):
    env.controller.on_snapshot(snapshot((Rule(15, frozenset({TONE}), "custom/doorbell.wav"),)))
    QTest.qWait(20)
    assert texts(env.named("ruleTone"), "ruleTone") == ["doorbell"]
    env.click(env.one("addRuleButton"))
    doorbell.unlink()
    env.uploader.deleted.emit("custom/doorbell.wav")
    QTest.qWait(20)
    assert texts(env.named("ruleTone"), "ruleTone") == ["doorbell (missing)"]
    assert env.one("ruleTone").property("color") == env.theme.color["error"]


def test_a_failed_delete_shows_the_box_and_the_tone_stays(env, doorbell):
    env.click(env.one("addRuleButton"))
    env.click(delete_button(env, tone_row(env, "doorbell")))
    env.uploader.deleteFailed.emit("doorbell.wav")
    QTest.qWait(20)
    assert env.one("uploadRejectionTitle").property("text") == "Could not delete tone"
    assert env.one("uploadRejectionMessage").property("text") == (
        "doorbell.wav could not be deleted. Close any program that uses it and try again."
    )
    assert tone_row(env, "doorbell")  # still listed
    assert env.one("saveButton").property("enabled") is True
    env.controller.cancelEdit()
    QTest.qWait(20)
    assert not env.named("uploadRejection")


def test_a_refused_edit_shows_the_note_strip_and_it_clears(env):
    assert env.named("editNote") == []
    env.controller.on_edit_refused()
    QTest.qWait(30)
    assert env.one("editNoteText").property("text") == (
        "Your change was not saved because the rules changed. Please try again."
    )
    env.controller.addRule()
    QTest.qWait(30)
    assert env.named("editNote") == []


def test_a_row_content_change_keeps_the_open_editor_focus_and_scroll(env):
    env.window.setProperty("maxHeight", 520)
    env.controller.editRule(15)
    QTest.qWait(50)
    rows = env.named("toneRow")
    assert rows
    target = rows[-1]
    target.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    QTest.qWait(30)
    flick = env.one("scroll")
    flick.setProperty("contentY", 30)
    QTest.qWait(30)
    focused, scrolled = env.window.activeFocusItem(), flick.property("contentY")
    assert focused is not None and scrolled > 0
    # another rule's tone changes: only row contents differ, the set of levels is the same
    changed = (Rule(40, frozenset({TOAST, TONE}), "marimba"), *RULES[1:])
    env.controller.on_snapshot(snapshot(changed))
    QTest.qWait(50)
    assert texts(env.named("ruleTone"), "ruleTone")[0] == "Marimba"
    assert env.window.activeFocusItem() is focused
    assert flick.property("contentY") == scrolled
