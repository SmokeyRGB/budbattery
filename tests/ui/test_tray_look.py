"""Snapshot -> tray look (change 04, spec tray-status)."""

from datetime import UTC, datetime, timedelta

import pytest

from budbattery.backend.base import BackendError, Reading, Scan
from budbattery.backend.fake import FakeBackend
from budbattery.config import Config, ConfigStore
from budbattery.service import DeviceService
from budbattery.ui.tray import TOOLTIP_MAX, TrayLook, _utf16_len, tray_look
from budbattery.ui.tray_icon import TrayVariant

MAC1 = "02:00:00:00:00:01"
MAC2 = "02:00:00:00:00:02"
T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def rd(mac, battery, connected, ts=T0, name="Example Buds"):
    return Reading(mac, name, battery, connected, ts)


def scan(*readings, off=False, ts=T0):
    return Scan(tuple(readings), off, ts)


class Script:
    """A backend that returns scans in order and raises for a BackendError entry."""

    def __init__(self, *items):
        self._items = list(items)

    def read(self):
        item = self._items.pop(0) if len(self._items) > 1 else self._items[0]
        if isinstance(item, Exception):
            raise item
        return item


def service(tmp_path, items, tracked=MAC1):
    store = ConfigStore(tmp_path / "config.json")
    if tracked:
        store.save(Config(tracked=(tracked,)))
    return DeviceService(Script(*items), store)


def look_after(tmp_path, *items, tracked=MAC1, polls=1):
    svc = service(tmp_path, items, tracked)
    snap = None
    for _ in range(polls):
        snap = svc.poll()
    return tray_look(snap)


def test_live_level(tmp_path):
    look = look_after(tmp_path, scan(rd(MAC1, 84, True)))
    assert look == TrayLook(TrayVariant.LEVEL, 84, "Example Buds — 84%")


def test_live_tooltip_at_10(tmp_path):
    assert look_after(tmp_path, scan(rd(MAC1, 10, True))).tooltip == "Example Buds — 10%"


def test_stale_looks_like_live_at_the_same_level(tmp_path):
    later = T0 + timedelta(minutes=61)
    stale = look_after(
        tmp_path,
        scan(rd(MAC1, 40, True)),
        scan(rd(MAC1, 40, True, later), ts=later),
        polls=2,
    )
    live = look_after(tmp_path / "x", scan(rd(MAC1, 40, True)))
    assert stale == live and stale.variant is TrayVariant.LEVEL and stale.level == 40


def test_no_level_yet(tmp_path):
    look = look_after(tmp_path, scan(rd(MAC1, None, True)))
    assert look == TrayLook(TrayVariant.NO_LEVEL, None, "Example Buds — no level yet")


def test_nothing_tracked(tmp_path):
    look = look_after(tmp_path, scan(rd(MAC1, 50, True)), tracked=None)
    assert look == TrayLook(TrayVariant.NO_DEVICE, None, "budbattery — no device tracked")


def test_no_devices_known(tmp_path):
    look = look_after(tmp_path, scan())
    assert look == TrayLook(TrayVariant.NO_DEVICE, None, "budbattery — no Bluetooth devices found")


def test_not_scanned_yet():
    assert tray_look(None) == TrayLook(
        TrayVariant.NO_DEVICE, None, "budbattery — looking for devices"
    )


def test_snapshot_without_scan_and_without_error_is_looking(tmp_path):
    svc = service(tmp_path, [scan()])
    assert tray_look(svc.snapshot).tooltip == "budbattery — looking for devices"


def test_disconnected_shows_the_last_level(tmp_path):
    look = look_after(tmp_path, scan(rd(MAC1, 60, False)))
    assert look == TrayLook(TrayVariant.DISCONNECTED, 60, "Example Buds — not connected")


def test_disconnected_without_a_level(tmp_path):
    look = look_after(tmp_path, scan(rd(MAC1, None, False)))
    assert look == TrayLook(TrayVariant.DISCONNECTED, None, "Example Buds — not connected")


def test_not_found(tmp_path):
    look = look_after(tmp_path, scan(rd(MAC2, 50, True)), tracked=MAC1)
    assert look.variant is TrayVariant.NOT_FOUND and look.level is None
    assert look.tooltip == f"{MAC1} — not found"


def test_not_found_uses_the_remembered_name(tmp_path):
    items = (scan(rd(MAC1, 50, True, name="Example Headset")), scan(rd(MAC2, 50, True)))
    look = look_after(tmp_path, *items, polls=2)
    assert look.tooltip == "Example Headset — not found"


def test_bluetooth_off(tmp_path):
    look = look_after(tmp_path, scan(rd(MAC1, 50, False), off=True))
    assert look == TrayLook(TrayVariant.BLUETOOTH_OFF, None, "budbattery — Bluetooth is off")


def test_error_after_success_keeps_icon_and_adds_suffix(tmp_path):
    ok = scan(rd(MAC1, 84, True))
    snap_ok = look_after(tmp_path, ok)
    look = look_after(tmp_path / "e", ok, BackendError("boom"), polls=2)
    assert (look.variant, look.level) == (snap_ok.variant, snap_ok.level)
    assert look.tooltip == "Example Buds — 84% · can't update"


def test_error_before_any_scan(tmp_path):
    look = look_after(tmp_path, BackendError("boom"))
    assert look == TrayLook(
        TrayVariant.NO_DEVICE, None, "budbattery — can't read Bluetooth devices"
    )


def test_recovery_drops_the_suffix(tmp_path):
    ok = scan(rd(MAC1, 84, True))
    look = look_after(tmp_path, ok, BackendError("boom"), ok, polls=3)
    assert look.tooltip == "Example Buds — 84%"


def test_error_suffix_on_name_free_states(tmp_path):
    look = look_after(tmp_path, scan(), BackendError("boom"), polls=2)
    assert look.tooltip == "budbattery — no Bluetooth devices found · can't update"


def test_a_device_name_with_placeholders_is_used_literally(tmp_path):
    items = (scan(rd(MAC1, 77, True, name="100%2 %1")),)
    look = look_after(tmp_path, *items)
    assert look.tooltip == "100%2 %1 — 77%"


def test_a_device_name_with_placeholders_survives_the_error_suffix(tmp_path):
    ok = scan(rd(MAC1, 77, True, name="%1 %2"))
    look = look_after(tmp_path, ok, BackendError("boom"), polls=2)
    assert look.tooltip == "%1 %2 — 77% · can't update"


def test_very_long_name_is_cut_and_the_rest_stays_whole(tmp_path):
    name = "N" * 200
    ok = scan(rd(MAC1, 50, True, name=name))
    look = look_after(tmp_path, ok, BackendError("boom"), polls=2)
    assert len(look.tooltip) <= TOOLTIP_MAX
    assert look.tooltip.endswith("50% · can't update")
    assert look.tooltip.split(" — ")[0].endswith("…")
    assert len(look.tooltip) == TOOLTIP_MAX


def test_long_name_without_error_is_cut(tmp_path):
    look = look_after(tmp_path, scan(rd(MAC1, 5, True, name="é" * 300)))
    assert len(look.tooltip) == TOOLTIP_MAX and look.tooltip.endswith("… — 5%")


def test_short_name_is_not_touched(tmp_path):
    name = "N" * 50
    look = look_after(tmp_path, scan(rd(MAC1, 5, True, name=name)))
    assert look.tooltip == f"{name} — 5%"


@pytest.mark.parametrize("failing", [False, True])
def test_every_name_free_tooltip_fits(tmp_path, failing):
    cases = [
        (scan(rd(MAC1, 50, True)), None),  # nothing tracked
        (scan(), MAC1),  # no devices
        (scan(rd(MAC1, 50, False), off=True), MAC1),  # Bluetooth off
    ]
    for i, (s, tracked) in enumerate(cases):
        items = (s, BackendError("x")) if failing else (s,)
        look = look_after(tmp_path / str(i), *items, tracked=tracked, polls=len(items))
        assert len(look.tooltip) <= TOOLTIP_MAX
    assert len(tray_look(None).tooltip) <= TOOLTIP_MAX


def test_fake_backend_scans_work_too(tmp_path):
    store = ConfigStore(tmp_path / "config.json")
    store.save(Config(tracked=(MAC1,)))
    svc = DeviceService(FakeBackend([scan(rd(MAC1, 25, True))]), store)
    assert tray_look(svc.poll()).level == 25


def test_unexpected_failure_marks_a_live_snapshot(tmp_path):
    svc = service(tmp_path, [scan(rd(MAC1, 84, True))])
    look = tray_look(svc.poll(), failing=True)
    assert (look.variant, look.level) == (TrayVariant.LEVEL, 84)
    assert look.tooltip == "Example Buds — 84% · can't update"


def test_unexpected_failure_before_any_snapshot():
    assert tray_look(None, failing=True) == TrayLook(
        TrayVariant.NO_DEVICE, None, "budbattery — can't read Bluetooth devices"
    )


def test_name_with_surrogate_pairs_is_cut_by_utf16_units(tmp_path):
    name = "a" * 110 + "😀" * 10
    look = look_after(tmp_path, scan(rd(MAC1, 84, True, name=name)))
    tooltip = look.tooltip
    assert _utf16_len(tooltip) <= TOOLTIP_MAX
    assert tooltip.endswith("— 84%")
    assert "…" in tooltip
    tooltip.encode("utf-16-le")  # raises on a lone surrogate
    assert not any(0xD800 <= ord(c) <= 0xDFFF for c in tooltip)
