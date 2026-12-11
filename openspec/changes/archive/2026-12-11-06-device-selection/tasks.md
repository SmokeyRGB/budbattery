# Tasks: 06-device-selection

Legend:
- **[MANUAL – owner]** needs the owner on the Windows 10 machine (real tray, real headset). Claude may run the app against real hardware (read-only) only when the owner agrees.
- All MACs and names in code, tests and docs are synthetic (`02:00:00:00:00:NN`, "Example Buds", "Example Headset", "Example Earphones", "Example Speaker"). Real names and MACs stay in chat.
- No `src/` code before the owner approves proposal, specs, design and tasks.

Every group ends with `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` passing.

## 1. Branch and records

- [x] 1.1 Create branch `feat/06-device-selection` from an up-to-date main (after PR #10 is merged). This change folder is untracked and carries over. Verify: `git branch --show-current` names the branch; `openspec status --change 06-device-selection` lists all four artifacts as done.
- [x] 1.2 Update ROADMAP.md Status: 06 in progress. Verify: the Status line names the change folder.

## 2. Poller: track off the UI thread (design D3)

- [x] 2.1 Add `Poller.track(mac)`: a daemon thread calls `service.track(mac)` and emits `snapshot`, under one lock shared with other track threads; nothing is emitted after `stop()`; an exception from `track` (invalid MAC) is logged and nothing is emitted. `wait()` also waits for a running track thread. Verify in `test_poller.py`:
  - the call returns before a deliberately slow fake `track` finishes, and `track` runs on another thread
  - the snapshot is emitted with the returned value
  - an invalid MAC logs and emits nothing
  - two quick calls emit in call order and the last one wins
  - no emit after `stop()`, and `wait()` returns only after a running track thread ended
- [x] 2.2 Ordering with a running poll, in `test_service.py` (no service change expected): a poll whose backend read started before `track(B)` and finishes after it yields a snapshot whose tracked device is B. Verify: the test passes; if it fails, stop and report instead of changing the service (separate change).

## 3. View model (design D2, D6)

- [x] 3.1 Add the heading text "Track this device" to `PopupView` (translatable, `QCoreApplication.translate("Popup", …)`) and the row's accessible name. Verify: `test_popup_view.py` covers the heading text and that every `RowView` keeps `mac` and `tracked` for connected and not-connected rows.
- [x] 3.2 In `PopupController`: add `trackRequested = Signal(str)` and `@Slot(str) track(mac)`. It emits only when `mac` is in the latest snapshot's devices and differs from the tracked MAC; otherwise it logs at debug and does nothing. Verify in a new `test_popup_controller_track.py` (or the existing popup test): known MAC emits once, tracked MAC emits nothing, unknown MAC emits nothing, no snapshot yet emits nothing.

## 4. QML: selectable rows (design D1, D5, D6)

- [x] 4.1 `DeviceRow.qml`: whole-row button (`onClicked`, Enter, Return, Space), `activeFocusOnTab: true`, radio indicator at the right edge after the percent (filled/`primary` when tracked, empty/`outline` otherwise, also on muted rows), selected fill `primaryContainer`, hover fill, focus ring from the existing focus component, `Accessible.role/checked/name`. Colours and sizes only from tokens. Verify: `test_popup_qml.py` (offscreen, light and dark) finds the radio icon names per state, the selected fill on the tracked row only, and `test_no_literal_colours.py` / `test_no_literal_sizes.py` pass.
- [x] 4.2 `Popup.qml`: the "Track this device" heading above the list; rows call `Popup.track(mac)`; focused rows scroll into view through `listView.ensureVisible`; Tab order Refresh → rows and headers in list order → Quit. Verify in `test_popup_qml.py`:
  - a click on a row calls `track` with that row's MAC
  - Enter and Space do too
  - a drag across a row does not
  - after a snapshot reorders the rows, a click selects the device under it
  - Tab from Refresh reaches the first row
  - the 30th of 40 rows is fully visible after tabbing to it
- [x] 4.3 `test_translatable.py` passes with the new strings (no literal outside `qsTr`/`translate`).

## 5. Wiring and fake tray

- [x] 5.1 `app.py`: connect `popup.trackRequested` to `poller.track`. Verify in `test_app.py` with a fake backend: selecting an unselected MAC through the popup controller changes the tray tooltip and the popup card to that device, `config.json` holds the new MAC afterwards, and the app quits cleanly with a track thread still running (slow fake store).
- [x] 5.2 `tools/fake_tray.py`: the fake service accepts `track`, so the owner can select among the fake devices and see S1, S3, S6 and S7 results. Verify: running it, selecting each fake row changes the card and the tray icon.

## 6. Docs

- [x] 6.1 `ROADMAP.md` Status and the 06 row; `design/README.md` (selector is implemented, remove any "not yet" note); ADR 0016 list-label line unchanged unless the final wording differs. Verify: `grep -n "06" ROADMAP.md` shows the Status entry; the privacy test `tests/test_repo_privacy.py` passes.

## 7. Manual checks

- [x] 7.1 **[MANUAL – owner]** Real popup, light and dark: click a connected device and a disconnected one; card, list and tray icon/tooltip change within a second; the popup stays open. Verify: owner reports.
- [x] 7.2 **[MANUAL – owner]** Restart the app; the choice persists and shows connected or not as it is. Verify: owner reports.
- [x] 7.3 **[MANUAL – owner]** Keyboard: Tab to a row, Enter and Space select, focus ring visible, list scrolls with many devices. Verify: owner reports.
- [x] 7.4 **[MANUAL – owner]** Tracked device removed in Windows Bluetooth settings: S7 card, then selecting another device replaces it. Verify: owner reports.
- [x] 7.5 Write `validation.md` in the change folder with the results of group 7, then run `/code-review high` before the PR (global rule).

## 8. Code review (high) fixes, 2026-12-10

Two `/code-review high` runs, 1 important and 8 distinct nits; applied by a Sonnet subagent from exact instructions, diff reviewed by the planner.

- [x] 8.1 Emit order: `Snapshot.seq` set in `DeviceService._publish`; the Poller passes on only snapshots not older than the last one (design D3). Verify: `test_an_older_snapshot_arriving_late_is_dropped`, `test_snapshot_seq_increases_with_every_poll_and_track`.
- [x] 8.2 Repeated requests: `PopupController` ignores a MAC equal to the pending (or, none pending, the tracked) one; auto-repeated keys ignored. Verify: three new tests in `test_popup_track.py`, auto-repeat test in `test_popup_qml.py`.
- [x] 8.3 Sweep of the key-handling defect class in `DeviceRow`, `SubgroupHeader`, `IconButton`: one `Keys.onPressed` handler that ignores auto-repeat and shows the focus ring again after a click; UIA press/toggle actions; row description. Verify: focus-ring tests for a row and Refresh, Esc still closes.
- [x] 8.4 Tracked row text uses `onPrimaryContainer` (dark muted text was about 3.6:1). Verify: `test_the_tracked_row_text_is_legible_on_its_fill` (light and dark).
- [x] 8.5 Shutdown warning names "a poll or device selection". Verify: `app.py`.
- [x] 8.6 Tests: dead `or True` assertion removed; click and scroll helpers use `QQuickItem.mapToScene`/`mapToItem`. Verify: the scroll test fails when the row's `ensureVisible` hook is removed (checked once, then restored).
- [x] 8.7 design.md D3, D5, D5b and Risks updated to the implemented approach. Verify: read design.md.
- [x] 8.8 **[MANUAL – owner]** Quick recheck of the visible changes: tracked row text (light and dark, connected and not connected), keyboard focus ring after a click. Verify: owner reports.

## Workflow follow-up

- Archive on the change's own branch before merge (project memory), then push into the open PR only after the owner says yes.
