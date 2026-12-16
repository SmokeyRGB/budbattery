"""Pure popup view model: snapshot -> texts, rows and card for the QML popup (change 05, D2)."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from datetime import datetime

from PySide6.QtCore import QCoreApplication

from budbattery.service import DeviceEntry, Snapshot, TrackedState
from budbattery.ui.text import camel, fill
from budbattery.ui.tokens import level_status


def format_age(seconds: float) -> str:
    """Whole units, rounded down: `N s`, `N min`, `N h`, `N d`; a negative age is `0 s`."""
    whole = math.floor(max(seconds, 0))
    if whole < 60:
        return fill(QCoreApplication.translate("Popup", "%1 s"), str(whole))
    if whole < 3600:
        return fill(QCoreApplication.translate("Popup", "%1 min"), str(whole // 60))
    if whole < 86400:
        return fill(QCoreApplication.translate("Popup", "%1 h"), str(whole // 3600))
    return fill(QCoreApplication.translate("Popup", "%1 d"), str(whole // 86400))


@dataclass(frozen=True)
class CardView:
    icon: str  # asset icon name without .svg
    headline: str
    status_line: str  # S6 and S7: a second line under the name
    hint: str
    extra_hint: str  # only S3 with nothing connected
    percent_text: str
    level: int | None
    status: str  # tokens.Status value, "" when no level is shown
    muted: bool
    updated_text: str  # S1 only
    can_remind: bool  # a device is tracked: the card has the Reminders button (change 09)
    device_name: str  # the tracked device's name (its MAC before it is listed); "" if none


@dataclass(frozen=True)
class RowView:
    mac: str
    name: str
    secondary: str
    percent_text: str
    level: int | None
    status: str
    muted: bool
    tracked: bool


@dataclass(frozen=True)
class PopupView:
    kind: str  # "looking" | "error_only" | "state"
    state: str  # TrackedState value or ""
    error_banner: str
    error_detail: str
    card: CardView | None
    connected_rows: tuple[RowView, ...]
    not_connected_rows: tuple[RowView, ...]
    show_list: bool
    any_connected: bool
    no_connected_text: str
    list_heading: str  # heading above the selectable list
    footer_text: str


def _percent(level: int) -> str:
    return fill(QCoreApplication.translate("Popup", "%1%"), str(level))


def _age(now: datetime, then: datetime) -> str:
    return format_age((now - then).total_seconds())


def _connected_row(entry: DeviceEntry) -> RowView:
    secondary = (
        QCoreApplication.translate("Popup", "Tracked in tray")
        if entry.tracked
        else QCoreApplication.translate("Popup", "Connected")
    )
    battery = entry.battery
    return RowView(
        mac=entry.mac,
        name=entry.name,
        secondary=secondary,
        percent_text=(
            _percent(battery) if battery is not None else QCoreApplication.translate("Popup", "—")
        ),
        level=battery,
        status=level_status(battery, True).value if battery is not None else "",
        muted=False,
        tracked=entry.tracked,
    )


def _last_seen_text(entry: DeviceEntry, now: datetime) -> str:
    """Second line for a not-connected device that has a value."""
    assert entry.battery is not None
    percent = _percent(entry.battery)
    if entry.last_seen is None:
        return fill(QCoreApplication.translate("Popup", "Last seen: %1"), percent)
    age = _age(now, entry.last_seen)
    return fill(QCoreApplication.translate("Popup", "Last seen %1: %2"), age, percent)


def _not_connected_row(entry: DeviceEntry, now: datetime) -> RowView:
    if entry.battery is None:
        secondary = QCoreApplication.translate("Popup", "Not connected")
    else:
        secondary = _last_seen_text(entry, now)
    return RowView(
        mac=entry.mac,
        name=entry.name,
        secondary=secondary,
        percent_text="",  # the value sits in `secondary` only
        level=entry.battery,
        status=level_status(entry.battery, False).value,
        muted=True,
        tracked=entry.tracked,
    )


def _sorted(entries: list[DeviceEntry]) -> list[DeviceEntry]:
    return sorted(entries, key=lambda e: (e.name.casefold(), e.mac))


def _card(snapshot: Snapshot, now: datetime, any_connected: bool) -> CardView:
    state = snapshot.state
    entry = snapshot.tracked
    name = entry.name if entry is not None else ""
    base = {
        "status_line": "",
        "hint": "",
        "extra_hint": "",
        "percent_text": "",
        "level": None,
        "status": "",
        "muted": False,
        "updated_text": "",
        "can_remind": bool(snapshot.tracked_macs),
        "device_name": name or next(iter(snapshot.tracked_macs), ""),
    }

    def card(icon: str, headline: str, **changes: object) -> CardView:
        return CardView(icon=icon, headline=headline, **{**base, **changes})  # type: ignore[arg-type]

    if state in (TrackedState.LIVE, TrackedState.STALE) and entry is not None:
        level = entry.battery
        assert level is not None
        shown = {
            "percent_text": _percent(level),
            "level": level,
            "status": level_status(level, True).value,
        }
        if state is TrackedState.LIVE:
            when = snapshot.updated_at
            updated = (
                fill(QCoreApplication.translate("Popup", "Updated %1 ago"), _age(now, when))
                if when
                else ""
            )
            return card("headphones", name, updated_text=updated, **shown)
        return card(
            "headphones",
            name,
            hint=QCoreApplication.translate("Popup", "Battery data may be outdated"),
            **shown,
        )
    if state is TrackedState.NO_LEVEL:
        return card(
            "headphones",
            QCoreApplication.translate("Popup", "No battery level yet"),
            hint=QCoreApplication.translate(
                "Popup",
                "Your device is connected but hasn't reported its battery. "
                "Some devices only do this while hands-free calling is active.",
            ),
        )
    if state is TrackedState.NOTHING_TRACKED:
        extra = (
            ""
            if any_connected
            else QCoreApplication.translate("Popup", "Connect a device to see its live level")
        )
        return card(
            "headphones",
            QCoreApplication.translate("Popup", "No device tracked"),
            hint=QCoreApplication.translate(
                "Popup", "Pick a device from the list to see its battery here."
            ),
            extra_hint=extra,
        )
    if state is TrackedState.NO_DEVICES:
        return card(
            "search_off",
            QCoreApplication.translate("Popup", "No Bluetooth devices found"),
            hint=QCoreApplication.translate(
                "Popup",
                "Pair a headset or earbuds in Windows Bluetooth settings, "
                "then it will appear here.",
            ),
        )
    if state is TrackedState.DISCONNECTED and entry is not None:
        if entry.battery is None:
            status_line = QCoreApplication.translate("Popup", "Not connected")
        elif entry.last_seen is None:
            status_line = fill(
                QCoreApplication.translate("Popup", "%1 · %2"),
                QCoreApplication.translate("Popup", "Not connected"),
                fill(
                    QCoreApplication.translate("Popup", "Last seen: %1"),
                    _percent(entry.battery),
                ),
            )
        else:
            status_line = fill(
                QCoreApplication.translate("Popup", "%1 · %2"),
                QCoreApplication.translate("Popup", "Not connected"),
                fill(
                    QCoreApplication.translate("Popup", "Last seen %1 ago: %2"),
                    _age(now, entry.last_seen),
                    _percent(entry.battery),
                ),
            )
        return card(
            "bluetooth_disabled",
            name,
            status_line=status_line,
            level=entry.battery,
            status=level_status(entry.battery, False).value,
            muted=True,
        )
    if state is TrackedState.NOT_FOUND:
        return card(
            "search_off",
            name,
            status_line=QCoreApplication.translate("Popup", "Not found"),
            hint=QCoreApplication.translate(
                "Popup",
                "Windows no longer lists this device. It stays tracked until you pick another one.",
            ),
        )
    return card(
        "bluetooth_disabled",
        QCoreApplication.translate("Popup", "Bluetooth is off"),
        hint=QCoreApplication.translate(
            "Popup", "Turn on Bluetooth in Windows to see your device's battery."
        ),
    )


def popup_view(
    snapshot: Snapshot | None, *, failing: bool, now: datetime, interval_s: int
) -> PopupView:
    """The popup's content for a snapshot; `None` = no poll result yet.

    `failing` marks an unexpected poll failure the snapshot does not know about.
    """
    failing = failing or (snapshot is not None and snapshot.error is not None)
    footer = fill(QCoreApplication.translate("Popup", "Polling every %1 s"), str(interval_s))
    no_connected = QCoreApplication.translate("Popup", "No devices connected")
    heading = QCoreApplication.translate("Popup", "Track this device")
    banner = (
        QCoreApplication.translate("Popup", "Can't read Bluetooth devices right now")
        if failing
        else ""
    )

    if snapshot is None or snapshot.state is None:
        return PopupView(
            kind="error_only" if failing else "looking",
            state="",
            error_banner=banner,
            error_detail="",
            card=None,
            connected_rows=(),
            not_connected_rows=(),
            show_list=False,
            any_connected=False,
            no_connected_text=no_connected,
            list_heading=heading,
            footer_text=footer,
        )

    detail = ""
    if failing and snapshot.updated_at is not None:
        detail = fill(
            QCoreApplication.translate("Popup", "Showing the last reading from %1 ago."),
            _age(now, snapshot.updated_at),
        )
    connected = _sorted([d for d in snapshot.devices if d.connected])
    not_connected = _sorted([d for d in snapshot.devices if not d.connected])
    any_connected = bool(connected)
    return PopupView(
        kind="state",
        state=snapshot.state.value,
        error_banner=banner,
        error_detail=detail,
        card=_card(snapshot, now, any_connected),
        connected_rows=tuple(_connected_row(d) for d in connected),
        not_connected_rows=tuple(_not_connected_row(d, now) for d in not_connected),
        show_list=snapshot.state not in (TrackedState.NO_DEVICES, TrackedState.BLUETOOTH_OFF),
        any_connected=any_connected,
        no_connected_text=no_connected,
        list_heading=heading,
        footer_text=footer,
    )


def _camelise(value: object) -> object:
    if isinstance(value, dict):
        return {camel(k): _camelise(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_camelise(v) for v in value]
    return value


def view_to_dict(view: PopupView) -> dict:
    """The view as plain dicts and lists with camelCase keys, for QML."""
    return _camelise(asdict(view))  # type: ignore[return-value]
