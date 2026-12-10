"""The fake runner's script, driven through DeviceService alone (change 04, design D9)."""

import importlib.util
import sys
from pathlib import Path

from budbattery.config import ConfigStore
from budbattery.service import DeviceService, TrackedState

TOOL = Path(__file__).resolve().parents[1] / "tools" / "fake_tray.py"
spec = importlib.util.spec_from_file_location("fake_tray", TOOL)
fake_tray = importlib.util.module_from_spec(spec)
sys.modules["fake_tray"] = fake_tray  # dataclasses looks the module up
spec.loader.exec_module(fake_tray)

S = TrackedState
FIRST_CYCLE = [
    S.NOTHING_TRACKED,
    S.LIVE,
    S.STALE,
    S.LIVE,
    S.LIVE,
    S.LIVE,
    S.LIVE,  # many devices
    S.LIVE,  # a device without a value
    S.NO_LEVEL,
    S.DISCONNECTED,
    S.NOT_FOUND,
    S.BLUETOOTH_OFF,
    S.NO_DEVICES,
    S.NO_DEVICES,  # the error step keeps the last state
]


def drive(tmp_path, polls):
    holder = {}

    def on_step(step):
        if step.track is not None:
            holder["svc"].track(step.track)

    backend = fake_tray.CyclingBackend(on_step=on_step)
    svc = DeviceService(backend, ConfigStore(tmp_path / "config.json"), clock=backend.clock)
    holder["svc"] = svc
    return [svc.poll() for _ in range(polls)]


def test_script_produces_the_d9_state_sequence(tmp_path):
    snaps = drive(tmp_path, len(FIRST_CYCLE))
    assert [s.state for s in snaps] == FIRST_CYCLE
    assert [s.error is not None for s in snaps] == [False] * 13 + [True]


def test_later_cycles_repeat_only_the_loop_and_recover(tmp_path):
    snaps = drive(tmp_path, len(FIRST_CYCLE) + 13)
    assert [s.state for s in snaps[14:]] == FIRST_CYCLE[1:]
    assert snaps[14].error is None
    assert snaps[-1].error is not None


def test_levels_and_names_are_synthetic_and_as_scripted(tmp_path):
    snaps = drive(tmp_path, 10)
    assert [s.tracked.battery for s in snaps[1:6]] == [84, 84, 25, 10, 100]
    names = {d.name for s in snaps for d in s.devices}
    assert {"Example Buds", "Example Headset"} <= names
    assert all(n.startswith("Example ") for n in names)
    assert all(d.mac.startswith("02:00:00:00:0") for s in snaps for d in s.devices)


def test_the_new_steps_have_12_not_connected_devices_and_one_without_a_value(tmp_path):
    snaps = drive(tmp_path, len(FIRST_CYCLE))
    many, no_value = snaps[6], snaps[7]
    assert sum(1 for d in many.devices if not d.connected) == 12
    assert any(d.battery is None for d in many.devices if not d.connected)
    assert [d.battery for d in no_value.devices if not d.connected] == [None]


def test_every_state_s1_to_s8_appears(tmp_path):
    assert {s.state for s in drive(tmp_path, len(FIRST_CYCLE))} == set(TrackedState)


def test_the_first_read_waits_only_once(monkeypatch):
    waits = []
    monkeypatch.setattr(fake_tray.time, "sleep", waits.append)
    backend = fake_tray.CyclingBackend(pause_s=2.0)
    backend.read()
    backend.read()
    assert waits == [2.0]


def test_open_starts_a_second_process_and_reaps_it(qapp, monkeypatch):
    spawned = []
    real_popen = fake_tray.subprocess.Popen

    def recording(*args, **kwargs):
        process = real_popen(*args, **kwargs)
        spawned.append(process)
        return process

    monkeypatch.setattr(fake_tray.subprocess, "Popen", recording)
    assert fake_tray.main(["--step-ms", "200", "--cycles", "1", "--open"]) == 0
    assert len(spawned) == 1
    assert spawned[0].returncode is not None  # waited for, not left running
