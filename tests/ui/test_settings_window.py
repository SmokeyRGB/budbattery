"""SettingsWindowController with a fake registry (change 10, task 6.1).

Nothing here touches the real registry: `Autostart` runs on a dict-backed fake."""

import logging
import sys
from pathlib import Path

import pytest
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest

from budbattery.autostart import APPROVED_KEY, REG_BINARY, RUN_KEY, VALUE_NAME, Autostart
from budbattery.config import Settings
from budbattery.ui import settings_window
from budbattery.ui.settings_window import SettingsWindowController, notices_file
from budbattery.ui.theme import Theme, register_fonts, register_theme

REG_SZ = 1
COMMAND = r'"C:\app\.venv\Scripts\budbattery.exe"'
NOTE = "Could not change the startup setting."


class FakeRegistry:
    def __init__(self):
        self.values: dict[tuple[str, str], tuple[object, int]] = {}
        self.fail_read: OSError | None = None
        self.fail_write: OSError | None = None

    def read(self, path, name):
        if self.fail_read:
            raise self.fail_read
        return self.values.get((path, name))

    def write_string(self, path, name, value):
        if self.fail_write:
            raise self.fail_write
        self.values[(path, name)] = (value, REG_SZ)

    def delete(self, path, name):
        if self.fail_write:
            raise self.fail_write
        self.values.pop((path, name), None)


class Recorder:
    def __init__(self, controller):
        self.intervals, self.appearances = [], []
        controller.pollIntervalChosen.connect(self.intervals.append)
        controller.appearanceChosen.connect(self.appearances.append)


@pytest.fixture(scope="module")
def engine(qapp):
    theme = Theme(register_fonts())
    register_theme(theme)
    e = QQmlApplicationEngine()
    yield e
    QTest.qWait(30)
    del e  # QML objects must go before the singletons


@pytest.fixture
def registry():
    return FakeRegistry()


@pytest.fixture
def make(engine, registry):
    made = []

    def build(settings=None):
        controller = SettingsWindowController(
            engine, Autostart(registry, lambda: COMMAND), settings or Settings()
        )
        made.append(controller)
        return controller

    yield build
    for controller in made:
        controller.close()


# --- the poll interval ---


def test_choosing_a_poll_interval_emits_once_and_updates_the_settings(make):
    c = make()
    rec = Recorder(c)
    c.choosePollInterval(60)
    assert rec.intervals == [60]
    assert c.pollIntervalS == 60
    assert c.settings == Settings(poll_interval_s=60)


def test_the_same_poll_interval_emits_nothing(make):
    c = make()
    rec = Recorder(c)
    c.choosePollInterval(30)
    assert rec.intervals == []
    assert c.settings == Settings()


@pytest.mark.parametrize("value", [45, 0, -15, 1000])
def test_a_poll_interval_outside_the_choices_is_ignored_with_a_warning(make, caplog, value):
    c = make()
    rec = Recorder(c)
    with caplog.at_level(logging.WARNING):
        c.choosePollInterval(value)
    assert rec.intervals == []
    assert c.pollIntervalS == 30
    assert any(r.levelno == logging.WARNING for r in caplog.records)


def test_the_poll_choices_are_15_30_and_60_seconds(make):
    assert make().pollChoices == [
        {"value": 15, "label": "15 s"},
        {"value": 30, "label": "30 s"},
        {"value": 60, "label": "60 s"},
    ]


# --- the appearance ---


def test_choosing_an_appearance_emits_once_and_updates_the_settings(make):
    c = make()
    rec = Recorder(c)
    c.chooseAppearance("dark")
    assert rec.appearances == ["dark"]
    assert c.appearance == "dark"
    assert c.settings == Settings(appearance="dark")


@pytest.mark.parametrize("value", ["system", "blue", ""])
def test_the_same_or_an_unknown_appearance_emits_nothing(make, value):
    c = make()
    rec = Recorder(c)
    c.chooseAppearance(value)
    assert rec.appearances == []
    assert c.settings == Settings()


def test_the_appearance_choices_keep_the_config_values_in_order(make):
    assert make().appearanceChoices == [
        {"value": "system", "label": "System"},
        {"value": "light", "label": "Light"},
        {"value": "dark", "label": "Dark"},
    ]


def test_the_settings_keep_unknown_fields(make):
    c = make(Settings(60, "light", {"future": 1}))
    c.chooseAppearance("dark")
    c.choosePollInterval(15)
    assert c.settings == Settings(15, "dark", {"future": 1})


def test_the_start_values_are_shown(make):
    c = make(Settings(60, "dark"))
    assert (c.pollIntervalS, c.appearance) == (60, "dark")


# --- start with Windows ---


def test_open_reads_the_registry_each_time(make, registry):
    c = make()
    assert c.autostartOn is False
    c.open()
    assert c.autostartOn is False
    registry.values[(RUN_KEY, VALUE_NAME)] = (COMMAND, REG_SZ)  # enabled outside
    c.open()
    assert c.autostartOn is True
    del registry.values[(RUN_KEY, VALUE_NAME)]  # disabled outside
    c.open()
    assert c.autostartOn is False


def test_open_shows_off_when_task_manager_disabled_the_entry(make, registry):
    registry.values[(RUN_KEY, VALUE_NAME)] = (COMMAND, REG_SZ)
    registry.values[(APPROVED_KEY, VALUE_NAME)] = (b"\x01" + bytes(11), REG_BINARY)
    c = make()
    c.open()
    assert c.autostartOn is False


def test_open_reads_before_the_window_is_created(make, registry):
    registry.values[(RUN_KEY, VALUE_NAME)] = (COMMAND, REG_SZ)
    c = make()
    seen = []
    c.autostartOnChanged.connect(lambda: seen.append(c.window))
    c.open()
    assert seen == [None]  # the state was set while there was no window yet


def test_a_read_failure_on_open_shows_off_and_the_note(make, registry):
    registry.fail_read = PermissionError("denied")
    c = make()
    c.open()
    assert c.autostartOn is False
    assert c.autostartNote == NOTE


def test_set_autostart_writes_and_reads_back(make, registry):
    c = make()
    c.setAutostart(True)
    assert registry.values[(RUN_KEY, VALUE_NAME)] == (COMMAND, REG_SZ)
    assert c.autostartOn is True
    assert c.autostartNote == ""
    c.setAutostart(False)
    assert (RUN_KEY, VALUE_NAME) not in registry.values
    assert c.autostartOn is False


def test_turning_on_clears_a_task_manager_mark(make, registry):
    registry.values[(RUN_KEY, VALUE_NAME)] = (COMMAND, REG_SZ)
    registry.values[(APPROVED_KEY, VALUE_NAME)] = (b"\x03" + bytes(11), REG_BINARY)
    c = make()
    c.open()
    assert c.autostartOn is False
    c.setAutostart(True)
    assert c.autostartOn is True


def test_a_failing_write_shows_the_read_back_state_the_note_and_logs(make, registry, caplog):
    c = make()
    registry.fail_write = PermissionError("denied")
    with caplog.at_level(logging.WARNING):
        c.setAutostart(True)
    assert c.autostartOn is False  # the read-back: nothing was written
    assert c.autostartNote == NOTE
    assert any("startup" in r.getMessage() for r in caplog.records)


def test_a_failing_write_keeps_the_real_state_when_it_was_on(make, registry):
    registry.values[(RUN_KEY, VALUE_NAME)] = (COMMAND, REG_SZ)
    c = make()
    c.open()
    registry.fail_write = PermissionError("denied")
    c.setAutostart(False)
    assert c.autostartOn is True
    assert c.autostartNote == NOTE


def test_a_failing_read_back_shows_off(make, registry):
    registry.values[(RUN_KEY, VALUE_NAME)] = (COMMAND, REG_SZ)
    c = make()
    c.open()
    assert c.autostartOn is True
    registry.fail_write = registry.fail_read = PermissionError("denied")
    c.setAutostart(False)
    assert c.autostartOn is False
    assert c.autostartNote == NOTE


def test_the_note_clears_on_the_next_change(make, registry):
    c = make()
    registry.fail_write = PermissionError("denied")
    c.setAutostart(True)
    assert c.autostartNote == NOTE
    registry.fail_write = None
    c.setAutostart(True)
    assert c.autostartNote == ""
    assert c.autostartOn is True


def test_the_note_clears_when_the_window_hides(make, registry):
    c = make()
    c.open()
    registry.fail_write = PermissionError("denied")
    c.setAutostart(True)
    assert c.autostartNote == NOTE
    c.window.hide()
    QTest.qWait(30)
    assert c.autostartNote == ""


def test_the_note_signal_fires_only_on_a_change(make, registry):
    c = make()
    fired = []
    c.autostartNoteChanged.connect(lambda: fired.append(c.autostartNote))
    c.setAutostart(True)  # no note before, none after
    assert fired == []
    registry.fail_write = PermissionError("denied")
    c.setAutostart(False)
    assert fired == [NOTE]


# --- the window ---


def test_a_second_open_reuses_the_window(make):
    c = make()
    c.open()
    window = c.window
    assert window is not None and window.isVisible()
    c.open()
    assert c.window is window


def test_the_window_is_labelled_for_the_log(make):
    assert make().window_label == "Settings window"


def test_close_deletes_the_window_and_later_opens_do_nothing(make):
    c = make()
    c.open()
    c.close()
    assert c.window is None
    c.open()
    assert c.window is None


# --- the third-party licences (change 11, task 5b) ---

LICENCES_NOTE = "The licence file could not be opened."


@pytest.fixture
def opened(monkeypatch):
    """Replaces the opener so no real program starts; `result` is what it returns."""

    class Opener:
        calls: list[Path] = []
        result = True

        def __call__(self, path):
            self.calls.append(path)
            return self.result

    opener = Opener()
    opener.calls = []
    monkeypatch.setattr(settings_window, "open_in_default_program", opener)
    return opener


def test_the_notices_file_from_source_is_in_the_packaging_folder(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    expected = Path(__file__).resolve().parents[2] / "packaging" / "THIRD-PARTY-NOTICES.txt"
    assert notices_file() == expected


def test_the_notices_file_when_packaged_is_next_to_the_exe(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "budbattery.exe"))
    assert notices_file() == tmp_path / "THIRD-PARTY-NOTICES.txt"


def test_open_licences_opens_an_existing_file_and_leaves_no_note(
    make, opened, monkeypatch, tmp_path
):
    notices = tmp_path / "THIRD-PARTY-NOTICES.txt"
    notices.write_text("synthetic notices", encoding="utf-8")
    monkeypatch.setattr(settings_window, "notices_file", lambda: notices)
    c = make()
    assert c.licencesNote == ""
    c.openLicences()
    assert opened.calls == [notices]
    assert c.licencesNote == ""


def test_open_licences_with_a_missing_file_sets_the_note_and_logs(
    make, opened, monkeypatch, tmp_path, caplog
):
    missing = tmp_path / "THIRD-PARTY-NOTICES.txt"
    monkeypatch.setattr(settings_window, "notices_file", lambda: missing)
    c = make()
    with caplog.at_level(logging.WARNING, logger="budbattery.ui.settings_window"):
        c.openLicences()
    assert opened.calls == []
    assert c.licencesNote == LICENCES_NOTE
    assert any(str(missing) in r.getMessage() for r in caplog.records)


def test_open_licences_when_the_opener_fails_sets_the_note_and_logs(
    make, opened, monkeypatch, tmp_path, caplog
):
    notices = tmp_path / "THIRD-PARTY-NOTICES.txt"
    notices.write_text("synthetic notices", encoding="utf-8")
    monkeypatch.setattr(settings_window, "notices_file", lambda: notices)
    opened.result = False
    c = make()
    with caplog.at_level(logging.WARNING, logger="budbattery.ui.settings_window"):
        c.openLicences()
    assert opened.calls == [notices]
    assert c.licencesNote == LICENCES_NOTE
    assert any(str(notices) in r.getMessage() for r in caplog.records)


def test_a_later_success_clears_the_licences_note(make, opened, monkeypatch, tmp_path):
    notices = tmp_path / "THIRD-PARTY-NOTICES.txt"
    monkeypatch.setattr(settings_window, "notices_file", lambda: notices)
    c = make()
    c.openLicences()
    assert c.licencesNote == LICENCES_NOTE
    notices.write_text("synthetic notices", encoding="utf-8")
    c.openLicences()
    assert c.licencesNote == ""
