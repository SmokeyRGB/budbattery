"""One instance per Windows user (change 04, ADR 0021, design D5).

A `QLockFile` decides who runs: atomic, per user (it lives in the user's profile) and released
by the OS when the process dies. The winner also listens on a `QLocalServer`. A second start
connects, asks "pid?", gets "pid <n>" (no activation yet), grants that process the foreground
right, then sends "activate", waits for "ok" and exits. A bare "activate" still works.
"""

from __future__ import annotations

import ctypes
import hashlib
import logging
import os
import sys
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

log = logging.getLogger(__name__)

LOCK_NAME = "budbattery.lock"
TIMEOUT_MS = 500
_PID_QUERY = b"pid?\n"
_ACTIVATE = b"activate\n"
_ACK = b"ok\n"
ASFW_ANY = 0xFFFFFFFF  # AllowSetForegroundWindow: any process may take the foreground


def _allow_foreground(pid: int | None = None) -> None:
    """Let the running instance (`pid`) take the foreground (Windows only; failure is ignored).

    Without a usable `pid` any process may (`ASFW_ANY`).

    The second process is the foreground process (the user just started it), so it may grant
    the right to take the foreground. Without it Windows refuses the running instance's
    `requestActivate()`: the popup never gets focus, so focus loss and Esc would not close it.
    """
    if sys.platform != "win32":
        return
    try:
        target = ASFW_ANY if pid is None else pid
        if not ctypes.windll.user32.AllowSetForegroundWindow(ctypes.c_uint(target)):
            log.debug("AllowSetForegroundWindow was refused")
    except Exception as error:  # a missing API or a ctypes failure must not stop the notify
        log.debug("AllowSetForegroundWindow failed: %s", error)


def server_name(lock_path: Path) -> str:
    """A per-user pipe name; pipe names are machine-wide, so it is derived from the lock path."""
    digest = hashlib.sha256(str(lock_path).encode("utf-8")).hexdigest()
    return f"budbattery-{digest[:16]}"


def _parse_pid(reply: bytes) -> int | None:
    """The pid in a `pid <n>` reply; None for anything else."""
    parts = reply.split()
    if len(parts) == 2 and parts[0] == b"pid" and parts[1].isdigit() and int(parts[1]) > 0:
        return int(parts[1])
    return None


def _ask(socket: QLocalSocket, message: bytes) -> bytes:
    """Send one line, return the answer line without its newline (b"" on timeout)."""
    socket.write(message)
    socket.waitForBytesWritten(TIMEOUT_MS)
    while b"\n" not in socket.peek(socket.bytesAvailable()).data():
        if not socket.waitForReadyRead(TIMEOUT_MS):
            return b""
    return bytes(socket.readLine()).strip()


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
        # The foreground right is granted before the running instance is asked to activate.
        reply = _ask(socket, _PID_QUERY)
        pid = _parse_pid(reply)
        if pid is None:
            log.debug("no usable pid from the running instance (%r); allowing any process", reply)
        _allow_foreground(pid)
        # Wait for the answer: closing at once could drop the message before it is read.
        acknowledged = _ask(socket, _ACTIVATE) == _ACK.strip()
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
            buffer = bytearray()  # a message may arrive in pieces
            socket.readyRead.connect(lambda s=socket, b=buffer: self._on_ready(s, b))
            socket.disconnected.connect(socket.deleteLater)
            if socket.bytesAvailable():
                self._on_ready(socket, buffer)

    def _on_ready(self, socket: QLocalSocket, buffer: bytearray) -> None:
        buffer += bytes(socket.readAll())
        while b"\n" in buffer:
            end = buffer.index(b"\n")
            line = bytes(buffer[:end]).strip()
            del buffer[: end + 1]
            if line == b"pid?":
                socket.write(f"pid {os.getpid()}\n".encode("ascii"))
                socket.flush()
            elif line == b"activate":
                socket.write(_ACK)
                socket.flush()
                log.info("started a second time; activation received")
                self.activated.emit()
