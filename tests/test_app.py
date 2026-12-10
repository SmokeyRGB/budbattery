"""app.run wiring, in-process with a fake backend (change 04, spec app-runtime)."""

import json
import sys
import threading
import time
from datetime import UTC, datetime

import pytest
from PySide6.QtCore import QCoreApplication, QTimer

from budbattery import app as app_module
from budbattery import logs
from budbattery import poller as poller_module
from budbattery.backend.base import Reading, Scan
from budbattery.backend.fake import FakeBackend
from budbattery.config import Config, ConfigStore
from budbattery.instance import SingleInstance
from budbattery.service import DeviceService

MAC = "02:00:00:00:00:01"
T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def a_scan(battery=77):
    return Scan((Reading(MAC, "Example Buds", battery, True, T0),), False, T0)


@pytest.fixture
def env(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    store = ConfigStore(tmp_path / "config.json")
    store.save(Config(tracked=(MAC,)))
    yield {"store": store, "lock": tmp_path / "lock", "log": tmp_path / "logs" / "b.log"}
    logs.teardown_logging()
    from PySide6.QtCore import qInstallMessageHandler

    qInstallMessageHandler(None)


class Spies:
    """Counts `close` and tray `hide` calls and records when the app got its first snapshot."""

    def __init__(self, monkeypatch):
        self.closes = 0
        self.hides = 0
        self.trays = []
        real_tray = app_module.TrayController
        spies = self

        class SpyTray(real_tray):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                spies.trays.append(self)

            def hide(self):
                spies.hides += 1
                super().hide()

        monkeypatch.setattr(app_module, "TrayController", SpyTray)

    def on_ready(self, service: DeviceService):
        real_close = service.close

        def close():
            self.closes += 1
            real_close()

        service.close = close


def run_app(env, backend, spies, **kwargs):
    quit_when = kwargs.pop("quit_when", lambda: True)

    def hook(service):
        spies.on_ready(service)
        # Quit shortly after the first poll has finished, with a safety net.
        timer = QTimer()
        timer.setInterval(20)
        state = {"hit": False}

        def check():
            if state["hit"] or not spies.trays:
                return
            if quit_when():
                state["hit"] = True
                QTimer.singleShot(100, QCoreApplication.quit)

        timer.timeout.connect(check)
        timer.start()
        spies.timer = timer
        QTimer.singleShot(15_000, QCoreApplication.quit)

    return app_module.run(
        backend,
        env["store"],
        lock_dir=env["lock"],
        log_path=env["log"],
        on_ready=hook,
        **kwargs,
    )


def spy_release(monkeypatch):
    calls = []
    real = SingleInstance.release

    def release(self):
        calls.append(1)
        return real(self)

    monkeypatch.setattr(SingleInstance, "release", release)
    return calls


def test_runs_polls_and_shuts_down_cleanly(env, monkeypatch):
    spies = Spies(monkeypatch)
    releases = spy_release(monkeypatch)
    seen = []

    class Counting(FakeBackend):
        def read(self):
            seen.append(1)
            return super().read()

    code = run_app(env, Counting([a_scan()]), spies, poll_interval_ms=50)
    assert code == 0
    assert seen
    assert spies.closes == 1
    assert spies.hides == 1
    assert releases == [1]
    assert "stopped" in env["log"].read_text(encoding="utf-8")
    record = json.loads(env["store"].path.read_text(encoding="utf-8"))["last_seen"][MAC]
    assert record["battery"] == 77


def test_quit_during_a_poll_saves_after_that_polls_result(env, monkeypatch):
    spies = Spies(monkeypatch)
    entered, release = threading.Event(), threading.Event()

    class Blocking:
        def read(self):
            entered.set()
            release.wait(10)
            return a_scan(63)

    def quit_when():
        return entered.is_set()

    threading.Timer(0.6, release.set).start()
    code = run_app(env, Blocking(), spies, poll_interval_ms=1000, quit_when=quit_when)
    release.set()
    assert code == 0
    assert spies.closes == 1
    record = json.loads(env["store"].path.read_text(encoding="utf-8"))["last_seen"][MAC]
    assert record["battery"] == 63


def test_second_run_with_the_same_lock_dir_returns_0_without_a_tray(env, monkeypatch):
    holder = SingleInstance(env["lock"])
    assert holder.acquire()

    def no_tray(*args, **kwargs):
        raise AssertionError("a second instance must not create a tray")

    monkeypatch.setattr(app_module, "TrayController", no_tray)
    try:
        before = env["store"].path.read_bytes()
        assert app_module.run(FakeBackend([a_scan()]), env["store"], lock_dir=env["lock"]) == 0
        assert env["store"].path.read_bytes() == before
    finally:
        holder.release()
    assert not env["log"].exists()


def test_first_start_writes_the_default_config_file(env, monkeypatch, tmp_path):
    store = ConfigStore(tmp_path / "fresh" / "config.json")
    assert not store.path.exists()
    env["store"] = store
    code = run_app(env, FakeBackend([a_scan()]), Spies(monkeypatch), poll_interval_ms=50)
    assert code == 0
    assert json.loads(store.path.read_text(encoding="utf-8")) == {
        "version": 1,
        "tracked": [],
        "last_seen": {},
    }


def test_existing_config_file_is_not_rewritten_at_start(env, monkeypatch):
    before = env["store"].path.read_bytes()
    spies = Spies(monkeypatch)
    at_ready = []
    original = spies.on_ready

    def wrapper(service):
        at_ready.append(env["store"].path.read_bytes())
        original(service)

    spies.on_ready = wrapper
    code = run_app(env, FakeBackend([a_scan()]), spies, poll_interval_ms=50)
    assert code == 0
    assert at_ready == [before]
    assert MAC in json.loads(env["store"].path.read_text(encoding="utf-8"))["tracked"]


def test_second_run_does_not_create_a_missing_config_file(env, monkeypatch, tmp_path):
    holder = SingleInstance(env["lock"])
    assert holder.acquire()

    def no_tray(*args, **kwargs):
        raise AssertionError("a second instance must not create a tray")

    monkeypatch.setattr(app_module, "TrayController", no_tray)
    store = ConfigStore(tmp_path / "fresh2" / "config.json")
    try:
        assert app_module.run(FakeBackend([a_scan()]), store, lock_dir=env["lock"]) == 0
        assert not store.path.exists()
    finally:
        holder.release()


def test_unexpected_poll_failure_marks_the_tray_tooltip(env, monkeypatch):
    spies = Spies(monkeypatch)

    class Broken:
        def read(self):
            raise RuntimeError("not a BackendError")

    def quit_when():
        return spies.trays[0]._tray.toolTip() == "budbattery — can't read Bluetooth devices"

    code = run_app(env, Broken(), spies, poll_interval_ms=1000, quit_when=quit_when)
    assert code == 0
    assert spies.trays[0]._tray.toolTip() == "budbattery — can't read Bluetooth devices"


def test_lock_is_kept_when_a_poll_outlives_shutdown(env, monkeypatch):
    spies = Spies(monkeypatch)
    releases = spy_release(monkeypatch)
    monkeypatch.setattr(app_module, "POLL_WAIT_S", 0.2)
    entered, release = threading.Event(), threading.Event()

    class Blocking:
        def read(self):
            entered.set()
            release.wait(10)
            return a_scan()

    try:
        code = run_app(env, Blocking(), spies, poll_interval_ms=1000, quit_when=entered.is_set)
    finally:
        release.set()
    assert code == 0
    assert releases == []


class FakeEvents:
    """A `DeviceEvents` that records start/stop into a shared order list."""

    def __init__(self, order, started=True):
        self.order = order
        self.started = started
        self.on_change = None

    def start(self, on_change):
        self.order.append(("start",))
        self.on_change = on_change
        return self.started

    def stop(self):
        self.order.append(("stop",))


def record_poller_stop(monkeypatch, order):
    real_stop = poller_module.Poller.stop

    def stop(self):
        order.append(("poller.stop",))
        return real_stop(self)

    monkeypatch.setattr(poller_module.Poller, "stop", stop)


def test_events_start_once_and_stop_once_after_the_poller_stops(env, monkeypatch):
    order = []
    record_poller_stop(monkeypatch, order)
    events = FakeEvents(order)
    code = run_app(
        env, FakeBackend([a_scan()]), Spies(monkeypatch), poll_interval_ms=50, events=events
    )
    assert code == 0
    assert order.count(("start",)) == 1
    assert order.count(("stop",)) == 1
    assert order.index(("poller.stop",)) < order.index(("stop",))


def test_a_device_change_report_from_another_thread_triggers_a_poll(env, monkeypatch):
    spies = Spies(monkeypatch)
    events = FakeEvents([])
    polls = []

    class Counting(FakeBackend):
        def read(self):
            polls.append(1)
            return super().read()

    state = {"baseline": None, "deadline": None}

    def quit_when():
        if state["baseline"] is None:
            if not polls or events.on_change is None:
                return False
            state["baseline"] = len(polls)
            state["deadline"] = time.monotonic() + 2.0
            threading.Thread(target=events.on_change).start()
            return False
        return len(polls) > state["baseline"] or time.monotonic() > state["deadline"]

    code = run_app(
        env,
        Counting([a_scan()]),
        spies,
        poll_interval_ms=60_000,
        events=events,
        quit_when=quit_when,
    )
    assert code == 0
    assert state["baseline"] is not None
    assert len(polls) > state["baseline"]


def test_events_that_fail_to_start_do_not_mark_the_tooltip(env, monkeypatch):
    spies = Spies(monkeypatch)
    events = FakeEvents([], started=False)
    tips = []

    def quit_when():
        tip = spies.trays[0]._tray.toolTip()
        if "Example Buds" in tip:
            tips.append(tip)
            return True
        return False

    code = run_app(
        env,
        FakeBackend([a_scan()]),
        spies,
        poll_interval_ms=60_000,
        events=events,
        quit_when=quit_when,
    )
    assert code == 0
    assert tips
    assert "can't update" not in tips[0]
