"""Per-run memory for the battery rule: when links came up, when node values changed.

Change 06b, ADR 0024. Pure: no ctypes, no Qt, and no runtime import of ``cfgmgr`` (which
imports this module); the node and device types are used for type hints only.

A *link* is ``(MAC, parent token)``, or ``(MAC, instance ID)`` for a node without a parent token.
Times are monotonic seconds supplied by the caller.
"""

from __future__ import annotations

import threading
from collections.abc import Iterable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from budbattery.backend.cfgmgr import Device, Node

LinkKey = tuple[str, str]


def _link_key(device: Device, node: Node) -> LinkKey:
    return (device.mac, node.parent_token if node.parent_token is not None else node.instance_id)


class NodeHistory:
    """What the backend has seen over its scans: link-up times and value changes per node."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._link_up: dict[LinkKey, float] = {}
        self._last_value: dict[str, int] = {}  # instance ID -> last battery value seen
        self._changed: dict[str, float] = {}  # instance ID -> time of the last observed change

    def observe(self, devices: Iterable[Device], now: float) -> None:
        """Record one scan. A link that is up for the first time is up since ``now``; a link that
        is down, or missing from the scan, is forgotten. A link whose connected flag could not be
        read (``Node.connected_unknown``) keeps its earlier state, unless another node on the same
        link read the flag cleanly (then that reading decides). A value change counts only for a
        node that had a value in an earlier scan and now has a different one (a first value is no
        change)."""
        devices = list(devices)
        up_now: set[LinkKey] = set()
        unknown: set[LinkKey] = set()
        clean: set[LinkKey] = set()
        all_keys: set[LinkKey] = set()
        ids: set[str] = set()
        for device in devices:
            for node in device.nodes:
                key = _link_key(device, node)
                all_keys.add(key)
                if node.connected:
                    up_now.add(key)
                elif node.connected_unknown:
                    unknown.add(key)
                if node.connected_value is not None and not node.connected_unknown:
                    clean.add(key)
                ids.add(node.instance_id)
        unknown -= up_now | clean
        with self._lock:
            for key in up_now:
                self._link_up.setdefault(key, now)
            for key in list(self._link_up):
                if key not in up_now and key not in unknown:
                    del self._link_up[key]
            for device in devices:
                for node in device.nodes:
                    iid, battery = node.instance_id, node.battery
                    if battery is None:
                        continue
                    previous = self._last_value.get(iid)
                    if previous is not None and battery != previous:
                        self._changed[iid] = now
                    self._last_value[iid] = battery
            for table in (self._last_value, self._changed):
                for iid in [i for i in table if i not in ids]:
                    del table[iid]
            for key in [k for k in self._link_up if k not in all_keys]:
                del self._link_up[key]

    def forget_links(self) -> None:
        """Forget every link-up time (values and change times stay): after a long gap links may
        have dropped unseen."""
        with self._lock:
            self._link_up.clear()

    def view(self, now: float, settle_s: float) -> FreshnessView:
        """A snapshot of the history at ``now``; later scans do not change it."""
        with self._lock:
            return FreshnessView(dict(self._link_up), dict(self._changed), now, settle_s)


class FreshnessView:
    """A snapshot of the history at one moment with one settle time."""

    def __init__(
        self,
        link_up: dict[LinkKey, float],
        changed: dict[str, float],
        now: float,
        settle_s: float,
    ) -> None:
        self._link_up = link_up
        self._changed = changed
        self.now = now
        self.settle_s = settle_s

    def link_up_since(self, device: Device, node: Node) -> float | None:
        return self._link_up.get(_link_key(device, node))

    def last_change(self, node: Node) -> float | None:
        return self._changed.get(node.instance_id)

    def change_since_link_up(self, device: Device, node: Node) -> float | None:
        """Time of the node's last value change if it is not older than its current link-up;
        None if the link is down or the last change is older (or there is none)."""
        t0 = self.link_up_since(device, node)
        changed = self.last_change(node)
        if t0 is None or changed is None or changed < t0:
            return None
        return changed

    def confirmed(self, device: Device, node: Node) -> bool:
        """True if the node's value changed after its link came up, or the link has been up for
        the settle time."""
        t0 = self.link_up_since(device, node)
        if t0 is None:
            return False
        return self.change_since_link_up(device, node) is not None or self.now - t0 >= self.settle_s
