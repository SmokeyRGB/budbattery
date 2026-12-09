"""Tray icon painter: QtGui only, no widgets, no QML.

Paints the icon at the exact device-pixel size. Fonts are not registered here; callers
call `theme.register_fonts()` once.
"""

import math
from enum import StrEnum

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QIcon,
    QImage,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer

from budbattery.ui import tokens
from budbattery.ui.theme import assets_dir

SIZES = (16, 20, 24, 32)
MIN_SIZE_PX = 16
MIN_FONT_PX = 6
_PERSONALIZE_KEY = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"


class TrayVariant(StrEnum):
    """The six tray icon variants."""

    LEVEL = "level"
    DISCONNECTED = "disconnected"
    NO_LEVEL = "no_level"
    NO_DEVICE = "no_device"
    NOT_FOUND = "not_found"
    BLUETOOTH_OFF = "bluetooth_off"


# Digits use Segoe UI: a Windows 10/11 system font, not shipped with the app (ADR 0020).
DIGIT_FAMILY = "Segoe UI"
# Coverage lift for greyscale text (see `_text_mask`): alpha' = 255 * (alpha / 255) ** gamma.
_TEXT_GAMMA = 0.5
_TEXT_LUT = bytes(round(255 * (a / 255) ** _TEXT_GAMMA) for a in range(256))
# Coverage from which a text pixel counts as visible ink when centring digits.
_VISIBLE_ALPHA = 128
_ICON_FILES = {
    TrayVariant.NO_DEVICE: "headphones.svg",
    TrayVariant.NOT_FOUND: "search_off.svg",
    TrayVariant.BLUETOOTH_OFF: "bluetooth_disabled.svg",
}
_BAR_VARIANTS = (TrayVariant.LEVEL, TrayVariant.NO_LEVEL, TrayVariant.DISCONNECTED)


def _fits(font: QFont, text: str, box: QRectF) -> bool:
    rect = QFontMetricsF(font).tightBoundingRect(text)
    return rect.width() <= box.width() and rect.height() <= box.height()


def _make_font(px: int, condensed: bool = False) -> QFont:
    font = QFont(DIGIT_FAMILY)
    font.setBold(True)
    font.setPixelSize(px)
    font.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
    if condensed:
        font.setStretch(QFont.Stretch.Condensed)
    return font


def _fit_font(text: str, box: QRectF) -> QFont:
    """The largest integer pixel size (down to 6) whose tight text rect fits inside `box`.

    "100" is condensed: it starts from the size that fits "88", then shrinks until it fits.
    """
    start = int(box.width()) + 4  # the image size: the box is the image inset by 2 px
    if text == "100":
        px = _fit_font("88", box).pixelSize()
        while True:
            font = _make_font(px, condensed=True)
            if px <= MIN_FONT_PX or _fits(font, text, box):
                return font
            px -= 1
    for px in range(max(start, MIN_FONT_PX), MIN_FONT_PX - 1, -1):
        font = _make_font(px)
        if _fits(font, text, box):
            return font
    return _make_font(MIN_FONT_PX)


def _bar_metrics(size_px: int) -> tuple[int, int]:
    """Bar margin and height."""
    return max(2, size_px // 8), max(2, round(size_px / 12))


def _digit_box(size_px: int, bar: bool) -> QRectF:
    """Area for the text: the tile inset by 2 px, ending above the bar when there is one."""
    margin, height = _bar_metrics(size_px)
    bottom = size_px - margin - height - 1 if bar else size_px - 2
    return QRectF(2, 2, size_px - 4, bottom - 2)


def _text_mask(text: str, font: QFont, origin: QPointF, size_px: int) -> QImage:
    """Coverage of `text` as an 8-bit alpha mask, lifted by `_TEXT_GAMMA`.

    Drawing into an alpha-only image forces greyscale antialiasing: on the windows platform,
    text drawn straight onto the ARGB icon got ClearType colour fringes (render sheet,
    2026-12-09), and `NoSubpixelAntialias` did not prevent them. The lift restores the stroke
    weight that ClearType's contrast boost gave.
    """
    mask = QImage(size_px, size_px, QImage.Format.Format_Alpha8)
    mask.fill(0)
    painter = QPainter(mask)
    painter.setFont(font)
    painter.setPen(QColor(0, 0, 0, 255))
    painter.drawText(origin, text)
    painter.end()
    lifted = bytes(mask.constBits()).translate(_TEXT_LUT)
    out = QImage(lifted, size_px, size_px, mask.bytesPerLine(), QImage.Format.Format_Alpha8)
    return out.copy()  # detach from the temporary buffer


def _ink_rect(mask: QImage, threshold: int = 1) -> QRect | None:
    """Bounding box of the pixels with alpha >= `threshold` in an `Alpha8` mask, or None."""
    data = bytes(mask.constBits())
    if threshold > 1:
        data = data.translate(bytes(a if a >= threshold else 0 for a in range(256)))
    stride, width = mask.bytesPerLine(), mask.width()
    top = bottom = left = right = None
    for y in range(mask.height()):
        row = data[y * stride : y * stride + width]
        if not any(row):
            continue
        first = len(row) - len(row.lstrip(b"\0"))
        last = len(row.rstrip(b"\0")) - 1
        if top is None:
            top = y
        bottom = y
        left = first if left is None else min(left, first)
        right = last if right is None else max(right, last)
    if top is None or bottom is None or left is None or right is None:
        return None
    return QRect(left, top, right - left + 1, bottom - top + 1)


def _centre_shift(box_centre: float, ink_centre: float) -> int:
    """Whole-pixel shift that centres the ink; an exact half pixel goes left or up."""
    return math.ceil(box_centre - ink_centre - 0.5)


def _clamp_shift(
    shift: int, ink_start: int, ink_size: int, box_start: float, box_size: float
) -> int:
    """Limit `shift` so that all ink, faint edges included, stays inside the box."""
    low = math.ceil(box_start) - ink_start
    high = math.floor(box_start + box_size) - (ink_start + ink_size)
    return min(max(shift, low), high) if low <= high else low


def _place_text(text: str, box: QRectF, size_px: int) -> QImage:
    """The lifted text mask, sized `size_px` square, with its drawn ink centred in `box`.

    Starts from `_fit_font`'s size and shrinks by 1 px until the ink actually drawn (hinted,
    after the gamma lift) fits the box, because the tight bounding rect does not match it.
    At `MIN_FONT_PX` the text is centred even if it does not fit.
    """
    condensed = text == "100"
    scratch = 3 * size_px
    origin = QPointF(size_px, 2 * size_px)
    start = _fit_font(text, box).pixelSize()
    mask: QImage | None = None
    ink: QRect | None = None
    for px in range(max(start, MIN_FONT_PX), MIN_FONT_PX - 1, -1):
        mask = _text_mask(text, _make_font(px, condensed), origin, scratch)
        ink = _ink_rect(mask)
        if ink is None or (ink.width() <= box.width() and ink.height() <= box.height()):
            break
    out = bytearray(size_px * size_px)
    if mask is None or ink is None:
        return QImage(bytes(out), size_px, size_px, size_px, QImage.Format.Format_Alpha8).copy()
    # Centre on the clearly visible ink: faint edge pixels from the gamma lift would pull
    # the visible digits off-centre (owner, real tray, 2026-12-09). All ink still stays
    # inside the box, which keeps the 1 px gap to the border.
    seen = _ink_rect(mask, _VISIBLE_ALPHA) or ink
    dx = _centre_shift(box.center().x(), seen.left() + seen.width() / 2)
    dy = _centre_shift(box.center().y(), seen.top() + seen.height() / 2)
    dx = _clamp_shift(dx, ink.left(), ink.width(), box.left(), box.width())
    dy = _clamp_shift(dy, ink.top(), ink.height(), box.top(), box.height())
    data, stride = bytes(mask.constBits()), mask.bytesPerLine()
    for row in range(ink.height()):
        y = ink.top() + dy + row
        if not 0 <= y < size_px:
            continue
        src = (ink.top() + row) * stride + ink.left()
        for col in range(ink.width()):
            x = ink.left() + dx + col
            if 0 <= x < size_px:
                out[y * size_px + x] = data[src + col]
    return QImage(bytes(out), size_px, size_px, size_px, QImage.Format.Format_Alpha8).copy()


def _draw_text(painter: QPainter, text: str, box: QRectF, colour: str) -> None:
    size = painter.device().width()
    layer = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    layer.fill(QColor(colour))
    lp = QPainter(layer)
    lp.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    lp.drawImage(0, 0, _place_text(text, box, size))
    lp.end()
    painter.drawImage(0, 0, layer)


def _draw_shell(painter: QPainter, size_px: int, fill: str, border: str, dashed: bool) -> None:
    """The rounded tile, then its 1 px border (dashed when asked) on top."""
    radius = max(2, round(size_px * 3 / 16))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(fill))
    painter.drawRoundedRect(QRectF(0, 0, size_px, size_px), radius, radius)
    pen = QPen(QColor(border), 1)
    if dashed:
        pen.setDashPattern([2, 2])
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QRectF(0.5, 0.5, size_px - 1, size_px - 1), radius - 0.5, radius - 0.5)
    painter.setPen(Qt.PenStyle.NoPen)


def _draw_bar(
    painter: QPainter, size_px: int, level: int | None, fill: str | None, track: QColor
) -> None:
    """The level bar: a plain track, and the filled part for `level` when given."""
    margin, height = _bar_metrics(size_px)
    width = size_px - 2 * margin
    top = size_px - margin - height
    painter.setBrush(track)
    painter.drawRect(QRectF(margin, top, width, height))
    if level is not None and fill is not None:
        painter.setBrush(QColor(fill))
        painter.drawRect(QRectF(margin, top, round(width * level / 100), height))


def _draw_icon_svg(painter: QPainter, name: str, colour: str) -> None:
    path = assets_dir() / "icons" / name
    renderer = QSvgRenderer(str(path))
    if not renderer.isValid():
        raise FileNotFoundError(f"tray icon SVG missing or invalid: {path}")
    size = painter.device().width()
    inset = max(3, size // 5)
    layer = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    layer.fill(Qt.GlobalColor.transparent)
    lp = QPainter(layer)
    lp.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(lp, QRectF(inset, inset, size - 2 * inset, size - 2 * inset))
    lp.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    lp.fillRect(layer.rect(), QColor(colour))
    lp.end()
    painter.drawImage(0, 0, layer)


def _alpha(colour: str, alpha: float) -> QColor:
    result = QColor(colour)
    result.setAlphaF(alpha)
    return result


def paint_tray_icon(
    variant: TrayVariant,
    level: int | None,
    size_px: int,
    light_taskbar: bool,
) -> QImage:
    """Paint one tray icon at exactly `size_px` for the given taskbar theme."""
    if size_px < MIN_SIZE_PX:
        raise ValueError(f"size must be at least {MIN_SIZE_PX}px: {size_px}")
    if variant is TrayVariant.LEVEL and (level is None or not 0 <= level <= 100):
        raise ValueError(f"level variant needs a level from 0 to 100: {level}")
    if variant is TrayVariant.DISCONNECTED and level is not None and not 0 <= level <= 100:
        raise ValueError(f"level out of range: {level}")
    p = tokens.LIGHT if light_taskbar else tokens.DARK
    neutral_fill = p.surface_container_lowest if light_taskbar else p.surface_container
    image = QImage(size_px, size_px, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    try:
        bar = variant in _BAR_VARIANTS
        box = _digit_box(size_px, bar)
        if variant is TrayVariant.LEVEL:
            assert level is not None
            status = tokens.level_status(level, True).value
            if status == "healthy":
                fill, border, digits = neutral_fill, p.outline, p.on_surface
                bar_fill, track = p.healthy, QColor(p.outline_variant)
            else:
                fill, border = getattr(p, status + "_container"), getattr(p, status)
                digits = getattr(p, "on_" + status + "_container")
                bar_fill, track = border, _alpha(border, 0.3)
            _draw_shell(painter, size_px, fill, border, False)
            if bar:
                _draw_bar(painter, size_px, level, bar_fill, track)
            _draw_text(painter, str(level), box, digits)
        elif variant is TrayVariant.NO_LEVEL:
            _draw_shell(painter, size_px, neutral_fill, p.outline, False)
            if bar:
                _draw_bar(painter, size_px, None, None, QColor(p.outline_variant))
            _draw_text(painter, "–", box, p.on_surface)
        elif variant is TrayVariant.DISCONNECTED:
            _draw_shell(painter, size_px, p.disconnected_container, p.disconnected, True)
            if bar:
                _draw_bar(painter, size_px, None, None, QColor(p.outline_variant))
            text = "–" if level is None else str(level)
            _draw_text(painter, text, box, p.disconnected)
        else:  # NO_DEVICE, NOT_FOUND, BLUETOOTH_OFF: a glyph
            dashed = variant is TrayVariant.NOT_FOUND
            _draw_shell(painter, size_px, p.disconnected_container, p.disconnected, dashed)
            _draw_icon_svg(painter, _ICON_FILES[variant], p.disconnected)
    finally:
        painter.end()
    return image


def make_tray_qicon(
    variant: TrayVariant,
    level: int | None,
    light_taskbar: bool,
    *,
    sizes: tuple[int, ...] = SIZES,
) -> QIcon:
    """A QIcon holding one image painted for each size."""
    icon = QIcon()
    for size in sizes:
        image = paint_tray_icon(variant, level, size, light_taskbar)
        icon.addPixmap(QPixmap.fromImage(image))
    return icon


def taskbar_uses_light_theme() -> bool:
    """Windows' taskbar theme (`SystemUsesLightTheme`); dark when unreadable or not Windows."""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _PERSONALIZE_KEY) as key:
            value, _ = winreg.QueryValueEx(key, "SystemUsesLightTheme")
    except (OSError, ImportError):
        return False
    return value == 1
