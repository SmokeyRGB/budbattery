"""Spike for change 00 (task 6.1): frameless QML popup next to the tray icon. Not shipped."""

import argparse
import sys
import time
from pathlib import Path

from PySide6.QtCore import Q_ARG, QMetaObject, QRect, QTimer, QUrl, qInstallMessageHandler
from PySide6.QtGui import QActionGroup, QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from budbattery.ui.theme import MODES, Theme, assets_dir, register_fonts, register_theme
from budbattery.ui.tray_icon import TrayVariant, make_tray_qicon, taskbar_uses_light_theme

HERE = Path(__file__).resolve().parent
GAP = 8  # Theme.space.gutterSm; also read from the theme below
REOPEN_GUARD_S = 0.3  # a tray click that hid the popup by focus loss must not reopen it


def popup_position(
    tray: QRect, avail: QRect, full: QRect, width: int, height: int, margin: int, gap: int
) -> tuple[int, int]:
    """Window position that puts the visible card `gap` px from the tray side, then clamped."""
    if tray.isEmpty():
        x = avail.right() + 1 - gap - width + margin
        y = avail.bottom() + 1 - gap - height + margin
    elif avail.left() > full.left():  # taskbar on the left
        x = avail.left() + gap - margin
        y = tray.bottom() + 1 - height + margin
    elif avail.right() < full.right():  # taskbar on the right
        x = avail.right() + 1 - gap - width + margin
        y = tray.bottom() + 1 - height + margin
    elif avail.top() > full.top():  # taskbar on top
        x = tray.right() + 1 - width + margin
        y = avail.top() + gap - margin
    else:  # bottom
        x = tray.right() + 1 - width + margin
        y = avail.bottom() + 1 - gap - height + margin
    x = max(avail.left() - margin, min(x, avail.right() + 1 - width + margin))
    y = max(avail.top() - margin, min(y, avail.bottom() + 1 - height + margin))
    return x, y


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--open", action="store_true", help="open the popup once at start")
    parser.add_argument(
        "--reopen-after", type=int, metavar="MS", help="hide at MS ms, open again 400 ms later"
    )
    parser.add_argument("--trace", action="store_true", help="log visibility and focus changes")
    parser.add_argument("--quit-after", type=int, metavar="MS", help="quit after MS milliseconds")
    parser.add_argument(
        "--mode",
        metavar="MODE[,MODE...]",
        help="system|light|dark; a comma list is applied one entry per 400 ms after start",
    )
    args = parser.parse_args()
    modes = args.mode.split(",") if args.mode else []
    if any(m not in MODES for m in modes):
        parser.error(f"--mode entries must be one of {', '.join(MODES)}")

    # Qt's default handler does not reach this console on Windows; console.log needs it.
    qInstallMessageHandler(
        lambda _mode, _context, message: print(message, file=sys.stderr, flush=True)
    )
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    families = register_fonts()
    theme = Theme(families)
    register_theme(theme)

    tray = QSystemTrayIcon(make_tray_qicon(TrayVariant.LEVEL, 84, taskbar_uses_light_theme()))
    tray.setToolTip("Example Buds — 84%")

    engine = QQmlApplicationEngine()
    engine.warnings.connect(
        lambda ws: [print("QML warning:", w.toString(), file=sys.stderr) for w in ws]
    )
    engine.rootContext().setContextProperty("assetsUrl", QUrl.fromLocalFile(str(assets_dir())))
    engine.load(QUrl.fromLocalFile(str(HERE / "Popup.qml")))
    if not engine.rootObjects():
        print("Popup.qml failed to load", file=sys.stderr)
        return 1
    popup = engine.rootObjects()[0]

    if args.trace:
        t0 = time.monotonic()

        def trace(what: str) -> None:
            print(f"{(time.monotonic() - t0) * 1000:7.0f} ms  {what}", flush=True)

        popup.visibleChanged.connect(lambda: trace(f"visible={popup.isVisible()}"))
        popup.activeChanged.connect(lambda: trace(f"active={popup.isActive()}"))
        tray.activated.connect(lambda reason: trace(f"tray {reason.name}"))

    last_hidden = [0.0]
    popup.visibleChanged.connect(
        lambda: popup.isVisible() or last_hidden.__setitem__(0, time.monotonic())
    )

    def open_popup() -> None:
        geometry = tray.geometry()
        screen = QGuiApplication.screenAt(geometry.center()) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry()
        margin = theme.space["gutterXl"]
        x, y = popup_position(
            geometry,
            avail,
            screen.geometry(),
            popup.width(),
            popup.height(),
            margin,
            theme.space["gutterSm"],
        )
        print(f"tray geometry: {geometry}", flush=True)
        print(f"available geometry: {avail}", flush=True)
        print(f"popup size: {popup.width()}x{popup.height()}, position: ({x}, {y})", flush=True)
        QMetaObject.invokeMethod(popup, "show_at", Q_ARG("QVariant", x), Q_ARG("QVariant", y))

    def dismiss_popup() -> None:
        QMetaObject.invokeMethod(popup, "dismiss")

    def toggle_popup() -> None:
        if popup.isVisible():
            dismiss_popup()
        elif time.monotonic() - last_hidden[0] > REOPEN_GUARD_S:
            open_popup()

    def print_metrics() -> None:
        QMetaObject.invokeMethod(popup, "printMetrics")

    tray.activated.connect(
        lambda reason: (
            toggle_popup() if reason == QSystemTrayIcon.ActivationReason.Trigger else None
        )
    )

    menu = QMenu()
    appearance = menu.addMenu("Appearance")
    group = QActionGroup(menu)
    group.setExclusive(True)
    for mode in MODES:
        action = appearance.addAction(mode.capitalize())
        action.setCheckable(True)
        action.setChecked(mode == theme.mode)
        action.triggered.connect(lambda _checked=False, m=mode: setattr(theme, "mode", m))
        group.addAction(action)
    menu.addAction("Print metrics").triggered.connect(print_metrics)
    menu.addSeparator()
    menu.addAction("Quit").triggered.connect(app.quit)
    tray.setContextMenu(menu)
    tray.show()
    app.aboutToQuit.connect(tray.hide)

    if args.open:
        QTimer.singleShot(200, open_popup)
        QTimer.singleShot(400, print_metrics)
    if args.reopen_after is not None:
        QTimer.singleShot(args.reopen_after, dismiss_popup)
        QTimer.singleShot(args.reopen_after + 400, open_popup)
    for i, mode in enumerate(modes):
        QTimer.singleShot(600 + 400 * i, lambda m=mode: setattr(theme, "mode", m))
    if args.quit_after is not None:
        QTimer.singleShot(args.quit_after, app.quit)

    code = app.exec()
    del engine  # destroy QML objects before the theme singleton goes away
    return code


if __name__ == "__main__":
    sys.exit(main())
