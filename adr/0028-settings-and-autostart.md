# 0028: Settings, one config writer and "Start with Windows"

Status: Accepted (2026-12-16, owner, after gate 3.3 of change 10)

Builds on [0025](0025-reminder-engine.md) (the service is the only writer of `config.json`) and [0027](0027-reminder-settings.md) (the frame of the Reminders window).

## Context
Change 10 adds the Settings window: poll interval, "Start with Windows" and appearance. The theme could already switch live but nothing set it, and the poll interval was a constant. The owner decided on 2026-12-16 before the proposal:
- poll intervals 15, 30 and 60 s, with 30 s as the default
- "Start with Windows" also works when the app runs from source
- it is off by default
- Task Manager's disabled mark is respected, and cleared when the user turns the toggle on

After the first run of gate 3.3 the owner added two decisions: a source run starts through a launcher named `budbattery.exe`, because Task Manager listed `pythonw.exe` as "Python", and Windows 11 must not break because of that launcher.

## Decision
- **Settings live in `config.json`** (D1). One `settings` object holds `poll_interval_s` (15, 30 or 60) and `appearance` (`system`, `light` or `dark`); unknown fields inside it survive a save. An invalid field falls back to its default with a warning, a missing object loads as defaults without one. The theme's list of modes is the config's list, so the two cannot drift.
- **The service stays the only writer** (D2). `DeviceService.set_settings` replaces the settings under its lock and saves, only when the value differs. The UI reaches it through `Poller.save_settings`, which runs on the same serial chain as rule edits, so a change made just before Quit is still saved. Settings are not part of `Snapshot`.
- **A choice applies at once** (D3). A new interval restarts the poll timer and starts no poll; the follow-ups after a device change are separate timers and do not change. Appearance sets `Theme.mode`. The window emits a signal only when the value changes.
- **The Run key holds the command** (D4). "Start with Windows" is the string value `budbattery` under `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`: per user, no admin rights, one value. The module is `autostart.py`; it is the app's only registry writer and works through a small `Registry` protocol so tests use a dict instead of the registry.
  - Packaged: the quoted path of the executable.
  - From source: the quoted `…\.venv\Scripts\budbattery.exe`, the GUI-script launcher that `uv sync` builds from `[project.gui-scripts] budbattery = "budbattery.app:main"`. Task Manager names an entry after the version-info description of the started file; `pythonw.exe` says "Python", and uv's launcher has none, so Task Manager shows the file name. The launcher is unsigned, but it carries no download mark, so SmartScreen does not check it.
  - Fallback: `"…\.venv\Scripts\pythonw.exe" -m budbattery` (signed, shows as "Python") when the launcher is missing or Smart App Control is on or evaluating. If that `pythonw.exe` is missing too, `startup_command` raises, so a console window can never start at sign-in.
  - Smart App Control is read from `HKLM\SYSTEM\CurrentControlSet\Control\CI\Policy`, value `VerifiedAndReputablePolicyState` (read only, no admin). A missing key or value counts as off (Windows 10); a read error or any non-zero value counts as on, the safe side.
  - Sources: Microsoft Learn names this value under that key, in [App Control for Business](https://learn.microsoft.com/windows/security/application-security/application-control/app-control-for-business/appcontrol) and [Test your app with Smart App Control](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/test-your-app-with-smart-app-control). The mapping 0 off, 1 on, 2 evaluation comes from secondary sources and is unverified.
- **Task Manager's disabled mark** (D5). Task Manager keeps its Startup tab state in `HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run`, a binary value with the Run value's name. Microsoft does not document it. Rule: **disabled when the value exists, is binary and its first byte is odd; a missing value means enabled.** `enabled()` is true when the Run value exists and the mark does not disable it. `enable()` writes the Run value and deletes the mark; `disable()` deletes both.
  - Gate 3.3 on the owner's Windows 10 (build 19045): after disabling in Task Manager the value was `01 00 00 00` plus an 8-byte FILETIME and `enabled()` was false. Secondary sources name `0x03`; this machine wrote `0x01`, which is why the rule tests the lowest bit and not one value. `--enable` deleted the mark and Task Manager showed the entry enabled. When Task Manager was opened again it wrote `02 00 00 00 00 00 00 00 00 00 00 00` itself; that reads as enabled. So an absent value and `02…` both mean enabled.
  - Gate 3.3 also showed Task Manager listing the entry as "budbattery.exe" with the launcher, and `--disable` removing both values.
- **The Run value is not rewritten at start** (D6). The toggle is on whenever the value exists and is not disabled, whatever command it holds. Turning it off and on writes the current command.
- **One frame for both windows** (D7). The Reminders window's frame moved into `FramedWindow.qml` and `FramedWindowController`; the Settings window uses it. Esc goes through the controller, so each window decides what it does.

## Rejected
- A second file `settings.json`: two files to keep consistent, and the owner edits one.
- `QSettings`: it stores in the registry on Windows, and the owner reads `config.json` by hand.
- Top-level `poll_interval_s` and `appearance` keys: one object keeps app-wide settings apart from device data.
- The Settings window saving through `ConfigStore` directly: the service's in-memory config would not see it and its next save would write the old settings back.
- Writing `02 00 …` instead of deleting the mark: it leaves a value of ours behind and needs a FILETIME we would invent.
- A Startup-folder shortcut or a scheduled task: a shortcut needs COM, a task needs `schtasks` or COM. The Run key is one value.
- `pythonw.exe -m budbattery` as the only command: Task Manager lists it as "Python" (owner, gate 3.3).
- Rewriting the Run value at start when the command differs: a source run would take over the packaged exe's entry, or the reverse, without the user asking.
- Copying the frame into the Settings window: the same 330 lines twice, and review fixes would have to be made twice.

## Consequences
- When the repo or the venv moves, the stored command silently fails at sign-in and the toggle still shows on (D6). Accepted for a development setup; change 11 decides what an installed copy does. Change 11 kept D6 for the packaged app and documents it in the README ([0029](0029-packaging.md)).
- Existing `config.json` files have no `settings` object; they load with the defaults and the first save adds it.
- Registry calls run on the UI thread: each is one or two local `HKCU` operations.

## Still unverified
- Windows 11: whether Smart App Control uses this policy value and the 0, 1 and 2 mapping.
- Windows 11: whether Smart App Control with the unsigned PySide6 DLLs stops a source run regardless of the command. If so, "Start with Windows" from source cannot work there.
- The `StartupApproved` format was checked on Windows 10 only.
- Code signing for the packaged exe is change 11.
