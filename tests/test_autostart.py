"""Autostart: the command, the Run value and Task Manager's mark (change 10, design D4 and D5).

Every test uses the dict-backed fake registry; nothing touches the real one."""

import logging
import sys
from pathlib import Path

import pytest

import budbattery.autostart as autostart_module
from budbattery.autostart import (
    APPROVED_KEY,
    REG_BINARY,
    RUN_KEY,
    SAC_KEY,
    SAC_VALUE,
    VALUE_NAME,
    Autostart,
    AutostartError,
    current_command,
    smart_app_control_active,
    startup_command,
)

REG_SZ = 1
REG_DWORD = 4
COMMAND = r'"C:\app\.venv\Scripts\pythonw.exe" -m budbattery'


class FakeRegistry:
    def __init__(self):
        self.values: dict[tuple[str, str], tuple[object, int]] = {}
        self.writes = 0
        self.fail: OSError | None = None

    def read(self, path, name):
        if self.fail:
            raise self.fail
        return self.values.get((path, name))

    def write_string(self, path, name, value):
        if self.fail:
            raise self.fail
        self.writes += 1
        self.values[(path, name)] = (value, REG_SZ)

    def delete(self, path, name):
        if self.fail:
            raise self.fail
        self.writes += 1
        self.values.pop((path, name), None)


@pytest.fixture
def registry():
    return FakeRegistry()


@pytest.fixture
def autostart(registry):
    return Autostart(registry, lambda: COMMAND)


def approve(registry, first_byte):
    registry.values[(APPROVED_KEY, VALUE_NAME)] = (
        bytes([first_byte]) + bytes(11),
        REG_BINARY,
    )


# --- startup_command -------------------------------------------------------------------------


def test_frozen_command_is_the_quoted_executable():
    exe = Path(r"C:\Programs\budbattery\budbattery.exe")
    assert startup_command(True, exe, False) == r'"C:\Programs\budbattery\budbattery.exe"'


def test_frozen_command_ignores_smart_app_control():
    exe = Path(r"C:\Programs\budbattery\budbattery.exe")
    assert startup_command(True, exe, True) == r'"C:\Programs\budbattery\budbattery.exe"'


def test_source_command_uses_the_launcher_when_present_and_sac_is_off(tmp_path):
    (tmp_path / "budbattery.exe").write_bytes(b"")
    (tmp_path / "pythonw.exe").write_bytes(b"")
    command = startup_command(False, tmp_path / "python.exe", False)
    assert command == f'"{tmp_path / "budbattery.exe"}"'


def test_source_command_uses_pythonw_when_the_launcher_is_missing(tmp_path):
    (tmp_path / "pythonw.exe").write_bytes(b"")
    command = startup_command(False, tmp_path / "python.exe", False)
    assert command == f'"{tmp_path / "pythonw.exe"}" -m budbattery'


def test_source_command_uses_pythonw_when_sac_is_on_even_with_a_launcher(tmp_path):
    (tmp_path / "budbattery.exe").write_bytes(b"")
    (tmp_path / "pythonw.exe").write_bytes(b"")
    command = startup_command(False, tmp_path / "python.exe", True)
    assert command == f'"{tmp_path / "pythonw.exe"}" -m budbattery'


@pytest.mark.parametrize("sac", [False, True])
def test_source_command_without_pythonw_on_the_fallback_path_raises(tmp_path, sac):
    if sac:
        (tmp_path / "budbattery.exe").write_bytes(b"")
    with pytest.raises(AutostartError):
        startup_command(False, tmp_path / "python.exe", sac)


def test_source_command_without_pythonw_is_fine_when_the_launcher_is_used(tmp_path):
    (tmp_path / "budbattery.exe").write_bytes(b"")
    assert startup_command(False, tmp_path / "python.exe", False).endswith('budbattery.exe"')


# --- smart_app_control_active ----------------------------------------------------------------


def sac_reader(result):
    calls = []

    def read(path, name):
        calls.append((path, name))
        if isinstance(result, OSError):
            raise result
        return result

    read.calls = calls
    return read


def test_sac_missing_key_or_value_is_off():
    reader = sac_reader(None)
    assert smart_app_control_active(reader) is False
    assert reader.calls == [(SAC_KEY, SAC_VALUE)]


def test_sac_zero_is_off():
    assert smart_app_control_active(sac_reader((0, REG_DWORD))) is False


@pytest.mark.parametrize("value", [1, 2, 7])
def test_sac_any_non_zero_integer_is_on(value):
    assert smart_app_control_active(sac_reader((value, REG_DWORD))) is True


def test_sac_a_non_integer_value_is_on():
    assert smart_app_control_active(sac_reader(("0", REG_SZ))) is True


def test_sac_read_error_is_on_with_a_warning(caplog):
    with caplog.at_level(logging.WARNING, logger="budbattery.autostart"):
        assert smart_app_control_active(sac_reader(PermissionError("denied"))) is True
    assert any(r.levelno == logging.WARNING and "denied" in r.getMessage() for r in caplog.records)


# --- current_command -------------------------------------------------------------------------


def test_current_command_passes_the_sac_state_from_source(tmp_path, monkeypatch):
    (tmp_path / "budbattery.exe").write_bytes(b"")
    (tmp_path / "pythonw.exe").write_bytes(b"")
    monkeypatch.setattr(sys, "executable", str(tmp_path / "python.exe"))
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.setattr(autostart_module, "smart_app_control_active", lambda: False)
    assert current_command() == f'"{tmp_path / "budbattery.exe"}"'
    monkeypatch.setattr(autostart_module, "smart_app_control_active", lambda: True)
    assert current_command() == f'"{tmp_path / "pythonw.exe"}" -m budbattery'


def test_current_command_frozen_does_not_read_the_registry(tmp_path, monkeypatch):
    def fail():
        raise AssertionError("the registry must not be read when frozen")

    monkeypatch.setattr(sys, "executable", str(tmp_path / "budbattery.exe"))
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(autostart_module, "smart_app_control_active", fail)
    assert current_command() == f'"{tmp_path / "budbattery.exe"}"'


# --- enabled ---------------------------------------------------------------------------------


def test_no_run_value_is_off(autostart):
    assert autostart.enabled() is False


def test_run_value_without_approval_is_on(autostart, registry):
    registry.values[(RUN_KEY, VALUE_NAME)] = (COMMAND, REG_SZ)
    assert autostart.enabled() is True


def test_approval_with_first_byte_3_is_off(autostart, registry):
    registry.values[(RUN_KEY, VALUE_NAME)] = (COMMAND, REG_SZ)
    approve(registry, 0x03)
    assert autostart.enabled() is False


def test_approval_with_first_byte_2_is_on(autostart, registry):
    registry.values[(RUN_KEY, VALUE_NAME)] = (COMMAND, REG_SZ)
    approve(registry, 0x02)
    assert autostart.enabled() is True


def test_empty_binary_approval_is_on(autostart, registry):
    registry.values[(RUN_KEY, VALUE_NAME)] = (COMMAND, REG_SZ)
    registry.values[(APPROVED_KEY, VALUE_NAME)] = (b"", REG_BINARY)
    assert autostart.enabled() is True


def test_non_binary_approval_is_on_with_a_debug_log(autostart, registry, caplog):
    registry.values[(RUN_KEY, VALUE_NAME)] = (COMMAND, REG_SZ)
    registry.values[(APPROVED_KEY, VALUE_NAME)] = (3, REG_DWORD)
    with caplog.at_level(logging.DEBUG, logger="budbattery.autostart"):
        assert autostart.enabled() is True
    assert any(r.levelno == logging.DEBUG for r in caplog.records)


def test_approval_without_a_run_value_is_off(autostart, registry):
    approve(registry, 0x02)
    assert autostart.enabled() is False


def test_a_foreign_command_still_shows_on(autostart, registry):
    registry.values[(RUN_KEY, VALUE_NAME)] = (r'"C:\other\budbattery.exe"', REG_SZ)
    assert autostart.enabled() is True


# --- enable and disable ----------------------------------------------------------------------


def test_enable_writes_the_command_and_clears_a_disabling_mark(autostart, registry):
    approve(registry, 0x03)
    autostart.enable()
    assert registry.values[(RUN_KEY, VALUE_NAME)] == (COMMAND, REG_SZ)
    assert (APPROVED_KEY, VALUE_NAME) not in registry.values
    assert autostart.enabled() is True


def test_enable_replaces_an_older_command(autostart, registry):
    registry.values[(RUN_KEY, VALUE_NAME)] = (r'"C:\old\budbattery.exe"', REG_SZ)
    autostart.enable()
    assert registry.values[(RUN_KEY, VALUE_NAME)][0] == COMMAND


def test_disable_deletes_both_values(autostart, registry):
    registry.values[(RUN_KEY, VALUE_NAME)] = (COMMAND, REG_SZ)
    approve(registry, 0x02)
    autostart.disable()
    assert registry.values == {}
    assert autostart.enabled() is False


def test_disable_is_quiet_when_nothing_exists(autostart, registry):
    autostart.disable()
    assert registry.values == {}


def test_other_values_are_left_alone(autostart, registry):
    registry.values[(RUN_KEY, "other")] = ("x", REG_SZ)
    autostart.enable()
    autostart.disable()
    assert registry.values == {(RUN_KEY, "other"): ("x", REG_SZ)}


# --- errors ----------------------------------------------------------------------------------


@pytest.mark.parametrize("action", ["enabled", "enable", "disable"])
def test_an_os_error_becomes_an_autostart_error_and_is_logged(autostart, registry, caplog, action):
    registry.fail = PermissionError("access denied")
    with caplog.at_level(logging.ERROR, logger="budbattery.autostart"):
        with pytest.raises(AutostartError) as info:
            getattr(autostart, action)()
    assert isinstance(info.value.__cause__, PermissionError)
    assert any(r.levelno >= logging.ERROR for r in caplog.records)


def test_a_failing_command_factory_error_propagates_as_autostart_error(registry):
    def broken():
        raise AutostartError("no pythonw")

    with pytest.raises(AutostartError):
        Autostart(registry, broken).enable()
    assert registry.values == {}


def test_construction_and_enabled_write_nothing(registry):
    auto = Autostart(registry, lambda: COMMAND)
    auto.enabled()
    assert registry.writes == 0 and registry.values == {}
