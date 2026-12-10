"""Polling off the UI thread (change 04, ADR 0021, design D3).

A `QTimer` in the UI thread starts one daemon thread per poll. The thread calls
`DeviceService.poll()` and emits the snapshot through a signal, which Qt delivers queued to
slots of objects that live in the UI thread. A daemon thread cannot block process exit when a
`cfgmgr32` call hangs.
"""

from __future__ import annotations

import logging
import threading
from time import monotonic

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from budbattery.service import DeviceService

log = logging.getLogger(__name__)

HANG_WARNING_S = 120.0


class Poller(QObject):
    snapshot = Signal(object)
    failed = Signal()
    done = Signal()

    def __init__(self, service: DeviceService, interval_ms: int = 30_000) -> None:
        super().__init__()
        self._service = service
        self._stopped = threading.Event()
        self._busy = False  # touched only in the UI thread
        self._busy_since = 0.0
        self._warned = False
        self._thread: threading.Thread | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._tick)
        self.done.connect(self._on_done)

    def start(self) -> None:
        """Poll at once, then every interval."""
        self._timer.start()
        QTimer.singleShot(0, self._tick)

    def stop(self) -> None:
        """No new polls; a running poll emits nothing any more."""
        self._stopped.set()
        self._timer.stop()

    def wait(self, timeout_s: float) -> bool:
        """Join the running poll thread; False when it is still running after `timeout_s`."""
        thread = self._thread
        if thread is None:
            return True
        thread.join(timeout_s)
        return not thread.is_alive()

    @Slot()
    def _tick(self) -> None:
        if self._stopped.is_set():
            return
        if self._busy:
            running = monotonic() - self._busy_since
            log.debug("skipping a poll tick: the previous poll is still running (%.0f s)", running)
            if running > HANG_WARNING_S and not self._warned:
                self._warned = True
                log.warning("a poll has been running for %.0f s; it may be stuck", running)
            return
        self._busy = True
        self._busy_since = monotonic()
        self._warned = False
        self._thread = threading.Thread(target=self._work, name="poll", daemon=True)
        self._thread.start()

    def _work(self) -> None:
        try:
            snapshot = self._service.poll()
        except Exception:
            log.exception("poll failed unexpectedly")
            if not self._stopped.is_set():
                self.failed.emit()
        else:
            if not self._stopped.is_set():
                self.snapshot.emit(snapshot)
        finally:
            if not self._stopped.is_set():
                self.done.emit()

    @Slot()
    def _on_done(self) -> None:
        self._busy = False
