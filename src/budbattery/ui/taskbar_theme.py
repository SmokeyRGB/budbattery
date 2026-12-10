"""Taskbar theme change notification (change 04, ADR 0021, design D6).

Windows tells the app when the personalisation key changes (`RegNotifyChangeKeyValue`); the
event is delivered to the UI thread by a `QWinEventNotifier`. No timer, no extra thread, no
window. The registry calls sit behind `Registration`, so tests drive the watcher with a fake.
"""

from __future__ import annotations

import ctypes
import logging
import sys
from collections.abc import Callable
from ctypes import wintypes
from typing import Protocol

from PySide6.QtCore import QObject, QWinEventNotifier, Signal
from shiboken6 import VoidPtr

from budbattery.ui.tray_icon import PERSONALIZE_KEY, taskbar_uses_light_theme

log = logging.getLogger(__name__)


class Registration(Protocol):
    def start(self, on_signal: Callable[[], None]) -> None:
        """Set up the notification and arm it once; raises `OSError` when Windows refuses."""

    def rearm(self) -> None:
        """Arm again (the registration is one-shot)."""

    def stop(self) -> None:
        """Release the event and the key."""


class WinRegistration:
    """`RegNotifyChangeKeyValue` on the personalisation key, signalled through an event."""

    def __init__(self) -> None:
        self._key: int | None = None
        self._event: int | None = None
        self._notifier: QWinEventNotifier | None = None
        self._on_signal: Callable[[], None] | None = None
        self._advapi: ctypes.WinDLL | None = None
        self._kernel: ctypes.WinDLL | None = None
        self._notify_filter = 0

    def start(self, on_signal: Callable[[], None]) -> None:
        if sys.platform != "win32":
            raise OSError("registry change notifications need Windows")
        import winreg  # Windows-only module; its constants are the SDK values (HKCU sign-extended)

        advapi = ctypes.WinDLL("advapi32", use_last_error=True)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        advapi.RegOpenKeyExW.argtypes = [
            ctypes.c_void_p,
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.POINTER(ctypes.c_void_p),
        ]
        advapi.RegOpenKeyExW.restype = ctypes.c_long
        advapi.RegNotifyChangeKeyValue.argtypes = [
            ctypes.c_void_p,
            wintypes.BOOL,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.BOOL,
        ]
        advapi.RegNotifyChangeKeyValue.restype = ctypes.c_long
        advapi.RegCloseKey.argtypes = [ctypes.c_void_p]
        advapi.RegCloseKey.restype = ctypes.c_long
        kernel.CreateEventW.argtypes = [
            ctypes.c_void_p,
            wintypes.BOOL,
            wintypes.BOOL,
            wintypes.LPCWSTR,
        ]
        kernel.CreateEventW.restype = ctypes.c_void_p
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel.CloseHandle.restype = wintypes.BOOL
        self._advapi, self._kernel = advapi, kernel
        self._notify_filter = winreg.REG_NOTIFY_CHANGE_LAST_SET

        key = ctypes.c_void_p()
        status = advapi.RegOpenKeyExW(
            winreg.HKEY_CURRENT_USER,
            PERSONALIZE_KEY,
            0,
            winreg.KEY_NOTIFY | winreg.KEY_QUERY_VALUE,
            ctypes.byref(key),
        )
        if status != 0:
            raise OSError(status, "RegOpenKeyExW failed")
        self._key = key.value
        event = kernel.CreateEventW(None, False, False, None)  # auto-reset
        if not event:
            self.stop()
            raise ctypes.WinError(ctypes.get_last_error())
        self._event = event
        try:
            self.rearm()
        except OSError:
            self.stop()
            raise
        self._on_signal = on_signal
        try:
            # PySide6 6.12.1 rejects a plain int for the handle; a VoidPtr works (2026-12-10).
            self._notifier = QWinEventNotifier(VoidPtr(event))
            self._notifier.activated.connect(self._activated)
            self._notifier.setEnabled(True)
        except Exception as exc:
            self.stop()
            raise OSError(f"cannot watch the taskbar theme event: {exc!r}") from exc

    def _activated(self) -> None:  # no parameter: PySide6 cannot convert the HANDLE argument
        if self._notifier is not None:
            self._notifier.setEnabled(True)  # wait for the next signal, whatever Qt did
        if self._on_signal is not None:
            self._on_signal()

    def rearm(self) -> None:
        if self._advapi is None or self._key is None or self._event is None:
            raise OSError("registration is not started")
        status = self._advapi.RegNotifyChangeKeyValue(
            self._key, False, self._notify_filter, self._event, True
        )
        if status != 0:
            raise OSError(status, "RegNotifyChangeKeyValue failed")

    def stop(self) -> None:
        if self._notifier is not None:
            self._notifier.setEnabled(False)
            self._notifier.deleteLater()
            self._notifier = None
        self._on_signal = None
        if self._kernel is not None and self._event is not None:
            self._kernel.CloseHandle(self._event)
        self._event = None
        if self._advapi is not None and self._key is not None:
            self._advapi.RegCloseKey(self._key)
        self._key = None


class TaskbarThemeWatcher(QObject):
    """Emits `notified(light)` with the value read on every change notification of the
    personalisation key; inactive without Windows."""

    notified = Signal(bool)

    def __init__(
        self,
        registration: Registration | None = None,
        reader: Callable[[], bool] = taskbar_uses_light_theme,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._registration = registration or WinRegistration()
        self._reader = reader
        self._active = False

    @property
    def active(self) -> bool:
        return self._active

    def start(self) -> None:
        """Set up the notification (UI thread); on failure log one warning and stay inactive."""
        try:
            self._registration.start(self._on_signal)
        except OSError as exc:
            log.warning(
                "taskbar theme notifications unavailable (%s); re-reading the theme every poll",
                exc,
            )
            return
        self._active = True

    def _on_signal(self) -> None:
        try:
            self._registration.rearm()  # first, so a change during the read is not lost
        except OSError as exc:
            log.warning("could not re-arm the taskbar theme notification: %s", exc)
        light = self._reader()
        self.notified.emit(light)

    def stop(self) -> None:
        if self._active:
            self._registration.stop()
        self._active = False
