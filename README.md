# budbattery

A small Windows tray app that shows the battery level of your Bluetooth headphones and earbuds, and reminds you before they run out.

> **Status: planning.** Nothing is implemented yet. This README will grow as the app does.

## What it will do

- **Tray icon with the battery level.** The icon shows the level of your tracked device as a number (for example `84`), coloured by state: healthy, low, critical or disconnected.
- **Small popup.** Click the tray icon to see the tracked device's battery, how recently it was updated, and a list of all known Bluetooth devices, connected ones first. Pick the one to track. If nothing is connected or tracked yet, the popup tells you what to do.
- **Honest about stale data.** Windows keeps the last battery value of devices that have disconnected. budbattery shows live values only for connected devices, and marks the rest as "Disconnected · Last seen 3 h ago".
- **Reminders you set yourself.** Choose battery levels and what happens at each: a signal tone (pick one of five built-in tones or your own file), a modal dialog, or a Windows notification. By default you get a tone at 15%.
- **Later:** battery history and charts, an estimate of the time left per device, tracking several devices at once.

Runs on Windows 10 and 11. No admin rights needed.

## Planned stack

Python with PySide6 (Qt): QML for the windows, Qt Widgets for the tray icon. Battery data is read directly from Windows device properties (`cfgmgr32`), without PowerShell.

## Project documents

- [ROADMAP.md](ROADMAP.md): planned features, one change per item
- [CLAUDE.md](CLAUDE.md): project constraints and decisions
- [adr/](adr/README.md): architecture decision records
- [design/](design/README.md): visual design reference

## Development

Requires Windows, Python 3.12 and [uv](https://docs.astral.sh/uv/).

```
uv sync                      # project + dev tools (ruff, pytest)
uv sync --group spike        # also the WinRT packages used by the backend probe
uv run pytest                # tests (no Bluetooth hardware needed)
uv run python -m budbattery.backend.probe [--redact] [--dump] [--watch N]
```

The probe lists every Bluetooth device Windows knows, grouped by MAC, with the battery value and each connected-state signal side by side. `--redact` swaps the MACs and names it recognises for placeholders (read the result before you paste it anywhere; it cannot recognise every form), `--dump` prints every property of every node, `--watch N` re-reads every N seconds and prints what changed (Ctrl+C to stop). It only reads; it changes nothing on the system.

## Build and usage

TBD.

## License

See [LICENSE](LICENSE). Licences of bundled fonts, icons and sounds will be listed in [assets/LICENSES.md](assets/LICENSES.md).
