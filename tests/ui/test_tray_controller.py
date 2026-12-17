"""TrayController, TaskbarThemeWatcher, icon sizes and the Quit style (change 04)."""

import logging
import sys
from datetime import UTC, datetime

import pytest
from PySide6.QtWidgets import QSystemTrayIcon

from budbattery.backend.base import Reading, Scan
from budbattery.backend.fake import FakeBackend
from budbattery.config import Config, ConfigStore
from budbattery.service import DeviceService
from budbattery.ui import taskbar_theme, tokens, tray
from budbattery.ui.taskbar_theme import TaskbarThemeWatcher, WinRegistration
from budbattery.ui.tray import TrayController, TrayLook, icon_sizes
from budbattery.ui.tray_icon import SIZES, TrayVariant

LEVEL_84 = TrayLook(TrayVariant.LEVEL, 84, "Example Buds — 84%")


class FakeRegistration:
    def __init__(self, fail=False, events=None):
        self.fail = fail
        self.calls = events if events is not None else []
        self.callback = None

    def start(self, on_signal):
        if self.fail:
            raise OSError("refused")
        self.calls.append("start")
        self.callback = on_signal

    def rearm(self):
        self.calls.append("rearm")

    def stop(self):
        self.calls.append("stop")


class World:
    """Mutable inputs for a controller: taskbar theme, screen ratio, and recorded outputs."""

    def __init__(self):
        self.light = False
        self.ratio = 1.0
        self.events = []
        self.icons = []  # (variant, level, light, sizes) per painted icon
        self.set_icon_calls = 0
        self.tooltip_calls = []


@pytest.fixture
def world(qapp, monkeypatch):
    w = World()
    real = tray.make_tray_qicon

    def recording(variant, level, light, *, sizes=SIZES):
        w.icons.append((variant, level, light, sizes))
        return real(variant, level, light, sizes=sizes)

    monkeypatch.setattr(tray, "make_tray_qicon", recording)
    real_set_icon = QSystemTrayIcon.setIcon
    real_set_tooltip = QSystemTrayIcon.setToolTip

    def set_icon(self, icon):
        w.set_icon_calls += 1
        real_set_icon(self, icon)

    def set_tooltip(self, text):
        w.tooltip_calls.append(text)
        real_set_tooltip(self, text)

    monkeypatch.setattr(QSystemTrayIcon, "setIcon", set_icon)
    monkeypatch.setattr(QSystemTrayIcon, "setToolTip", set_tooltip)
    return w


@pytest.fixture
def make(qapp, world):
    created = []

    def factory(registration=None, quit_callback=lambda: None, presence=None, **kwargs):
        watcher = TaskbarThemeWatcher(registration or FakeRegistration(), lambda: world.light)
        watcher.start()
        controller = TrayController(
            qapp,
            quit_callback,
            watcher=watcher,
            theme_reader=lambda: world.light,
            ratio_reader=lambda: world.ratio,
            presence_reader=presence,
            **kwargs,
        )
        created.append((controller, watcher))
        return controller, watcher

    yield factory
    for controller, watcher in created:
        watcher.stop()
        controller.hide()


def live_snapshot(tmp_path, battery=84):
    t0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    mac = "02:00:00:00:00:01"
    store = ConfigStore(tmp_path / "config.json")
    store.save(Config(tracked=(mac,)))
    scan = Scan((Reading(mac, "Example Buds", battery, True, t0),), False, t0)
    return DeviceService(FakeBackend([scan]), store).poll()


# -- change only ---------------------------------------------------------------------------------


def test_unchanged_poll_sets_the_icon_once(make, world):
    controller, _ = make()
    world.set_icon_calls = 0
    controller.apply(LEVEL_84)
    controller.apply(LEVEL_84)
    assert world.set_icon_calls == 1


def test_a_level_change_sets_the_icon_again(make, world):
    controller, _ = make()
    controller.apply(LEVEL_84)
    world.set_icon_calls = 0
    controller.apply(TrayLook(TrayVariant.LEVEL, 83, "Example Buds — 83%"))
    assert world.set_icon_calls == 1


def test_tooltip_only_change_does_not_repaint(make, world):
    controller, _ = make()
    controller.apply(LEVEL_84)
    world.set_icon_calls = 0
    world.tooltip_calls.clear()
    controller.apply(TrayLook(TrayVariant.LEVEL, 84, "Example Buds — 84% · can't update"))
    assert world.set_icon_calls == 0
    assert world.tooltip_calls == ["Example Buds — 84% · can't update"]


def test_same_tooltip_is_not_set_again(make, world):
    controller, _ = make()
    controller.apply(LEVEL_84)
    world.tooltip_calls.clear()
    controller.apply(LEVEL_84)
    assert world.tooltip_calls == []


def test_starts_with_the_looking_for_devices_look(make, world):
    make()
    assert world.icons[0][:2] == (TrayVariant.NO_DEVICE, None)
    assert world.tooltip_calls[0] == "budbattery — looking for devices"


def test_left_click_toggles_the_popup_once(make):
    opened = []
    controller, _ = make(on_open=lambda: opened.append(1))
    controller._tray.activated.emit(QSystemTrayIcon.ActivationReason.Trigger)
    assert opened == [1]


def test_double_click_alone_calls_only_the_double_click_handler(make):
    opened, doubled = [], []
    controller, _ = make(
        on_open=lambda: opened.append(1), on_double_click=lambda: doubled.append(1)
    )
    controller._tray.activated.emit(QSystemTrayIcon.ActivationReason.DoubleClick)
    assert opened == []
    assert doubled == [1]


def test_a_real_double_click_opens_once_and_keeps_open_once(make):
    # Windows sends Trigger and then DoubleClick for one double click.
    opened, doubled = [], []
    controller, _ = make(
        on_open=lambda: opened.append(1), on_double_click=lambda: doubled.append(1)
    )
    controller._tray.activated.emit(QSystemTrayIcon.ActivationReason.Trigger)
    controller._tray.activated.emit(QSystemTrayIcon.ActivationReason.DoubleClick)
    assert opened == [1]
    assert doubled == [1]


def test_double_click_without_a_handler_does_nothing(make):
    controller, _ = make()
    controller._tray.activated.emit(QSystemTrayIcon.ActivationReason.DoubleClick)


def test_context_and_middle_click_do_not_toggle(make):
    opened = []
    controller, _ = make(on_open=lambda: opened.append(1))
    controller._tray.activated.emit(QSystemTrayIcon.ActivationReason.Context)
    controller._tray.activated.emit(QSystemTrayIcon.ActivationReason.MiddleClick)
    assert opened == []


def test_clicks_without_a_handler_do_nothing(make, world):
    controller, _ = make()
    controller.apply(LEVEL_84)
    world.set_icon_calls = 0
    controller._tray.activated.emit(QSystemTrayIcon.ActivationReason.Trigger)
    assert world.set_icon_calls == 0


def test_on_snapshot_applies_the_look(make, world):
    controller, _ = make()
    controller.on_snapshot(None)
    assert world.set_icon_calls == 1  # unchanged from the start look


# -- taskbar theme -------------------------------------------------------------------------------


def test_taskbar_switched_to_light_repaints_after_rearm(make, world):
    events = []
    reg = FakeRegistration(events=events)
    controller, _ = make(reg)
    controller.apply(LEVEL_84)
    assert world.icons[-1][2] is False
    world.light = True
    events.clear()
    reg.callback()
    assert events == ["rearm"]
    assert world.icons[-1][2] is True and world.icons[-1][:2] == (TrayVariant.LEVEL, 84)


def test_rearm_happens_before_the_read(world):
    order = []
    reg = FakeRegistration(events=order)

    def reader():
        order.append("read")
        return world.light

    watcher = TaskbarThemeWatcher(reg, reader)
    order.clear()
    watcher.start()
    reg.callback()
    assert order[-2:] == ["rearm", "read"]


def test_other_setting_changing_does_not_repaint(make, world):
    reg = FakeRegistration()
    controller, _ = make(reg)
    controller.apply(LEVEL_84)
    painted = len(world.icons)
    reg.callback()  # the key changed, but SystemUsesLightTheme did not
    assert len(world.icons) == painted


def test_notification_unavailable_warns_once_and_the_next_snapshot_repaints(make, world, caplog):
    caplog.set_level(logging.WARNING)
    reg = FakeRegistration(fail=True)
    controller, watcher = make(reg)
    assert watcher.active is False
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    controller.apply(LEVEL_84)
    world.light = True
    controller.on_snapshot(None)
    assert world.icons[-1][2] is True


def _presence(values):
    queue = list(values)
    return lambda: queue.pop(0)


def test_icon_is_set_again_when_the_tray_reappears_after_a_theme_switch(make, world):
    reg = FakeRegistration()
    controller, _ = make(reg, presence=_presence([False, False, True]))
    controller.apply(LEVEL_84)
    world.light = True
    reg.callback()
    icons_before = len(world.icons)
    tips_before = len(world.tooltip_calls)
    assert controller._reshow_timer.isActive()
    controller._reshow_tick()
    controller._reshow_tick()
    assert len(world.icons) == icons_before
    controller._reshow_tick()
    assert len(world.icons) == icons_before + 1
    assert world.icons[-1][:3] == (TrayVariant.LEVEL, 84, True)
    assert world.tooltip_calls[tips_before:] == ["Example Buds — 84%"]
    assert not controller._reshow_timer.isActive()


def test_icon_is_set_again_at_the_limit_when_no_rebuild_is_seen(make, world, monkeypatch):
    monkeypatch.setattr(tray, "RESHOW_LIMIT_MS", 3 * tray.RESHOW_CHECK_MS)
    reg = FakeRegistration()
    controller, _ = make(reg, presence=lambda: True)
    controller.apply(LEVEL_84)
    world.light = True
    reg.callback()
    icons_before = len(world.icons)
    controller._reshow_tick()
    controller._reshow_tick()
    assert len(world.icons) == icons_before
    assert controller._reshow_timer.isActive()
    controller._reshow_tick()
    assert len(world.icons) == icons_before + 1
    assert world.icons[-1][2] is True
    assert not controller._reshow_timer.isActive()


def test_a_second_theme_change_restarts_the_check(make, world):
    reg = FakeRegistration()
    controller, _ = make(reg, presence=_presence([False, True, False, True]))
    controller.apply(LEVEL_84)
    world.light = True
    reg.callback()
    controller._reshow_tick()  # seen missing
    world.light = False
    reg.callback()  # sets the icon at once and restarts the check
    assert controller._reshow_ticks == 0
    assert controller._reshow_timer.isActive()
    icons_after_switch = len(world.icons)
    controller._reshow_tick()  # present, but "seen missing" was cleared
    assert len(world.icons) == icons_after_switch
    controller._reshow_tick()  # missing
    controller._reshow_tick()  # present again
    assert len(world.icons) == icons_after_switch + 1
    assert world.icons[-1][2] is False


def test_hide_stops_the_check(make, world):
    reg = FakeRegistration()
    controller, _ = make(reg)
    controller.apply(LEVEL_84)
    world.light = True
    reg.callback()
    assert controller._reshow_timer.isActive()
    controller.hide()
    assert not controller._reshow_timer.isActive()


def test_no_check_without_a_theme_change(make):
    controller, _ = make()
    controller.apply(LEVEL_84)
    controller.on_snapshot(None)
    assert not controller._reshow_timer.isActive()


def test_presence_default_reads_the_tray_geometry(make):
    controller, _ = make()
    present = controller._presence_reader()
    assert isinstance(present, bool)
    assert present is False  # offscreen platform: empty geometry


def test_inactive_watcher_stop_releases_nothing(world):
    reg = FakeRegistration(fail=True)
    watcher = TaskbarThemeWatcher(reg, lambda: False)
    watcher.start()
    watcher.stop()
    assert reg.calls == []


def test_stop_releases_the_registration(make):
    reg = FakeRegistration()
    _, watcher = make(reg)
    watcher.stop()
    assert reg.calls[-1] == "stop"


def test_default_watcher_is_built_without_touching_windows(qapp):
    watcher = TaskbarThemeWatcher(reader=lambda: False)  # real registration, not started
    assert watcher.active is False


# -- sizes ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("ratio", "expected"),
    [
        (1.0, (16, 20, 24, 32)),
        (1.25, (16, 20, 24, 32)),
        (1.5, (16, 20, 24, 32)),
        (1.75, (16, 20, 24, 28, 32)),
        (2.0, (16, 20, 24, 32)),
        (2.5, (16, 20, 24, 32, 40)),
        (0.5, (16, 20, 24, 32)),
    ],
)
def test_icon_sizes(ratio, expected):
    assert icon_sizes(ratio) == expected


def test_175_percent_scaling_paints_28_px(make, world):
    world.ratio = 1.75
    make()
    assert world.icons[-1][3] == (16, 20, 24, 28, 32)


def test_scaling_changed_while_running_rebuilds_with_40_px(make, world, qapp):
    controller, _ = make()
    world.ratio = 2.5
    qapp.primaryScreen().logicalDotsPerInchChanged.emit(240.0)
    assert world.icons[-1][3] == (16, 20, 24, 32, 40)
    sizes = {(s.width(), s.height()) for s in controller._tray.icon().availableSizes()}
    assert (40, 40) in sizes


def test_primary_screen_change_rebuilds_the_icon(make, world, qapp):
    make()
    world.ratio = 2.5
    qapp.primaryScreenChanged.emit(qapp.primaryScreen())
    assert world.icons[-1][3] == (16, 20, 24, 32, 40)


def test_unchanged_sizes_do_not_repaint(make, world, qapp):
    make()
    painted = len(world.icons)
    qapp.primaryScreen().logicalDotsPerInchChanged.emit(96.0)
    assert len(world.icons) == painted


# -- menu ----------------------------------------------------------------------------------------


def test_menu_has_open_settings_and_quit_and_triggering_them_calls_back(make):
    calls = []
    controller, _ = make(
        quit_callback=lambda: calls.append("quit"),
        on_menu_open=lambda: calls.append("open"),
        on_settings=lambda: calls.append("settings"),
    )
    actions = controller.menu.actions()
    assert [a.text() for a in actions] == ["Open budbattery", "Settings", "", "Quit"]
    actions[0].trigger()
    actions[1].trigger()
    actions[3].trigger()
    assert calls == ["open", "settings", "quit"]


def test_menu_settings_without_a_callback_does_nothing(make):
    controller, _ = make()
    controller.menu.settings_action.trigger()  # no callback given: must not raise


def test_menu_follows_a_taskbar_theme_change(make, world):
    reg = FakeRegistration()
    controller, _ = make(reg)  # world.light is False at the start
    assert tokens.DARK.on_surface in controller.menu.styleSheet()
    world.light = True
    reg.callback()
    assert tokens.LIGHT.on_surface in controller.menu.styleSheet()
    assert tokens.DARK.on_surface not in controller.menu.styleSheet()
    world.light = False
    reg.callback()
    assert tokens.DARK.on_surface in controller.menu.styleSheet()


# -- unexpected poll failure ---------------------------------------------------------------------


def test_poll_failure_marks_the_tooltip_without_repainting(make, world, tmp_path):
    controller, _ = make()
    snap = live_snapshot(tmp_path)
    controller.on_snapshot(snap)
    painted = len(world.icons)
    controller.on_poll_failed()
    assert world.tooltip_calls[-1] == "Example Buds — 84% · can't update"
    assert len(world.icons) == painted
    controller.on_snapshot(snap)
    assert world.tooltip_calls[-1] == "Example Buds — 84%"


def test_poll_failure_before_any_snapshot(make, world):
    controller, _ = make()
    controller.on_poll_failed()
    assert world.tooltip_calls[-1] == "budbattery — can't read Bluetooth devices"


# -- one theme memory ----------------------------------------------------------------------------


def test_watcher_emits_the_read_value_on_every_signal(world):
    reg = FakeRegistration()
    watcher = TaskbarThemeWatcher(reg, lambda: world.light)
    watcher.start()
    seen = []
    watcher.notified.connect(seen.append)
    reg.callback()
    reg.callback()
    world.light = True
    reg.callback()
    assert seen == [False, False, True]


def test_per_poll_reread_change_starts_the_reshow_check(make, world, tmp_path):
    controller, watcher = make(FakeRegistration(fail=True))
    assert watcher.active is False
    controller.apply(LEVEL_84)
    world.light = True
    controller.on_snapshot(live_snapshot(tmp_path))
    assert world.icons[-1][2] is True
    assert controller._reshow_timer.isActive()


def test_signal_after_a_reread_caught_the_change_is_not_dropped(make, world, tmp_path):
    reg = FakeRegistration()
    controller, _ = make(reg)
    snap = live_snapshot(tmp_path)
    world.light = True
    controller.on_snapshot(snap)  # the re-read catches it, no watcher signal
    assert world.icons[-1][2] is True
    world.light = False
    reg.callback()
    assert world.icons[-1][2] is False


@pytest.mark.skipif(sys.platform != "win32", reason="needs the Windows registry")
def test_notifier_setup_failure_makes_the_watcher_unavailable(monkeypatch, caplog, qapp):
    def broken(*_args, **_kwargs):
        raise TypeError("no handle")

    monkeypatch.setattr(taskbar_theme, "QWinEventNotifier", broken)
    caplog.set_level(logging.WARNING)
    registration = WinRegistration()
    watcher = TaskbarThemeWatcher(registration, lambda: False)
    watcher.start()
    assert watcher.active is False
    assert len([r for r in caplog.records if r.levelno == logging.WARNING]) == 1
    assert registration._key is None and registration._event is None


# -- toast (change 08, design D4) -----------------------------------------------------------------


def test_show_message_uses_the_trays_current_icon(make, monkeypatch):
    controller, _ = make()
    controller.apply(LEVEL_84)
    calls = []
    monkeypatch.setattr(QSystemTrayIcon, "showMessage", lambda self, *args: calls.append(args))
    controller.show_message("Example Buds — 14%", "Your 15% reminder")
    title, body, icon, ms = calls[0]
    assert (title, body) == ("Example Buds — 14%", "Your 15% reminder")
    assert icon.cacheKey() == controller._tray.icon().cacheKey()
    assert not icon.isNull()
    assert ms == tray.TOAST_MS
