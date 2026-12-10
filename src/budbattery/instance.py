"""One instance per Windows user (change 04, ADR 0021, design D5).

A `QLockFile` decides who runs: atomic, per user (it lives in the user's profile) and released
by the OS when the process dies. The winner also listens on a `QLocalServer`; a second start
connects, sends "activate" and exits.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

log = logging.getLogger(__name__)

LOCK_NAME = "budbattery.lock"
TIMEOUT_MS = 500
_MESSAGE = b"activate\n"
_REPLY = b"ok\n"


def server_name(lock_path: Path) -> str:
    """A per-user pipe name; pipe names are machine-wide, so it is derived from the lock path."""
    digest = hashlib.sha256(str(lock_path).encode("utf-8")).hexdigest()
    return f"budbattery-{digest[:16]}"


class SingleInstance(QObject):
    activated = Signal()

    def __init__(self, lock_dir: Path) -> None:
        super().__init__()
        self._dir = Path(lock_dir)
        self._lock_path = self._dir / LOCK_NAME
        self._name = server_name(self._lock_path)
        self._lock: QLockFile | None = None
        self._server: QLocalServer | None = None

    def acquire(self) -> bool:
        """True when this process is the one instance; creates the folder."""
        self._dir.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(self._lock_path))
        if not lock.tryLock(0):
            return False
        self._lock = lock
        QLocalServer.removeServer(self._name)  # a leftover from a crash
        server = QLocalServer(self)
        server.newConnection.connect(self._on_connection)
        if not server.listen(self._name):
            log.warning("cannot listen for second starts: %s", server.errorString())
        else:
            self._server = server
        return True

    def notify_running(self) -> bool:
        """Tell the running instance that the app was started again; False if it is unreachable."""
        socket = QLocalSocket()
        socket.connectToServer(self._name)
        if not socket.waitForConnected(TIMEOUT_MS):
            log.debug("cannot reach the running instance: %s", socket.errorString())
            return False
        socket.write(_MESSAGE)
        socket.waitForBytesWritten(TIMEOUT_MS)
        # Wait for the answer: closing at once could drop the message before it is read.
        acknowledged = socket.waitForReadyRead(TIMEOUT_MS)
        if not acknowledged:
            log.debug("the running instance did not answer: %s", socket.errorString())
        socket.disconnectFromServer()
        return acknowledged

    def release(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server = None
        if self._lock is not None:
            self._lock.unlock()
            self._lock = None

    def _on_connection(self) -> None:
        server = self._server
        while server is not None and server.hasPendingConnections():
            socket = server.nextPendingConnection()
            socket.readyRead.connect(lambda s=socket: self._on_ready(s))
            socket.disconnected.connect(socket.deleteLater)
            if socket.bytesAvailable():
                self._on_ready(socket)

    def _on_ready(self, socket: QLocalSocket) -> None:
        data = bytes(socket.readAll())
        if b"activate" in data:
            socket.write(_REPLY)
            socket.flush()
            log.info("started a second time; activation received")
            self.activated.emit()
