# Validation: 02-backend-model

**Decision (task 6.6), the owner, 2026-12-09: the battery-node rule is validated.** Checks 6.1 to 6.5 pass. The device-name defect found in 6.1 was fixed in task 3.5. The radio-off last-known finding (6.4) is accepted for 02: option (a), change 03 keeps the last value it saw per device across scans. ADR 0017's battery section becomes Accepted; ADR 0018 records the contract.

Owner's machine, Windows 10 build 19045, 2026-12-09. Times are Berlin time. MACs are placeholders (`02:00:00:00:00:NN`, from probe `--redact`). Parent tokens are anonymised: `T-classic` is the current classic token, `T-classic-old` an older classic token, `T-ble` / `T-ble-old` the BLE ones. Device names are recorded only where the owner confirmed them for this purpose.

## 6.1 Real backend scan

- `CfgmgrBackend().read()` returned without an exception in **0.095 s**. Bluetooth read as on; 6 readings; nothing connected at that moment.
- Change 01 counted 7 devices; this scan finds 6. The cause is unknown; perhaps a device was removed in Windows since then. Not investigated.
- **Defect found: device names.**
  - The first name rule (battery-supplying node first) returned service-node names: "… Hands-Free AG", "… AVRCP-Transport", "CDP Proximal Transport-Dienst".
  - Every device has a device-level node (`BTHENUM\Dev_…` or `BTHLE\Dev_…`) with the plain name.
  - For the renamed device, the classic device node carries the name Windows Settings shows (owner, 2026-12-09); the BLE device node keeps the old name.
  - Fixed in task 3.5 (spec "Device name", design D3). A rerun returned the plain names for all six devices, including the Settings name for the renamed one. A BLE-only device without its own name reads as Windows' generic "Energiearmes Bluetooth-Gerät"; that is the name Windows itself has.
- **Observation: what a parent token is.**
  - The same classic token appears on present nodes of five different devices. A parent token seems to identify the local radio's enumeration instance (one current classic, one current BLE, plus older ones), not one device's link.
  - The battery rule still holds, because it compares tokens only among nodes of one MAC: a node on the connected device node's token is on the live classic link of that device.
  - ADR 0017 calls the token a "transport"; ADR 0018 should use this more precise wording.

## 6.2 Connected headset vs Windows Settings

Device 2 (the owner's earbuds, the renamed device from change 01) had just been taken out of the case. Settings showed **100%**.

| Node | Token | Connected flag | Present | Battery | Rank |
|---|---|---|---|---|---|
| `BTHENUM\Dev_…\…&BluetoothDevice_…` | T-classic | **true** | yes | none | – |
| hands-free `{0000111e-…}_LOCALMFG&0002` | T-classic | false | yes | **100%** | 0 (shares token) |
| `BTHLE\Dev_…` | T-ble | false | yes | 70% | 1 |
| hands-free `{0000111e-…}_LOCALMFG&0002` | T-classic-old | false | no | 90% | 2 |
| `BTHLE\Dev_…` | T-ble-old | false | no | 60% | 2 |

- Probe headline: `battery: 100%` from the T-classic hands-free node; the 70%, 90% and 60% values are listed as `battery also on:`.
- The backend scan a moment earlier read this device as connected, battery 100, live.
- **Result: pass.** The chosen value equals Settings. The present BLE node with a stale 70% is correctly not used, which a "prefer present" rule would have got wrong.
- Only one rank-0 battery node exists, so the tie-break was not exercised.

## 6.3 Second device

Device 1 (the second headset with a battery value), connected while Device 2 was back in its case.

| Node | Token | Connected flag | Present | Battery |
|---|---|---|---|---|
| `BTHENUM\Dev_…\…&BluetoothDevice_…` | T-classic | **true** | yes | none |
| hands-free `{0000111e-…}_VID&…` | T-classic | false | yes | **90%** (rank 0, chosen) |
| hands-free `{0000111e-…}_VID&…` | T-classic-old | false | no | 100% (rank 2) |

- In the 6.1 scan, about an hour earlier and disconnected, the T-classic hands-free node had **no** battery value; only the old node had 100%. The 90% was written on this connection.
- The first look at Settings right after connecting showed 100%. After the owner reopened the page about a minute later it showed **90%**, and the backend still read 90%, connected, live.
- **Result: pass.** The rule picked the freshly reported value, not the older stored 100%.
- Caveat for the UI (change 03/05): right after a connection, Windows Settings can show an older value for a short time. "Matches Settings" needs a second look.

## 6.4 Disconnect and Bluetooth off

- **Disconnect (Device 2, buds back in the case during 6.3): pass.** It read as not connected, battery 100 as last-known (from the T-classic hands-free node, rank 1 present), never live.
- **Bluetooth off: pass.** `bluetooth_off` is `True` with 6 readings; every device reads not connected with its stored value kept. The scan took 0.094 s.
- **Finding: last-known value with the radio off.**
  - Device 2's last-known value changed from 100% (radio on) to **90%** (radio off).
  - With the radio on, the T-classic hands-free node (100%) is present and ranks first. With the radio off, no node is present, so the ranking falls back to discovery order, and the T-classic-old node (90%, from an older session) comes first.
  - This conforms to the spec ("otherwise the first node in discovery order"), but the result is the older value.
  - Device 1 was unaffected: its 90% sits on the first-listed node.
  - Effect: only a cold start while the radio is off. A running app has already seen the better value in an earlier scan.
  - Options for 6.6:
    - (a) Accept it for 02 and have change 03 keep the last value it saw per device across scans, so a radio-off scan does not replace it.
    - (b) Change the backend fallback now, for example by preferring nodes on the token of the device's classic device node that was present most recently. That needs state or the unverified `{2BD67D8B-…}` timestamp, so it is not possible without new evidence.

## 6.5 Charge and reconnect

- Device 2 was charged in its case between 6.1 and 6.2. In 6.1, with the buds in the case, its T-classic hands-free node read 60%. Right after the owner took them out (6.2) the same node read **100%**, matching Settings.
- Only one rank-0 battery node existed, so the lower-value tie-break could not pin a stale value.
- **Result: pass (owner, 2026-12-09)**, without the "watch until the value settles" run the task describes. The tie-break is still untested on real hardware with two disagreeing rank-0 nodes; every such case logs a warning.
