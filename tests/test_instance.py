"""SingleInstance: lock file plus local socket (change 04, spec app-runtime)."""

import subprocess
import sys
import time

import pytest
from PySide6.QtCore import QCoreApplication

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
