"""Render the tray icon design to one PNG sheet for review (not shipped).

Runs on the default Qt platform, so text uses the real Windows rasteriser. Writes
`build/tray-renders/sheet.png`.
"""

import sys
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QImage, QPainter

from budbattery.ui import tokens
from budbattery.ui.theme import register_fonts
from budbattery.ui.tray_icon import (
    SIZES,
    TrayVariant,
    paint_tray_icon,
)

ZOOM = 8
PAD = 4
LABEL_W = 190
HEADING_H = 40
LEVELS = (0, 5, 15, 16, 30, 31, 84, 99, 100)
ROWS: list[tuple[str, TrayVariant, int | None]] = [
    *((f"level {n}", TrayVariant.LEVEL, n) for n in LEVELS),
    ("disconnected 84", TrayVariant.DISCONNECTED, 84),
    ("disconnected none", TrayVariant.DISCONNECTED, None),
    ("no level", TrayVariant.NO_LEVEL, None),
    ("no device", TrayVariant.NO_DEVICE, None),
    ("not found", TrayVariant.NOT_FOUND, None),
    ("bluetooth off", TrayVariant.BLUETOOTH_OFF, None),
]
ROW_H = ZOOM * max(SIZES) + 2 * PAD


def accent_colour() -> QColor:
    """The Windows accent colour (DWM AccentColor, 0xAABBGGRR); dark taskbar sample on failure."""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\DWM") as key:
            value, _ = winreg.QueryValueEx(key, "AccentColor")
        return QColor(value & 0xFF, (value >> 8) & 0xFF, (value >> 16) & 0xFF)
    except (OSError, ImportError):
        print("Accent colour unreadable; using the dark taskbar sample instead")
        return QColor(tokens.TASKBAR["dark"])


def backgrounds() -> list[tuple[QColor, bool]]:
    """(background colour, light taskbar?) for light, dark and accent."""
    return [
        (QColor(tokens.TASKBAR["light"]), True),
        (QColor(tokens.TASKBAR["dark"]), False),
        (accent_colour(), False),
    ]


def column_width() -> int:
    return sum(s + 2 * PAD + ZOOM * s + 2 * PAD for s in SIZES)


def sheet_size() -> tuple[int, int]:
    return LABEL_W + 3 * column_width(), HEADING_H + len(ROWS) * ROW_H


def draw_sheet(painter: QPainter, top: int, bgs: list[tuple[QColor, bool]]) -> None:
    heading = QFont("Instrument Sans")
    heading.setPixelSize(22)
    heading.setWeight(QFont.Weight.DemiBold)
    label = QFont("Instrument Sans")
    label.setPixelSize(14)
    painter.setPen(QColor(tokens.LIGHT.on_surface))
    painter.setFont(heading)
    painter.drawText(8, top + 28, "Tray icon")
    painter.setFont(label)
    for row, (text, variant, level) in enumerate(ROWS):
        y = top + HEADING_H + row * ROW_H
        painter.setPen(QColor(tokens.LIGHT.on_surface))
        painter.drawText(QRectF(8, y, LABEL_W - 8, ROW_H), Qt.AlignmentFlag.AlignVCenter, text)
        x = LABEL_W
        for colour, light in bgs:
            for size in SIZES:
                image = paint_tray_icon(variant, level, size, light)
                small = size + 2 * PAD
                big = ZOOM * size + 2 * PAD
                painter.fillRect(x, y, small, ROW_H, colour)
                painter.drawImage(x + PAD, y + (ROW_H - size) // 2, image)
                x += small
                painter.fillRect(x, y, big, ROW_H, colour)
                zoomed = image.scaled(
                    ZOOM * size,
                    ZOOM * size,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.FastTransformation,
                )
                painter.drawImage(x + PAD, y + PAD, zoomed)
                x += big


def render(path: Path, bgs: list[tuple[QColor, bool]]) -> tuple[int, int]:
    width, height = sheet_size()
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(QColor(tokens.LIGHT.surface))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    draw_sheet(painter, 0, bgs)
    painter.end()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(path)):
        raise OSError(f"could not write {path}")
    return width, height


def main() -> int:
    app = QGuiApplication(sys.argv)
    register_fonts()
    platform = app.platformName()
    segoe = "Segoe UI" in QFontDatabase.families()
    print(f"Qt platform: {platform}; Segoe UI available: {segoe}")
    if platform == "offscreen" or not segoe:
        print("WARNING: the sheet is not representative (offscreen platform or Segoe UI missing)")
    path = Path(__file__).resolve().parents[1] / "build" / "tray-renders" / "sheet.png"
    width, height = render(path, backgrounds())
    print(f"{path}  {width}x{height} px")
    return 0


if __name__ == "__main__":
    sys.exit(main())
