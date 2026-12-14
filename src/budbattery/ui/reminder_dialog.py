"""Reminder dialog: the offers (pure) and the controller that bridges it to QML (change 08, D5, D6).

The dialog is a QML `Window` created on first use in the app's engine. It never takes the keyboard
focus when it appears; `activateForKeyboard` gives it focus after the user clicks into it.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

import shiboken6
from PySide6.QtCore import Property, QCoreApplication, QObject, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine

from budbattery.reminders import Reminder
from budbattery.service import DeviceEntry, Snapshot, TrackedState
from budbattery.ui import tokens
from budbattery.ui.reminder_actions import reminder_text
from budbattery.ui.text import fill
from budbattery.ui.theme import assets_dir

log = logging.getLogger(__name__)

MINUTE_CHOICES = (1, 2, 5, 10, 15)
LEVEL_STEPS = (10, 20, 30)  # level choices: the live level minus each step
QML_FILE = Path(__file__).resolve().parent / "qml" / "ReminderDialog.qml"
MODE_MINUTES = "minutes"
MODE_LEVELS = "levels"


def offers_minutes(reminder: Reminder, tracked: DeviceEntry | None) -> bool:
    """Minute choices need the reminder's device to be the tracked one and connected."""
    return tracked is not None and tracked.mac == reminder.mac and tracked.connected


def level_choices(reminder: Reminder, tracked: DeviceEntry | None, live: int) -> tuple[int, ...]:
    """The live level minus 10, 20 and 30 (descending), each above `reminder.floor` and at least 1.

    `live` is the lowest live level seen while the dialog is open. Empty if minutes are not offered.
    """
    if not offers_minutes(reminder, tracked):
        return ()
    base = min(reminder.level, live)
    return tuple(t for t in (base - s for s in LEVEL_STEPS) if t > reminder.floor and t >= 1)


def lowered_live(live: int, reminder: Reminder, snapshot: Snapshot) -> int:
    """`live` lowered by a snapshot that holds a live level (S1) of the reminder's device.

    It is never raised: a charge drops the follow-up anyway (ADR 0025). S2, S4 and the rest keep it.
    """
    tracked = snapshot.tracked
    if (
        snapshot.state is TrackedState.LIVE
        and tracked is not None
        and tracked.mac == reminder.mac
        and tracked.battery is not None
    ):
        return min(live, tracked.battery)
    return live


class ReminderDialogController(QObject):
    """Owns the dialog window and its state: content, the two steps, the offers and the answers.

    `engine` is the app's QML engine, or a zero-argument callable that returns it. The window is
    created on the first `show`.
    """

    contentChanged = Signal()
    offersChanged = Signal()
    stepChanged = Signal()
    remindAgainRequested = Signal(object, int)  # (reminder, level)
    remindAfterRequested = Signal(object, int)  # (reminder, minutes)

    def __init__(
        self, engine: QQmlEngine | Callable[[], QQmlEngine], parent: QObject | None = None
    ) -> None:
        super().__init__(parent)
        self._engine = engine
        self._window: QObject | None = None
        self._component: QQmlComponent | None = None
        self._closed = False
        self._reminder: Reminder | None = None
        self._name = ""
        self._live = 0
        self._tracked: DeviceEntry | None = None  # from the last snapshot, also while hidden
        self._choosing = False
        self._mode = MODE_MINUTES
        self._offers: tuple[bool, tuple[int, ...]] = (False, ())

    # --- properties for QML ---

    def _get_device_name(self) -> str:
        return self._name

    def _get_level(self) -> int:
        return self._reminder.level if self._reminder is not None else 0

    def _get_level_text(self) -> str:
        return fill(QCoreApplication.translate("ReminderDialog", "%1%"), str(self._get_level()))

    def _get_status(self) -> str:
        return tokens.level_status(self._get_level(), True).value

    def _get_reminder_text(self) -> str:
        return reminder_text(self._reminder) if self._reminder is not None else ""

    def _get_offer_minutes(self) -> bool:
        reminder = self._reminder
        return reminder is not None and offers_minutes(reminder, self._tracked)

    def _get_level_choices(self) -> list[int]:
        reminder = self._reminder
        if reminder is None:
            return []
        return list(level_choices(reminder, self._tracked, self._live))

    def _get_show_mode_switch(self) -> bool:
        return self._get_offer_minutes()

    def _get_levels_offered(self) -> bool:
        return bool(self._get_level_choices())

    def _get_minute_choices(self) -> list[int]:
        return list(MINUTE_CHOICES)

    def _get_choosing(self) -> bool:
        return self._choosing

    def _get_mode(self) -> str:
        return self._mode

    deviceName = Property(str, _get_device_name, notify=contentChanged)  # noqa: N815 (QML name)
    level = Property(int, _get_level, notify=contentChanged)
    levelText = Property(str, _get_level_text, notify=contentChanged)  # noqa: N815
    status = Property(str, _get_status, notify=contentChanged)
    reminderText = Property(str, _get_reminder_text, notify=contentChanged)  # noqa: N815
    offerMinutes = Property(bool, _get_offer_minutes, notify=offersChanged)  # noqa: N815
    levelChoices = Property("QVariantList", _get_level_choices, notify=offersChanged)  # noqa: N815
    showModeSwitch = Property(bool, _get_show_mode_switch, notify=offersChanged)  # noqa: N815
    levelsOffered = Property(bool, _get_levels_offered, notify=offersChanged)  # noqa: N815
    minuteChoices = Property("QVariantList", _get_minute_choices, constant=True)  # noqa: N815
    choosing = Property(bool, _get_choosing, notify=stepChanged)
    mode = Property(str, _get_mode, notify=stepChanged)

    # --- inputs ---

    def show(self, reminder: Reminder, name: str) -> None:
        """The dialog handler of `ReminderActions`. A second call replaces the open content."""
        window = self._ensure_window()
        if window is None:
            return
        self._reminder = reminder
        self._name = name
        self._live = reminder.level
        self._choosing = False
        self._mode = MODE_MINUTES if self._get_offer_minutes() else MODE_LEVELS
        self._offers = (self._get_offer_minutes(), tuple(self._get_level_choices()))
        self.contentChanged.emit()
        self.offersChanged.emit()
        self.stepChanged.emit()
        if not window.isVisible():
            self._centre(window)
            window.show()  # the flags carry WindowDoesNotAcceptFocus: no activation

    @Slot(object)
    def on_snapshot(self, snapshot: Snapshot) -> None:
        self._tracked = snapshot.tracked
        reminder = self._reminder
        if reminder is None:
            return
        self._live = lowered_live(self._live, reminder, snapshot)
        self._refresh_offers()
        if not self._choosing:
            return
        if not self._get_offer_minutes():
            self._back_to_first_step()
        elif self._mode == MODE_LEVELS and not self._get_level_choices():
            self._set_mode(MODE_MINUTES)

    # --- slots for QML ---

    @Slot()
    def openChoices(self) -> None:  # noqa: N802 (QML name)
        if self._reminder is None or not self._get_offer_minutes():
            return
        self._mode = MODE_MINUTES
        self._choosing = True
        self.stepChanged.emit()

    @Slot()
    def back(self) -> None:
        self._back_to_first_step()

    @Slot(str)
    def setMode(self, mode: str) -> None:  # noqa: N802
        if mode == MODE_LEVELS and not self._get_level_choices():
            log.warning("ignoring the level mode: no level choice is offered")
            return
        if mode == MODE_MINUTES and not self._get_offer_minutes():
            log.warning("ignoring the minute mode: it is not offered")
            return
        if mode not in (MODE_MINUTES, MODE_LEVELS):
            log.warning("ignoring unknown remind-again mode %r", mode)
            return
        self._set_mode(mode)

    @Slot(int)
    def chooseMinutes(self, minutes: int) -> None:  # noqa: N802
        reminder = self._reminder
        if reminder is None or not self._get_offer_minutes() or minutes not in MINUTE_CHOICES:
            log.warning("ignoring remind-again after %s min: it is not offered", minutes)
            return
        self._hide()
        self.remindAfterRequested.emit(reminder, minutes)

    @Slot(int)
    def chooseLevel(self, level: int) -> None:  # noqa: N802
        reminder = self._reminder
        if reminder is None or level not in self._get_level_choices():
            log.warning("ignoring remind-again at %s%%: it is not offered", level)
            return
        self._hide()
        self.remindAgainRequested.emit(reminder, level)

    @Slot()
    def gotIt(self) -> None:  # noqa: N802
        self._hide()

    @Slot()
    def activateForKeyboard(self) -> None:  # noqa: N802
        """The user clicked into the dialog: let it take the keyboard focus from now on."""
        window = self._window
        if window is None or not window.isVisible():
            return
        flags = window.flags()
        if flags & Qt.WindowType.WindowDoesNotAcceptFocus:
            window.setFlags(flags & ~Qt.WindowType.WindowDoesNotAcceptFocus)
        window.requestActivate()

    def close(self) -> None:
        """Shutdown: hide the window and delete it, emitting nothing. `show` does nothing after."""
        self._closed = True
        window, self._window = self._window, None
        self._reminder = None
        if window is not None and shiboken6.isValid(window):
            window.hide()
            shiboken6.delete(window)
        # release the engine and the component: nothing may keep the app's QML engine alive
        self._component = None
        self._engine = None

    @property
    def window(self) -> QObject | None:
        return self._window

    # --- internals ---

    def _refresh_offers(self) -> None:
        """Emit `offersChanged` only when an offer changed: a new model would rebuild the
        choice buttons and drop the keyboard focus."""
        offers = (self._get_offer_minutes(), tuple(self._get_level_choices()))
        if offers != self._offers:
            self._offers = offers
            self.offersChanged.emit()

    def _set_mode(self, mode: str) -> None:
        if mode != self._mode:
            self._mode = mode
            self.stepChanged.emit()

    def _back_to_first_step(self) -> None:
        if self._choosing:
            self._choosing = False
            self.stepChanged.emit()

    def _hide(self) -> None:
        self._reminder = None
        self._choosing = False
        self._mode = MODE_MINUTES
        window = self._window
        if window is not None:
            window.hide()
        self._offers = (False, ())
        self.stepChanged.emit()
        self.offersChanged.emit()

    def _on_visible_changed(self, visible: bool) -> None:
        window = self._window
        if not visible and window is not None:
            # The next appearance must not take focus again, even after a click enabled it.
            window.setFlags(window.flags() | Qt.WindowType.WindowDoesNotAcceptFocus)

    def _centre(self, window: QObject) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        window.setPosition(
            avail.x() + (avail.width() - window.width()) // 2,
            avail.y() + (avail.height() - window.height()) // 2,
        )

    def _recentre(self) -> None:
        window = self._window
        if window is not None and window.isVisible():
            self._centre(window)

    def _ensure_window(self) -> QObject | None:
        if self._closed:
            return None
        if self._window is not None:
            return self._window
        engine = self._engine() if callable(self._engine) else self._engine
        if engine is None:
            log.error("the QML engine is gone; the reminder dialog is unavailable")
            return None
        context = engine.rootContext()
        if context.contextProperty("assetsUrl") is None:  # the popup sets it too
            context.setContextProperty("assetsUrl", QUrl.fromLocalFile(str(assets_dir())))
        component = QQmlComponent(engine, QUrl.fromLocalFile(str(QML_FILE)))
        window = component.createWithInitialProperties({"controller": self})
        if window is None:
            for error in component.errors():
                log.error("ReminderDialog.qml: %s", error.toString())
            log.error("ReminderDialog.qml failed to load; the reminder dialog is unavailable")
            return None
        self._component = component  # the window's context lives as long as the component
        self._window = window
        window.visibleChanged.connect(self._on_visible_changed)
        window.heightChanged.connect(self._recentre)
        return window
