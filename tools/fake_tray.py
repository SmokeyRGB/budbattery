"""Drive the real tray with a scripted fake backend through every state (not shipped).

    uv run python tools/fake_tray.py [--step-ms 3000] [--cycles N] [--open]

Uses a temporary config folder, its own lock folder and its own log file, so the real config,
log and instance lock are never touched and it can run next to the real app.

The popup's device rows can be selected while it runs (change 06). A scripted step that names a
device to track overrides the selection at its next read.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from budbattery import app, logs
from budbattery.backend.base import BackendError, Reading, Scan
from budbattery.config import ConfigStore
from budbattery.service import DeviceService, TrackedState

MAC1 = "02:00:00:00:00:01"
MAC2 = "02:00:00:00:00:02"
BUDS, HEADSET = "Example Buds", "Example Headset"
SCAN_GAP = timedelta(seconds=30)
STALE_JUMP = timedelta(minutes=61)

# (mac, name, battery, connected)
Spec = tuple[str, str, int | None, bool]
OTHER: Spec = (MAC2, HEADSET, 55, False)


@dataclass(frozen=True)
class Step:
    label: str
    readings: tuple[Spec, ...] = ()
    bluetooth_off: bool = False
    error: str | None = None
    advance: timedelta = SCAN_GAP  # virtual time since the previous scan
    track: str | None = None  # make this MAC the tracked device before the read
    expected: TrackedState | None = None  # state after this step (an error keeps the last one)


def _buds(battery: int | None, connected: bool = True) -> tuple[Spec, ...]:
    return ((MAC1, BUDS, battery, connected), OTHER)


def _many_devices() -> tuple[Spec, ...]:
    """The tracked Buds plus 12 not-connected devices, most with a value (scroll, collapse)."""
    others = tuple(
        (
            f"02:00:00:00:01:{n:02d}",
            f"Example Device {n:02d}",
            None if n % 4 == 0 else 10 * n % 100,
            False,
        )
        for n in range(1, 13)
    )
    return ((MAC1, BUDS, 84, True), *others)


# The first cycle starts with the intro; later cycles repeat only the loop.
INTRO = (Step("nothing tracked", _buds(70), expected=TrackedState.NOTHING_TRACKED),)
LOOP = (
    Step("live 84", _buds(84), track=MAC1, expected=TrackedState.LIVE),
    Step("stale 84", _buds(84), advance=STALE_JUMP, expected=TrackedState.STALE),
    Step("live 25", _buds(25), expected=TrackedState.LIVE),
    Step("live 10", _buds(10), expected=TrackedState.LIVE),
    Step("live 100", _buds(100), expected=TrackedState.LIVE),
    Step("many devices", _many_devices(), expected=TrackedState.LIVE),
    Step(
        "device without a value",
        ((MAC1, BUDS, 84, True), (MAC2, HEADSET, None, False)),
        expected=TrackedState.LIVE,
    ),
    Step("no level yet", _buds(None), expected=TrackedState.NO_LEVEL),
    Step("not connected 60", _buds(60, connected=False), expected=TrackedState.DISCONNECTED),
    Step("not found", (OTHER,), expected=TrackedState.NOT_FOUND),
    Step(
        "Bluetooth off",
        _buds(60, connected=False),
        bluetooth_off=True,
        expected=TrackedState.BLUETOOTH_OFF,
    ),
    Step("no devices", (), expected=TrackedState.NO_DEVICES),
    Step("backend error", error="fake backend failure", expected=TrackedState.NO_DEVICES),
)


class CyclingBackend:
    """Replays the steps in order and loops over `LOOP`; time is virtual, so S4 comes at once.

    The first read waits `pause_s` first, so the tray shows its "looking for devices" look.
    `on_step(step)` runs before each read (the runner uses it to track a device).
    """

    def __init__(
        self,
        pause_s: float = 0.0,
        on_step: Callable[[Step], None] | None = None,
        start: datetime | None = None,
    ) -> None:
        self._now = start or datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
        self._pause_s = pause_s
        self._on_step = on_step
        self._lock = threading.Lock()
        self._index = 0
        self.completed_cycles = 0

    def clock(self) -> datetime:
        return self._now

    def next_step(self) -> Step:
        steps = INTRO + LOOP
        with self._lock:
            step = steps[self._index]
            self._index += 1
            if self._index == len(steps):
                self._index = len(INTRO)
                self.completed_cycles += 1
            return step

    def read(self) -> Scan:
        if self._pause_s:
            time.sleep(self._pause_s)
            self._pause_s = 0.0
        step = self.next_step()
        self._now += step.advance
        if self._on_step is not None:
            self._on_step(step)
        if step.error is not None:
            raise BackendError(step.error)
        readings = tuple(Reading(m, n, b, c, self._now) for m, n, b, c in step.readings)
        return Scan(readings, step.bluetooth_off, self._now)


SECOND_START = """
import sys
from pathlib import Path
from PySide6.QtCore import QCoreApplication
from budbattery.instance import SingleInstance
app = QCoreApplication([])
SingleInstance(Path(sys.argv[1])).notify_running()
"""


def _open_popup_later(lock_dir: Path, started: list[subprocess.Popen]) -> None:
    """Open the popup once, the way a real second start does: another process.

    The QML loads one event-loop turn after the tray, so wait a moment first. The process is
    appended to `started`; `main` reaps it on exit.
    """
    from PySide6.QtCore import QCoreApplication, QTimer

    def second_start() -> None:
        started.append(
            subprocess.Popen(
                [sys.executable, "-c", SECOND_START, str(lock_dir)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        )

    QTimer.singleShot(1000, QCoreApplication.instance(), second_start)


def _reap(started: list[subprocess.Popen]) -> None:
    for process in started:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--step-ms", type=int, default=3000, help="time per step (default 3000)")
    parser.add_argument("--cycles", type=int, default=0, help="quit after N cycles (0 = run on)")
    parser.add_argument("--open", action="store_true", help="open the popup once at start")
    args = parser.parse_args(argv)

    holder: dict[str, Any] = {}
    second_starts: list[subprocess.Popen] = []

    def on_step(step: Step) -> None:
        if step.track is not None:
            holder["service"].track(step.track)

    backend = CyclingBackend(args.step_ms / 1000, on_step)

    def on_ready(service: DeviceService) -> None:
        holder["service"] = service
        if args.open:
            _open_popup_later(holder["lock_dir"], second_starts)
        if args.cycles <= 0:
            return
        from PySide6.QtCore import QCoreApplication, QTimer

        timer = QTimer(QCoreApplication.instance())
        timer.setInterval(100)

        def check() -> None:
            if backend.completed_cycles >= args.cycles:
                timer.stop()
                QTimer.singleShot(args.step_ms, QCoreApplication.quit)

        timer.timeout.connect(check)
        timer.start()

    with tempfile.TemporaryDirectory(prefix="budbattery-fake-") as folder:
        root = Path(folder)
        holder["lock_dir"] = root / "lock"
        code = app.run(
            backend,
            ConfigStore(root / "config.json"),
            poll_interval_ms=args.step_ms,
            lock_dir=root / "lock",
            log_path=root / "logs" / "fake_tray.log",
            debug=False,
            clock=backend.clock,
            on_ready=on_ready,
            autostart=_memory_autostart(),
        )
        _reap(second_starts)
        logs.teardown_logging()  # release the log file before the folder is removed
        return code


def _memory_autostart():
    """An Autostart over a dict, so this demo never writes the real Run key."""
    from budbattery.autostart import Autostart

    class MemoryRegistry:
        def __init__(self) -> None:
            self.values: dict = {}

        def read(self, path, name):
            return self.values.get((path, name))

        def write_string(self, path, name, value) -> None:
            self.values[(path, name)] = (value, 1)

        def delete(self, path, name) -> None:
            self.values.pop((path, name), None)

    return Autostart(MemoryRegistry(), lambda: "budbattery")


if __name__ == "__main__":
    raise SystemExit(main())
