# Design: 00-design-system-adoption

## Context

Motivation and scope: [proposal.md](proposal.md). Required behaviour:
- [specs/ui-theme/spec.md](specs/ui-theme/spec.md)
- [specs/tray-icon-rendering/spec.md](specs/tray-icon-rendering/spec.md)
- [specs/asset-licensing/spec.md](specs/asset-licensing/spec.md)

Current state (main after PR #5, merged 2026-12-09 15:46 UTC per `gh pr view 5`):
- `pyproject.toml`: `dependencies = []`, dev group `ruff`, `pytest`, a `spike` group for WinRT. Build backend `uv_build` packages `src/budbattery` only. Python 3.12.
- `src/budbattery/` has `backend/`, `service.py`, `config.py`. There is no `ui/` folder and no Qt anywhere.
- `assets/` holds only `LICENSES.md`, with no rows. Its "Planned" list names three font families and Material Symbols SVGs.
- `design/`:
  - five Tailwind mocks
  - `budbattery_design_system.md`, whose YAML blocks hold colours, typography, spacing, radii and motion
  - `README.md` with the deviations and the "Not designed yet" list
- The mocks use only `material-symbols-outlined`. The icons that appear: `headphones`, `earbuds`, `headset_mic`, `bluetooth_connected`, `bluetooth_disabled`, `settings`, `radio_button_checked`/`unchecked`, `refresh`, `schedule`, `add`, `upload`, `play_arrow`, `volume_up`, `contrast`, `wifi`, `arrow_back`.
- Three mocks and the design document use a real commercial product name as the sample device. The repo convention is synthetic names ("Example Buds").
- The owner's machine (registry `HKCU\…\Themes\Personalize`, read 2026-12-09):
  - Windows 10 build 19045
  - `SystemUsesLightTheme = 0` and `AppsUseLightTheme = 0`: dark taskbar, dark apps
  - `ColorPrevalence = 1`: the taskbar shows the accent colour
  - `EnableTransparency = 0`
- `.gitignore` already ignores `build/`.

Owner decisions on 2026-12-09:
- 00 is split, and the reminder-only designs move to a new item `00b-reminder-ui-design`.
- New screens are HTML mocks.
- Two font families.
- The tray painter is shipped code written in 00.

## Goals / Non-Goals

**Goals:**
- Tokens exist once in code and stay equal to the design document by test, not by discipline.
- Prove the risky Qt parts (transparent frameless QML window, shadow, `tnum`, system theme detection, focus-loss close) on Windows 10 before 04 and 05 build on them.
- Let the owner choose the tray icon from real pixels: the off-screen render sheet and the live tray at each scaling.
- Give 04 and 05 a design for every MVP state, so neither has to invent one.

**Non-Goals:**
- No popup, window or dialog screens in QML beyond the throwaway spike. Change 05 builds the popup.
- No reusable QML component library yet. The spike's `HeroCard`/`Toggle` are reference code, and 05 rewrites or moves them deliberately.
- No persistence of the appearance choice (change 10). In 00 the mode can only be set in code.
- No listening for taskbar theme changes (04). 00 reads the theme once, for the demo.
- No Windows 11 testing (no machine).

## Decisions

### D1. Module layout

```
src/budbattery/ui/
  __init__.py
  tokens.py      # Qt-free: palettes, type, spacing, radii, motion, focus, taskbar samples, level_status(), contrast_ratio()
  theme.py       # Qt: font registration, assets_dir(), Theme QObject (QML singleton), appearance mode
  tray_icon.py   # QtGui only: TrayVariant, paint_tray_icon(), make_tray_qicon(), taskbar_uses_light_theme()
spikes/qt_popup/ # not shipped: main.py, Popup.qml, HeroCard.qml, Toggle.qml
tools/           # not shipped: render_tray_icons.py, tray_icon_demo.py
tests/ui/        # conftest (offscreen QGuiApplication), test_tokens.py, test_theme.py, test_tray_icon.py
tests/test_asset_licences.py
```

- `tokens.py` is Qt-free, so the drift, status and contrast tests need no Qt. The painter and the theme both read it (DRY).
- `theme.py` and `tray_icon.py` are separate because the tray uses only `QtGui`. It runs before any QML engine exists, and change 04 owns its wiring.
- `assets_dir()` lives in `theme.py`, its only consumer in 00. When change 08 (tones) needs it too, it moves to a shared module. Moving it now would be speculative (YAGNI).
- `spikes/` and `tools/` sit outside `src/`, so `uv_build` never packages them. Ruff still lints them. Change 05 deletes `spikes/qt_popup/` once the real popup exists. ROADMAP's 05 row will say so.
- Alternative: put the spike in `src/budbattery/ui/` (as change 01 did with `probe.py`). Rejected, because the spike must not become shipped code by accident.

### D2. Token representation and drift test

- `tokens.py` holds frozen dataclasses:
  - `Palette`: one field per colour, snake_case, for example `on_surface_variant`
  - `LIGHT` and `DARK`
  - `TYPE`: a dict of `TypeStyle(family, size_px, weight, line_height_px, letter_spacing_em, tabular)`
  - `SPACING` and `RADII`: dicts of ints
  - `MOTION`: a dict of `Motion(duration_ms, bezier)`, with the bezier as four floats
  - `FOCUS`: ring width, offset and colour role
  - `TASKBAR`: the reference taskbar colours (D6)
- `level_status(level, connected)` implements the ui-theme status rule. `contrast_ratio(a, b)` is the WCAG relative-luminance ratio.
- The design document gets two new YAML blocks, `focus` and `taskbar`, so that every token in code has a source in the document.
- The drift test:
  1. extracts every fenced `yaml` block from `budbattery_design_system.md` with `pyyaml` (a new dev dependency)
  2. maps kebab-case to snake_case
  3. compares names and values in both directions, reporting each mismatch by its dotted path
- Alternatives:
  - Generate `tokens.py` from the document: a build step, and the Markdown becomes a code input. Rejected.
  - Load the YAML at runtime: the document is not shipped, and `pyyaml` would become a runtime dependency. Rejected.
  - Compare against the HTML mocks: they are reference only and repeat the same values. Rejected.

### D3. Theme singleton for QML

- `Theme` is one `QObject` instance created in Python and registered with `qmlRegisterSingletonInstance`, so Python (and change 10) and QML share it.
- Properties:
  - `mode` (`"system" | "light" | "dark"`, read and write)
  - `dark` (bool)
  - `color`: a `QVariantMap` of the current palette with camelCase keys (`Theme.color.onSurfaceVariant`), with a notify signal
  - constant maps: `type`, `space`, `radius`, `motion`, `focus`
- Alternative: one `Property` per token (about 100). Rejected as verbose. A map notify re-evaluates every colour binding on a theme switch, which happens rarely.
- With `mode == "system"`, the theme reads `QGuiApplication.styleHints().colorScheme()` and follows `colorSchemeChanged` (Qt ≥ 6.5). For tests, the colour-scheme source can be injected.
- If the spike shows that Qt on Windows 10 does not report or update the scheme, the fallback is to read `AppsUseLightTheme` and refresh it on `QEvent.ApplicationPaletteChange`. That fallback is recorded in `validation.md`.

### D4. Fonts

- Static TTFs, not variable fonts, because static fonts render the same on every Qt version. Only the weights the tokens use ship:
  - Plus Jakarta Sans 600 and 700
  - Instrument Sans 400 and 500 (600 was dropped during apply on 2026-12-09: no text style uses it; owner)
- The fonts and the `OFL.txt` of each family go into `assets/fonts/<family>/`.
- If upstream ships only variable files for a family, the task stops and asks the owner. It does not guess whether Qt handles named instances.
- `register_fonts()` calls `QFontDatabase.addApplicationFont` for each file before the QML engine loads. A result of `-1` logs one warning per family. `TYPE` families then fall back to `"Segoe UI"`, which is present on Windows 10 and 11.
- Typography change in the design document: `mono-sm` becomes Instrument Sans 12/16, weight 500, `tnum`. Source Code Pro is removed from the document and from the "Planned" list in `LICENSES.md`.
- Tabular numerals in QML: `font.features: { "tnum": 1 }` (Qt ≥ 6.6). The spike checks this, and so does an automated width test where the offscreen platform supports it.
- If `tnum` does not work, the fallback is a fixed-width digit layout for the hero percent and Source Code Pro for timestamps. That brings back the third family, and an ADR 0020 note records why.

### D5. Icons

- SVG exports of Material Symbols Outlined (weight 400, fill 0, grade 0, optical size 24) from the official repository, licence Apache-2.0 (to verify). They go into `assets/icons/<name>.svg`, with the licence text in `assets/icons/LICENSE`.
- Only the icons the approved MVP mocks use ship. Likely candidates:
  - `headphones` (device)
  - `bluetooth_disabled` (S8)
  - `settings`
  - `expand_more` (subgroup header)
  - `radio_button_checked` and `radio_button_unchecked` (track selector)
  - an error icon for the backend-error look

  The final list comes from the mocks (task 7.5).
- In QML, the icons are drawn with `Image` (with `sourceSize` set to the device-pixel size) plus `MultiEffect` colorization from a token colour. The spike checks that they are sharp at 125% and 150%.
- Rejected:
  - `IconImage` (a private `QtQuick.Controls.impl` API)
  - the icon font (CLAUDE.md: SVG only)

### D6. Tray icon painter

```python
class TrayVariant(StrEnum):
    LEVEL, DISCONNECTED, NO_LEVEL, NO_DEVICE, NOT_FOUND, BLUETOOTH_OFF

def paint_tray_icon(variant, level: int | None, size_px: int, light_taskbar: bool) -> QImage
def make_tray_qicon(variant, level, light_taskbar, sizes=(16, 20, 24, 32)) -> QIcon
def taskbar_uses_light_theme() -> bool   # winreg SystemUsesLightTheme; False (dark) if unreadable
```

- `QImage` (`Format_ARGB32_Premultiplied`, transparent), antialiased and painted at `size_px`. No widgets are needed, so it works off-screen and before the tray exists.
- Palette: a light taskbar uses `LIGHT` and a dark taskbar uses `DARK`.
- Digit fitting:
  - the font size starts from a ratio of `size_px`
  - it shrinks in 0.25 px steps until `QFontMetricsF.tightBoundingRect` of the text fits inside `size_px − 2` on both axes
  - so `100` always fits (spec "Level shown as a number")
  - small sizes use full hinting
  - digits are drawn into an 8-bit alpha mask, lifted with gamma 0.5, then filled with the digit colour. Found in apply (2026-12-09): on the windows platform, text drawn straight onto the ARGB icon got ClearType colour fringes, and `NoSubpixelAntialias` did not stop them. The mask keeps the hinting and cannot carry colour; the lift restores the stroke weight
- **Visual design: the owner's reference sheet (2026-12-09).** The first candidate sheet (filled status tiles, bare digits, outline-only and bare glyphs) was rejected as inconsistent. Every variant now uses one shell: a rounded tile (radius `max(2, round(s * 3 / 16))`) with a 1 px border; variants differ only in fill, border style and content. Colours per variant (all tokens; `P` = palette of the taskbar theme):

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

  Measured contrast (2026-12-09, tokens against the measured taskbar colours): digits against fill at least 8.9:1 for the level states and 5.2:1 for disconnected; border against the taskbar at least 3.9:1. The fills themselves are close to the taskbar colour (1.04 to 1.77:1), so the border carries the tile outline. On a light taskbar the warning and critical fills are almost the taskbar colour, so at 16 px the status cue rests on the border and the bar: the owner checks this on the real tray (task 5.4). If it is too weak, the fallback is a solid `critical` fill for critical only.
- Bar geometry (level, no level, disconnected): inside the tile, horizontal margin `max(2, s // 8)`, height `max(2, round(s / 12))`, bottom margin `max(2, s // 8)`. The digit box runs from 2 px inside the tile edge down to 1 px above the bar.
- Glyphs are drawn inside the tile, inset `max(3, s // 5)`, recoloured as before.
- Approved by the owner on 2026-12-09 (validation.md, "Tray icon"), after comparing candidates on the render sheets and in the real tray: Segoe UI Bold digits (a system font on Windows 10 and 11, hinted for small sizes, not shipped), `100` horizontally condensed (`QFont.setStretch`), the level bar at every size including 16 px, dashed borders at every size. The candidate mechanism (`TrayStyle`, `CANDIDATES`) is removed in task 5.5 (YAGNI); these choices become fixed behaviour.
- Digits are fitted and centred on the ink actually drawn (found in apply, 2026-12-09: font metrics let the hinted `5` touch the border and put `100` off-centre). Starting from a metrics estimate, the font shrinks 1 px at a time until the drawn ink fits the digit box, which leaves at least 1 px to the border; the ink is then centred in the box.
- S-state mapping (change 04 applies it):

  | State | Variant |
  |---|---|
  | S1, S4 | level |
  | S2 | no level |
  | S3, S5 | no device |
  | S6 | disconnected |
  | S7 | not found |
  | S8 | Bluetooth off |

  S4 (stale) keeps the level icon: the popup and the tooltip explain staleness, and a 16 px icon has no room for a second cue.
- Reference taskbar colours (`TASKBAR` tokens): a sample of the Windows 10 light and dark taskbar default colours, used only for the neutral-variant contrast test and the render-sheet backgrounds. The values are measured from a screenshot of the owner's taskbar (task 3.1), not guessed.

### D7. Render tool and live demo

- `tools/render_tray_icons.py` runs on the real `windows` Qt platform, not `offscreen`: the owner approves pixels, so they must come from the Windows text rasteriser that the app uses. Offscreen Qt also sees no system fonts, so Segoe UI would silently fall back (found in apply, 2026-12-09). It writes the render sheet:
  - one row per variant and level (0, 5, 15, 16, 30, 31, 84, 99, 100); while candidates existed, one sheet per candidate
  - one column per size (16/20/24/32) × background
  - each icon at 1:1 and zoomed 8× (nearest neighbour)
- Backgrounds:
  - the `TASKBAR` light and dark samples
  - the accent colour read at runtime from `HKCU\Software\Microsoft\Windows\DWM\AccentColor`, falling back to the dark sample
- After approval (task 5.5) the tool renders only the approved design to `build/tray-renders/sheet.png`; that sheet is copied to `design/tray_icon/approved.png` and committed. `design/` is reference only and is not shipped, so this does not break "no per-percent assets".
- `tools/tray_icon_demo.py` shows a `QSystemTrayIcon` built with `make_tray_qicon`, with the tooltip `Example Buds — 84%`. Its context menu switches variant and level (and, until task 5.5, the candidate), prints `geometry()` (used by the spike, D8) and has Quit. Off-screen renders cannot show Windows' own icon scaling or the real taskbar, so the owner runs the demo at 100/125/150/200% scaling, with the taskbar in light mode and in dark mode, with and without the accent colour.

### D8. QML spike on Windows 10

- `spikes/qt_popup/main.py` creates the `Theme`, registers the fonts and loads `Popup.qml`:
  - a `Window` with `Qt.FramelessWindowHint | Qt.Tool | Qt.NoDropShadowWindowHint` and `color: "transparent"`
  - an inner `Rectangle` with radius `md`, `surface-container-lowest`/`-low` and a 1 px `outline-variant` border
  - a `MultiEffect` shadow inside a transparent margin
  - `HeroCard` (name, 44 px percent with `tnum`, battery bar) and a `Toggle` with a focus ring
- Its tray icon (from D6) opens and closes the popup next to `QSystemTrayIcon.geometry()`, clamped to `QScreen.availableGeometry()`.
- Pass criteria, recorded in `validation.md` (the owner checks them on Windows 10):
  1. no black or opaque corners, and no flicker on open and close
  2. the shadow is visible over light and over dark content
  3. the popup appears next to the tray icon with the taskbar at the bottom (other edges: note the result, not required)
  4. `11%` and `88%` have equal widths (measured with `TextMetrics` and printed)
  5. the app theme follows Windows live, light to dark and back
  6. the popup closes on focus loss and on Esc, and reopens on the next tray click
  7. Tab reaches the toggle, which shows the focus ring
  8. text and icons are sharp at 100%, 125% and 150%
  9. the open animation (180 ms fade plus 6 px slide) runs smoothly
  10. idle CPU is about 0% with the popup hidden (Task Manager)
- Criteria 1, 2, 5, 6 and 7 are required. If one cannot be met, the fallback applies: a new ADR supersedes 0010 (Widgets for the popup), and the owner decides before the change continues. The rest are noted. A failure there gets a mitigation in `validation.md`.
- Alternative: build the spike inside the real popup (05). Rejected, because 05 would then start with an unproven base.

### D9. Dependencies

- `PySide6-Essentials>=6.8` as the runtime dependency:
  - it contains QtCore, QtGui, QtWidgets, QtQml, QtQuick, QtQuickControls2 and QtSvg
  - `MultiEffect` needs ≥ 6.5, `font.features` ≥ 6.6 and `colorScheme` ≥ 6.5
  - the installed version goes into `validation.md`
  - change 08 may need QtMultimedia from the Addons package; it decides that
- Licence: LGPL-3.0, used as unmodified, dynamically loaded wheels. This is a library, not a shipped asset, so the asset rule does not apply. It does constrain packaging (11): LGPL requires that users can replace the Qt libraries, which `--onefile` makes harder. ROADMAP's hazard list will say so.
- `pyyaml` goes into the dev group only.

### D10. Headless Qt tests

- `tests/ui/conftest.py` sets `QT_QPA_PLATFORM=offscreen` before PySide6 is imported, and creates one `QGuiApplication` per session.
- No `pytest-qt`: nothing here needs event-loop helpers.
- Backend, service and config tests do not import anything from `tests/ui`, so they stay Qt-free.
- Tests check geometry and colours (bounding boxes, pixel colours at the tile centre, identical bytes on repeat). They do not check appearance, because offscreen font rasterisation can differ from the screen. Appearance is approved from the real renders.
- Offscreen Qt exposes no system fonts (found in apply, 2026-12-09). The tray icon tests therefore register `segoeui.ttf` and `segoeuib.ttf` from the Windows fonts folder in their fixture, and skip the Segoe candidate with that reason if the files are missing. The painter does not register fonts; at runtime Windows provides Segoe UI.
- The literal-colour test greps `src/budbattery/ui/**/*.py`, `spikes/**/*.py` and every `*.qml` file for `#[0-9A-Fa-f]{6}` or `#[0-9A-Fa-f]{8}`, excluding `tokens.py`.

### D11. Mocks (HTML, owner 2026-12-09)

- New mocks:
  - `design/popup_states/code.html`: S1–S8, plus "no scan yet" (a spinner-free "Looking for devices…") and "backend error" ("Can't read Bluetooth devices right now", with the last snapshot kept and a muted note), in light and dark
  - `design/components/code.html`: the states of buttons, toggle, list row, battery bar (filled and hollow dashed), subgroup header (collapsed and expanded), focus ring, hover and disabled
  - `design/tray_menu/code.html`: the item list and order (MVP: "Open budbattery" as the default item, a separator, "Quit" in the `error` colour (owner, 2026-12-09); change 10 adds "Settings…"). The menu is a native `QMenu`, so the mock fixes only the content and the Quit colour; a per-item colour needs custom item painting in change 04.
- Updated:
  - `tray_popup/code.html`: collapsible subgroups, disconnected rows, "Last seen: 60%"
  - the `tray_icon_states_32px_64px` mock, which `design/tray_icon/approved.png` supersedes (README note)
- All mocks use synthetic names: "Example Buds", "Example Headset".
- The real product name in the three existing mocks and in the design document is replaced in the same task. It is in `design/`, which this change edits, so it is not out of scope.
- Wording: the S1–S8 texts come from ADR 0016. If a mock needs different wording, ADR 0016 is amended in the same task.

### D12. Records

- New ADR 0020, "Design system in code":
  - tokens in Python with a drift test
  - two font families (or three, with the reason)
  - the approved tray icon design (variant table, `100` treatment, digit font, S-state mapping)
  - the painter moving to 00
  - the 00/00b split
- ADR 0010 becomes Accepted with a link to `validation.md`, or a new ADR supersedes it (D8). ADR 0011 gets "Details decided in 0020". ADR 0013 notes the font list change.
- ROADMAP.md:
  - 00 scope and Status
  - a new `00b-reminder-ui-design` row (depends on 00; 08 and 09 depend on it)
  - 04's scope: wiring the painter, the taskbar-theme change listener, the menu
  - 05's scope: delete `spikes/qt_popup/`
  - hazards: LGPL packaging, Windows 11
  - open questions 1 and 4 answered
- CLAUDE.md:
  - the planned layout (`ui/theme.py`, `ui/tray_icon.py`)
  - the "`tnum` and font bundling are unverified" line
  - the tray icon details
- design/README.md:
  - the "Not designed yet" list is split into "done in 00" and "moved to 00b"
  - the font note
  - the new files

## Risks / Trade-offs

- [The transparent frameless QML window shows black corners or flickers on Windows 10] → spike criterion 1. The fallback ADR uses Widgets with `WA_TranslucentBackground`. The owner decides before the change continues.
- [Qt does not detect or follow the Windows 10 app theme] → the D3 fallback (registry plus a palette-change event).
- [`tnum` is ignored by the bundled fonts or the Qt version] → the D4 fallback (fixed-width digit cells, three families).
- [Upstream ships the fonts as variable files only] → stop and ask (D4). Do not guess.
- [A 16 px number is illegible in every candidate] → resolved: the owner approved Segoe UI digits with the bar at 16 px in the real tray on 2026-12-09 (ADR 0020). The fallback (no digits at 16 px) was not needed.
- [Accent-coloured taskbars give the tile too little contrast against the taskbar] → the tile carries its own contrast with the digits (spec contrast rule). The tile edge against an arbitrary accent colour is checked only by eye on the owner's machine.
- [Offscreen test renders differ from the screen] → tests assert geometry and colours only; approval uses the real demo.
- [The mock document's YAML and `tokens.py` drift] → the drift test fails the build.
- [Spike code is copied into 05 without review] → it lives in `spikes/`, and 05 deletes it (ROADMAP).
- [LGPL Qt and `--onefile` packaging] → hazard for change 11. Not solved here.
- [Windows 11 renders tray icons or transparent windows differently] → unverified, listed as a hazard. Nothing here uses Win11-only APIs.
- [Exe size grows by the size of PySide6-Essentials] → accepted. Packaging (11) measures it.

## Migration Plan

Additive only. Nothing existing changes behaviour, and `backend/`, `service.py` and `config.py` are untouched. Rollback is reverting the change's commits. If the spike fails, the change pauses at the fallback ADR. Tokens, fonts, icons and the painter stay valid for a Widgets UI.

## Open Questions

- ~~Which candidate tray design wins~~ Answered on 2026-12-09: the owner's reference design with Segoe UI digits, condensed `100`, bar and dashed borders at every size (ADR 0020, validation.md).
- Final icon list: derived from the approved mocks (task 7.5). It only changes which SVG files are added.
