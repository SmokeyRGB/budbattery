# Design: 06-device-selection

## Context

See proposal.md for motivation. Current state, all observed in the code:

- `DeviceService.track(mac)` validates the MAC, replaces the tracked set, saves `config.json` (with `fsync`) while holding the service lock, and returns the new `Snapshot` (`service.py:144`). `ConfigStore.save` never raises; it logs and returns `False` (`config.py:214`).
- `Poller` runs `service.poll()` on a worker thread and emits `snapshot` / `failed` (`poller.py`). `TrayController` and `PopupController` both listen to `snapshot`, so a snapshot from any source updates icon, tooltip, card and list.
- ADR 0021 forbids the UI thread from waiting on the service's disk write; the UI reads snapshots only from the poller's signal.
- `DeviceRow.qml` is read-only and has no focus handling (`activeFocusOnTab: false`). `PopupController.view` is a dict rebuilt on every snapshot and every second tick; the rows are a `Repeater` over a count, so delegates keep their identity while their data changes (`Popup.qml`).
- `RowView` already carries `mac` and `tracked`. The icons `radio_button_checked` / `radio_button_unchecked` and the `primaryContainer` token exist.
- The mock (`design/tray_popup/code.html`): whole row is a button with `aria-pressed`, radio indicator at the right edge after the percent, tracked row on `primary-container`, list heading "Track this device".

## Goals / Non-Goals

**Goals:**
- One click, Enter or Space on a row tracks that device, with the card, list, tray icon and tooltip updated at once.
- No change to service, config or backend; reuse `track()` and the existing snapshot path.
- Never block the UI thread on the config write.

**Non-Goals:**
- Untracking, multi-device selection, confirmation dialogs, undo.
- Selecting a device that is not in the list (S7's missing device has no row).
- Any change to which devices are listed or how they are grouped.

## Decisions

### D1. The whole row is the control (not a separate radio button)
The row becomes one button: `activeFocusOnTab`, `Keys.onReturnPressed/onEnterPressed/onSpacePressed`, a `MouseArea` over the full row, `Accessible.role: RadioButton`, `Accessible.checked`, `Accessible.name` = device name. The radio icon is a pure indicator.
- *Why:* matches the mock and gives a large click target; a separate 18 px icon would be a poor target.
- *Alternative:* a real `RadioButton` per row. Rejected: Qt Quick Controls styling would need re-theming for one use, and the whole-row target would still need a wrapper.
- Radio semantics (not toggle): activating the tracked row again does nothing, so there is no way to un-track by accident.

### D2. Selection identity is the MAC, not the row index
The delegate emits `Popup.track(row.mac)` using the `row` it currently renders. The `Repeater` model is a count and the data comes from `Popup.view.connectedRows[index]`, so a snapshot arriving between hover and click changes `row` in place. Reading `row.mac` at activation time (not at hover time) and using the `RowView.mac` of that same render keeps the click bound to what the user sees at the moment of the click. The controller also ignores a MAC that is not in its latest snapshot's device list (a device removed in the meantime), logging at debug.
- *Alternative:* index-based selection. Rejected: the list reorders between snapshots.

### D3. `track` runs on a worker, through the Poller
`Poller.track(mac)` starts a short daemon thread that calls `service.track(mac)` and emits `snapshot` with the result, like `_work` does for a poll. The `PopupController` gets a `trackRequested(str)` signal and a `track(mac)` slot for QML; `app.py` connects it to `poller.track`.
- *Why through the Poller:* it already owns the "work off the UI thread, then emit the snapshot" pattern and the shutdown rules (`_stopped`, `wait()` for running workers). Tracking must obey the same shutdown: no emit after stop, and `wait()` must also wait for a running track thread so `service.close()` does not race it.
- *Why not a direct UI-thread call:* `track()` holds the service lock during `fsync` (ADR 0021, and a poll worker holds the same lock while applying a scan).
- *Alternative:* a `QThreadPool` task in the popup controller. Rejected: a second place that must learn the shutdown rules; the Poller change is a few lines.
- Ordering with a running poll: `service.track` and `service.poll` serialise on the lock, so the *build* order is right: a poll that read its scan before the selection applies it after `track()` and builds with the new tracked MAC (task 2.2's test). The *emit* order is not: both threads emit after releasing the lock, so a poll snapshot built just before `track()` could reach the UI after the track snapshot and show the old device until the next poll (code review high, 2026-12-10). Fix: `Snapshot.seq`, a counter `DeviceService._publish` increments under the lock; workers hand snapshots to a Poller slot in the UI thread, which passes on only snapshots not older than the last one. One filter in the Poller instead of one in each consumer (tray, popup).
- Two quick selections: each track thread first joins the previous one, so `service.track()` runs in call order and the last selection wins. (Planned as one lock around `track()` and its emit; a lock does not fix the order in which waiting threads acquire it, so the join chain replaced it during apply.) `seq` also covers their emits.
- Repeated requests: a double click or a held key must not start one save per event. Auto-repeated key presses are ignored in QML, and `PopupController` remembers the MAC it last requested until a snapshot tracks it; a request equal to that pending MAC (or, with none pending, to the tracked MAC) is ignored.

### D4. Feedback before the snapshot comes back
The selected row's radio flips only when the snapshot arrives, no optimistic UI. The path is in-memory plus one `fsync`, normally well under 100 ms; an optimistic flip would need undo logic for a failed MAC check. If the check shows a visible delay, an optimistic state is a follow-up, not part of this change.

### D5. Row look: tokens only
Selected fill `Theme.color.primaryContainer`; hover fill `surfaceContainerLow`-class token as in `components/code.html`; focus ring from the ui-theme focus indicator (2 px `primary`, following the radius), drawn *inside* the row's bounds like the subgroup header's, because the list's Flickable clips anything outside. A key press shows the ring again after a mouse click (it was hidden until focus left). The border stays plain `outlineVariant` so it is not mistaken for selection or focus (ADR 0016). Text on the tracked row uses `onPrimaryContainer`, also when the device is not connected: muted `disconnected` text on the dark `primaryContainer` fill is about 3.6:1, below 4.5:1 (code review high). Untracked muted rows keep their muted colours. The radio indicator uses `outline` (empty) or `primary` (filled), also on muted rows, so a tracked disconnected device still reads as tracked.

### D5b. Accessibility
Rows are `Accessible.RadioButton` with the device name, a description (second line and percent), and press/toggle actions that select, so UI Automation clients (Narrator) can select a device. The same press action was added to the subgroup header and the icon button (same gap).

### D6. List heading and scrolling
"Track this device" is a heading above the list (`qsTr`, mock: `label-sm`, uppercase via the type token if it has one, otherwise as is). `listView.ensureVisible(item)` already scrolls a focused subgroup header into view; rows reuse it through `onActiveFocusChanged`.

### D7. No new capability, no new ADR
The behaviour is a modification of `tray-popup`. Tracking rules are already ADR 0005 and 0016, and the persistence lives in `device-service` / `app-config`. The only wording to record is "Track this device" in ADR 0016's list-label line, which already names it.

## Risks / Trade-offs

- [Track thread racing shutdown] → `Poller.wait()` also joins a running track thread; test with a slow fake service. The shutdown warning names both ("a poll or device selection is still running").
- [An older snapshot emitted after a newer one] → `Snapshot.seq` filter in the Poller (D3).
- [Row data changes under the pointer] → D2: MAC read at activation, unknown MAC ignored.
- [Whole-row click also triggers on a scroll drag] → use `onClicked` (not press) so a drag in the `Flickable` does not select; checked by a QML test that drags the scrolled list across a row. (A drag that ends inside the row of a list that does not scroll still clicks, as any button does.)
- [Config write fails, choice not persisted] → `ConfigStore` logs it (existing behaviour); the session keeps the choice. A visible warning is not part of this change.
- [BLE-only or renamed devices have several MACs/nodes] → the list is already grouped by MAC (ADR 0018), so one device is one row; nothing new here.
- [Windows 11 unverified] → nothing in this change is OS-specific.

## Open Questions

- **Untracking.** The owner's spec says an empty set means nothing tracked, but gives no way to get back to it from the UI. Assumed: not needed now (YAGNI, and a mis-click-safe radio list). If wanted, it is a separate change (e.g. a "Stop tracking" item in the card).
- **Optimistic radio flip** (D4): decided against until measured on the owner's machine.
