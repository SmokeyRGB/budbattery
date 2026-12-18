# Design: 11-packaging

## Status

- 2026-12-17: proposed. Owner answers before the proposal: PyInstaller, one folder (`--onedir`), a zip as the only distribution, unsigned with the limits documented. Waiting for the owner's approval of proposal, specs, design and tasks before any code (CLAUDE.md).
- 2026-12-17: owner added during planning: the README becomes user documentation, with installation, a warning that the unsigned exe will probably be flagged by Windows Defender/SmartScreen, and building it yourself as the way to avoid that (D10, spec packaging "Unsigned build warning and build-it-yourself path").
- 2026-12-17: gate 1.2: the owner started `/opsx:apply` on the presented artifacts without changes, taken as approval; subagents for separable tasks (owner). Task 1.1: PR #16 merged (`68e5109`, 13:04 Berlin); `feat/11-packaging` created from `origin/main` (upstream unset so a push cannot target main); `openspec validate 11-packaging --strict` passes.
- 2026-12-17: task 2.1 by Sonnet subagent A, reviewed by the planner: PyInstaller 6.22.3 (pyinstaller-hooks-contrib 2026.11) in the `build` group; `packaging/budbattery.spec` without filters; `!packaging/budbattery.spec` in `.gitignore`. Unfiltered build in about 78 s: 243 MB, 3069 files (planner: `du -sh` 243M, 3069 files). `_internal/assets` (45 files) and `_internal/budbattery/ui/qml` (19 files) match the repo. Qt DLLs land flat in `_internal/PySide6/`, plugins in `_internal/PySide6/plugins/`, QML in `_internal/PySide6/qml/`. Unused parts collected: Qt3D, Quick3D, Charts, DataVisualization, Graphs, Location, VirtualKeyboard, WebView, Sql, Test, RemoteObjects, Scxml, Sensors, TextToSpeech, all eight Controls styles, Labs, `qmltooling`, `opengl32sw.dll`. `_internal/` also holds OpenSSL (`libcrypto-3*`, `libssl-3*`, from Python's `_ssl`/`_hashlib` and Qt's `tls` plugin), `libffi-8.dll` and the MSVC runtime. `warn-budbattery.txt`: no PySide6 or budbattery entries.
- 2026-12-17: task 4.1 code by Sonnet subagent B, reviewed by the planner: `tools/build.py` and `tests/test_build.py` (15 tests). Planner fixes: PyInstaller reports errors as `SystemExit`, which `_step` did not catch, so the failing step was not named (now `run_pyinstaller` turns a non-zero exit into `BuildError`); a zip from an earlier run survived a failed build (now deleted right after the version is read). Two tests added; 17 passed, ruff clean. 4.1 stays open until the spec reads the version resource and the real build runs.
- 2026-12-17: gate 5.1 sheet by Sonnet subagent C (`tools/render_app_icon.py`, `build/app-icon-candidates.png`), checked by the planner. The candidates were A (navy tile with headphones), B (light tile with border) and C (the tray tile showing 84). Owner decision: **the tray tile with its green level bar, with the headphones glyph in place of the number** (D12).
- 2026-12-17: task 2.2 by the planner on the unfiltered build, isolated from the owner's data (`APPDATA` and `LOCALAPPDATA` pointed at the session scratchpad; the single-instance name follows the lock path, so it cannot reach the owner's running instance): `budbattery.exe --debug` ran for 15 s, then was stopped by its PID. The log shows FFmpeg 9.0.2 loaded and polls running, with no warning, error, QML or font message. Popup.qml loads at start, so its lookup works frozen; `assets_dir()` works (fonts and the tone player found their folders). The Reminders, Settings and reminder dialog QML load only when opened: owner check 6.2.
- 2026-12-17: Haiku research (Qt "Licenses Used in Qt" and ffmpeg.org/legal.html, read through WebFetch summaries, so approximate) found about 15 distinct licences in the Qt modules used (for example FreeType FTL, libpng, IJG, Unicode, MIT, BSD-3-Clause, zlib, Apache-2.0, MPL-2.0 for the Public Suffix List in Qt Network). FFmpeg's checklist asks for: the source, a text file on how it was compiled, and a mention "This software uses libraries from the FFmpeg project under the LGPLv2.1" in the program's about box. Planner probe: Qt's Windows media backend (`QT_MEDIA_BACKEND=windows`) reports `InvalidMedia` for all seven tones and duration 0 for the OGG tones; FFmpeg loads all seven. FFmpeg stays.
- 2026-12-17: owner decision: **follow FFmpeg's checklist**: source links and the build configuration in the notices, plus a "Third-party licences" entry in the Settings window with the FFmpeg sentence (D4, D11; spec app-settings). This resolves O2 (links to the exact source releases).
- 2026-12-17: task 2.3 by Sonnet subagent D, reviewed by the planner. Filtered build: 134 MB, 454 files (unfiltered 243 MB, 3069). The first isolated run failed to load the popup: `module "QtQuick.Controls.Windows" is not installed`, because an unstyled `import QtQuick.Controls` picks the platform style. With `QT_QUICK_CONTROLS_STYLE=Basic` set (test only) the run was clean (FFmpeg loaded, no warning or error). Owner decision: pin Basic in the app (D13, spec ui-theme). The planner changed the subagent's Qt DLL denylist to the allowlist D3 calls for (`QT_KEEP_MODULES`, from the filtered build's DLL list), and dropped the OpenSSL DLLs PyInstaller had picked up from `C:\Windows\System32` (`libssl-3-x64.dll`, `libcrypto-3-x64.dll`); Python's own `libcrypto-3.dll` stays for `_hashlib`. Version resource checked: FileDescription and ProductName "budbattery", CompanyName empty.
- 2026-12-17: gate 5.1, second round: the owner asked for "a dark icon with the headphones icon & border white". Re-rendered by subagent C: fill `DARK.surface_container` #1E222B, border and glyph `DARK.on_surface` #E6E8EE, bar `DARK.healthy` with the dark track; sheet `build/app-icon-candidate-d.png`. Waiting for the owner's confirmation.
- 2026-12-17: task 5b.1 by Sonnet subagent E: `notices_file()`, the `open_in_default_program` opener (monkeypatched in tests), the `licencesNote` property and the `openLicences` slot in `settings_window.py`; the FFmpeg sentence, the link (last Tab stop, `DialogButton`'s focus ring) and the note in `SettingsWindow.qml`. The ui tests passed (749). The full suite had 3 failures that passed when rerun alone (`test_app.py` x2, `test_fake_tray.py`), during concurrent builds; planner rerun pending. Planner: D13 code (`pin_controls_style`, the call in `app.run()`, two tests) and version `0.1.0`.

- 2026-12-17: task 2.3 verified by the planner after D13 and the allowlist: full suite 1658 passed (the two app tests that failed after D13 logged Qt's "setStyle() must be called before loading QML" on a second `run()` in one process; fixed by skipping the call when Basic is already set and pinning Basic in the test `qapp` fixture). Rebuild: 135 MB, 455 files; `_internal/PySide6` holds only the 23 allowlisted Qt6 DLLs plus FFmpeg, PySide and the MSVC runtime; OpenSSL only as Python's `libcrypto-3.dll`. Isolated 15 s run: popup loaded, FFmpeg 9.0.2, device events registered, no warning or error. The build stops at "copy licences" until group 3 lands (expected).
- 2026-12-17: gate 5.1 passed: the owner approved the dark candidate D (fill `DARK.surface_container`, border and glyph `DARK.on_surface`, green `DARK.healthy` bar). Task 5.2 code by Sonnet subagent I (`write_ico`, `read_ico_sizes`, `render_icon_pngs`, the "write icon" step, `icon=` in the spec; 20 build tests passed, reviewed by the planner); the Explorer check follows the next full build. README draft by Sonnet subagent H, reviewed by the planner; fixed the Windows 10 Bluetooth settings path and the network claim. Owner: "What it does" shortened to three points; the clone step uses the real repository URL, which `tests/test_repo_privacy.py` now accepts exactly (read from `origin`, so the login is not a literal in the test).
- 2026-12-17: tasks 3.1 and 3.2 by Sonnet subagent G, checked by the planner. `licence-inventory.md`: 130 `.dll`/`.pyd` files in the bundle, all mapped (a script compared the list with the folder); 60 Qt third-party rows from Qt 6.12.1's "Licenses Used in Qt" and 63 attribution pages, 15 confirmed present by string probes, the rest marked "presence in the Windows build not verified" (over-inclusion). Corrections to D4: Python's `LICENSE.txt` lacks OpenSSL, libmpdec and xz (planner: `grep -ci openssl` gives 0), so `Python-incorporated-software.txt` was added; the PyInstaller bootloader's `COPYING.txt` ships too. `LGPL-2.1.txt` is FFmpeg's own `COPYING.LGPLv2.1` at tag n9.0.2 (gnu.org kept resetting the connection). FFmpeg configure line read from `avcodec-63.dll` by the planner: `--disable-programs --disable-doc --enable-network --disable-lzma --enable-zlib ...`, with no `--enable-gpl`, `--enable-nonfree` or `--enable-version3`; it matches Qt's v6.12.1 MSVC scripts. 53 licence files referenced by the notices; 67 files in `packaging/licenses/`. Planner edits: removed "This file is my reading of the licences" from the shipped notices ("my" names nobody); `tests/test_repo_privacy.py` skips only the email check for `packaging/licenses/` (16 upstream texts hold authors' addresses verbatim), the MAC, path and name checks still run there. Open for gate 3.3: the Microsoft runtime line (the Visual Studio "Distributable Code" clause was not read), the Python docs page is 3.12.16 while the interpreter is 3.12.1, the xz version and a Unicode notice for `unicodedata.pyd`, third-party code inside PySide6 itself.
- 2026-12-17: task 4.2 by the planner: `uv run --group build python tools/build.py` exit 0 in 109 s; `dist/budbattery/` 135 MB with `budbattery.exe`, `LICENSE`, `THIRD-PARTY-NOTICES.txt`, `licenses/` (68 files incl. the copied `Python-LICENSE.txt`), `_internal/`; `dist/budbattery-0.1.0-win64.zip` 55 MB, 524 entries under one top-level `budbattery/`. Version resource: FileDescription and ProductName "budbattery", 0.1.0, no CompanyName; the extracted exe icon is the dark tile (centre #1E222B). Failure case: a real build with `Card.qml` deleted after PyInstaller stopped at "check bundle", named `_internal/budbattery/ui/qml/Card.qml`, exit 1, no zip. Task 4.3: no repo path, profile path, user name or temp path in the bundle in UTF-8 or UTF-16; one three-character non-letter deny-list term occurs as a substring (never a whole word) in six upstream binaries, also in the PySide6 wheel's own `Qt6Core.dll`: a false positive.

- 2026-12-17: docs by the planner: ADR 0029 (Proposed) with its index row and a note in ADR 0028's Consequences (7.2); CLAUDE.md layout, the Basic style and the packaging line, ROADMAP.md (status, row 11, hazards for LGPL, QML data, FFmpeg and Smart App Control, new "Later" item `code-signing`), design/README.md (the Settings licence entry is not in the mock) (7.3). 7.1 stays open: its "run the build steps in a fresh clone" check needs the committed branch, and the warning wording waits for check 6.5. Clean rebuild for the owner's checks: `dist/budbattery-0.1.0-win64.zip`; isolated 12 s run clean. Full suite 1661 passed, ruff check and format clean, `openspec validate --strict` passes. Waiting for: gate 3.3 and checks 6.1–6.5 (owner), then 7.1 and the code review 8.1.
- 2026-12-17: owner checks: 6.1 and 6.3 passed. 6.2 works, but the Settings window's taskbar button has no icon; owner decision: add the app icon as the window icon to this change (D14, task 5.3, spec app-runtime "Window icon"). 6.4: enabling it lists budbattery in Task Manager's Startup tab; the sign-out and sign-in check is still open. 6.5 waits for the GitHub release, so the download carries a real Mark of the Web.
- 2026-12-17: owner: check 6.2 passed (the taskbar shows the icon); **gate 3.3 approved as is**, with the instruction to research deeper where unsure. Planner research on the four open points: (1) Python's incorporated-software text at v3.12.1 and v3.12.16 differs only in quote style and two corrected source notes, so the shipped 3.12.16 text covers 3.12.1; (2) xz 5.2.5 (public domain) and bzip2 1.0.8 per CPython's `get_externals.bat`, bzip2 already in `Python-LICENSE.txt`; `unicodedata.pyd` holds UCD 15.0.0 under the Unicode License V3, now pointed to in the notices; (3) the PySide6 and Shiboken6 SBOMs declare no third-party code beyond Qt and build tools; (4) the Visual Studio 2022 licence's Distributable Code clause needs no notice file, but end users must agree to terms protecting the files, so the notices' section 3 now states those terms. Details in `licence-inventory.md`.
- 2026-12-17: committed as `f702185` on `feat/11-packaging` (owner's yes; not pushed). Task 7.1, fresh-clone check: the README's "Build it yourself" steps run in a new clone of that commit (cloned from the local repo, since the branch is not on GitHub yet): `uv sync --group build` and the build command exit 0, `dist/budbattery/` 135 MB and `dist/budbattery-0.1.0-win64.zip` written, the clone's working tree stays clean. 7.1 stays open for the warning wording after check 6.5.
- 2026-12-18: owner check 6.4 passed ("Start with Windows" from the packaged exe, real sign-out and sign-in). All 25 tasks done; owner: archive the change in PR #17.
- 2026-12-18: owner: pushed, PR #17 opened; draft pre-release `v0.1.0` "budbattery 0.1.0 (experimental)" created with the zip (target `3359b0e`). Check 6.5 on the zip downloaded from the draft release: SmartScreen showed "Windows protected your PC"; after allowing it Defender ran a quick scan and did not block; the second start ran without a prompt. Task 7.1: the README warning now describes exactly that (Windows 10), and step 1 points to the Releases page.
- 2026-12-18: task 8.1, `/code-review high`: five findings, all nit, all confirmed against the code; the owner approved fixing all five. (1) A broken app icon stopped startup: `app.run()` now logs a warning and keeps the default icon; sweep of startup asset loads: fonts already fall back with a warning, `tray_icon._draw_icon_svg` raises the same way but predates this change and is ROADMAP `tray-icon-missing-svg`. (2) The bundle check covered no QML module: `QT_REQUIRED` now lists the `qmldir` of all 12 kept modules, and a test checks every Qt QML import of the app is among them. (3) The privacy test allowed the README clone URL only when `origin` was that https URL: allowed text now comes from `allow: <text>` lines in the local deny list (the planner appended the clone URL line; CLAUDE.md notes the format). (4) The spec silently skipped a missing version resource or icon: it now stops before Analysis with a message naming `tools/build.py`; two tests run the spec head. (5) `pin_controls_style()` had a wrong docstring and no check: corrected, and a warning is logged when the style does not take. Full suite 1670 passed, 1 failed: `test_fake_tray.py::test_open_starts_a_second_process_and_reaps_it`, which passes alone 3 of 3 and failed once before under load; not touched by this change, recorded as ROADMAP `flaky-fake-tray-test`. ruff check and format clean, `openspec validate --strict` passes; rebuild exit 0 with the new checks; isolated 12 s run: no warning or error.
- 2026-12-17: task 5.3 by the planner: `ui/app_icon.py`, `app.run()` sets the window icon, `tools/build.py` and `tools/render_app_icon.py` import from it; `tests/ui/test_app_icon.py` (3 tests) and `test_run_sets_the_app_icon_as_window_icon`. Full suite 1665 passed, ruff clean.

## Context

Motivation and scope: [proposal.md](proposal.md). Required behaviour: [specs/packaging/spec.md](specs/packaging/spec.md) and [specs/app-runtime/spec.md](specs/app-runtime/spec.md).

Current state (branch `feat/10-settings-and-autostart`, commit `0fcf383`):
- `pyproject.toml`: version `0.0.0`, Python `>=3.12` (`.python-version` 3.12; the base interpreter is `C:\Python312`), runtime dependencies `PySide6-Essentials` and `PySide6-Addons` (6.12.1 installed), build backend `uv_build`, `[project.gui-scripts] budbattery = "budbattery.app:main"`. There is no build group and no PyInstaller.
- `ui/theme.py:23-27` `assets_dir()`: `Path(sys._MEIPASS) / "assets"` when `sys.frozen`, else the repo's `assets/`. `app.py` passes it to fonts, the tone player (`assets_dir() / "tones"`) and QML (`assets_url`).
- QML is found next to the Python modules: `Path(__file__).resolve().parent / "qml" / …` in `ui/popup.py:40`, `ui/reminder_dialog.py:29`, `ui/reminders_window.py:38` and `ui/settings_window.py:28`. If a load fails, the error is logged and the app keeps the tray (ROADMAP hazard).
- `autostart.current_command()` (`autostart.py:80-84`): when frozen, the command is the quoted `sys.executable`, and Smart App Control is not checked.
- `logs.py:111`: the stderr handler is added only when `sys.stderr` is not None (PyInstaller's windowed mode). `sys.excepthook` and `threading.excepthook` log uncaught errors (`logs.py:120-121`).
- `__main__.py` imports `budbattery.app.main` absolutely, so it can be the PyInstaller entry script.
- Qt modules used: QtCore, QtGui, QtWidgets, QtQml, QtSvg, QtMultimedia, QtNetwork (Python). QML imports: QtQuick, QtQuick.Controls(.Basic), QtQuick.Layouts, QtQuick.Effects and the app's own `Budbattery` singletons.
- WinRT is imported only by the backend probe (`backend/probe.py`, `backend/winrt_status.py`). The app never imports it, so it does not get bundled.
- The PySide6, PySide6-Addons and Shiboken wheels declare `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` (`METADATA`), but their `licenses/` folders hold only `LicenseRef-Qt-Commercial.txt`. Their SPDX SBOMs list 38 packages with `BSD-3-Clause`, the Qt licence expression or `NOASSERTION`, and do not cover the third-party code compiled into the Qt DLLs.
- `PySide6/` holds the FFmpeg DLLs `avcodec-63`, `avformat-63`, `avutil-61`, `swresample-7`, `swscale-10`, and the multimedia plugins `ffmpegmediaplugin.dll` and `windowsmediaplugin.dll`. Qt logs FFmpeg as "9.0.2 LGPL version 2.1 or later" (change 08 spike). `PySide6/` is 315 MB in total, `PySide6/qml` 24 MB, and it holds many modules the app does not use (Qt3D, Charts, Location, Pdf, VirtualKeyboard, …).
- `.gitignore` ignores `dist/`, `build/` and `*.spec`.
- `tests/test_repo_privacy.py` scans every tracked or untracked file that is not ignored, for MACs, emails and local paths (`SKIP_NAMES` covers `uv.lock` and `LICENSE`).
- `tests/test_fake_tray.py` shows how a test imports a script from `tools/` (`importlib.util.spec_from_file_location`).

## Goals / Non-Goals

**Goals:**
- One command builds the folder and the zip. The build checks its own output, so a broken bundle never gets zipped.
- The bundle holds only the Qt parts the app uses. That keeps the third-party licence inventory complete and small enough to check by hand.
- No change to app code, unless the spike shows a lookup that fails when frozen.

**Non-Goals:**
- Reproducible (bit-identical) builds.
- A size target. The size is measured and recorded. Trimming is driven by the licence inventory, not by megabytes.
- Automating the owner's machine checks.

## Decisions

### D1. PyInstaller with a checked-in spec file, driven by `tools/build.py`

`packaging/budbattery.spec` is checked in (`.gitignore` gets `!packaging/budbattery.spec`). It sets:
- `src/budbattery/__main__.py` as the entry script
- one-folder mode (`exclude_binaries=True` plus `COLLECT`), `console=False`, `name="budbattery"`
- the data files (D2) and the version resource (D5)
- the filters that drop unused Qt parts (D3)

`tools/build.py` is the one documented command. It:
1. reads the version from `pyproject.toml` with `tomllib`
2. writes the version resource and, once O1 is decided, the icon into `build/`
3. runs `PyInstaller.__main__.run([spec, "--noconfirm", "--clean", "--distpath", "dist", "--workpath", "build/pyinstaller"])`
4. copies the licences (D4)
5. runs the bundle check (D6)
6. writes the zip (D7)

Every step that fails raises with its name, and the script exits non-zero.

PyInstaller goes into a `build` dependency group (`uv run --group build python tools/build.py`), pinned in `uv.lock`. PyInstaller is GPL-2.0 with a bootloader exception: the bootloader that becomes `budbattery.exe` may ship under any terms. PyInstaller itself is a build tool and does not ship. The asset rule in CLAUDE.md covers fonts, icons and tones, not build tools. ADR 0029 records the exception.

- Rejected: command-line options only, without a spec. The Qt filters (D3) need Python code over PyInstaller's lists of collected files, which only a spec file can run.
- Rejected: `pyside6-deploy` and Nuitka (owner, 2026-12-17).
- Rejected: `--onefile`. It unpacks to `%TEMP%` at each start, and LGPL relinking would need extra artefacts (owner, 2026-12-17).

### D2. Folder layout matches the lookups the code already has

```
dist/budbattery/
  budbattery.exe
  LICENSE                      # the app's Apache-2.0 licence
  THIRD-PARTY-NOTICES.txt
  licenses/                    # D4
  _internal/                   # PyInstaller's contents folder (sys._MEIPASS)
    python312.dll, Qt6*.dll, av*.dll, sw*.dll, PySide6/…, shiboken6/…
    assets/fonts/…, assets/icons/…, assets/tones/…   # incl. OFL.txt and icons/LICENSE
    budbattery/ui/qml/*.qml
```

The data destinations are `assets` and `budbattery/ui/qml`. `assets_dir()` resolves to `_MEIPASS/assets`. PyInstaller sets each frozen module's `__file__` under `_MEIPASS` (`_internal/budbattery/ui/popup.pyc`), so `parent / "qml"` is `_internal/budbattery/ui/qml`. The spike (task 2.2) confirms both paths on a real build before anything else is built on them. If one fails, the fix is the smallest change to that lookup, and it gets its own task and test.

`LICENSE`, the notices file and `licenses/` sit next to the exe, outside `_internal`, so a user finds them.

- Rejected: moving lookups to `importlib.resources`. The current lookups already cover the frozen case; changing them is a refactor without a need (YAGNI).

### D3. Bundle only the Qt parts the app uses

PyInstaller's PySide6 hooks collect the imported Qt modules with their DLLs and plugins. The QtQml hook collects the QML modules more broadly than the app imports them. The spec keeps an allowlist:
- QML: `QtQml`, `QtQuick` with `Controls` (`Basic` and the `Templates` it needs), `Layouts`, `Effects`, `Window`, plus whatever the spike shows these load.
- Plugins: `platforms/qwindows`, `imageformats` and `iconengines` for SVG, `multimedia` (FFmpeg and Windows media), and the `styles`, `tls` and `networkinformation` plugins only if the spike shows a need.

Everything else under `PySide6/qml` and `PySide6/plugins` is dropped. The spike's first, unfiltered build gives the starting list (task 2.1). The filtered build must pass the owner's checks: every window loads without a QML error, and tones play. That is the proof the allowlist is not too tight. OpenSSL (`libssl-3*`, `libcrypto-3*`) is dropped with the `tls` plugins and Python's `_ssl` and `_hashlib` when nothing imports them: the app makes no network connections (QtNetwork is used only for `QLocalSocket`). Fewer components mean fewer notices. `opengl32sw.dll` (software OpenGL) is dropped: Qt Quick 6 on Windows renders through Direct3D 11, with WARP as the software fallback.

Why an allowlist and not size: every bundled Qt DLL brings third-party code whose notices have to ship (D4). A module that is not shipped needs no notice.

- Rejected: shipping everything PyInstaller collects. A larger licence inventory to verify, for code that never runs.
- Rejected: a denylist. A new PySide6 version can add modules that would ship unnoticed.

### D4. Licence texts and the notices file

Shipped in `licenses/` (sources committed under `packaging/licenses/`, except Python's):
- `LGPL-3.0.txt`, `GPL-3.0.txt` (Qt, PySide6, Shiboken: LGPLv3 builds on the GPLv3 text, so both must accompany it), from gnu.org
- `LGPL-2.1.txt` (FFmpeg), from gnu.org
- `Python-LICENSE.txt`, copied at build time from `<sys.base_prefix>\LICENSE.txt` of the interpreter PyInstaller bundles. It covers bzip2, libffi and Tcl/Tk, but **not** OpenSSL, libmpdec or xz (corrected 2026-12-17 from the interpreter's file; `grep -ci openssl` gives 0). It is not committed, because it belongs to that interpreter's version. OpenSSL (`libcrypto-3.dll`) and libmpdec are covered by `licenses/Python-incorporated-software.txt` (from docs.python.org/3.12/license.html); xz is public domain. The PyInstaller bootloader inside `budbattery.exe` ships with `licenses/PyInstaller-COPYING.txt`.
- the third-party licence texts of the code compiled into the bundled Qt DLLs and plugins, from the inventory (task 3.1) and Qt's "Licenses Used in Qt" documentation for 6.12.1

`THIRD-PARTY-NOTICES.txt` (committed as `packaging/THIRD-PARTY-NOTICES.txt`) names each component, its version, its licence and its source address:
- Qt 6.12.1: `https://download.qt.io/archive/qt/6.12/6.12.1/`
- PySide6 and Shiboken 6.12.1: `https://download.qt.io/official_releases/QtForPython/`
- FFmpeg 9.0.2: `https://ffmpeg.org/releases/`

For FFmpeg it also follows FFmpeg's checklist (owner, 2026-12-17): it names the FFmpeg version and links the exact source release, `licenses/FFmpeg-BUILD.txt` says how Qt configured and built that FFmpeg (or links Qt's published build configuration for 6.12.1), and the sentence "This software uses libraries from the FFmpeg project under the LGPLv2.1." appears in the notices and in the app (D11).

It also says that the LGPL libraries are the separate DLLs in `_internal/`, which can be replaced with compatible builds. That is LGPLv3 §4(d)(1), "a suitable shared library mechanism". The LGPL text itself asks for no notice inside the app, because the app shows no copyright notices while it runs; the in-app entry (D11) exists for FFmpeg's checklist.

The build checks that the PySide6 version it bundles equals the version written in the notices file. An upgrade therefore fails the build until the notices are reviewed (DRY: no second copy of the version that can drift silently).

This is my reading of the LGPL and GPL, not legal advice. The owner approves the notices file and the inventory at gate 3.3.

- Rejected: a licence viewer inside the app. The Settings entry opens the notices file in the user's text program instead (D11).
- Rejected: dropping FFmpeg for Qt's Windows media backend. The probe above shows it cannot load the shipped OGG tones, and it would change the tones and the upload rules of change 09.
- Rejected: shipping the wheels' SBOM files as the notice. They hold no licence texts and leave out the third-party code inside the Qt DLLs.

### D5. Version resource

`tools/build.py` writes a PyInstaller `VSVersionInfo` file to `build/version_info.txt`:
- `FileVersion` and `ProductVersion` from `pyproject.toml` (`0.1.0` → `(0, 1, 0, 0)`)
- `FileDescription` and `ProductName` "budbattery", `OriginalFilename` `budbattery.exe`
- no `CompanyName`. The repo names no person (privacy rule), and Task Manager's Publisher column stays empty.

Task Manager's Startup tab names an entry by its `FileDescription` (ADR 0028), so it shows "budbattery". The text is generated by a pure function and unit-tested. A version that is not `X.Y.Z` with integers fails the build.

### D6. Bundle check before the zip

A pure function `check_bundle(folder, repo_assets, qml_files, notices) -> list[str]` returns the missing items, and the build fails on a non-empty list. Required:
- `budbattery.exe`
- every file under the repo's `assets/` at `_internal/assets/…`
- every `*.qml` under `src/budbattery/ui/qml/` at `_internal/budbattery/ui/qml/…`
- `qwindows.dll`, the SVG image-format and icon-engine plugins, `ffmpegmediaplugin.dll` and the five FFmpeg DLLs
- `LICENSE`, `THIRD-PARTY-NOTICES.txt` and every licence file the notices name

Lists come from the repo at build time, not from a hard-coded copy (DRY). The check is unit-tested on temporary folder trees.

### D7. Zip

`zipfile` from the standard library, `ZIP_DEFLATED`, entries sorted, every path under one top-level `budbattery/`. Written as `dist/budbattery-<version>-win64.zip` only after D6 passes. If an old zip of the same name exists, it is replaced.

### D8. Updates, moves and removal

ADR 0028 D6 stays: the Run value is never rewritten at start. With a zip there is no uninstaller, so the README says:
- update by quitting the app and replacing the folder's contents in place; the Run value keeps working
- turn "Start with Windows" off before moving or deleting the folder. Otherwise Windows tries a missing file at sign-in (nothing shows, and the toggle in a copy elsewhere still reads on)
- config, uploaded tones and logs stay in `%APPDATA%\budbattery` and `%LOCALAPPDATA%\budbattery`

- Rejected: rewriting a stale Run value at start. ADR 0028 rejected it (a second copy would take over the entry).
- Rejected: showing the toggle as off when the stored command's file is missing. That changes the autostart spec, and it is not needed for a zip used by one person.

### D9. Unsigned, and Windows 11

The exe is unsigned. A zip downloaded from the internet carries the Mark of the Web, and extracted files inherit it, so SmartScreen warns on the first start. The README explains "More info → Run anyway", or unblocking the zip in its Properties before extracting it. A build made on the same machine carries no mark.

Windows 11 with Smart App Control on blocks unsigned executables, with no per-app exception. The memory rule says to plan a fallback and not dismiss a Windows 11 risk. Fallbacks, in order:
1. the later `code-signing` change (Azure Trusted Signing or a certificate)
2. running from source with uv; whether Smart App Control allows that is itself unverified (ADR 0028)
3. turning Smart App Control off; Microsoft documents that on some builds it cannot be turned back on without reinstalling (to verify before the README recommends it)

The README states the limitation and does not recommend 3.

### D10. README as user documentation (owner, 2026-12-17)

The README is rewritten for users first. Order:
1. what the app does: the present features, replacing "What it will do" and the "Status: planning" note
2. requirements (Windows 10 or 11, a Bluetooth headset that reports its battery to Windows)
3. **Installation**
   - starts with the warning: the exe is unsigned, so Windows Defender SmartScreen, and possibly antivirus, will probably flag or block it
   - how to allow it ("More info → Run anyway", or unblock the zip in its Properties)
   - if you want to avoid that, do not want to allow the exe in Defender, or do not trust a prebuilt exe: build it yourself (link to the build section)
   - then the steps: download the zip, extract it, start `budbattery.exe`, optionally turn on "Start with Windows" in Settings
4. using the app (tray, popup, tracking a device, reminders, settings), briefly
5. updating, removing, where data lives
6. known limitations: Smart App Control on Windows 11; Windows 11 unverified
7. **Build it yourself**: prerequisites (Windows, Python 3.12, uv, git), clone, `uv sync --group build`, `uv run --group build python tools/build.py`, the result in `dist/budbattery/` and the zip. These steps need nothing from the owner's machine.
8. Development (tests, probe), project documents, licence, third-party notices

The download location is "the zip from the project's releases page" only if one exists when the README is written. Otherwise the README says to get the zip from whoever shared it, or to build it. No release is published by this change (publishing is outward-facing and needs the owner's explicit yes).

Wording is plain, no marketing. Percent values use the `84%` form.

### D11. Third-party licences entry in the Settings window (owner, 2026-12-17)

Below the Appearance group, `SettingsWindow.qml` shows the FFmpeg sentence (`bodySm`, `onSurfaceVariant`) and a "Third-party licences" link with the focus indicator, as the last Tab stop. The controller's `openLicences()` slot opens the notices with `QDesktopServices.openUrl(QUrl.fromLocalFile(...))`.

The path comes from a function `notices_file()` in `ui/settings_window.py`, its only user:
- packaged: `Path(sys.executable).parent / "THIRD-PARTY-NOTICES.txt"`
- from source: `packaging/THIRD-PARTY-NOTICES.txt` in the repo

When the file is missing or `openUrl` returns false, a note shows under the link (the pattern of `autostartNote`) and a warning is logged. Strings go through `qsTr()`; "FFmpeg" stays spelled exactly so.

- Rejected: an About window. A new window for one sentence and one link (YAGNI).
- Rejected: the tray menu. It is Widgets, has no room for the sentence, and the menu is kept short (ADR 0028).

### D12. Exe icon (owner, 2026-12-17)

The icon is the tray icon's bordered tile with its green level bar, in the dark variant (dark fill, near-white border and glyph; owner, 2026-12-17), with the `headphones.svg` glyph in place of the number. `tools/render_app_icon.py` gets the candidate and a function that returns its images at 16, 20, 24, 32, 48 and 256 px. `tools/build.py` writes them as a PNG-compressed `.ico` (Windows Vista and later read PNG entries) to `build/budbattery.ico`, and the spec passes it to `EXE(icon=...)`. Nothing new is committed under `assets/`: the glyph is the recorded Apache-2.0 icon.

The tray renderer scales its border and bar for 16–32 px. At 48 and 256 px the glyph, border and bar are placed by the icon script, so nothing overflows (the 84 candidate overflowed at 256 px). The owner approves a re-rendered sheet before the build uses it (task 5.1).

### D14. The app icon is every window's icon (owner, 2026-12-17)

Owner check 6.2 found the Settings window's taskbar button showing Windows' blank default icon: the app never set a window icon, and Qt does not fall back to the exe's icon resource (my reading: Qt looks for a resource named `IDI_ICON1`, PyInstaller stores the icon under a number; not verified). The Reminders window had the same gap, from source too. Owner decision: fix it in this change.

The D12 drawing moves from `tools/render_app_icon.py` into `src/budbattery/ui/app_icon.py` (`render_app_icon`, `app_icon_images`, `app_icon`), because the tools folder is not shipped. `tools/build.py` writes the `.ico` from it, and `app.run()` calls `QApplication.setWindowIcon(app_icon())`, so the exe icon and the window icon come from one function. The comparison sheet script imports it from there. The new module is justified by being needed at runtime and at build time; it reuses the tray tile's private helpers so the two stay identical apart from the glyph.

### D13. One Controls style: Basic (owner, 2026-12-17)

`Popup.qml`, `FramedWindow.qml` and `ThemedScrollBar.qml` import `QtQuick.Controls` without a style, so Qt picks the platform style: "Windows" on Windows 10, "FluentWinUI3" on Windows 11. The filtered bundle (D3) carries only Basic, and the popup failed to load (`module "QtQuick.Controls.Windows" is not installed`, task 2.3). `ui/theme.py` gets `pin_controls_style()` (`QQuickStyle.setStyle("Basic")`), and `app.run()` calls it before the theme and any QML. Only `ScrollBar` depends on the style today; `ThemedScrollBar` restyles itself, so the visible change is the popup device list's plain scroll bar (ROADMAP `popup-cleanups` already plans to theme it). This also removes a Windows 11 difference.

- Rejected: bundling Windows, Fusion, the native style and FluentWinUI3. That means a larger build and more notices, and Windows 11 would still look different from Windows 10.
- Rejected: the `QT_QUICK_CONTROLS_STYLE` environment variable set by the app. Same effect, less explicit, and it leaks to child processes.

## Risks / Trade-offs

- [The QtQml hook or the allowlist misses a QML dependency, and a window fails to load only in the packaged app] → The bundle check requires the app's QML files but cannot see Qt's internal imports. Owner check 6.2 opens every window, and the log is searched for QML errors. A failed load keeps the tray running (existing behaviour).
- [FFmpeg plugin or DLLs dropped, so tones fail silently] → They are required by the bundle check (D6), and owner check 6.3 plays all seven tones and uploads an MP3.
- [Incomplete licence inventory] → Built from the filtered bundle's DLL list against Qt's licence documentation, checked by the planner, and approved by the owner (gate 3.3). This is not legal advice.
- [Source links rot] → Qt's archive keeps old releases, and FFmpeg's releases page keeps old tarballs. Open question O2 covers a written offer as an alternative.
- [Local paths in the bundle] → PyInstaller stores module paths relative to the package, but other build metadata could hold the repo or profile path. Task 4.3 searches the built folder for the repo path and the user profile path; any hit is reported and fixed before the zip is shared.
- [Licence texts trip the privacy test (emails, addresses)] → `packaging/licenses/*` are checked against `tests/test_repo_privacy.py` when added. If a text holds an email, it is skipped there the way `LICENSE` is, by name.
- [Antivirus flags the PyInstaller bootloader] → Common with unsigned PyInstaller exes. One folder (no self-extraction) lowers the risk. A flag seen in owner checks is recorded, and the `code-signing` change addresses it.
- [Windows 11: Smart App Control blocks the exe; tray, transparent windows and device events unverified] → Recorded in ROADMAP hazards and the README (D9). No Windows 11 machine is available.
- [The tray-icon renderer raises on a missing SVG (`tray-icon-missing-svg`, ROADMAP "Later")] → The bundle check requires every icon, so a packaged build cannot be missing one.
- [`missing-enumerator-tolerance`: on a machine without a BLE radio, every scan could fail] → Out of scope (proposal). The owner decides whether it lands before the zip is shared beyond this machine.
- [Trade-off: unsigned means friction on first start] → Accepted by the owner (2026-12-17).

## Migration Plan

No data migration: config, tones and logs live in `%APPDATA%` and `%LOCALAPPDATA%` for both a source run and the packaged app. Switching from source to packaged: turn "Start with Windows" off in the source run, quit it, start `budbattery.exe`, then turn the toggle on there (ADR 0028 D6 does not rewrite the value at start). Rollback: quit the packaged app and run from source again.

## Open Questions

None open. O1 (exe icon) is decided in D12, O2 (source availability) in D4 (links, owner, 2026-12-17).

Resolved, kept for the record:
- **O1. Exe icon.** Explorer, Task Manager and the zip need an icon for `budbattery.exe`; without one, PyInstaller's default shows. Recommendation: generate a multi-size `.ico` (16–256 px) at build time from the shipped `headphones.svg` (Apache-2.0, already recorded) on a rounded tile in the brand colour, using Qt. The `.ico` goes to `build/` and is not committed, so it needs no new asset row. The owner picks it at gate 5.1 from a rendered sheet. Alternatives: the tray tile with a fixed number, or a new designed icon.
- **O2. Source availability for the LGPL libraries.** Links to the official source archives (D4) or a written offer to provide the source. My reading is that links to the exact release archives are enough for a free personal tool; the owner decides at gate 3.3, and it changes only the wording of the notices file.
