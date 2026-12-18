"""Qt side of the design tokens: font registration and the Theme singleton for QML."""

import dataclasses
import logging
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QObject, Qt, Signal, SignalInstance, Slot
from PySide6.QtGui import QFontDatabase, QGuiApplication
from PySide6.QtQml import QQmlEngine, qmlRegisterSingletonType

from budbattery.config import APPEARANCES
from budbattery.ui import tokens
from budbattery.ui.text import camel

logger = logging.getLogger(__name__)

MODES = APPEARANCES  # one list for the file and the theme (change 10, D1)


def assets_dir() -> Path:
    """The `assets` folder: next to the executable's bundle when frozen, else the repo's."""
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "assets"  # type: ignore[attr-defined]
    return Path(__file__).resolve().parents[3] / "assets"


def register_fonts(assets: Path | None = None) -> set[str]:
    """Load every TTF under `<assets>/fonts/<family>/`; return the family names that loaded.

    Logs one warning per folder with a missing, damaged or absent font file. Needs a
    Q(Gui)Application.
    """
    fonts = (assets or assets_dir()) / "fonts"
    loaded: set[str] = set()
    if not fonts.is_dir():
        return loaded
    for folder in sorted(p for p in fonts.iterdir() if p.is_dir()):
        files = sorted(folder.glob("*.ttf"))
        failed = not files
        for file in files:
            font_id = QFontDatabase.addApplicationFont(str(file))
            if font_id == -1:
                failed = True
            else:
                loaded.update(QFontDatabase.applicationFontFamilies(font_id))
        if failed:
            logger.warning(
                "Bundled font %s could not be loaded; using %s", folder.name, tokens.FALLBACK_FAMILY
            )
    return loaded


def _system_is_dark() -> bool:
    return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark


class Theme(QObject):
    """Tokens for QML: current palette, type, spacing, radii, sizes, motion and focus ring."""

    modeChanged = Signal()
    themeChanged = Signal()

    def __init__(
        self,
        families: set[str],
        system_is_dark: Callable[[], bool] | None = None,
        system_changed: SignalInstance | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._families = families
        self._system_is_dark = system_is_dark or _system_is_dark
        self._mode = "system"
        self._dark = self._evaluate()
        if system_changed is None:
            system_changed = QGuiApplication.styleHints().colorSchemeChanged
        system_changed.connect(self._on_system_changed)

    def _evaluate(self) -> bool:
        if self._mode == "system":
            return self._system_is_dark()
        return self._mode == "dark"

    def _refresh(self) -> None:
        dark = self._evaluate()
        if dark != self._dark:
            self._dark = dark
            self.themeChanged.emit()

    @Slot()
    def _on_system_changed(self, *_args: Any) -> None:
        self._refresh()

    def _get_mode(self) -> str:
        return self._mode

    def _set_mode(self, mode: str) -> None:
        if mode not in MODES:
            logger.warning("Ignoring unknown appearance mode %r", mode)
            return
        if mode == self._mode:
            return
        self._mode = mode
        self.modeChanged.emit()
        self._refresh()

    def _palette(self) -> tokens.Palette:
        return tokens.DARK if self._dark else tokens.LIGHT

    def _get_dark(self) -> bool:
        return self._dark

    def _get_color(self) -> dict[str, str]:
        return {
            camel(f.name): getattr(self._palette(), f.name)
            for f in dataclasses.fields(tokens.Palette)
        }

    def _get_focus(self) -> dict[str, Any]:
        role = tokens.FOCUS.ring_color
        return {
            "width": tokens.FOCUS.ring_width_px,
            "offset": tokens.FOCUS.ring_offset_px,
            "color": getattr(self._palette(), role),
        }

    def _get_type(self) -> dict[str, dict[str, Any]]:
        out = {}
        for name, s in tokens.TYPE.items():
            out[camel(name)] = {
                "family": s.family if s.family in self._families else tokens.FALLBACK_FAMILY,
                "pixelSize": s.size_px,
                "weight": s.weight,
                "lineHeight": s.line_height_px,
                "letterSpacing": s.letter_spacing_em * s.size_px,
                "tabular": s.tabular,
            }
        return out

    def _get_space(self) -> dict[str, int]:
        return {camel(k): v for k, v in tokens.SPACING.items()}

    def _get_radius(self) -> dict[str, int]:
        return {camel(k): v for k, v in tokens.RADII.items()}

    def _get_size(self) -> dict[str, int | float]:
        return {camel(k): v for k, v in tokens.SIZES.items()}

    def _get_shadow_color(self) -> str:
        return tokens.SHADOW_COLOUR

    def _get_motion(self) -> dict[str, dict[str, Any]]:
        return {
            camel(k): {"duration": m.duration_ms, "delay": m.delay_ms, "bezier": list(m.bezier)}
            for k, m in tokens.MOTION.items()
        }

    mode = Property(str, _get_mode, _set_mode, notify=modeChanged)
    dark = Property(bool, _get_dark, notify=themeChanged)
    color = Property("QVariantMap", _get_color, notify=themeChanged)
    focus = Property("QVariantMap", _get_focus, notify=themeChanged)
    type = Property("QVariantMap", _get_type, constant=True)
    space = Property("QVariantMap", _get_space, constant=True)
    radius = Property("QVariantMap", _get_radius, constant=True)
    size = Property("QVariantMap", _get_size, constant=True)
    shadowColor = Property(str, _get_shadow_color, constant=True)  # noqa: N815 (QML name)
    motion = Property("QVariantMap", _get_motion, constant=True)


_current: dict[str, Theme] = {}
_registered = False


def _theme_factory(_engine: QQmlEngine) -> Theme:
    theme = _current["theme"]
    # Python keeps ownership; otherwise a destroyed engine would delete the object.
    QQmlEngine.setObjectOwnership(theme, QQmlEngine.ObjectOwnership.CppOwnership)
    return theme


CONTROLS_STYLE = "Basic"


def pin_controls_style() -> None:
    """Use the Basic Qt Quick Controls style on every Windows version (change 11, design D13).

    Without it Qt picks "Windows" on Windows 10 and "FluentWinUI3" on Windows 11 for an unstyled
    `import QtQuick.Controls`, so the two would differ, and the packaged app ships only Basic.
    Must run before the first QML engine loads a control: after that Qt ignores `setStyle()`
    and only prints an error, so the call is skipped when Basic is already set (tests run the
    app more than once). Logs a warning if the style did not take effect."""
    from PySide6.QtQuickControls2 import QQuickStyle

    if QQuickStyle.name() != CONTROLS_STYLE:
        QQuickStyle.setStyle(CONTROLS_STYLE)
    if QQuickStyle.name() != CONTROLS_STYLE:
        logger.warning(
            "Qt Quick Controls style is %r, not %r; controls may fail to load",
            QQuickStyle.name(),
            CONTROLS_STYLE,
        )


def register_theme(theme: Theme) -> None:
    """Expose `theme` to QML as `import Budbattery 1.0` -> `Theme`.

    Safe to call once per app run: the type registers once per process, and the latest theme
    is served to engines created afterwards.
    """
    global _registered
    _current["theme"] = theme
    if not _registered:
        qmlRegisterSingletonType(Theme, "Budbattery", 1, 0, "Theme", _theme_factory)
        _registered = True
