# 0016: Tracked set and device-list states

Status: Accepted (2026-12-08)

Amended by [0019](0019-device-service.md) (2026-12-09): wording when no last-seen time is known.

Amended by change 04 (2026-12-09): tray tooltips for S5 and for an error before the first scan.

Amended by change 00 (2026-12-09): wording for the no-scan-yet and backend-error looks; which states show the device list.

Amended by change 05 (2026-12-10): popup wording for list rows, the first-scan error and relative times.

Row style and the S6/S7 headline layout partially superseded by [0023](0023-no-bar-for-disconnected-devices.md) (2026-12-10): no battery bar or percent for devices that are not connected; name and status shown separately.

Adds to [0005](0005-single-tracked-device.md); replaces nothing in it.

## Context
0005 says the tracked device persists and is never silently untracked, but not what happens when nothing is tracked, whether a disconnected device can be selected, or how the popup explains these situations. The device list also mixes connected devices with many stale previously connected ones.

## Decision
- An empty tracked set means nothing is tracked. There is no auto-pick of a device. Disconnecting never untracks.
- Disconnected devices can be selected. The card then opens in S6.
- The popup has states S1–S8, each with a self-explanatory message. Wording (English source text; `{x}` marks a placeholder, percent is always rendered as `84%`):

  | State | Situation | Headline | Hint / detail | Tray tooltip |
  |---|---|---|---|---|
  | S1 | Tracked, connected, live level | `{name}` · `{percent}` | "Updated {time} ago" | `{name} — {percent}` |
  | S2 | Tracked, connected, no level reported yet | "No battery level yet" | "Your device is connected but hasn't reported its battery. Some devices only do this while hands-free calling is active." | `{name} — no level yet` |
  | S3 | Nothing tracked | "No device tracked" | "Pick a device from the list to see its battery here." When nothing is connected, add: "Connect a device to see its live level" | "budbattery — no device tracked" |
  | S4 | Tracked, connected, value stale | `{name}` · `{percent}` | "Battery data may be outdated" | `{name} — {percent}` |
  | S5 | No known Bluetooth devices | "No Bluetooth devices found" | "Pair a headset or earbuds in Windows Bluetooth settings, then it will appear here." | "budbattery — no Bluetooth devices found" |
  | S6 | Tracked, disconnected | `{name}` · "Not connected" | "Last seen {time} ago: {percent}" | `{name} — not connected` |
  | S7 | Tracked device not found | "{name} not found" | "Windows no longer lists this device. It stays tracked until you pick another one." | `{name} — not found` |
  | S8 | Bluetooth is off | "Bluetooth is off" | "Turn on Bluetooth in Windows to see your device's battery." | "budbattery — Bluetooth is off" |

  List labels: "Connected", "Not connected", "Track this device", "Last seen {time}: {percent}". Each text says what is wrong and what to do, without jargon such as HFP.
- When the app never saw the device connected, there is no last-seen time: the S6 hint and the list label read "Last seen: {percent}" (no time).
- Added in change 00 (2026-12-09): before the first scan the popup shows "Looking for devices…" (tooltip "budbattery — looking for devices"). When a scan fails after earlier success, the popup shows "Can't read Bluetooth devices right now", keeps the last snapshot and adds "Showing the last reading from {time} ago."; the tooltip reads `{name} — {percent} · can't update`.
- Added in change 04 (approved by the owner on 2026-12-09, change 04): the tray tooltip for S5 is "budbattery — no Bluetooth devices found" (S5 had none before), and when the first poll fails with a backend error, before any scan succeeded, the tooltip reads "budbattery — can't read Bluetooth devices".
- Added in change 05 (2026-12-10), popup wording:
  - A connected row's second line reads "Tracked in tray" for the tracked device and "Connected" otherwise. When no device is connected, the "Connected" subgroup reads "No devices connected".
  - A not-connected device with no known value reads "Not connected" as its row's second line. In S6 without a value the card shows "Not connected" next to the name and no hint.
  - When the very first poll fails, before any scan succeeded, the popup shows only "Can't read Bluetooth devices right now", with no detail line and no list.
  - Relative times use whole units, rounded down: "20 s", "2 min", "3 h", "2 d".
- Localisation: all user-visible strings go through Qt's translation system, not a custom string library. QML uses `qsTr()`, Python and Widgets use `self.tr()` (`QT_TR_NOOP` for strings defined outside a context). Strings are extracted with `pyside6-lupdate` into `.ts` files, compiled with `pyside6-lrelease`, loaded via `QTranslator`; English source text is the fallback. Placeholders use `%1` and plurals use `%n`, never concatenation. Relative times ("20 s", "2 d") go through one formatter. Only English ships now; translations can be added later without code changes.
- Device list is split into "Connected" and "Not connected" subgroups.
  - Disconnected rows use the muted slate tokens and "Last seen 2 d: 60%". ~~A hollow dashed bar instead of a fill.~~ Superseded by [0023](0023-no-bar-for-disconnected-devices.md): no battery bar.
  - The row border stays plain so it is not mistaken for a focus ring.
  - "Not connected" is collapsed when at least one device is connected, and expanded when none is.
  - The device list is shown under every state except S5 (no devices), S8 (Bluetooth off) and "Looking for devices…" (owner, 2026-12-09). A tracked device that Windows no longer lists (S7) is not in the list.

## Consequences
- Change 03 publishes S1–S8 and owns the persisted tracked MAC set in `config.py`.
- Change 00 designs the S1–S8 states, the collapsible subgroups and the disconnected row style. 04 renders S1–S3 and S6–S8 in the tray icon and tooltip; 05 renders S1–S8 in the popup.
- Change 00 may refine the wording; any change is recorded here.
- No user-visible literal string outside `tr`/`qsTr`.
