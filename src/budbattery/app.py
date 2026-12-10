"""The app process: single instance, logging, Qt, wiring and shutdown (change 04, ADR 0021).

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

from PySide6.QtCore import QCoreApplication, QObject, Signal
from PySide6.QtGui import QWindow
from PySide6.QtWidgets import QApplication

from budbattery import logs
from budbattery.backend.base import Backend, DeviceEvents
from budbattery.backend.cfgmgr import CfgmgrBackend
from budbattery.backend.device_events import CfgmgrDeviceEvents
from budbattery.config import Config, ConfigStore, default_config_path
from budbattery.instance import SingleInstance
from budbattery.poller import Poller
from budbattery.service import DeviceService
from budbattery.ui.taskbar_theme import TaskbarThemeWatcher
from budbattery.ui.theme import register_fonts
from budbattery.ui.tray import TrayController

log = logging.getLogger(__name__)

POLL_INTERVAL_MS = 30_000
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
    poll_interval_ms: int = POLL_INTERVAL_MS,
    lock_dir: Path | None = None,
    log_path: Path | None = None,
    debug: bool = False,
    clock: Callable[[], datetime] | None = None,
    on_ready: Callable[[DeviceService], None] | None = None,
    events: DeviceEvents | None = None,
) -> int:
    """Run the app until it quits; returns the exit code.

    `events=None` means timer-only polling, as in change 04.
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
    register_fonts()
    service = DeviceService(backend, store, **({"clock": clock} if clock else {}))
    watcher = TaskbarThemeWatcher()
    watcher.start()
    tray = TrayController(app, app.quit, watcher=watcher)
    poller = Poller(service, poll_interval_ms)
    bridge = _EventBridge()
    bridge.changed.connect(poller.request_poll)
    poller.snapshot.connect(tray.on_snapshot)
    poller.failed.connect(tray.on_poll_failed)
    if on_ready is not None:
        on_ready(service)

    done = False

    def shutdown() -> None:
        nonlocal done
        if done:
            return
        done = True
        poller.stop()
        if events is not None:
            events.stop()
        finished = poller.wait(POLL_WAIT_S)
        if not finished:
            log.warning(
                "a poll is still running after %.0f s; saving without waiting and keeping "
                "the single-instance lock until exit",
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
