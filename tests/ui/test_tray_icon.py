"""Tray icon painter, offscreen: geometry, colours and determinism, not appearance."""

import os
import sys
import types
from pathlib import Path

import pytest
from PySide6.QtCore import QPointF, QRect, QRectF
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage

from budbattery.ui import tokens
from budbattery.ui.theme import register_fonts
from budbattery.ui.tray_icon import (
    _TEXT_LUT,
    _VISIBLE_ALPHA,
    SIZES,
    TrayVariant,
    _digit_box,
    _fit_font,
    _ink_rect,
    _place_text,
    _text_mask,
    make_tray_qicon,
    paint_tray_icon,
    taskbar_uses_light_theme,
)

SEGOE_SKIP = "Segoe UI not available on the offscreen platform"
STATUSES = ("healthy", "warning", "critical")
THEMES = (("light", True, tokens.LIGHT), ("dark", False, tokens.DARK))
NEUTRAL = (
    TrayVariant.DISCONNECTED,
    TrayVariant.NO_LEVEL,
    TrayVariant.NO_DEVICE,
    TrayVariant.NOT_FOUND,
    TrayVariant.BLUETOOTH_OFF,
)


def _register_segoe() -> bool:
    fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    ids = [
        QFontDatabase.addApplicationFont(str(fonts / name))
        for name in ("segoeui.ttf", "segoeuib.ttf")
        if (fonts / name).is_file()
    ]
    return len(ids) == 2 and -1 not in ids and "Segoe UI" in QFontDatabase.families()


@pytest.fixture(scope="module")
def segoe_available(qapp) -> bool:
    register_fonts()
    return _register_segoe()


@pytest.fixture
def segoe(segoe_available) -> None:
    if not segoe_available:
        pytest.skip(SEGOE_SKIP)


def _near(a: QColor, b: str, tolerance: int) -> bool:
    c = QColor(b)
    return (
        abs(a.red() - c.red()) <= tolerance
        and abs(a.green() - c.green()) <= tolerance
        and abs(a.blue() - c.blue()) <= tolerance
    )


def _pixels(image: QImage):
    for y in range(image.height()):
        for x in range(image.width()):
            yield x, y, image.pixelColor(x, y)


def _bytes(image: QImage) -> bytes:
    return bytes(image.constBits())


def _radius(size: int) -> int:
    return max(2, round(size * 3 / 16))


def _bar_row(size: int) -> int:
    """The middle row of the bar (margin `max(2, s // 8)`, height `max(2, round(s / 12))`)."""
    margin, height = max(2, size // 8), max(2, round(size / 12))
    return size - margin - height + height // 2


def _bar_count(image: QImage, colour: str) -> int:
    """Pixels in the bar's middle row, between the bar margins, near `colour`."""
    size = image.width()
    margin = max(2, size // 8)
    row = _bar_row(size)
    return sum(_near(image.pixelColor(x, row), colour, 8) for x in range(margin, size - margin))


def _uniform_top_edge(image: QImage) -> bool:
    """Is the top edge row between the corner radii one colour?"""
    size = image.width()
    xs = range(_radius(size), size - _radius(size))
    first = image.pixelColor(xs[0], 0)
    return all(
        image.pixelColor(x, 0).alpha() == first.alpha()
        and _near(image.pixelColor(x, 0), first.name(), 8)
        for x in xs
    )


def test_segoe_registered(segoe_available):
    if not segoe_available:
        pytest.skip(SEGOE_SKIP)
    assert "Segoe UI" in QFontDatabase.families()


@pytest.mark.parametrize(("name", "light", "palette"), THEMES)
def test_level_variant_colour(segoe, name, light, palette):
    size = 24
    image = paint_tray_icon(TrayVariant.LEVEL, 12, size, light)
    assert _near(image.pixelColor(0, size // 2), palette.critical, 8)
    row = _bar_row(size)
    assert any(_near(image.pixelColor(x, row), palette.critical, 8) for x in range(size))


@pytest.mark.parametrize(("name", "light", "palette"), THEMES)
def test_non_level_variants_are_neutral(segoe, name, light, palette):
    forbidden = (
        palette.healthy,
        palette.warning,
        palette.critical,
        palette.warning_container,
        palette.critical_container,
    )
    for variant in NEUTRAL:
        for size in SIZES:
            image = paint_tray_icon(variant, 84, size, light)
            for _, _, c in _pixels(image):
                if c.alpha() == 255:
                    for colour in forbidden:
                        assert not _near(c, colour, 8), (variant, size, colour)


def _all_variants(light, size):
    return {
        "level": paint_tray_icon(TrayVariant.LEVEL, 84, size, light),
        "disconnected": paint_tray_icon(TrayVariant.DISCONNECTED, 84, size, light),
        "no_level": paint_tray_icon(TrayVariant.NO_LEVEL, None, size, light),
        "no_device": paint_tray_icon(TrayVariant.NO_DEVICE, None, size, light),
        "not_found": paint_tray_icon(TrayVariant.NOT_FOUND, None, size, light),
        "bluetooth_off": paint_tray_icon(TrayVariant.BLUETOOTH_OFF, None, size, light),
    }


@pytest.mark.parametrize(("name", "light", "palette"), THEMES)
@pytest.mark.parametrize("size", [16, 32])
def test_variants_are_distinguishable(segoe, name, light, palette, size):
    data = [_bytes(i) for i in _all_variants(light, size).values()]
    assert len(set(data)) == len(data)


@pytest.mark.parametrize(("name", "light", "palette"), THEMES)
def test_shared_outline(segoe, name, light, palette):
    for size in SIZES:
        mid, last = size // 2, size - 1
        for key, image in _all_variants(light, size).items():
            for x, y in ((mid, 0), (mid, last), (0, mid), (last, mid)):
                assert image.pixelColor(x, y).alpha() == 255, (key, size, x, y)


@pytest.mark.parametrize(("name", "light", "palette"), THEMES)
def test_bar_follows_the_level(segoe, name, light, palette):
    full = paint_tray_icon(TrayVariant.LEVEL, 100, 32, light)
    low = paint_tray_icon(TrayVariant.LEVEL, 10, 32, light)
    n_full, n_low = _bar_count(full, palette.healthy), _bar_count(low, palette.critical)
    assert n_low >= 1
    assert n_full >= 5 * n_low
    small = paint_tray_icon(TrayVariant.LEVEL, 100, 16, light)
    assert _bar_count(small, palette.healthy) > 0


def test_ink_rect():
    data = bytearray(8 * 8)
    for y in (2, 3, 4):
        for x in (5, 6):
            data[y * 8 + x] = 200
    mask = QImage(bytes(data), 8, 8, 8, QImage.Format.Format_Alpha8)
    assert _ink_rect(mask) == QRect(5, 2, 2, 3)
    empty = QImage(bytes(64), 8, 8, 8, QImage.Format.Format_Alpha8)
    assert _ink_rect(empty) is None
    data[2 * 8 + 7] = 40  # a faint edge pixel
    faint = QImage(bytes(data), 8, 8, 8, QImage.Format.Format_Alpha8)
    assert _ink_rect(faint) == QRect(5, 2, 3, 3)
    assert _ink_rect(faint, 128) == QRect(5, 2, 2, 3)


def test_ink_is_inside_the_box_and_centred(segoe):
    for size in SIZES:
        box = _digit_box(size, True)
        for text in [*map(str, range(101)), "–"]:
            mask = _place_text(text, box, size)
            ink = _ink_rect(mask)
            assert ink is not None, (size, text)
            assert ink.left() >= box.left(), (size, text)
            assert ink.left() + ink.width() <= box.left() + box.width(), (size, text)
            assert ink.top() >= box.top(), (size, text)
            assert ink.top() + ink.height() <= box.top() + box.height(), (size, text)
            # Centred on the clearly visible ink (owner: 16 px "84" looked off-centre when faint
            # edge pixels counted). Only where all ink fills the box may it sit up to 1 px off.
            seen = _ink_rect(mask, _VISIBLE_ALPHA)
            for start, length, box_len, centre in (
                (seen.left(), seen.width(), box.width(), box.center().x()),
                (seen.top(), seen.height(), box.height(), box.center().y()),
            ):
                error = abs(start + length / 2 - centre)
                assert error <= 0.5 or error <= 1.0 and box_len - length <= 2, (size, text)


def test_text_goes_through_a_greyscale_mask(qapp):
    # ClearType on the windows platform put colour fringes on the digits (render sheet,
    # 2026-12-09); an alpha-only mask cannot carry colour. Offscreen never uses ClearType, so
    # the fringe itself is checked on the windows platform by the render tool's run.
    font = _fit_font("84", _digit_box(16, False))
    mask = _text_mask("84", font, QPointF(2, 12), 16)
    assert mask.format() == QImage.Format.Format_Alpha8
    assert max(mask.pixelColor(x, y).alpha() for x in range(16) for y in range(16)) == 255


def test_hundred_is_condensed(segoe):
    font = _fit_font("100", _digit_box(20, True))
    assert font.stretch() == QFont.Stretch.Condensed
    assert _fit_font("88", _digit_box(20, True)).stretch() != QFont.Stretch.Condensed


def test_text_lift_is_monotonic_and_keeps_the_ends():
    assert _TEXT_LUT[0] == 0 and _TEXT_LUT[255] == 255
    assert all(a <= b for a, b in zip(_TEXT_LUT, _TEXT_LUT[1:], strict=False))
    assert _TEXT_LUT[128] > 128  # lifts partial coverage


def test_sizes(qapp):
    sizes = make_tray_qicon(TrayVariant.LEVEL, 50, False).availableSizes()
    assert sorted((s.width(), s.height()) for s in sizes) == [(n, n) for n in SIZES]


def test_app_light_taskbar_dark(monkeypatch):
    # The app theme (AppsUseLightTheme) must not decide the tray icon's theme.
    _fake_winreg(monkeypatch, values={"AppsUseLightTheme": 1, "SystemUsesLightTheme": 0})
    assert taskbar_uses_light_theme() is False


def test_app_dark_taskbar_light(monkeypatch):
    _fake_winreg(monkeypatch, values={"AppsUseLightTheme": 0, "SystemUsesLightTheme": 1})
    assert taskbar_uses_light_theme() is True


@pytest.mark.parametrize(("name", "light", "palette"), THEMES)
def test_contrast(name, light, palette):
    taskbar = tokens.TASKBAR[name]
    neutral = palette.surface_container_lowest if light else palette.surface_container
    # (digits, fill, border) per variant row of the design table
    rows = [
        (palette.on_surface, neutral, palette.outline),  # level healthy, no level
        (palette.on_warning_container, palette.warning_container, palette.warning),
        (palette.on_critical_container, palette.critical_container, palette.critical),
        (palette.disconnected, palette.disconnected_container, palette.disconnected),
    ]
    for digits, fill, border in rows:
        assert tokens.contrast_ratio(digits, fill) >= 4.5, (digits, fill)
        assert tokens.contrast_ratio(border, taskbar) >= 3, (border, taskbar)
    # glyph variants: glyph on the disconnected fill
    glyph, fill = palette.disconnected, palette.disconnected_container
    assert tokens.contrast_ratio(glyph, fill) >= 3


@pytest.mark.parametrize("light", [True, False])
def test_dashed_borders(light):
    for size in (16, 32):
        assert not _uniform_top_edge(paint_tray_icon(TrayVariant.DISCONNECTED, 84, size, light))
    assert _uniform_top_edge(paint_tray_icon(TrayVariant.NO_DEVICE, None, 32, light))


def test_deterministic(segoe):
    a = paint_tray_icon(TrayVariant.LEVEL, 42, 24, True)
    b = paint_tray_icon(TrayVariant.LEVEL, 42, 24, True)
    assert _bytes(a) == _bytes(b)


def _fake_winreg(monkeypatch, value=None, error=None, values=None):
    class Key:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def open_key(root, path):
        if error:
            raise error
        return Key()

    def query(name):
        if values is None:
            return value
        if name not in values:
            raise FileNotFoundError(name)
        return values[name]

    fake = types.SimpleNamespace(
        HKEY_CURRENT_USER=object(),
        OpenKey=open_key,
        QueryValueEx=lambda key, name: (query(name), 4),
    )
    monkeypatch.setitem(sys.modules, "winreg", fake)


def test_taskbar_theme_light(monkeypatch):
    _fake_winreg(monkeypatch, value=1)
    assert taskbar_uses_light_theme() is True


def test_taskbar_theme_dark(monkeypatch):
    _fake_winreg(monkeypatch, value=0)
    assert taskbar_uses_light_theme() is False


def test_taskbar_theme_missing_key_is_dark(monkeypatch):
    _fake_winreg(monkeypatch, error=FileNotFoundError())
    assert taskbar_uses_light_theme() is False


@pytest.mark.parametrize(
    ("variant", "level", "size"),
    [
        (TrayVariant.LEVEL, 101, 16),
        (TrayVariant.LEVEL, None, 16),
        (TrayVariant.LEVEL, 50, 15),
    ],
)
def test_invalid_inputs(qapp, variant, level, size):
    with pytest.raises(ValueError):
        paint_tray_icon(variant, level, size, True)


def test_box_is_inside_image():
    assert QRectF(0, 0, 16, 16).contains(_digit_box(16, False))
