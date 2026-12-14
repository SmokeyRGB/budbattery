"""Diagnostic CLI: what does Windows know about Bluetooth devices? (spike, change 01)

    uv run python -m budbattery.backend.probe [--redact] [--dump] [--watch N]

Prints every known Bluetooth device grouped by MAC with the battery value and every
connected-state signal side by side. It deliberately gives no verdict: which signal is
trustworthy is decided from runs on real hardware (see the change's findings).
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime

from budbattery.backend import cfgmgr, winrt_status
from budbattery.backend.cfgmgr import Device, Node, PropKey, PropValue

# --- Collecting ---------------------------------------------------------------------------


@dataclass
class Snapshot:
    devices: list[Device]
    ungrouped: list[Node]
    winrt: dict[str, str] = field(default_factory=dict)  # MAC -> status text

    @property
    def nodes(self) -> list[Node]:
        return [n for d in self.devices for n in d.nodes] + self.ungrouped


def _winrt_for(device: Device) -> str:
    if all(n.instance_id.upper().startswith("BTHLE") for n in device.nodes):
        return "n/a (BLE)"
    return winrt_status.connection_status(device.mac)


def collect(nodes: list[Node] | None = None, with_winrt: bool = True) -> Snapshot:
    """Read all nodes (or use the given ones), group them and query WinRT per MAC."""
    devices, ungrouped = cfgmgr.group_nodes(cfgmgr.read_nodes() if nodes is None else nodes)
    snap = Snapshot(devices, ungrouped)
    if with_winrt:
        for d in devices:
            snap.winrt[d.mac] = _winrt_for(d)
    return snap


# --- Rendering ----------------------------------------------------------------------------

_BUS_DESC_KEY: PropKey = ("{540B947E-8B40-45BC-A8A2-6A0B894CBDA2}", 4)  # BusReportedDeviceDesc
_CONNECTED_LABEL = "cfgmgr {} {}".format(*cfgmgr.CONNECTED_KEY)


def _fmt_key(key: PropKey) -> str:
    return f"{key[0]} {key[1]}"


def _render_node(node: Node, indent: str) -> list[str]:
    lines = [f"{indent}{node.instance_id}"]
    lines.append(f"{indent}  {_CONNECTED_LABEL}: {cfgmgr.format_value(node.connected_value)}")
    if node.battery_value is not None:
        shown = (
            f"{node.battery}%"
            if node.battery is not None
            else cfgmgr.format_value(node.battery_value)
        )
        lines.append(f"{indent}  battery: {shown}")
    for error in node.errors:
        lines.append(f"{indent}  unavailable: {error}")
    if node.present:
        extra = ""
        if node.status is not None:
            extra = f" (status=0x{node.status:08X} problem={node.problem})"
        lines.append(f"{indent}  present: yes{extra}")
    else:
        lines.append(f"{indent}  present: no")
    return lines


def render(snap: Snapshot) -> str:
    """The default report. Field order per device: battery, nodes (cfgmgr, present), winrt."""
    out: list[str] = []
    for d in snap.devices:
        out.append(f"{d.name or '(unnamed)'}  [{d.mac}]")
        node = d.battery_node
        if node is None:
            out.append("  battery: none")
        else:
            out.append(f"  battery: {d.battery}% (node: {node.instance_id})")
            others = d.battery_nodes[1:]
            for other in others:
                state = "present" if other.present else "not present"
                out.append(
                    f"  battery also on: {other.battery}% ({state}, node: {other.instance_id})"
                )
            if not d.battery_confirmed and any(o.battery != d.battery for o in others):
                out.append("  battery note: no node on a connected transport; nodes disagree")
        if d.connected:
            out.append(
                f"  note: the app shows a connected value only once it is confirmed "
                f"(changed after connect, or {cfgmgr.SETTLE_S:.0f} s; ADR 0024); "
                f"it may pick another node than this probe"
            )
        out.append("  nodes:")
        for n in d.nodes:
            out.extend(_render_node(n, "    "))
        out.append(f"  winrt: {snap.winrt.get(d.mac, 'unavailable (not queried)')}")
        out.append("")
    if snap.ungrouped:
        out.append("ungrouped (no MAC recognised in the instance ID):")
        for n in snap.ungrouped:
            out.extend(_render_node(n, "  "))
        out.append("")
    if not snap.devices and not snap.ungrouped:
        out.append("No Bluetooth device nodes found.")
    return "\n".join(out).rstrip("\n") + "\n"


DumpData = dict[str, list[tuple[PropKey, PropValue | None]] | str]


def collect_dump(snap: Snapshot) -> DumpData:
    """All properties of every node; a node that cannot be read yields an error string."""
    dump: DumpData = {}
    for n in snap.nodes:
        try:
            dump[n.instance_id] = cfgmgr.dump_node_properties(n.instance_id)
        except OSError as exc:
            dump[n.instance_id] = f"error: {exc}"
    return dump


def render_dump(dump: DumpData) -> str:
    out = ["", "=== property dump ==="]
    for iid, props in dump.items():
        out.append(iid)
        if isinstance(props, str):
            out.append(f"  {props}")
            continue
        for key, value in props:
            out.append(f"  {_fmt_key(key)}: {cfgmgr.format_value(value)}")
    return "\n".join(out) + "\n"


# --- Redaction ----------------------------------------------------------------------------

_SEPARATED_MAC = re.compile(
    r"(?<![0-9A-Fa-f])[0-9A-Fa-f]{2}([:-])(?:[0-9A-Fa-f]{2}\1){4}[0-9A-Fa-f]{2}(?![0-9A-Fa-f])"
)


def _hex12(mac: str) -> str:
    return mac.replace(":", "").replace("-", "").upper()


_PLACEHOLDER_PREFIX = "02000000"
_HEX_BLOB = re.compile(r"(hex=)([0-9A-Fa-f]+)")


def _placeholder_hex(n: int) -> str:
    return f"02000000{n >> 8 & 0xFF:02X}{n & 0xFF:02X}"


_MIN_NAME_LEN = 3
_GENERIC_NAMES = frozenset(
    {"bluetooth", "audio", "battery", "device", "headset", "headphones", "hands-free", "handsfree"}
)
_DECIMAL = re.compile(r"(?<!\d)\d{9,20}(?!\d)")


class Redactor:
    """Replaces MACs and device names with synthetic placeholders, consistently over a run.

    A MAC keeps its notation (``AABBCCDDEEFF``, ``AA:BB:...``, ``AA-BB-...``), so redacted
    instance IDs keep their real shape. MACs of listed devices, MACs in known instance-ID
    shapes and any separated MAC (``AA:BB:...``) in the text are replaced. A separated MAC
    that belongs to no listed device (typically the local adapter) is also replaced and
    noted in ``warnings`` (masked, never the real value). MAC bytes inside raw ``hex=`` dumps
    are replaced too, in both byte orders. A bare 12-digit hex string anywhere else outside
    the known instance-ID shapes cannot be told from other hex and is not replaced.
    """

    def __init__(self) -> None:
        self._macs: dict[str, int] = {}  # hex12 -> placeholder index (0 = known, unnumbered)
        self._numbers: dict[str, int] = {}
        self._names: dict[str, int] = {}
        self._known_names: list[str] = []
        self._unrecognised: list[str] = []
        self.warnings: list[str] = []

    def learn(self, snap: Snapshot) -> None:
        for d in snap.devices:
            self._macs.setdefault(_hex12(d.mac), 0)
        self.learn_names(n.name for n in snap.nodes if n.name)
        self.learn_names(d.name for d in snap.devices if d.name)

    def learn_dump(self, dump: DumpData) -> None:
        """Learn every name-like string of a property dump, not only the one shown per node."""
        keys = {*cfgmgr.NAME_KEYS, _BUS_DESC_KEY}
        for props in dump.values():
            if isinstance(props, str):
                continue
            self.learn_names(v for k, v in props if k in keys and isinstance(v, str))

    def learn_macs(self, macs: Iterable[str]) -> None:
        for mac in macs:
            self._macs.setdefault(_hex12(mac), 0)

    def learn_names(self, names: Iterable[str]) -> None:
        for name in names:
            if len(name or "") < _MIN_NAME_LEN or name.lower() in _GENERIC_NAMES:
                continue  # too short or too generic to hide without mangling other text
            if name.lower() not in {k.lower() for k in self._known_names}:
                self._known_names.append(name)

    def _mac_number(self, hex12: str) -> int:
        if hex12 not in self._numbers:
            self._numbers[hex12] = len(self._numbers) + 1
        return self._numbers[hex12]

    def redact(self, text: str) -> str:
        self.learn_macs(cfgmgr.find_macs(text))
        for m in _SEPARATED_MAC.finditer(text):
            h = _hex12(m.group(0))
            if h not in self._macs and not h.startswith(_PLACEHOLDER_PREFIX):
                self._macs[h] = 0
                self._unrecognised.append(h)
        if self._known_names:
            names = sorted(self._known_names, key=len, reverse=True)
            pattern = re.compile(
                r"(?<!\w)(?:" + "|".join(re.escape(n) for n in names) + r")(?!\w)", re.IGNORECASE
            )

            def name_sub(m: re.Match[str]) -> str:
                idx = self._names.setdefault(m.group(0).lower(), len(self._names) + 1)
                return f"Device {idx}"

            text = pattern.sub(name_sub, text)
        if self._macs:
            text = _HEX_BLOB.sub(self._blob_sub, text)
            alternatives = []
            for h in self._macs:
                alternatives.append(r"[:-]?".join(h[i : i + 2] for i in range(0, 12, 2)))
            pattern = re.compile(
                r"(?<![0-9A-Fa-f])(?:" + "|".join(alternatives) + r")(?![0-9A-Fa-f])",
                re.IGNORECASE,
            )

            def mac_sub(m: re.Match[str]) -> str:
                token = m.group(0)
                sep = ":" if ":" in token else "-" if "-" in token else ""
                new = _placeholder_hex(self._mac_number(_hex12(token)))
                return sep.join(new[i : i + 2] for i in range(0, 12, 2))

            text = pattern.sub(mac_sub, text)
            text = _DECIMAL.sub(self._decimal_sub, text)
        self._note_unrecognised()
        return text

    def _decimal_sub(self, m: re.Match[str]) -> str:
        """Replace a MAC stored as a decimal integer (UINT64/UINT32 property), either byte order."""
        value = int(m.group(0))
        for h in self._macs:
            new = _placeholder_hex(self._mac_number(h))
            if value == int(h, 16):
                return str(int(new, 16))
            if value == int.from_bytes(bytes.fromhex(h), "little"):
                return str(int.from_bytes(bytes.fromhex(new), "little"))
        return m.group(0)

    def _blob_sub(self, m: re.Match[str]) -> str:
        """Replace MAC bytes (forward and reversed) at byte offsets inside a raw hex dump."""
        blob = m.group(2)
        lower = blob == blob.lower()
        table: dict[str, str] = {}
        for h in self._macs:
            new = _placeholder_hex(self._mac_number(h))
            table[h] = new
            table["".join(reversed([h[i : i + 2] for i in range(0, 12, 2)]))] = "".join(
                reversed([new[i : i + 2] for i in range(0, 12, 2)])
            )
        upper = blob.upper()
        out: list[str] = []
        i = 0
        while i + 12 <= len(blob):
            repl = table.get(upper[i : i + 12])
            if repl is not None:
                out.append(repl.lower() if lower else repl)
                i += 12
            else:
                out.append(blob[i : i + 2])
                i += 2
        out.append(blob[i:])
        return m.group(1) + "".join(out)

    def _note_unrecognised(self) -> None:
        for h in self._unrecognised:
            placeholder = _placeholder_hex(self._mac_number(h))
            msg = (
                "warning: replaced a MAC-like token that belongs to no listed device "
                f"(now {':'.join(placeholder[i : i + 2] for i in range(0, 12, 2))}); "
                "probably the local Bluetooth adapter"
            )
            if msg not in self.warnings:
                self.warnings.append(msg)
        self._unrecognised.clear()


# --- Watch --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Change:
    mac: str
    field: str
    old: str
    new: str


def snapshot_fields(snap: Snapshot) -> dict[tuple[str, str], str]:
    """Flatten a snapshot to (MAC, field) -> text, for diffing."""
    fields: dict[tuple[str, str], str] = {}
    for d in snap.devices:
        fields[(d.mac, "battery")] = "none" if d.battery is None else f"{d.battery}%"
        fields[(d.mac, "winrt")] = snap.winrt.get(d.mac, "unavailable (not queried)")
        for n in d.nodes:
            fields[(d.mac, f"{n.instance_id} {_CONNECTED_LABEL}")] = cfgmgr.format_value(
                n.connected_value
            )
            fields[(d.mac, f"{n.instance_id} present")] = "yes" if n.present else "no"
    for n in snap.ungrouped:
        fields[("ungrouped", f"{n.instance_id} {_CONNECTED_LABEL}")] = cfgmgr.format_value(
            n.connected_value
        )
        fields[("ungrouped", f"{n.instance_id} present")] = "yes" if n.present else "no"
    return fields


def diff_snapshots(old: Snapshot, new: Snapshot) -> list[Change]:
    a, b = snapshot_fields(old), snapshot_fields(new)
    changes = []
    for key in list(a) + [k for k in b if k not in a]:
        before, after = a.get(key, "(absent)"), b.get(key, "(absent)")
        if before != after:
            changes.append(Change(key[0], key[1], before, after))
    return changes


def format_change(change: Change, now: datetime) -> str:
    return f"{now:%H:%M:%S} {change.mac} {change.field}: {change.old} -> {change.new}"


# --- CLI ----------------------------------------------------------------------------------


def _positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m budbattery.backend.probe",
        description="List known Bluetooth devices with battery and connected-state signals.",
    )
    p.add_argument("--redact", action="store_true", help="replace MACs and names with placeholders")
    p.add_argument("--dump", action="store_true", help="also print every property of every node")
    p.add_argument(
        "--watch", metavar="N", type=_positive_int, help="re-read every N seconds, print changes"
    )
    return p


def run(
    args: argparse.Namespace,
    out: Callable[[str], None],
    err: Callable[[str], None],
    sleep: Callable[[float], None] = time.sleep,
    now: Callable[[], datetime] = datetime.now,
    collector: Callable[[], Snapshot] = collect,
) -> int:
    redactor = Redactor() if args.redact else None

    def emit(text: str) -> None:
        if redactor is not None:
            text = redactor.redact(text)
            for warning in redactor.warnings:
                err(warning)
            redactor.warnings.clear()
        out(text)

    if redactor is not None and args.dump:
        err("note: --redact is best effort; read the output before sharing it")
    snap = collector()
    if redactor is not None:
        redactor.learn(snap)
    text = render(snap)
    if args.dump:
        dump = collect_dump(snap)
        if redactor is not None:
            redactor.learn_dump(dump)
        text += render_dump(dump)
    emit(text)

    if args.watch:
        try:
            while True:
                sleep(args.watch)
                try:
                    new = collector()
                except Exception as exc:  # noqa: BLE001 - one bad poll must not end a long run
                    err(f"poll failed ({type(exc).__name__}: {exc}); will retry")
                    continue
                if redactor is not None:
                    redactor.learn(new)
                for change in diff_snapshots(snap, new):
                    emit(format_change(change, now()) + "\n")
                snap = new
        except KeyboardInterrupt:
            pass
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = _build_parser().parse_args(argv)
    return run(
        args, out=lambda s: print(s, end="", flush=True), err=lambda s: print(s, file=sys.stderr)
    )


if __name__ == "__main__":
    raise SystemExit(main())
