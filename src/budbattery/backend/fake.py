"""Scripted backend for tests and UI work: no hardware, no Windows."""

from __future__ import annotations

from collections.abc import Sequence

from budbattery.backend.base import Scan


class FakeBackend:
    """Returns the given scans in order and repeats the last one once they are used up."""

    def __init__(self, scans: Sequence[Scan]) -> None:
        self._scans = tuple(scans)
        if not self._scans:
            raise ValueError("FakeBackend needs at least one scan")
        self._index = 0

    def read(self) -> Scan:
        scan = self._scans[self._index]
        if self._index < len(self._scans) - 1:
            self._index += 1
        return scan
