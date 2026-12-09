# Findings: 01-backend-spike

**Status: approved by the owner on 2026-12-09.** All runbook steps 5.1 to 5.6 are in. The decisions are in ADR 0017; the battery-node rule there is Proposed until change 02 validates it.

Verified on **Windows 10 build 19045 only**, one machine. Not tested on Windows 11. All MACs below are placeholders (`02:00:00:00:00:NN`); device names are not recorded. Times are the machine's local time (Berlin), 2026-12-08.

## Sample

| | Count |
|---|---|
| Known devices (grouped by MAC) | 7 (6 classic, 1 BLE-only) |
| Nodes listed | 117: 109 grouped into the 7 devices, 8 ungrouped (see below) |
| Devices with a battery value | 2 (Device 1, Device 2); 5 nodes carry the property (3 hands-free, 2 BLE) |
| Connected during the runs | Device 2 only |

## 5.1 Probe against the PowerShell script

The owner's PowerShell script (`Get-PnpDevice -Class System`, key `{104EA319-…} 2`) printed three values: 90%, 100%, 100%.

- The probe shows the same three values on three hands-free nodes: Device 1 has one (100%, not present); Device 2 has two (90% not present, 100% present). **All three PowerShell values are reproduced; none is missing.** Reading through `cfgmgr32` works without admin rights and without a child process.
- Device 2 also has two BLE nodes carrying the property: **70% (present) and 60% (not present)**. (Seen in a live re-read after the BLE grouping fix below; in the 5.1 file those nodes were still ungrouped.)
- Previously connected devices are listed (6 of 7 devices were disconnected), so the "all known devices" model in ADR 0005 holds.

**One MAC, several nodes, conflicting values.** The two hands-free nodes of Device 2 differ in their parent token (`8&PARENT1…` vs `8&PARENT2…`) and in friendly name, and carry 90% (not present) and 100% (present) in the 5.1 snapshot. **Confirmed by the owner: it is one physical device that the owner renamed once; that is why Windows lists two entries under two names.** ADR 0004 and CLAUDE.md say the two entries are "two different previously connected devices"; that is wrong and is corrected in task 6.3. A rename leaves a stale second node set behind, so this will happen to any user who renames or re-pairs a device.

- My first probe version showed the value of the first node in discovery order, which was the stale 90%. Now a present node is preferred and the other values are listed as `battery also on:`.
- **Ground truth for the battery value (the owner's Settings screenshots, 2026-12-08, evening):** Settings showed **90%** for this device, both while connected ("Voice, Music connected") and while not connected ("Gekoppelt"). The owner does not know which value was true at the time of 5.1.
- **A live re-read after the screenshots:** the present hands-free node says 90% (matches Settings), the present BLE node says 70% (does not), the not-present nodes say 90% and 60%. So "prefer a present node" is not enough: two present nodes disagree.
- **Research on "prefer hands-free" (2026-12-09):** Microsoft's [battery profiles and services](https://learn.microsoft.com/en-us/windows-hardware/design/accessory-guidelines/bluetooth-accessory-guidelines/bluetooth-accessory-guidelines-battery-profiles-services) page says classic headsets report battery through HFP HF Indicators (at least 11 steps) and BLE devices through the Battery Service, and that a device offering both "shall keep the two values correctly synchronized". The docs do **not** say which source Windows or Settings prefers, and they do not name the property key. Third-party articles say Settings reads only the BLE Battery Service, which contradicts our data (this device showed 90% from the hands-free node), so I do not rely on them. **Conclusion: a fixed "hands-free first" rule has no documented basis. A disagreement means one node is stale.**
- **What the dump says about which node is stale** (connected dump at 22:00): the connected flag `{83DA6326-…} 15` was `true` only on the classic `BluetoothDevice` node. That node and the 90% hands-free node share one parent token (`8&PARENT2`); the other hands-free node (90%) has `8&PARENT1`; the two BLE nodes (70% and 60%) have two further tokens, and their own flag was `false`. So the BLE transport was not connected, and its 70% is a leftover from an earlier BLE session while its node still counts as `present`. Hypothesis for change 02, one device only: **trust a value only from a node on a transport whose connected flag is true; "present" is not enough.**
- Not verified: a device whose BLE transport is the connected one (no such run exists), and whether the parent-token link holds on other devices or on Windows 11. Change 02 must log every candidate value with its node, flag and parent token so this can be checked on more hardware.
- **Settings itself shows stale values:** the disconnected Device 1 shows 100% in Settings, as the probe reads, while WinRT says `disconnected`. This confirms the CLAUDE.md rule that a battery value is only live while connected.

## Connected-state signals (D10)

Ground truth is Windows Settings → Bluetooth & devices. Settings labels a connected device "Voice, Music connected" and a known but absent device "Gekoppelt" (the owner). The owner has no per-event Settings notes; on 2026-12-09 they confirmed that the watch log matches the Settings screenshots, so the verdicts below rest on the two signals agreeing with each other and with those screenshots.

| Signal | 5.1 snapshot (1 connected, 6 not) | 5.3: 3 disconnects, 3 reconnects | 5.4: radio off | Verdict so far |
|---|---|---|---|---|
| cfgmgr `{83DA6326-…} 15` | `true` on exactly 1 node (a node of Device 2), `false` on all others | flipped at every transition, same poll as WinRT | `false` everywhere | **Pass (Windows 10, one device)** |
| WinRT `ConnectionStatus` | `connected` for Device 2, `disconnected` for 5 others, `n/a (BLE)` for Device 7 | flipped at every transition, same poll as cfgmgr | HRESULT `0x800710DF` for all 6 classic devices | **Pass (Windows 10, one device)** |
| Node `present` | `yes` on 7, 12, 12, 4, 3, 2, 1 nodes of the devices, connected or not | never changed in 5.3, also when the buds were in the case | `no` on every node | **Fail as a connected signal** |

5.3 detail (one device, Device 2; both signals changed on the same lines):

| Event | Time | cfgmgr 15 | WinRT |
|---|---|---|---|
| Disconnect 1 | 20:19:57 | true → false | connected → disconnected |
| Reconnect 1 | 20:20:18 | false → true | disconnected → connected |
| Disconnect 2 | 20:20:48 | true → false | connected → disconnected |
| Reconnect 2 | 20:20:59 | false → true | disconnected → connected |
| Disconnect 3 | 20:21:19 | true → false | connected → disconnected |
| Reconnect 3 | 20:21:30 | false → true | disconnected → connected |

- Poll interval was 10 s, so the two signals cannot be told apart in timing; both were within one interval of each transition. Battery did not change during the 5.3 session (no `battery` change lines).
- The property was read from one node: the `BluetoothDevice` node of Device 2 (`BTHENUM\Dev_…\8&PARENT2&0&BluetoothDevice_…`). Other nodes of the same MAC stayed `false`.
- Per D10 the property is the preferred method if it passes, because it needs no extra dependency. Confirmed against the Settings screenshots (no per-event notes), Windows 10 only.

## 5.4 Bluetooth radio off

- Every node reads `present: no`, cfgmgr 15 is `false` on all of them, and WinRT returns an error for all 6 classic devices (HRESULT `0x800710DF`; the message text is localised, here German, so detection must use the code). The BLE-only device reports `n/a`.
- **Battery values are still readable** (100%, 90%, stale) with the radio off. A radio-off state therefore cannot be inferred from missing values.
- Usable for S8 (Bluetooth off): all Bluetooth nodes not present, or the WinRT error code. `present` does flip here although it does not flip on a disconnect, so it separates "radio off" from "device away".
- Mojibake in the pasted error text (`Ger├ñt`) comes from PowerShell decoding the probe's UTF-8 output with the console code page, not from the probe.

## 5.5 A2DP-only run

**First run (`5.5_a2dp.txt`): inconclusive.** Byte-identical to the 5.1 snapshot, no change lines; nothing shows whether the watch ran or nothing changed.

**Second run (`5.5_a2dp_v2.txt`, venv python, `--watch 10`, UTF-8):** one change line, the last line of the file:

`22:23:35  Device 2  battery: 90% -> 80%`

- So the value **does update** on tthe owner's machine: 90% to 80% in one step (10% steps as expected).
- **The owner's account:** started at 22:00, played game audio the whole time. The change came **23.5 minutes after the start**, which is less than the 30 minutes in the runbook but shows the value does update. No call was reported before the change.
- **Caveat:** a game can open the headset microphone, which switches Windows to the hands-free profile. Whether that happened is not recorded, so "A2DP-only updates the value" is **likely but not proven**; the log has no profile information.
- The file also holds a full `--dump` of the start state (7094 lines), not needed for 5.5.
- Consequence for CLAUDE.md's pitfall ("A2DP-only does not update the value"): not confirmed on tthe owner's machine; the earbuds updated during game audio. Keep the "Battery data may be outdated" state for stale values, but do not claim A2DP-only is the cause. Decided in ADR 0017 / task 6.4.

## 5.6 Charging flag

Compared the full property dump with the buds connected (start of `5.5_a2dp_v2.txt`, 22:00) against a dump with the buds in the case (`5.6_in_case.txt`, about 23:44). Both cover the same 117 nodes. Per node and property key, **only these differ**:

| Node | Key | Connected -> in case | Reading |
|---|---|---|---|
| Device 2 `BluetoothDevice` node | `{83DA6326-…} 15` | `true` -> `false` | the connected flag, as in 5.3 |
| Device 2 hands-free node | `{104EA319-…} 2` | 90 -> 80 | the battery update seen in 5.5, not a charging effect |
| Device 2 `BluetoothDevice` node | `{4340A6C5-…} 2` | 25190410 -> 58744842 | equals `0x0180600A` -> `0x0380600A`, the node status bits already printed as `present: … status=`; not a charging flag |
| Device 2 `BluetoothDevice` node | `{2BD67D8B-…} 5` and `11` | absent -> a timestamp (the in-case dump time, UTC) | appears only while not connected; meaning not documented here; a candidate for "last seen", unverified |
| two audio endpoint nodes | `{4340A6C5-…} 7` and `9` | endpoint id -> absent | the audio endpoints go away with the connection |

- **No charging flag observed.** Caveat as in ADR 0008: the buds disconnect in the case, so this dump cannot show what a connected, charging device would report. "Not observed" is not "does not exist", but it matches the decision that charging is not tracked.
- The timestamp keys `{2BD67D8B-…} 5` and `11` would give a "Last seen" time from Windows itself instead of our own history. Unverified: it needs a second disconnect to see whether it updates, and Windows 11 may differ. Input for change 02/03, not a decision.

## ID shapes seen (anonymised)

Used as fixtures in `tests/backend/test_cfgmgr_parsing.py`.

| Kind | Shape |
|---|---|
| BR/EDR hands-free / service, per parent | `BTHENUM\{0000111e-…}_VID&0001XXXX_PID&000a\8&PARENT1&0&<MAC>_C00000000`, same with `_LOCALMFG&0002` instead of VID/PID |
| BR/EDR device node | `BTHENUM\Dev_<MAC>\8&PARENT2&0&BluetoothDevice_<MAC>` |
| BLE GATT service | `BTHLEDevice\{0000180f-…}_<MAC>\9&PARENT3&0&0050` (the MAC ends at a backslash) |
| BLE with VID/PID/REV | `BTHLEDevice\{…}_Dev_VID&…_PID&…_REV&…_<MAC>\9&…&000a` |
| Hands-free audio endpoint | `BTHHFENUM\BthHFPAudio\9&…&97` (no MAC) |

- My first MAC extractor missed the BLE shapes because the MAC ends at a backslash, not an underscore. Fixed; those nodes are now grouped.
- The 8 `BthHFPAudio` endpoints contain no MAC and stay in "ungrouped" on purpose. None carries a battery value.
- BLE nodes of Device 2 include GATT Battery Service nodes (`0000180f`). This is input for the later `ble-backend` change, not for the MVP.

## What this means for the next changes (decided in ADR 0017 unless marked open)

1. **Change 02, connected check:** property 15 and WinRT both track the connection in 5.3; property 15 would avoid the WinRT dependency. Confirmed against the Settings screenshots (ADR 0017).
2. **Change 02, battery choice:** no fixed transport preference (research above). Candidate rule: use the value of a battery-bearing node that shares the parent token of a node whose connected flag is true; if none qualifies, the device is not live and all values are "last known". Open: tie-break when two qualifying nodes disagree (Microsoft's Battery Service rules call the value decrease-only, which would favour the lower one; untested). Change 02 logs all candidates.
3. **Change 03, state S8:** all nodes not present, or WinRT code `0x800710DF`.
4. **ADR 0004 / CLAUDE.md wording** about "two different devices" corrected in ADR 0004, ADR 0017 and CLAUDE.md: one device, renamed, two entries.

## Open items

- Ctrl+C: closed. The venv python exits 0 on Ctrl+C (the owner, 2026-12-08); the `-1` seen earlier comes from `uv run` or the shell wrapper, not the probe (task 4.3).

- 5.3 closed by the owner on 2026-12-09: the watch log matches the Settings screenshots; no per-event notes exist, so the six-event table is checked against the two signals and the screenshots only, not against a Settings note per event.
- 5.5 done: value updated 23.5 min into game audio; whether the game used the hands-free profile is unknown. 5.6 done: see its section.
- Which battery node to trust when two nodes disagree: candidate rule above, to be validated in change 02 on more devices.
