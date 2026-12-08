# 0016: Tracked set and device-list states

Status: Accepted (2026-12-08)

Adds to [0005](0005-single-tracked-device.md); replaces nothing in it.

## Context
0005 says the tracked device persists and is never silently untracked, but not what happens when nothing is tracked, whether a disconnected device can be selected, or how the popup explains these situations. The device list also mixes connected devices with many stale previously connected ones.

## Decision
- An empty tracked set means nothing is tracked. There is no auto-pick of a device. Disconnecting never untracks.
- Disconnected devices can be selected. The card then opens in S6.
- The popup has states S1–S7, each with a self-explanatory message. Wording:
  - S1: TBD, to be supplied by the owner.
  - S2: TBD, fixed wording to be supplied by the owner.
  - S3: TBD, fixed wording to be supplied by the owner. When nothing is connected, S3 adds: "Connect a device to see its live level".
  - S4–S7: TBD, to be supplied by the owner. S6 is the card of a selected disconnected device.
- Device list is split into "Connected" and "Not connected" subgroups.
  - Disconnected rows use the muted slate tokens, a hollow dashed bar instead of a fill, and "Last seen 2 d: 60%".
  - The row border stays plain so it is not mistaken for a focus ring.
  - "Not connected" is collapsed when at least one device is connected, and expanded when none is.

## Consequences
- Change 03 publishes S1–S7 and owns the persisted tracked MAC set in `config.py`.
- Change 00 designs the S1–S7 states, the collapsible subgroups and the disconnected row style. 04 renders S1–S3 and S6–S7 in the tray icon and tooltip; 05 renders S1–S7 in the popup.
- The exact S1–S7 wording must be filled in here before change 00 or 05 is proposed.
