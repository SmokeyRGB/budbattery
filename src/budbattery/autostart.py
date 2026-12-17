"""Start with Windows: the per-user Run value and Task Manager's disabled mark (change 10).

Qt-free. Design D4 (module and registry protocol), D5 (the StartupApproved rule), D6 (the Run
value is never rewritten at start). Only ``HKEY_CURRENT_USER`` is written; the one machine-key
access is the read-only Smart App Control check.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

log = logging.getLogger(__name__)

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
VALUE_NAME = "budbattery"
SAC_KEY = r"SYSTEM\CurrentControlSet\Control\CI\Policy"
SAC_VALUE = "VerifiedAndReputablePolicyState"
REG_BINARY = 3  # winreg.REG_BINARY, fixed here so the module and its tests need no winreg


class AutostartError(Exception):
    """The startup entry cannot be read, written or built."""


def startup_command(frozen: bool, executable: Path, smart_app_control: bool) -> str:
    """The command that starts this copy without a console window (D4).

    Packaged: the quoted executable. From source: the ``budbattery.exe`` GUI-script launcher next
    to the interpreter when it exists and Smart App Control is off (Task Manager then lists it by
    file name, not as "Python"); otherwise the signed ``pythonw.exe`` next to the interpreter with
    ``-m budbattery``, which raises AutostartError when that file does not exist."""
    if frozen:
        return f'"{executable}"'
    launcher = executable.with_name("budbattery.exe")
    if launcher.exists() and not smart_app_control:
        return f'"{launcher}"'
    pythonw = executable.with_name("pythonw.exe")
    if not pythonw.exists():
        raise AutostartError(f"{pythonw} does not exist; cannot start without a console window")
    return f'"{pythonw}" -m budbattery'


def _read_hklm(path: str, name: str) -> tuple[object, int] | None:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0, winreg.KEY_READ) as key:
            value, kind = winreg.QueryValueEx(key, name)
    except FileNotFoundError:
        return None
    return value, kind


def smart_app_control_active(
    read: Callable[[str, str], tuple[object, int] | None] | None = None,
) -> bool:
    """True when Smart App Control may block an unsigned launcher (design D4).

    Reads ``HKLM\\SYSTEM\\CurrentControlSet\\Control\\CI\\Policy`` value
    ``VerifiedAndReputablePolicyState`` read-only. A missing key or value (Windows 10) or the
    integer 0 is off; any other value is on, and so is a read error (the safe side). The 0/1/2
    mapping is unverified on Windows 11."""
    reader = read or _read_hklm
    try:
        found = reader(SAC_KEY, SAC_VALUE)
    except OSError as exc:
        log.warning("cannot read the Smart App Control state; treating it as on: %s", exc)
        return True
    if found is None:
        return False
    value = found[0]
    return not (isinstance(value, int) and value == 0)


def current_command() -> str:
    """`startup_command` for the running interpreter or packaged executable."""
    frozen = bool(getattr(sys, "frozen", False))
    sac = False if frozen else smart_app_control_active()
    return startup_command(frozen, Path(sys.executable), sac)


class Registry(Protocol):
    def read(self, path: str, name: str) -> tuple[object, int] | None:
        """The value and its registry type, or None when the key or value is missing."""
        ...

    def write_string(self, path: str, name: str, value: str) -> None: ...

    def delete(self, path: str, name: str) -> None:
        """Delete a value; a missing key or value is not an error."""
        ...


class WinRegistry:
    """`Registry` on ``HKEY_CURRENT_USER`` through `winreg` (imported when used)."""

    def read(self, path: str, name: str) -> tuple[object, int] | None:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
                value, kind = winreg.QueryValueEx(key, name)
        except FileNotFoundError:
            return None
        return value, kind

    def write_string(self, path: str, name: str, value: str) -> None:
        import winreg

        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)

    def delete(self, path: str, name: str) -> None:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, name)
        except FileNotFoundError:
            pass


class Autostart:
    """The "Start with Windows" entry. State is read from the registry each time (D4, D5)."""

    def __init__(self, registry: Registry, command_factory: Callable[[], str]) -> None:
        self._registry = registry
        self._command_factory = command_factory

    def enabled(self) -> bool:
        """True when the Run value exists and Task Manager has not disabled it."""
        try:
            if self._registry.read(RUN_KEY, VALUE_NAME) is None:
                return False
            return not self._disabled_by_task_manager()
        except OSError as exc:
            log.exception("cannot read the startup entry")
            raise AutostartError("cannot read the startup entry") from exc

    def _disabled_by_task_manager(self) -> bool:
        approval = self._registry.read(APPROVED_KEY, VALUE_NAME)
        if approval is None:
            return False
        value, kind = approval
        if kind != REG_BINARY or not isinstance(value, bytes):
            log.debug("StartupApproved value is not binary (type %r); treating it as enabled", kind)
            return False
        return bool(value) and value[0] % 2 == 1

    def enable(self) -> None:
        """Write the Run value with the current command, then clear Task Manager's mark."""
        try:
            command = self._command_factory()
            self._registry.write_string(RUN_KEY, VALUE_NAME, command)
            self._registry.delete(APPROVED_KEY, VALUE_NAME)
        except OSError as exc:
            log.exception("cannot enable the startup entry")
            raise AutostartError("cannot enable the startup entry") from exc

    def disable(self) -> None:
        """Delete the Run value and Task Manager's mark; missing values are fine."""
        try:
            self._registry.delete(RUN_KEY, VALUE_NAME)
            self._registry.delete(APPROVED_KEY, VALUE_NAME)
        except OSError as exc:
            log.exception("cannot disable the startup entry")
            raise AutostartError("cannot disable the startup entry") from exc
