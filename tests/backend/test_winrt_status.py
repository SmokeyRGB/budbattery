"""WinRT probe logic with injected fakes (no WinRT, no hardware)."""

import asyncio

import pytest

from budbattery.backend import winrt_status


class _Status:
    CONNECTED = "C"
    DISCONNECTED = "D"


class _Device:
    def __init__(self, status):
        self.connection_status = status
        self.closed = False

    def close(self):
        self.closed = True


def _fake_cls(result=None, delay=0.0, error=None):
    class Cls:
        seen = []

        @staticmethod
        async def from_bluetooth_address_async(addr):
            Cls.seen.append(addr)
            if delay:
                await asyncio.sleep(delay)
            if error:
                raise error
            return result

    return Cls


def _patch(monkeypatch, cls):
    monkeypatch.setattr(winrt_status, "_load_winrt", lambda: (cls, _Status))


def test_mac_to_int():
    assert winrt_status.mac_to_int("02:00:00:00:00:01") == 0x020000000001
    assert winrt_status.mac_to_int("02-00-00-00-00-ff") == 0x0200000000FF
    assert winrt_status.mac_to_int("020000000001") == 0x020000000001


def test_mac_to_int_rejects_garbage():
    with pytest.raises(ValueError):
        winrt_status.mac_to_int("02:00:00")


def test_unavailable_when_import_fails(monkeypatch):
    def boom():
        raise ImportError("no winrt")

    monkeypatch.setattr(winrt_status, "_load_winrt", boom)
    result = winrt_status.connection_status("02:00:00:00:00:01")
    assert result.startswith("unavailable")
    assert "uv sync --group spike" in result


def test_connected(monkeypatch):
    dev = _Device(_Status.CONNECTED)
    cls = _fake_cls(dev)
    _patch(monkeypatch, cls)
    assert winrt_status.connection_status("02:00:00:00:00:01") == "connected"
    assert cls.seen == [0x020000000001]
    assert dev.closed


def test_disconnected(monkeypatch):
    _patch(monkeypatch, _fake_cls(_Device(_Status.DISCONNECTED)))
    assert winrt_status.connection_status("02:00:00:00:00:01") == "disconnected"


def test_not_found(monkeypatch):
    _patch(monkeypatch, _fake_cls(None))
    assert winrt_status.connection_status("02:00:00:00:00:01") == "not found"


def test_timeout_is_reported_not_raised(monkeypatch):
    _patch(monkeypatch, _fake_cls(_Device(_Status.CONNECTED), delay=1.0))
    assert winrt_status.connection_status("02:00:00:00:00:01", timeout=0.05) == "error: timeout"


def test_exception_is_reported_not_raised(monkeypatch):
    _patch(monkeypatch, _fake_cls(error=RuntimeError("boom")))
    assert winrt_status.connection_status("02:00:00:00:00:01") == "error: RuntimeError: boom"


def test_error_carries_the_hresult_for_matching(monkeypatch):
    err = OSError(-2147020577, "localised text")  # 0x800710DF
    _patch(monkeypatch, _fake_cls(error=err))
    out = winrt_status.connection_status("02:00:00:00:00:01")
    assert out.startswith("error: OSError 0x800710DF: ")


def test_positive_errno_is_not_reported_as_an_hresult(monkeypatch):
    _patch(monkeypatch, _fake_cls(error=ValueError(5)))
    assert winrt_status.connection_status("02:00:00:00:00:01") == "error: ValueError: 5"
