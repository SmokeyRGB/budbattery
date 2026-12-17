"""Popup window: position next to the tray, and the controller that bridges it to QML."""

from __future__ import annotations

import ctypes
import logging
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from PySide6.QtCore import (
    Q_ARG,
    Property,
    QMetaObject,
    QObject,
    QPoint,
    QRect,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine, QQmlEngine, qmlRegisterSingletonType

from budbattery.service import Snapshot
from budbattery.ui import tokens
from budbattery.ui.popup_view import popup_view, view_to_dict

logger = logging.getLogger(__name__)

REOPEN_GUARD_S = 0.3  # without an icon position: a click this soon after a focus loss is ignored
SWALLOW_S = 2.0  # a focus loss over the icon: its click (however long held) is ignored this long
# The taskbar's largest thickness on Windows 10/11 at 250% scaling with large icons is well below
# this. A larger estimate means the icon is not on the taskbar (e.g. in the overflow flyout).
MAX_TASKBAR_PX = 200
QML_FILE = Path(__file__).resolve().parent / "qml" / "Popup.qml"


VK_LBUTTON = 0x01
VK_RBUTTON = 0x02
SM_SWAPBUTTON = 23


def _left_button_down() -> bool:
    """Is the primary (normally left) mouse button physically down? Any failure gives False."""
    try:
        if sys.platform == "win32":
            user32 = ctypes.windll.user32
            key = VK_RBUTTON if user32.GetSystemMetrics(SM_SWAPBUTTON) else VK_LBUTTON
            return bool(user32.GetAsyncKeyState(key) & 0x8000)
        return bool(QGuiApplication.mouseButtons() & Qt.MouseButton.LeftButton)
    except Exception:  # a missing API or a ctypes failure: no swallow
        return False


def has_position(rect: QRect) -> bool:
    """A tray rectangle is placed unless it is empty or 1x1 (Explorer rebuilding the tray)."""
    return rect.width() > 1 and rect.height() > 1


def taskbar_side(tray: QRect, avail: QRect, full: QRect) -> str:
    """The screen edge the taskbar sits on: "bottom", "top", "left", "right" or "unknown".

    A work area smaller than the screen on exactly one side names the side. An auto-hidden
    taskbar leaves them equal, so the edge nearest to the tray icon is taken.
    """
    differing = [
        side
        for side, differs in (
            ("left", avail.left() > full.left()),
            ("right", avail.right() < full.right()),
            ("top", avail.top() > full.top()),
            ("bottom", avail.bottom() < full.bottom()),
        )
        if differs
    ]
    if len(differing) == 1:
        return differing[0]
    if not has_position(tray):
        return "unknown"
    distances = (
        ("bottom", full.bottom() - tray.bottom()),
        ("top", tray.top() - full.top()),
        ("left", tray.left() - full.left()),
        ("right", full.right() - tray.right()),
    )
    return min(distances, key=lambda item: item[1])[0]  # min keeps the first: ties go to bottom


def effective_work_area(tray: QRect, avail: QRect, full: QRect) -> QRect:
    """The work area the popup must stay inside.

    With an auto-hidden taskbar `avail` equals `full`, so the popup would sit under the taskbar
    when it shows. The thickness is estimated as twice the tray icon's distance to the edge
    plus its own extent, and cut from that side. The estimate is only trusted when the icon lies
    fully inside the screen and the thickness is at most `MAX_TASKBAR_PX`; otherwise `avail`
    is returned unchanged.
    """
    if not has_position(tray) or avail != full or not full.contains(tray):
        return avail
    side = taskbar_side(tray, avail, full)
    if side == "bottom":
        t = 2 * (full.bottom() - tray.bottom()) + tray.height()
    elif side == "top":
        t = 2 * (tray.top() - full.top()) + tray.height()
    elif side == "left":
        t = 2 * (tray.left() - full.left()) + tray.width()
    else:
        t = 2 * (full.right() - tray.right()) + tray.width()
    if not 0 <= t <= MAX_TASKBAR_PX:
        return avail
    if side == "bottom":
        return avail.adjusted(0, 0, 0, -t)
    if side == "top":
        return avail.adjusted(0, t, 0, 0)
    if side == "left":
        return avail.adjusted(t, 0, 0, 0)
    return avail.adjusted(0, 0, -t, 0)


def popup_position(
    tray: QRect, avail: QRect, full: QRect, width: int, height: int, margin: int, gap: int
) -> tuple[int, int]:
    """Window position that puts the visible card `gap` px from the tray side, then clamped."""
    side = taskbar_side(tray, avail, full)
    area = effective_work_area(tray, avail, full)
    right = area.right() + 1 - gap - width + margin
    bottom = area.bottom() + 1 - gap - height + margin
    if not has_position(tray):  # no icon position: the corner next to the taskbar
        x = area.left() + gap - margin if side == "left" else right
        y = area.top() + gap - margin if side == "top" else bottom
    elif side == "left":
        x = area.left() + gap - margin
        y = tray.bottom() + 1 - height + margin
    elif side == "right":
        x = right
        y = tray.bottom() + 1 - height + margin
    elif side == "top":
        x = tray.right() + 1 - width + margin
        y = area.top() + gap - margin
    else:
        x = tray.right() + 1 - width + margin
        y = bottom
    x = max(area.left() - margin, min(x, area.right() + 1 - width + margin))
    y = max(area.top() - margin, min(y, area.bottom() + 1 - height + margin))
    return x, y


def max_popup_height(avail: QRect, margin: int, gap: int) -> int:
    """Tallest window: the visible card fits the work area minus `gap` on each side.

    `avail` is the effective work area (`effective_work_area`). The window also holds the
    shadow `margin` on both sides.
    """
    return avail.height() - 2 * gap + 2 * margin


class PopupController(QObject):
    """Owns the popup window, its view (a `QVariantMap` for QML), the ticker and the guard."""

    viewChanged = Signal()
    countsChanged = Signal()
    refreshRequested = Signal()
    quitRequested = Signal()
    trackRequested = Signal(str)
    remindersRequested = Signal()
    settingsRequested = Signal()

    def __init__(
        self,
        *,
        interval_s: int,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        tray_geometry: Callable[[], QRect] = lambda: QRect(),
        cursor_pos: Callable[[], QPoint] = QCursor.pos,
        left_button_down: Callable[[], bool] = _left_button_down,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._left_button_down = left_button_down
        self._interval_s = interval_s
        self._clock = clock
        self._tray_geometry = tray_geometry
        self._cursor_pos = cursor_pos
        self._snapshot: Snapshot | None = None
        self._failing = False
        self._pending_track: str | None = None  # selection sent, not yet seen in a snapshot
        self._window: QObject | None = None
        self._open_pending = False  # open() arrived before the QML had loaded
        self._anchor: tuple[QRect, QRect, QRect, int, int] | None = None
        self._last_hide = float("-inf")
        self._swallow_until = float("-inf")
        self._ticker = QTimer(self)
        self._ticker.setInterval(1000)
        self._ticker.timeout.connect(self._tick)
        self._view = self._build()

    # --- view ---

    def _build(self) -> dict:
        return view_to_dict(
            popup_view(
                self._snapshot,
                failing=self._failing,
                now=self._clock(),
                interval_s=self._interval_s,
            )
        )

    def _rebuild(self) -> None:
        new = self._build()
        old, self._view = self._view, new
        if new == old:
            return
        self.viewChanged.emit()
        # The Repeaters' models are only counts, notified only when a count changes: a model
        # replaced every second would recreate the delegates and reset the list's scroll position.
        if (len(new["connectedRows"]), len(new["notConnectedRows"])) != (
            len(old["connectedRows"]),
            len(old["notConnectedRows"]),
        ):
            self.countsChanged.emit()

    def _get_view(self) -> dict:
        return self._view

    def _get_connected_count(self) -> int:
        return len(self._view["connectedRows"])

    def _get_not_connected_count(self) -> int:
        return len(self._view["notConnectedRows"])

    view = Property("QVariantMap", _get_view, notify=viewChanged)
    connectedCount = Property(int, _get_connected_count, notify=countsChanged)
    notConnectedCount = Property(int, _get_not_connected_count, notify=countsChanged)

    @Slot(object)
    def on_snapshot(self, snapshot: Snapshot) -> None:
        self._snapshot = snapshot
        if self._pending_track in snapshot.tracked_macs:
            self._pending_track = None
        self._failing = False
        self._rebuild()

    @Slot()
    def on_poll_failed(self) -> None:
        self._failing = True
        self._rebuild()

    @Slot()
    def _tick(self) -> None:
        self._rebuild()

    # --- slots for QML ---

    @Slot()
    def refresh(self) -> None:
        self.refreshRequested.emit()

    @Slot(str)
    def track(self, mac: str) -> None:
        """A row was activated: ask to track `mac` if it is a listed device other than the
        tracked one (change 06, design D2)."""
        snapshot = self._snapshot
        if snapshot is None or mac not in {d.mac for d in snapshot.devices}:
            logger.debug("ignoring a selection of an unlisted device")
            return
        current = self._pending_track or next(iter(snapshot.tracked_macs), None)
        if mac == current:
            return
        self._pending_track = mac
        self.trackRequested.emit(mac)

    @Slot()
    def remind(self) -> None:
        """The card's Reminders button: close the popup, then ask for the Reminders window.

        The popup closes first, so the window that takes the focus does not start a focus-loss
        dismissal of its own (change 09, design D8).
        """
        self.dismiss()
        self.remindersRequested.emit()

    @Slot()
    def settings(self) -> None:
        """The header's Settings button: close the popup first, then ask for the window (as
        `remind()`, change 09 design D8)."""
        self.dismiss()
        self.settingsRequested.emit()

    def set_interval_s(self, interval_s: int) -> None:
        """A new poll interval: the footer shows it at once, without reopening.

        The footer text is part of the view, so the existing rebuild path (`viewChanged`) carries
        it; a second notify property would duplicate that path for one string.
        """
        self._interval_s = interval_s
        self._rebuild()

    @Slot()
    def quit(self) -> None:
        self.quitRequested.emit()

    @Slot()
    def shown(self) -> None:
        self._ticker.start()

    @Slot()
    def focusLost(self) -> None:  # noqa: N802 (QML name)
        """A focus-loss dismissal starts: was it the mouse-down on the tray icon?

        That click's release arrives later, by however long the button is held, so it is
        swallowed by position, not by a short time guard. Without an icon position the short
        guard (`REOPEN_GUARD_S`, from now) is the fallback. A click elsewhere, or a focus loss over
        the icon without the left button down (right-click, Alt+Tab, Win key), sets no guard.
        """
        geometry = self._tray_geometry()
        if not has_position(geometry):
            self._swallow_until = float("-inf")
            self._last_hide = time.monotonic()
        elif geometry.contains(self._cursor_pos()) and self._left_button_down():
            self._swallow_until = time.monotonic() + SWALLOW_S
        else:
            self._swallow_until = float("-inf")

    @Slot()
    def dismissed(self) -> None:
        self._ticker.stop()
        self._anchor = None

    # --- window ---

    def load(self, engine: QQmlApplicationEngine, assets_url: QUrl) -> None:
        engine.rootContext().setContextProperty("assetsUrl", assets_url)
        engine.load(QUrl.fromLocalFile(str(QML_FILE)))
        roots = engine.rootObjects()
        if not roots:
            logger.error("Popup.qml failed to load; the popup is unavailable")
            self._window = None
            return
        self._window = roots[0]
        self._window.heightChanged.connect(self._reposition)
        # A height that settled while the window was still hidden is caught on show.
        self._window.visibleChanged.connect(self._reposition)
        if self._open_pending:
            self._open_pending = False
            self.open()

    @property
    def window(self) -> QObject | None:
        return self._window

    def is_visible(self) -> bool:
        return self._window is not None and bool(self._window.isVisible())

    def _closing(self) -> bool:
        """The popup is fading out: still visible, hides in at most 100 ms."""
        return self._window is not None and bool(self._window.property("closing"))

    def _close_reason(self) -> str:
        return str(self._window.property("hideReason")) if self._window is not None else ""

    def ticker_active(self) -> bool:
        return self._ticker.isActive()

    def open(self) -> None:
        self._swallow_until = float("-inf")  # a stale swallow must not eat a later click
        window = self._window
        if window is None:
            self._open_pending = True  # a click or second start during start-up is not lost
            return
        if window.isVisible() and not self._closing():
            QMetaObject.invokeMethod(window, "keepOpen")  # take the focus back if it was lost
            return
        self._rebuild()  # the ages were not ticking while hidden
        geometry = self._tray_geometry()
        screen = QGuiApplication.screenAt(geometry.center()) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry()
        margin = tokens.SPACING["gutter_xl"]
        gap = tokens.SPACING["gutter_sm"]
        full = screen.geometry()
        self._anchor = (geometry, avail, full, margin, gap)
        window.setProperty(
            "maxHeight", max_popup_height(effective_work_area(geometry, avail, full), margin, gap)
        )
        QMetaObject.invokeMethod(window, "resetCollapse")
        x, y = popup_position(geometry, avail, full, window.width(), window.height(), margin, gap)
        QMetaObject.invokeMethod(window, "show_at", Q_ARG("QVariant", x), Q_ARG("QVariant", y))

    def _reposition(self) -> None:
        """Keep the popup pinned to the taskbar side when its height changes while open."""
        window = self._window
        if window is None or self._anchor is None or not window.isVisible():
            return
        geometry, avail, full, margin, gap = self._anchor
        x, y = popup_position(geometry, avail, full, window.width(), window.height(), margin, gap)
        if (x, y) != (window.x(), window.y()):
            window.setPosition(x, y)

    def dismiss(self) -> None:
        if self._window is not None and self._window.isVisible():
            QMetaObject.invokeMethod(self._window, "dismiss", Q_ARG("QVariant", "other"))

    def double_click(self) -> None:
        """The tray icon was double-clicked: keep a popup that the second click just defocused."""
        if self.is_visible() and not self._closing():
            QMetaObject.invokeMethod(self._window, "keepOpen")

    def toggle(self) -> None:
        if time.monotonic() < self._swallow_until:
            self._swallow_until = float("-inf")  # the release of the click that took the focus
            return
        if self.is_visible() and not self._closing():
            self.dismiss()
        elif self.is_visible():
            # Fading out. After a focus loss this click is the one that took the focus: the
            # popup must close. Otherwise the user wants it open again.
            if self._close_reason() != "focus":
                self.open()
        elif time.monotonic() - self._last_hide > REOPEN_GUARD_S:
            self.open()

    def close(self) -> None:
        self.dismiss()

    def stop(self) -> None:
        """Shutdown: no timer or window reference outlives the event loop."""
        self._ticker.stop()
        self._anchor = None
        self._window = None


_current: dict[str, PopupController] = {}
_registered = False


def _popup_factory(_engine: QQmlEngine) -> PopupController:
    controller = _current["popup"]
    # Python keeps ownership; otherwise a destroyed engine would delete the object.
    QQmlEngine.setObjectOwnership(controller, QQmlEngine.ObjectOwnership.CppOwnership)
    return controller


def register_popup(controller: PopupController) -> None:
    """Expose `controller` to QML as `import Budbattery 1.0` -> `Popup`.

    Safe to call once per app run: the type registers once per process, and the latest
    controller is served to engines created afterwards.
    """
    global _registered
    _current["popup"] = controller
    if not _registered:
        qmlRegisterSingletonType(PopupController, "Budbattery", 1, 0, "Popup", _popup_factory)
        _registered = True
