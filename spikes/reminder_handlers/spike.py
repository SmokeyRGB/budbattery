"""Spike for change 08 (design D3, D4, D5): dialog focus, audio output and toast on Windows 10.

Run:  uv run python spikes/reminder_handlers/spike.py [--sound PATH ...] [--delay-s N] [--smoke]

Log lines are printed to stdout as `HH:MM:SS.mmm message`. A tray icon offers "Show dialog in N s",
one "Play <file>" per --sound, "Show toast" and "Quit". `--smoke` builds everything without a
tray, shows nothing, plays nothing, prints "smoke ok" and exits.

Owner run steps

1.4 Dialog focus (the dialog appears by itself after --delay-s seconds)
  1. Start the spike, then click into Notepad (or a chat) and keep typing, including Enter,
     until the dialog has appeared. Expect: the text and Enter go to Notepad, the dialog stays
     open, the log says "shown ... active=False".
  2. Click a bare spot of the dialog. Expect: "activate requested" and active=True.
  3. Press Tab, Up/Down, Enter or Space on a focused button, Esc. Expect: a focus border, N
     changes, buttons answer, Esc answers "got it". Note any key that does nothing.
  4. Show it again (tray menu), click the desktop. Expect: the dialog stays open.

1.5 Audio (start with --sound for one or two WAV/OGG/MP3/FLAC files)
  1. Headset not connected: tray "Play <file>". Note the device in the log, whether you hear it,
     and the "ms to playing" value.
  2. Connect the headset, wait 10 s, play again. Expect: the log names the headset and the sound
     comes out there. Note if it still plays on the speakers.
  3. Disconnect the headset and play again. Expect: the speakers; note any error line.
  4. Play the first file right after starting the spike. Note the delay of that first play.

1.6 Toast
  1. Tray "Show toast". Note: does it appear, with the tile icon, title and text?
  2. Does Windows play its own sound with it? Does clicking it log "toast clicked"?
  3. Repeat with Focus Assist on (priority only / alarms only). Note whether it is hidden.

Percent format is `84%` everywhere. Synthetic data only.
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtMultimedia import QAudioOutput, QMediaDevices, QMediaPlayer
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon

from budbattery.ui.theme import Theme, register_fonts, register_theme

HERE = Path(__file__).resolve().parent
NO_FOCUS = Qt.WindowType.WindowDoesNotAcceptFocus


def log(msg: str) -> None:
    now = datetime.now()
    print(f"{now:%H:%M:%S}.{now.microsecond // 1000:03d} {msg}", flush=True)


class Controller(QObject):
    """Bridge between Dialog.qml and the spike. `window` is set after the dialog is created."""

    def __init__(self) -> None:
        super().__init__()
        self.window = None

    def _probe(self, what: str) -> None:
        focus = QGuiApplication.focusWindow()
        log(f"{what}: active={self.window.isActive()} focus_is_dialog={focus is self.window}")

    @Slot()
    def activateForKeyboard(self) -> None:  # noqa: N802 (QML name)
        self.window.setFlag(NO_FOCUS, False)
        self.window.requestActivate()
        log("activate requested")
        QTimer.singleShot(300, lambda: self._probe("after activate"))

    @Slot(str)
    def answer(self, text: str) -> None:
        log(f"answer: {text}")
        self.window.hide()

    @Slot(str)
    def log(self, text: str) -> None:
        log(text)


def show_dialog(window) -> None:
    window.setFlag(NO_FOCUS, True)
    area = QGuiApplication.primaryScreen().availableGeometry()
    window.setPosition(
        area.x() + (area.width() - window.width()) // 2,
        area.y() + (area.height() - window.height()) // 2,
    )
    window.show()
    log("shown")
    QTimer.singleShot(
        300,
        lambda: log(
            f"after show: active={window.isActive()} focus_window={QGuiApplication.focusWindow()}"
        ),
    )


class Audio:
    """One player and one output; the output device is re-read on every play (design D3)."""

    def __init__(self) -> None:
        self.player = QMediaPlayer()
        self.output = QAudioOutput()
        self.player.setAudioOutput(self.output)
        self.devices = QMediaDevices()
        self.t0 = 0.0
        self.devices.audioOutputsChanged.connect(
            lambda: log(
                f"outputs changed, default: {QMediaDevices.defaultAudioOutput().description()}"
            )
        )
        self.player.playbackStateChanged.connect(self._state)
        self.player.mediaStatusChanged.connect(self._status)
        self.player.errorOccurred.connect(lambda err, text: log(f"audio error: {err} {text}"))

    def _ms(self) -> int:
        return round((time.monotonic() - self.t0) * 1000)

    def _state(self, state) -> None:
        if state == QMediaPlayer.PlaybackState.PlayingState:
            log(f"playing after {self._ms()} ms")

    def _status(self, status) -> None:
        if status in (QMediaPlayer.MediaStatus.LoadedMedia, QMediaPlayer.MediaStatus.BufferedMedia):
            log(f"{status.name} after {self._ms()} ms")

    def play(self, path: str) -> None:
        device = QMediaDevices.defaultAudioOutput()
        self.output.setDevice(device)
        log(f"play {Path(path).name} on: {device.description()}")
        # Start the clock before setSource: it can report LoadedMedia synchronously.
        self.t0 = time.monotonic()
        self.player.stop()
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.play()


def build_tray(app, args, window, audio) -> QSystemTrayIcon | None:
    if not QSystemTrayIcon.isSystemTrayAvailable():
        log("no system tray available, tray skipped")
        return None
    icon = app.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxInformation)
    tray = QSystemTrayIcon(icon)
    menu = QMenu()
    menu.addAction(f"Show dialog in {args.delay_s} s").triggered.connect(
        lambda: QTimer.singleShot(args.delay_s * 1000, lambda: show_dialog(window))
    )
    for path in args.sound:
        menu.addAction(f"Play {Path(path).name}").triggered.connect(
            lambda _=False, p=path: audio.play(p)
        )

    def toast() -> None:
        log("toast requested")
        tray.showMessage("Example Buds — 14%", "Your 15% reminder", tray.icon(), 10000)

    menu.addAction("Show toast").triggered.connect(toast)
    menu.addAction("Quit").triggered.connect(app.quit)
    tray.setContextMenu(menu)
    tray.messageClicked.connect(lambda: log("toast clicked"))
    tray.show()
    tray._menu = menu  # keep the menu alive
    return tray


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--smoke", action="store_true", help="create everything, check, exit")
    parser.add_argument("--sound", action="append", default=[], metavar="PATH")
    parser.add_argument("--delay-s", type=int, default=5)
    args = parser.parse_args()

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    register_theme(Theme(register_fonts()))

    engine = QQmlEngine()
    controller = Controller()
    component = QQmlComponent(engine, QUrl.fromLocalFile(str(HERE / "Dialog.qml")))
    window = component.createWithInitialProperties({"controller": controller})
    if window is None:
        for error in component.errors():
            log(f"QML error: {error.toString()}")
        return 1
    controller.window = window
    audio = Audio()
    tray = build_tray(app, args, window, audio)

    if args.smoke:

        def check() -> None:
            flags = window.flags()
            ok = bool(flags & NO_FOCUS) and bool(flags & Qt.WindowType.WindowStaysOnTopHint)
            if ok:
                print("smoke ok")
            app.exit(0 if ok else 1)

        QTimer.singleShot(0, check)
    else:
        log(f"dialog in {args.delay_s} s")
        QTimer.singleShot(args.delay_s * 1000, lambda: show_dialog(window))
    code = app.exec()
    del tray
    return code


if __name__ == "__main__":
    sys.exit(main())
