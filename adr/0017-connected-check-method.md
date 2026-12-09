# 0017: Connected check uses the node property; WinRT is a cross-check

Status: Accepted (2026-12-09). The battery-node rule (last section) was validated in change 02 on 2026-12-09 and is settled in [0018](0018-backend-scan-contract.md).

## Context
Change 01 ran the probe on the owner's Windows 10 machine (build 19045, 7 known devices, 117 nodes). Evidence is in `openspec/changes/archive/2026-12-09-01-backend-spike/findings.md`.

- Property `{83DA6326-97A6-4088-9453-A1923F573B29} 15` was `true` on exactly one node (the classic `BluetoothDevice` node of the connected device) and `false` on all others. It flipped within one 10 s poll at 3 disconnects and 3 reconnects, together with WinRT `BluetoothDevice.ConnectionStatus`. It is `false` everywhere with the radio off.
- Node presence (`CM_Locate_DevNode` without the phantom flag) does not separate connected from stale: it stayed unchanged at every disconnect.
- With the radio off, all Bluetooth nodes are not present and WinRT fails with HRESULT `0x800710DF` for classic devices. Battery values stay readable.
- Windows Settings labels a connected device "Voice, Music connected" and an absent known device "Gekoppelt"; the probe matched that.
- Settings itself shows a stale battery value for a disconnected device, so a value is live only while connected.
- One physical device can appear as several nodes under different parent tokens and names (the owner renamed one). By MAC it is one entry. The nodes can disagree: hands-free 90%, BLE 70% (not connected), others 90% and 60%.
- Not verified: Windows 11, devices whose BLE transport is the connected one, other headsets. BLE-only devices have no verified connected signal and no WinRT fallback (`BluetoothDevice` covers classic devices only); change 02 or the later BLE change must verify that case.

## Decision
- The connected check reads property `{83DA6326-…} 15` through `cfgmgr32`. No extra dependency.
- A device is connected when any of its nodes has that flag `true`.
- WinRT `ConnectionStatus` (`winrt_status.py`) stays an optional cross-check for diagnostics, not a runtime requirement. If the property is ever missing on a machine, WinRT is the fallback (it agreed in every test).
- State S8 (Bluetooth off) is detected when the node list is not empty and all Bluetooth nodes are not present (an empty list means no adapter or no paired devices, not S8); the WinRT error code `0x800710DF` is a second signal. Never match on the localised message text.
- Node `present` is not a connected signal.
- No charging flag was observed (connected vs in-case dump, see 0008).

## Consequences
- ADR 0004 is updated: the method is no longer Proposed, the "two different devices" wording is corrected.
- Change 02 implements the check in the cfgmgr backend and keeps `winrt_status.py` only if the cross-check proves useful.
- ADR 0004 had its factual context (one renamed device, not two) and its method line corrected in place, not rewritten as a new decision: its decision (a separate connected check is mandatory) is unchanged. Its original candidate wording is in git history.
- Windows 11 is a recorded hazard; the property is undocumented and may change.

## Battery value per device (Accepted via 0018)
Microsoft's accessory guidelines say a device that offers both HFP and BLE battery "shall keep the two values synchronized" and do not say which source Windows prefers, so there is no transport preference (no "hands-free first"). A disagreement means one node is stale. In the one connected dump we have, the stale value sat on a BLE node that was `present` but whose connected flag was `false`.

Rule to validate in change 02: use the value of a battery-bearing node that shares a parent token with a node whose connected flag is `true`. If none qualifies, the device is not live and every value is "last known". Open: the tie-break if two qualifying nodes disagree. Change 02 logs every candidate (value, node, flag, parent token) so the rule can be checked on more devices.

Outcome (change 02, 2026-12-09): the rule held on two headsets on the owner's machine. Tie-break: the lower value. A connected device without a qualifying node reports no value. A parent token turned out to identify the local radio's enumeration instance, not one device's link; the rule still holds because it compares tokens only within one MAC. Details in [0018](0018-backend-scan-contract.md).
