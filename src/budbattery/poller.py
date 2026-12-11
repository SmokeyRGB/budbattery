"""Polling off the UI thread (change 04, ADR 0021, design D3).

A `QTimer` in the UI thread starts one daemon thread per poll. The thread calls
`DeviceService.poll()` and emits the snapshot through a signal, which Qt delivers queued to
slots of objects that live in the UI thread. A daemon thread cannot block process exit when a
`cfgmgr32` call hangs.

A device-change request polls at once or right after the running poll, plus one follow-up poll
(change 04b, ADR 0022).

Selecting a device runs `DeviceService.track()` on its own short thread, because that call writes
the config file under the service lock (change 06, design D3).

Both kinds of thread emit through a private signal; the UI thread passes a snapshot on only when
it is not older (by `Snapshot.seq`) than the last one passed on, so a poll that finished before a
selection cannot overwrite it.
"""

from __future__ import annotations

import logging
import threading
from time import monotonic

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from budbattery.service import DeviceService

log = logging.getLogger(__name__)

HANG_WARNING_S = 120.0
FOLLOW_UP_MS = 5_000  # follow-up poll after a device change (owner, 2026-12-10; ADR 0022)


class Poller(QObject):
    snapshot = Signal(object)
    failed = Signal()
    done = Signal()
    _result = Signal(object)

    def __init__(
        self,
        service: DeviceService,
        interval_ms: int = 30_000,
        follow_up_ms: int = FOLLOW_UP_MS,
    ) -> None:
        super().__init__()
        self._service = service
        self._stopped = threading.Event()
        self._busy = False  # touched only in the UI thread
        self._pending = False  # touched only in the UI thread
        self._busy_since = 0.0
        self._warned = False
        self._thread: threading.Thread | None = None
        self._track_threads: list[threading.Thread] = []  # touched only in the UI thread
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._tick)
        self._follow_up = QTimer(self)
        self._follow_up.setSingleShot(True)
        self._follow_up.setInterval(follow_up_ms)
        self._follow_up.timeout.connect(self._on_follow_up)
        self.done.connect(self._on_done)
        self._result.connect(self._deliver)
        self._last_seq = -1  # touched only in the UI thread

    def start(self) -> None:
        """Poll at once, then every interval."""
        self._timer.start()
        QTimer.singleShot(0, self._tick)

    def stop(self) -> None:
        """No new polls; a running poll emits nothing any more."""
        self._stopped.set()
        self._timer.stop()
        self._follow_up.stop()
        self._pending = False

    def wait(self, timeout_s: float) -> bool:
        """Join the running poll and track threads; False when one is still running after
        `timeout_s` (in total)."""
        deadline = monotonic() + timeout_s
        threads = [t for t in (self._thread, *self._track_threads) if t is not None]
        for thread in threads:
            thread.join(max(0.0, deadline - monotonic()))
        return not any(t.is_alive() for t in threads)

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
        self._start_poll("timer")

    @Slot()
    def request_poll(self) -> None:
        """A device changed: poll now (or right after the running poll) and once more after the
        follow-up delay."""
        if self._stopped.is_set():
            return
        self._follow_up.start()
        self._start_or_queue("device change")

    @Slot()
    def poll_now(self) -> None:
        """Refresh button: poll now or right after the running poll; no follow-up."""
        self._start_or_queue("refresh")

    @Slot(str)
    def track(self, mac: str) -> None:
        """Track `mac` on a worker thread and emit the resulting snapshot (change 06)."""
        if self._stopped.is_set():
            return
        self._track_threads = [t for t in self._track_threads if t.is_alive()]
        # Each request waits for the one before it: the last selection is applied and emitted last.
        previous = self._track_threads[-1] if self._track_threads else None
        thread = threading.Thread(
            target=self._track_work, args=(mac, previous), name="track", daemon=True
        )
        self._track_threads.append(thread)
        thread.start()

    def _track_work(self, mac: str, previous: threading.Thread | None) -> None:
        if previous is not None:
            previous.join()
        try:
            snapshot = self._service.track(mac)
        except Exception:
            log.exception("tracking %s failed", mac)
            return
        if not self._stopped.is_set():
            self._result.emit(snapshot)

    @Slot(object)
    def _deliver(self, snapshot) -> None:
        """Runs in the UI thread: pass on only snapshots newer than the last one passed on, so a
        poll that finished before a selection cannot overwrite it (change 06, review finding)."""
        if snapshot.seq < self._last_seq:
            log.debug("dropping an older snapshot (%d < %d)", snapshot.seq, self._last_seq)
            return
        self._last_seq = snapshot.seq
        if not self._stopped.is_set():
            self.snapshot.emit(snapshot)

    @Slot()
    def _on_follow_up(self) -> None:
        self._start_or_queue("follow-up")

    def _start_or_queue(self, reason: str) -> None:
        if self._stopped.is_set():
            return
        if self._busy:
            self._pending = True
            log.debug("poll queued (%s)", reason)
        else:
            self._start_poll(reason)

    def _start_poll(self, reason: str) -> None:
        self._busy = True
        self._busy_since = monotonic()
        self._warned = False
        log.debug("poll started (%s)", reason)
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
                self._result.emit(snapshot)
        finally:
            if not self._stopped.is_set():
                self.done.emit()

    @Slot()
    def _on_done(self) -> None:
        self._busy = False
        if self._pending and not self._stopped.is_set():
            self._pending = False
            self._start_poll("queued")
