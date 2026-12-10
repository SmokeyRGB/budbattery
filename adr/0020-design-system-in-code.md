# 0020: Design system in code: tokens, two font families, tray painter in change 00

Status: Accepted (2026-12-09). The owner approved the tray icon (task 5.4), the Windows 10 popup spike (6.2) and the MVP screens (7.7); results in [validation.md](../openspec/changes/archive/2026-12-09-00-design-system-adoption/validation.md).

Adds to [0010](0010-qml-ui-toolkit.md), [0011](0011-runtime-painted-tray-icon.md) and [0013](0013-asset-licensing-and-tones.md). Replaces nothing in them, except that the font list of 0013 shrinks to two families.

## Context
Changes 04 (tray) and 05 (popup) need one source for colours, type, spacing, radii and motion, proven fonts, and a tray icon design checked at real tray sizes. The design document `design/budbattery_design_system.md` holds the values as YAML, but UI code cannot read a Markdown file at runtime. The owner decided on 2026-12-09:
- two font families instead of three
- the tray icon painter is written in change 00, not in 04
- change 00 is split: the MVP part stays in 00, the reminder-only designs move to a new item 00b

## Decision
- **Tokens in code.** Colours (light and dark), typography, spacing, radii, motion, focus ring and taskbar sample colours live in `src/budbattery/ui/tokens.py`, which is Qt-free. A drift test compares them in both directions with the YAML blocks of the design document and names each mismatch by its dotted path (design D2). `theme.py` exposes them to QML as a singleton.
- **Two font families.** Plus Jakarta Sans (hero and headings) and Instrument Sans (UI text, timestamps and technical metadata), static TTFs in `assets/fonts/`. Source Code Pro is dropped; `mono-sm` becomes Instrument Sans 12/16, weight 500, with tabular numerals. The fallback to three families happens only if `tnum` does not work in Qt, and is recorded here then (design D4). Tray icon digits use Segoe UI, a Windows system font, not a bundled one (see Tray icon design).
- **Tray icon painter in change 00.** `ui/tray_icon.py` is shipped code, written and unit-tested in 00; change 04 only wires it into `QSystemTrayIcon`, so the approved renders are the code that ships.
- **Split of change 00.** 00 covers the MVP; `00b-reminder-ui-design` takes the rule editor, segmented control and tone upload states and the "Remind again at N%" picker.

## Tray icon design
Approved by the owner on 2026-12-09 after render sheets on the windows platform and a check in the real tray (change 00, `validation.md`). A first candidate set (filled status tiles, bare digits, outline-only glyphs) was rejected as inconsistent; the owner supplied the reference design below.

- Every variant is the same rounded tile (radius `max(2, round(s * 3 / 16))`) with a 1 px border, and variants differ only in fill, border style and content.
- Digits are Segoe UI Bold (system font, not shipped), fitted and centred on the drawn ink with at least 1 px to the border, drawn through a greyscale mask (no ClearType colour fringes).
- `100` is horizontally condensed.
- The level bar shows at every size including 16 px.
- Disconnected and not found have dashed borders at every size.

Colours per variant (all tokens; `P` = palette of the taskbar theme):

| Variant | Fill | Border | Content |
|---|---|---|---|
| Level, healthy (31–100) | `surface_container_lowest` (light) / `surface_container` (dark) | `outline`, solid | digits `on_surface`; bar `healthy` on track `outline_variant` |
| Level, warning (16–30) | `warning_container` | `warning`, solid | digits `on_warning_container`; bar `warning` on track `warning` at 30% alpha |
| Level, critical (0–15) | `critical_container` | `critical`, solid | digits `on_critical_container`; bar `critical` on track `critical` at 30% alpha |
| No level (S2) | as healthy | `outline`, solid | `–` in `on_surface`; empty track `outline_variant` |
| Disconnected | `disconnected_container` | `disconnected`, dashed | last level (or `–`) in `disconnected`; empty track `outline_variant` |
| No device | `disconnected_container` | `disconnected`, solid | `headphones` glyph in `disconnected` |
| Not found | `disconnected_container` | `disconnected`, dashed | `search_off` glyph in `disconnected` (no Material Symbol shows a magnifier with `?`; `search_off` is the closest licensed one) |
| Bluetooth off | `disconnected_container` | `disconnected`, solid | `bluetooth_disabled` glyph in `disconnected` |

S-state mapping (change 04 applies it):

| State | Variant |
|---|---|
| No scan yet (before the first successful scan, change 04) | no device |
| S1, S4 | level |
| S2 | no level |
| S3, S5 | no device |
| S6 | disconnected |
| S7 | not found |
| S8 | Bluetooth off |

S4 (stale) keeps the level icon: the popup and the tooltip explain staleness, and a 16 px icon has no room for a second cue.

## Consequences
- Changes 04 and 05 use the tokens and the `Theme` singleton only, with no literal colours, sizes or durations of their own.
- Changing a token means editing the design document and `tokens.py` together; the drift test fails otherwise.
- ADR 0010 is Accepted: the spike in change 00 passed on Windows 10 (2026-12-09). The D3 theme fallback and the D4 `tnum` fallback were not needed.
