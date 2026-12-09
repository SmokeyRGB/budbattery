"""FakeBackend: scripted scans, last one repeated."""

from datetime import UTC, datetime

import pytest

from budbattery.backend.base import Reading, Scan
from budbattery.backend.fake import FakeBackend

TS = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def test_scripted_sequence_in_order_then_last_repeated():
    on = Scan((Reading("02:00:00:00:00:01", "Example Buds", 80, True, TS),), False, TS)
    off = Scan((Reading("02:00:00:00:00:01", "Example Buds", 80, False, TS),), True, TS)
    fake = FakeBackend([on, off])
    assert [fake.read(), fake.read(), fake.read()] == [on, off, off]


def test_empty_sequence_raises():
    with pytest.raises(ValueError):
        FakeBackend([])
