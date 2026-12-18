# Tasks: 11-packaging

Legend:
- **[MANUAL – owner]** needs the owner's machine. Real device names, MACs and user paths stay in chat.
- **[GATE]** stops the work until the owner approves.

Nothing is published, uploaded or released by this change; sharing the zip is the owner's step. All names and paths in code, tests and docs are synthetic.

Every group that changes code ends with `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` passing.

## 1. Branch and approval

- [x] 1.1 Create `feat/11-packaging` from an up-to-date main (PR #16 merged) and move the untracked `openspec/changes/11-packaging/` onto it. Verify: `git status` shows only the change folder as new, and `openspec validate 11-packaging --strict` passes.
- [x] 1.2 **[GATE]** **[MANUAL – owner]** Approve proposal, specs, design and tasks. Verify: the approval and any changes are recorded in design.md Status.

## 2. Spike: frozen lookups and the Qt allowlist (design D1–D3)

- [x] 2.1 Add the `build` dependency group with PyInstaller (`uv add --group build pyinstaller`) and a first `packaging/budbattery.spec` without Qt filters (one folder, `console=False`, data `assets` → `assets`, `src/budbattery/ui/qml` → `budbattery/ui/qml`); add `!packaging/budbattery.spec` to `.gitignore`. Verify: `uv run --group build pyinstaller packaging/budbattery.spec --noconfirm --distpath build/spike-dist --workpath build/spike-work` exits 0; record the PyInstaller version, the folder size, and the lists of collected `PySide6/qml` modules and `PySide6/plugins` in design.md Status.
- [x] 2.2 Check the frozen lookups on the unfiltered build (D2): start `build/spike-dist/budbattery/budbattery.exe`, open popup, Reminders, Settings, play a tone. Verify: the log under `%LOCALAPPDATA%\budbattery\logs` shows no QML load error and no font warning, and `assets_dir()` and the QML paths resolve under `_internal`. If a lookup fails, add a task for the smallest fix with a test before going on. Record the result in design.md Status.
- [x] 2.3 Add the allowlist filters to the spec (D3) from 2.1's lists, drop `opengl32sw.dll`, the `tls` plugins and OpenSSL (with Python's `_ssl` and `_hashlib` if nothing needs them), rebuild and repeat 2.2's checks. Verify: every window loads, the tones play, and the collected-module list in design.md Status shows only allowlisted modules; record the new size.

- [x] 2.4 Pin the Basic Qt Quick Controls style in the app (D13, spec ui-theme): `pin_controls_style()` in `ui/theme.py`, called in `app.run()` before the theme and any QML. Verify: `tests/ui/test_theme.py::test_pin_controls_style_selects_basic` and `tests/test_app.py::test_run_pins_the_basic_controls_style_before_qml_loads` pass; the filtered build's isolated run (2.3) shows no "module is not installed" error.

## 3. Licences and notices (design D4)

- [x] 3.1 Build the licence inventory from 2.3's filtered bundle: every DLL and plugin under `_internal` mapped to its component, licence and whether its text must ship, using Qt 6.12.1's "Licenses Used in Qt" documentation and the per-component attribution pages, read in full (the Haiku summary in design.md Status is a starting point only), plus FFmpeg's source release and Qt's FFmpeg build configuration for 6.12.1 (read-only research may go to a Haiku subagent; the planner checks every row against the source). Verify: `openspec/changes/11-packaging/licence-inventory.md` lists every DLL of the bundle (a script comparing the list with the folder finds none missing) with a source URL per row.
- [x] 3.2 Add `packaging/licenses/` (LGPL-3.0, GPL-3.0, LGPL-2.1 from gnu.org, and the third-party texts the inventory requires) `packaging/licenses/FFmpeg-BUILD.txt`, and `packaging/THIRD-PARTY-NOTICES.txt` per D4 (components, versions, licences, source addresses, the replaceable-DLL statement, the FFmpeg sentence, and the `Bundled PySide6 version:` line `tools/build.py` checks). Verify: `uv run pytest tests/test_repo_privacy.py` passes (a text holding an email is skipped by name as `LICENSE` is, recorded in design.md); every file named in the notices exists.
- [x] 3.3 **[GATE]** **[MANUAL – owner]** Approve the inventory and the notices file (O2 is decided: links, owner 2026-12-17). Verify: the approval is recorded in design.md Status.

## 4. Build script (design D1, D5–D7; spec packaging)

- [x] 4.1 Write `tools/build.py` with pure helpers `read_version`, `version_info_text`, `check_bundle`, `notices_version_matches`, `write_zip`, and `main()` running the steps of D1 in order, each failure naming its step and exiting non-zero; Python's `LICENSE.txt` is copied from the bundled interpreter's `sys.base_prefix`. Bump `pyproject.toml` to `0.1.0`. Verify with `tests/test_build.py` (script loaded as in `tests/test_fake_tray.py`):
  - `read_version` reads `0.1.0`; `1.2` and `1.2.x` fail
  - the version text holds `filevers=(0, 1, 0, 0)`, `FileDescription` and `ProductName` "budbattery", and no `CompanyName`
  - `check_bundle` on a temporary tree: complete tree → empty list; a missing QML file, a missing tone, a missing FFmpeg DLL and a missing licence text are each named
  - a PySide6 version different from the notices fails `notices_version_matches`
  - `write_zip` gives one top-level `budbattery/` with sorted entries, and replaces an existing zip
- [x] 4.2 Run the build. Verify: `uv run --group build python tools/build.py` exits 0; `dist/budbattery/` holds `budbattery.exe`, `LICENSE`, `THIRD-PARTY-NOTICES.txt` and `licenses/`; `dist/budbattery-0.1.0-win64.zip` exists; renaming one QML file in the spec's data and rerunning fails with that name and writes no zip (then restored). Record size and duration in design.md Status.
- [x] 4.3 Search the built folder for local paths: the repo path, the user profile path and the user name (from `.privacy-denylist.txt`). Verify: no hits, or each hit recorded and fixed before group 6.

## 5. Exe icon (design D12)

- [x] 5.1 **[GATE]** **[MANUAL – owner]** Add candidate "D" to `tools/render_app_icon.py` per D12 (tray tile with green bar, headphones glyph instead of the number) and re-render the sheet; the owner approves it. The first sheet (A, B, C) was shown on 2026-12-17 and the owner chose this direction. Verify: approval recorded in design.md Status.
- [x] 5.2 Add `app_icon_images()` to `tools/render_app_icon.py` and `write_ico(images, path)` (PNG entries) to `tools/build.py`; the build writes `build/budbattery.ico` and the spec passes it to `EXE(icon=...)`. Verify: a test checks the `.ico` header lists 16, 20, 24, 32, 48 and 256 px PNG entries; after a rebuild Explorer shows the icon on `budbattery.exe`.
- [x] 5.3 Move the D12 drawing into `src/budbattery/ui/app_icon.py` and set it as the application's window icon in `app.run()`; `tools/build.py` and `tools/render_app_icon.py` import it from there (design D14). Verify: tests check the six sizes, the dark tile and that `run()` sets a window icon with all six sizes; after a rebuild the Settings and Reminders windows show the icon in the taskbar (owner check 6.2).

## 5b. Third-party licences entry in Settings (design D11; spec app-settings)

- [x] 5b.1 Add `notices_file()` and the `openLicences()` slot with a `licencesNote` property to `ui/settings_window.py`, and the FFmpeg sentence, the "Third-party licences" link and the note to `SettingsWindow.qml` below the Appearance group, as the last Tab stop with the focus indicator. Verify with the Settings window tests: the sentence is shown exactly; the link is the last Tab stop and Enter opens it (`QDesktopServices.openUrl` patched; the URL is the notices path, packaged and from source via a patched `sys.frozen`/`sys.executable`); a missing file shows the note and logs a warning naming the path; `test_translatable.py` and the literal-size tests pass.

## 6. Owner checks on Windows 10 (specs packaging, app-runtime)

- [x] 6.1 **[MANUAL – owner]** Extract the zip to a new folder outside the repo, with uv's `.venv` not on `PATH`, and double-click `budbattery.exe`. Verify: only the tray icon appears (no console, no window); a second double-click opens the popup and leaves one tray icon; Explorer properties show "budbattery" and `0.1.0`.
- [x] 6.2 **[MANUAL – owner]** Open the popup, track a device, open the Reminders window and the Settings window, switch the appearance, click "Third-party licences" in Settings. Verify: everything works as from source, the notices file opens in the text program, and the log has no QML or font error.
- [x] 6.3 **[MANUAL – owner]** Play all seven shipped tones in the Reminders window, upload a short MP3 and an over-long file, and trigger a reminder with tone, dialog and toast (for example a 99% rule). Verify: all tones are heard, the MP3 is accepted and the long file refused, and the dialog and toast appear.
- [ ] 6.4 **[MANUAL – owner]** Turn "Start with Windows" on in the packaged app (after turning it off in any source run), sign out and sign in. Verify: the app starts without a console, the Run value holds the quoted path of this `budbattery.exe`, and Task Manager's Startup tab lists it as "budbattery". Then turn it off and check the Run value is gone.
- [ ] 6.5 **[MANUAL – owner]** Optional: mark the zip as downloaded (`Set-Content -Path <zip> -Stream Zone.Identifier -Value "[ZoneTransfer]`nZoneId=3"`), extract and start it. Verify: record what SmartScreen and Defender show, so the README's warning matches what users see.

## 7. README and docs (design D8–D10; spec packaging "Use, update and removal are documented", "Unsigned build warning and build-it-yourself path")

- [ ] 7.1 Rewrite `README.md` as user documentation per D10: what the app does now; requirements; Installation with the unsigned-exe warning first (Defender/SmartScreen will probably flag it; how to allow it; if you do not want to allow or trust the exe, build it yourself), then the steps; using the app; updating, removing, data locations; known limitations (Smart App Control, Windows 11 unverified); Build it yourself; Development; licences and third-party notices. Use 6.5's observation for the warning wording. Verify: every spec scenario of the two README requirements is met by a section (planner checklist in design.md Status); the "Build it yourself" steps are run as written in a fresh clone and produce the zip; the README names no person and no local path (`tests/test_repo_privacy.py` passes).
- [x] 7.2 Write `adr/0029-packaging.md` (D1–D10, the bootloader exception, rejected options, unverified points) and add its row to `adr/README.md`; note in ADR 0028's Consequences that change 11 kept D6 for the packaged app. Verify: the ADR links resolve and the README row exists.
- [x] 7.3 Update `CLAUDE.md` (layout: `packaging/`, `tools/build.py`; Tooling: the build command, PyInstaller one folder instead of "PyInstaller (`--onefile --noconsole`) or Nuitka"), `ROADMAP.md` (Status for 11; hazards for LGPL, QML data files, FFmpeg and Smart App Control marked resolved or updated; new "Later" item `code-signing` with fallbacks per D9) and `design/README.md` only if it mentions packaging. Verify: `grep -n "onefile\|Nuitka" CLAUDE.md ROADMAP.md` shows no outdated claim.

## 8. Review

- [x] 8.1 Run `/code-review high` on the branch; fix findings with the owner's approval, each fix sweeping its defect class. Verify: findings and outcomes recorded in design.md Status; `uv run pytest`, `ruff check` and `ruff format --check` pass; `openspec validate 11-packaging --strict` passes; the build of 4.2 still passes.

## Workflow follow-up

- Archive the change on its branch and push it into the open PR before merge (owner's practice), after the owner's explicit yes for the push and the PR.
- The owner merges the PR.
- Publishing the zip (for example a GitHub release) is a separate, outward-facing step that needs the owner's explicit yes.
