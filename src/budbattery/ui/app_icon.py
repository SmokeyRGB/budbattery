"""The app icon: the exe's icon and every window's taskbar icon (change 11, design D12, D14).

The dark tray tile with the green bar at 84%, a white border and the headphones glyph where the
tray shows the number (owner, 2026-12-17). It reuses the tray tile's private drawing helpers so
the two stay pixel-identical apart from the glyph. `tools/build.py` writes the exe's `.ico` from
`app_icon_images()`; `app.run()` sets `app_icon()` as the application's window icon.
"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from budbattery.ui import tokens
from budbattery.ui.theme import assets_dir
from budbattery.ui.tray_icon import _digit_box, _draw_bar, _draw_shell

APP_ICON_SIZES = (16, 20, 24, 32, 48, 256)
REFERENCE_PX = 32  # larger sizes scale the 32 px geometry
LEVEL = 84
SVG_INK_SHARE = 0.75  # the headphones SVG's ink covers 120..840 of its 960 viewBox


def tinted_glyph(size_px: int, rect: QRectF, colour: str) -> QImage:
    """The headphones SVG drawn into `rect` of a transparent `size_px` square, in `colour`."""
    path = assets_dir() / "icons" / "headphones.svg"
    renderer = QSvgRenderer(str(path))
    if not renderer.isValid():
        raise FileNotFoundError(f"icon SVG missing or invalid: {path}")
    layer = QImage(size_px, size_px, QImage.Format.Format_ARGB32_Premultiplied)
    layer.fill(Qt.GlobalColor.transparent)
    lp = QPainter(layer)
    lp.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(lp, rect)
    lp.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    lp.fillRect(layer.rect(), QColor(colour))
    lp.end()
    return layer


def render_app_icon(size_px: int) -> QImage:
    """The app icon at exactly `size_px`, transparent outside the tile."""
    p = tokens.DARK
    # Fill: the tray's dark-taskbar neutral fill (surface_container). Border and glyph:
    # dark on_surface (near-white). Bar: the tray's dark colours (healthy, and
    # outline_variant for the track).
    geometry_px = min(size_px, REFERENCE_PX)
    scale = size_px / geometry_px
    image = QImage(size_px, size_px, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(scale, scale)
    _draw_shell(painter, geometry_px, p.surface_container, p.on_surface, False)
    _draw_bar(painter, geometry_px, LEVEL, p.healthy, QColor(p.outline_variant))
    painter.resetTransform()
    box = _digit_box(geometry_px, True)
    side = min(box.width(), box.height()) * scale / SVG_INK_SHARE  # ink fills the digit box
    centre = box.center() * scale
    rect = QRectF(centre.x() - side / 2, centre.y() - side / 2, side, side)
    painter.drawImage(0, 0, tinted_glyph(size_px, rect, p.on_surface))
    painter.end()
    return image


def app_icon_images() -> list[QImage]:
    """The icon at 16, 20, 24, 32, 48 and 256 px. Needs a QGuiApplication (SVG, painting)."""
    return [render_app_icon(size) for size in APP_ICON_SIZES]


def app_icon() -> QIcon:
    """All sizes in one QIcon, for `QGuiApplication.setWindowIcon`."""
    icon = QIcon()
    for image in app_icon_images():
        icon.addPixmap(QPixmap.fromImage(image))
    return icon
