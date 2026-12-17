"""Popup.qml and PopupController, loaded offscreen (change 05, tasks 5.2 and 5.3)."""

import types
from datetime import UTC, datetime, timedelta

import pytest
import shiboken6
from PySide6.QtCore import (
    Q_ARG,
    QCoreApplication,
    QEvent,
    QMetaObject,
    QObject,
    QPointF,
    QRect,
    Qt,
    QUrl,
)
from PySide6.QtGui import QKeyEvent
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

from budbattery.service import DeviceEntry, Snapshot, TrackedState
from budbattery.ui import popup as popup_module
from budbattery.ui.popup import PopupController, register_popup
from budbattery.ui.theme import Theme, assets_dir, register_fonts, register_theme

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
MAC = "02:00:00:00:00:%02d"


def entry(n=1, name="Example Buds", connected=True, battery=84, stale=False, tracked=False):
    return DeviceEntry(
        mac=MAC % n,
        name=name,
        connected=connected,
        battery=battery,
        live=connected and battery is not None,
        stale=stale,
        tracked=tracked,
        last_seen=NOW - timedelta(minutes=5) if not connected else None,
    )


def snap(state, tracked=None, devices=(), updated_ago=20):
    return Snapshot(
        state=state,
        tracked=tracked,
        devices=tuple(devices),
        tracked_macs=frozenset({tracked.mac}) if tracked is not None else frozenset(),
        bluetooth_off=state is TrackedState.BLUETOOTH_OFF,
        updated_at=NOW - timedelta(seconds=updated_ago),
        error=None,
        error_since=None,
    )


def fixtures():
    tracked = entry(tracked=True)
    other = entry(2, "Example Speaker", connected=False, battery=60)
    gone = entry(3, "Example Headset", connected=False, battery=None)
    low = entry(1, tracked=True, battery=12)
    return {
        "S1": snap(TrackedState.LIVE, tracked, [tracked, other, gone]),
        "S1-low": snap(TrackedState.LIVE, low, [low]),
        "S2": snap(TrackedState.NO_LEVEL, entry(battery=None, tracked=True), [entry(tracked=True)]),
        "S3-connected": snap(TrackedState.NOTHING_TRACKED, None, [entry(), other]),
        "S3-nothing": snap(TrackedState.NOTHING_TRACKED, None, [other, gone]),
        "S4": snap(TrackedState.STALE, entry(stale=True, tracked=True), [entry(tracked=True)]),
        "S5": snap(TrackedState.NO_DEVICES),
        "S6": snap(
            TrackedState.DISCONNECTED,
            entry(connected=False, battery=40, tracked=True),
            [entry(connected=False, battery=40, tracked=True), other],
        ),
        "S7": snap(TrackedState.NOT_FOUND, entry(connected=False, battery=None, tracked=True), []),
        "S8": snap(TrackedState.BLUETOOTH_OFF),
    }


class Env:
    def __init__(self):
        self.now = [NOW]
        self.theme = Theme(register_fonts())
        register_theme(self.theme)
        self.controller = PopupController(interval_s=30, clock=lambda: self.now[0])
        register_popup(self.controller)
        self.engine = QQmlApplicationEngine()
        self.warnings: list[str] = []
        self.engine.warnings.connect(lambda ws: self.warnings.extend(w.toString() for w in ws))
        self.controller.load(self.engine, QUrl.fromLocalFile(str(assets_dir())))
        self.window = self.controller.window

    def reset(self):
        self.now[0] = NOW
        self.controller._snapshot = None
        self.controller._pending_track = None
        self.controller._failing = False
        self.controller._rebuild()

    def shutdown(self):
        self.controller.close()
        QTest.qWait(150)
        del self.engine  # QML objects must go before the singletons


@pytest.fixture(scope="module")
def env(qapp):
    e = Env()
    assert e.window is not None, e.warnings
    yield e
    e.shutdown()


@pytest.fixture(autouse=True)
def _clean(request):
    # only touch the shared env for tests that use it
    if "env" in request.fixturenames:
        env = request.getfixturevalue("env")
        env.reset()
        env.controller.close()
        QTest.qWait(150)
        env.controller._last_hide = float("-inf")
        env.controller._swallow_until = float("-inf")
        env.controller._tray_geometry = lambda: QRect()
        env.warnings_before = len(env.warnings)
    yield


class FakeClock:
    """A controllable `time.monotonic` for the popup's reopen guard and swallow (change 09, 8.3).

    A guard that is measured against real `QTest.qWait` gaps fails under load: a wait can run
    longer than the guard. With this clock only `advance` moves time, and `qWait` stays only where
    the fade has to run."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    fake = FakeClock()
    # popup.py only uses `time.monotonic`: replace the module reference, not the global clock
    monkeypatch.setattr(popup_module, "time", types.SimpleNamespace(monotonic=fake))
    return fake


def dismiss_and_wait(env):
    QMetaObject.invokeMethod(env.window, "dismiss", Q_ARG("QVariant", "other"))
    QTest.qWait(200)


def test_popup_loads_with_no_warnings(env):
    assert env.warnings == []
    assert env.window.isVisible() is False


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_every_view_renders_without_warnings(env, mode):
    env.theme.mode = mode
    env.controller.open()
    sequence = ["looking", "error-only", *fixtures()]
    for name in sequence:
        env.reset()
        if name == "looking":
            pass
        elif name == "error-only":
            env.controller.on_poll_failed()
        else:
            env.controller.on_snapshot(fixtures()[name])
        QTest.qWait(30)
        assert env.window.height() > 0, name
    # error after an earlier success
    env.controller.on_snapshot(fixtures()["S1"])
    env.controller.on_poll_failed()
    QTest.qWait(30)
    assert env.controller.view["errorBanner"] != ""
    assert env.warnings == []
    env.theme.mode = "system"


def test_open_shows_and_dismiss_hides_after_the_delay(env):
    env.controller.open()
    assert env.window.isVisible()
    QMetaObject.invokeMethod(env.window, "dismiss", Q_ARG("QVariant", "other"))
    assert env.window.isVisible()  # still fading
    QTest.qWait(250)
    assert not env.window.isVisible()


def test_toggle_within_guard_does_not_reopen(env, clock):
    env.controller.open()
    dismiss_and_wait(env)
    assert not env.controller.is_visible()
    env.controller._last_hide = clock()
    env.controller.toggle()
    assert not env.controller.is_visible()
    clock.advance(popup_module.REOPEN_GUARD_S + 0.1)
    env.controller.toggle()
    assert env.controller.is_visible()


def test_ticker_runs_only_while_visible(env):
    assert not env.controller.ticker_active()
    env.controller.open()
    assert env.controller.ticker_active()
    dismiss_and_wait(env)
    assert not env.controller.ticker_active()


def test_updated_text_counts_up(env):
    env.controller.on_snapshot(fixtures()["S1"])
    assert env.controller.view["card"]["updatedText"] == "Updated 20 s ago"
    env.now[0] = NOW + timedelta(seconds=3)
    env.controller._tick()
    assert env.controller.view["card"]["updatedText"] == "Updated 23 s ago"


def test_manual_expand_survives_a_snapshot_and_reopen_resets(env):
    env.controller.on_snapshot(fixtures()["S1"])  # a device is connected
    env.controller.open()
    assert env.window.property("notConnectedExpanded") is False
    env.window.setProperty("notConnectedExpanded", True)
    env.controller.on_snapshot(fixtures()["S1"])
    QTest.qWait(30)
    assert env.window.property("notConnectedExpanded") is True
    dismiss_and_wait(env)
    env.controller.open()
    assert env.window.property("notConnectedExpanded") is False


def test_not_connected_is_expanded_when_nothing_is_connected(env):
    env.controller.on_snapshot(fixtures()["S3-nothing"])
    env.controller.open()
    assert env.window.property("notConnectedExpanded") is True


def test_many_rows_scroll_inside_the_work_area(env):
    many = [entry(n, f"Example Device {n}", connected=False, battery=50) for n in range(1, 41)]
    env.controller.on_snapshot(snap(TrackedState.NOTHING_TRACKED, None, many))
    avail = QRect(0, 0, 1920, 1040)
    env.controller._tray_geometry = lambda: QRect()
    env.controller.open()  # nothing connected: Not connected starts expanded
    assert env.window.property("notConnectedExpanded") is True
    QTest.qWait(30)
    margin = env.theme.space["gutterXl"]
    gap = env.theme.space["gutterSm"]
    cap = popup_module.max_popup_height(avail, margin, gap)
    # the offscreen screen is not 1920x1080, so also check against the property Python set
    assert env.window.height() <= env.window.property("maxHeight")
    env.window.setProperty("maxHeight", cap)
    QTest.qWait(30)
    assert env.window.height() <= cap
    assert env.window.height() == cap  # 40 rows are far taller than the cap
    assert env.warnings == []


def _repeater_counts(env):
    from PySide6.QtCore import QObject

    return sorted(
        o.property("count")
        for o in env.window.findChildren(QObject)
        if o.metaObject().className().startswith("QQuickRepeater")
    )


def test_rows_reach_the_list(env):
    env.controller.on_snapshot(fixtures()["S1"])
    env.controller.open()
    QTest.qWait(30)
    assert _repeater_counts(env) == [1, 2]


def test_tab_reaches_refresh_first(env):
    from PySide6.QtCore import Qt

    env.controller.on_snapshot(fixtures()["S1"])
    env.controller.open()
    QTest.qWait(450)  # the first open becomes active late (spike note)
    QTest.keyClick(env.window, Qt.Key.Key_Tab)
    from PySide6.QtCore import QObject

    refresh = [o for o in env.window.findChildren(QObject) if o.property("icon") == "refresh"]
    assert len(refresh) == 1
    assert refresh[0].property("activeFocus") is True
    assert refresh[0].property("mouseFocused") is False  # so the focus ring shows


def test_a_second_engine_gets_the_new_singletons_and_the_old_ones_survive(qapp):
    def load(theme, controller):
        register_theme(theme)
        register_popup(controller)
        engine = QQmlApplicationEngine()
        warnings: list[str] = []
        engine.warnings.connect(lambda ws: warnings.extend(w.toString() for w in ws))
        controller.load(engine, QUrl.fromLocalFile(str(assets_dir())))
        return engine, warnings

    theme1, popup1 = Theme(register_fonts()), PopupController(interval_s=30)
    engine_a, warnings_a = load(theme1, popup1)
    assert popup1.window is not None, warnings_a
    del engine_a
    theme2, popup2 = Theme(register_fonts()), PopupController(interval_s=30)
    engine_b, warnings_b = load(theme2, popup2)
    assert popup2.window is not None
    assert warnings_b == []
    assert theme1.mode == "system"  # not deleted with engine A
    assert popup1.view is not None
    del engine_b


def test_an_open_before_the_qml_has_loaded_happens_after_loading(qapp):
    theme, controller = Theme(register_fonts()), PopupController(interval_s=30)
    register_theme(theme)
    register_popup(controller)
    controller.open()  # a tray click or second start during start-up
    assert controller.window is None
    engine = QQmlApplicationEngine()
    controller.load(engine, QUrl.fromLocalFile(str(assets_dir())))
    assert controller.is_visible()
    controller.dismiss()
    QTest.qWait(200)
    assert not controller.is_visible()
    del engine


def _bottom_tray(env):
    """A tray geometry at the bottom-right of the primary screen's work area.

    The offscreen platform has no taskbar (available == full geometry), so `popup_position`
    takes its bottom branch and puts the card `gap` above `avail.bottom()`. Returns
    (avail, margin, gap, expected bottom edge of the window).
    """
    from PySide6.QtGui import QGuiApplication

    avail = QGuiApplication.primaryScreen().availableGeometry()
    margin = env.theme.space["gutterXl"]
    gap = env.theme.space["gutterSm"]
    tray = QRect(avail.right() - 40, avail.bottom() - 40, 24, 24)
    env.controller._tray_geometry = lambda: tray
    # No taskbar is visible here, so it counts as auto-hidden: the popup clears the thickness
    # estimated from the tray icon (popup_module.effective_work_area).
    area = popup_module.effective_work_area(tray, avail, avail)
    return avail, margin, gap, area.bottom() + 1 - gap + margin


def _bottom_edge(window):
    return window.y() + window.height()


def _many_with_one_connected(n_not_connected=40):
    first = entry(1, "Example Buds", tracked=True)
    others = [
        entry(n, f"Example Device {n}", connected=False, battery=50)
        for n in range(2, 2 + n_not_connected)
    ]
    return snap(TrackedState.LIVE, first, [first, *others])


def test_popup_stays_pinned_to_the_taskbar_while_the_height_changes(env):
    avail, margin, gap, expected_bottom = _bottom_tray(env)
    env.controller.on_snapshot(_many_with_one_connected())
    env.controller.open()
    QTest.qWait(50)
    bottom = _bottom_edge(env.window)
    assert bottom == expected_bottom
    height_before = env.window.height()

    env.window.setProperty("notConnectedExpanded", True)
    QTest.qWait(50)
    assert env.window.height() > height_before
    assert _bottom_edge(env.window) == bottom
    assert env.window.y() >= avail.top() - margin

    env.window.setProperty("notConnectedExpanded", False)
    QTest.qWait(50)
    assert _bottom_edge(env.window) == bottom


def test_reopen_after_a_tall_popup_keeps_the_bottom_edge(env):
    _avail, _margin, _gap, expected_bottom = _bottom_tray(env)
    env.controller.on_snapshot(_many_with_one_connected())
    env.controller.open()
    QTest.qWait(50)
    first_bottom = _bottom_edge(env.window)
    env.window.setProperty("notConnectedExpanded", True)
    QTest.qWait(50)
    dismiss_and_wait(env)
    env.controller.open()  # resetCollapse() shrinks the window after the first positioning
    QTest.qWait(50)
    assert _bottom_edge(env.window) == first_bottom == expected_bottom


def test_first_open_right_after_load_is_pinned_to_the_taskbar(qapp):
    from PySide6.QtGui import QGuiApplication

    theme, controller = Theme(register_fonts()), PopupController(interval_s=30)
    register_theme(theme)
    register_popup(controller)
    avail = QGuiApplication.primaryScreen().availableGeometry()
    margin, gap = theme.space["gutterXl"], theme.space["gutterSm"]
    tray = QRect(avail.right() - 40, avail.bottom() - 40, 24, 24)
    controller._tray_geometry = lambda: tray
    controller.on_snapshot(_many_with_one_connected())
    controller.open()  # pending-open path: runs inside load()
    engine = QQmlApplicationEngine()
    controller.load(engine, QUrl.fromLocalFile(str(assets_dir())))
    QTest.qWait(100)
    assert controller.is_visible()
    area = popup_module.effective_work_area(tray, avail, avail)
    assert _bottom_edge(controller.window) == area.bottom() + 1 - gap + margin
    controller.dismiss()
    QTest.qWait(200)
    del engine


def _bar_visible(env, qml_file, prop, value, bar_name):
    """Create one QML component on its own with `prop` = `value`; is its bar visible?"""
    from PySide6.QtCore import QObject
    from PySide6.QtQml import QQmlComponent

    component = QQmlComponent(
        env.engine, QUrl.fromLocalFile(str(popup_module.QML_FILE.parent / qml_file))
    )
    obj = component.createWithInitialProperties({prop: value})
    assert obj is not None, component.errorString()
    try:
        return obj.findChild(QObject, bar_name).property("visible")
    finally:
        obj.deleteLater()


def test_not_connected_devices_have_no_bar(env):
    # Owner, 2026-12-10 (round 2): the dashed bar on not-connected devices is removed.
    view = popup_module.popup_view
    tracked = entry(1, connected=False, battery=90, tracked=True)
    devices = [tracked, entry(2, "Example Headset")]
    data = popup_module.view_to_dict(
        view(
            snap(TrackedState.DISCONNECTED, tracked, devices), failing=False, now=NOW, interval_s=30
        )
    )
    assert _bar_visible(env, "DeviceRow.qml", "row", data["notConnectedRows"][0], "rowBar") is False
    assert _bar_visible(env, "DeviceRow.qml", "row", data["connectedRows"][0], "rowBar") is True
    assert _bar_visible(env, "Card.qml", "card", data["card"], "cardBar") is False


def _repeaters(env):
    from PySide6.QtCore import QObject

    return [
        o
        for o in env.window.findChildren(QObject)
        if o.metaObject().className().startswith("QQuickRepeater")
    ]


def _device_rows(env):

    from PySide6.QtQml import QQmlExpression

    rows = []
    for repeater in _repeaters(env):
        for i in range(repeater.property("count")):
            expression = QQmlExpression(
                env.engine.contextForObject(repeater), repeater, f"itemAt({i})"
            )
            item, undefined = expression.evaluate()
            assert item is not None and not undefined, expression.error().toString()
            rows.append(item)
    return rows


def test_a_tick_keeps_the_delegates_and_the_scroll_position(env):
    import dataclasses

    from PySide6.QtCore import QObject

    first = entry(1, "Example Buds", tracked=True)
    others = [
        dataclasses.replace(
            entry(n, f"Example Device {n}", connected=False, battery=50),
            last_seen=NOW - timedelta(seconds=20),
        )
        for n in range(2, 14)
    ]  # 12 not connected, last seen 20 s ago
    env.controller.on_snapshot(snap(TrackedState.LIVE, first, [first, *others]))
    env.controller.open()
    env.window.setProperty("notConnectedExpanded", True)
    env.window.setProperty("maxHeight", 500)  # short enough that the list scrolls
    QTest.qWait(50)
    flick = env.window.findChild(QObject, "deviceList")
    flick.setProperty("contentY", 120.0)
    rows = _device_rows(env)
    assert len(rows) == 13
    for n, row in enumerate(rows):
        row.setProperty("marker", n)  # a recreated delegate would lose it
    assert rows[1].property("r")["secondary"] == "Last seen 20 s: 50%"
    for seconds in (2, 4):
        env.now[0] = NOW + timedelta(seconds=seconds)
        env.controller._tick()
        QTest.qWait(20)
    after = _device_rows(env)
    assert [r.property("marker") for r in after] == list(range(13))
    assert after[1].property("r")["secondary"] == "Last seen 24 s: 50%"  # text did change
    assert flick.property("contentY") == 120.0


def test_counts_notify_only_when_a_count_changes(env):
    seen = []
    env.controller.countsChanged.connect(lambda: seen.append(1))
    env.controller.on_snapshot(fixtures()["S1"])
    assert seen == [1]
    assert (env.controller.connectedCount, env.controller.notConnectedCount) == (1, 2)
    env.now[0] = NOW + timedelta(seconds=5)
    env.controller._tick()
    assert seen == [1]


def test_open_shows_the_ages_of_now_not_of_the_last_tick(env):
    env.controller.on_snapshot(fixtures()["S1"])
    env.now[0] = NOW + timedelta(seconds=25)  # nothing ticked while the popup was hidden
    env.controller.open()
    assert env.controller.view["card"]["updatedText"] == "Updated 45 s ago"


def test_a_long_name_is_elided_and_the_status_line_is_not(env):
    from PySide6.QtQml import QQmlComponent

    name = "Example Wireless Noise Cancelling Headphones Pro Max Ultra 2"
    assert len(name) == 60
    tracked = entry(1, name, connected=False, battery=40, tracked=True)
    data = popup_module.view_to_dict(
        popup_module.popup_view(
            snap(TrackedState.DISCONNECTED, tracked, [tracked]),
            failing=False,
            now=NOW,
            interval_s=30,
        )
    )
    assert data["card"]["headline"] == name
    component = QQmlComponent(
        env.engine, QUrl.fromLocalFile(str(popup_module.QML_FILE.parent / "Card.qml"))
    )
    card = component.createWithInitialProperties({"card": data["card"], "width": 150.0})
    assert card is not None, component.errorString()
    try:
        headline = card.findChild(QObject, "cardHeadline")
        status = card.findChild(QObject, "cardStatus")
        percent = card.findChild(QObject, "cardPercent")
        assert headline.property("truncated") is True
        assert headline.property("width") <= card.property("width")
        assert status.property("visible") is True
        assert status.property("truncated") is False
        assert status.property("text") == data["card"]["statusLine"]
        assert status.property("text").startswith("Not connected")
        assert percent.property("visible") is False  # no hero percent for S6
    finally:
        card.deleteLater()


def _double_click_interval():
    from PySide6.QtGui import QGuiApplication

    return QGuiApplication.styleHints().mouseDoubleClickInterval()


def _focus_lost(env):
    QMetaObject.invokeMethod(env.window, "deactivated")


def test_focus_loss_right_after_opening_waits_for_a_double_click(env):
    from PySide6.QtGui import QWindow

    interval = _double_click_interval()
    env.controller.open()
    QTest.qWait(100)
    thief = QWindow()  # the second click's mouse-down takes the focus
    thief.show()
    thief.requestActivate()
    _focus_lost(env)
    try:
        QTest.qWait(50)
        assert env.window.isVisible()
        timer = env.window.findChild(QObject, "deferredDismiss")
        assert timer.property("running") is True
        env.controller.double_click()
        assert timer.property("running") is False  # the pending dismissal is cancelled
        QTest.qWait(interval + 200)
        assert env.window.isVisible()
    finally:
        thief.destroy()


def test_focus_loss_right_after_opening_still_closes_without_a_double_click(env):
    from PySide6.QtGui import QWindow

    env.controller.open()
    QTest.qWait(100)
    thief = QWindow()  # takes the focus, as the taskbar does on the second click
    thief.show()
    thief.requestActivate()
    try:
        QTest.qWait(_double_click_interval() + 300)
        assert not env.window.isVisible()
    finally:
        thief.destroy()


def test_focus_loss_after_the_double_click_interval_closes_at_once(env):
    env.controller.open()
    env.window.setProperty("shownAt", env.window.property("shownAt") - _double_click_interval() - 1)
    _focus_lost(env)
    QTest.qWait(250)
    assert not env.window.isVisible()


def test_double_click_on_a_hidden_popup_does_nothing(env):
    env.controller.double_click()
    QTest.qWait(50)
    assert not env.window.isVisible()


def test_a_not_connected_row_shows_no_percent_at_the_right_edge(env):
    tracked = entry(1, connected=False, battery=90, tracked=True)
    data = popup_module.view_to_dict(
        popup_module.popup_view(
            snap(TrackedState.DISCONNECTED, tracked, [tracked, entry(2, "Example Headset")]),
            failing=False,
            now=NOW,
            interval_s=30,
        )
    )
    assert (
        _bar_visible(env, "DeviceRow.qml", "row", data["notConnectedRows"][0], "rowPercent")
        is False
    )
    assert _bar_visible(env, "DeviceRow.qml", "row", data["connectedRows"][0], "rowPercent") is True


def test_esc_then_toggle_reopens(env):
    env.controller.open()
    QMetaObject.invokeMethod(env.window, "dismiss", Q_ARG("QVariant", "esc"))
    QTest.qWait(250)
    assert not env.controller.is_visible()
    env.controller.toggle()
    assert env.controller.is_visible()


TRAY = QRect(1800, 1040, 24, 40)


def _open_then_lose_focus(env, *, tray, cursor, left_down=True):
    from PySide6.QtCore import QPoint

    env.controller._left_button_down = lambda: left_down
    env.controller._tray_geometry = lambda: tray
    env.controller._cursor_pos = lambda: QPoint(*cursor)
    env.controller.open()
    env.window.setProperty("shownAt", env.window.property("shownAt") - _double_click_interval() - 1)
    _focus_lost(env)


def test_slow_click_on_the_icon_after_a_focus_loss_does_not_reopen(env, clock):
    _open_then_lose_focus(env, tray=TRAY, cursor=(1810, 1050))
    QTest.qWait(200)  # the fade runs
    clock.advance(1.0)  # the button is held for 1 s
    assert not env.controller.is_visible()
    env.controller.toggle()  # the release
    assert not env.controller.is_visible()
    env.controller.toggle()  # the next, deliberate click
    assert env.controller.is_visible()


def test_focus_loss_over_the_icon_without_the_left_button_sets_no_swallow(env):
    # right-click, Alt+Tab or the Win key with the cursor resting on the icon
    _open_then_lose_focus(env, tray=TRAY, cursor=(1810, 1050), left_down=False)
    QTest.qWait(200)
    assert not env.controller.is_visible()
    env.controller.toggle()
    assert env.controller.is_visible()


def test_open_on_a_visible_popup_keeps_it_open_and_asks_for_the_focus(env):
    from PySide6.QtGui import QWindow

    env.controller.open()
    QTest.qWait(100)
    thief = QWindow()
    thief.show()
    thief.requestActivate()
    _focus_lost(env)  # the dismissal is deferred (within the double-click interval)
    try:
        QTest.qWait(50)
        timer = env.window.findChild(QObject, "deferredDismiss")
        assert timer.property("running") is True
        before = env.window.property("keepOpenCount")
        env.controller.open()
        assert env.window.property("keepOpenCount") == before + 1
        assert timer.property("running") is False
        QTest.qWait(_double_click_interval() + 200)
        assert env.window.isVisible()
    finally:
        thief.destroy()


def test_click_elsewhere_then_on_the_icon_opens_at_once(env):
    _open_then_lose_focus(env, tray=TRAY, cursor=(100, 100))
    QTest.qWait(200)
    assert not env.controller.is_visible()
    env.controller.toggle()
    assert env.controller.is_visible()


def test_without_an_icon_position_a_short_guard_runs_from_the_focus_loss(env, clock):
    _open_then_lose_focus(env, tray=QRect(0, 0, 1, 1), cursor=(0, 0))
    QTest.qWait(150)  # the fade runs
    clock.advance(0.15)
    assert not env.controller.is_visible()
    env.controller.toggle()  # inside the guard
    assert not env.controller.is_visible()
    clock.advance(0.35)  # 0.5 s after the focus loss
    env.controller.toggle()
    assert env.controller.is_visible()


def test_the_swallow_expires(env, clock):
    _open_then_lose_focus(env, tray=TRAY, cursor=(1810, 1050))
    QTest.qWait(200)  # the fade runs: a click during it would be handled by the fade branch
    clock.advance(popup_module.SWALLOW_S + 0.1)
    env.controller.toggle()
    assert env.controller.is_visible()


def test_the_swallow_still_holds_just_before_it_expires(env, clock):
    _open_then_lose_focus(env, tray=TRAY, cursor=(1810, 1050))
    QTest.qWait(200)
    clock.advance(popup_module.SWALLOW_S - 0.1)
    env.controller.toggle()
    assert not env.controller.is_visible()  # swallowed


def test_opening_clears_an_armed_swallow(env):
    _open_then_lose_focus(env, tray=TRAY, cursor=(1810, 1050))
    env.controller.open()  # e.g. a second start while the popup fades out
    QTest.qWait(250)
    assert env.controller.is_visible()
    env.controller.toggle()  # a normal click now closes it instead of being swallowed
    QTest.qWait(250)
    assert not env.controller.is_visible()


class _FakeUser32:
    def __init__(self, swapped=False, down=(), fail=False):
        self.swapped, self.down, self.fail, self.keys = swapped, set(down), fail, []

    def GetSystemMetrics(self, index):  # noqa: N802
        if self.fail:
            raise OSError("boom")
        assert index == 23
        return 1 if self.swapped else 0

    def GetAsyncKeyState(self, key):  # noqa: N802
        self.keys.append(key)
        return 0x8000 if key in self.down else 0


def _with_user32(monkeypatch, fake):
    import types

    monkeypatch.setattr(popup_module.sys, "platform", "win32")
    monkeypatch.setattr(
        popup_module.ctypes, "windll", types.SimpleNamespace(user32=fake), raising=False
    )


def test_left_button_down_reads_the_left_key(monkeypatch):
    fake = _FakeUser32(down={0x01})
    _with_user32(monkeypatch, fake)
    assert popup_module._left_button_down() is True
    assert fake.keys == [0x01]
    _with_user32(monkeypatch, _FakeUser32(down={0x02}))
    assert popup_module._left_button_down() is False


def test_left_button_down_reads_the_right_key_when_the_buttons_are_swapped(monkeypatch):
    fake = _FakeUser32(swapped=True, down={0x02})
    _with_user32(monkeypatch, fake)
    assert popup_module._left_button_down() is True
    assert fake.keys == [0x02]
    _with_user32(monkeypatch, _FakeUser32(swapped=True, down={0x01}))
    assert popup_module._left_button_down() is False


def test_left_button_down_is_false_on_an_exception(monkeypatch):
    _with_user32(monkeypatch, _FakeUser32(fail=True))
    assert popup_module._left_button_down() is False


def test_the_header_text_is_translatable():
    source = (popup_module.QML_FILE).read_text(encoding="utf-8")
    assert 'qsTr("budbattery")' in source
    assert 'text: "budbattery"' not in source


def _by_icon(env, icon):
    found = [o for o in env.window.findChildren(QObject) if o.property("icon") == icon]
    assert len(found) == 1
    return found[0]


def _quit_button(env):
    found = [
        o
        for o in env.window.findChildren(QObject)
        if o.property("text") == "Quit budbattery" and o.property("mouseFocused") is not None
    ]
    assert len(found) == 1
    return found[0]


def _focus_rings_shown(env):
    return [
        o
        for o in env.window.findChildren(QObject)
        if o.property("activeFocus") is True
        and o.property("mouseFocused") is False
        and o.property("activeFocusOnTab") is True
    ]


def test_focus_does_not_carry_over_between_opens(env):
    from PySide6.QtCore import Qt

    env.controller.on_snapshot(fixtures()["S1"])
    env.controller.open()
    QTest.qWait(450)
    quit_button = _quit_button(env)
    for _ in range(7):  # Refresh, Settings, the bell, the subgroup headers, then Quit
        QTest.keyClick(env.window, Qt.Key.Key_Tab)
        if quit_button.property("activeFocus"):
            break
    assert quit_button.property("activeFocus") is True
    QMetaObject.invokeMethod(env.window, "dismiss", Q_ARG("QVariant", "esc"))
    QTest.qWait(250)
    quits = []
    env.controller.quitRequested.connect(lambda: quits.append(1))
    env.controller.open()
    QTest.qWait(100)
    assert quit_button.property("activeFocus") is False
    assert _focus_rings_shown(env) == []
    QTest.keyClick(env.window, Qt.Key.Key_Return)
    assert quits == []
    QTest.keyClick(env.window, Qt.Key.Key_Tab)
    assert _by_icon(env, "refresh").property("activeFocus") is True


def _fade_then(env, reason, act):
    env.controller.open()
    QTest.qWait(100)
    if reason == "focus":
        env.window.setProperty("shownAt", env.window.property("shownAt") - 10_000)
        _focus_lost(env)
    else:
        QMetaObject.invokeMethod(env.window, "dismiss", Q_ARG("QVariant", reason))
    QTest.qWait(30)
    assert env.controller.is_visible() and env.controller._closing()
    act()
    QTest.qWait(300)


def test_esc_then_toggle_during_the_fade_keeps_the_popup_open(env):
    _fade_then(env, "esc", env.controller.toggle)
    assert env.controller.is_visible()
    assert not env.controller._closing() and env.controller.ticker_active()


def test_focus_loss_then_toggle_during_the_fade_closes_the_popup(env):
    env.controller._last_hide = float("-inf")
    _fade_then(env, "focus", env.controller.toggle)
    assert not env.controller.is_visible()


def test_a_second_start_during_a_focus_loss_fade_keeps_the_popup_open(env):
    _fade_then(env, "focus", env.controller.open)
    assert env.controller.is_visible()
    assert not env.controller._closing()


def _hover_colour(env, qml_file, props):
    """The colour of a component's `hoverBackground` rectangle (colour binding, no hovering)."""
    from PySide6.QtQml import QQmlComponent

    component = QQmlComponent(
        env.engine, QUrl.fromLocalFile(str(popup_module.QML_FILE.parent / qml_file))
    )
    obj = component.createWithInitialProperties(props)
    assert obj is not None, component.errorString()
    try:
        rect = obj.findChild(QObject, "hoverBackground")
        assert rect is not None
        return rect.property("color").name().upper()
    finally:
        obj.deleteLater()


@pytest.mark.parametrize(
    ("qml_file", "props"),
    [("IconButton.qml", {"icon": "refresh"}), ("SubgroupHeader.qml", {"text": "Connected"})],
)
def test_hover_background_follows_the_mockup_in_both_themes(env, qml_file, props):
    from budbattery.ui import tokens

    previous = env.theme.mode
    try:
        env.theme.mode = "dark"
        dark = _hover_colour(env, qml_file, props)
        env.theme.mode = "light"
        light = _hover_colour(env, qml_file, props)
    finally:
        env.theme.mode = previous
    assert dark == tokens.DARK.surface_container_high.upper()
    assert dark != tokens.DARK.surface_container_low.upper()  # the dark card colour
    assert light == tokens.LIGHT.surface_container_low.upper()


def _subgroup_headers(env):
    return [
        o
        for o in env.window.findChildren(QObject)
        if o.metaObject().className().startswith("SubgroupHeader")
    ]


def _scrolling_list(env):
    import dataclasses

    first = entry(1, "Example Buds", tracked=True)
    others = [
        dataclasses.replace(
            entry(n, f"Example Device {n}", connected=False, battery=50),
            last_seen=NOW - timedelta(seconds=20),
        )
        for n in range(2, 42)
    ]  # 1 connected, 40 not connected
    env.controller.on_snapshot(snap(TrackedState.LIVE, first, [first, *others]))
    env.controller.open()
    env.window.setProperty("notConnectedExpanded", True)
    env.window.setProperty("maxHeight", 500)
    QTest.qWait(50)
    return env.window.findChild(QObject, "deviceList")


def _focus(item):
    QMetaObject.invokeMethod(item, "forceActiveFocus")
    QTest.qWait(50)
    assert item.property("activeFocus") is True


def test_focusing_a_scrolled_out_subgroup_header_scrolls_it_into_view(env):
    flick = _scrolling_list(env)
    connected = _subgroup_headers(env)[0]
    view_height = flick.property("height")
    max_y = flick.property("contentHeight") - view_height
    assert max_y > 100
    flick.setProperty("contentY", max_y)
    QTest.qWait(20)
    assert connected.property("y") - flick.property("contentY") < 0  # scrolled out above
    _focus(connected)
    top = connected.property("y") - flick.property("contentY")
    assert 0 <= top and top + connected.property("height") <= view_height + 1e-6


def test_focusing_a_subgroup_header_below_the_viewport_scrolls_down_to_it(env):
    flick = _scrolling_list(env)
    env.window.setProperty("maxHeight", 420)  # a viewport shorter than the Connected group
    QTest.qWait(50)
    not_connected = _subgroup_headers(env)[1]
    view_height = flick.property("height")
    flick.setProperty("contentY", 0.0)
    assert not_connected.property("y") + not_connected.property("height") > view_height
    _focus(not_connected)
    top = not_connected.property("y") - flick.property("contentY")
    assert 0 <= top and top + not_connected.property("height") <= view_height + 1e-6


# --- change 06: selecting a device ---


def _rows(env):
    return [r for r in _device_rows(env) if r.objectName() == "deviceRow"]


def _find(item, name):
    from PySide6.QtCore import QObject

    found = [o for o in item.findChildren(QObject) if o.objectName() == name]
    assert len(found) == 1, name
    return found[0]


def _row_named(env, name):
    for r in _rows(env):
        if r.property("row")["name"] == name:
            return r
    raise AssertionError(name)


def _as_item(obj):
    return shiboken6.wrapInstance(shiboken6.getCppPointer(obj)[0], QQuickItem)


def _scene_point(env, item, fx=0.5, fy=0.5):
    """Position in the window of a point of `item` (fractions of its size)."""
    q = _as_item(item)
    return q.mapToScene(QPointF(q.width() * fx, q.height() * fy)).toPoint()


def _click_row(env, row):
    from PySide6.QtCore import Qt

    QTest.mouseClick(
        env.window,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        _scene_point(env, row),
    )


@pytest.fixture
def requests(env):
    got = []
    env.controller.trackRequested.connect(got.append)
    yield got
    env.controller.trackRequested.disconnect(got.append)


def _open_s1(env):
    env.controller.on_snapshot(fixtures()["S1"])
    env.controller.open()
    env.controller._ticker.stop()
    QTest.qWait(450)
    # "Not connected" is collapsed while a device is connected: expand it
    env.window.setProperty("notConnectedExpanded", True)
    QTest.qWait(30)


def test_rows_show_radio_and_selected_fill_for_the_tracked_row_only(env):
    _open_s1(env)
    by_name = {r.property("row")["name"]: r for r in _rows(env)}
    assert set(by_name) == {"Example Buds", "Example Speaker", "Example Headset"}
    for name, row in by_name.items():
        tracked = name == "Example Buds"
        assert _find(row, "rowRadio").property("name") == (
            "radio_button_checked" if tracked else "radio_button_unchecked"
        )
        fill = row.property("color")
        assert (fill.alpha() > 0.5) == tracked  # only the tracked row has a fill (others: none)
    assert env.warnings[env.warnings_before :] == []


def test_heading_text(env):
    _open_s1(env)
    assert _find(env.window, "listHeading").property("text") == "Track this device"


def test_click_selects_the_row_s_device(env, requests):
    _open_s1(env)
    _click_row(env, _row_named(env, "Example Speaker"))
    assert requests == [MAC % 2]


def test_click_on_the_tracked_row_changes_nothing(env, requests):
    _open_s1(env)
    _click_row(env, _row_named(env, "Example Buds"))
    assert requests == []


@pytest.mark.parametrize("key", ["Key_Return", "Key_Enter", "Key_Space"])
def test_keys_select_the_focused_row(env, requests, key):
    from PySide6.QtCore import Qt

    _open_s1(env)
    row = _row_named(env, "Example Headset")
    QMetaObject.invokeMethod(row, "forceActiveFocus")
    assert row.property("activeFocus") is True
    QTest.keyClick(env.window, getattr(Qt.Key, key))
    assert requests == [MAC % 3]


def test_a_drag_that_scrolls_the_list_does_not_select(env, requests):
    from PySide6.QtCore import QPoint, Qt

    many = [entry(n, f"Example Device {n:02d}", connected=False, battery=50) for n in range(1, 41)]
    env.controller.on_snapshot(snap(TrackedState.NOTHING_TRACKED, None, many))
    env.controller.open()
    env.controller._ticker.stop()
    QTest.qWait(450)
    env.window.setProperty("maxHeight", 500)
    QTest.qWait(50)
    row = _rows(env)[3]
    p = _scene_point(env, row)
    QTest.mousePress(env.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p)
    for dy in range(-10, -120, -10):
        QTest.mouseMove(env.window, p + QPoint(0, dy))
        QTest.qWait(5)
    QTest.mouseRelease(
        env.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p + QPoint(0, -110)
    )
    assert requests == []


def test_a_snapshot_between_pointing_and_clicking_selects_what_is_under_the_pointer(env, requests):
    _open_s1(env)
    a = entry(1, "Example Buds", tracked=True)
    b = entry(4, "Example Aardvark")  # sorts above "Example Buds"
    env.controller.on_snapshot(snap(TrackedState.LIVE, a, [a, b]))
    QTest.qWait(30)
    _click_row(env, _row_named(env, "Example Buds"))
    _click_row(env, _row_named(env, "Example Aardvark"))
    assert requests == [MAC % 4]


def test_tab_goes_from_refresh_to_settings_to_the_bell_then_the_first_row(env):
    from PySide6.QtCore import Qt

    _open_s1(env)
    QTest.keyClick(env.window, Qt.Key.Key_Tab)  # Refresh
    assert _by_icon(env, "refresh").property("activeFocus") is True
    QTest.keyClick(env.window, Qt.Key.Key_Tab)  # Settings
    assert _settings_button(env).property("activeFocus") is True
    assert _settings_button(env).property("mouseFocused") is False
    QTest.keyClick(env.window, Qt.Key.Key_Tab)  # the card's Reminders button
    assert _bell(env).property("activeFocus") is True
    assert _bell(env).property("mouseFocused") is False
    QTest.keyClick(env.window, Qt.Key.Key_Tab)  # Connected header
    QTest.keyClick(env.window, Qt.Key.Key_Tab)  # first row
    first = _rows(env)[0]
    assert first.property("activeFocus") is True
    assert first.property("mouseFocused") is False


def test_tab_goes_from_refresh_to_settings_to_the_first_row_when_nothing_is_tracked(env):
    from PySide6.QtCore import Qt

    env.controller.on_snapshot(fixtures()["S3-connected"])
    env.controller.open()
    env.controller._ticker.stop()
    QTest.qWait(450)
    QTest.keyClick(env.window, Qt.Key.Key_Tab)  # Refresh
    QTest.keyClick(env.window, Qt.Key.Key_Tab)  # Settings
    assert _settings_button(env).property("activeFocus") is True
    QTest.keyClick(env.window, Qt.Key.Key_Tab)  # Connected header
    QTest.keyClick(env.window, Qt.Key.Key_Tab)  # first row
    assert _rows(env)[0].property("activeFocus") is True


# --- the header's Settings button (change 10, task 7.1) ---


def _settings_buttons(env):
    return [o for o in env.window.findChildren(QObject) if o.objectName() == "settingsButton"]


def _settings_button(env):
    found = _settings_buttons(env)
    assert len(found) == 1
    return found[0]


def _footer_text(env):
    found = [
        o
        for o in env.window.findChildren(QObject)
        if str(o.property("text")).startswith("Polling every")
    ]
    assert len(found) == 1
    return found[0].property("text")


@pytest.mark.parametrize(
    "state",
    ["none", "S1", "S1-low", "S2", "S3-connected", "S3-nothing", "S4", "S5", "S6", "S7", "S8"],
)
def test_the_settings_button_shows_in_every_state(env, state):
    env.controller.open()
    if state != "none":  # "none" is the state before the first scan
        env.controller.on_snapshot(fixtures()[state])
    QTest.qWait(30)
    button = _settings_button(env)
    assert _as_item(button).isVisible(), state
    assert button.property("icon") == "settings"
    assert button.property("enabled") is True  # it has no disabled state


def test_the_settings_button_sits_right_of_refresh_in_the_header(env):
    env.controller.on_snapshot(fixtures()["S1"])
    env.controller.open()
    QTest.qWait(30)
    refresh = _scene_point(env, _by_icon(env, "refresh"))
    gear = _scene_point(env, _settings_button(env))
    assert gear.x() > refresh.x()
    assert abs(gear.y() - refresh.y()) < 1


def test_activating_settings_closes_the_popup_and_emits_once(env):
    asked = []
    env.controller.settingsRequested.connect(lambda: asked.append(1))
    env.controller.on_snapshot(fixtures()["S1"])
    env.controller.open()
    QTest.qWait(100)
    QMetaObject.invokeMethod(_settings_button(env), "clicked")
    assert asked == [1]
    assert env.controller._closing()  # the popup is fading out
    QTest.qWait(250)
    assert not env.controller.is_visible()
    assert asked == [1]
    env.controller.settingsRequested.disconnect()


def test_the_settings_button_has_the_accessible_name_settings(env):
    from PySide6.QtGui import QAccessible

    env.controller.on_snapshot(fixtures()["S1"])
    env.controller.open()
    QTest.qWait(30)
    QAccessible.setActive(True)
    interface = QAccessible.queryAccessibleInterface(_settings_button(env))
    assert interface is not None
    assert interface.text(QAccessible.Text.Name) == "Settings"


def test_set_interval_changes_the_footer_without_reopening(env):
    env.controller.on_snapshot(fixtures()["S1"])
    env.controller.open()
    QTest.qWait(100)
    assert _footer_text(env) == "Polling every 30 s"
    changes = []
    env.controller.viewChanged.connect(lambda: changes.append(1))
    env.controller.set_interval_s(60)
    QTest.qWait(30)
    env.controller.viewChanged.disconnect()
    assert changes  # the existing view notification carried it
    assert env.controller.is_visible()  # not reopened
    assert _footer_text(env) == "Polling every 60 s"
    env.controller.set_interval_s(30)  # the shared env goes back to its default


def test_the_new_interval_is_shown_when_the_popup_opens_later(env):
    env.controller.set_interval_s(15)
    env.controller.open()
    QTest.qWait(100)
    assert _footer_text(env) == "Polling every 15 s"
    env.controller.set_interval_s(30)


def test_the_settings_strings_are_translatable():
    source = popup_module.QML_FILE.read_text(encoding="utf-8")
    assert 'qsTr("Settings")' in source


# --- the card's Reminders button (change 09, task 8.1) ---


def _bell(env):
    found = [o for o in env.window.findChildren(QObject) if o.objectName() == "remindersButton"]
    assert len(found) == 1
    return found[0]


def _bell_visible(env):
    found = [o for o in env.window.findChildren(QObject) if o.objectName() == "remindersButton"]
    return bool(found) and all(_as_item(o).isVisible() for o in found)


def _s8_tracked():
    s = snap(TrackedState.BLUETOOTH_OFF)
    return Snapshot(**{**s.__dict__, "tracked_macs": frozenset({MAC % 1})})


@pytest.mark.parametrize("state", ["S1", "S1-low", "S2", "S4", "S6", "S7", "S8"])
def test_the_bell_shows_in_every_card_state_with_a_tracked_device(env, state):
    env.controller.open()
    shot = _s8_tracked() if state == "S8" else fixtures()[state]
    env.controller.on_snapshot(shot)
    QTest.qWait(30)
    assert _bell_visible(env), state
    assert _bell(env).property("icon") == "notifications"
    assert _bell(env).property("enabled") is True  # it has no disabled state


@pytest.mark.parametrize("state", ["S3-connected", "S3-nothing", "S5"])
def test_the_bell_is_absent_without_a_tracked_device(env, state):
    env.controller.open()
    env.controller.on_snapshot(fixtures()[state])
    QTest.qWait(30)
    assert not _bell_visible(env), state


def test_no_bell_before_the_first_scan(env):
    env.controller.open()
    QTest.qWait(30)
    assert not _bell_visible(env)


def test_activating_the_bell_closes_the_popup_and_asks_for_the_window(env):
    asked = []
    env.controller.remindersRequested.connect(lambda: asked.append(1))
    env.controller.on_snapshot(fixtures()["S1"])
    env.controller.open()
    QTest.qWait(100)
    QMetaObject.invokeMethod(_bell(env), "clicked")
    assert asked == [1]
    assert env.controller._closing()  # the popup is fading out
    QTest.qWait(250)
    assert not env.controller.is_visible()
    env.controller.remindersRequested.disconnect()


def test_the_bell_has_the_accessible_name_of_the_device(env):
    from PySide6.QtGui import QAccessible

    env.controller.on_snapshot(fixtures()["S1"])
    env.controller.open()
    QTest.qWait(30)
    QAccessible.setActive(True)
    interface = QAccessible.queryAccessibleInterface(_bell(env))
    assert interface is not None
    assert interface.text(QAccessible.Text.Name) == "Reminders for Example Buds"


def test_a_tabbed_to_row_scrolls_into_view(env):
    from PySide6.QtCore import QObject, Qt

    many = [entry(n, f"Example Device {n:02d}", connected=False, battery=50) for n in range(1, 41)]
    env.controller.on_snapshot(snap(TrackedState.NOTHING_TRACKED, None, many))
    env.controller.open()
    env.controller._ticker.stop()
    QTest.qWait(450)
    env.window.setProperty("maxHeight", 500)
    QTest.qWait(50)
    for _ in range(1 + 1 + 1 + 30):  # Refresh, Connected header, Not connected header, rows
        QTest.keyClick(env.window, Qt.Key.Key_Tab)
    rows = [r for r in _rows(env) if r.property("activeFocus")]
    assert len(rows) == 1
    row = rows[0]
    flick = next(o for o in env.window.findChildren(QObject) if o.objectName() == "deviceList")

    top = _as_item(row).mapToItem(_as_item(flick), QPointF(0, 0)).y()
    # `top` is relative to the viewport (mapToItem accounts for contentY)
    assert top >= -0.5 and top + row.property("height") <= flick.property("height") + 0.5


def _key_press(key, text, autorep):
    return QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier, text, autorep)


def test_an_auto_repeated_key_does_not_select_again(env, requests):
    _open_s1(env)
    row = _row_named(env, "Example Headset")
    QMetaObject.invokeMethod(row, "forceActiveFocus")
    assert row.property("activeFocus") is True
    event = _key_press(Qt.Key.Key_Space, " ", True)
    QCoreApplication.sendEvent(env.window, event)
    assert requests == []
    assert event.isAccepted()  # does not propagate either
    QTest.keyClick(env.window, Qt.Key.Key_Space)
    assert requests == [MAC % 3]


def test_a_key_press_after_a_mouse_click_shows_the_focus_ring_on_a_row(env, requests):
    _open_s1(env)
    row = _row_named(env, "Example Speaker")
    _click_row(env, row)
    assert row.property("mouseFocused") is True
    QTest.keyClick(env.window, Qt.Key.Key_Shift)
    assert row.property("mouseFocused") is False


def test_a_key_press_after_a_mouse_press_shows_the_focus_ring_on_refresh(env):
    _open_s1(env)
    refresh = _by_icon(env, "refresh")
    QTest.mousePress(
        env.window,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        _scene_point(env, refresh),
    )
    QTest.mouseRelease(
        env.window,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        _scene_point(env, refresh),
    )
    assert refresh.property("mouseFocused") is True
    QTest.keyClick(env.window, Qt.Key.Key_Shift)
    assert refresh.property("mouseFocused") is False


def test_esc_still_closes_the_popup_with_a_row_focused(env):
    _open_s1(env)
    row = _row_named(env, "Example Headset")
    QMetaObject.invokeMethod(row, "forceActiveFocus")
    assert row.property("activeFocus") is True
    QTest.keyClick(env.window, Qt.Key.Key_Escape)
    QTest.qWait(300)
    assert not env.window.isVisible()


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_the_tracked_row_text_is_legible_on_its_fill(env, mode):
    from budbattery.ui import tokens

    previous = env.theme.mode
    try:
        _open_s1(env)
        env.theme.mode = mode
        QTest.qWait(30)
        expected = (tokens.LIGHT if mode == "light" else tokens.DARK).on_primary_container
        by_name = {r.property("row")["name"]: r for r in _rows(env)}
        tracked = _find(by_name["Example Buds"], "rowName").property("color")
        other = _find(by_name["Example Speaker"], "rowName").property("color")
        assert tracked.name().upper() == expected.upper()
        assert other.name().upper() != expected.upper()
    finally:
        env.theme.mode = previous
