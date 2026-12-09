"""Live tray icon demo with a menu to switch variant and level (not shipped)."""

import sys

from PySide6.QtGui import QAction, QActionGroup, QGuiApplication
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from budbattery.ui.theme import register_fonts
from budbattery.ui.tray_icon import (
    TrayVariant,
    make_tray_qicon,
    taskbar_uses_light_theme,
)

LEVELS = (0, 5, 15, 16, 30, 31, 84, 99, 100)
TOOLTIP = "Example Buds — 84%"


class Demo:
    """Holds the tray icon and the current choices."""

    def __init__(self, app: QApplication) -> None:
        self.app = app
        self.variant = TrayVariant.LEVEL
        self.level = 84
        self.light = taskbar_uses_light_theme()
        self.tray = QSystemTrayIcon()
        self.tray.setToolTip(TOOLTIP)
        self.tray.activated.connect(self._on_activated)
        self.menu = self._build_menu()
        self.tray.setContextMenu(self.menu)
        self.repaint()
        self.tray.show()

    def _choice_menu(self, parent: QMenu, title: str, items, current, setter) -> None:
        sub = parent.addMenu(title)
        group = QActionGroup(sub)
        group.setExclusive(True)
        for item in items:
            action = QAction(str(item), sub, checkable=True)
            action.setChecked(item == current)
            action.triggered.connect(lambda _checked=False, value=item: setter(value))
            group.addAction(action)
            sub.addAction(action)

    def _build_menu(self) -> QMenu:
        menu = QMenu()
        self._choice_menu(
            menu, "Variant", [v.value for v in TrayVariant], self.variant.value, self._set_variant
        )
        self._choice_menu(menu, "Level", LEVELS, self.level, self._set_level)
        menu.addAction("Re-read taskbar theme", self._reread_theme)
        menu.addAction("Print geometry", self.print_geometry)
        menu.addSeparator()
        menu.addAction("Quit", self.app.quit)
        return menu

    def _set_variant(self, value: str) -> None:
        self.variant = TrayVariant(value)
        self.repaint()

    def _set_level(self, level: int) -> None:
        self.level = level
        self.repaint()

    def _reread_theme(self) -> None:
        self.light = taskbar_uses_light_theme()
        self.repaint()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.print_geometry()

    def print_geometry(self) -> None:
        ratio = QGuiApplication.primaryScreen().devicePixelRatio()
        print(f"geometry={self.tray.geometry()} devicePixelRatio={ratio}", flush=True)

    def repaint(self) -> None:
        self.tray.setIcon(make_tray_qicon(self.variant, self.level, self.light))
        print(
            f"variant={self.variant.value} level={self.level} "
            f"taskbar={'light' if self.light else 'dark'}",
            flush=True,
        )


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    register_fonts()
    available = QSystemTrayIcon.isSystemTrayAvailable()
    print(f"System tray available: {available}", flush=True)
    if not available:
        return 1
    demo = Demo(app)
    print("Started; right-click the tray icon for the menu.", flush=True)
    code = app.exec()
    demo.tray.hide()
    return code


if __name__ == "__main__":
    sys.exit(main())
