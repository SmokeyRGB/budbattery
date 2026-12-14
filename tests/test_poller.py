"""Poller: timer, one thread per poll, queued delivery (change 04, spec app-runtime)."""

import logging
import threading
import time

import pytest
from PySide6.QtCore import QCoreApplication, QObject, Qt, Slot

from budbattery import poller as poller_module
from budbattery.poller import Poller


class Snap(str):
    """A fake snapshot: compares like its text, carries a `seq` like the real Snapshot."""

    def __new__(cls, text, seq):
        obj = super().__new__(cls, text)
        obj.seq = seq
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
        self.threads = []
        self.failures = 0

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

    def factory(service, interval_ms=20, follow_ups_ms=(60_000,)):
        p = Poller(service, interval_ms, follow_ups_ms)
        r = Receiver()
        p.snapshot.connect(r.on_snapshot)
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
        self.times.append(time.monotonic())
        return super().poll()


def test_the_schedule_runs_in_order_once(make):
    svc = TimedService()
    p, _ = make(svc, interval_ms=60_000, follow_ups_ms=SCHEDULE)
    p.request_poll()
    assert pump(lambda: svc.calls >= 3)
    settle(0.3)
    assert svc.calls == 3
    first, second, third = svc.times
    assert second - first >= 0.045
    assert third - second >= 0.065  # the second step is the offset difference (70 ms)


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
    ended = time.monotonic()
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
    requested = time.monotonic()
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
