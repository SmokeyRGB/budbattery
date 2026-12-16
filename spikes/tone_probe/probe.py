"""Spike for change 09 (task 1.2, design D6): what QtMultimedia reports for audio files.

Not shipped. Run:

    uv run python spikes/tone_probe/probe.py FILE [FILE ...]
    uv run python spikes/tone_probe/probe.py --pick

For each file a fresh QMediaPlayer loads it; every media status, the duration at LoadedMedia, every
durationChanged and every error is logged with the elapsed milliseconds. A file ends at LoadedMedia
plus 500 ms (late durationChanged), at InvalidMedia or an error, or after a 5 s timeout. One summary
line per file follows. `--pick` opens the native file dialog with the filter of design D6 and prints
the returned path and filter.
"""

import sys
import time
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import QApplication, QFileDialog

TIMEOUT_MS = 5000
GRACE_MS = 500
FILTER = "Audio files (*.wav *.ogg *.flac *.mp3);;All files (*)"


def probe(app: QApplication, path: Path) -> str:
    """Load `path`, log what happens and return the summary line."""
    t0 = time.perf_counter()

    def ms() -> int:
        return round((time.perf_counter() - t0) * 1000)

    def log(text: str) -> None:
        print(f"  [{ms():5d} ms] {text}")

    state = {"result": None, "at_loaded": None, "last": None, "done_ms": None}
    player = QMediaPlayer()
    player.setAudioOutput(QAudioOutput())

    def finish(result: str) -> None:
        if state["result"] is None:
            state["result"] = result
            state["done_ms"] = ms()

    def on_status(status: QMediaPlayer.MediaStatus) -> None:
        log(f"status {status.name}")
        if status == QMediaPlayer.MediaStatus.LoadedMedia and state["at_loaded"] is None:
            state["at_loaded"] = player.duration()
            state["loaded_ms"] = ms()
            log(f"duration at LoadedMedia: {state['at_loaded']} ms")
            QTimer.singleShot(GRACE_MS, lambda: finish("ok"))
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            finish("invalid")

    def on_duration(value: int) -> None:
        state["last"] = value
        log(f"durationChanged {value} ms")

    def on_error(error: QMediaPlayer.Error, message: str) -> None:
        log(f"error {error.name}: {message}")
        if state["result"] is None:
            finish("error")

    player.mediaStatusChanged.connect(on_status)
    player.durationChanged.connect(on_duration)
    player.errorOccurred.connect(on_error)
    QTimer.singleShot(TIMEOUT_MS, lambda: finish("timeout"))

    print(f"{path.name}")
    player.setSource(QUrl.fromLocalFile(str(path.resolve())))
    while state["result"] is None:
        app.processEvents()
        time.sleep(0.005)
    if state["result"] == "timeout":
        log("TIMEOUT")
    player.setSource(QUrl())
    player.deleteLater()
    return (
        f"{path.name}: {state['result']}, duration at LoadedMedia {state['at_loaded']} ms, "
        f"last duration {state['last']} ms, {state['done_ms']} ms to result"
    )


def main(argv: list[str]) -> int:
    app = QApplication(sys.argv[:1])
    if argv == ["--pick"]:
        path, chosen = QFileDialog.getOpenFileName(None, "Choose a tone", "", FILTER)
        print(f"path: {path!r}")
        print(f"filter: {chosen!r}")
        return 0
    if not argv or argv[0].startswith("--"):
        print(__doc__)
        return 2
    summaries = [probe(app, Path(arg)) for arg in argv]
    print("\nSummary")
    for line in summaries:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
