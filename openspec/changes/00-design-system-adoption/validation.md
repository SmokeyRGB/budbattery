# Validation: 00-design-system-adoption

Results of the owner's checks on the owner's Windows 10 machine (build 19045). Dates and times are Berlin time.

## Environment

- PySide6 6.12.1 (task 1.2).
- Taskbar reference colours measured 2026-12-09 at 100% scaling, accent colour and transparency off: light `#EEEEEE`, dark `#101010` (task 3.1).
- Tabular numerals work offscreen (task 4.2): Plus Jakarta Sans 44 px bold, `11%` and `88%` are 82 and 102 px wide without `tnum`, both 98 px with it. The D4 three-family fallback is not needed. (These are offscreen `QFontMetrics` widths in whole pixels; the spike's 94.0625 under criterion 4 is QML `TextMetrics.advanceWidth` on the windows platform, a different measurement. Both show equal widths.)

## Tray icon

Status: approved (task 5.4), see point 4.

1. First candidate sheet (filled status tiles, bare digits, outline-only and bare glyphs), 2026-12-09: rejected by the owner as inconsistent. The owner supplied a reference sheet: one rounded tile with a 1 px border for every variant, tinted fill per status, and a level bar. Design D6 and the tray-icon spec were updated to it.
2. Rendering fixes found while building the sheets on the windows platform:
   - ClearType put colour fringes on the digits. Digits are now drawn through a greyscale alpha mask with a gamma lift. 0 fringe pixels remain across all candidates, levels, sizes and themes.
   - Offscreen Qt has no system fonts, so the tests register Segoe UI themselves, and the render tool uses the windows platform.
3. Owner's choices on the reference-design sheets, 2026-12-09:
   - Digit font: Segoe UI.
   - Level bar: at every size, including 16 px.
   - Borders: dashed at every size (not only from 24 px).
   - `100`: condensed (digit height 7/12/14/21 px at 16/20/24/32, against 6/9/12/16 when shrunk). This makes the approved style `segoe-condense`.
   - Defect found: at 16 px the `5` touched the border and `100` sat off-centre, because fitting used font metrics, not the drawn ink. Fixed by fitting and centring on the drawn ink, with at least 1 px between ink and border; 0 violations on the windows platform across all candidates, texts 0–100 and sizes.
4. Real-tray check with `tools/tray_icon_demo.py`, 2026-12-09: the owner reports "looks fine in the tray, critical is visible". The owner did not list the scaling levels or taskbar colours checked one by one. The demo's geometry print was not needed: the spike (6.1) reads `QSystemTrayIcon.geometry()` itself.

5. After approval the owner saw the 16 px `84` sitting left of centre in the real tray. Cause: one faint edge pixel of the `4` (alpha raised by the gamma lift) counted as ink, and the 11 px width rounded left in the 12 px box. Fix: centre on visible ink (alpha ≥ 128) while all ink stays inside the box. The 16 px `84` is now centred exactly (visible ink centre 8.0 = box centre). 0 cases of ink outside the box on the windows platform across sizes and texts 0–100 and `–`. `design/tray_icon/approved.png` was regenerated.

Status: approved by the owner on 2026-12-09. Approved style: Segoe UI digits, condensed `100`, level bar at every size, dashed borders at every size (`segoe-condense`).

## QML popup spike (task 6.2, design D8)

Checked by the owner on Windows 10 (build 19045) with PySide6 6.12.1 on 2026-12-09, using `spikes/qt_popup/main.py`. Required criteria are 1, 2, 5, 6 and 7.

| # | Criterion | Result | Owner's observation |
|---|---|---|---|
| 1 | No black or opaque corners, no flicker on open and close (required) | pass after fix | First run: "No black or square corners BUT it flickers when opening." After the fix below: "no flicker anymore". |
| 2 | Shadow visible over light and dark content (required) | pass | "It is visible on both backgrounds" |
| 3 | Popup next to the tray icon, taskbar at the bottom | pass | "Yes it does". Other taskbar edges were not checked. |
| 4 | `11%` and `88%` have equal widths | pass | Printed by the spike: both `advanceWidth=94.0625`. |
| 5 | App theme follows Windows live, light to dark and back (required) | pass | "Works" |
| 6 | Closes on focus loss and Esc, reopens on the next tray click (required) | pass | "Works" |
| 7 | Tab reaches the toggle, focus ring shown (required) | pass | "Works" |
| 8 | Text and icons sharp at 100%, 125% and 150% | pass | "Works" |
| 9 | Open animation (180 ms fade plus 6 px slide) runs smoothly | pass after fix | First run: not checkable because of the flicker. After the fix: "9 works too". |
| 10 | Idle CPU about 0% with the popup hidden | pass | "Yes" |

Flicker fix (criterion 1):
- Screen captures at about 15 ms per frame did not show the flicker, so the cause below is inferred, not observed. A single stale frame can fall between two captures.
- Cause: the popup was hidden while still fully opaque, so its last opaque frame stayed in the window's buffer. Windows can show that frame for an instant on the next show, before the fade starts at opacity 0.
- Fix in `Popup.qml`: every close path (focus loss, Esc, tray click) goes through `dismiss()`, which sets the content to opacity 0 and hides the window 100 ms later. A tray click during those 100 ms does nothing; a new open cancels the pending hide.
- Hiding on the window's `frameSwapped` signal was tried first. The QML handler never ran (the fallback timer always did the hiding), so a fixed delay is used. The production popup (change 05) must keep this close sequence.

Fallbacks:
- D3 theme fallback (`AppsUseLightTheme`): not needed. `styleHints().colorScheme()` reports and updates the Windows app theme live (criterion 5).
- D4 `tnum` fallback (third font family): not needed (see Environment and criterion 4).
- The Widgets fallback for the popup is not needed: all required criteria pass, so ADR 0010 is Accepted (task 6.3).

Noted for change 05: on the first open, the window becomes active about 400 ms after it becomes visible (`--trace`: visible at 313 ms, active at 703 ms). On a second open both happen in the same millisecond. The first-open delay is likely the first scene setup (fonts, shaders, effects); 05 can create the window hidden at start-up if this is noticeable.

## Screens (task 7.7)

Owner review of `popup_states`, `tray_popup`, `components` and `tray_menu` in a browser, 2026-12-09. Change requests and decisions:

1. Light `warning` more saturated. The owner's pick `#FF7700` fails legibility (text on white 2.66, needs 4.5; tray border on the light taskbar 2.29, needs 3). The owner chose `#C25700` (text on white 4.51, tray border 3.89). Changed in `tokens.py`, the design document and every mock config; `design/tray_icon/approved.png` was re-rendered (it matches a fresh render). Dark `warning` is unchanged.
2. Tray menu: the last item reads "Quit" in the `error` colour (owner's screenshot). Recorded in design D11 and task 7.4. A per-item colour in a native `QMenu` needs custom item painting in change 04.
3. Device list under every state except S5, S8 and "Looking for devices…" (accepted). Added to S2, S6a, S6b, S7 and the backend-error state; recorded in ADR 0016.
4. Backend-error tooltip: `{name} — {percent} · can't update` (accepted). Recorded in ADR 0016.
5. Wording "Looking for devices…", "Can't read Bluetooth devices right now" and "Showing the last reading from {time} ago." accepted as proposed.

Status: approved by the owner on 2026-12-09 after the changes above.

Icons (task 7.5): the approved mocks use 15 Material Symbols icons besides the preview-only `contrast`, `wifi` and `volume_up`. The 12 missing ones were exported from the same pinned commit as task 2.3 (Outlined, 24 px) and recorded in `assets/LICENSES.md` (Apache-2.0).
