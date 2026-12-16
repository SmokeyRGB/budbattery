"""Uploaded tones: safe names, the upload flow and the duration probe (change 09, design D6).

`safe_name` and `final_name` are pure. `ToneUploader` lives in the UI thread: the file dialog, the
checks and the probe run there, the file work runs on short daemon threads whose results come back
through queued signals (like `Poller._run_serial`). Only one upload runs at a time.
"""

from __future__ import annotations

import logging
import re
import shutil
import threading
import uuid
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import QFileDialog

from budbattery.ui.text import fill
from budbattery.ui.tones import CUSTOM_PREFIX, SUPPORTED_EXTENSIONS, UPLOAD_TEMP_PREFIX

log = logging.getLogger(__name__)

MAX_BYTES = 5 * 1024 * 1024  # inclusive
MAX_DURATION_MS = 5000  # inclusive
PROBE_TIMEOUT_MS = 5000

_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')
_RESERVED = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{n}" for n in range(1, 10)}
    | {f"LPT{n}" for n in range(1, 10)}
    | {f"{kind}{digit}" for kind in ("COM", "LPT") for digit in "\u00b9\u00b2\u00b3"}
)
MAX_NAME_TRIES = 1000
_CHUNK = 1024 * 1024


def safe_name(original: str) -> str:
    """A file name that is valid on Windows and passes `tones.resolve` (design D6a).

    Only the stem is changed, so the extension survives (`a..wav` keeps `.wav`). Leading dots
    are removed, so a copy is never hidden like the `.upload-*` temporary files.
    """
    ext = _FORBIDDEN.sub("_", Path(original).suffix)
    stem = original[: len(original) - len(Path(original).suffix)]
    stem = _FORBIDDEN.sub("_", stem).replace("..", "_").lstrip(".").rstrip(". ")
    if not stem:
        stem = "tone"
    elif _is_reserved(stem):
        stem = "_" + stem
    return stem + ext


def _is_reserved(stem: str) -> bool:
    """Windows treats `nul.tar.wav` as the device NUL: only the part before the first dot counts,
    trailing spaces are ignored, case is ignored."""
    return stem.split(".", 1)[0].rstrip(" ").upper() in _RESERVED


def _same_bytes(a: Path, b: Path) -> bool:
    if a.stat().st_size != b.stat().st_size:
        return False
    with a.open("rb") as fa, b.open("rb") as fb:
        while True:
            chunk_a, chunk_b = fa.read(_CHUNK), fb.read(_CHUNK)
            if chunk_a != chunk_b:
                return False
            if not chunk_a:
                return True


def final_name(folder: Path, source: Path, safe: str) -> tuple[str, bool]:
    """`(name, reused)`: the first of `safe`, `stem (2).ext`, ... that is free in `folder`, or
    the name of an existing file with the same bytes as `source` (then `reused` is True)."""
    ext = Path(safe).suffix
    stem = safe[: len(safe) - len(ext)]
    for number in range(1, MAX_NAME_TRIES + 1):
        name = safe if number == 1 else f"{stem} ({number}){ext}"
        target = folder / name
        if not target.exists():
            return name, False
        # an existing entry that is no regular file (a device name, a folder) is skipped
        if target.is_file() and _same_bytes(source, target):
            return name, True
    raise OSError(f"no free tone name for {safe!r} after {MAX_NAME_TRIES} tries")


def _ceil_tenths(numerator: int, denominator: int) -> str:
    """`numerator / denominator` rounded up to one decimal, in integer arithmetic."""
    tenths = -(-numerator * 10 // denominator)
    return f"{tenths / 10:.1f}"


def rejection_text(reason: str, file_name: str, value: str) -> tuple[str, str]:
    """`(title, message)` of a rejected upload (design D6b)."""
    if reason == "type":
        return (
            QCoreApplication.translate("custom_tones", "Unsupported file type"),
            fill(
                QCoreApplication.translate(
                    "custom_tones", "%1 cannot be used. Choose a WAV, OGG, FLAC, or MP3 file."
                ),
                file_name,
            ),
        )
    if reason == "size":
        return (
            QCoreApplication.translate("custom_tones", "File too large"),
            fill(
                QCoreApplication.translate(
                    "custom_tones", "%1 is %2 MB. Uploaded tones must be 5 MB or smaller."
                ),
                file_name,
                value,
            ),
        )
    if reason == "length":
        return (
            QCoreApplication.translate("custom_tones", "Audio too long"),
            fill(
                QCoreApplication.translate(
                    "custom_tones", "%1 is %2 s. Uploaded tones must be 5 s or shorter."
                ),
                file_name,
                value,
            ),
        )
    if reason == "unplayable":
        return (
            QCoreApplication.translate("custom_tones", "File is not playable"),
            fill(
                QCoreApplication.translate(
                    "custom_tones",
                    "%1 could not be decoded. Check that it is a valid audio file.",
                ),
                file_name,
            ),
        )
    if reason == "delete":
        return (
            QCoreApplication.translate("custom_tones", "Could not delete tone"),
            fill(
                QCoreApplication.translate(
                    "custom_tones",
                    "%1 could not be deleted. Close any program that uses it and try again.",
                ),
                file_name,
            ),
        )
    return (
        QCoreApplication.translate("custom_tones", "Could not save tone"),
        fill(
            QCoreApplication.translate(
                "custom_tones",
                "Failed to copy %1 into the budbattery tones folder. "
                "Check permissions or free space.",
            ),
            file_name,
        ),
    )


# --- the real probe -------------------------------------------------------------------------

ProbeCallback = Callable[[int | None, bool], None]
_probes: set[_Probe] = set()  # keeps a running probe alive


class _Probe(QObject):
    """Loads one file in a dedicated player; calls `callback(duration_ms, error)` exactly once."""

    def __init__(self, path: str, callback: ProbeCallback) -> None:
        super().__init__()
        self._callback: ProbeCallback | None = callback
        self._player = QMediaPlayer()
        self._output = QAudioOutput()
        self._player.setAudioOutput(self._output)
        self._timer = QTimer()
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(lambda: self._finish(None, True))
        self._player.mediaStatusChanged.connect(self._on_status)
        self._player.errorOccurred.connect(lambda *_: self._finish(None, True))
        _probes.add(self)
        self._timer.start(PROBE_TIMEOUT_MS)
        self._player.setSource(QUrl.fromLocalFile(str(Path(path).resolve())))

    def _on_status(self, status: QMediaPlayer.MediaStatus) -> None:
        if status == QMediaPlayer.MediaStatus.LoadedMedia:
            self._finish(self._player.duration(), False)
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self._finish(None, True)

    def _finish(self, duration: int | None, error: bool) -> None:
        callback, self._callback = self._callback, None
        if callback is None:
            return
        self._timer.stop()
        self._player.stop()
        self._player.setSource(QUrl())  # release the file before the caller deletes it
        self._player.deleteLater()
        self._output.deleteLater()
        self._timer.deleteLater()
        _probes.discard(self)
        callback(duration, error)


def probe_duration(path: str, callback: ProbeCallback) -> None:
    """Probe `path` with a dedicated `QMediaPlayer` (not the reminder player); UI thread only."""
    _Probe(path, callback)


# --- the upload flow ------------------------------------------------------------------------


def pick_file() -> str | None:
    """The native open-file dialog; None when cancelled."""
    path, _ = QFileDialog.getOpenFileName(
        None,
        QCoreApplication.translate("custom_tones", "Choose a tone"),
        "",
        QCoreApplication.translate(
            "custom_tones", "Audio files (*.wav *.ogg *.flac *.mp3);;All files (*)"
        ),
    )
    return path or None


class ToneUploader(QObject):
    """Validates and copies a user-chosen audio file into the tones folder (design D6)."""

    started = Signal(str)  # file name
    accepted = Signal(str)  # tone id `custom/<name>`
    rejected = Signal(str, str, str)  # reason, file name, measured value or ""
    deleted = Signal(str)  # tone id of the deleted tone (design D11)
    deleteFailed = Signal(str)  # file name that could not be deleted
    _removed = Signal(str, object)  # tone id, None or an error text
    _copied = Signal(object)  # None, or an error text
    _finalised = Signal(object)  # (tone id, None) or (None, (reason, value))

    def __init__(
        self,
        tones_dir: Path,
        *,
        pick: Callable[[], str | None] = pick_file,
        probe: Callable[[str, ProbeCallback], None] = probe_duration,
        copy: Callable[[Path, Path], object] = shutil.copyfile,
        remove: Callable[[Path], object] = Path.unlink,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._dir = tones_dir
        self._pick = pick
        self._probe = probe
        self._copy = copy
        self._remove = remove
        self._busy = False
        self._file_name = ""
        self._original = ""
        self._temp: Path | None = None
        self._copied.connect(self._on_copied)
        self._finalised.connect(self._on_finalised)
        self._removed.connect(self._on_removed)

    @property
    def busy(self) -> bool:
        return self._busy

    def upload(self) -> None:
        """Ask for a file and run the flow; ignored while an upload is running."""
        if self._busy:
            return
        picked = self._pick()
        if not picked:
            return
        source = Path(picked)
        self._busy = True
        self._file_name = source.name
        self._original = source.name
        if source.suffix.lower() not in SUPPORTED_EXTENSIONS:
            self._reject("type", "")
            return
        try:
            size = source.stat().st_size
        except OSError:
            log.exception("cannot read %s", source)
            self._reject("copy", "")
            return
        if size > MAX_BYTES:
            self._reject("size", _ceil_tenths(size, 1024 * 1024))
            return
        self.started.emit(self._file_name)
        self._temp = self._dir / f"{UPLOAD_TEMP_PREFIX}{uuid.uuid4()}{source.suffix}"
        self._thread(lambda: self._copy_work(source, self._temp))

    def delete(self, tone_id: str) -> None:
        """Delete an uploaded tone's file on a worker thread (design D11).

        Ignored (and logged) for a shipped id, an unsafe name, or while an upload or another
        delete runs. Emits `deleted(tone_id)` or `deleteFailed(file name)`."""
        name = tone_id[len(CUSTOM_PREFIX) :] if tone_id.startswith(CUSTOM_PREFIX) else ""
        if (
            not name
            or name.startswith(UPLOAD_TEMP_PREFIX)
            or any(bad in name for bad in ("/", "\\", "..", ":"))
        ):
            log.warning("refusing to delete tone %r", tone_id)
            return
        if self._busy:
            log.info("delete of %r ignored: an upload or delete is running", tone_id)
            return
        self._busy = True
        path = self._dir / name
        self._thread(lambda: self._remove_work(tone_id, path))

    # worker threads -----------------------------------------------------------------------

    @staticmethod
    def _thread(work: Callable[[], None]) -> None:
        threading.Thread(target=work, name="tone-upload", daemon=True).start()

    def _copy_work(self, source: Path, temp: Path) -> None:
        error = None
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            for old in self._dir.glob(f"{UPLOAD_TEMP_PREFIX}*"):
                old.unlink(missing_ok=True)
            self._copy(source, temp)
        except Exception as exc:  # OSError normally; anything must still end the upload
            log.exception("copying %s failed", source)
            temp.unlink(missing_ok=True)
            error = str(exc) or type(exc).__name__
        self._copied.emit(error)

    def _remove_work(self, tone_id: str, path: Path) -> None:
        error = None
        try:
            self._remove(path)
        except Exception as exc:  # a locked or missing file; anything must end the delete
            log.exception("deleting %s failed", path)
            error = str(exc) or type(exc).__name__
        self._removed.emit(tone_id, error)

    def _finalise_work(self, temp: Path, accept: bool, reject: tuple[str, str] | None) -> None:
        try:
            if not accept:
                temp.unlink(missing_ok=True)
                self._finalised.emit((None, reject))
                return
            name, reused = final_name(self._dir, temp, safe_name(self._original))
            if reused:
                temp.unlink(missing_ok=True)
            else:
                temp.replace(self._dir / name)
            self._finalised.emit((CUSTOM_PREFIX + name, None))
        except Exception:
            log.exception("storing %s failed", self._original)
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
            self._finalised.emit((None, ("copy", "")))

    # UI thread ----------------------------------------------------------------------------

    @Slot(object)
    def _on_copied(self, error: object) -> None:
        if error is not None:
            self._reject("copy", "")
            return
        assert self._temp is not None
        self._probe(str(self._temp), self._on_probed)

    def _on_probed(self, duration_ms: int | None, error: bool) -> None:
        temp = self._temp
        assert temp is not None
        reject: tuple[str, str] | None = None
        if error or duration_ms is None or duration_ms <= 0:
            reject = ("unplayable", "")
        elif duration_ms > MAX_DURATION_MS:
            reject = ("length", _ceil_tenths(duration_ms, 1000))
        self._thread(lambda: self._finalise_work(temp, reject is None, reject))

    @Slot(str, object)
    def _on_removed(self, tone_id: str, error: object) -> None:
        self._busy = False
        if error is None:
            self.deleted.emit(tone_id)
        else:
            self.deleteFailed.emit(tone_id[len(CUSTOM_PREFIX) :])

    @Slot(object)
    def _on_finalised(self, result: object) -> None:
        tone_id, reject = result  # type: ignore[misc]
        if tone_id is not None:
            self._done()
            self.accepted.emit(tone_id)
        else:
            self._reject(*reject)

    def _reject(self, reason: str, value: str) -> None:
        name = self._file_name
        self._done()
        self.rejected.emit(reason, name, value)

    def _done(self) -> None:
        self._busy = False
        self._temp = None
