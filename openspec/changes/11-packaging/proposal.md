# Proposal: 11-packaging

## Why

budbattery runs only from source: it needs uv, a `.venv` and the repo, and "Start with Windows" points into that `.venv` (ADR 0028). Change 11 (ROADMAP row 11) turns the app into a program that runs on a Windows machine without Python. It also settles three things earlier changes left open:
- the LGPL obligations of the bundled Qt (PySide6) and FFmpeg libraries (ROADMAP hazards, changes 05 and 08)
- the Run command of the packaged exe (ADR 0028)
- code signing under Windows 11's Smart App Control (ADR 0028)

The owner decided on 2026-12-17 (questions before this proposal):
- **PyInstaller** builds the exe. `theme.assets_dir()` and `autostart.current_command()` already detect a PyInstaller build (`sys.frozen`, `sys._MEIPASS`), so the Nuitka detection gap from change 10's review does not arise.
- **One folder** (`--onedir`), not `--onefile`. The Qt and FFmpeg DLLs stay separate files that a user can replace (LGPL). Nothing is unpacked to `%TEMP%` at each start, and the exe path stays fixed for the Run value.
- **A zip of that folder** is the distribution. There is no installer.
- **Unsigned.** SmartScreen's first-run warning is documented. On Windows 11 with Smart App Control on, the exe is blocked; that is recorded as a known limitation, and signing becomes its own later change.

## What Changes

- **Build script** `tools/build.py`, run as `uv run --group build python tools/build.py`. It:
  - runs PyInstaller in one-folder, windowed mode (no console)
  - writes `dist/budbattery/` with `budbattery.exe`, the assets (fonts, icons, tones) and the QML files at the paths the code already looks up
  - writes a Windows version resource, so Task Manager and Explorer name the app "budbattery"
  - copies the third-party licence texts and a notices file into the folder
  - checks the folder's contents and fails the build when something required is missing
  - zips the folder as `dist/budbattery-<version>-win64.zip`
- **Version:** `pyproject.toml` goes from `0.0.0` to `0.1.0`. The exe's version resource and the zip name come from it.
- **Third-party licences:** the folder ships the app's own `LICENSE` (Apache-2.0) and a `licenses/` folder. It holds the LGPL-3.0 and GPL-3.0 texts (Qt, PySide6, Shiboken), the FFmpeg licence, Python's licence and the notices of the bundled third-party components. `THIRD-PARTY-NOTICES.txt` says:
  - which libraries are under the LGPL
  - that they are the replaceable DLLs in the folder
  - where their exact source releases are published

  The PySide6 wheels name LGPL-3.0 in their metadata but ship only `LicenseRef-Qt-Commercial.txt`, so the build has to supply these texts itself (design D4).
- **FFmpeg compliance (owner, 2026-12-17).** The build follows FFmpeg's own checklist (https://ffmpeg.org/legal.html):
  - the notices name FFmpeg's version and link its exact source release
  - a text file in `licenses/` says how the bundled FFmpeg was built (Qt's build configuration)
  - the app itself shows the sentence "This software uses libraries from the FFmpeg project under the LGPLv2.1." through a "Third-party licences" entry at the bottom of the Settings window; the entry opens `THIRD-PARTY-NOTICES.txt`
- **Exe icon (owner, 2026-12-17):** the tray icon's tile with its green level bar, with the headphones glyph in place of the number. It is generated at build time as a multi-size `.ico`.
- **Dependencies:** a `build` dependency group with PyInstaller. It is a build tool; its bootloader ships inside the exe under PyInstaller's bootloader exception (design D1).
- **README as user documentation** (owner, 2026-12-17). The README is rewritten for people who use the app, not only for developers. The outdated "Status: planning" note and the "What it will do" list go. It explains:
  - what the app does
  - how to install it: download the zip, extract it, start `budbattery.exe`, optionally turn on "Start with Windows"
  - a clear warning: the exe is not signed, so Windows Defender (SmartScreen, possibly antivirus) will probably flag or block it. Anyone who wants to avoid that, does not want to allow the exe in Defender, or does not trust a prebuilt exe should build the program themselves; the README gives the steps.
  - how to update and remove it, and where settings, tones and logs stay
  - the Smart App Control limitation on Windows 11, and turning "Start with Windows" off before moving or deleting the folder

  Developer content (tests, probe) moves to a "Development" section below the user part.
- **Docs:** ADR 0029 (packaging), ROADMAP.md status, hazards and a new `code-signing` item under "Later", and CLAUDE.md (layout, build, packaging).
- **Owner checks on Windows 10:** the unzipped app in a fresh folder. Tray, popup, Settings, Reminders, tones (including OGG and FLAC through FFmpeg), toast, custom tone upload, single instance, no console window, "Start with Windows" from the exe with a real sign-out and sign-in, the Task Manager name, logs and config.

Out of scope:
- code signing (later change `code-signing`)
- an installer, a Start menu entry, an uninstaller, auto-update
- Nuitka and `--onefile`
- `missing-enumerator-tolerance` (ROADMAP "Later"; it says it "should land before packaging"). It is a backend fix with its own change. The owner decides whether it lands before the first zip is shared beyond the owner's machine.
- rewriting a stale Run value after the folder moved (ADR 0028 D6 stays)
- an About window; the licence entry in Settings opens the notices file and is not a licence viewer
- CI builds

## Capabilities

### New Capabilities
- `packaging`: the distributable build. What the folder and the zip contain, the build command, the version resource, the third-party licence texts and notices, the bundle check, and what a user needs to run, update and remove it.

### Modified Capabilities
- `app-runtime`: "Start without a window" names the packaged `budbattery.exe` (no console window, only the tray icon) instead of "later the packaged exe".
- `ui-theme`: added "One Controls style on every Windows version" (Basic, pinned by the app; design D13, owner 2026-12-17).
- `app-settings`: "Settings window content" adds the licences entry at the bottom; a new requirement covers what the entry shows and opens.

The `autostart` spec already requires "Packaged: the quoted path of the executable"; this change verifies it on the built exe and does not change it.

## Impact

- New files:
  - `tools/build.py` (build, bundle check, zip; pure helpers unit-tested)
  - `packaging/licenses/` (licence texts that ship with the build), `packaging/THIRD-PARTY-NOTICES.txt`
  - `tests/test_build.py`
- Changed files:
  - `pyproject.toml` (version `0.1.0`, `build` dependency group)
  - `uv.lock`
  - `README.md`
  - `CLAUDE.md`, `ROADMAP.md`, `adr/0029-packaging.md`, `adr/README.md`
- App code: the licences entry in `ui/settings_window.py` and `ui/qml/SettingsWindow.qml`. The QML lookup and `assets_dir()` worked unchanged in the spike build (task 2.2).
- Dependencies: PyInstaller in the `build` group only. Runtime dependencies are unchanged.
- Hardware and machine checks: owner only (Windows 10). Windows 11 stays unverified (no machine).
