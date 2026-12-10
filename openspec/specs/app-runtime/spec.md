# app-runtime Specification

## Purpose
Runs the app as one background process per Windows user: it starts once, polls the device service on a schedule without blocking the UI, delivers each snapshot to the UI, saves the tracked device's state on quit and on Windows session end, and keeps a log file.

## Requirements

### Requirement: Start without a window
Starting the app (`python -m budbattery`, later the packaged exe) SHALL show only the tray icon, with no window and no console window of its own. The app SHALL keep running until the user quits it or Windows ends the session.

#### Scenario: Normal start
- **WHEN** the app is started and no other instance runs
- **THEN** a tray icon appears, no window opens, and the first poll starts immediately

### Requirement: One instance per Windows user
Only one instance SHALL run per Windows user. A second start SHALL notify the running instance and exit with code 0 within 2 seconds, without showing a tray icon or writing the config file. Two starts at the same moment SHALL still leave exactly one instance. Instances of different Windows users on the same machine SHALL NOT block each other.

#### Scenario: Second start
- **WHEN** the app runs and the user starts it again
- **THEN** the second process exits with code 0, the running instance logs that it was activated, and exactly one tray icon remains

### Requirement: Config file created on first start
When the configuration file does not exist at start, the app SHALL write it with the defaults (format version, empty tracked set, no last-seen records) after it has won the single-instance check. An existing file SHALL NOT be rewritten at start. If the write fails, the app SHALL log it and keep running.

#### Scenario: First start
- **WHEN** the app starts and `%APPDATA%\budbattery\config.json` does not exist
- **THEN** the file exists afterwards with an empty tracked list and nothing is tracked

#### Scenario: Existing file
- **WHEN** the app starts and the file holds a tracked MAC
- **THEN** the file is not rewritten at start and the MAC stays tracked

### Requirement: Recovery after a crash
A leftover from an instance that ended without cleanup SHALL NOT prevent the next start.

#### Scenario: Start after a crash
- **WHEN** the previous instance was killed and the app is started again
- **THEN** it starts normally and shows its tray icon

### Requirement: Poll schedule
The app SHALL poll the device service once at start and then every 30 seconds. Polls SHALL NOT overlap: when a poll is still running at a scheduled time, that tick SHALL be skipped.

#### Scenario: Slow scan
- **WHEN** a scan takes 45 seconds
- **THEN** no second poll starts while it runs, and the next poll starts at the first tick after it finished

### Requirement: UI never waits for a scan or a save
Scans and config saves SHALL NOT run on the UI thread. The UI SHALL receive each new snapshot as a notification and SHALL NOT wait on the service's lock to read one.

#### Scenario: Slow backend
- **WHEN** a scan takes 5 seconds
- **THEN** during those 5 seconds the tray menu opens and responds without delay

### Requirement: Unexpected poll failures do not stop the app
An exception during a poll that is not a backend error SHALL be logged with its traceback. The app SHALL keep the current icon, mark the tooltip as not updating in the same way as a backend error (" · can't update"; before the first result, "budbattery — can't read Bluetooth devices"), and poll again at the next tick. The next successful poll SHALL remove the mark (owner, 2026-12-10, code review).

#### Scenario: Programming error in a poll
- **WHEN** one poll raises an unexpected exception
- **THEN** the traceback is in the log file, the icon stays as it was, the tooltip ends in " · can't update", and the next tick polls again

#### Scenario: Poll works again
- **WHEN** a poll succeeds after an unexpected exception
- **THEN** the tooltip shows the new snapshot without " · can't update"

### Requirement: Clean quit
On Quit the app SHALL:
1. stop scheduling polls
2. wait up to 5 seconds for a running poll to finish
3. persist the tracked device's record by calling the service's close step exactly once
4. remove the tray icon
5. exit with code 0

#### Scenario: Quit while idle
- **WHEN** the user chooses Quit and no poll is running
- **THEN** the tracked device's record is saved once, the icon disappears and the process exits with code 0

#### Scenario: Quit during a poll
- **WHEN** the user chooses Quit while a poll is running and the poll finishes within 5 seconds
- **THEN** the record is saved after that poll's result was applied

### Requirement: Save on Windows session end
When Windows announces the end of the session (log off, shutdown, restart), the app SHALL persist the tracked device's record before Windows ends the process. If the session end is cancelled, the app SHALL keep running and polling.

#### Scenario: Log off with a connected device
- **WHEN** the tracked device is connected and the user logs off
- **THEN** after the next log on, `config.json` holds the device's last live value and a last-seen time from the last session

#### Scenario: Session end cancelled
- **WHEN** Windows asks to end the session and another app cancels it
- **THEN** the tray icon stays and the next scheduled poll runs

### Requirement: Tray icon returns after an Explorer restart
When Windows Explorer restarts, the tray icon SHALL reappear with its current image and tooltip, without restarting the app.

#### Scenario: Explorer restarted
- **WHEN** the owner restarts Windows Explorer while the app runs
- **THEN** the tray icon reappears showing the current state

### Requirement: Log file
The app SHALL write its log to `%LOCALAPPDATA%\budbattery\logs\budbattery.log`. The file SHALL rotate at 1 MB and keep 3 old files. The level SHALL be INFO, or DEBUG when the app is started with `--debug`. Uncaught exceptions on any thread SHALL be logged with their traceback.

#### Scenario: Debug flag
- **WHEN** the app is started with `--debug`
- **THEN** the backend's per-candidate debug lines appear in the log file

#### Scenario: Log folder missing
- **WHEN** the log folder does not exist at start
- **THEN** it is created and logging works

### Requirement: Conflict warning once per distinct conflict
The backend's battery-conflict warning SHALL reach the log once per distinct message (same device, same conflicting values) per run. A conflict with different values SHALL be logged again. Other warnings SHALL NOT be suppressed.

#### Scenario: Same conflict on every scan
- **WHEN** 10 polls in a row produce the same battery conflict for one device
- **THEN** the log holds that warning once

#### Scenario: Conflict values change
- **WHEN** the conflicting values for that device change
- **THEN** the new conflict is logged once
