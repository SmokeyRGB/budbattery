# 0018: Backend returns a Scan; battery and name rules per device

Status: Accepted (2026-12-09)

Partially superseded by [0024](0024-battery-freshness-after-connect.md) (2026-12-11): the battery value while connected uses only confirmed values, and "most recently changed" comes before "lower value".

Partially superseded by [0019](0019-device-service.md) (2026-12-09): de-duplicating the conflict warning moves from change 03 to change 04.

Partially supersedes [0002](0002-layered-architecture.md): its return type (`Reading` → `Scan`); the rest of 0002 stands. Settles the Proposed battery section of [0017](0017-connected-check-method.md).

## Context
ADR 0002 says backends return `Reading(mac, name, battery, connected, timestamp)`. Change 02 found two gaps:

- A list of readings cannot express "Bluetooth is off" (state S8, ADR 0016) as distinct from "no devices" (S5).
- ADR 0017's battery-node rule was Proposed. It had an open tie-break and no rule for a connected device without a qualifying node.

The owner validated the rule on the owner's Windows 10 machine on 2026-12-09, with two headsets, a disconnect and the radio off. The evidence is in `openspec/changes/archive/2026-12-09-02-backend-model/validation.md`.

That validation also showed three things:
- Service nodes carry names such as "… Hands-Free AG". The device-level nodes carry the plain device name.
- After a rename, the classic device node carries the name Windows Settings shows, and the BLE device node keeps the old one.
- A parent token identifies the local radio's enumeration instance (one current classic, one current BLE, plus older ones), shared by many devices. It is not one device's link.

## Decision
- `Backend.read()` returns a `Scan(readings, bluetooth_off, timestamp)`: one consistent snapshot per poll. `Reading` keeps its five fields. Each reading's timestamp equals the scan's, in UTC. When nothing can be read at all, `read()` raises `BackendError`; it never returns an empty scan in that case.
- `bluetooth_off` is true when Bluetooth nodes are known and none is present.
  - An unplugged USB Bluetooth adapter looks the same and is reported as "Bluetooth is off". The message ("Turn on Bluetooth …") is close enough.
  - Known limitation: a new adapter with nothing paired yet, where every known node belongs to the old adapter, also reads as off. A second signal (WinRT `0x800710DF`, 0017) would be needed to tell these apart. Not handled now.
- **Connected:** any node of the MAC has property `{83DA6326-…} 15` true (0017).
- **Battery while connected:** only from a node that is connected or shares a parent token with a connected node of the same MAC.
  - Present qualifying nodes come before not-present ones; a not-present node cannot be receiving updates. Within that group the lower value wins, and a disagreement between present qualifying nodes logs a warning. (The present-first step was added after the change 02 code review: a not-present leftover node of the same MAC on the current radio shares the token, and its frozen value must not win.)
  - If none qualifies, `battery` is `None` (S2). A value from another token is never shown as live.
- **Battery while disconnected:** the last value Windows stored, from a present node first, otherwise discovery order. `connected=False` marks it as not live.
  - With the radio off, no node is present, so an older token's value can win (seen in validation: 90% instead of 100%).
  - Accepted for the backend. The device service (change 03) keeps the last value it saw per device across scans, so only a cold start with the radio off shows the older value.
- **Name:** from a device-level node (`BTHENUM\Dev_…` or `BTHLE\Dev_…`), ranked connected, then present, then classic before BLE, then discovery order. If there is none, the battery-supplying node's name, then the first named node, then the MAC.
- Every battery candidate is logged at debug level, so the rule can be checked on more hardware.
- The probe shows the same ranking as the app.

## Consequences
- Change 03 codes against `Backend`, `Scan` and `Reading` and uses `FakeBackend` in tests. It owns the per-device memory of the last value and any de-duplication of the conflict warning. Moved to change 04 by [0019](0019-device-service.md): the filter belongs where logging is configured.
- Right after a connection, Windows Settings can briefly show an older value (seen in validation). "Matches Settings" checks need a second look.
- Not verified:
  - Windows 11
  - a device whose BLE link is the connected one
  - two disagreeing nodes on the connected token (the tie-break has unit tests only)
- A BLE-only device whose only name is Windows' generic one ("Bluetooth LE device", localised) shows that name. Renaming is change 13.
