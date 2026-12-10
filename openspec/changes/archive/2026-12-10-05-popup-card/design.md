# Design: 05-popup-card

## Status

- 2026-12-10: implemented on branch `feat/05-popup-card`, not yet committed. Tasks 1.x–9.2 are done.
- Owner checks: passed in five rounds (`validation.md`). Not checked on hardware: auto-hidden taskbar and other taskbar edges (unit tests only).
- Code review (high): five rounds, findings fixed with the owner's approval. The fifth round's nits are recorded as ROADMAP `popup-cleanups`.
- Decisions that moved during implementation are written into the Decisions below:
  - the pointer-based reopen guard replaces the spike's 300 ms timer
  - double-click handling
  - pinning to the taskbar
  - ADR 0023: no bar or percent for devices that are not connected
- Next: commit and PR after the owner says yes, archive in the same PR, then change 06.

## Context

- **Code today.** `app.run()` wires `DeviceService` → `Poller` (`snapshot`, `failed` signals) → `TrayController`. A left click is only logged (`TrayController._on_activated`). The menu is a native `QMenu` with "Quit" (change 04, design D7). `SingleInstance.activated` is emitted on a second start, but nothing is connected to it.
- **From change 00 (spike, approved 2026-12-09, `validation.md`).** `spikes/qt_popup/` proved the popup on Windows 10:
  - frameless, transparent `Window` (`Qt.Tool | FramelessWindowHint | NoDropShadowWindowHint | WindowStaysOnTopHint`)
  - shadow from a separate shape with `MultiEffect`, not a layer on the card (text blurs at 125/150%)
  - close sequence: fade the content to opacity 0, hide 100 ms later. `frameSwapped` did not reach QML.
  - 300 ms reopen guard
  - `popup_position()` for the four taskbar edges
  - first open becomes active about 400 ms after it is shown
- **From change 00 (shipped).** `Theme` (QML singleton `Budbattery.Theme`, app theme, live switch), `register_fonts()`, `tokens.level_status()`, 15 SVG icons in `assets/icons/`.
- **Service.** `Snapshot` gives `state`, `tracked`, `devices` (scan order, by MAC), `updated_at`, `error`, `error_since`. `DeviceEntry` gives `name`, `connected`, `battery`, `live`, `stale`, `tracked`, `last_seen`.
- **Inputs.** ADR 0016 (wording, subgroups, row style), `design/popup_states/`, `design/tray_popup/`, `design/components/`, `design/tray_menu/`. Owner answers of 2026-12-10, see proposal.md.

## Goals / Non-Goals

**Goals:**
- Every rule in `specs/tray-popup` and in the `tray-status` and `app-runtime` deltas.
- Testable without hardware: snapshot → popup content is a pure function, like `tray_look()` in change 04. QML only lays out what it is given.
- One wiring path in `app.run()`, so `tools/fake_tray.py` exercises the shipped popup.

**Non-Goals:**
- Selecting a device (06). The S3 hint keeps ADR 0016's "Pick a device from the list…" (D9).
- Device-type icons. The backend reports no device class, so every row uses `headphones`.
- Appearance setting, Settings window, configurable interval (10). `Theme.mode` stays `system`.
- `.ts` extraction. Strings use `QCoreApplication.translate` / `qsTr` with literal source text, as in 04.
- Popup on a non-primary screen's taskbar. The notification area is on the primary taskbar (04 design D6).

## Decisions

### D1. Modules

| Module | Holds | Why separate |
|---|---|---|
| `ui/popup_view.py` | `format_age()`, `PopupView` / `CardView` / `RowView` dataclasses, `popup_view(snapshot, *, failing, now, interval_s)` (pure, Qt-free except `QCoreApplication.translate`) | All logic that tests need, without QML. Mirrors `tray_look()`. |
| `ui/popup.py` | `popup_position()` (moved from the spike), `PopupController(QObject)`: owns the QML engine and window, the view as a `QVariantMap` property, the 1 s ticker, the reopen guard, `open()`/`toggle()`, `refresh`/`quit` slots | The Qt bridge; keeps `tray.py` and `app.py` small |
| `ui/qml/Popup.qml` + `Card.qml`, `DeviceRow.qml`, `SubgroupHeader.qml`, `BatteryBar.qml`, `IconButton.qml`, `Icon.qml` | Layout only, bound to `PopupController.view` and `Theme` | One component per mock element. `design/components/` defines their states. |
| `ui/text.py` | `fill(template, *args)`: one-pass `%1` substitution, moved from `tray.py`'s `_fill` | Shared by the tray tooltip and the popup view (DRY); a second copy would drift |
| `ui/tray_menu.py` | `TrayMenu(QMenu)`: token style, rounded frame, shadow, `set_light(bool)` | Widgets, per CLAUDE.md. Keeps paint code out of `tray.py`. |

Alternative: one `popup.py` with the view model inside. Rejected: the view tests would import the engine code. The view model is the most-tested part, and keeping it Qt-light keeps those tests fast.

### D2. Snapshot → view: one pure function

`popup_view(snapshot | None, *, failing: bool, now: datetime, interval_s: int) -> PopupView`:
- `kind`: `looking`, `error_only`, or `state`. `error_banner: str | None`, plus `error_detail` ("Showing the last reading from %1 ago.").
- `card`:
  - icon name, headline, hint, extra hint (S3 with nothing connected)
  - `percent_text` (`84%` or `""`), `level` (int | None), `status` (`tokens.level_status`)
  - `status_line`. In S6 it holds "Not connected · Last seen 3 h ago: 90%", "Not connected · Last seen: 90%" or "Not connected"; in S7 "Not found"; empty otherwise. In S6 and S7 the headline is the name alone, shortened with an ellipsis in QML, while the status line is never cut off. S6 has no hero percent (ADR 0023, owner, 2026-12-10, after the third code review). History: a `headline_detail` field was added during apply, then replaced by a single concatenated headline (review 1, finding 6). That headline could cut off the status when the name was long (review 3, finding 1).
  - `muted` (S6), `updated_text` ("Updated %1 ago", S1 only; S4 shows "Battery data may be outdated" instead)
- `connected_rows`, `not_connected_rows`: lists of `RowView` (name, secondary text, `percent_text`, level, status, muted, tracked). A not-connected row has an empty `percent_text`; its value appears only in the secondary text (ADR 0023). Each list is sorted by `name.casefold()`, then MAC, so the order is stable for equal names.
- `show_list` (false for S5, S8, `looking`, `error_only`), `any_connected`, `footer_text` ("Polling every %1 s").
- `failing` is true when `snapshot.error` is set or the poller emitted `failed` since the last snapshot (the same rule as `tray_look`).

Who writes which text:
- Snapshot-dependent text is built here with `QCoreApplication.translate("Popup", …)`, always called by that full name (see "Found in task 7.1"), and `%1` filled in one pass. `TrayMenu`, a Widgets class, uses `self.tr()` (review 3, finding 7). The fill function is `tray.py`'s `_fill`, moved to a shared helper (`ui/text.py`) so it is not duplicated.
- Static labels ("Connected", "Not connected", "Quit budbattery", "Refresh" for the accessible name) use `qsTr` in QML.

`format_age(seconds) -> str`: rounds down to whole `s` / `min` / `h` / `d` (spec "Relative times"). A negative age is clamped to 0. Both the card and the rows use it.

**Found in task 7.1:** `pyside6-lupdate` does not follow an alias such as `tr = QCoreApplication.translate`. It took the context name ("Popup", "Tray") as the source text, so 04's tray strings and the popup's strings were missing from the `.ts` file. The fix covers the whole defect class: every Python call is now written as `QCoreApplication.translate(...)` in `popup_view.py`, `tray.py` and `tray_menu.py`, and `tests/ui/test_translatable.py` fails on any new alias.

Alternative: compute in QML from raw snapshot fields. Rejected: the wording rules (ADR 0016, error look, S3 variants) would only be testable through a QML engine.

### D3. Controller ↔ QML

- `PopupController` exposes `view` (`QVariantMap`, `notify=viewChanged`) plus the slots `refresh()`, `quit()` and `dismissed()`. It is registered as a second singleton, `Budbattery.Popup`, next to `Theme`.
- Each time `on_snapshot`, `on_poll_failed` or the ticker fires, it rebuilds the view and emits `viewChanged`.
- The view's dataclasses convert to plain dicts and lists, so QML binds to `Popup.view.card.headline` and so on.
- **Repeaters bound to counts (changed after the code review).** The list's Repeaters use `connectedCount` and `notConnectedCount` as their models; these are notified only when a count changes. Each delegate reads its data from `Popup.view.connectedRows[index]` (or `notConnectedRows`). A tick then updates the row text without recreating the delegates, so the list's scroll position stays put. A first version had separate row properties, but rows that contain "Last seen 20 s" change every second and still reset the scroll (review finding 2).
- **Ticker.** A 1 s `QTimer` runs only while the window is visible, so the idle CPU stays near 0 (spike criterion 10). Snapshots still update the view while the popup is hidden, so an open shows current data at once.
- **Collapse state.** QML holds `notConnectedExpanded`. `open()` resets it from `view.anyConnected` (collapsed when any device is connected). Snapshots do not touch it (spec "Manual toggle survives a snapshot"). The "Connected" header toggles the same way and starts expanded.

### D4. Window lifecycle and position

- **Load once.** The engine loads `Popup.qml` once in `app.run()`, after the tray icon is shown (`QTimer.singleShot(0, …)`), so the icon is not delayed. The window stays hidden until the first open (spec "First open is as fast as later opens").
- **Show and close.** `show_at(x, y)`, `dismiss()`, the Esc `Shortcut`, `onActiveChanged → dismiss` and the 100 ms hide timer are carried over from the spike unchanged. Change 00 requires that close sequence.
- **Open.** `PopupController.open()` reads `tray.geometry()`, picks `screenAt(center)` or the primary screen, then calls `popup_position()` (moved unchanged, plus tests for the four edges, the empty geometry and clamping) and `show_at`. If the popup is already visible, `open()` does nothing.
- **Toggle.** `toggle()` closes when visible. Otherwise it opens, unless the popup was hidden less than `REOPEN_GUARD_S = 0.3` s ago.
- **Clicks.** `TrayController` gets an `on_open` callable for its left click and an `on_menu_open` callable for the "Open budbattery" item, which calls `open()`. Only `Trigger` calls `toggle()`. On Windows a double click sends `Trigger` and then `DoubleClick`, so reacting to both opened and closed the popup at once (first review, finding 1).
- **Double click keeps the popup (second review; confirmed by the owner on hardware).** The second mouse-down activates the taskbar, so the popup that the first click opened loses focus. A focus loss within Windows' double-click time after opening is therefore held back (`deferredDismiss`). If `DoubleClick` arrives in that time, the popup takes focus back (`keepOpen`). Otherwise it closes when the time runs out, so a real click elsewhere still closes it, at most about 0.5 s later.
- **Reopen guard by pointer position (fourth review).** When the popup loses focus, `focusLost()` checks whether the mouse pointer is over the tray icon and the primary mouse button is physically down (`GetAsyncKeyState`, which respects swapped buttons). If both hold, the loss came from pressing the icon, and the next tray click is ignored however long the button was held (expires after 2 s). A focus loss anywhere else, or with the pointer over the icon but without the primary button (a right-click for the menu, Alt+Tab, the Win key), sets no guard (fifth review), so clicking elsewhere and then quickly on the icon reopens the popup. Only when the icon's position is unknown does the 300 ms time guard apply, measured from the focus loss. Esc or a close by the app sets no guard. History: the guard was first 300 ms from the hide (spike), then limited to focus loss (second review). A press held longer than about 0.4 s still reopened the popup (fourth review), which no time-based guard can fix without also blocking a deliberate quick reopen.
- **One "has a position" test.** `has_position()` (wider and taller than 1 px) is shared by `popup.py` and `tray.py`. A 1×1 icon rect, as Windows may report while Explorer rebuilds the tray, counts as no position.
- **Foreground right only for budbattery.** The second start asks the running instance for its process ID (`pid?` → `pid N`), calls `AllowSetForegroundWindow(N)` and only then sends `activate`. If the reply can't be parsed, it falls back to `ASFW_ANY`.
- **Focus after a second start.** The second process calls `AllowSetForegroundWindow(ASFW_ANY)` before it sends "activate". Without that call, Windows may refuse the running instance's `requestActivate()`, and focus loss and Esc would not close the popup (review finding 3; the owner checks it on the real machine).
- **Already open.** `open()` on a visible popup that is not closing calls `keepOpen`, which takes the focus back. A second start or "Open budbattery" then focuses a popup that never got focus (fifth review).
- **Ages on open.** `open()` rebuilds the view first, so the shown ages and the height are current (review finding 5).
- **Taskbar side and auto-hide (second review).** `taskbar_side()` takes the side from the edge where the work area differs from the screen. When they are equal (taskbar set to hide automatically), it takes the screen edge nearest to the tray icon instead. In that case `effective_work_area()` cuts an estimated taskbar thickness from that side (twice the icon's distance to the edge, plus the icon's own size), so the popup stays clear of the taskbar while it shows. The estimate is used only when the icon lies fully on the screen and the thickness is between 0 and `MAX_TASKBAR_PX` (200 px). Otherwise the plain work area is used, for example when the taskbar is hidden at that moment or the icon sits in the overflow area (fifth review). With an unknown icon position, the popup uses the work-area corner on the taskbar's side.
- **Height.** The window height is the content's implicit height, capped at the work area height minus `2 × gutterSm`. The list sits in a `Flickable` with a scroll bar. Header, card and footer stay outside it.
- **Shutdown.** The engine is deleted before the `Theme` and `PopupController` objects (the spike's `del engine` note). `shutdown()` in `app.run()` hides the popup first.

### D5. Custom tray menu (Widgets)

- **Class.** `TrayMenu(QMenu)` with `FramelessWindowHint | NoDropShadowWindowHint` and `WA_TranslucentBackground`. A `gutterSm`-wide margin holds the shadow.
- **paintEvent.** Paints, from tokens:
  - the shadow as a few rounded rectangles of falling alpha
  - the rounded surface (`radius.md`) with a 1 px `outlineVariant` border
  - then the items through the base class
- **Items.** A stylesheet generated from tokens: item padding (`gutter-xs` vertical, `gutter-md` horizontal) and the `label-lg` font (both reduced after the owner's round-1 check, where the menu was "a bit too big"), `onSurface` text, a hover/selected background of `surfaceContainerHigh`, `QMenu::indicator` and the icon column at width 0, and a separator in `outlineVariant`. A stylesheet switches the whole menu to stylesheet rendering. Change 04 rejected that only because it could not colour one item; the whole menu is now custom, so the reason no longer applies.
- **Keyboard focus.** The item selected with the arrow keys uses the same look as hover (`surfaceContainerHigh`), as in native menus. Changed during apply: the planned 2 px focus-ring accent was dropped, because a `QMenu` stylesheet cannot tell keyboard selection from hover, so the accent would also appear on hover. The owner judges it in check 8.4.
- **Theme.** `set_light(light)` rebuilds the stylesheet from `tokens.LIGHT` or `tokens.DARK`. `TrayController._apply_theme()` and its constructor call it with the taskbar flag (owner, 2026-12-10). A change applies on the next open (spec).
- **Why it is still a `QMenu`.** `QSystemTrayIcon.setContextMenu` positions it, handles the tray's foreground rules, closes it on a click elsewhere, and provides keyboard navigation. A QML menu window would have to rebuild all four.

Alternative: a second frameless QML window, styled like the popup. Rejected for the reasons above, and because CLAUDE.md keeps the tray menu in Widgets.

### D6. Poll now without a follow-up

`Poller.poll_now()` starts a poll at once, or sets `_pending` when one is running, and does not start the 5 s follow-up. `request_poll()` (device change) keeps its follow-up. Both share one private helper, so the busy/pending rule exists once. The debug log reason is "refresh".

Alternative: Refresh calls `request_poll()`. Rejected: it logs the wrong reason and polls a second time 5 s later for no reason.

### D7. Wiring in `app.run()`

- `families = register_fonts()`, then `Theme(families)`, `register_theme`, `PopupController(...)`, register the singleton, load the QML.
- Connections:
  - `poller.snapshot` → `tray.on_snapshot` and `popup.on_snapshot`
  - `poller.failed` → both controllers
  - `instance.activated` → `popup.open`
  - popup Refresh → `poller.poll_now`
  - popup Quit → `app.quit`
- `max(1, round(poll_interval_ms / 1000))` feeds the footer, so no interval reads "0 s" (review 2).
- **Shutdown.** `shutdown()` closes the popup. After `exec()` returns, `popup.stop()` stops its timers and drops the window reference before the engine goes. The `Theme` and the controller stay referenced by the singleton factories until the next `register_*` call (review 3, finding 6).
- **Singleton registration (decided during apply).** `qmlRegisterSingletonInstance` binds one instance per process and cannot be replaced, but `run()` can be called several times in one process (the tests do this). `register_theme()` and `register_popup()` therefore register a factory once (`qmlRegisterSingletonType`). The factory returns the object set by the latest call and gives it C++ ownership, so destroying an engine never deletes the Python-owned `Theme` or controller.
- `run()` gets no new parameter. The fake runner and the tests pass `poll_interval_ms` as today.

### D8. QML details

- **Icons.** `Icon.qml`: an `Image` of `assets/icons/<name>.svg` at its device-pixel size, coloured with `MultiEffect.colorization`, as in the spike's `HeroCard.qml`. The spike checked icons at 125/150% (criterion 8).
- **Battery bar.** `BatteryBar.qml`:
  - filled in the status colour (`healthy` / `warning` / `critical`) by level
  - not drawn for a device that is not connected (rows and the S6 card). Changed in the owner's round-2 check (2026-12-10): the planned hollow dashed outline "looks weird", so it was removed.
  - empty track when the level is `None`
  - width animates with `Theme.motion.barEase`
- **Numbers.** Percent and time text use `tnum` (`Theme.type.*.tabular`).
- **Focus.** Every focusable item draws the focus ring from `Theme.focus` only on `activeFocus` with keyboard focus reason, as in the spike's `Toggle.qml`.
- **Tab order.** Refresh → "Connected" header → "Not connected" header → Quit. Rows are not focusable (read-only).

### D8b. Fixed sizes are tokens (after the code review)

The popup's and menu's fixed sizes and shadow values are in `tokens.SIZES`, `SHADOW_COLOUR` and `MENU_SHADOW_ALPHA`, documented in `design/budbattery_design_system.md` and exposed to QML as `Theme.size` and `Theme.shadowColor`. The values are the same as before (review finding 7, owner, 2026-12-10). `tests/ui/test_no_literal_sizes.py` fails on a new size literal other than 0 or 1 in the popup's QML. One gap remains: the design system document's elevation text gives 16 px for the dark shadow, while the popup uses 12 px in both themes (unchanged from the approved spike).

### D9. Wording without new ADR text where possible

- **Used as written:** ADR 0016 wording, "Tracked in tray" and "Connected" (from `design/popup_states/`), "No devices connected" (mock S3b), "Polling every %1 s" and "Quit budbattery" (`tray_popup` mock).
- **New: "Not connected" as a row's second line** for a device with no known value. This case is not in ADR 0016 or the mocks. It is recorded as an amendment to ADR 0016 (task 7.2).
- **New: the error look before any successful scan** shows only "Can't read Bluetooth devices right now" (no detail line). This is also recorded in the ADR 0016 amendment.
- **Kept: "Pick a device from the list…" in S3,** although the list gets its selector only in 06, the next change. Until then the owner tracks a device in `config.json` (04 design D10). Alternative: a temporary hint. Rejected because it would be translated text that lives for one change.
- **Relative-time units** `s` / `min` / `h` / `d`. The `tray_popup` mock's "14 m" is the older form; `popup_states` uses "2 min".

### D10. Tests

- **`tests/ui/test_popup_view.py`** (no QML):
  - every state, both S3 variants, both S6 variants, looking, error with and without an earlier success, poll failure, recovery
  - grouping, sorting, the row texts, `show_list`, footer
  - `format_age` boundaries and a future time
- **`tests/ui/test_popup_position.py`:** the four edges, empty geometry, clamping, and a popup taller than the work area.
- **`tests/ui/test_popup_qml.py`** (offscreen `qapp`):
  - each fixture view loads in light and dark with no QML warnings
  - `open()` → visible; `dismiss()` → hidden after the delay; reopen guard
  - the ticker runs only while visible
  - collapse reset on open, and kept across snapshots
- **`tests/ui/test_tray_menu.py`:**
  - item order and texts, separator, no checkable items
  - `set_light` swaps the palette
  - "Open budbattery" calls `on_open`; "Quit" calls quit
- **`test_tray_controller.py`:** left click and double click call `toggle`.
- **`test_poller.py`:** `poll_now` (no follow-up, queued while busy).
- **`test_app.py`:** a second start opens the popup.
- **`test_no_literal_colours.py`:** keeps scanning `src/**/*.qml`. Its `spikes/` branch stays (it still covers `spikes/device_events`).

Offscreen rendering cannot show flicker, the shadow, corners or real focus behaviour. Those are the owner's hardware checks (tasks section 8).

### D11. Fake runner

`tools/fake_tray.py` gets the popup through `app.run()` with no extra code. Its script gains:
- one step with 12 not-connected devices (scroll, collapse)
- one step where a not-connected device has no value

`--open` opens the popup at start, so the owner can watch the states cycle.

## Risks / Trade-offs

- [Translucent `QMenu` on Windows 10 shows black or square corners, or the shadow margin catches clicks] → Owner check 8.4 in the real tray. Fallback (function first): a square menu with a 1 px border and no shadow, keeping the token colours and no check-mark column. Recorded in validation.md if used.
- [Stylesheet `QMenu` loses Windows' native keyboard accelerators or the menu animation] → Arrow keys, Enter and Esc are Qt's own `QMenu` handling and are tested; the owner checks them in 8.4.
- [The reopen guard and focus loss race on a slow machine (click on the icon while open → hide by focus loss → `Trigger` reopens)] → Resolved by the pointer-based guard (Decisions, fourth and fifth review). The 300 ms timer is only the fallback when the icon's position is unknown. The owner's slow-click check passed (validation round 5).
- [Loading QML at start makes startup slower or uses more memory] → Deferred by one event-loop turn, after the tray icon. The owner checks start time and memory in 8.1 against 04's baseline. If it is noticeable, load on first open instead and accept the first-open delay.
- [Snapshot strings built in Python while static labels sit in QML: two translation contexts] → Both are extracted by `pyside6-lupdate`. The `Popup` context is shared by name.
- [S3 hint promises a picker that only arrives in 06] → Accepted for one change (D9). 06 is next.
- [A layer-based icon colourisation blurs at fractional scaling] → Only icons use a layer; text never does (spike lesson). The owner checks it at 125/150% in 8.2.
- [Many known devices make the popup tall] → Capped height with a scrolling list (spec "Fits on the screen").
- [Ticking text changes width] → `tnum` digits. The "s" → "min" switch changes the width once a minute, which is acceptable.

## Migration Plan

- `spikes/qt_popup/` is deleted after its code has moved (task 6.1). No user data changes; `config.json` is untouched.
- **Rollback:** revert the PR. 04's native menu and click-does-nothing come back.
- **Docs:**
  - `ROADMAP.md` Status
  - `design/README.md` (tray-menu row: shipped by 05)
  - CLAUDE.md layout comment ("qt_popup/, deleted by 05")
  - ADR 0016 amendment (D9)

## Open Questions

- ~~Exact shadow strength and corner radius of the custom menu.~~ Resolved: the owner accepted the menu in the real tray in rounds 1 and 2. Its size was reduced in round 1 (font `label-lg`, smaller padding); the values sit in tokens.
