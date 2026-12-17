"""Settings window: poll interval, "Start with Windows" and appearance (change 10, design D9).

The controller sits on `FramedWindowController` (the frame and its placement) and holds the
values the window shows. Choices apply at once: `pollIntervalChosen` and `appearanceChosen` leave
only when the value changes, and the app wires them (the poller, the footer, the theme, saving).
"Start with Windows" is never stored here: it is read from the registry through `Autostart` each
time the window opens, and read back after every change, so the toggle shows what Windows will do.
"""

from __future__ import annotations

import dataclasses
import logging
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QCoreApplication, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtQml import QQmlEngine

from budbattery.autostart import Autostart, AutostartError
from budbattery.config import APPEARANCES, POLL_INTERVALS_S, Settings
from budbattery.ui.framed_window import FramedWindowController
from budbattery.ui.text import fill

log = logging.getLogger(__name__)

QML_FILE = Path(__file__).resolve().parent / "qml" / "SettingsWindow.qml"


def notices_file() -> Path:
    """The third-party notices file: next to the exe when packaged, in `packaging/` from source.

    Change 11, design D11.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / "THIRD-PARTY-NOTICES.txt"
    return Path(__file__).resolve().parents[3] / "packaging" / "THIRD-PARTY-NOTICES.txt"


def open_in_default_program(path: Path) -> bool:
    """Open a file in the program Windows uses for it; False when that did not work."""
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def _poll_choices() -> list[dict[str, Any]]:
    template = QCoreApplication.translate("SettingsWindow", "%1 s")
    return [{"value": s, "label": fill(template, str(s))} for s in POLL_INTERVALS_S]


def _appearance_label(appearance: str) -> str:
    if appearance == "light":
        return QCoreApplication.translate("SettingsWindow", "Light")
    if appearance == "dark":
        return QCoreApplication.translate("SettingsWindow", "Dark")
    return QCoreApplication.translate("SettingsWindow", "System")


def _appearance_choices() -> list[dict[str, Any]]:
    return [{"value": a, "label": _appearance_label(a)} for a in APPEARANCES]


class SettingsWindowController(FramedWindowController):
    """The Settings window's state. `engine` is the app's QML engine or a callable returning it."""

    window_label = "Settings window"

    pollIntervalChosen = Signal(int)  # noqa: N815 (QML name)
    appearanceChosen = Signal(str)  # noqa: N815

    pollIntervalSChanged = Signal()  # noqa: N815
    appearanceChanged = Signal()  # noqa: N815
    autostartOnChanged = Signal()  # noqa: N815
    autostartNoteChanged = Signal()  # noqa: N815
    licencesNoteChanged = Signal()  # noqa: N815

    def __init__(
        self,
        engine: QQmlEngine | Callable[[], QQmlEngine],
        autostart: Autostart,
        settings: Settings,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(engine, parent)
        self._autostart = autostart
        self._settings = settings
        self._autostart_on = False
        self._autostart_note = ""
        self._licences_note = ""

    # --- properties for QML ---

    def _get_poll_interval_s(self) -> int:
        return self._settings.poll_interval_s

    def _get_appearance(self) -> str:
        return self._settings.appearance

    def _get_autostart_on(self) -> bool:
        return self._autostart_on

    def _get_autostart_note(self) -> str:
        return self._autostart_note

    def _get_licences_note(self) -> str:
        return self._licences_note

    def _get_poll_choices(self) -> list[dict[str, Any]]:
        return _poll_choices()

    def _get_appearance_choices(self) -> list[dict[str, Any]]:
        return _appearance_choices()

    pollIntervalS = Property(int, _get_poll_interval_s, notify=pollIntervalSChanged)  # noqa: N815
    appearance = Property(str, _get_appearance, notify=appearanceChanged)
    autostartOn = Property(bool, _get_autostart_on, notify=autostartOnChanged)  # noqa: N815
    autostartNote = Property(str, _get_autostart_note, notify=autostartNoteChanged)  # noqa: N815
    licencesNote = Property(str, _get_licences_note, notify=licencesNoteChanged)  # noqa: N815
    pollChoices = Property("QVariantList", _get_poll_choices, constant=True)  # noqa: N815
    appearanceChoices = Property("QVariantList", _get_appearance_choices, constant=True)  # noqa: N815

    @property
    def settings(self) -> Settings:
        """The settings as chosen so far; the app saves this."""
        return self._settings

    # --- the window ---

    @Slot()
    def open(self) -> None:
        self._read_autostart()
        super().open()

    def _on_hidden(self) -> None:
        self._set_note("")
        self._set_licences_note("")

    # --- choices ---

    @Slot(int)
    def choosePollInterval(self, seconds: int) -> None:  # noqa: N802 (QML name)
        if seconds not in POLL_INTERVALS_S:
            log.warning("poll interval %r is not one of %s; ignored", seconds, POLL_INTERVALS_S)
            return
        if seconds == self._settings.poll_interval_s:
            return
        self._settings = dataclasses.replace(self._settings, poll_interval_s=seconds)
        self.pollIntervalSChanged.emit()
        self.pollIntervalChosen.emit(seconds)

    @Slot(str)
    def chooseAppearance(self, appearance: str) -> None:  # noqa: N802
        if appearance not in APPEARANCES:
            log.warning("appearance %r is not one of %s; ignored", appearance, APPEARANCES)
            return
        if appearance == self._settings.appearance:
            return
        self._settings = dataclasses.replace(self._settings, appearance=appearance)
        self.appearanceChanged.emit()
        self.appearanceChosen.emit(appearance)

    @Slot(bool)
    def setAutostart(self, on: bool) -> None:  # noqa: N802
        self._set_note("")
        failed = False
        try:
            if on:
                self._autostart.enable()
            else:
                self._autostart.disable()
        except AutostartError:
            log.warning("could not change the startup setting", exc_info=True)
            failed = True
        if not self._read_autostart() or failed:
            self._set_note(_error_note())

    @Slot()
    def openLicences(self) -> None:  # noqa: N802
        path = notices_file()
        if not path.is_file():
            log.warning("third-party notices not found: %s", path)
            self._set_licences_note(_licences_error())
        elif not open_in_default_program(path):
            log.warning("third-party notices could not be opened: %s", path)
            self._set_licences_note(_licences_error())
        else:
            self._set_licences_note("")

    # --- the registry state ---

    def _read_autostart(self) -> bool:
        """Show the state Windows has; False when it cannot be read (then off)."""
        try:
            state, ok = self._autostart.enabled(), True
        except AutostartError:
            log.warning("could not read the startup setting", exc_info=True)
            state, ok = False, False
        self._set_autostart_on(state)
        if not ok:
            self._set_note(_error_note())
        return ok

    def _set_autostart_on(self, on: bool) -> None:
        if on != self._autostart_on:
            self._autostart_on = on
            self.autostartOnChanged.emit()

    def _set_note(self, note: str) -> None:
        if note != self._autostart_note:
            self._autostart_note = note
            self.autostartNoteChanged.emit()

    def _set_licences_note(self, note: str) -> None:
        if note != self._licences_note:
            self._licences_note = note
            self.licencesNoteChanged.emit()

    # --- the controller's frame ---

    def _qml_file(self) -> Path:
        return QML_FILE


def _error_note() -> str:
    return QCoreApplication.translate("SettingsWindow", "Could not change the startup setting.")


def _licences_error() -> str:
    return QCoreApplication.translate("SettingsWindow", "The licence file could not be opened.")
