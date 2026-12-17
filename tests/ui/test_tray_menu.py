"""TrayMenu: items, token stylesheet, theme switch, callbacks (change 05, task 6.1)."""

import inspect

from PySide6.QtGui import QColor

from budbattery.ui import tokens
from budbattery.ui import tray_menu as tray_menu_module
from budbattery.ui.theme import assets_dir
from budbattery.ui.tray_menu import TrayMenu, menu_stylesheet, tinted_icon


def make_menu(light=True, on_open=lambda: None, on_settings=lambda: None, on_quit=lambda: None):
    return TrayMenu(on_open, on_settings, on_quit, light=light)


def _opaque_colour(icon, size):
    """The colour of the most opaque pixel of the icon's `size` px pixmap (thin strokes of the
    glyph reach alpha 250 of 255 at 16 px, so "opaque" means at least 240)."""
    image = icon.pixmap(size, size).toImage()
    best = max(
        (image.pixelColor(x, y) for x in range(image.width()) for y in range(image.height())),
        key=lambda c: c.alpha(),
    )
    assert best.alpha() >= 240
    return QColor(best.red(), best.green(), best.blue())


def _near(found, expected, tolerance=3):
    want = QColor(expected)
    return all(
        abs(a - b) <= tolerance
        for a, b in (
            (found.red(), want.red()),
            (found.green(), want.green()),
            (found.blue(), want.blue()),
        )
    )


def test_items_and_order(qapp):
    menu = make_menu()
    actions = menu.actions()
    assert [a.text() for a in actions] == ["Open budbattery", "Settings", "", "Quit"]
    assert [a.isSeparator() for a in actions] == [False, False, True, False]
    assert menu.open_action is actions[0]
    assert menu.settings_action is actions[1]
    assert menu.quit_action is actions[3]


def test_no_action_is_checkable(qapp):
    menu = make_menu()
    assert not any(a.isCheckable() for a in menu.actions())


def test_dark_stylesheet_uses_dark_colours_only(qapp):
    css = menu_stylesheet(tokens.DARK)
    assert tokens.DARK.on_surface in css
    assert tokens.DARK.surface_container_high in css
    assert tokens.LIGHT.on_surface not in css
    assert tokens.LIGHT.surface_container_high not in css


def test_set_light_changes_the_stylesheet(qapp):
    menu = make_menu(light=True)
    light_css = menu.styleSheet()
    menu.set_light(False)
    assert menu.styleSheet() != light_css
    assert tokens.DARK.on_surface in menu.styleSheet()
    menu.set_light(True)
    assert menu.styleSheet() == light_css


def test_triggering_calls_the_callbacks(qapp):
    calls = []
    menu = make_menu(on_open=lambda: calls.append("open"), on_quit=lambda: calls.append("quit"))
    menu.open_action.trigger()
    menu.quit_action.trigger()
    assert calls == ["open", "quit"]


def test_settings_calls_its_callback_once(qapp):
    calls = []
    menu = make_menu(on_settings=lambda: calls.append("settings"))
    menu.settings_action.trigger()
    assert calls == ["settings"]


def test_each_action_has_an_icon_with_pixmaps_for_every_scaling_step(qapp):
    menu = make_menu()
    for action in (menu.open_action, menu.settings_action, menu.quit_action):
        assert not action.icon().isNull()
        sizes = sorted((s.width(), s.height()) for s in action.icon().availableSizes())
        assert sizes == [(16, 16), (20, 20), (24, 24), (32, 32)]


def test_icons_are_drawn_in_the_muted_text_colour_of_each_palette(qapp):
    menu = make_menu(light=True)
    for size in (16, 20, 24, 32):
        for action in (menu.open_action, menu.settings_action, menu.quit_action):
            assert _near(_opaque_colour(action.icon(), size), tokens.LIGHT.on_surface_variant)
    menu.set_light(False)
    for action in (menu.open_action, menu.settings_action, menu.quit_action):
        assert _near(_opaque_colour(action.icon(), 16), tokens.DARK.on_surface_variant)


def test_tinted_icon_gives_the_requested_colour_and_keeps_transparency(qapp):
    icon = tinted_icon(assets_dir() / "icons" / "settings.svg", "#112233")
    image = icon.pixmap(32, 32).toImage()
    assert image.pixelColor(0, 0).alpha() == 0  # the corner is outside the glyph
    assert _near(_opaque_colour(icon, 32), "#112233")


def test_the_stylesheet_no_longer_hides_the_icon_column(qapp):
    css = menu_stylesheet(tokens.LIGHT)
    assert "QMenu::icon" not in css
    assert "QMenu::indicator" in css  # the check-mark column stays hidden
    assert f"icon-size: {tokens.SIZES['icon_sm']}px" in css


def test_renders_offscreen_in_both_themes(qapp):
    menu = make_menu()
    for light in (True, False):
        menu.set_light(light)
        image = menu.grab()
        assert not image.isNull()


def test_menu_strings_use_the_traymenu_context():
    text = inspect.getsource(tray_menu_module)
    assert 'self.tr("Open budbattery")' in text and 'self.tr("Quit")' in text
    assert 'self.tr("Settings")' in text
    assert 'translate("Tray"' not in text


def test_a_missing_icon_leaves_the_item_without_one_and_logs(qapp, monkeypatch, tmp_path, caplog):
    """Function first (planner review, change 10): a missing SVG must not stop the menu."""
    import budbattery.ui.tray_menu as tray_menu

    monkeypatch.setattr(tray_menu, "assets_dir", lambda: tmp_path)  # no icons folder there
    with caplog.at_level("WARNING", logger="budbattery.ui.tray_menu"):
        menu = make_menu()
    assert [a.text() for a in menu.actions() if not a.isSeparator()] == [
        "Open budbattery",
        "Settings",
        "Quit",
    ]
    assert all(a.icon().isNull() for a in menu.actions())
    assert sum("showing no icon" in r.getMessage() for r in caplog.records) == 3
