"""Logging for the running app (change 04, ADR 0021): log file, exception hooks, Qt messages and
the de-duplication of the backend's per-scan conflict warning."""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QtMsgType, qInstallMessageHandler

FORMAT = "%(asctime)s %(levelname)s [%(threadName)s] %(name)s: %(message)s"
MAX_BYTES = 1_000_000
BACKUP_COUNT = 3
CFGMGR_LOGGER = "budbattery.backend.cfgmgr"
CONFLICT_MARKER = "battery conflict"

_QT_LEVELS = {
    QtMsgType.QtDebugMsg: logging.DEBUG,
    QtMsgType.QtInfoMsg: logging.INFO,
    QtMsgType.QtWarningMsg: logging.WARNING,
    QtMsgType.QtCriticalMsg: logging.ERROR,
    QtMsgType.QtFatalMsg: logging.CRITICAL,
}
_qt_log = logging.getLogger("qt")


class ConflictDedupFilter(logging.Filter):
    """Passes each distinct "battery conflict" warning once; everything else passes always."""

    def __init__(self) -> None:
        super().__init__()
        self._seen: set[str] = set()

    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno != logging.WARNING or CONFLICT_MARKER not in str(record.msg):
            return True
        key = record.getMessage()
        if key in self._seen:
            return False
        self._seen.add(key)
        return True


# What the last `setup_logging` call installed, so a second call replaces it.
_handlers: list[logging.Handler] = []
_dedup: ConflictDedupFilter | None = None
_previous_level: int | None = None


def default_log_path() -> Path:
    """``%LOCALAPPDATA%\\budbattery\\logs\\budbattery.log``; ``~/AppData/Local`` when unset."""
    local = os.environ.get("LOCALAPPDATA")
    base = Path(local) if local else Path.home() / "AppData" / "Local"
    return base / "budbattery" / "logs" / "budbattery.log"


def _log_uncaught(exc_type, exc, tb) -> None:
    logging.getLogger("budbattery").critical("Uncaught exception", exc_info=(exc_type, exc, tb))


def _log_thread_uncaught(args: threading.ExceptHookArgs) -> None:
    if args.exc_type is SystemExit or args.exc_value is None:
        return
    name = args.thread.name if args.thread else "?"
    logging.getLogger("budbattery").critical(
        "Uncaught exception in thread %s",
        name,
        exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
    )


def _qt_message(kind: QtMsgType, _context, message: str) -> None:
    _qt_log.log(_QT_LEVELS.get(kind, logging.WARNING), "%s", message)


def teardown_logging() -> None:
    """Remove what `setup_logging` installed (handlers, filter, root level)."""
    global _dedup, _previous_level
    root = logging.getLogger()
    for handler in _handlers:
        root.removeHandler(handler)
        handler.close()
    _handlers.clear()
    if _dedup is not None:
        logging.getLogger(CFGMGR_LOGGER).removeFilter(_dedup)
        _dedup = None
    if _previous_level is not None:
        root.setLevel(_previous_level)
        _previous_level = None


def setup_logging(path: Path, debug: bool) -> None:
    """Log to a rotating file (and to stderr when there is one); callable more than once."""
    global _dedup, _previous_level
    teardown_logging()
    root = logging.getLogger()
    _previous_level = root.level
    root.setLevel(logging.DEBUG if debug else logging.INFO)
    formatter = logging.Formatter(FORMAT)

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    file_handler = logging.handlers.RotatingFileHandler(
        path, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8"
    )
    _handlers.append(file_handler)
    if sys.stderr is not None:  # None in a --noconsole PyInstaller build
        _handlers.append(logging.StreamHandler(sys.stderr))
    for handler in _handlers:
        handler.setFormatter(formatter)
        root.addHandler(handler)

    _dedup = ConflictDedupFilter()
    logging.getLogger(CFGMGR_LOGGER).addFilter(_dedup)

    sys.excepthook = _log_uncaught
    threading.excepthook = _log_thread_uncaught
    qInstallMessageHandler(_qt_message)
