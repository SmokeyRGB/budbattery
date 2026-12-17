"""Polling off the UI thread (change 04, ADR 0021, design D3).

A `QTimer` in the UI thread starts one daemon thread per poll. The thread calls
`DeviceService.poll()` and emits the snapshot through a signal, which Qt delivers queued to
slots of objects that live in the UI thread. A daemon thread cannot block process exit when a
`cfgmgr32` call hangs.

A device-change request polls at once or right after the running poll, plus follow-up polls on a
schedule counted from the last request; the schedule also runs once after `start()` (change 04b,
ADR 0022; change 06b, ADR 0024).

Selecting a device runs `DeviceService.track()` on its own short thread, because that call writes
the config file under the service lock (change 06, design D3).

Both kinds of thread emit through a private signal; the UI thread passes a snapshot on only when
it is not older (by `Snapshot.seq`) than the last one passed on, so a poll that finished before a
selection cannot overwrite it. A snapshot that carries a reminder is also passed on through
`reminderFired`, after the snapshot itself when that is newer, and also when it is dropped, so no
reminder is lost to the check (change 08, D1).

"Remind again" requests run on the same chain of short threads as `track` (change 08, D7); a timed
one asks for one plain poll when it is due (D12).
"""

from __future__ import annotations

import logging
import math
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from itertools import pairwise
from time import monotonic

from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot

from budbattery.config import Settings
from budbattery.service import DeviceService

log = logging.getLogger(__name__)

HANG_WARNING_S = 120.0
# follow-up polls after a device change and after the first poll at start (owner, 2026-12-11;
# 22 s added 2026-12-13: the link often comes up after the immediate poll, so the settle time
# can start at the 5 s poll; 5 + 15 + 2 = 22; ADR 0024)
FOLLOW_UPS_MS = (5_000, 17_000, 22_000)
# Windows timers can fire a few ms early; the due poll must not see `now < due`
DUE_MARGIN_MS = 50


def due_delay_ms(due: datetime, now: datetime) -> int:
    """Milliseconds until the poll for a timed follow-up due at `due`: rounded up, plus a margin."""
    return max(0, math.ceil((due - now).total_seconds() * 1000)) + DUE_MARGIN_MS


class Poller(QObject):
    snapshot = Signal(object)
    failed = Signal()
    done = Signal()
    reminderFired = Signal(object)  # the snapshot of the poll that fired a reminder (design D1)
    editRefused = Signal()  # a rule edit conflicted with the saved rules (change 09, review)
    _result = Signal(object)
    _due_set = Signal(object)

    def __init__(
        self,
        service: DeviceService,
        interval_ms: int = 30_000,
        follow_ups_ms: tuple[int, ...] = FOLLOW_UPS_MS,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if follow_ups_ms and (
            follow_ups_ms[0] <= 0 or any(b <= a for a, b in pairwise(follow_ups_ms))
        ):
            raise ValueError("follow_ups_ms must be positive and strictly ascending")
        super().__init__()
        self._service = service
        self._now = now  # the service's clock is private; the default is the same UTC clock
        self._stopped = threading.Event()
        self._busy = False  # touched only in the UI thread
        self._pending = False  # touched only in the UI thread
        self._busy_since = 0.0
        self._warned = False
        self._thread: threading.Thread | None = None
        self._serial_threads: list[threading.Thread] = []  # touched only in the UI thread
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._tick)
        self._follow_ups_ms = follow_ups_ms  # offsets from the last report, ascending
        self._follow_up_index = 0  # touched only in the UI thread
        self._follow_up = QTimer(self)
        self._follow_up.setSingleShot(True)
        self._follow_up.setTimerType(Qt.TimerType.PreciseTimer)  # a coarse timer may fire 5% early
        self._schedule_after_first_poll = False  # touched only in the UI thread
        self._follow_up.timeout.connect(self._on_follow_up)
        self.done.connect(self._on_done)
        self._result.connect(self._deliver)
        self._due_set.connect(self._on_due_set)
        self._last_seq = -1  # touched only in the UI thread

    def start(self) -> None:
        """Poll at once, then every interval; the follow-up schedule runs once, counted from the
        end of the first poll (ADR 0024)."""
        self._timer.start()
        self._schedule_after_first_poll = True
        QTimer.singleShot(0, self._tick)

    def stop(self) -> None:
        """No new polls; a running poll emits nothing any more."""
        self._stopped.set()
        self._timer.stop()
        self._follow_up.stop()
        self._schedule_after_first_poll = False
        self._pending = False

    def wait(self, timeout_s: float) -> bool:
        """Join the running poll and track threads; False when one is still running after
        `timeout_s` (in total)."""
        deadline = monotonic() + timeout_s
        threads = [t for t in (self._thread, *self._serial_threads) if t is not None]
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
        """A device changed: poll now (or right after the running poll) and again at each offset
        of the follow-up schedule, counted from now."""
        if self._stopped.is_set():
            return
        # a report restarts the schedule itself; the end of the first poll must not restart it
        self._schedule_after_first_poll = False
        self._restart_follow_ups()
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
        self._run_serial("track", lambda: self._track_work(mac))

    def _track_work(self, mac: str) -> None:
        try:
            snapshot = self._service.track(mac)
        except Exception:
            log.exception("tracking %s failed", mac)
            return
        if not self._stopped.is_set():
            self._result.emit(snapshot)

    @Slot(object, int)
    def remind_again(self, reminder, level: int) -> None:
        """Save the follow-up "Remind again at `level`%" on the worker chain (change 08, D7)."""
        if self._stopped.is_set():
            return
        self._run_serial("remind-again", lambda: self._remind_again_work(reminder, level))

    def _remind_again_work(self, reminder, level: int) -> None:
        try:
            self._service.remind_again(reminder, level)
        except ValueError as exc:
            log.warning("remind again at %s%% refused: %s", level, exc)
        except Exception:
            log.exception("remind again at %s%% failed", level)

    @Slot(object, int)
    def remind_again_after(self, reminder, minutes: int) -> None:
        """Set the timed follow-up "Remind again after `minutes`" on the worker chain; a poll
        is requested when it is due (change 08, D7 and D12)."""
        if self._stopped.is_set():
            return
        self._run_serial("remind-after", lambda: self._remind_after_work(reminder, minutes))

    def _remind_after_work(self, reminder, minutes: int) -> None:
        try:
            due = self._service.remind_again_after(reminder, minutes)
        except ValueError as exc:
            log.warning("remind again after %s min refused: %s", minutes, exc)
            return
        except Exception:
            log.exception("remind again after %s min failed", minutes)
            return
        if due is not None and not self._stopped.is_set():
            self._due_set.emit(due)

    @Slot(str, object)
    def edit_rules(self, mac: str, edit) -> None:
        """Apply one rule edit on the worker chain and deliver its snapshot (change 09, D2)."""
        if self._stopped.is_set():
            return
        self._run_serial("edit-rules", lambda: self._edit_rules_work(mac, edit))

    def _edit_rules_work(self, mac: str, edit) -> None:
        try:
            snapshot = self._service.edit_rules(mac, edit)
        except ValueError as exc:
            log.warning("rule edit refused: %s", exc)
            if not self._stopped.is_set():
                self.editRefused.emit()
            return
        except Exception:
            log.exception("rule edit failed")
            return
        if snapshot is not None and not self._stopped.is_set():
            self._result.emit(snapshot)

    def set_interval(self, ms: int) -> None:
        """Change the poll interval (UI thread). A running timer restarts its countdown, so the
        next tick comes one new interval from now; no poll starts, and the follow-up schedule
        is untouched (change 10, D3)."""
        if self._timer.isActive():
            self._timer.start(ms)
        else:
            self._timer.setInterval(ms)

    @Slot(object)
    def save_settings(self, settings: Settings) -> None:
        """Save the app-wide settings on the worker chain (change 10, D2)."""
        if self._stopped.is_set():
            return
        self._run_serial("save-settings", lambda: self._save_settings_work(settings))

    def _save_settings_work(self, settings: Settings) -> None:
        try:
            self._service.set_settings(settings)
        except Exception:
            log.exception("saving the settings failed")

    @Slot(object)
    def _on_due_set(self, due: datetime) -> None:
        """Runs in the UI thread: poll when the timed follow-up is due."""
        if self._stopped.is_set():
            return
        QTimer.singleShot(due_delay_ms(due, self._now()), self._on_due)

    @Slot()
    def _on_due(self) -> None:
        """One plain poll: no follow-up schedule, unlike a device change."""
        if not self._stopped.is_set():
            self._start_or_queue("timed follow-up due")

    def _run_serial(self, name: str, work: Callable[[], None]) -> None:
        """Run `work` on its own short daemon thread, after the one started before it."""
        self._serial_threads = [t for t in self._serial_threads if t.is_alive()]
        # Each request waits for the one before it: requests are applied in call order.
        previous = self._serial_threads[-1] if self._serial_threads else None

        def run() -> None:
            if previous is not None:
                previous.join()
            work()

        thread = threading.Thread(target=run, name=name, daemon=True)
        self._serial_threads.append(thread)
        thread.start()

    @Slot(object)
    def _deliver(self, snapshot) -> None:
        """Runs in the UI thread. The snapshot is passed on first, only when newer than the last
        one passed on, so a poll that finished before a selection cannot overwrite it (change 06,
        review finding). Its reminder follows, so the toast and the dialog see the snapshot of
        the poll that fired it. A dropped snapshot's reminder is still passed on: it must not be
        lost to the order check (change 08, D1; review finding, 2026-12-15). Nothing after
        `stop()`."""
        if self._stopped.is_set():
            return
        if snapshot.seq < self._last_seq:
            log.debug("dropping an older snapshot (%d < %d)", snapshot.seq, self._last_seq)
        else:
            self._last_seq = snapshot.seq
            self.snapshot.emit(snapshot)
        if snapshot.reminder is not None and not self._stopped.is_set():
            self.reminderFired.emit(snapshot)

    def _restart_follow_ups(self) -> None:
        """Start the schedule over from its first offset."""
        if self._stopped.is_set() or not self._follow_ups_ms:
            return
        self._follow_up_index = 0
        self._follow_up.start(self._follow_ups_ms[0])

    @Slot()
    def _on_follow_up(self) -> None:
        self._start_or_queue("follow-up")
        offsets, i = self._follow_ups_ms, self._follow_up_index
        if i + 1 < len(offsets) and not self._stopped.is_set():
            self._follow_up_index = i + 1
            self._follow_up.start(offsets[i + 1] - offsets[i])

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
        if self._schedule_after_first_poll:
            self._schedule_after_first_poll = False
            self._restart_follow_ups()
        if self._pending and not self._stopped.is_set():
            self._pending = False
            self._start_poll("queued")
