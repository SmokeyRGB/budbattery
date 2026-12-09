# Proposal: 00-design-system-adoption

## Why

Changes 01–03 built a backend and a Qt-free service. The UI changes (04 tray, 05 popup, 06 selection) now need four things that do not exist yet:
- design tokens in code
- licensed fonts and icons
- proof that a frameless QML popup with self-drawn corners and shadow works on Windows 10 (ADR 0010 is still "Proposed")
- a tray icon design that has been checked at real tray sizes

Several MVP states have no design at all: S1–S8, the device-list subgroups, disconnected rows, the tray menu and focus styling. Without this change, every UI change would invent its own colours, sizes and fallbacks.

## What Changes

Scope is the MVP part of roadmap item 00. The owner split it on 2026-12-09 (see below).

- **PySide6** becomes the first runtime dependency in `pyproject.toml`.
- **Tokens in code**: a new Qt-free `ui/tokens.py` holds colours (light and dark), typography, spacing, radii, motion and the level-to-status thresholds, with the values from `design/budbattery_design_system.md`. A test fails when the two disagree.
- **Theme for QML**: a new `ui/theme.py` exposes the tokens to QML as a singleton. It registers the bundled fonts and supports System / Light / Dark with live switching. Change 10 persists the choice.
- **Fonts: two families** (owner, 2026-12-09):
  - Plus Jakarta Sans for the hero and headings
  - Instrument Sans for UI text and timestamps, with tabular numerals

  Source Code Pro is dropped. If Instrument Sans has no working tabular numerals in Qt, the change falls back to three families and records why.
- **Icons**: the SVG icons the MVP screens need (Material Symbols, expected Apache 2.0) go into `assets/icons/`. No icon font.
- **Licences**: every asset is recorded in `assets/LICENSES.md` before it is added. A new test fails when a file in `assets/` has no entry.
- **Tray icon painter, shipped code** (owner, 2026-12-09): a new `ui/tray_icon.py` paints the tray icon with `QPainter`. It takes the variant, the level, the pixel size and the taskbar theme, and returns an image. It is unit-tested off-screen. Change 04 only wires it into `QSystemTrayIcon`, so the renders the owner approves are the code that ships.
- **Tray icon decision**: a render tool produces a contact sheet of every variant at 16/20/24/32 px. The backgrounds are a light taskbar, a dark taskbar and an accent-coloured taskbar (the owner's taskbar uses the accent colour). A demo puts the icon in the real tray. The owner picks the final design, including how `100` renders (roadmap open question 1).
- **QML spike on Windows 10**, kept in `spikes/`, not shipped. It shows a frameless, transparent popup near the tray icon with:
  - self-drawn rounded corners and shadow
  - the hero card and a toggle
  - tabular numerals
  - light/dark switching
  - closing when it loses focus

  The result goes into `validation.md`. ADR 0010 becomes Accepted. If the spike fails, a new ADR records the fallback to Widgets.
- **MVP screen designs** as HTML mocks in `design/` (owner, 2026-12-09), with synthetic data:
  - popup states S1–S8
  - a "no data yet / backend error" look
  - the device list with collapsible "Connected" / "Not connected" subgroups, disconnected rows (muted, hollow dashed bar, "Last seen 2 d: 60%" and "Last seen: 60%")
  - the tray right-click menu
  - keyboard focus styling
  - the final tray icon
- **Split** (owner, 2026-12-09): the reminder-only designs move to a new roadmap item `00b-reminder-ui-design`, which comes before 08 and 09:
  - rule editor and rule-row level editing
  - segmented control states
  - tone upload states
  - the "Remind again at N%" picker
- **Docs**:
  - new ADR 0020: tokens in code, two font families, the final tray icon design, the painter moving into 00, the split
  - ADR 0010 status
  - `design/README.md` and `design/budbattery_design_system.md`: fonts, the "Not designed yet" list, a component states section
  - CLAUDE.md: planned layout, font and `tnum` notes, tray icon details
  - ROADMAP.md: scope of 00 and 04, a new 00b row, 08 and 09 depend on 00b, Status, open questions 1 and 4

Out of scope:
- the tray wiring, polling, single-instance check and real menu actions (04)
- the popup itself (05), the selector (06)
- reminder screens (00b)
- tones (08)
- persisting the appearance choice (10)
- Windows 11 verification (no machine available; recorded as a hazard)

## Capabilities

### New Capabilities
- `ui-theme`: design tokens as code, the level-to-status thresholds, the light/dark/system appearance with live switching, bundled-font registration with fallback, and tabular numerals for numbers.
- `tray-icon-rendering`: the runtime-painted tray icon: its variants, pixel sizes, legibility rules, taskbar-theme handling, and the rule that no per-percent assets are shipped.
- `asset-licensing`: every shipped asset has a recorded open licence that allows private and commercial use, enforced by a test.

### Modified Capabilities
- None. `device-service`, `app-config` and the backend specs are used as they are.

## Impact

- Dependencies:
  - `PySide6-Essentials` (runtime; LGPL, used as an unmodified dynamically linked library, which is how PySide6 is normally used)
  - `pyyaml` (dev only, for the token drift test)
- Code (new):
  - `src/budbattery/ui/__init__.py`, `tokens.py`, `theme.py`, `tray_icon.py`
  - `src/budbattery/ui/qml/` with `Theme` access only (no screens)
  - `spikes/qt_popup/` (not shipped)
  - `tools/render_tray_icons.py` and `tools/tray_icon_demo.py`
- Assets: `assets/fonts/` (two families plus `OFL.txt`) and `assets/icons/*.svg`, each listed in `assets/LICENSES.md`.
- Tests:
  - `tests/ui/` for tokens drift, the theme and the painter, run headless with Qt's `offscreen` platform
  - `tests/test_asset_licences.py`
  - Backend, service and config tests stay Qt-free.
- Docs: the ADRs, `design/`, CLAUDE.md and ROADMAP.md as listed above.
- Manual: the spike run, the real-tray check at 100/125/150/200% scaling and on a light and a dark taskbar, and the design approval are steps for the owner on the owner's Windows 10 machine.
