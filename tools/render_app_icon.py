"""Render the candidate icons for budbattery.exe as a comparison sheet (not shipped).

For the owner, change 11 gate 5.1. Candidates A-C were the first sheet; the owner chose the
tray tile with the headphones in place of the number: candidate D. `main()` writes
`build/app-icon-candidate-d.png`: row D, each size at 1:1 on a light and a dark Explorer
background, the small sizes enlarged x4 with nearest-neighbour scaling, and a strip that
compares D with the real tray icon (84) at 16-32 px. D itself lives in
`budbattery.ui.app_icon` (design D14), which the build and the app use.
"""

import sys
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter

from budbattery.ui import tokens
from budbattery.ui.app_icon import render_app_icon as _render_d
from budbattery.ui.app_icon import tinted_glyph as _tinted_glyph
from budbattery.ui.theme import register_fonts
from budbattery.ui.tray_icon import TrayVariant, paint_tray_icon

CANDIDATES = ("D",)
TRAY_SIZES = (16, 20, 24, 32)
LEVEL = 84
SIZES = (16, 20, 24, 32, 48, 256)
SMALL_SIZES = tuple(s for s in SIZES if s <= 32)
ZOOM = 4
PAD = 6
LABEL_W = 40
HEADING_H = 44
BAND_GAP = 24
EXPLORER_LIGHT = "#FFFFFF"
EXPLORER_DARK = "#202020"
BACKGROUNDS = (EXPLORER_LIGHT, EXPLORER_DARK)
GLYPH_SHARE = 0.62
RADIUS_SHARE = 0.22


def render_candidate(name: str, size_px: int) -> QImage:
    """One candidate icon at exactly `size_px`, transparent background."""
    if name == "D":
        return _render_d(size_px)
    if name == "C":
        return paint_tray_icon(TrayVariant.LEVEL, 84, size_px, True)
    if name not in ("A", "B"):
        raise ValueError(f"unknown candidate: {name}")
    p = tokens.LIGHT
    fill, glyph, border = (
        (p.primary, p.on_primary, None)
        if name == "A"
        else (
            p.primary_container,
            p.primary,
            p.primary,
        )
    )
    image = QImage(size_px, size_px, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    radius = size_px * RADIUS_SHARE
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(fill))
    painter.drawRoundedRect(QRectF(0, 0, size_px, size_px), radius, radius)
    if border is not None:
        width = max(1.0, size_px / 16)
        painter.setPen(QColor(border))
        pen = painter.pen()
        pen.setWidthF(width)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        half = width / 2
        painter.drawRoundedRect(
            QRectF(half, half, size_px - width, size_px - width), radius - half, radius - half
        )
    side = size_px * GLYPH_SHARE
    offset = (size_px - side) / 2
    painter.drawImage(0, 0, _tinted_glyph(size_px, QRectF(offset, offset, side, side), glyph))
    painter.end()
    return image


def _font(px: int, bold: bool = False) -> QFont:
    font = QFont("Instrument Sans")
    font.setPixelSize(px)
    font.setBold(bold)
    return font


def _band_1_height() -> int:
    return HEADING_H + len(CANDIDATES) * (max(SIZES) + 2 * PAD)


def _band_2_height() -> int:
    return HEADING_H + len(CANDIDATES) * (ZOOM * max(SMALL_SIZES) + 2 * PAD)


def _band_1_width(sizes: tuple[int, ...]) -> int:
    return sum(len(BACKGROUNDS) * (s + 2 * PAD) for s in sizes)


def _band_2_width() -> int:
    return sum(len(BACKGROUNDS) * (ZOOM * s + 2 * PAD) for s in SMALL_SIZES)


def _draw_band(painter: QPainter, top: int, title: str, sizes: tuple[int, ...], zoom: int) -> None:
    """One band: rows A-C, columns per size, light and dark cell side by side."""
    row_h = zoom * max(sizes) + 2 * PAD
    painter.setPen(QColor(tokens.LIGHT.on_surface))
    painter.setFont(_font(16, True))
    painter.drawText(8, top + 18, title)
    painter.setFont(_font(12))
    x = LABEL_W
    for size in sizes:
        cell = zoom * size + 2 * PAD
        painter.drawText(x + 2, top + HEADING_H - 4, f"{size}px")
        x += len(BACKGROUNDS) * cell
    for row, name in enumerate(CANDIDATES):
        y = top + HEADING_H + row * row_h
        painter.setPen(QColor(tokens.LIGHT.on_surface))
        painter.setFont(_font(20, True))
        painter.drawText(QRectF(8, y, LABEL_W - 8, row_h), Qt.AlignmentFlag.AlignVCenter, name)
        x = LABEL_W
        for size in sizes:
            image = render_candidate(name, size)
            if zoom > 1:
                image = image.scaled(
                    zoom * size,
                    zoom * size,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.FastTransformation,
                )
            cell = zoom * size + 2 * PAD
            for colour in BACKGROUNDS:
                painter.fillRect(x, y, cell, row_h, QColor(colour))
                painter.drawImage(x + PAD, y + (row_h - image.height()) // 2, image)
                x += cell


def _draw_taskbar_strip(painter: QPainter, top: int) -> int:
    """Strip: tray icon (84) and candidate D side by side, per size, on both backgrounds."""
    painter.setPen(QColor(tokens.LIGHT.on_surface))
    painter.setFont(_font(16, True))
    painter.drawText(8, top + 18, "taskbar: tray 84 light | tray 84 dark | candidate D")
    y = top + HEADING_H
    x = LABEL_W
    for background in BACKGROUNDS:
        for size in TRAY_SIZES:
            cell = 3 * (size + PAD) + PAD
            painter.fillRect(x, y, cell, max(TRAY_SIZES) + 2 * PAD, QColor(background))
            for i, light in enumerate((True, False)):
                tray = paint_tray_icon(TrayVariant.LEVEL, LEVEL, size, light)
                painter.drawImage(x + PAD + i * (size + PAD), y + PAD, tray)
            painter.drawImage(x + PAD + 2 * (size + PAD), y + PAD, _render_d(size))
            x += cell
    return y + max(TRAY_SIZES) + 2 * PAD


def _strip_width() -> int:
    return len(BACKGROUNDS) * sum(3 * (s + PAD) + PAD for s in TRAY_SIZES)


def main() -> int:
    app = QGuiApplication(sys.argv)
    register_fonts()
    strip_h = HEADING_H + max(TRAY_SIZES) + 2 * PAD
    width = LABEL_W + max(_band_1_width(SIZES), _band_2_width(), _strip_width()) + 8
    height = _band_1_height() + BAND_GAP + _band_2_height() + BAND_GAP + strip_h + 8
    sheet = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    sheet.fill(QColor("#E8E8E8"))
    painter = QPainter(sheet)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    _draw_band(painter, 0, "1:1 pixels (light | dark Explorer per size)", SIZES, 1)
    band_2 = _band_1_height() + BAND_GAP
    _draw_band(painter, band_2, f"x{ZOOM}, nearest neighbour", SMALL_SIZES, ZOOM)
    _draw_taskbar_strip(painter, band_2 + _band_2_height() + BAND_GAP)
    painter.end()
    path = Path(__file__).resolve().parents[1] / "build" / "app-icon-candidate-d.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not sheet.save(str(path)):
        raise OSError(f"could not write {path}")
    print(f"{path}  {width}x{height} px (Qt platform: {app.platformName()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
