# Tasks: 05-popup-card

Legend:
- **[MANUAL – owner]** needs the owner on the Windows 10 machine (real tray, real headset, scaling and taskbar settings). Claude may run the app against real hardware (read-only) only when the owner agrees.
- Real names and MACs stay in chat and never go into the repo. All MACs and names in code, tests and docs are synthetic (`02:00:00:00:00:NN`, "Example Buds", "Example Headset", "Example Earphones", "Example Speaker").
- No `src/` code before the owner approves proposal, specs, design and tasks.

Every group ends with `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` passing.

## 1. Branch and records

- [x] 1.1 Create branch `feat/05-popup-card` from an up-to-date main (PR #9 with 04b merged on 2026-12-10). This change folder is untracked and carries over. Verify:
  - `git branch --show-current` names the new branch
  - `openspec status --change 05-popup-card` lists all four artifacts as done
- [x] 1.2 Update ROADMAP.md Status: 05 in progress. Verify the Status line names the change folder.

## 2. Shared text helper and relative times (design D1, D2)

- [x] 2.1 Move `_fill` from `ui/tray.py` to `ui/text.py` as `fill()`. `tray.py` imports it, with no behaviour change. Verify: `tests/ui/test_tray_look.py` passes unchanged, and `test_text.py` covers one-pass substitution (an argument containing `%1` is not expanded again).
- [x] 2.2 Add `format_age(seconds)` in `ui/popup_view.py` per spec "Relative times". Verify: `test_popup_view.py` covers the spec's boundary scenario plus negative input → "0 s".

## 3. Popup view model (design D2, D9)

- [x] 3.1 Add `PopupView`, `CardView`, `RowView` and `popup_view(snapshot, *, failing, now, interval_s)`. All snapshot-dependent text goes through `QCoreApplication.translate("Popup", …)` and `fill()`. Verify: `test_popup_view.py` has one test per spec scenario of:
  - "Tracked device card per state" (S1–S8, both S3 and both S6 variants)
  - "Before the first scan"
  - "Backend errors" (after success, before any success, recovery, `failing` from a poller failure)
- [x] 3.2 Rows and grouping:
  - connected and not-connected lists, sorted by `casefold(name)`, then MAC
  - second-line texts ("Tracked in tray", "Connected", "Last seen 2 d: 60%", "Last seen: 60%", "Not connected")
  - `—` for a connected device without a level
  - status via `tokens.level_status`
  - `show_list` false in S5, S8, looking and error-only
  - `any_connected`, "No devices connected", footer "Polling every 30 s"

  Verify: `test_popup_view.py` covers the "Device list" and "Device rows" scenarios and a case where two names are equal.

## 4. Poller: poll now (design D6)

- [x] 4.1 Add `Poller.poll_now()`, sharing one private start-or-queue helper with `request_poll()`. No follow-up; log reason "refresh". Verify: `test_poller.py` shows that `poll_now` starts a poll at once, queues while busy, and starts no follow-up after 5 s, and that `request_poll` keeps its existing tests.

## 5. Popup window (design D3, D4, D8)

- [x] 5.1 Move `popup_position()` from `spikes/qt_popup/main.py` to `ui/popup.py` unchanged, and add the height cap (work area minus `2 × gutterSm`). Verify: `test_popup_position.py` covers bottom, top, left and right taskbars, empty geometry, clamping and an over-tall popup (spec "Position next to the tray", "Fits on the screen").
- [x] 5.2 Add the QML components under `ui/qml/`:
  - `Popup.qml`, with the spike's window flags, shadow shape, `show_at`, `dismiss`, Esc and 100 ms hide copied over
  - `Card.qml`, `DeviceRow.qml`, `SubgroupHeader.qml`, `BatteryBar.qml`, `IconButton.qml`, `Icon.qml`

  Tokens only; `tnum` on numbers; focus ring on keyboard focus; tab order per D8; rows not focusable; list in a `Flickable`. Verify:
  - `test_no_literal_colours.py` passes
  - `test_popup_qml.py` loads `Popup.qml` offscreen in light and dark for a fixture view of every `kind` and state, with zero QML warnings
- [x] 5.3 Add `PopupController`:
  - `view` property and `viewChanged`
  - `on_snapshot`, `on_poll_failed`
  - `open()` (no-op when visible), `toggle()` with the 0.3 s reopen guard
  - `refresh` and `quit` signals
  - 1 s ticker only while visible
  - collapse reset on open

  Registered as singleton `Budbattery.Popup`. Verify in `test_popup_qml.py`:
  - open → visible; Esc → hidden after the delay
  - toggle within 0.3 s of a focus-loss hide does nothing
  - ticker inactive while hidden
  - "Updated 20 s ago" becomes "Updated 23 s ago" after 3 simulated seconds (injected clock)
  - a manual expand survives a new snapshot; a reopen resets it
  - with 40 not-connected rows, the window height stays within the fixture work area

## 6. Tray menu, wiring and cleanup (design D5, D7)

- [x] 6.1 Add `TrayMenu(QMenu)` in `ui/tray_menu.py`:
  - frameless, translucent, shadow margin, rounded token frame
  - token stylesheet with no indicator or icon column, hover and selected states, separator
  - `set_light()`

  Verify: `test_tray_menu.py` covers the item texts and order, the separator, that no item is checkable, that `set_light(False)` uses the dark palette's surface and text colours, and that both items trigger their callbacks.
- [x] 6.2 `TrayController`:
  - takes `on_open`
  - left click and double click call it (toggle)
  - uses `TrayMenu` with "Open budbattery" and "Quit"
  - calls `menu.set_light()` at start and in `_apply_theme`

  Update the activation log line. Verify: `test_tray_controller.py` covers the click → toggle mapping, that a context click does not toggle, and that the menu follows a theme change.
- [x] 6.3 Wire in `app.run()` per D7:
  - Theme and singleton registration
  - QML loaded one event-loop turn after the tray is shown
  - poller → popup, `instance.activated` → `popup.open`
  - Refresh → `poll_now`, Quit → `app.quit`
  - engine deleted before Theme on shutdown, popup hidden first

  Verify in `test_app.py`:
  - a second start opens the popup (spec "Second start")
  - quit from the popup's Quit runs the clean shutdown
  - the existing app tests still pass
- [x] 6.4 Delete `spikes/qt_popup/`. Update the CLAUDE.md layout comment, the `design/README.md` tray-menu row ("shipped by change 05") and its `tray_menu/` file note. Verify:
  - `git status` shows the spike deleted
  - `rg "qt_popup" --glob '!openspec/changes/archive/**'` finds only historical mentions (ROADMAP history, ADRs)
- [x] 6.5 `tools/fake_tray.py`:
  - add `--open`
  - add a step with 12 not-connected devices and a step with a not-connected device without a value

  Verify: `tests/test_fake_tray.py` still passes, and its step-state check covers the new steps.

## 7. Records (design D9)

- [x] 7.1 Check `pyside6-lupdate` extraction once: run it on `src/budbattery` into a scratch `.ts` file outside the repo. Verify: the `Popup` and `Tray` contexts contain the popup's and menu's strings, including the `qsTr` labels from QML. Nothing is committed.
- [x] 7.2 Amend ADR 0016 ("Amended by change 05"):
  - row text "Not connected" for a disconnected device with no value
  - the popup's error look before any successful scan (headline only)
  - relative-time units `s` / `min` / `h` / `d`
  - the list's "Connected" second line and "No devices connected"

  Verify: the ADR's amendment lines and the spec scenarios use the same words.

## 8. Owner checks on the real tray (Windows 10) — **[MANUAL – owner]**

Results go into `openspec/changes/05-popup-card/validation.md` with date and time (Berlin), as in earlier changes.

- [x] 8.1 Start `uv run python -m budbattery`. Check:
  - the tray icon appears as quickly as before 05
  - the first left click opens the popup without a visible delay
  - memory in Task Manager compared with 04 (note both numbers)
- [x] 8.2 Popup look with `tools/fake_tray.py --open`:
  - every state, light and dark (switch Windows app mode while it is open)
  - at 100%, 125% and 150% scaling: no black corners, shadow visible, text and icons sharp
  - a scrolling list with 12 devices
- [x] 8.3 Popup behaviour:
  - opens next to the icon (taskbar at the bottom; if the owner agrees, also left or top)
  - closes on focus loss, Esc and an icon click
  - no flicker on reopen
  - Tab order and focus ring
  - Refresh updates "Updated 0 s ago"
  - "Quit budbattery" quits
- [x] 8.4 Tray menu in the real tray, light and dark taskbar (also taskbar dark while apps are light):
  - rounded corners, no black corners, shadow, no check-mark column
  - hover and keyboard selection; arrow keys, Enter and Esc
  - a click elsewhere closes it
  - "Open budbattery" opens the popup

  If the corners or the shadow fail, apply the D5 fallback and record it.
- [x] 8.5 With the real headset (read-only):
  - connect: the popup updates while open
  - disconnect: S6 with "Last seen"
  - Bluetooth off: S8, no list
  - second start from a terminal: the popup opens

## 9. Review

- [x] 9.1 Run `/code-review high` on the branch diff. Fix the findings with the owner's approval, each finding's whole defect class, and name the sweep in the commit message. Verify: the re-run shows no open findings above nit.
- [x] 9.2 Update ROADMAP.md Status (05 implemented, checks passed, next: 06) and this change's design if decisions moved during implementation. Verify that ROADMAP, the design and validation.md agree.

## Workflow follow-up

- Commit, push and open the PR only after the owner says yes to each step.
- Archive on this branch and push into the open PR before merge (project memory), then sync specs. The owner merges.
