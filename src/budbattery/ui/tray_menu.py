"""The tray right-click menu: a token-styled `QMenu` with a drawn shadow (change 05, D5)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QAction, QColor, QFont, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QMenu, QWidget

from budbattery.ui import tokens

SHADOW_PX = tokens.SPACING["gutter_sm"]
FONT_STYLE = "label_lg"


def menu_stylesheet(palette: tokens.Palette) -> str:
    """The items' look as a Qt stylesheet; colours come from `palette`, sizes from the tokens."""
    pad = tokens.SPACING["gutter_xs"]
    sm = tokens.SPACING["gutter_sm"]
    md = tokens.SPACING["gutter_md"]
    radius = tokens.RADII["sm"]
    return f"""
QMenu {{ background: transparent; border: none; padding: {pad}px 0; }}
QMenu::item {{
    color: {palette.on_surface};
    padding: {pad}px {md}px;
    background: transparent;
    border-radius: {radius}px;
    margin: 0 {pad}px;
}}
QMenu::item:selected {{ background: {palette.surface_container_high}; }}
QMenu::indicator, QMenu::icon {{ width: 0; height: 0; }}
QMenu::separator {{
    height: 1px;
    background: {palette.outline_variant};
    margin: {pad}px {sm}px;
}}
"""


class TrayMenu(QMenu):
    """ "Open budbattery" and "Quit", painted from tokens in the taskbar's light or dark palette."""

    def __init__(
        self,
        on_open: Callable[[], None],
        on_quit: Callable[[], None],
        *,
        light: bool,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setContentsMargins(SHADOW_PX, SHADOW_PX, SHADOW_PX, SHADOW_PX)

        style = tokens.TYPE[FONT_STYLE]
        font = QFont(style.family, -1, style.weight)  # Qt falls back when the family is missing
        font.setPixelSize(style.size_px)
        self.setFont(font)

        self.open_action = QAction(self.tr("Open budbattery"), self)
        self.open_action.triggered.connect(lambda _checked=False: on_open())
        self.addAction(self.open_action)
        self.addSeparator()
        self.quit_action = QAction(self.tr("Quit"), self)
        self.quit_action.triggered.connect(lambda _checked=False: on_quit())
        self.addAction(self.quit_action)

        self._palette = tokens.LIGHT
        self.set_light(light)

    def set_light(self, light: bool) -> None:
        self._palette = tokens.LIGHT if light else tokens.DARK
        self.setStyleSheet(menu_stylesheet(self._palette))
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 (Qt override)
        palette = self._palette
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        radius = tokens.RADII["md"]
        painter.setPen(Qt.PenStyle.NoPen)
        for inset, alpha in enumerate(tokens.MENU_SHADOW_ALPHA[:SHADOW_PX]):
            ring = self.rect().adjusted(inset, inset, -inset, -inset)
            ring_radius = radius + SHADOW_PX - inset
            shadow = QColor(tokens.SHADOW_COLOUR)
            shadow.setAlpha(alpha)
            painter.setBrush(shadow)
            painter.drawRoundedRect(ring, ring_radius, ring_radius)
        card = self.rect().adjusted(SHADOW_PX, SHADOW_PX, -SHADOW_PX, -SHADOW_PX)
        fill = (
            palette.surface_container_low
            if palette is tokens.DARK
            else palette.surface_container_lowest
        )
        painter.setBrush(QColor(fill))
        painter.setPen(QPen(QColor(palette.outline_variant), 1))
        painter.drawRoundedRect(QRect(card).adjusted(0, 0, -1, -1), radius, radius)
        painter.end()
        super().paintEvent(event)
