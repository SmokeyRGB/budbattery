# 0029: Packaging: one PyInstaller folder in a zip, unsigned

Status: Proposed (2026-12-17, change 11; accepted when the owner's checks in tasks group 6 pass)

Builds on [0010](0010-qml-ui-toolkit.md) (QML), [0013](0013-asset-licensing-and-tones.md) (asset licences), [0026](0026-reminder-handlers.md) (QtMultimedia tones) and [0028](0028-settings-and-autostart.md) (the Run value of a packaged exe).

## Context
Until change 11 the app ran only from source with uv. Earlier changes left four questions for packaging:
- the LGPL obligations of Qt, PySide6 and FFmpeg
- shipping the QML files as data
- the Run command of the packaged exe
- code signing under Windows 11's Smart App Control

The owner decided before the proposal (2026-12-17): PyInstaller, one folder, a zip, unsigned. During the change the owner also decided:
- follow FFmpeg's compliance checklist, including a mention in the app
- pin the Basic Qt Quick Controls style
- the exe icon (the tray tile in its dark variant with the headphones glyph)

## Decision
- **Build** (D1). PyInstaller 6 with a checked-in spec, `packaging/budbattery.spec`. The single command is `uv run --group build python tools/build.py`, which writes `dist/budbattery/` and `dist/budbattery-<version>-win64.zip`. PyInstaller is in the `build` dependency group only. It is GPL-2.0 with a bootloader exception, so the bootloader inside `budbattery.exe` may ship under any terms.
- **One folder, not one file** (D2). The Qt and FFmpeg DLLs stay separate, replaceable files (LGPL). Nothing is unpacked to `%TEMP%`, and the exe path stays fixed. The data destinations, `assets` and `budbattery/ui/qml`, match the lookups the code already had, so no app code changed for them.
- **Only the Qt parts the app uses** (D3). The spec filters PyInstaller's file lists:
  - an allowlist of Qt modules, QML modules and plugins
  - no `opengl32sw.dll`, no `tls` plugins, no OpenSSL picked up from the build machine's PATH; Python's own `libcrypto-3.dll` stays for `_hashlib`

  Measured: 243 MB and 3069 files unfiltered, 135 MB and 455 files filtered. The reason is the licence inventory, not size: a module that is not shipped needs no notice.
- **One Controls style** (D13). An unstyled `import QtQuick.Controls` picks "Windows" on Windows 10 and "FluentWinUI3" on Windows 11. The app now pins "Basic" before any QML loads (`ui/theme.py` `pin_controls_style()`), from source and packaged.
- **Licences** (D4, D11).
  - The folder ships the app's `LICENSE`, `THIRD-PARTY-NOTICES.txt` and `licenses/`: LGPL-3.0, GPL-3.0, LGPL-2.1, Python's licence copied at build time, the third-party texts from the inventory, and the FFmpeg build information.
  - The notices name each LGPL library with its version and source address, and say that its DLLs can be replaced.
  - Following FFmpeg's checklist, the Settings window shows "This software uses libraries from the FFmpeg project under the LGPLv2.1." and a "Third-party licences" link that opens the notices.
  - The build fails when the bundled PySide6 version differs from the one in the notices.
  - This is the owner's and the planner's reading of the licences, not legal advice.
- **Version resource** (D5). From `pyproject.toml` (first release `0.1.0`): FileDescription and ProductName "budbattery", no CompanyName. Task Manager's Startup tab shows "budbattery".
- **Bundle check and zip** (D6, D7). The build lists every required file: each asset, each QML file, the Qt platform, SVG and multimedia plugins, the FFmpeg DLLs, and the licence texts the notices name. It fails, writing no zip, when one is missing. The zip has one top-level `budbattery/` folder.
- **Exe icon** (D12). The tray tile in its dark variant with its green level bar, with the headphones glyph in place of the number. It is rendered at build time to a PNG-compressed `.ico` (16–256 px). It uses no new asset. The same drawing (`ui/app_icon.py`) is the window icon of every app window, so the taskbar buttons of the Settings and Reminders windows match the exe (change 11, design D14).
- **Unsigned** (D9). SmartScreen and possibly antivirus warn on first start. The README says how to allow it, and that anyone who does not want to should build the app themselves (D10). Windows 11 with Smart App Control on blocks the exe; code signing is a later change (`code-signing`).
- **Run value** (ADR 0028 D6 kept). The packaged exe writes its quoted path, and the value is not rewritten at start. Updating in place keeps it valid. The README says to turn "Start with Windows" off before moving or deleting the folder.

## Rejected
- Nuitka and `pyside6-deploy`: compile times, a C compiler, and a different frozen-detection mechanism (change 10 review).
- `--onefile`: unpacks at each start, makes LGPL relinking hard, and gets more antivirus false positives.
- An installer: not needed for one user; a zip is enough (YAGNI).
- Shipping everything PyInstaller collects, and a denylist of Qt modules: a larger licence inventory, and new modules would ship unnoticed.
- Dropping FFmpeg for Qt's Windows media backend: it reported all seven tones as invalid and found no length for the OGG tones (planner probe, 2026-12-17).
- Bundling the Windows, Fusion and Fluent Controls styles instead of pinning Basic: more files and notices, and Windows 10 and 11 would still differ.
- A licence viewer or About window in the app: the Settings link opens the notices file instead.
- Self-signed signing: Windows does not trust it, so it helps with neither SmartScreen nor Smart App Control.

## Consequences
- The prebuilt exe cannot run on Windows 11 with Smart App Control on, and neither can a self-built one, until code signing lands.
- Upgrading PySide6 breaks the build until the notices and the inventory are reviewed for the new version.
- The popup's device-list scroll bar uses the Basic style until `popup-cleanups` gives it the themed bar.
- Config, uploaded tones and logs stay in `%APPDATA%\budbattery` and `%LOCALAPPDATA%\budbattery`. Removing the folder does not remove them.

## Still unverified
- Windows 11: whether the filtered bundle runs (no machine), how Smart App Control behaves, and the tray and transparent windows.
- Whether Qt compiles every listed third-party component into the Windows build: the notices over-include where this is not known.
