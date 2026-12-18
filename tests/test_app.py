"""app.run wiring, in-process with a fake backend (change 04, spec app-runtime)."""

import json
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime

import pytest
from PySide6.QtCore import QCoreApplication, QTimer
from PySide6.QtGui import QIcon

from budbattery import app as app_module
from budbattery import logs
from budbattery import poller as poller_module
from budbattery.autostart import Autostart
from budbattery.backend.base import Reading, Scan
from budbattery.backend.fake import FakeBackend
from budbattery.config import Config, ConfigStore, Settings
from budbattery.instance import SingleInstance
from budbattery.reminders import Action, DeviceReminders, Rule, RuleEdit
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


class FakeRegistry:
    """A dict-backed registry: the tests never touch the real one."""

    def __init__(self):
        self.values = {}

    def read(self, path, name):
        return self.values.get((path, name))

    def write_string(self, path, name, value):
        self.values[(path, name)] = (value, 1)

    def delete(self, path, name):
        self.values.pop((path, name), None)


def fake_autostart():
    return Autostart(FakeRegistry(), lambda: '"C:\\app\\budbattery.exe"')


class Spies:
    """Counts `close` and tray `hide` calls and records when the app got its first snapshot."""

    def __init__(self, monkeypatch):
        spies = self
        self.closes = 0
        self.hides = 0
        self.trays = []
        self.popups = []
        self.dialogs = []
        self.reminders = []
        self.opens = 0
        self.settings = []
        self.pollers = []
        self.theme = None
        self.dark_at_load = None
        real_register_theme = app_module.register_theme

        def register_theme(theme):
            spies.theme = theme
            real_register_theme(theme)

        monkeypatch.setattr(app_module, "register_theme", register_theme)
        real_poller = app_module.Poller

        class SpyPoller(real_poller):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                spies.pollers.append(self)

        monkeypatch.setattr(app_module, "Poller", SpyPoller)
        real_settings = app_module.SettingsWindowController

        class SpySettings(real_settings):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                spies.settings.append(self)

        monkeypatch.setattr(app_module, "SettingsWindowController", SpySettings)
        real_popup = app_module.PopupController

        class SpyPopup(real_popup):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                spies.popups.append(self)

            def open(self):
                spies.opens += 1
                super().open()

            def load(self, *args, **kwargs):
                spies.dark_at_load = spies.theme.dark
                return super().load(*args, **kwargs)

        monkeypatch.setattr(app_module, "PopupController", SpyPopup)
        real_dialog = app_module.ReminderDialogController

        class SpyDialog(real_dialog):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                spies.dialogs.append(self)

        monkeypatch.setattr(app_module, "ReminderDialogController", SpyDialog)
        real_reminders = app_module.RemindersWindowController

        class SpyReminders(real_reminders):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                spies.reminders.append(self)

        monkeypatch.setattr(app_module, "RemindersWindowController", SpyReminders)
        real_tray = app_module.TrayController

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

    errors = []

    def hook(service):
        spies.on_ready(service)
        # Quit shortly after the first poll has finished, with a safety net.
        timer = QTimer()
        timer.setInterval(20)
        state = {"hit": False}

        def check():
            if state["hit"] or not spies.trays:
                return
            try:
                done = quit_when()
            except Exception as error:  # a Qt slot would print and drop it; keep it for the test
                errors.append(error)
                done = True
            if done:
                state["hit"] = True
                QTimer.singleShot(100, QCoreApplication.quit)

        timer.timeout.connect(check)
        timer.start()
        spies.timer = timer
        QTimer.singleShot(15_000, QCoreApplication.quit)

    kwargs.setdefault("autostart", fake_autostart())
    code = app_module.run(
        backend,
        env["store"],
        lock_dir=env["lock"],
        log_path=env["log"],
        on_ready=hook,
        **kwargs,
    )
    if errors:
        raise errors[0]
    return code


def saved_while_running(store):
    """The saved config while the app runs, or None while the save is replacing the file."""
    try:
        return json.loads(store.path.read_text(encoding="utf-8"))
    except (PermissionError, json.JSONDecodeError):  # Windows: os.replace in progress
        return None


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
        "settings": {"poll_interval_s": 30, "appearance": "system"},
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


SECOND_START = """
import sys
from pathlib import Path
from PySide6.QtCore import QCoreApplication
from budbattery.instance import SingleInstance
app = QCoreApplication([])
SingleInstance(Path(sys.argv[1])).notify_running()
"""


def test_a_second_start_opens_the_popup(env, monkeypatch):
    spies = Spies(monkeypatch)
    sent = []

    def quit_when():
        if not spies.popups:
            return False
        if not sent:  # once, possibly before the QML has loaded (an early open must not be lost)
            # A real second start is another process, as in test_instance.py: a socket on a
            # plain Python thread has no event loop and sometimes never delivers the message.
            sent.append(
                subprocess.Popen(
                    [sys.executable, "-c", SECOND_START, str(env["lock"])],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            )
        popup = spies.popups[0]
        return popup.window is not None and popup.is_visible()

    code = run_app(env, FakeBackend([a_scan()]), spies, poll_interval_ms=1000, quit_when=quit_when)
    sent[0].wait(timeout=20)
    assert code == 0
    assert spies.opens >= 1  # quit_when ended the run only once the popup was visible
    assert "started a second time" in env["log"].read_text(encoding="utf-8")


def test_quit_from_the_popup_runs_the_clean_shutdown(env, monkeypatch):
    spies = Spies(monkeypatch)
    releases = spy_release(monkeypatch)
    sent = []

    def quit_when():
        if spies.popups and spies.popups[0].window is not None and not sent:
            sent.append(1)
            QTimer.singleShot(0, spies.popups[0].quitRequested.emit)
        return False  # only the popup's Quit ends the run (the 15 s net is a failure)

    start = time.monotonic()
    code = run_app(env, FakeBackend([a_scan()]), spies, poll_interval_ms=1000, quit_when=quit_when)
    assert code == 0
    assert time.monotonic() - start < 10
    assert sent and spies.closes == 1 and spies.hides == 1 and releases == [1]
    assert "stopped" in env["log"].read_text(encoding="utf-8")


def test_two_runs_that_quit_at_once_log_no_errors(env, monkeypatch):
    # The deferred popup load must neither fail nor reach a popup of an earlier run.
    for _ in range(2):
        spies = Spies(monkeypatch)
        loaded = []

        def quit_when(spies=spies, loaded=loaded):
            popup = spies.popups[0] if spies.popups else None
            if popup is not None and popup.window is not None:
                loaded.append(True)  # the load ran before the quit
            return bool(loaded)

        code = run_app(
            env, FakeBackend([a_scan()]), spies, poll_interval_ms=1000, quit_when=quit_when
        )
        assert code == 0
        assert loaded
    log_text = env["log"].read_text(encoding="utf-8")
    assert "ERROR" not in log_text
    assert "Traceback" not in log_text


def test_the_popup_ages_with_the_injected_clock(env, monkeypatch):
    spies = Spies(monkeypatch)
    seen = []

    def quit_when():
        popup = spies.popups[0] if spies.popups else None
        card = popup.view["card"] if popup is not None else None
        if card is not None and card["updatedText"]:
            seen.append(card["updatedText"])
            return True
        return False

    code = run_app(
        env,
        FakeBackend([a_scan()]),
        spies,
        poll_interval_ms=50,
        quit_when=quit_when,
        clock=lambda: T0,
    )
    assert code == 0
    assert seen == ["Updated 0 s ago"]


def test_the_footer_interval_is_at_least_one_second(env, monkeypatch):
    spies = Spies(monkeypatch)
    code = run_app(env, FakeBackend([a_scan()]), spies, poll_interval_ms=500)
    assert code == 0
    assert spies.popups[0].view["footerText"] == "Polling every 1 s"


def test_shutdown_stops_the_popup_controller(env, monkeypatch):
    spies = Spies(monkeypatch)

    def quit_when():
        popup = spies.popups[0] if spies.popups else None
        if popup is None or popup.window is None:
            return False
        if not popup.is_visible():
            popup.open()
        return popup.is_visible() and popup.ticker_active()

    code = run_app(env, FakeBackend([a_scan()]), spies, quit_when=quit_when)
    assert code == 0
    assert not spies.popups[0].ticker_active()
    assert spies.popups[0].window is None


def test_selecting_a_device_in_the_popup_tracks_it_and_saves_it(env, monkeypatch):
    mac2 = "02:00:00:00:00:02"
    scan = Scan(
        (
            Reading(MAC, "Example Buds", 77, True, T0),
            Reading(mac2, "Example Headset", 52, True, T0),
        ),
        False,
        T0,
    )
    spies = Spies(monkeypatch)
    sent = []

    def quit_when():
        popup = spies.popups[0] if spies.popups else None
        if popup is None or popup._snapshot is None:
            return False
        if not sent:
            sent.append(1)
            QTimer.singleShot(0, lambda: popup.track(mac2))
        return popup._snapshot.tracked is not None and popup._snapshot.tracked.mac == mac2

    code = run_app(env, FakeBackend([scan]), spies, poll_interval_ms=1000, quit_when=quit_when)
    assert code == 0
    assert sent
    assert ConfigStore(env["store"].path).load().tracked == (mac2,)
    assert spies.trays[0]._look.tooltip == "Example Headset — 52%"


def test_a_reminder_plays_the_tone_once(env, monkeypatch):
    spies = Spies(monkeypatch)
    played = []
    monkeypatch.setattr(app_module.TonePlayer, "play", lambda self, tone_id: played.append(tone_id))
    code = run_app(
        env,
        FakeBackend([a_scan(14)]),
        spies,
        poll_interval_ms=50,
        quit_when=lambda: bool(played),
    )
    assert code == 0
    assert played == [None]  # the default rule names no tone: the default tone
    assert spies.dialogs and spies.dialogs[0].window is None  # no dialog action, no window


def test_quitting_with_the_dialog_shown_exits_cleanly(env, monkeypatch):
    rules = DeviceReminders((Rule(15, frozenset({Action.TONE, Action.DIALOG})),))
    env["store"].save(Config(tracked=(MAC,), reminders={MAC: rules}))
    spies = Spies(monkeypatch)
    monkeypatch.setattr(app_module.TonePlayer, "play", lambda self, tone_id: None)
    shown = []

    def quit_when():
        window = spies.dialogs[0].window if spies.dialogs else None
        if window is not None and window.isVisible():
            shown.append(True)
        return bool(shown)

    code = run_app(env, FakeBackend([a_scan(14)]), spies, poll_interval_ms=50, quit_when=quit_when)
    assert code == 0
    assert shown
    assert spies.dialogs[0].window is None  # closed at shutdown
    log_text = env["log"].read_text(encoding="utf-8")
    assert "ERROR" not in log_text
    assert "Traceback" not in log_text
    assert "stopped" in log_text


# -- change 09: the Reminders window (design D8) ------------------------------------------------


def test_the_bell_opens_one_reminders_window(env, monkeypatch):
    spies = Spies(monkeypatch)
    windows = []

    def quit_when():
        popup = spies.popups[0] if spies.popups else None
        controller = spies.reminders[0] if spies.reminders else None
        if popup is None or controller is None or controller._snapshot is None:
            return False
        if len(windows) < 2:
            popup.remind()  # what the bell does
            windows.append(controller.window)
            return False
        return True

    code = run_app(env, FakeBackend([a_scan()]), spies, poll_interval_ms=50, quit_when=quit_when)
    assert code == 0
    assert windows[0] is not None and windows[1] is windows[0]
    assert spies.reminders[0].window is None  # closed at shutdown


def test_an_edit_in_the_reminders_window_is_saved_and_comes_back(env, monkeypatch):
    spies = Spies(monkeypatch)
    state = {"saved": False}

    def quit_when():
        controller = spies.reminders[0] if spies.reminders else None
        if controller is None or controller._snapshot is None:
            return False
        if not state["saved"]:
            state["saved"] = True
            controller.addRule()
            controller.setLevelText("30")
            controller.toggleAction("toast")
            controller.save()
        return any(row["level"] == 30 for row in controller.rows)  # from the next snapshot

    code = run_app(env, FakeBackend([a_scan()]), spies, poll_interval_ms=50, quit_when=quit_when)
    assert code == 0
    rules = ConfigStore(env["store"].path).load().reminders[MAC].rules
    assert Rule(30, frozenset({Action.TONE, Action.TOAST})) in rules
    assert Rule(15, frozenset({Action.TONE})) in rules


def test_a_refused_edit_reaches_the_reminders_window(env, monkeypatch):
    spies = Spies(monkeypatch)
    state = {"sent": False}

    def quit_when():
        controller = spies.reminders[0] if spies.reminders else None
        if controller is None or controller._snapshot is None:
            return False
        if not state["sent"]:
            state["sent"] = True  # a rule at 15% exists already: the service refuses the add
            controller.editRequested.emit(MAC, RuleEdit(None, Rule(15, frozenset({Action.TOAST}))))
        return bool(controller.note)

    code = run_app(env, FakeBackend([a_scan()]), spies, poll_interval_ms=50, quit_when=quit_when)
    assert code == 0
    assert spies.reminders[0].note.startswith("Your change was not saved")


def test_shutdown_closes_the_reminders_window_before_stopping_the_player(env, monkeypatch):
    spies = Spies(monkeypatch)
    order = []
    real_close = app_module.RemindersWindowController.close
    real_stop = app_module.TonePlayer.stop
    monkeypatch.setattr(
        app_module.RemindersWindowController,
        "close",
        lambda self: (order.append("reminders.close"), real_close(self))[1],
    )
    monkeypatch.setattr(
        app_module.TonePlayer,
        "stop",
        lambda self: (order.append("player.stop"), real_stop(self))[1],
    )
    code = run_app(env, FakeBackend([a_scan()]), spies)
    assert code == 0
    assert order.index("reminders.close") < order.index("player.stop")


# -- change 10: settings (design D3 and D11) ------------------------------------------------------


def popup_loaded(spies):
    popup = spies.popups[0] if spies.popups else None
    return popup is not None and popup.window is not None and spies.settings


def test_the_configured_interval_and_appearance_are_used_from_the_start(env, monkeypatch):
    env["store"].save(Config(tracked=(MAC,), settings=Settings(60, "dark")))
    spies = Spies(monkeypatch)
    code = run_app(env, FakeBackend([a_scan()]), spies, quit_when=lambda: bool(popup_loaded(spies)))
    assert code == 0
    assert spies.pollers[0]._timer.interval() == 60_000
    assert spies.popups[0].view["footerText"] == "Polling every 60 s"
    assert spies.dark_at_load is True  # the mode was set before the popup's QML loaded


def test_choosing_15_s_changes_the_poller_and_the_footer_and_saves_without_a_poll(env, monkeypatch):
    env["store"].save(Config(tracked=(MAC,), settings=Settings(60, "system")))
    spies = Spies(monkeypatch)
    polls = []
    state = {}

    class Counting(FakeBackend):
        def read(self):
            polls.append(1)
            return super().read()

    def quit_when():
        if not popup_loaded(spies) or not polls:
            return False
        if "before" not in state:
            poller = spies.pollers[0]
            poller._follow_up.stop()  # the 5 s follow-up after start would count as a poll
            poller._follow_ups_ms = ()
            state["before"] = len(polls)
            QTimer.singleShot(0, lambda: spies.settings[0].choosePollInterval(15))
            return False
        if spies.settings[0].pollIntervalS != 15:
            return False
        saved = saved_while_running(env["store"])
        if saved is None or saved["settings"]["poll_interval_s"] != 15:
            return False
        state["after"] = len(polls)
        return True

    code = run_app(env, Counting([a_scan()]), spies, quit_when=quit_when)
    assert code == 0
    assert spies.pollers[0]._timer.interval() == 15_000
    assert spies.popups[0].view["footerText"] == "Polling every 15 s"
    assert state["after"] == state["before"]  # the change started no poll
    saved = json.loads(env["store"].path.read_text(encoding="utf-8"))
    assert saved["settings"]["poll_interval_s"] == 15


def test_choosing_dark_and_quitting_at_once_keeps_dark_in_the_file(env, monkeypatch):
    spies = Spies(monkeypatch)
    state = {}

    def quit_when():
        if not popup_loaded(spies):
            return False
        QTimer.singleShot(0, lambda: spies.settings[0].chooseAppearance("dark"))
        state["chosen"] = True
        return True

    code = run_app(env, FakeBackend([a_scan()]), spies, quit_when=quit_when)
    assert code == 0
    assert state["chosen"]
    assert spies.theme.mode == "dark"
    saved = json.loads(env["store"].path.read_text(encoding="utf-8"))
    assert saved["settings"]["appearance"] == "dark"


def test_the_tray_menu_and_the_popup_gear_open_the_one_settings_window(env, monkeypatch):
    spies = Spies(monkeypatch)
    windows = []

    def quit_when():
        if not popup_loaded(spies) or not spies.trays:
            return False
        if len(windows) == 0:
            spies.trays[0].menu.settings_action.trigger()
            windows.append(spies.settings[0].window)
            return False
        if len(windows) == 1:
            spies.popups[0].settings()  # what the gear does
            windows.append(spies.settings[0].window)
            windows.append(windows[1].isVisible() if windows[1] is not None else None)
            return True
        return True

    code = run_app(env, FakeBackend([a_scan()]), spies, quit_when=quit_when)
    assert code == 0
    assert len(spies.settings) == 1
    assert windows[0] is not None and windows[1] is windows[0]
    assert windows[2] is True
    assert spies.settings[0].window is None  # Quit closed it


def test_opening_settings_from_the_tray_menu_closes_the_popup(env, monkeypatch):
    spies = Spies(monkeypatch)
    state = {}

    def quit_when():
        if not popup_loaded(spies) or not spies.trays:
            return False
        popup = spies.popups[0]
        if "opened" not in state:
            popup.open()
            state["opened"] = popup.is_visible()
            spies.trays[0].menu.settings_action.trigger()
            return False
        window = spies.settings[0].window
        if window is not None and window.isVisible() and not popup.is_visible():
            state["settings_open_popup_closed"] = True
            return True
        return False

    code = run_app(env, FakeBackend([a_scan()]), spies, quit_when=quit_when)
    assert code == 0
    assert state["opened"]
    assert state.get("settings_open_popup_closed")


def test_an_explicit_poll_interval_overrides_the_configured_one(env, monkeypatch):
    env["store"].save(Config(tracked=(MAC,), settings=Settings(60, "system")))
    spies = Spies(monkeypatch)
    code = run_app(env, FakeBackend([a_scan()]), spies, poll_interval_ms=50)
    assert code == 0
    assert spies.pollers[0]._timer.interval() == 50
    # Known test-only difference: the Settings window still shows the configured value.
    assert spies.settings[0].pollIntervalS == 60


def test_shutdown_closes_the_settings_window_before_stopping_the_player(env, monkeypatch):
    spies = Spies(monkeypatch)
    order = []
    real_close = app_module.SettingsWindowController.close
    real_stop = app_module.TonePlayer.stop
    monkeypatch.setattr(
        app_module.SettingsWindowController,
        "close",
        lambda self: (order.append("settings.close"), real_close(self))[1],
    )
    monkeypatch.setattr(
        app_module.TonePlayer,
        "stop",
        lambda self: (order.append("player.stop"), real_stop(self))[1],
    )
    code = run_app(env, FakeBackend([a_scan()]), spies)
    assert code == 0
    assert order.index("settings.close") < order.index("player.stop")


def test_run_pins_the_basic_controls_style_before_qml_loads(env, monkeypatch):
    # change 11, design D13: one Controls style on Windows 10 and 11, the only one packaged
    import budbattery.app as app_module

    calls = []
    real_register = app_module.register_theme
    monkeypatch.setattr(app_module, "pin_controls_style", lambda: calls.append("pin"))
    monkeypatch.setattr(
        app_module, "register_theme", lambda t: (calls.append("theme"), real_register(t))
    )
    code = run_app(env, FakeBackend([a_scan()]), Spies(monkeypatch), poll_interval_ms=50)
    assert code == 0
    assert calls[:2] == ["pin", "theme"]


def test_run_sets_the_app_icon_as_window_icon(env, monkeypatch):
    # change 11, design D14: the Settings and Reminders windows show the app icon in the taskbar
    from PySide6.QtWidgets import QApplication

    QApplication.setWindowIcon(QIcon())
    code = run_app(env, FakeBackend([a_scan()]), Spies(monkeypatch), poll_interval_ms=50)
    assert code == 0
    sizes = sorted(s.width() for s in QApplication.windowIcon().availableSizes())
    assert sizes == [16, 20, 24, 32, 48, 256]


def test_run_keeps_going_when_the_app_icon_cannot_be_drawn(env, monkeypatch, caplog):
    # review finding: the icon is cosmetic, a broken icon file must not stop the app
    import budbattery.app as app_module

    def broken():
        raise FileNotFoundError("icon SVG missing or invalid: headphones.svg")

    monkeypatch.setattr(app_module, "app_icon", broken)
    code = run_app(env, FakeBackend([a_scan()]), Spies(monkeypatch), poll_interval_ms=50)
    assert code == 0
    assert "App icon could not be drawn" in caplog.text
