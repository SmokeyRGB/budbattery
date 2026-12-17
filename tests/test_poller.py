"""Poller: timer, one thread per poll, queued delivery (change 04, spec app-runtime)."""

import logging
import threading
import time
from datetime import UTC, datetime, timedelta

import pytest
from PySide6.QtCore import QCoreApplication, QObject, Qt, Slot

from budbattery import poller as poller_module
from budbattery.config import Settings
from budbattery.poller import Poller


class Snap(str):
    """A fake snapshot: compares like its text, carries a `seq` like the real Snapshot."""

    def __new__(cls, text, seq, reminder=None):
        obj = super().__new__(cls, text)
        obj.seq = seq
        obj.reminder = reminder
        return obj


class FakeService:
    def __init__(self, block=False, error=None):
        self.release = threading.Event()
        self.entered = threading.Event()
        self.block = block
        self.error = error
        self.calls = 0
        self.seq = 0

    def poll(self):
        self.calls += 1
        self.entered.set()
        if self.block and not self.release.wait(10):
            raise AssertionError("poll was never released")
        if self.error is not None:
            err, self.error = self.error, None
            raise err
        self.seq += 1
        return Snap(f"snapshot-{self.calls}", self.seq)


class Receiver(QObject):
    def __init__(self):
        super().__init__()
        self.snapshots = []
        self.reminders = []
        self.threads = []
        self.failures = 0

    @Slot(object)
    def on_reminder(self, snap):
        self.reminders.append(snap)

    @Slot(object)
    def on_snapshot(self, snap):
        self.snapshots.append(snap)
        self.threads.append(threading.get_ident())

    @Slot()
    def on_failed(self):
        self.failures += 1


def pump(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        QCoreApplication.processEvents()
        if condition():
            return True
        time.sleep(0.005)
    return condition()


@pytest.fixture
def make(qapp):
    made = []

    def factory(service, interval_ms=20, follow_ups_ms=(60_000,), **kwargs):
        p = Poller(service, interval_ms, follow_ups_ms, **kwargs)
        r = Receiver()
        p.snapshot.connect(r.on_snapshot)
        p.reminderFired.connect(r.on_reminder)
        p.failed.connect(r.on_failed)
        made.append(p)
        return p, r

    yield factory
    for p in made:
        p.stop()
        p.wait(2)


def test_first_poll_runs_at_once_and_repeats(make):
    p, r = make(FakeService(), interval_ms=30)
    p.start()
    assert pump(lambda: len(r.snapshots) >= 3)
    assert r.snapshots[0] == "snapshot-1"


def test_slow_scan_skips_ticks_then_polls_again(make):
    svc = FakeService(block=True)
    p, r = make(svc, interval_ms=10)
    p.start()
    assert pump(svc.entered.is_set)
    pump(lambda: False, timeout=0.3)  # many ticks while blocked
    assert svc.calls == 1
    svc.block = False
    svc.release.set()
    assert pump(lambda: svc.calls >= 2 and len(r.snapshots) >= 2)


def test_skipped_ticks_are_logged_at_debug(make, caplog):
    caplog.set_level(logging.DEBUG, logger="budbattery.poller")
    svc = FakeService(block=True)
    p, _ = make(svc, interval_ms=10)
    p.start()
    assert pump(svc.entered.is_set)
    pump(lambda: False, timeout=0.2)
    svc.block = False
    svc.release.set()
    assert any("skipping a poll tick" in r.getMessage() for r in caplog.records)


def test_hang_warning_once_per_running_poll(make, caplog, monkeypatch):
    caplog.set_level(logging.DEBUG, logger="budbattery.poller")
    clock = [1000.0]
    monkeypatch.setattr(poller_module, "monotonic", lambda: clock[0])
    svc = FakeService(block=True)
    p, _ = make(svc, interval_ms=10)
    p.start()
    assert pump(svc.entered.is_set)
    pump(lambda: False, timeout=0.1)
    clock[0] += poller_module.HANG_WARNING_S + 1
    pump(lambda: False, timeout=0.2)
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    svc.block = False
    svc.release.set()


def test_snapshot_slot_runs_in_the_main_thread(make):
    p, r = make(FakeService(), interval_ms=1000)
    p.start()
    assert pump(lambda: r.snapshots)
    assert r.threads == [threading.get_ident()]


def test_unexpected_exception_is_logged_failed_is_emitted_and_next_tick_polls(make, caplog):
    svc = FakeService(error=RuntimeError("programming error"))
    p, r = make(svc, interval_ms=20)
    p.start()
    assert pump(lambda: r.failures == 1 and r.snapshots)
    assert any(
        rec.exc_info and "programming error" in str(rec.exc_info[1]) for rec in caplog.records
    )


def test_poll_finishing_after_stop_emits_nothing(make):
    svc = FakeService(block=True)
    p, r = make(svc, interval_ms=1000)
    p.start()
    assert pump(svc.entered.is_set)
    p.stop()
    svc.release.set()
    assert p.wait(5) is True
    pump(lambda: False, timeout=0.2)
    assert r.snapshots == [] and r.failures == 0


def test_wait_returns_false_while_the_poll_is_blocked(make):
    svc = FakeService(block=True)
    p, _ = make(svc, interval_ms=1000)
    p.start()
    assert pump(svc.entered.is_set)
    assert p.wait(0.2) is False
    svc.release.set()
    assert p.wait(5) is True


def test_wait_without_a_poll_returns_true(make):
    p, _ = make(FakeService())
    assert p.wait(0.1) is True


def test_no_poll_starts_after_stop(make):
    svc = FakeService()
    p, _ = make(svc, interval_ms=10)
    p.stop()
    p.start()
    pump(lambda: False, timeout=0.2)
    assert svc.calls == 0


# --- triggered polls (change 04b, ADR 0022) ---


def settle(seconds=0.15):
    pump(lambda: False, timeout=seconds)


def test_request_poll_when_idle_polls_exactly_once(make):
    svc = FakeService()
    p, _ = make(svc, interval_ms=60_000)
    p.request_poll()
    assert pump(lambda: svc.calls >= 1)
    settle()
    assert svc.calls == 1


def test_request_poll_while_busy_queues_exactly_one_more_poll(make):
    svc = FakeService(block=True)
    p, _ = make(svc, interval_ms=60_000)
    try:
        p.request_poll()
        assert pump(svc.entered.is_set)
        p.request_poll()
        settle()
        assert svc.calls == 1
    finally:
        svc.release.set()
    assert pump(lambda: svc.calls >= 2)
    settle()
    assert svc.calls == 2


def test_burst_of_requests_collapses_to_queued_plus_follow_up(make):
    svc = FakeService(block=True)
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=(60_000,))
    try:
        p.request_poll()
        assert pump(svc.entered.is_set)
        for _ in range(4):
            p.request_poll()
    finally:
        svc.release.set()
    assert pump(lambda: svc.calls >= 2)
    settle()
    assert svc.calls == 2  # the follow-up is far away
    p._on_follow_up()
    assert pump(lambda: svc.calls >= 3)
    settle()
    assert svc.calls == 3


def test_follow_up_polls_once_after_the_delay(make):
    svc = FakeService()
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=(50,))
    p.request_poll()
    assert pump(lambda: svc.calls >= 2)
    settle(0.2)
    assert svc.calls == 2


def test_a_second_request_pushes_the_follow_up_back(make):
    svc = FakeService()
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=(1_000,))
    p.request_poll()
    pump(lambda: False, timeout=0.3)
    p.request_poll()
    assert p._follow_up.remainingTime() > 800  # restarted, not 700 left


def test_stop_drops_the_follow_up_and_the_queued_poll(make):
    svc = FakeService(block=True)
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=(50,))
    try:
        p.request_poll()
        assert pump(svc.entered.is_set)
        p.request_poll()  # queued, and the follow-up is armed
        p.stop()
    finally:
        svc.release.set()
    assert p.wait(5) is True
    settle(0.15)  # 3x the follow-up delay
    assert svc.calls == 1


def test_timer_tick_while_busy_is_skipped_and_leaves_pending_alone(make):
    svc = FakeService(block=True)
    p, _ = make(svc, interval_ms=60_000)
    try:
        p.request_poll()
        assert pump(svc.entered.is_set)
        p._tick()
        assert p._pending is False
    finally:
        svc.release.set()
    assert p.wait(5) is True
    settle()
    assert svc.calls == 1
    assert p._pending is False


# --- refresh (change 05, design D6) ---


def test_poll_now_when_idle_polls_at_once_without_a_follow_up(make):
    svc = FakeService()
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=(50,))
    p.poll_now()
    assert pump(lambda: svc.calls >= 1)
    assert not p._follow_up.isActive()
    settle(0.2)  # 4x the follow-up delay
    assert svc.calls == 1


def test_poll_now_while_busy_queues_exactly_one_more_poll(make, caplog):
    caplog.set_level(logging.DEBUG, logger="budbattery.poller")
    svc = FakeService(block=True)
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=(50,))
    try:
        p.poll_now()
        assert pump(svc.entered.is_set)
        p.poll_now()
        p.poll_now()
        settle()
        assert svc.calls == 1
        assert not p._follow_up.isActive()
    finally:
        svc.release.set()
    assert pump(lambda: svc.calls >= 2)
    settle(0.2)
    assert svc.calls == 2
    assert any("poll queued (refresh)" in r.getMessage() for r in caplog.records)


def test_poll_now_after_stop_does_nothing(make):
    svc = FakeService()
    p, _ = make(svc, interval_ms=60_000)
    p.stop()
    p.poll_now()
    settle()
    assert svc.calls == 0


class TrackService(FakeService):
    def __init__(self):
        super().__init__()
        self.track_release = threading.Event()
        self.track_entered = threading.Event()
        self.track_block = False
        self.track_threads = []

    def track(self, mac):
        self.track_threads.append(threading.get_ident())
        self.track_entered.set()
        if self.track_block and not self.track_release.wait(10):
            raise AssertionError("track was never released")
        if mac == "bad":
            raise ValueError("invalid MAC")
        self.seq += 1
        return Snap(f"tracked-{mac}", self.seq)


def test_track_runs_off_the_caller_thread_and_emits(make):
    svc = TrackService()
    svc.track_block = True
    p, r = make(svc)
    mac = "02:00:00:00:00:01"
    p.track(mac)  # returns while track() is still blocked
    assert svc.track_entered.wait(2)
    assert r.snapshots == []
    svc.track_release.set()
    assert pump(lambda: r.snapshots == [f"tracked-{mac}"])
    assert svc.track_threads[0] != threading.get_ident()
    assert r.threads == [threading.get_ident()]


def test_track_invalid_mac_logs_and_emits_nothing(make, caplog):
    p, r = make(TrackService())
    p.track("bad")
    assert pump(lambda: "tracking bad failed" in caplog.text)
    assert r.snapshots == [] and r.failures == 0


def test_two_quick_tracks_apply_and_emit_in_call_order(make):
    svc = TrackService()
    svc.track_block = True
    p, r = make(svc)
    p.track("A")
    p.track("B")  # must wait for A
    assert svc.track_entered.wait(2)
    pump(lambda: False, timeout=0.1)
    assert len(svc.track_threads) == 1
    svc.track_release.set()
    assert pump(lambda: r.snapshots == ["tracked-A", "tracked-B"])


def test_an_older_snapshot_arriving_late_is_dropped(make):
    p, r = make(FakeService())
    p._result.emit(Snap("new", 5))
    p._result.emit(Snap("old", 4))
    assert pump(lambda: r.snapshots == ["new"])
    pump(lambda: False, timeout=0.1)
    assert r.snapshots == ["new"]
    p._result.emit(Snap("newer", 6))
    assert pump(lambda: r.snapshots == ["new", "newer"])


def test_track_after_stop_does_nothing(make):
    svc = TrackService()
    p, r = make(svc)
    p.stop()
    p.track("A")
    pump(lambda: False, timeout=0.2)
    assert svc.track_threads == [] and r.snapshots == []


def test_wait_joins_a_running_track_thread(make):
    svc = TrackService()
    svc.track_block = True
    p, r = make(svc)
    p.track("A")
    assert svc.track_entered.wait(2)
    p.stop()
    assert p.wait(0.1) is False
    svc.track_release.set()
    assert p.wait(2) is True
    pump(lambda: False, timeout=0.1)
    assert r.snapshots == []  # stopped before it finished: nothing is emitted


# --- follow-up schedule (change 06b, ADR 0024) ---

SCHEDULE = (50, 120)  # short offsets in ms, in the shape of the real (5_000, 17_000, 22_000)


class TimedService(FakeService):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.times = []

    def poll(self):
        self.times.append(time.perf_counter())  # monotonic ticks in ~15.6 ms on Windows
        return super().poll()


def test_the_schedule_runs_in_order_once(make):
    svc = TimedService()
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=SCHEDULE)
    # Time the follow-up timer in the UI thread with `perf_counter`. On Windows `monotonic` ticks
    # in ~15.6 ms steps, so a 70 ms gap could measure as 62 ms (flaky: 2 of 8 runs on main).
    fired = []
    p._follow_up.timeout.connect(lambda: fired.append(time.perf_counter()))
    start = time.perf_counter()
    p.request_poll()
    assert pump(lambda: svc.calls >= 3)
    settle(0.3)
    assert svc.calls == 3
    assert len(fired) == 2
    assert fired[0] - start >= 0.045
    # The next step starts when the previous one fires, so their gap is at least the offset
    # difference (70 ms).
    assert fired[1] - fired[0] >= 0.065


def test_a_report_during_the_schedule_restarts_it_from_the_first_offset(make):
    svc = FakeService()
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=SCHEDULE)
    p.request_poll()
    assert pump(lambda: svc.calls >= 2)  # the first follow-up
    p.request_poll()  # the 120 ms step of the first run is dropped
    assert pump(lambda: svc.calls >= 5)
    settle(0.4)
    assert svc.calls == 5  # immediate, follow-up, immediate, then one run of the schedule


def test_follow_ups_during_a_running_poll_are_queued_not_overlapped(make):
    svc = FakeService(block=True)
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=SCHEDULE)
    try:
        p.request_poll()
        assert pump(svc.entered.is_set)
        settle(0.3)  # both steps fall into the running poll
        assert svc.calls == 1
    finally:
        svc.block = False
        svc.release.set()
    assert pump(lambda: svc.calls >= 2)
    settle(0.3)
    assert svc.calls == 2  # the two steps collapsed into one queued poll


def test_stop_with_a_pending_step_ends_the_schedule(make):
    svc = FakeService()
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=SCHEDULE)
    p.request_poll()
    assert pump(lambda: svc.calls >= 1)
    p.stop()
    assert p.wait(5) is True
    settle(0.3)
    assert svc.calls == 1


def test_start_runs_the_schedule_once_after_the_first_poll(make):
    svc = FakeService()
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=SCHEDULE)
    p.start()
    assert pump(lambda: svc.calls >= 3)
    settle(0.3)
    assert svc.calls == 3


def test_a_report_soon_after_start_restarts_the_schedule(make):
    svc = FakeService()
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=SCHEDULE)
    p.start()
    assert pump(lambda: svc.calls >= 1)
    p.request_poll()
    assert pump(lambda: svc.calls >= 4)
    settle(0.4)
    assert svc.calls == 4  # start poll, report poll, one run of the schedule


def test_the_schedule_counts_from_the_end_of_the_first_poll_not_from_start(make):
    svc = TimedService(block=True)
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=(200, 400))
    p.start()
    assert pump(svc.entered.is_set)
    pump(lambda: False, timeout=0.3)  # longer than the first offset: it must not have started yet
    assert not p._follow_up.isActive()
    svc.block = False
    ended = time.perf_counter()
    svc.release.set()
    assert pump(lambda: svc.calls >= 2)
    assert svc.times[1] - ended >= 0.18  # offset[0] after the first poll ended, not at once
    assert pump(lambda: svc.calls >= 3)
    settle(0.5)
    assert svc.calls == 3


def test_a_report_before_the_first_poll_ends_is_not_restarted_by_its_end(make):
    svc = TimedService(block=True)
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=(400, 600))
    p.start()
    assert pump(svc.entered.is_set)
    requested = time.perf_counter()
    p.request_poll()  # queued behind the first poll; the schedule counts from here
    assert p._schedule_after_first_poll is False
    pump(lambda: False, timeout=0.3)
    svc.block = False
    svc.release.set()  # the first poll ends 0.3 s after the report
    assert pump(lambda: svc.calls >= 4)
    settle(0.5)
    assert svc.calls == 4  # first, queued, and exactly one run of the two-step schedule
    # first follow-up 0.4 s after the report; a restart at the end of the first poll would make
    # it 0.7 s
    assert svc.times[2] - requested < 0.6


def test_the_follow_up_timer_is_precise(make):
    p, _ = make(FakeService())
    assert p._follow_up.timerType() == Qt.TimerType.PreciseTimer


@pytest.mark.parametrize("schedule", [(17_000, 5_000), (5_000, 5_000), (0, 5_000), (-1,)])
def test_a_bad_follow_up_schedule_is_rejected(qapp, schedule):
    with pytest.raises(ValueError, match="strictly ascending"):
        Poller(FakeService(), 20, schedule)


def test_an_empty_follow_up_schedule_is_allowed(qapp):
    Poller(FakeService(), 20, ())


def test_the_default_schedule_has_a_third_follow_up_after_the_settle_time():
    assert poller_module.FOLLOW_UPS_MS == (5_000, 17_000, 22_000)


def test_the_last_follow_up_is_after_the_settle_time_counted_from_the_first():
    # the link can come up at the first follow-up; the settle time then ends before the last one
    # (ADR 0024)
    from budbattery.backend.cfgmgr import SETTLE_S

    first, last = poller_module.FOLLOW_UPS_MS[0], poller_module.FOLLOW_UPS_MS[-1]
    assert last - first >= SETTLE_S * 1000 + 1000


# --- reminders and "Remind again" (change 08, design D1, D7, D12) ---


def test_a_reminder_is_emitted_once_even_when_its_snapshot_is_older(make):
    p, r = make(FakeService())
    p._result.emit(Snap("newer", 5))  # e.g. a selection that finished first
    p._result.emit(Snap("older", 4, reminder="r"))
    assert pump(lambda: len(r.reminders) == 1)
    pump(lambda: False, timeout=0.1)
    assert r.reminders == ["older"]
    assert r.snapshots == ["newer"]  # the older snapshot itself is still dropped


def test_a_snapshot_without_a_reminder_emits_no_reminder(make):
    p, r = make(FakeService())
    p._result.emit(Snap("plain", 1))
    assert pump(lambda: r.snapshots == ["plain"])
    assert r.reminders == []


def test_a_current_snapshot_with_a_reminder_emits_both(make):
    p, r = make(FakeService())
    p._result.emit(Snap("fired", 1, reminder="r"))
    assert pump(lambda: r.snapshots == ["fired"])
    assert r.reminders == ["fired"]


def test_the_snapshot_is_emitted_before_its_reminder(make):
    p, _ = make(FakeService())
    order = []
    p.snapshot.connect(lambda s: order.append(("snapshot", str(s))))
    p.reminderFired.connect(lambda s: order.append(("reminder", str(s))))
    p._result.emit(Snap("fired", 1, reminder="r"))
    assert pump(lambda: len(order) == 2)
    assert order == [("snapshot", "fired"), ("reminder", "fired")]


def test_an_older_snapshot_with_a_reminder_emits_only_the_reminder(make):
    p, r = make(FakeService())
    p._result.emit(Snap("newer", 5))
    assert pump(lambda: r.snapshots == ["newer"])
    p._result.emit(Snap("older", 4, reminder="r"))
    assert pump(lambda: r.reminders == ["older"])
    pump(lambda: False, timeout=0.1)
    assert r.snapshots == ["newer"]


def test_nothing_is_emitted_after_stop_including_reminders(make):
    p, r = make(FakeService())
    p.stop()
    p._result.emit(Snap("late", 1, reminder="r"))
    pump(lambda: False, timeout=0.2)
    assert r.snapshots == [] and r.reminders == []


class RemindService(TrackService):
    def __init__(self, due=None):
        super().__init__()
        self.log = []
        self.again_entered = threading.Event()
        self.again_release = threading.Event()
        self.again_block = False
        self.again_error = None
        self.due = due

    def track(self, mac):
        snap = super().track(mac)
        self.log.append(("track", mac))
        return snap

    def _again(self, entry):
        self.again_entered.set()
        if self.again_block and not self.again_release.wait(10):
            raise AssertionError("remind_again was never released")
        self.log.append(entry)
        if self.again_error is not None:
            raise self.again_error

    def remind_again(self, reminder, level):
        self._again(("again", reminder, level))
        return True

    def remind_again_after(self, reminder, minutes):
        self._again(("after", reminder, minutes))
        return self.due


def test_track_then_remind_again_run_in_call_order(make):
    svc = RemindService()
    svc.track_block = True
    p, r = make(svc)
    p.track("A")
    p.remind_again("rem", 5)
    assert svc.track_entered.wait(2)
    pump(lambda: False, timeout=0.15)
    assert not svc.again_entered.is_set()  # waits for the track before it
    svc.track_release.set()
    assert pump(svc.again_entered.is_set)
    assert pump(lambda: len(svc.log) == 2)
    assert svc.log == [("track", "A"), ("again", "rem", 5)]
    assert pump(lambda: r.snapshots == ["tracked-A"])  # remind_again emits no snapshot


def test_wait_joins_a_pending_remind_again(make):
    svc = RemindService()
    svc.again_block = True
    p, _ = make(svc)
    p.remind_again("rem", 5)
    assert svc.again_entered.wait(2)
    p.stop()
    assert p.wait(0.1) is False
    svc.again_release.set()
    assert p.wait(2) is True
    assert svc.log == [("again", "rem", 5)]


def test_remind_again_slot_returns_at_once_while_the_save_blocks(make):
    svc = RemindService()
    svc.again_block = True
    p, _ = make(svc)
    started = time.monotonic()
    p.remind_again("rem", 5)
    p.remind_again_after("rem", 10)
    assert time.monotonic() - started < 1.0
    assert svc.again_entered.wait(2)
    svc.again_release.set()
    assert pump(lambda: len(svc.log) == 2)


@pytest.mark.parametrize("error", [ValueError("N out of range"), RuntimeError("disk full")])
def test_remind_again_error_is_logged_and_the_poller_keeps_working(make, caplog, error):
    svc = RemindService()
    svc.again_error = error
    p, r = make(svc)
    p.remind_again("rem", 5)
    p.remind_again_after("rem", 10)
    assert pump(lambda: len(svc.log) == 2)
    assert pump(lambda: len([x for x in caplog.records if x.levelno >= logging.WARNING]) == 2)
    kinds = {x.levelno for x in caplog.records if x.levelno >= logging.WARNING}
    assert kinds == ({logging.WARNING} if isinstance(error, ValueError) else {logging.ERROR})
    p.poll_now()
    assert pump(lambda: len(r.snapshots) == 1)
    assert r.failures == 0


def test_remind_again_after_stop_does_nothing(make):
    svc = RemindService()
    p, _ = make(svc)
    p.stop()
    p.remind_again("rem", 5)
    p.remind_again_after("rem", 5)
    pump(lambda: False, timeout=0.2)
    assert svc.log == []


def test_a_timed_follow_up_polls_at_its_due_time(make):
    due = datetime.now(UTC) + timedelta(milliseconds=80)
    svc = RemindService(due=due)
    p, _ = make(svc, interval_ms=60_000)
    p.remind_again_after("rem", 1)
    assert pump(lambda: svc.again_entered.is_set())
    pump(lambda: False, timeout=0.03)
    assert svc.calls == 0  # not before it is due
    assert pump(lambda: svc.calls >= 1)
    assert datetime.now(UTC) >= due - timedelta(milliseconds=15)


def test_a_due_time_in_the_past_polls_at_once(make):
    svc = RemindService(due=datetime.now(UTC) - timedelta(seconds=5))
    p, _ = make(svc, interval_ms=60_000)
    p.remind_again_after("rem", 1)
    assert pump(lambda: svc.calls >= 1)


def test_the_due_time_uses_the_injected_clock(make):
    base = datetime(2026, 1, 1, tzinfo=UTC)
    svc = RemindService(due=base + timedelta(milliseconds=80))
    p, _ = make(svc, interval_ms=60_000, now=lambda: base)
    p.remind_again_after("rem", 1)
    assert pump(lambda: svc.calls >= 1)


def test_the_due_poll_is_one_plain_poll_without_a_follow_up_schedule(make):
    due = datetime.now(UTC) + timedelta(milliseconds=30)
    svc = RemindService(due=due)
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=(40, 90))
    p.remind_again_after("rem", 1)
    assert pump(lambda: svc.calls >= 1)
    settle(0.4)  # a follow-up schedule would have added two more polls
    assert svc.calls == 1


def test_due_delay_is_rounded_up_plus_the_margin():
    now = datetime(2026, 1, 1, tzinfo=UTC)
    margin = poller_module.DUE_MARGIN_MS
    assert margin == 50
    assert poller_module.due_delay_ms(now + timedelta(microseconds=1_000_400), now) == 1001 + margin
    assert poller_module.due_delay_ms(now + timedelta(seconds=2), now) == 2000 + margin
    assert poller_module.due_delay_ms(now - timedelta(seconds=5), now) == margin


def test_no_poll_after_stop_when_the_follow_up_was_not_yet_due(make):
    svc = RemindService(due=datetime.now(UTC) + timedelta(milliseconds=150))
    p, _ = make(svc, interval_ms=60_000)
    p.remind_again_after("rem", 1)
    assert pump(lambda: svc.again_entered.is_set())
    pump(lambda: False, timeout=0.05)  # the due time reached the UI thread; the timer is armed
    p.stop()
    pump(lambda: False, timeout=0.4)
    assert svc.calls == 0


def test_no_timer_is_armed_when_the_service_returns_no_due_time(make):
    svc = RemindService(due=None)
    p, _ = make(svc, interval_ms=60_000)
    p.remind_again_after("rem", 1)
    assert pump(lambda: svc.again_entered.is_set())
    pump(lambda: False, timeout=0.2)
    assert svc.calls == 0


# --- change 09: rule edits (design D2) ---


class EditService(RemindService):
    def __init__(self):
        super().__init__()
        self.edit_entered = threading.Event()
        self.edit_release = threading.Event()
        self.edit_block = False
        self.edit_error = None
        self.edit_result = "edited"
        self.edit_threads = []

    def edit_rules(self, mac, edit):
        self.edit_threads.append(threading.get_ident())
        self.edit_entered.set()
        if self.edit_block and not self.edit_release.wait(10):
            raise AssertionError("edit_rules was never released")
        self.log.append(("edit", mac, edit))
        if self.edit_error is not None:
            raise self.edit_error
        if self.edit_result is None:
            return None
        self.seq += 1
        return Snap(f"{self.edit_result}-{self.seq}", self.seq)


def test_track_then_edit_rules_run_in_call_order(make):
    svc = EditService()
    svc.track_block = True
    p, r = make(svc)
    p.track("A")
    p.edit_rules("A", "edit-1")
    assert svc.track_entered.wait(2)
    pump(lambda: False, timeout=0.15)
    assert not svc.edit_entered.is_set()  # waits for the track before it
    svc.track_release.set()
    assert pump(lambda: len(svc.log) == 2)
    assert svc.log == [("track", "A"), ("edit", "A", "edit-1")]
    assert pump(lambda: r.snapshots == ["tracked-A", "edited-2"])


def test_the_edit_snapshot_is_delivered_in_the_ui_thread(make):
    svc = EditService()
    p, r = make(svc)
    p.edit_rules("A", "edit-1")
    assert pump(lambda: r.snapshots == ["edited-1"])
    assert svc.edit_threads[0] != threading.get_ident()
    assert r.threads == [threading.get_ident()]


def test_an_edit_that_returns_no_snapshot_emits_nothing(make):
    svc = EditService()
    svc.edit_result = None
    p, r = make(svc)
    p.edit_rules("A", "edit-1")
    assert pump(lambda: len(svc.log) == 1)
    pump(lambda: False, timeout=0.1)
    assert r.snapshots == []


@pytest.mark.parametrize("error", [ValueError("duplicate level"), RuntimeError("disk full")])
def test_edit_rules_error_is_logged_and_emits_nothing(make, caplog, error):
    svc = EditService()
    svc.edit_error = error
    p, r = make(svc)
    p.edit_rules("A", "edit-1")
    expected = logging.WARNING if isinstance(error, ValueError) else logging.ERROR
    assert pump(lambda: any(x.levelno == expected for x in caplog.records))
    assert r.snapshots == [] and r.failures == 0
    p.poll_now()  # the poller keeps working
    assert pump(lambda: len(r.snapshots) == 1)


def test_edit_rules_after_stop_does_nothing(make):
    svc = EditService()
    p, r = make(svc)
    p.stop()
    p.edit_rules("A", "edit-1")
    pump(lambda: False, timeout=0.2)
    assert svc.log == [] and r.snapshots == []


def test_edit_rules_slot_returns_at_once_while_the_save_blocks(make):
    svc = EditService()
    svc.edit_block = True
    p, r = make(svc)
    started = time.monotonic()
    p.edit_rules("A", "edit-1")
    assert time.monotonic() - started < 1.0
    assert svc.edit_entered.wait(2)
    assert r.snapshots == []
    svc.edit_release.set()
    assert pump(lambda: r.snapshots == ["edited-1"])


def test_a_refused_edit_emits_edit_refused_in_the_ui_thread(make):
    svc = EditService()
    svc.edit_error = ValueError("duplicate level")
    p, r = make(svc)
    refused = []
    p.editRefused.connect(lambda: refused.append(threading.get_ident()))
    p.edit_rules("A", "edit-1")
    assert pump(lambda: refused)
    assert refused == [threading.get_ident()] and r.snapshots == []


@pytest.mark.parametrize("fail", ["other", "none", "stopped"])
def test_edit_refused_is_emitted_for_a_value_error_only(make, fail):
    svc = EditService()
    p, r = make(svc)
    refused = []
    p.editRefused.connect(lambda: refused.append(1))
    if fail == "other":
        svc.edit_error = RuntimeError("disk full")
    elif fail == "none":
        svc.edit_result = None  # the device is no longer tracked: nothing to report
    else:
        svc.edit_block = True
        svc.edit_error = ValueError("late")
    p.edit_rules("A", "edit-1")
    if fail == "stopped":
        assert svc.edit_entered.wait(2)
        p.stop()
        svc.edit_release.set()
    assert pump(lambda: len(svc.log) == 1)
    pump(lambda: False, timeout=0.15)
    assert refused == []


# --- change 10: interval change and settings saving ------------------------------------------


class SettingsService(FakeService):
    def __init__(self):
        super().__init__()
        self.saved = []
        self.save_block = False
        self.save_entered = threading.Event()
        self.save_release = threading.Event()
        self.log = []

    def edit_rules(self, mac, edit):
        self.log.append(("edit", mac))
        return Snap("edited", self.seq)

    def set_settings(self, settings):
        self.save_entered.set()
        if self.save_block and not self.save_release.wait(10):
            raise AssertionError("set_settings was never released")
        self.saved.append(settings)
        self.log.append(("settings", settings))


def test_set_interval_starts_no_poll(make):
    svc = FakeService()
    p, r = make(svc, interval_ms=60_000)
    p.start()
    assert pump(lambda: svc.calls == 1)
    p.set_interval(30_000)
    pump(lambda: False, timeout=0.2)
    assert svc.calls == 1  # the change itself polls nothing
    assert p._timer.interval() == 30_000 and p._timer.isActive()


def test_set_interval_restarts_the_countdown_from_the_change(make):
    svc = FakeService()
    p, _ = make(svc, interval_ms=400)
    p.start()
    assert pump(lambda: svc.calls == 1)
    pump(lambda: False, timeout=0.25)  # 250 ms of the 400 ms countdown are gone
    changed = time.monotonic()
    p.set_interval(300)
    assert pump(lambda: svc.calls == 2)
    waited = time.monotonic() - changed
    assert 0.25 <= waited < 0.39  # one new interval after the change, not 150 ms and not 400


def test_set_interval_on_a_stopped_timer_only_sets_it(make):
    svc = FakeService()
    p, _ = make(svc, interval_ms=60_000)
    p.set_interval(15_000)
    assert p._timer.interval() == 15_000 and not p._timer.isActive()
    pump(lambda: False, timeout=0.1)
    assert svc.calls == 0


def test_set_interval_leaves_the_follow_up_schedule_alone(make):
    svc = FakeService()
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=(150,))
    p.request_poll()
    assert pump(lambda: svc.calls == 1)
    p.set_interval(30_000)
    assert pump(lambda: svc.calls == 2)  # the follow-up at 150 ms still polls
    assert p._timer.interval() == 30_000


def test_save_settings_runs_after_an_earlier_edit_and_off_the_caller(make):
    svc = SettingsService()
    p, _ = make(svc)
    p.edit_rules("A", object())
    p.save_settings(Settings(60, "dark"))
    assert pump(lambda: len(svc.log) == 2)
    assert svc.log == [("edit", "A"), ("settings", Settings(60, "dark"))]


def test_stop_and_wait_right_after_save_settings_still_saves(make):
    svc = SettingsService()
    svc.save_block = True
    p, _ = make(svc)
    p.save_settings(Settings(15, "light"))
    assert svc.save_entered.wait(2)
    p.stop()
    assert p.wait(0.1) is False
    svc.save_release.set()
    assert p.wait(2) is True
    assert svc.saved == [Settings(15, "light")]


def test_save_settings_after_stop_does_nothing(make):
    svc = SettingsService()
    p, _ = make(svc)
    p.stop()
    p.save_settings(Settings(15, "light"))
    p.wait(1)
    assert svc.saved == []


def test_a_failing_settings_save_is_logged_and_the_chain_continues(make, caplog):
    svc = SettingsService()

    def boom(settings):
        raise RuntimeError("disk full")

    svc.set_settings = boom
    p, _ = make(svc)
    with caplog.at_level(logging.ERROR, logger="budbattery.poller"):
        p.save_settings(Settings(15, "light"))
        p.wait(2)
    assert any("saving the settings failed" in r.getMessage() for r in caplog.records)
    p.edit_rules("A", object())
    assert pump(lambda: svc.log == [("edit", "A")])
