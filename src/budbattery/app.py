"""The app process: single instance, logging, Qt, wiring and shutdown (changes 04 and 05, ADR 0021).

`run()` takes the backend and the config store, so the entry point, the fake runner and the
tests all use the same wiring. Device-change events trigger polls (change 04b).
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QWindow
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication

from budbattery import logs
from budbattery.autostart import Autostart, WinRegistry, current_command
from budbattery.backend.base import Backend, DeviceEvents
from budbattery.backend.cfgmgr import CfgmgrBackend
from budbattery.backend.device_events import CfgmgrDeviceEvents
from budbattery.config import Config, ConfigStore, default_config_path
from budbattery.instance import SingleInstance
from budbattery.poller import Poller
from budbattery.reminders import Action
from budbattery.service import DeviceService
from budbattery.ui.app_icon import app_icon
from budbattery.ui.popup import PopupController, register_popup
from budbattery.ui.reminder_actions import ReminderActions, toast_text
from budbattery.ui.reminder_dialog import ReminderDialogController
from budbattery.ui.reminders_window import RemindersWindowController
from budbattery.ui.settings_window import SettingsWindowController
from budbattery.ui.taskbar_theme import TaskbarThemeWatcher
from budbattery.ui.theme import (
    Theme,
    assets_dir,
    pin_controls_style,
    register_fonts,
    register_theme,
)
from budbattery.ui.tones import TonePlayer
from budbattery.ui.tray import TrayController

log = logging.getLogger(__name__)

POLL_WAIT_S = 5.0


class _EventBridge(QObject):
    """Carries a device-change report from a Windows thread to the UI thread (queued)."""

    changed = Signal()


def default_lock_dir() -> Path:
    r"""``%LOCALAPPDATA%\budbattery`` (the folder above the logs folder)."""
    return logs.default_log_path().parent.parent


def run(
    backend: Backend,
    store: ConfigStore,
    *,
    poll_interval_ms: int | None = None,
    lock_dir: Path | None = None,
    log_path: Path | None = None,
    debug: bool = False,
    clock: Callable[[], datetime] | None = None,
    on_ready: Callable[[DeviceService], None] | None = None,
    events: DeviceEvents | None = None,
    autostart: Autostart | None = None,
) -> int:
    """Run the app until it quits; returns the exit code.

    `events=None` means timer-only polling, as in change 04. `poll_interval_ms=None` uses the
    interval from the settings (change 10); a number overrides it (fake runner, tests).
    `autostart=None` uses the real registry; tests pass one over a fake registry.
    """
    app = QApplication.instance() or QApplication(sys.argv)
    instance = SingleInstance(lock_dir or default_lock_dir())
    if not instance.acquire():
        instance.notify_running()
        if sys.stderr is not None:
            print(
                QCoreApplication.translate("App", "budbattery is already running."),
                file=sys.stderr,
            )
        return 0

    logs.setup_logging(log_path or logs.default_log_path(), debug)
    log.info("starting")
    if not store.path.exists():
        store.save(Config())  # first start: give the owner a file to edit (design D10)
    app.setQuitOnLastWindowClosed(False)
    try:
        app.setWindowIcon(app_icon())  # taskbar and Alt+Tab icon of every window (design D14)
    except OSError as exc:  # cosmetic: a broken icon file must not stop the app
        log.warning("App icon could not be drawn, using the default window icon: %s", exc)
    service = DeviceService(backend, store, **({"clock": clock} if clock else {}))
    settings = service.settings
    # `poll_interval_ms` is for tests and tools/fake_tray.py only: the Settings window still shows
    # (and a choice there replaces it with) the configured 15, 30 or 60 s
    interval_ms = (
        poll_interval_ms if poll_interval_ms is not None else settings.poll_interval_s * 1000
    )
    pin_controls_style()  # before any QML loads (change 11, design D13)
    theme = Theme(register_fonts())
    theme.mode = settings.appearance  # before the popup's QML loads: no flash of the wrong theme
    register_theme(theme)
    watcher = TaskbarThemeWatcher()
    watcher.start()
    popup = PopupController(
        interval_s=max(1, round(interval_ms / 1000)),
        tray_geometry=lambda: tray.geometry(),
        **({"clock": clock} if clock else {}),
    )
    register_popup(popup)
    tray = TrayController(
        app,
        app.quit,
        watcher=watcher,
        on_open=popup.toggle,
        on_menu_open=popup.open,
        on_settings=popup.settings,  # closes the popup, then settingsRequested opens the window
        on_double_click=popup.double_click,
    )
    poller = Poller(service, interval_ms, **({"now": clock} if clock else {}))
    bridge = _EventBridge()
    bridge.changed.connect(poller.request_poll)
    poller.snapshot.connect(tray.on_snapshot)
    poller.failed.connect(tray.on_poll_failed)
    poller.snapshot.connect(popup.on_snapshot)
    poller.failed.connect(popup.on_poll_failed)
    popup.refreshRequested.connect(poller.poll_now)
    popup.quitRequested.connect(app.quit)
    popup.trackRequested.connect(poller.track)
    instance.activated.connect(popup.open)  # the instance already logs the activation
    engine: QQmlApplicationEngine | None = QQmlApplicationEngine()
    # Reminder handlers (change 08, design D10). The dialog's window is created on its first use
    # in the popup's engine; the tones folder of custom tones sits next to the config file.
    player = TonePlayer(assets_dir() / "tones", store.path.parent / "tones")
    dialog = ReminderDialogController(engine)
    actions = ReminderActions(
        {
            Action.TONE: player.play_for,
            Action.DIALOG: dialog.show,
            Action.TOAST: lambda reminder, name: tray.show_message(*toast_text(reminder, name)),
        }
    )
    poller.reminderFired.connect(actions.on_reminder)
    poller.snapshot.connect(dialog.on_snapshot)
    dialog.remindAgainRequested.connect(poller.remind_again)
    dialog.remindAfterRequested.connect(poller.remind_again_after)
    # The Reminders window (change 09, design D8): opened from the bell on the tracked card.
    reminders = RemindersWindowController(engine, player, store.path.parent / "tones")
    poller.snapshot.connect(reminders.on_snapshot)
    reminders.editRequested.connect(poller.edit_rules)
    poller.editRefused.connect(reminders.on_edit_refused)
    popup.remindersRequested.connect(reminders.open)
    # The Settings window (change 10, design D3 and D11): choices apply at once, then are saved.
    settings_window = SettingsWindowController(
        engine, autostart or Autostart(WinRegistry(), current_command), settings
    )

    def on_poll_interval_chosen(seconds: int) -> None:
        poller.set_interval(seconds * 1000)
        popup.set_interval_s(seconds)
        poller.save_settings(settings_window.settings)

    def on_appearance_chosen(appearance: str) -> None:
        theme.mode = appearance
        poller.save_settings(settings_window.settings)

    settings_window.pollIntervalChosen.connect(on_poll_interval_chosen)
    settings_window.appearanceChosen.connect(on_appearance_chosen)
    popup.settingsRequested.connect(settings_window.open)

    def log_qml_warnings(warnings: list) -> None:
        for warning in warnings:
            log.warning("QML: %s", warning.toString())

    engine.warnings.connect(log_qml_warnings)
    # One event-loop turn after the tray icon is shown, so the icon is not delayed by QML.
    assets_url = QUrl.fromLocalFile(str(assets_dir()))
    # The popup is the context object, so the timer dies with it; `e=engine` binds the engine now.
    QTimer.singleShot(0, popup, lambda e=engine: popup.load(e, assets_url))
    if on_ready is not None:
        on_ready(service)

    done = False

    def shutdown() -> None:
        nonlocal done
        if done:
            return
        done = True
        dialog.close()  # no answer: the same as "Got it"
        reminders.close()  # before the player stops: no preview outlives the window
        settings_window.close()
        player.stop()
        popup.close()
        poller.stop()
        if events is not None:
            events.stop()
        finished = poller.wait(POLL_WAIT_S)
        if not finished:
            log.warning(
                "a poll or device selection is still running after %.0f s; saving without waiting "
                "and keeping the single-instance lock until exit",
                POLL_WAIT_S,
            )
        service.close()
        watcher.stop()
        tray.hide()
        if finished:
            instance.release()
        log.info("stopped")

    def save_on_session_end(*_args: object) -> None:
        log.info("session end announced; saving the tracked device's record")
        service.close()

    # A tray-only app has no top-level window, so Windows would not send it the session-end
    # messages (checked in change 04, ADR 0021). One hidden window that is never shown gets them.
    session_anchor = QWindow()
    session_anchor.create()

    app.aboutToQuit.connect(shutdown)
    app.commitDataRequest.connect(save_on_session_end)
    poller.start()
    if events is not None:
        events.start(bridge.changed.emit)
    code = app.exec()
    shutdown()  # a no-op after aboutToQuit; covers an exec() that returned without it
    app.aboutToQuit.disconnect(shutdown)
    app.commitDataRequest.disconnect(save_on_session_end)
    session_anchor.destroy()
    popup.stop()
    # QML objects go with the engine. The Theme and the PopupController stay referenced by the
    # singleton factories until the next register_* call.
    engine = None
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="budbattery")
    parser.add_argument("--debug", action="store_true", help="log at DEBUG level")
    args = parser.parse_args(argv)
    return run(
        CfgmgrBackend(),
        ConfigStore(default_config_path()),
        debug=args.debug,
        events=CfgmgrDeviceEvents(),
    )
