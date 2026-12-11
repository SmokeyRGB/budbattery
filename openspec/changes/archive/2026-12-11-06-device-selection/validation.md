# Validation: 06-device-selection

Owner checks on the owner's Windows 10 machine, 2026-12-10. The owner reported "7.1-7.4 verified" without further detail; no per-check notes or findings were given.

| Task | Check | Result |
|---|---|---|
| 7.1 | Select a connected and a disconnected device in the real popup, light and dark; card, list, tray icon and tooltip change within a second; popup stays open | Verified |
| 7.2 | Restart the app; the choice persists | Verified |
| 7.3 | Keyboard: Tab to a row, Enter and Space select, focus ring visible, list scrolls | Verified |
| 7.4 | Tracked device removed in Windows: S7 card, selecting another device replaces it | Verified |

Not checked on hardware: Windows 11, a failed config write during a selection (unit-level only), the app quitting while a selection is being saved (covered by the `Poller.wait()` unit test, not run through the app).

Automated: `uv run pytest` (738 passed), `ruff check`, `ruff format --check` all clean at the time of the checks.

## After the code review fixes (task 8.8)

Owner recheck, 2026-12-10: tracked row text colour (light and dark, connected and not connected) and the focus ring after a click. Result: verified. Automated after the fixes: `uv run pytest` 749 passed, `ruff check` and `ruff format --check` clean.
