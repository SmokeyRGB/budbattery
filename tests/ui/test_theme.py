"""Theme singleton and font registration, offscreen."""

import logging
import shutil

import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtQml import QQmlComponent, QQmlEngine

from budbattery.ui import tokens
from budbattery.ui.theme import Theme, assets_dir, register_fonts, register_theme


class FakeScheme(QObject):
    """Injectable colour-scheme source."""

    changed = Signal()

    def __init__(self, dark: bool) -> None:
        super().__init__()
        self.dark = dark

    def is_dark(self) -> bool:
        return self.dark


def make_theme(dark: bool, families=frozenset()):
    source = FakeScheme(dark)
    theme = Theme(set(families), source.is_dark, source.changed)
    return theme, source


def test_default_follows_windows(qapp):
    theme, _ = make_theme(dark=True)
    assert theme.mode == "system"
    assert theme.dark is True
    assert theme.color["surface"] == tokens.DARK.surface
    assert theme.color["onSurfaceVariant"] == tokens.DARK.on_surface_variant


def test_live_switch(qapp):
    theme, source = make_theme(dark=True)
    seen = []
    theme.themeChanged.connect(lambda: seen.append(1))
    source.dark = False
    source.changed.emit()
    assert seen == [1]
    assert theme.color["surface"] == tokens.LIGHT.surface
    source.changed.emit()  # no real change: no second signal
    assert seen == [1]


def test_explicit_choice_wins(qapp):
    theme, source = make_theme(dark=True)
    theme.mode = "light"
    assert theme.dark is False
    assert theme.color["surface"] == tokens.LIGHT.surface
    source.changed.emit()
    assert theme.dark is False
    theme.mode = "system"
    assert theme.dark is True


def test_invalid_mode_is_ignored_with_a_warning(qapp, caplog):
    theme, _ = make_theme(dark=False)
    with caplog.at_level(logging.WARNING):
        theme.mode = "sepia"
    assert theme.mode == "system"
    assert any("sepia" in r.getMessage() for r in caplog.records)


def test_focus_uses_current_palette(qapp):
    theme, _ = make_theme(dark=True)
    assert theme.focus["color"] == tokens.DARK.primary
    assert theme.focus["width"] == 2


def test_bundled_fonts_register(qapp):
    families = register_fonts()
    assert {"Plus Jakarta Sans", "Instrument Sans"} <= families
    available = set(QFontDatabase.families())
    assert {"Plus Jakarta Sans", "Instrument Sans"} <= available


def test_font_file_missing(qapp, tmp_path, caplog):
    assets = tmp_path / "assets"
    shutil.copytree(assets_dir() / "fonts", assets / "fonts")
    for ttf in (assets / "fonts" / "InstrumentSans").glob("*.ttf"):
        ttf.unlink()
    with caplog.at_level(logging.WARNING):
        families = register_fonts(assets)
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "InstrumentSans" in warnings[0].getMessage()
    source = FakeScheme(False)
    theme = Theme(families, source.is_dark, source.changed)
    assert theme.type["bodyMd"]["family"] == tokens.FALLBACK_FAMILY
    assert theme.type["displayHero"]["family"] == "Plus Jakarta Sans"


def test_type_map_values(qapp):
    theme, _ = make_theme(dark=False, families={"Plus Jakarta Sans"})
    hero = theme.type["displayHero"]
    assert hero["pixelSize"] == 44
    assert hero["letterSpacing"] == pytest.approx(-0.03 * 44)
    assert hero["tabular"] is True


def test_qml_reads_theme(qapp):
    theme, source = make_theme(dark=True)
    register_theme(theme)
    engine = QQmlEngine()
    component = QQmlComponent(engine)
    component.setData(
        b"import QtQuick\nimport Budbattery\nQtObject { property string c: Theme.color.surface }",
        "file:///test.qml",
    )
    obj = component.create()
    assert obj is not None, component.errorString()
    assert obj.property("c").lower() == tokens.DARK.surface.lower()
    source.dark = False
    source.changed.emit()
    assert obj.property("c").lower() == tokens.LIGHT.surface.lower()


def test_sizes_and_shadow_colour_reach_qml_with_camel_case_keys(qapp):
    theme, _ = make_theme(dark=False)
    assert theme.size["popupCardWidth"] == 380
    assert theme.size["shadowOpacityDark"] == 0.45
    assert set(theme.size) == {
        "".join(p.capitalize() if i else p for i, p in enumerate(k.split("_")))
        for k in tokens.SIZES
    }
    assert theme.shadowColor == tokens.SHADOW_COLOUR


def test_pin_controls_style_selects_basic(qapp):
    from PySide6.QtQuickControls2 import QQuickStyle

    from budbattery.ui.theme import CONTROLS_STYLE, pin_controls_style

    pin_controls_style()
    assert CONTROLS_STYLE == "Basic"
    assert QQuickStyle.name() == "Basic"


def test_pin_controls_style_warns_when_the_style_does_not_take(qapp, monkeypatch, caplog):
    # review finding: Qt ignores setStyle() once Controls QML has loaded, without telling the app
    from PySide6.QtQuickControls2 import QQuickStyle

    from budbattery.ui.theme import pin_controls_style

    monkeypatch.setattr(QQuickStyle, "name", staticmethod(lambda: "Windows"))
    monkeypatch.setattr(QQuickStyle, "setStyle", staticmethod(lambda name: None))
    with caplog.at_level(logging.WARNING):
        pin_controls_style()
    assert "'Windows', not 'Basic'" in caplog.text
