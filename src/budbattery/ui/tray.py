"""Tray status: what the notification-area icon and tooltip show for a service snapshot, and
the clicks and menu that open the popup (changes 04 and 05, ADR 0016 and 0020)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QCoreApplication, QObject, QRect, QTimer, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QSystemTrayIcon

from budbattery.service import Snapshot, TrackedState
from budbattery.ui.popup import has_position
from budbattery.ui.taskbar_theme import TaskbarThemeWatcher
from budbattery.ui.text import fill
from budbattery.ui.tray_icon import (
    MIN_SIZE_PX,
    SIZES,
    TrayVariant,
    make_tray_qicon,
    taskbar_uses_light_theme,
)
from budbattery.ui.tray_menu import TrayMenu

log = logging.getLogger(__name__)

TOOLTIP_MAX = 127  # Windows limit for a notification-area tooltip, in UTF-16 units
TOAST_MS = 10_000  # how long a reminder's notification asks to stay (Windows may shorten it)
RESHOW_CHECK_MS = 1_000  # after a theme change: how often to look for the restored tray icon
RESHOW_LIMIT_MS = 60_000  # re-send at the latest this long after the theme change (design D6)

_VARIANTS = {
    TrackedState.LIVE: TrayVariant.LEVEL,
    TrackedState.STALE: TrayVariant.LEVEL,
    TrackedState.NO_LEVEL: TrayVariant.NO_LEVEL,
    TrackedState.NOTHING_TRACKED: TrayVariant.NO_DEVICE,
    TrackedState.NO_DEVICES: TrayVariant.NO_DEVICE,
    TrackedState.DISCONNECTED: TrayVariant.DISCONNECTED,
    TrackedState.NOT_FOUND: TrayVariant.NOT_FOUND,
    TrackedState.BLUETOOTH_OFF: TrayVariant.BLUETOOTH_OFF,
}


@dataclass(frozen=True)
class TrayLook:
    variant: TrayVariant
    level: int | None
    tooltip: str


def _state_tooltip(state: TrackedState, name: str, level: int | None) -> str:
    if state in (TrackedState.LIVE, TrackedState.STALE):
        return fill(QCoreApplication.translate("Tray", "%1 — %2%"), name, str(level))
    if state is TrackedState.NO_LEVEL:
        return fill(QCoreApplication.translate("Tray", "%1 — no level yet"), name)
    if state is TrackedState.NOTHING_TRACKED:
        return QCoreApplication.translate("Tray", "budbattery — no device tracked")
    if state is TrackedState.NO_DEVICES:
        return QCoreApplication.translate("Tray", "budbattery — no Bluetooth devices found")
    if state is TrackedState.DISCONNECTED:
        return fill(QCoreApplication.translate("Tray", "%1 — not connected"), name)
    if state is TrackedState.NOT_FOUND:
        return fill(QCoreApplication.translate("Tray", "%1 — not found"), name)
    return QCoreApplication.translate("Tray", "budbattery — Bluetooth is off")


def _with_error(text: str) -> str:
    return fill(QCoreApplication.translate("Tray", "%1 · can't update"), text)


def _utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def tray_look(snapshot: Snapshot | None, *, failing: bool = False) -> TrayLook:
    """The icon variant, level and tooltip for a snapshot; `None` = no poll result yet.

    `failing` marks an unexpected poll failure the snapshot does not know about.
    """
    failing = failing or (snapshot is not None and snapshot.error is not None)
    if snapshot is None or snapshot.state is None:
        if failing:
            text = QCoreApplication.translate("Tray", "budbattery — can't read Bluetooth devices")
        else:
            text = QCoreApplication.translate("Tray", "budbattery — looking for devices")
        return TrayLook(TrayVariant.NO_DEVICE, None, text)

    state = snapshot.state
    entry = snapshot.tracked
    name = entry.name if entry is not None else ""
    level = None
    if state in (TrackedState.LIVE, TrackedState.STALE, TrackedState.DISCONNECTED):
        level = entry.battery if entry is not None else None

    def compose(shown_name: str) -> str:
        text = _state_tooltip(state, shown_name, level)
        return _with_error(text) if failing else text

    tooltip = compose(name)
    if _utf16_len(tooltip) > TOOLTIP_MAX:
        budget = max(0, TOOLTIP_MAX - _utf16_len(compose("")) - 1)  # 1 for "…"
        used = 0
        prefix = []
        for char in name:  # by code point, so a surrogate pair is never split
            used += _utf16_len(char)
            if used > budget:
                break
            prefix.append(char)
        tooltip = compose("".join(prefix) + "…")
    return TrayLook(_VARIANTS[state], level, tooltip)


def icon_sizes(device_pixel_ratio: float) -> tuple[int, ...]:
    """`SIZES` plus 16 x the primary screen's ratio (rounded), so Windows never scales."""
    extra = round(MIN_SIZE_PX * device_pixel_ratio)
    if extra >= MIN_SIZE_PX and extra not in SIZES:
        return tuple(sorted((*SIZES, extra)))
    return SIZES


def _primary_ratio() -> float:
    screen = QGuiApplication.primaryScreen()
    return screen.devicePixelRatio() if screen is not None else 1.0


class TrayController(QObject):
    """Owns the `QSystemTrayIcon`: icon, tooltip, menu, clicks; repaints only on change.

    `on_open` is called for a left click (toggle), `on_double_click` for the double click that
    follows it, `on_menu_open` for the menu's "Open budbattery", `on_settings` for its "Settings".
    """

    def __init__(
        self,
        app: QGuiApplication,
        quit_callback: Callable[[], None],
        *,
        watcher: TaskbarThemeWatcher | None = None,
        theme_reader: Callable[[], bool] = taskbar_uses_light_theme,
        ratio_reader: Callable[[], float] = _primary_ratio,
        presence_reader: Callable[[], bool] | None = None,
        on_open: Callable[[], None] | None = None,
        on_menu_open: Callable[[], None] | None = None,
        on_settings: Callable[[], None] | None = None,
        on_double_click: Callable[[], None] | None = None,
    ) -> None:
        super().__init__()
        self._app = app
        self._theme_reader = theme_reader
        self._on_open = on_open
        self._on_double_click = on_double_click
        self._ratio_reader = ratio_reader
        self._light = theme_reader()
        self._look = tray_look(None)
        self._last_snapshot: Snapshot | None = None
        self._shown: tuple | None = None  # (variant, level, light, sizes) of the current icon
        self._shown_tooltip: str | None = None

        self._tray = QSystemTrayIcon(self)
        self._presence_reader = presence_reader or self._tray_has_position
        self._reshow_timer = QTimer(self)
        self._reshow_timer.setInterval(RESHOW_CHECK_MS)
        self._reshow_timer.timeout.connect(self._reshow_tick)
        self._reshow_ticks = 0
        self._reshow_seen_missing = False
        self._tray.activated.connect(self._on_activated)
        self._menu = TrayMenu(
            on_menu_open or (lambda: None),
            on_settings or (lambda: None),
            quit_callback,
            light=self._light,
        )
        self._tray.setContextMenu(self._menu)

        self._screen = None
        app.primaryScreenChanged.connect(self._on_primary_screen_changed)
        self._watch_screen(app.primaryScreen())
        self._watcher = watcher
        if watcher is not None:
            watcher.notified.connect(self._on_theme_read)
        self._render()
        self._tray.show()

    # -- inputs -------------------------------------------------------------------------------

    @Slot(object)
    def on_snapshot(self, snapshot: Snapshot | None) -> None:
        """A new snapshot: also re-read the theme and the screen ratio (catches missed signals)."""
        self._last_snapshot = snapshot
        self._look = tray_look(snapshot)
        light = self._theme_reader()
        if light != self._light:
            self._apply_theme(light)
        else:
            self._render()

    @Slot()
    def on_poll_failed(self) -> None:
        """An unexpected poll failure: keep icon and level, mark the tooltip."""
        self.apply(tray_look(self._last_snapshot, failing=True))

    def apply(self, look: TrayLook) -> None:
        self._look = look
        self._render()

    @property
    def menu(self) -> TrayMenu:
        return self._menu

    def geometry(self) -> QRect:
        """The icon's rectangle in screen pixels; empty while Windows has no position for it."""
        return self._tray.geometry()

    def show_message(self, title: str, body: str) -> None:
        """A toast notification with the tray's current icon (change 08, design D4)."""
        self._tray.showMessage(title, body, self._tray.icon(), TOAST_MS)

    def hide(self) -> None:
        self._reshow_timer.stop()
        self._tray.hide()

    def _tray_has_position(self) -> bool:
        """Windows reports the icon's position, but none while Explorer rebuilds the tray."""
        return has_position(self._tray.geometry())

    def _on_theme_read(self, light: bool) -> None:
        if light == self._light:
            return  # another setting under the personalisation key changed
        self._apply_theme(light)

    def _apply_theme(self, light: bool) -> None:
        # Design D6 "Explorer restores an old icon": after a theme switch Explorer drops the tray
        # icons and later restores its stale copy, so the icon is sent again once it is back.
        self._light = light
        self._menu.set_light(light)
        self._render()
        self._reshow_ticks = 0
        self._reshow_seen_missing = False
        self._reshow_timer.start()  # restarts a running check

    def _reshow_tick(self) -> None:
        self._reshow_ticks += 1
        present = self._presence_reader()
        if not present:
            self._reshow_seen_missing = True
        restored = present and self._reshow_seen_missing
        if restored or self._reshow_ticks * RESHOW_CHECK_MS >= RESHOW_LIMIT_MS:
            self._reshow_timer.stop()
            if restored:
                log.debug("tray icon shown again after a theme change; setting it again")
            else:
                log.debug("theme change: no tray rebuild seen; setting the icon again")
            self._force_render()

    def _force_render(self) -> None:
        self._shown = None
        self._shown_tooltip = None
        self._render()

    def _on_primary_screen_changed(self, screen) -> None:
        self._watch_screen(screen)
        self._render()

    def _watch_screen(self, screen) -> None:
        if self._screen is not None:
            try:
                self._screen.logicalDotsPerInchChanged.disconnect(self._on_dpi_changed)
            except (RuntimeError, TypeError):
                pass  # the old screen is already gone
        self._screen = screen
        if screen is not None:
            screen.logicalDotsPerInchChanged.connect(self._on_dpi_changed)

    def _on_dpi_changed(self, *_args: object) -> None:
        self._render()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason is QSystemTrayIcon.ActivationReason.Trigger:
            log.debug("tray icon clicked; toggling the popup")
            if self._on_open is not None:
                self._on_open()
        elif reason is QSystemTrayIcon.ActivationReason.DoubleClick:
            # Windows sends Trigger, then DoubleClick, for one double click. The Trigger already
            # opened the popup and the second mouse-down took its focus away, so the popup is
            # told to stay open instead of toggling again.
            log.debug("tray icon double-clicked; keeping the popup open")
            if self._on_double_click is not None:
                self._on_double_click()
        else:
            log.debug("tray icon activated: %s (ignored)", reason)

    # -- output -------------------------------------------------------------------------------

    def _render(self) -> None:
        look = self._look
        sizes = icon_sizes(self._ratio_reader())
        key = (look.variant, look.level, self._light, sizes)
        if key != self._shown:
            self._tray.setIcon(make_tray_qicon(look.variant, look.level, self._light, sizes=sizes))
            self._shown = key
        if look.tooltip != self._shown_tooltip:
            self._tray.setToolTip(look.tooltip)
            self._shown_tooltip = look.tooltip
