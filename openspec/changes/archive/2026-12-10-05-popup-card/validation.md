# Validation: 05-popup-card

Results of the owner's checks on the owner's Windows 10 machine (build 19045), taskbar at the bottom. Dates and times are Berlin time. Device names are synthetic here; the real names stay out of the repo.

## Round 1 (2026-12-10, about 15:00–15:15)

| Task | Check | Result | Owner's observation |
|---|---|---|---|
| 8.1 | Tray icon appears as quickly as before 05 | pass | "Appears as quickly as before" |
| 8.1 | Memory | noted | About 126,000 K in Task Manager. No number was recorded for 04, so there is no comparison. |
| 8.1 / 8.2 / 8.3 | Popup position | **fail** | The first open sat too low, over and below the taskbar; the second open was correct. With "Not connected" expanded, the popup ran below the taskbar and the screen, and the list could not scroll. Expanding, closing and reopening placed the popup too far up. "Should be aligned pinned to the bar." |
| 8.2 | Every state with `tools/fake_tray.py --open` | pass, except position | The log shows the cycle S1, S4, S1, S2, S6, S7, S8, S5, then a backend error and recovery. The only problem reported was the position. |
| 8.3 | Tab order | pass | "Tab order looks correct" |
| 8.3 | Refresh | pass | "Updated 0 s ago" works. |
| 8.3 | "Quit budbattery" size | change requested | "A bit small" |
| 8.4 | Tray menu | pass, with a change request | Read as a pass from the owner's "Tests pass". Items are "a bit too big". |
| 8.5 | Real headset | pass | The tracked earbuds ("Example Buds") show live, and a second pair of buds appears when connected. A not-connected device without a value shows "Not connected" with the dashed bar. |
| 8.5 | USB-dongle headset | not a defect | A headset on its own 2.4 GHz USB dongle ("Example USB Headset") appears in Windows' "Audio" list as a speaker but not in budbattery. It is not a Bluetooth device, so the backend never sees it (out of scope: Bluetooth only, CLAUDE.md). |

### Cause and fix of the position defect

- **Cause.** The popup was positioned once, from its height at the moment of opening. A window grows downward from its top-left corner, and the height changed afterwards:
  - on the first open, before the layout was finished
  - on a reopen, when the collapse reset applied after positioning
  - when "Not connected" was expanded while open

  The capped, scrollable list was correct, but its lower part sat below the screen.
- **Fix.** The controller keeps the anchor from `open()` and recomputes the position on every height change while the popup is visible. The edge facing the taskbar stays pinned.
- **Same request also fixed.** "Quit budbattery" now uses `label-lg`; the menu uses `label-lg` with smaller item padding.

## Round 2 (2026-12-10)

| Check | Result | Owner's observation |
|---|---|---|
| Popup position: first open, expand and collapse while open, reopen | pass | "Popup position fixed" |
| Size of "Quit budbattery" and the menu items | pass | "Sizes look good now" |
| Bar on not-connected devices | change requested | "Remove the dashed bar on not connected devices. It looks weird." Done: devices that are not connected show no bar, in rows and on the S6 card. Recorded in ADR 0016, the spec, `design/README.md`, CLAUDE.md and ROADMAP. |
| Tray icon `10` not centred | out of scope, new change | The digits come from the change 00 painter (ADR 0020), which 05 does not touch. Measured (offscreen, windows platform): two-digit numbers fill the digit box edge to edge at 20, 24 and 32 px; at 16 px `10` sits half a pixel right (gaps 1 px and 0 px). Recorded as ROADMAP item 05b `tray-icon-digit-spacing`. |

Everything else: "looking good so far". Status: the owner's checks (tasks 8.1–8.5) passed, after the round-1 fixes and the bar removal.

## Round 3: after the first code review (2026-12-10)

| Check | Result | Owner's observation |
|---|---|---|
| A. Double click on the tray icon, popup closed | **fail** | "Flash and close". It confirms the second review's finding: the first click opens the popup, and the second mouse-down activates the taskbar, so the popup loses focus and closes. Fix: a focus loss within Windows' double-click time after opening is held back until `DoubleClick` arrives, which keeps the popup open and gives it focus again. Without a double click, the popup closes as before. |
| B. Second start from a terminal, then click elsewhere and Esc | pass | "Opens on second start and closes both times." This confirms the `AllowSetForegroundWindow` fix from the first review. |

## Round 4: after the second code review (2026-12-10)

| Check | Result | Owner's observation |
|---|---|---|
| Double click on the tray icon, popup closed | pass | The popup opens and stays open. |
| Single click opens; a click elsewhere closes (up to about 0.5 s later) | pass | "Delay is fine." |
| Esc, then an immediate tray click | pass | Reopens on the first click. |

## Round 5: after the fifth code review (2026-12-10)

| Check | Result | Owner's observation |
|---|---|---|
| Slow click on the tray icon (hold about 1 s), popup open | pass | The popup closes and stays closed. |
| Right-click the icon, Esc, then left-click at once | pass | Opens on the first left click. |
| Dark-mode hover on Refresh, "Quit budbattery" and the subgroup headers | pass | Hover background visible. |
| Tracked device not connected (S6) | pass | Name, then "Not connected · Last seen …: NN%"; no big percent, no bar; no right-hand percent on not-connected rows. |

Status: all owner checks passed.

Not checked on hardware: auto-hidden taskbar, a taskbar on the left, right or top, and an unknown icon position. These are covered by unit tests only.
