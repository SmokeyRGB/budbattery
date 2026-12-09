# 0004: A separate connected check is mandatory

Status: Accepted (2026-12-08). Method partially superseded by [0017](0017-connected-check-method.md) (2026-12-09); the corrected device-count context and the staleness wording were edited in place.

## Context
Windows keeps the last battery value after a device disconnects. The device list contains every device Windows knows (previously connected), most of them disconnected. The two headset entries seen in change 01 are one physical device that was renamed (confirmed in change 01): by MAC it is one entry with several nodes, some stale.

## Decision
- A live value is shown only for connected devices; otherwise "Disconnected · Last seen 3 h ago: 90%".
- Method: property `{83DA6326-97A6-4088-9453-A1923F573B29} 15` (undocumented; verified on Windows 10 in change 01), WinRT `BluetoothDevice.ConnectionStatus` as cross-check and fallback. See 0017.
- A connected device whose value does not change for a long time shows "Battery data may be outdated" (change 01 could not confirm that A2DP-only stops updates: the value updated during game audio).

## Consequences
- Change 01 showed the property separates the connected device from stale ones; change 02 uses it (0017).
