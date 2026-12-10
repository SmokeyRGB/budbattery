"""SingleInstance: lock file plus local socket (change 04, spec app-runtime)."""

import os
import subprocess
import sys
import time

import pytest
from PySide6.QtCore import QCoreApplication
from PySide6.QtNetwork import QLocalSocket

from budbattery import instance as instance_module
from budbattery.instance import SingleInstance, server_name

CHILD = """
import sys, time
from pathlib import Path
from PySide6.QtCore import QCoreApplication
from budbattery.instance import SingleInstance
app = QCoreApplication([])
folder, gate, hold = Path(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3])
print("ready", flush=True)
deadline = time.monotonic() + 30
while not gate.exists() and time.monotonic() < deadline:
    time.sleep(0.001)
inst = SingleInstance(folder)
got = inst.acquire()
print("held" if got else "denied", flush=True)
if got:
    time.sleep(hold)
"""


def pump(condition, timeout=3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        QCoreApplication.processEvents()
        if condition():
            return True
        time.sleep(0.005)
    return condition()


def spawn(folder, gate, hold):
    return subprocess.Popen(
        [sys.executable, "-c", CHILD, str(folder), str(gate), str(hold)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


@pytest.fixture
def instances(qapp):
    made = []

    def factory(folder):
        inst = SingleInstance(folder)
        made.append(inst)
        return inst

    yield factory
    for inst in made:
        inst.release()


SECOND_START = """
import sys
from pathlib import Path
from PySide6.QtCore import QCoreApplication
from budbattery.instance import SingleInstance
app = QCoreApplication([])
inst = SingleInstance(Path(sys.argv[1]))
print(inst.acquire(), inst.notify_running(), flush=True)
"""


def test_second_instance_cannot_acquire_and_notifies_the_first(instances, tmp_path):
    first = instances(tmp_path)
    hits = []
    assert first.acquire() is True
    first.activated.connect(lambda: hits.append(1))
    # A real second start is another process; the first one's event loop answers it.
    proc = subprocess.Popen(
        [sys.executable, "-c", SECOND_START, str(tmp_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert pump(lambda: proc.poll() is not None, timeout=20)
        assert proc.stdout.read().split() == ["False", "True"]
        assert pump(lambda: hits)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)
        proc.stdout.close()
        proc.stderr.close()
    assert hits == [1]


def test_a_different_folder_does_not_conflict(instances, tmp_path):
    a, b = instances(tmp_path / "a"), instances(tmp_path / "b")
    assert a.acquire() is True
    assert b.acquire() is True


def test_folder_is_created(instances, tmp_path):
    inst = instances(tmp_path / "deep" / "folder")
    assert inst.acquire() is True
    assert (tmp_path / "deep" / "folder").is_dir()


def test_release_lets_the_next_start_acquire(instances, tmp_path):
    first = instances(tmp_path)
    assert first.acquire()
    first.release()
    assert instances(tmp_path).acquire() is True


def test_notify_without_a_running_instance_returns_false(instances, tmp_path):
    assert instances(tmp_path / "none").notify_running() is False


def test_server_name_is_per_lock_path_and_has_no_user_name(tmp_path):
    a, b = tmp_path / "a" / "x.lock", tmp_path / "b" / "x.lock"
    assert server_name(a) != server_name(b)
    assert server_name(a) == server_name(a)
    assert len(server_name(a)) == len("budbattery-") + 16


def test_start_after_a_crash(instances, tmp_path):
    gate = tmp_path / "gate"
    gate.write_text("go")
    proc = spawn(tmp_path / "lock", gate, 60)
    try:
        assert proc.stdout.readline().strip() == "ready"
        assert proc.stdout.readline().strip() == "held"
        proc.kill()
        proc.wait(timeout=10)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)
        proc.stdout.close()
        proc.stderr.close()
    assert instances(tmp_path / "lock").acquire() is True


@pytest.mark.parametrize("attempt", range(5))
def test_two_simultaneous_starts_leave_one_holder(tmp_path, attempt):
    gate = tmp_path / "gate"
    folder = tmp_path / "lock"
    procs = [spawn(folder, gate, 1.5) for _ in range(2)]
    try:
        for p in procs:
            assert p.stdout.readline().strip() == "ready"
        gate.write_text("go")
        results = [p.stdout.readline().strip() for p in procs]
        for p in procs:
            p.wait(timeout=20)
    finally:
        for p in procs:
            if p.poll() is None:
                p.kill()
                p.wait(timeout=10)
            p.stdout.close()
            p.stderr.close()
    assert sorted(results) == ["denied", "held"]


RUNNING = """
import os, sys
from pathlib import Path
from PySide6.QtCore import QCoreApplication, QTimer
from budbattery.instance import SingleInstance
app = QCoreApplication([])
inst = SingleInstance(Path(sys.argv[1]))
assert inst.acquire()
inst.activated.connect(lambda: (print("activated", flush=True), app.quit()))
QTimer.singleShot(20000, app.quit)
print("ready", os.getpid(), flush=True)
app.exec()
"""


def test_notify_grants_the_foreground_to_the_servers_pid_before_it_asks_to_activate(
    tmp_path, monkeypatch, qapp
):
    events = []

    class RecordingSocket(QLocalSocket):
        def write(self, data):
            events.append(("write", bytes(data)))
            return super().write(data)

    monkeypatch.setattr(instance_module, "QLocalSocket", RecordingSocket)
    monkeypatch.setattr(
        instance_module, "_allow_foreground", lambda pid=None: events.append(("allow", pid))
    )
    # The running instance is another process, so its pid differs from this one's.
    proc = subprocess.Popen(
        [sys.executable, "-c", RUNNING, str(tmp_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        ready = proc.stdout.readline().split()
        assert ready[0] == "ready", proc.stderr.read()
        server_pid = int(ready[1])
        assert server_pid != os.getpid()
        assert SingleInstance(tmp_path).notify_running() is True
        assert proc.stdout.readline().strip() == "activated"
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=10)
        proc.stdout.close()
        proc.stderr.close()
    assert events == [
        ("write", b"pid?\n"),
        ("allow", server_pid),
        ("write", b"activate\n"),
    ]


@pytest.mark.parametrize("reply", [b"", b"garbage", b"pid", b"pid x", b"pid 0", b"pid 1 2"])
def test_a_malformed_pid_reply_falls_back_to_any_process(instances, tmp_path, monkeypatch, reply):
    allowed = []
    answers = iter([reply, b"ok"])
    monkeypatch.setattr(instance_module, "_ask", lambda socket, message: next(answers))
    monkeypatch.setattr(instance_module, "_allow_foreground", lambda pid=None: allowed.append(pid))
    assert instances(tmp_path).acquire() is True
    assert instances(tmp_path).notify_running() is True
    assert allowed == [None]  # None selects ASFW_ANY


def test_parse_pid():
    assert instance_module._parse_pid(b"pid 4242") == 4242
    assert instance_module._parse_pid(b"ok") is None


def test_allow_foreground_uses_the_given_pid(monkeypatch):
    calls = []

    class User32:
        def AllowSetForegroundWindow(self, pid):  # noqa: N802 (Windows name)
            calls.append(pid.value)
            return 1

    class Windll:
        user32 = User32()

    monkeypatch.setattr(instance_module.sys, "platform", "win32")
    monkeypatch.setattr(instance_module.ctypes, "windll", Windll(), raising=False)
    instance_module._allow_foreground(4242)
    assert calls == [4242]


def test_a_bare_activate_in_pieces_still_activates(instances, tmp_path):
    first = instances(tmp_path)
    hits = []
    assert first.acquire() is True
    first.activated.connect(lambda: hits.append(1))
    socket = QLocalSocket()
    socket.connectToServer(server_name(tmp_path / instance_module.LOCK_NAME))
    assert pump(lambda: socket.state() == QLocalSocket.LocalSocketState.ConnectedState)
    socket.write(b"acti")
    socket.flush()
    assert not pump(lambda: hits, timeout=0.2)  # no newline yet
    socket.write(b"vate\n")
    socket.flush()
    assert pump(lambda: hits)
    assert pump(lambda: socket.bytesAvailable() > 0)
    assert bytes(socket.readAll()) == b"ok\n"
    socket.disconnectFromServer()
    assert pump(lambda: socket.state() == QLocalSocket.LocalSocketState.UnconnectedState)
    first.release()
    pump(lambda: False, timeout=0.1)  # the server side's deleteLater runs before the test ends


def test_allow_foreground_asks_windows_for_any_process(monkeypatch):
    calls = []

    class User32:
        def AllowSetForegroundWindow(self, pid):  # noqa: N802 (Windows name)
            calls.append(pid.value)
            return 1

    class Windll:
        user32 = User32()

    monkeypatch.setattr(instance_module.sys, "platform", "win32")
    monkeypatch.setattr(instance_module.ctypes, "windll", Windll(), raising=False)
    instance_module._allow_foreground()
    assert calls == [0xFFFFFFFF]


def test_allow_foreground_failure_is_ignored(monkeypatch):
    class User32:
        def AllowSetForegroundWindow(self, pid):  # noqa: N802 (Windows name)
            raise OSError("boom")

    class Windll:
        user32 = User32()

    monkeypatch.setattr(instance_module.sys, "platform", "win32")
    monkeypatch.setattr(instance_module.ctypes, "windll", Windll(), raising=False)
    instance_module._allow_foreground()  # does not raise
