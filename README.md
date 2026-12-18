# budbattery

A small Windows tray app that shows the battery level of your Bluetooth headphones and earbuds, and reminds you before they run out. The tray icon shows the level as a number, and a click opens a small popup with the details.

## What it does

- **Battery level in the tray**, as a number (for example `84`), for the headphones you choose.
- **Reminders before they run out**: a tone, a dialog or a Windows notification at the levels you set (a tone at 15% by default).
- **Only live values**: a disconnected device shows when it was last seen instead of a stale number.

## Requirements

- Windows 10 or 11, 64-bit. Windows 11 has not been verified on real hardware yet (see [Known limitations](#known-limitations)).
- Bluetooth headphones or earbuds that report their battery level to Windows. If Windows Settings shows a percentage for the device (Windows 10: Settings → Devices → Bluetooth & other devices; Windows 11: Settings → Bluetooth & devices), budbattery can show it.
- No admin rights.

## Installation

> **Warning: the exe is not signed.**
> `budbattery.exe` is not signed with a code-signing certificate. The first time you start it from a downloaded zip, Windows Defender SmartScreen shows "Windows protected your PC" and does not start it until you allow it. Microsoft Defender then scans the exe briefly. Later starts run without asking (seen on Windows 10). Other antivirus programs may still flag it.
>
> To allow it, either:
> - when SmartScreen shows "Windows protected your PC", click **More info**, then **Run anyway**; or
> - before extracting, right-click the zip, choose **Properties**, tick **Unblock** and click **OK**.
>
> If you want to avoid this, do not want to allow the exe in Defender, or do not trust a prebuilt exe, build budbattery yourself. See [Build it yourself](#build-it-yourself).

1. Download `budbattery-<version>-win64.zip` from the [Releases page](https://github.com/SmokeyRGB/budbattery/releases), or build it yourself (see [Build it yourself](#build-it-yourself)), which gives you the same zip.
2. Extract the zip to a folder you will keep, for example `%LOCALAPPDATA%\Programs\budbattery`. The zip holds one folder named `budbattery`.
3. Start `budbattery.exe` inside the extracted `budbattery` folder. No window opens. The app lives in the tray.
4. Find the icon in the tray. Windows may put it in the hidden-icons overflow (the `^` arrow). Drag it onto the taskbar to keep it visible, or turn it on under Settings → Personalization → Taskbar → Select which icons appear on the taskbar.
5. Click the icon, find your headphones in the list and choose "Track this device".
6. Optional: click the gear in the popup to open Settings and turn on "Start with Windows".

## Using budbattery

### Tray icon and tooltip

The icon shows the tracked device's level as a number. Other states (no level yet, disconnected, no device tracked, device not found, Bluetooth off) have their own look and a matching tooltip. The icon follows the Windows taskbar theme, not the app theme. Right-click it for the menu: "Open budbattery", "Settings" and "Quit".

### Popup

Click the tray icon. The top card shows the tracked device: name, battery level, a battery bar and "Updated 20 s ago". The list below shows every device Windows knows. Connected devices come first. Devices that are not connected are muted, show no bar and say when they were last seen. "Not connected" is collapsed while any device is connected.

### Reminders

A reminder is a battery level plus what to do at that level: play a tone, show a dialog, show a Windows notification, or any mix. A reminder fires once when the live level reaches or drops below its level, and is armed again when the level rises above it. It never fires from a stale or disconnected value.

Click the bell on the tracked device's card to open the Reminders window. There you add, edit and remove reminders, choose a tone, and add or delete your own tone files. The dialog's "Remind again" asks again after a number of minutes, or when the level has dropped further.

### Settings

Open Settings with the gear in the popup or from the tray menu.

- **Poll interval:** how often the battery is read (15, 30 or 60 s). Device changes are picked up at once either way.
- **Start with Windows:** starts budbattery quietly in the tray when you sign in. It is off by default.
- **Theme:** System, Light or Dark.

At the bottom of Settings, "Third-party licences" opens the list of third-party software the app includes.

## Updating

1. Quit budbattery from the tray menu ("Quit").
2. Replace the contents of the folder with the new version, in the same place.
3. Start `budbattery.exe` again.

If "Start with Windows" is on, it keeps working, because the path of the exe does not change.

## Removing

1. Open Settings and turn off "Start with Windows".
2. Quit budbattery from the tray menu.
3. Delete the app folder.

Settings, reminders and uploaded tones are kept in `%APPDATA%\budbattery`, and logs in `%LOCALAPPDATA%\budbattery`. Delete those two folders as well to remove everything.

Moving or deleting the app folder while "Start with Windows" is on leaves a startup entry that points to a file that no longer exists. Nothing shows at sign-in, and the toggle in a copy at another place may still read "on". Turn it off before you move or delete the folder. If you moved it already, open the moved copy, turn the toggle off and on again.

## Known limitations

- **Windows 11 with Smart App Control turned on blocks unsigned apps.** The prebuilt exe will not start there. A self-built exe is unsigned too, so it is blocked as well. budbattery has no workaround today. Code signing is planned.
- **Windows 11 is not verified on real hardware.** The tray icon, the transparent popup and the device change events have only been checked on Windows 10.
- **Battery data comes from Windows.** Many earbuds report in 10% steps.
- **Charging is not shown.** Earbuds disconnect while they sit in their case, so charging cannot be observed.

## Build it yourself

Prerequisites: Windows 10 or 11, [Git](https://git-scm.com/), Python 3.12 and [uv](https://docs.astral.sh/uv/).

```
git clone https://github.com/SmokeyRGB/budbattery.git
cd budbattery
uv sync --group build
uv run --group build python tools/build.py
```

`uv sync` downloads Python packages (PySide6, PyInstaller). The build itself runs on your machine, needs no admin rights and no network. It writes:

- `dist\budbattery\`, the app folder
- `dist\budbattery-<version>-win64.zip`, the same folder zipped

Then continue at step 3 of [Installation](#installation) with the folder you built (or extract the zip as in step 2).

A file you built yourself carries no download mark, so SmartScreen does not ask on your own machine. The exe is still unsigned, so antivirus software may still flag it, and Smart App Control on Windows 11 still blocks it.

## Development

Requires Windows, Python 3.12 and [uv](https://docs.astral.sh/uv/).

```
uv sync                      # project + dev tools (ruff, pytest)
uv sync --group spike        # also the WinRT packages used by the backend probe
uv run pytest                # tests (no Bluetooth hardware needed)
uv run python -m budbattery  # run the app from source (add --debug for debug logging)
uv run python -m budbattery.backend.probe [--redact] [--dump] [--watch N]
```

The probe lists every Bluetooth device Windows knows, grouped by MAC, with the battery value and each connected-state signal side by side. `--redact` swaps the MACs and names it recognises for placeholders (read the result before you paste it anywhere; it cannot recognise every form), `--dump` prints every property of every node, `--watch N` re-reads every N seconds and prints what changed (Ctrl+C to stop). It only reads; it changes nothing on the system.

The stack is Python with PySide6 (Qt): QML for the windows, Qt Widgets for the tray icon. Battery data is read directly from Windows device properties (`cfgmgr32`), without PowerShell.

## Project documents

- [ROADMAP.md](ROADMAP.md): planned features, one change per item
- [CLAUDE.md](CLAUDE.md): project constraints and decisions
- [adr/](adr/README.md): architecture decision records
- [design/](design/README.md): visual design reference

## Licence

budbattery is licensed under Apache-2.0, see [LICENSE](LICENSE).

The packaged app includes third-party software: Qt and PySide6 (LGPL-3.0), FFmpeg (LGPL-2.1 or later), Python and others. Their licences and sources are listed in `THIRD-PARTY-NOTICES.txt` in the app folder (in the repository: [packaging/THIRD-PARTY-NOTICES.txt](packaging/THIRD-PARTY-NOTICES.txt)). Licences of bundled fonts, icons and tones are in [assets/LICENSES.md](assets/LICENSES.md).
