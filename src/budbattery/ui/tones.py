"""Tones: the shipped catalog, the id resolver and the player (change 08, design D3).

A tone id is a shipped id (`chime`), `custom/<file name>` (a file in the user's tones folder,
created by change 09) or `None` for the default tone. The resolver is pure; `TonePlayer` plays the
resolved file through QtMultimedia on the UI thread.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PySide6.QtCore import QT_TRANSLATE_NOOP, QCoreApplication, QObject, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaDevices, QMediaPlayer

from budbattery.reminders import Reminder

log = logging.getLogger(__name__)

CUSTOM_PREFIX = "custom/"
SUPPORTED_EXTENSIONS = (".wav", ".ogg", ".flac", ".mp3")
UPLOAD_TEMP_PREFIX = ".upload-"  # a copy in progress (change 09)


@dataclass(frozen=True)
class Tone:
    id: str
    file: str  # file name in the assets folder of the tones
    name: str  # display name, translated where it is shown (change 09)


# The owner's choice (change 08 task 2.2); sources and licences are in assets/LICENSES.md.
SHIPPED: tuple[Tone, ...] = (
    Tone("chime", "chime.wav", QT_TRANSLATE_NOOP("tones", "Chime")),
    Tone("synth", "synth.ogg", QT_TRANSLATE_NOOP("tones", "Synth")),
    Tone("marimba", "marimba.wav", QT_TRANSLATE_NOOP("tones", "Marimba")),
    Tone("bird", "bird.ogg", QT_TRANSLATE_NOOP("tones", "Bird")),
    Tone("ethereal", "ethereal.wav", QT_TRANSLATE_NOOP("tones", "Ethereal")),
    Tone("hum", "hum.wav", QT_TRANSLATE_NOOP("tones", "Hum")),
    Tone("chord", "chord.flac", QT_TRANSLATE_NOOP("tones", "Chord")),
)
DEFAULT_TONE = "chime"


def _existing(path: Path) -> Path | None:
    return path if path.is_file() else None


def resolve(tone_id: str | None, assets_dir: Path, custom_dir: Path) -> Path | None:
    """The file for `tone_id`, or None for an unknown id, an invalid custom name or a missing
    file. `None` resolves to the default tone."""
    if tone_id is None:
        tone_id = DEFAULT_TONE
    if tone_id.startswith(CUSTOM_PREFIX):
        name = tone_id[len(CUSTOM_PREFIX) :]
        if not name or any(bad in name for bad in ("/", "\\", "..", ":")):
            return None
        return _existing(custom_dir / name)
    for tone in SHIPPED:
        if tone.id == tone_id:
            return _existing(assets_dir / tone.file)
    return None


def display_name(
    tone_id: str | None, custom_dir: Path, assets_dir: Path | None = None
) -> tuple[str, bool]:
    """The name to show for `tone_id` and whether the tone is missing (change 09, design D5).

    A shipped tone is missing only when `assets_dir` is given and its file is absent."""
    if tone_id is None:
        tone_id = DEFAULT_TONE
    if tone_id.startswith(CUSTOM_PREFIX):
        name = tone_id[len(CUSTOM_PREFIX) :]
        stem = Path(name).stem or name
        return stem, resolve(tone_id, Path(), custom_dir) is None
    for tone in SHIPPED:
        if tone.id == tone_id:
            missing = assets_dir is not None and not (assets_dir / tone.file).is_file()
            return QCoreApplication.translate("tones", tone.name), missing
    return tone_id, True


def list_custom(custom_dir: Path) -> list[str]:
    """Ids of the uploaded tones in `custom_dir`, sorted by name, case-insensitive."""
    if not custom_dir.is_dir():
        return []
    names = [
        entry.name
        for entry in custom_dir.iterdir()
        if entry.is_file()
        and not entry.name.startswith(UPLOAD_TEMP_PREFIX)
        and entry.suffix.lower() in SUPPORTED_EXTENSIONS
    ]
    return [CUSTOM_PREFIX + name for name in sorted(names, key=lambda n: (n.lower(), n))]


class TonePlayer(QObject):
    """Plays one tone at a time; a new `play` replaces the one still playing.

    `player`, `output` and `default_device` are injectable for tests; the defaults are the real
    QtMultimedia objects. The output device is set from the default device on every play,
    because the headphones become the default output when they connect (design D3).
    """

    def __init__(
        self,
        assets_dir: Path,
        custom_dir: Path,
        *,
        player: Any = None,
        output: Any = None,
        default_device: Callable[[], Any] = QMediaDevices.defaultAudioOutput,
    ) -> None:
        super().__init__()
        self._assets_dir = assets_dir
        self._custom_dir = custom_dir
        self._default_device = default_device
        self._player = player if player is not None else QMediaPlayer(self)
        self._output = output if output is not None else QAudioOutput(self)
        self._output.setVolume(1.0)  # the Windows mixer controls loudness
        self._player.setAudioOutput(self._output)
        self._player.errorOccurred.connect(self._on_error)
        self._playing_default = False

    def play_for(self, reminder: Reminder, name: str) -> None:
        """The tone handler of `ReminderActions` (the device name is not used)."""
        self.play(reminder.tone)

    def play(self, tone_id: str | None) -> None:
        wants_default = tone_id is None or tone_id == DEFAULT_TONE
        path = resolve(tone_id, self._assets_dir, self._custom_dir)
        if path is None and not wants_default:
            log.warning("tone %r not found; playing the default tone", tone_id)
            wants_default = True
            path = resolve(None, self._assets_dir, self._custom_dir)
        if path is None:
            log.error("the default tone %r is missing; no sound", DEFAULT_TONE)
            return
        self._start(path, wants_default)

    def stop(self) -> None:
        self._player.stop()

    def release(self) -> None:
        """Stop and let go of the file, so Windows lets it be deleted (change 09, design D11)."""
        self._player.stop()
        self._player.setSource(QUrl())

    def _start(self, path: Path, is_default: bool) -> None:
        self._playing_default = is_default
        self._output.setDevice(self._default_device())
        self._player.stop()
        self._player.setSource(QUrl.fromLocalFile(str(path)))
        self._player.play()

    def _on_error(self, error: object, message: str = "") -> None:
        if self._playing_default:
            log.error("the default tone failed to play: %s", message)
            return
        log.warning("a tone failed to play (%s); playing the default tone", message)
        path = resolve(None, self._assets_dir, self._custom_dir)
        if path is None:
            log.error("the default tone %r is missing; no sound", DEFAULT_TONE)
            return
        self._start(path, True)
