"""The tray right-click menu: a token-styled `QMenu` with a drawn shadow (change 05, D5)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPaintEvent,
    QPen,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QMenu, QWidget

from budbattery.ui import tokens
from budbattery.ui.theme import assets_dir

log = logging.getLogger(__name__)

SHADOW_PX = tokens.SPACING["gutter_sm"]
FONT_STYLE = "label_lg"
ICON_LOGICAL_PX = tokens.SIZES["icon_sm"]  # menu icons are 16 logical px
ICON_PIXMAP_SIZES = (16, 20, 24, 32)  # 100, 125, 150 and 200 % scaling


def menu_stylesheet(palette: tokens.Palette) -> str:
    """The items' look as a Qt stylesheet; colours come from `palette`, sizes from the tokens."""
    pad = tokens.SPACING["gutter_xs"]
    sm = tokens.SPACING["gutter_sm"]
    md = tokens.SPACING["gutter_md"]
    radius = tokens.RADII["sm"]
    return f"""
QMenu {{
    background: transparent;
    border: none;
    padding: {pad}px 0;
    icon-size: {ICON_LOGICAL_PX}px;
}}
QMenu::item {{
    color: {palette.on_surface};
    padding: {pad}px {md}px;
    background: transparent;
    border-radius: {radius}px;
    margin: 0 {pad}px;
}}
QMenu::item:selected {{ background: {palette.surface_container_high}; }}
QMenu::indicator {{ width: 0; height: 0; }}
QMenu::separator {{
    height: 1px;
    background: {palette.outline_variant};
    margin: {pad}px {sm}px;
}}
"""


def tinted_icon(svg_path: Path, colour: str) -> QIcon:
    """`svg_path` drawn in `colour` as one pixmap per scaling step (16, 20, 24, 32 px)."""
    renderer = QSvgRenderer(str(svg_path))
    if not renderer.isValid():
        raise FileNotFoundError(f"menu icon SVG missing or invalid: {svg_path}")
    icon = QIcon()
    for size in ICON_PIXMAP_SIZES:
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        renderer.render(painter, QRectF(0, 0, size, size))
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(pixmap.rect(), QColor(colour))
        painter.end()
        icon.addPixmap(pixmap)
    return icon


class TrayMenu(QMenu):
    """The items "Open budbattery", "Settings" and "Quit", painted from tokens (light or dark)."""

    def __init__(
        self,
        on_open: Callable[[], None],
        on_settings: Callable[[], None],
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
        self.settings_action = QAction(self.tr("Settings"), self)
        self.settings_action.triggered.connect(lambda _checked=False: on_settings())
        self.addAction(self.settings_action)
        self.addSeparator()
        self.quit_action = QAction(self.tr("Quit"), self)
        self.quit_action.triggered.connect(lambda _checked=False: on_quit())
        self.addAction(self.quit_action)

        self._palette = tokens.LIGHT
        self.set_light(light)

    def set_light(self, light: bool) -> None:
        self._palette = tokens.LIGHT if light else tokens.DARK
        self.setStyleSheet(menu_stylesheet(self._palette))
        icons = assets_dir() / "icons"
        colour = self._palette.on_surface_variant
        for action, name in (
            (self.open_action, "open_in_new"),
            (self.settings_action, "settings"),
            (self.quit_action, "power_settings_new"),
        ):
            try:
                action.setIcon(tinted_icon(icons / f"{name}.svg", colour))
            except FileNotFoundError:
                # Function first: a missing or damaged icon leaves the item without one.
                log.warning("tray menu icon %s missing or invalid; showing no icon", name)
                action.setIcon(QIcon())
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
