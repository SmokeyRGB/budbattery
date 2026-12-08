# 0004: A separate connected check is mandatory

Status: Accepted; method Proposed until change 01 proves it (2026-12-08)

## Context
Windows keeps the last battery value after a device disconnects. The device list contains every device Windows knows (previously connected), most of them disconnected. The owner's two headset entries are two different previously connected devices, not two nodes of one headset.

## Decision
- A live value is shown only for connected devices; otherwise "Disconnected · Last seen 3 h ago: 90%".
- Candidate 1: property `{83DA6326-97A6-4088-9453-A1923F573B29} 15` (undocumented, unverified). Candidate 2 (more reliable): WinRT `BluetoothDevice.ConnectionStatus`.
- A connected device whose value does not change for a long time shows "Battery data may be outdated" (HFP may be inactive, A2DP-only).

## Consequences
- Change 01 must show the check separates the connected device from stale ones. If candidate 1 fails, change 02 uses WinRT.
