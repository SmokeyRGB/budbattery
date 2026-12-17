# Spec Delta

## ADDED Requirements

### Requirement: A settings change is not lost on quit
A settings change made in the Settings window SHALL be saved, also when the user quits right after making it.

#### Scenario: Quit right after a change
- **WHEN** the user chooses "Dark" and quits the app within one second
- **THEN** the configuration file holds `"appearance": "dark"` after the app has exited

## MODIFIED Requirements

### Requirement: Config file created on first start
When the configuration file does not exist at start, the app SHALL write it with the defaults (format version, empty tracked set, no last-seen records, default settings) after it has won the single-instance check. An existing file SHALL NOT be rewritten at start. If the write fails, the app SHALL log it and keep running.

#### Scenario: First start
- **WHEN** the app starts and `%APPDATA%\budbattery\config.json` does not exist
- **THEN** the file exists afterwards with an empty tracked list, a poll interval of 30 s and the appearance System, and nothing is tracked

#### Scenario: Existing file
- **WHEN** the app starts and the file holds a tracked MAC
- **THEN** the file is not rewritten at start and the MAC stays tracked

### Requirement: Poll schedule
The app SHALL poll the device service once at start and then every poll interval: the configured value (capability `app-settings`), 30 seconds by default. When the interval changes while the app runs, the next scheduled poll SHALL come one new interval after the change, without an extra poll. Polls SHALL NOT overlap: when a poll is still running at a scheduled time, that tick SHALL be skipped.

#### Scenario: Slow scan
- **WHEN** a scan takes 45 seconds and the interval is 30 seconds
- **THEN** no second poll starts while it runs, and the next poll starts at the first tick after it finished

#### Scenario: Configured interval at start
- **WHEN** the configuration holds a poll interval of 60 s and the app starts
- **THEN** the app polls once at start and then every 60 seconds

#### Scenario: Interval changed while running
- **WHEN** the interval is 30 s and the user chooses 15 s
- **THEN** no poll starts because of the change, and scheduled polls follow every 15 seconds from the change on

### Requirement: UI never waits for a scan or a save
Scans and config saves SHALL NOT run on the UI thread. The UI SHALL receive each new snapshot as a notification and SHALL NOT wait on the service's lock to read one. This SHALL include both "Remind again" answers (capability `reminder-handlers`), rule edits (capability `reminder-settings`), the copy and deletion of an uploaded tone (capability `custom-tones`), and settings changes (capability `app-settings`).

#### Scenario: Slow backend
- **WHEN** a scan takes 5 seconds
- **THEN** during those 5 seconds the tray menu opens and responds without delay

#### Scenario: Remind again during a slow save
- **WHEN** a config save takes 2 seconds and the user chooses the "5%" choice of "Remind again" during it
- **THEN** the dialog closes at once, and the follow-up is saved after that save

#### Scenario: Rule edit during a slow scan
- **WHEN** a scan takes 5 seconds and the user deletes a rule during it
- **THEN** the Reminders window stays responsive, and the list shows the rule removed once the change is saved

#### Scenario: Slow tone copy
- **WHEN** copying an uploaded tone takes 3 seconds
- **THEN** the Reminders window stays responsive and shows "Copying …" for the tone

#### Scenario: Setting changed during a slow scan
- **WHEN** a scan takes 5 seconds and the user chooses "Dark" during it
- **THEN** the windows switch to dark at once, and the setting is saved after the scan
