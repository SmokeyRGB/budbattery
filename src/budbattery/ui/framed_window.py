"""The shared lifecycle and placement of the app's framed windows (change 10, design D7).

A framed window is a QML `FramedWindow` created in the app's engine on the first `open()`. The
controller keeps the object, centres it once on the primary work area, keeps it inside the work
area of its screen and lets Windows move it (`startMove`). Subclasses name the QML file and add
what the window is about (Reminders: the rule editor). Moved here from `reminders_window.py`
(change 09, design D3 and D10) without a change of behaviour.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import shiboken6
from PySide6.QtCore import QObject, QRect, QUrl, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine

from budbattery.ui.theme import assets_dir

log = logging.getLogger(__name__)


class FramedWindowController(QObject):
    """Owns one framed window.

    `engine` is the app's QML engine, or a zero-argument callable that returns it. The window is
    created on the first `open`. A subclass gives `_qml_file()` and may extend
    `_initial_properties()`, `escape()` and `_on_hidden()`.
    """

    # Names the window in log lines.
    window_label = "window"

    def __init__(
        self,
        engine: QQmlEngine | Callable[[], QQmlEngine],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._engine = engine
        self._window: QObject | None = None
        self._component: QQmlComponent | None = None
        self._closed = False
        self._centred = False

    # --- what a subclass gives ---

    def _qml_file(self) -> Path:
        raise NotImplementedError

    def _initial_properties(self) -> dict[str, Any]:
        return {"controller": self}

    def _on_hidden(self) -> None:
        """The window was hidden (a hook; the base does nothing)."""

    @property
    def window(self) -> QObject | None:
        return self._window

    # --- slots for QML ---

    @Slot()
    def open(self) -> None:
        window = self._ensure_window()
        if window is None:
            return
        if not window.isVisible():
            self._update_max_height(window)
        window.show()
        if not self._centred:
            self._centred = True
            self._centre(window)
        self._keep_on_screen(window)
        window.raise_()
        window.requestActivate()

    def close(self) -> None:
        """Shutdown: hide the window and delete it, emitting nothing. `open` does nothing after."""
        self._closed = True
        window, self._window = self._window, None
        if window is not None and shiboken6.isValid(window):
            window.hide()
            shiboken6.delete(window)
        # release the engine and the component: nothing may keep the app's QML engine alive
        self._component = None
        self._engine = None

    @Slot()
    def escape(self) -> None:
        """Esc was pressed in the window: close it. A subclass may handle it first."""
        self._call_window("close")

    # --- the frame of the window (change 09 design D10): Windows moves it ---

    def _call_window(self, method: str, *args: Any) -> None:
        window = self._window
        if window is None or not shiboken6.isValid(window):
            return
        if getattr(window, method)(*args) is False:
            log.debug("the window system refused %s", method)

    @Slot()
    def startMove(self) -> None:  # noqa: N802 (QML name)
        self._call_window("startSystemMove")

    @Slot()
    def minimize(self) -> None:
        self._call_window("showMinimized")

    # --- placement ---

    def _work_area(self, window: QObject) -> QRect | None:
        """The work area of the screen the window is on; the primary screen before its first
        show, when the window has no position yet."""
        screen = window.screen() if self._centred else None
        screen = screen or QGuiApplication.primaryScreen()
        return screen.availableGeometry() if screen is not None else None

    def _update_max_height(self, window: QObject) -> None:
        area = self._work_area(window)
        if area is not None:
            window.setProperty("maxHeight", area.height())

    def _keep_on_screen(self, window: QObject) -> None:
        """Move a window whose bottom passes the work area up, never above the work area top
        (spec reminder-settings "Growing near the bottom of the screen")."""
        if not window.isVisible():
            return
        area = self._work_area(window)
        if area is None:
            return
        bottom = area.y() + area.height()
        before = (window.y(), window.height())
        if window.y() + window.height() > bottom:
            window.setPosition(window.x(), max(area.y(), bottom - window.height()))
        screen = window.screen()
        log.debug(
            "%s: y=%d height=%d -> y=%d; work area %s on %s (dpr %s)",
            self.window_label,
            *before,
            window.y(),
            area,
            screen.name() if screen is not None else None,
            screen.devicePixelRatio() if screen is not None else None,
        )

    def _on_height_changed(self) -> None:
        """The height follows the content: keep the bottom inside the work area."""
        window = self._window
        if window is not None and shiboken6.isValid(window):
            self._keep_on_screen(window)

    def _on_screen_changed(self) -> None:
        """Dragged to another screen: its work area sets the height limit."""
        window = self._window
        if window is not None and shiboken6.isValid(window) and window.isVisible():
            self._update_max_height(window)
            self._keep_on_screen(window)

    def _centre(self, window: QObject) -> None:
        area = self._work_area(window)
        if area is None:
            return
        window.setPosition(
            area.x() + (area.width() - window.width()) // 2,
            area.y() + max(0, (area.height() - window.height()) // 2),
        )

    # --- creation ---

    def _ensure_window(self) -> QObject | None:
        if self._closed:
            return None
        if self._window is not None:
            return self._window
        engine = self._engine() if callable(self._engine) else self._engine
        if engine is None:
            log.error("the QML engine is gone; the %s is unavailable", self.window_label)
            return None
        context = engine.rootContext()
        if context.contextProperty("assetsUrl") is None:  # the popup sets it too
            context.setContextProperty("assetsUrl", QUrl.fromLocalFile(str(assets_dir())))
        qml_file = self._qml_file()
        component = QQmlComponent(engine, QUrl.fromLocalFile(str(qml_file)))
        window = component.createWithInitialProperties(self._initial_properties())
        if window is None:
            for error in component.errors():
                log.error("%s: %s", qml_file.name, error.toString())
            log.error("%s failed to load; the %s is unavailable", qml_file.name, self.window_label)
            return None
        self._component = component  # the window's context lives as long as the component
        self._window = window
        window.visibleChanged.connect(self._on_visible_changed)
        window.heightChanged.connect(self._on_height_changed)
        window.screenChanged.connect(self._on_screen_changed)
        return window

    def _on_visible_changed(self) -> None:
        window = self._window
        if window is not None and not window.isVisible():
            self._on_hidden()
