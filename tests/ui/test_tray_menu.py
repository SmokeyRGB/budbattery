"""TrayMenu: items, token stylesheet, theme switch, callbacks (change 05, task 6.1)."""

import inspect

from budbattery.ui import tokens
from budbattery.ui import tray_menu as tray_menu_module
from budbattery.ui.tray_menu import TrayMenu, menu_stylesheet


def make_menu(light=True, on_open=lambda: None, on_quit=lambda: None):
    return TrayMenu(on_open, on_quit, light=light)


def test_items_and_order(qapp):
    menu = make_menu()
    actions = menu.actions()
    assert [a.text() for a in actions] == ["Open budbattery", "", "Quit"]
    assert [a.isSeparator() for a in actions] == [False, True, False]
    assert menu.open_action is actions[0] and menu.quit_action is actions[2]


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


def test_renders_offscreen_in_both_themes(qapp):
    menu = make_menu()
    for light in (True, False):
        menu.set_light(light)
        image = menu.grab()
        assert not image.isNull()


def test_menu_strings_use_the_traymenu_context():
    text = inspect.getsource(tray_menu_module)
    assert 'self.tr("Open budbattery")' in text and 'self.tr("Quit")' in text
    assert 'translate("Tray"' not in text
