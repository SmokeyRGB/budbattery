"""Spike for change 06b (design D1): when does each battery node become fresh after a connect?

Run:  uv run python spikes/battery_freshness/watch.py [--winrt] [--sample-ms N]

Output (local time with milliseconds, one line each):
  [sample] per node of a MAC (battery-bearing or device-level): battery, connected, present or
           parent token changed; the first sample prints the initial state
  [link]   per MAC and parent token: link up / link down (up = any node of that token connected)
  [props]  node properties whose value changed together with a battery or connected change
  [event]  CfgmgrDeviceEvents report (where the app's immediate and follow-up polls would fall)
  [winrt]  with --winrt (needs `uv sync --group spike`): DeviceWatcher Added/Updated events that
           carry the battery property
  --- note: <text> ---  typed notes

Owner run steps. Type a short note and press Enter before each step. End with Ctrl+C.
  1. Headset connected and idle for 2 minutes (baseline: do values move without a connect?).
  2. Disconnect by power-off, then connect (3 times).
  3. Earbuds into the case for at least 15 minutes, so the real level rises, then out.
     This is the 06c case: the stored value is from before the disconnect, so the time to the
     first fresh value can be measured.
  4. Bluetooth off, then on, in Settings (3 times). This is the 06b case: does the BLE node come
     up first with a stale value, and when does it change?
  5. Optional, if the headset supports it: a short hands-free call (does the value refresh on
     its own?).
  6. Start the spike while the headset has been connected for over 10 minutes. Do nodes
     disagree at the first sample?

WARNING: the output contains real MACs and device names. Keep it in chat and in a local scratch
file. Never commit it.
"""

from __future__ import annotations

import argparse
import sys
import threading
import traceback
from datetime import datetime

from budbattery.backend.cfgmgr import (
    BATTERY_KEY,
    Node,
    dump_node_properties,
    format_value,
    group_nodes,
    read_nodes,
)
from budbattery.backend.device_events import CfgmgrDeviceEvents

_print_lock = threading.Lock()


def emit(tag: str, text: str) -> None:
    """One output line: local time with milliseconds, then the text."""
    now = datetime.now()
    stamp = now.strftime("%H:%M:%S.") + f"{now.microsecond // 1000:03d}"
    with _print_lock:
        print(f"{stamp} [{tag}] {text}" if tag else f"{stamp} {text}", flush=True)


def _is_device_node(instance_id: str) -> bool:
    """True for a device-level node (``BTHENUM\\Dev_...`` or ``BTHLE\\Dev_...``)."""
    parts = instance_id.split("\\")
    return (
        len(parts) > 1
        and parts[0].upper() in ("BTHENUM", "BTHLE")
        and parts[1].lower().startswith("dev_")
    )


def _state(node: Node) -> tuple:
    return (node.battery, node.connected, node.present, node.parent_token)


def _describe(node: Node, old: tuple | None) -> str:
    labels = ("battery", "connected", "present", "token")
    new = _state(node)
    if old is None:
        return ", ".join(f"{label}={v}" for label, v in zip(labels, new, strict=True))
    return "; ".join(
        f"{label} {o} -> {n}" for label, o, n in zip(labels, old, new, strict=True) if o != n
    )


def _diff_props(node: Node, last_dumps: dict[str, dict]) -> None:
    """Dump the node's properties and print every key whose value changed since its last dump."""
    try:
        dump = {key: format_value(value) for key, value in dump_node_properties(node.instance_id)}
        previous = last_dumps.get(node.instance_id)
        if previous is not None:
            for key in sorted(dump.keys() | previous.keys(), key=str):
                old, new = previous.get(key, "<absent>"), dump.get(key, "<absent>")
                if old != new:
                    emit("props", f"{node.instance_id} {key}: {old} -> {new}")
        last_dumps[node.instance_id] = dump
    except Exception:
        emit(
            "x",
            f"dump of {node.instance_id} raised: " + traceback.format_exc().replace("\n", " | "),
        )


def _sampler(interval: float, stop: threading.Event) -> None:
    previous: dict[str, tuple] | None = None
    links: dict[tuple[str, str | None], bool] = {}
    last_dumps: dict[str, dict] = {}
    while not stop.is_set():
        try:
            nodes = read_nodes()
            current: dict[str, tuple] = {}
            watched: list[Node] = []
            for node in nodes:
                if node.mac and (node.battery is not None or _is_device_node(node.instance_id)):
                    watched.append(node)
                    current[node.instance_id] = _state(node)
            for node in watched:
                old = None if previous is None else previous.get(node.instance_id)
                new = current[node.instance_id]
                first = previous is None or old is None
                if not first and old == new:
                    continue
                emit("sample", f"{node.mac} {node.instance_id} {_describe(node, old)}")
                battery_or_connected_changed = first or old[:2] != new[:2]
                if battery_or_connected_changed:  # first sample: baseline for every watched node
                    _diff_props(node, last_dumps)
            if previous is not None:
                for iid in previous.keys() - current.keys():
                    emit("sample", f"{iid} gone")
            devices, _ = group_nodes(nodes)
            seen: set[tuple[str, str | None]] = set()
            for device in devices:
                for token in sorted({n.parent_token for n in device.nodes}, key=str):
                    key = (device.mac, token)
                    seen.add(key)
                    up = any(n.connected for n in device.nodes if n.parent_token == token)
                    if links.get(key) != up:
                        emit("link", f"{device.mac} token={token} link {'up' if up else 'down'}")
                        links[key] = up
            for key in set(links) - seen:
                del links[key]
            previous = current
        except Exception:
            emit("x", "sampler raised: " + traceback.format_exc().replace("\n", " | "))
        stop.wait(interval)


def _start_winrt() -> object | None:
    """Start a WinRT DeviceWatcher with the battery key as additional property, or None."""
    try:
        from winrt.windows.devices.enumeration import DeviceInformation, DeviceInformationKind

        prop = f"{BATTERY_KEY[0]} {BATTERY_KEY[1]}"
        # Empty AQS: no Bluetooth-only filter was verified, so no guess; events without the
        # battery property are skipped below.
        watcher = DeviceInformation.create_watcher("", [prop], DeviceInformationKind.DEVICE)

        def value(props) -> object | None:
            try:
                return props.get(prop)
            except Exception:
                return None

        def on_added(sender, info):
            v = value(info.properties)
            if v is not None:
                emit("winrt", f"Added id={info.id} battery={v}")

        def on_updated(sender, update):
            v = value(update.properties)
            if v is not None:
                emit("winrt", f"Updated id={update.id} battery={v}")

        watcher.add_added(on_added)
        watcher.add_updated(on_updated)
        watcher.start()
        emit("winrt", "subscribed")
        return watcher
    except Exception as exc:
        emit("winrt", f"failed: {exc!r}")
        return None


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--winrt", action="store_true", help="also run a WinRT DeviceWatcher")
    parser.add_argument("--sample-ms", type=int, default=250, help="sampler interval (ms)")
    args = parser.parse_args()

    emit("", f"watch.py started {datetime.now():%Y-%m-%d}")
    stop = threading.Event()
    events = CfgmgrDeviceEvents()
    try:
        started = events.start(lambda: emit("event", "device change reported"))
        emit("event", "subscribed" if started else "failed: no subscription")
    except Exception as exc:
        emit("event", f"failed: {exc!r}")
    threading.Thread(
        target=_sampler, args=(args.sample_ms / 1000, stop), daemon=True, name="sampler"
    ).start()
    watcher = _start_winrt() if args.winrt else None

    try:
        for line in sys.stdin:
            emit("", f"--- note: {line.strip()} ---")
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        try:
            events.stop()
        except Exception:
            pass
        if watcher is not None:
            try:
                watcher.stop()
            except Exception:
                pass
        emit("", "stopped")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
