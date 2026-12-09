# Tasks: 00-design-system-adoption

Legend: **[MANUAL – owner]** needs the owner's eyes or hands on the owner's Windows 10 machine (display scaling, taskbar settings, judging renders, approvals). Claude may launch a tool on this machine when the owner agrees, but cannot judge what the screen shows. Real device names and MACs never go into the repo; all samples use "Example Buds" / "Example Headset".

Every group ends with `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` passing.

## 1. Branch, dependencies, roadmap split

- [x] 1.1 Switch to an up-to-date `main` (PR #5 is merged) and create `feat/00-design-system-adoption`. Move this change's untracked folder along. Verify:
  - `git branch --show-current`
  - `src/budbattery/service.py` and `openspec/changes/00-design-system-adoption/proposal.md` exist
- [x] 1.2 Add `PySide6-Essentials>=6.8` to `dependencies` and `pyyaml` to the `dev` group (design D9), then run `uv sync`. Verify that `uv run python -c "import PySide6, PySide6.QtQuick, PySide6.QtSvg; print(PySide6.__version__)"` prints a version ≥ 6.8. Note that version for `validation.md` (6.4).
- [x] 1.3 Record the owner's split decision in ROADMAP.md (design D12):
  - 00 scope reduced to the MVP part
  - a new `00b-reminder-ui-design` row (rule editor, rule-row level editing, segmented control states, tone upload states, "Remind again at N%" picker; depends on 00)
  - 08 and 09 depend on 00b
  - 04's scope becomes wiring the 00 painter, listening for taskbar-theme changes, and the menu
  - 05's scope deletes `spikes/qt_popup/`
  - hazards: LGPL with `--onefile` packaging, Windows 11 unverified
  - Status: 00 proposed

  Update CLAUDE.md "Planned layout" (`ui/theme.py`, `ui/tray_icon.py`). Verify:
  - `grep -n "00b" ROADMAP.md` shows the row and the 08/09 dependencies
  - the 04 row no longer says "runtime-drawn icon per 00" as its own work

## 2. Asset licensing (spec asset-licensing, design D4/D5)

- [x] 2.1 Write `tests/test_asset_licences.py`. It parses the table in `assets/LICENSES.md` and checks every spec scenario:
  - unrecorded file
  - stale row
  - rejected licence
  - licence text present for OFL/Apache/MIT
  - CC-BY marked "attribution needed"

  Change the table header to the spec's columns (path, kind, author, source URL, licence, attribution, date). Verify: the test passes on the empty table, and fails with fixtures in `tmp_path` for each bad case.
- [x] 2.2 Check the upstream sources of Plus Jakarta Sans and Instrument Sans:
  - the licence file says OFL-1.1
  - static TTFs exist for the needed weights (Jakarta 600/700, Instrument 400/500; 600 was added, then removed by the owner as unused)

  If a family is only available as a variable font, or the licence is not OFL, stop and ask the owner (design D4). Otherwise:
  1. add the rows with today's date
  2. add the TTFs and `OFL.txt` under `assets/fonts/<family>/`
  3. remove Source Code Pro from the "Planned" list

  Verify: the asset licence test passes, and `git status` shows only the expected files.
- [x] 2.3 Check the Material Symbols repository's licence (expected Apache-2.0). Export `headphones` and `bluetooth_disabled` (Outlined, wght 400, fill 0, grade 0, opsz 24) to `assets/icons/`, add `assets/icons/LICENSE` and the two rows. Verify: the asset licence test passes, and both SVGs open in a browser.

## 3. Tokens (spec ui-theme, design D2)

- [x] 3.1 **[MANUAL – owner]** With the accent colour on the taskbar turned off, take one screenshot with the light taskbar and one with the dark taskbar. Claude reads the taskbar background colour from each with a short script that keeps the pixels in chat. The two values become the `taskbar` tokens. Verify: both hex values are recorded in chat, and the owner confirms the taskbar settings are restored.
- [x] 3.2 Update `design/budbattery_design_system.md`:
  - typography uses two families, and `mono-sm` becomes Instrument Sans 12/16, weight 500, `tnum` (D4)
  - new `focus` YAML block: ring width 2 px, offset 2 px, colour role `primary`
  - new `taskbar` YAML block (values from 3.1)
  - the overview and voice text no longer name Source Code Pro or the real product name

  Verify: `grep -n -i "source code pro" design/budbattery_design_system.md` finds nothing.
- [x] 3.3 Add `src/budbattery/ui/__init__.py` and `ui/tokens.py` (Qt-free) with `LIGHT`, `DARK`, `TYPE`, `SPACING`, `RADII`, `MOTION`, `FOCUS`, `TASKBAR`, `level_status()` and `contrast_ratio()`. Add `tests/ui/test_tokens.py` with:
  - the drift test, both directions, naming the dotted path ("Values agree"; "Document edited without code", using a modified copy in `tmp_path`)
  - "Boundaries" and "Disconnected overrides level"
  - `contrast_ratio` against two known WCAG pairs (black/white = 21, equal colours = 1)

  Verify: the tests pass, and `python -c "import budbattery.ui.tokens"` works without PySide6 being imported (`'PySide6' not in sys.modules`).
- [x] 3.4 Add the literal-colour test (design D10, scenario "No literal colours outside tokens"). Verify that it passes, and fails when a fixture file with `#FFFFFF` is placed in a temporary UI tree.
- [x] 3.5 Create `adr/0020-design-system-in-code.md`. Status: Proposed, until group 5 and group 6 decisions land. Record:
  - tokens in Python with the drift test
  - two font families
  - the painter moving into 00
  - the 00/00b split

  Add its row to `adr/README.md`. Note the font list change in ADR 0013. Verify that the links resolve.

## 4. Theme (spec ui-theme, design D3/D4)

- [x] 4.1 Add `tests/ui/conftest.py` (offscreen platform, one `QGuiApplication` per session) and `ui/theme.py` with:
  - `assets_dir()`
  - `register_fonts()`: one warning per failed family, fallback to `Segoe UI`
  - the `Theme` QObject (`mode`, `dark`, `color` map with camelCase keys, constant maps), with an injectable colour-scheme source

  Verify with `tests/ui/test_theme.py`:
  - "Default follows Windows", "Live switch" (the injected source emits a change, `colorChanged` fires, `color["surface"]` is the dark value) and "Explicit choice wins"
  - fonts: the bundled families are in `QFontDatabase.families()` after registration
  - "Font file missing" (a temporary assets dir without one TTF): one warning in `caplog`, fallback family used
- [x] 4.2 Automate the tabular-numerals scenario ("Width stays constant") where possible: `QFontMetricsF` widths of `11%` and `88%` in the hero style, with the `tnum` feature, offscreen. If the offscreen platform ignores font features, mark the test `skip` with that reason, and leave the check to spike criterion 4 (6.2). Verify: the test passes or skips with the stated reason.

## 5. Tray icon (spec tray-icon-rendering, design D6/D7)

- [x] 5.1 Add `ui/tray_icon.py` (rebuilt on 2026-12-09 to the owner's reference design, D6; export `search_off` like 2.3 and record it in `assets/LICENSES.md`) with `TrayVariant`, `paint_tray_icon()` with the candidate styles from D6, `make_tray_qicon()` and `taskbar_uses_light_theme()`. Verify with `tests/ui/test_tray_icon.py`, for every candidate:
  - "Level variant colour" (centre pixel equals the critical token)
  - "Non-level variants are neutral"
  - "Variants are distinguishable"
  - "Two digits at 16 px" and "One hundred at 16 px" (no non-transparent digit pixel on the 1 px border, and the text bounding box inside the image), for all levels 0–100 at 16/20/24/32
  - "Sizes" (`make_tray_qicon` holds exactly 16/20/24/32)
  - "App light, taskbar dark" (the painter ignores the theme mode)
  - "Contrast check" from the tokens
  - "Deterministic"
  - `taskbar_uses_light_theme()` with a monkeypatched `winreg`, returning dark when the key is missing
- [x] 5.2 Add `tools/render_tray_icons.py` (D7). Verify: `uv run python tools/render_tray_icons.py` writes one sheet per candidate (`build/tray-renders/sheet-<candidate>.png`; a single sheet would exceed 8000 px), and `git status` does not list them.
- [x] 5.3 Add `tools/tray_icon_demo.py` (D7). Verify: it starts, shows an icon in the tray, the menu switches variant, level and candidate, prints `geometry()`, and Quit exits cleanly. Claude may start it; the owner confirms the icon is visible.
- [x] 5.4 **[MANUAL – owner]** Look at the sheet, and run the demo:
  - at 100%, 125%, 150% and 200% display scaling (restart the demo after each change)
  - with a light taskbar, a dark taskbar and the accent-coloured taskbar
  - for levels 5, 15, 30, 84 and 100 and all neutral variants

  The owner judges the reference design (D6) and picks, for each open choice: bar at 16 px or not (`no-bar-16`), `100` shrunk or condensed, dashed borders at every size or from 24 px only (`solid-small`), and Plus Jakarta Sans or Segoe UI digits. The owner also checks that low and critical read clearly at 16 px on a light taskbar (D6 fallback: solid critical fill). Verify: the choices are written into `validation.md` under "Tray icon".
- [x] 5.5 Keep only the approved candidate in `tray_icon.py` and delete the others and their tests. Regenerate the approved candidate's sheet and copy it to `design/tray_icon/approved.png`. Fill ADR 0020's tray section (variant table, S-state mapping from D6, `100` treatment, digit font). Note in ADR 0011 that its details are decided in 0020. Answer ROADMAP open question 1. Update the CLAUDE.md tray icon paragraph. Verify:
  - the tests pass
  - `grep -n "style=" src/budbattery/ui/tray_icon.py` shows no leftover candidates
  - the sheet in `design/` matches a fresh render byte for byte

## 6. QML spike on Windows 10 (design D8)

- [x] 6.1 Add `spikes/qt_popup/` (`main.py`, `Popup.qml`, `HeroCard.qml`, `Toggle.qml`) per D8. It uses only `Theme` values (the literal-colour test also covers `spikes/`) and the `headphones` icon via `Image` + `MultiEffect`. Verify:
  - `uv run python spikes/qt_popup/main.py` starts without QML warnings in the console
  - a tray click opens and closes the popup
  - `TextMetrics` widths for `11%` and `88%` are printed
- [x] 6.2 **[MANUAL – owner]** Go through D8 criteria 1–10 on Windows 10. Change scaling for criterion 8, and switch the Windows app theme for criterion 5. Claude writes `openspec/changes/00-design-system-adoption/validation.md` with, for each criterion: pass, fail or noted, with the owner's observation. Also recorded there: the PySide6 version, the Windows build, and whether the D3 theme fallback or the D4 `tnum` fallback was needed. Verify: every criterion has a recorded result.
- [x] 6.3 Decision gate:
  - If required criteria 1, 2, 5, 6 and 7 pass: set ADR 0010 to Accepted, with a link to `validation.md`, and update its row in `adr/README.md`.
  - If one fails: stop. Draft a superseding ADR (Widgets fallback) and ask the owner before continuing.
  - If the D3 or D4 fallback was needed: implement it in `theme.py` with a test, and record it in ADR 0020.

  Verify: ADR 0010's status and the README row agree.
- [x] 6.4 Remove the "`tnum` and font bundling are unverified" line from CLAUDE.md and replace it with the result. Answer ROADMAP open question 4 (two families, or three with the reason). Verify: `grep -n "unverified" CLAUDE.md` no longer mentions `tnum`.

## 7. MVP screen designs (design D11)

- [x] 7.1 Replace the real product name in `design/tray_popup`, `design/device_detail_history` and `design/reminder_modal_dialog` with "Example Buds" / "Example Headset". Verify: a case-insensitive grep for the old brand name across `design/` finds nothing.
- [x] 7.2 Add `design/popup_states/code.html`: S1–S8 with the ADR 0016 wording, "Looking for devices…" (no scan yet) and the backend-error look, each in light and dark. Use tokens only, and the same Tailwind config as the other mocks. If the wording changes, amend ADR 0016. Verify: the file opens in a browser, and every state from ADR 0016's table appears once per theme.
- [x] 7.3 Update `design/tray_popup/code.html`:
  - "Connected" / "Not connected" subgroup headers with an expand control: collapsed when a device is connected, expanded when none is (ADR 0016)
  - disconnected rows muted, with a hollow dashed bar and "Last seen 2 d: 60%"
  - one row reading "Last seen: 60%"

  Verify by opening it in a browser.
- [x] 7.4 Add `design/components/code.html`, covering button, toggle, list row, battery bar (filled and hollow dashed), subgroup header and the "Track this device" selector, each in the default, hover, focus (the `focus` token ring) and disabled states. Add `design/tray_menu/code.html` ("Open budbattery" as default, separator, "Quit" in the `error` colour (owner, 2026-12-09); a note that change 10 adds "Settings…"). Verify by opening both in a browser. The focus ring is visibly different from the row border and from the selection style.
- [x] 7.5 List the icons the approved mocks use. Export the missing ones (same style as 2.3) and add their rows. Verify: the asset licence test passes, and every icon name in the new mocks has an SVG in `assets/icons/`.
- [x] 7.6 Update `design/README.md`:
  - "Not designed yet" split into "Designed in 00" and "Moved to 00b"
  - the font note (two families)
  - the new files
  - `tray_icon_states_32px_64px` superseded by `tray_icon/approved.png`

  Verify that every file the README names exists.
- [x] 7.7 **[MANUAL – owner]** Review the new and updated mocks in a browser, light and dark. Verify: the owner's approval, or a list of change requests, is recorded in `validation.md` under "Screens". Requested changes are done before this box is ticked.

## 8. Integration check

- [x] 8.1 Run the whole suite and all checks:
  - `uv run pytest` (including `tests/test_repo_privacy.py`, with the local deny list present)
  - `uv run ruff check .` and `uv run ruff format --check .`
  - `openspec validate 00-design-system-adoption --strict`

  Also confirm that the backend, service and config tests pass when run alone without importing PySide6: `uv run pytest tests/backend tests/test_service.py tests/test_config.py -p no:cacheprovider` with an import guard. Verify: all green, and the import guard shows that `PySide6` is not in `sys.modules`.
- [x] 8.2 Set ADR 0020 to Accepted once the owner has approved 5.4, 6.2 and 7.7. Update ROADMAP Status (00 implemented, PR pending). Verify that the ADR README row, ADR 0020 and ROADMAP agree.

## Workflow follow-up

- Run `/code-review high` on the branch before asking to open a PR (working agreement).
- Ask the owner before `git push` and before opening the PR. The owner merges.
- After the merge, archive with `/opsx:archive` and sync the three new specs.
