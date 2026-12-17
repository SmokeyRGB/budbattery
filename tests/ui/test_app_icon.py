"""The app icon (change 11, design D12, D14)."""

from PySide6.QtGui import QColor

from budbattery.ui import tokens
from budbattery.ui.app_icon import APP_ICON_SIZES, app_icon, app_icon_images, render_app_icon


def test_images_cover_every_icon_size(qapp):
    images = app_icon_images()
    assert [(i.width(), i.height()) for i in images] == [(s, s) for s in APP_ICON_SIZES]


def test_icon_is_the_dark_tile(qapp):
    image = render_app_icon(256)
    assert image.pixelColor(0, 0).alpha() == 0  # rounded corner stays transparent
    fill = QColor(tokens.DARK.surface_container)
    centre_left = image.pixelColor(40, 70)  # inside the border, beside the glyph
    assert (centre_left.red(), centre_left.green(), centre_left.blue()) == (
        fill.red(),
        fill.green(),
        fill.blue(),
    )


def test_app_icon_holds_every_size(qapp):
    sizes = sorted(s.width() for s in app_icon().availableSizes())
    assert sizes == sorted(APP_ICON_SIZES)
