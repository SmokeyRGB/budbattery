# autostart Specification

## Purpose
Starts the app when the user signs in to Windows, if the user asked for it. It covers how the choice is stored per user without admin rights, how it stays consistent with Task Manager's Startup tab, and which command starts the app.

## Requirements

### Requirement: Per-user startup entry
"Start with Windows" SHALL be stored as a string value named `budbattery` under `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, the current user's own key. It SHALL NOT need admin rights and SHALL NOT touch machine-wide keys.

#### Scenario: Turn on
- **WHEN** the user turns "Start with Windows" on
- **THEN** the value `budbattery` exists under the current user's Run key and no admin prompt appears

#### Scenario: Turn off
- **WHEN** the user turns "Start with Windows" off
- **THEN** the value `budbattery` no longer exists under the current user's Run key

### Requirement: Off by default
The app SHALL NOT create a startup entry by itself, on the first start or later. Only the user turning the toggle on SHALL create it.

#### Scenario: First start
- **WHEN** the app starts for the first time
- **THEN** there is no `budbattery` value under the Run key and the toggle shows off

### Requirement: Startup command
The value SHALL hold the command that starts this copy of the app without a console window. Packaged: the quoted path of the executable. From source: the quoted path of the `budbattery.exe` launcher next to the running interpreter, so Windows' startup list names the app. When that launcher is missing, or Windows 11's Smart App Control is on or evaluating, the quoted `pythonw.exe` next to the interpreter followed by `-m budbattery` SHALL be used instead.

#### Scenario: From source
- **WHEN** the app runs from source with the interpreter `C:\app\.venv\Scripts\python.exe`, `C:\app\.venv\Scripts\budbattery.exe` exists, Smart App Control is off or absent, and the user turns the toggle on
- **THEN** the value is `"C:\app\.venv\Scripts\budbattery.exe"`

#### Scenario: Name in Task Manager
- **WHEN** the value holds the `budbattery.exe` launcher
- **THEN** Task Manager's Startup tab lists the entry as "budbattery.exe", not "Python"

#### Scenario: Smart App Control on
- **WHEN** the app runs from source on Windows 11 with Smart App Control on and the user turns the toggle on
- **THEN** the value is `"C:\app\.venv\Scripts\pythonw.exe" -m budbattery`, so a signed program starts the app

#### Scenario: Launcher missing
- **WHEN** the app runs from source, `budbattery.exe` does not exist next to the interpreter, and the user turns the toggle on
- **THEN** the value is `"C:\app\.venv\Scripts\pythonw.exe" -m budbattery`

#### Scenario: Packaged
- **WHEN** the app runs as `C:\Programs\budbattery\budbattery.exe` and the user turns the toggle on
- **THEN** the value is `"C:\Programs\budbattery\budbattery.exe"`

#### Scenario: Started at sign-in
- **WHEN** the toggle is on and the user signs in to Windows
- **THEN** the app starts with its tray icon only, without a console window and without opening a window

### Requirement: Toggle shows the real state
The toggle SHALL be on only when the `budbattery` Run value exists and Task Manager has not disabled it. The state SHALL be read from the registry each time the Settings window opens, not stored in the configuration file.

#### Scenario: Disabled in Task Manager
- **WHEN** the toggle was turned on and the user then disables budbattery in Task Manager's Startup tab
- **THEN** the next time the Settings window opens, the toggle shows off

#### Scenario: Removed by another tool
- **WHEN** the toggle was turned on and the Run value is deleted outside the app
- **THEN** the next time the Settings window opens, the toggle shows off

### Requirement: Turning on enables a Task Manager entry
Turning the toggle on SHALL write the Run value with the current command and SHALL remove Task Manager's disabled mark for `budbattery`, so Windows starts the app at the next sign-in. Turning it off SHALL delete the Run value and any Task Manager mark for `budbattery`.

#### Scenario: Re-enable after Task Manager
- **WHEN** budbattery is disabled in Task Manager and the user turns the toggle on in Settings
- **THEN** Task Manager's Startup tab shows budbattery as enabled and the app starts at the next sign-in

### Requirement: Existing entries are not rewritten at start
The app SHALL NOT change the Run value at start, also when it holds a different command than the running copy would write. Turning the toggle off and on SHALL replace it with the current command.

#### Scenario: Other command
- **WHEN** the Run value holds the command of another copy of the app and the app starts
- **THEN** the value is unchanged and the toggle shows on

### Requirement: Failed changes are reported
When the Run value or the Task Manager mark cannot be read or written, the app SHALL log the error, keep running, show the toggle in the state read back from the registry, and show "Could not change the startup setting." below it until the next change or until the window closes.

#### Scenario: Write refused
- **WHEN** writing the Run value fails with an access error as the user turns the toggle on
- **THEN** the toggle shows off, the message "Could not change the startup setting." appears, and the error is in the log
