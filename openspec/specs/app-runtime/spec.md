# app-runtime Specification

## Purpose
Runs the app as one background process per Windows user: it starts once, polls the device service on a schedule without blocking the UI, delivers each snapshot to the UI, saves the tracked device's state on quit and on Windows session end, and keeps a log file.

## Requirements

### Requirement: Start without a window
Starting the app (`python -m budbattery` from source, or `budbattery.exe` from the packaged folder) SHALL show only the tray icon, with no window and no console window of its own. The app SHALL keep running until the user quits it or Windows ends the session.

#### Scenario: Normal start
- **WHEN** the app is started and no other instance runs
- **THEN** a tray icon appears, no window opens, and the first poll starts immediately

#### Scenario: Packaged start
- **WHEN** the user double-clicks `budbattery.exe` in the packaged folder and no other instance runs
- **THEN** a tray icon appears, and neither a console window nor any other window opens

### Requirement: One instance per Windows user
Only one instance SHALL run per Windows user. A second start SHALL notify the running instance and exit with code 0 within 2 seconds, without showing a tray icon or writing the config file. The running instance SHALL log the activation and open its popup. Two starts at the same moment SHALL still leave exactly one instance. Instances of different Windows users on the same machine SHALL NOT block each other.

#### Scenario: Second start
- **WHEN** the app runs and the user starts it again
- **THEN** the second process exits with code 0, the running instance logs that it was activated and opens its popup next to the tray icon, and exactly one tray icon remains

### Requirement: Config file created on first start
When the configuration file does not exist at start, the app SHALL write it with the defaults (format version, empty tracked set, no last-seen records, default settings) after it has won the single-instance check. An existing file SHALL NOT be rewritten at start. If the write fails, the app SHALL log it and keep running.

#### Scenario: First start
- **WHEN** the app starts and `%APPDATA%\budbattery\config.json` does not exist
- **THEN** the file exists afterwards with an empty tracked list, a poll interval of 30 s and the appearance System, and nothing is tracked

#### Scenario: Existing file
- **WHEN** the app starts and the file holds a tracked MAC
- **THEN** the file is not rewritten at start and the MAC stays tracked

### Requirement: Recovery after a crash
A leftover from an instance that ended without cleanup SHALL NOT prevent the next start.

#### Scenario: Start after a crash
- **WHEN** the previous instance was killed and the app is started again
- **THEN** it starts normally and shows its tray icon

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

### Requirement: Poll on a device change
When the device-change watcher reports a change, the app SHALL start a poll within 1 second, then one follow-up poll at each delay of the follow-up schedule recorded in ADR 0024 (set from the spike). The last delay SHALL come at least the battery settle time after the first delay, so a value that is confirmed by waiting is shown without waiting for a scheduled poll. The 30-second schedule SHALL continue unchanged.

#### Scenario: Headset connects between ticks
- **WHEN** the tracked headset connects 5 seconds after a scheduled poll
- **THEN** a poll starts within 1 second of the report, follow-up polls start 5, 17 and 22 seconds after the report, and the next scheduled poll still runs 30 seconds after the previous one

#### Scenario: Battery shown after the settle time
- **WHEN** the tracked headset connects with an unchanged 80% and no further report arrives
- **THEN** the tray icon shows no level at first and shows 80% by the 22-second follow-up poll, without waiting for the next scheduled poll

#### Scenario: Link seen only at the first follow-up
- **WHEN** the tracked headset connects with an unchanged 80% and its connected flag is set only after the immediate poll has read it
- **THEN** the tray icon shows 80% after the 22-second follow-up poll, without waiting for the next scheduled poll

#### Scenario: Headset disconnects
- **WHEN** the tracked headset disconnects
- **THEN** the tray icon shows the disconnected state within 2 seconds plus the scan time, without waiting for the next scheduled poll

### Requirement: A change during a running poll is not lost
When a change is reported while a poll is running, the app SHALL NOT start a second poll alongside it. It SHALL remember the request and start one poll as soon as the running poll ends. A scheduled tick during a running poll SHALL still be skipped as before.

#### Scenario: Connect during a slow scan
- **WHEN** the headset connects while a scheduled poll that takes 5 seconds is running
- **THEN** no second poll runs during those 5 seconds, and one poll starts right after the running one ends

### Requirement: Bursts of changes collapse
Several reports that arrive before the requested poll starts SHALL lead to one poll. Several reports that arrive during one running poll SHALL lead to one queued poll. Each report SHALL restart the follow-up schedule, so a burst leads to one run of the schedule, counted from the last report.

#### Scenario: One connect, many notifications
- **WHEN** one headset connect produces 6 reports within 300 ms
- **THEN** at most two polls run for the burst itself (one immediate, plus at most one queued), followed by one poll at each follow-up delay after the last report

#### Scenario: A report during the schedule
- **WHEN** a second report arrives 10 seconds after the first, before the 17-second follow-up
- **THEN** the pending follow-up is dropped, and follow-up polls run 5, 17 and 22 seconds after the second report

### Requirement: Timer-only polling without notifications
When the watcher cannot subscribe, the app SHALL keep polling once at start and every 30 seconds, with no change to icon, tooltip or menu.

#### Scenario: Watcher unavailable
- **WHEN** the watcher reported a failed subscription at start
- **THEN** polls run every 30 seconds and the tooltip carries no error mark because of it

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
1. stop scheduling polls, including queued and follow-up polls
2. remove the device-change subscription
3. wait up to 5 seconds for a running poll to finish
4. persist the tracked device's record by calling the service's close step exactly once
5. remove the tray icon
6. exit with code 0

#### Scenario: Quit while idle
- **WHEN** the user chooses Quit and no poll is running
- **THEN** the tracked device's record is saved once, the icon disappears and the process exits with code 0

#### Scenario: Quit during a poll
- **WHEN** the user chooses Quit while a poll is running and the poll finishes within 5 seconds
- **THEN** the record is saved after that poll's result was applied

#### Scenario: Quit with a follow-up poll pending
- **WHEN** the user chooses Quit 1 second after a device change, before its follow-up poll
- **THEN** the follow-up poll does not run, the record is saved once and the process exits with code 0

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

### Requirement: Follow-ups after start
When the first poll at start has finished, the app SHALL run the follow-up schedule once, counted from the end of that poll, as if a device change had been reported then, so a value that is confirmed by waiting after an app start is shown without waiting for a scheduled poll.

#### Scenario: App starts with the headset connected
- **WHEN** the app starts while the tracked headset is connected with an unchanged 80% and no device change is reported
- **THEN** polls run at start and 5, 17 and 22 seconds after the first poll finished, and the tray icon shows 80% by the 17-second poll

#### Scenario: A report soon after start
- **WHEN** a device change is reported 3 seconds after start
- **THEN** the schedule restarts from that report, as for any report, and the end of the first poll does not restart it again

### Requirement: No reminder is lost
Every reminder that a poll fires SHALL reach the reminder handlers exactly once, even when the poll's snapshot is not passed on because a newer snapshot (for example from selecting a device) was passed on first.

#### Scenario: Selection during the firing poll
- **WHEN** a poll fires the 15% rule, and a device selection that started during that poll delivers its snapshot first
- **THEN** the 15% reminder is still handled, once, and the older snapshot is not shown

#### Scenario: Quit during a poll
- **WHEN** the app is quitting and a poll that fires a reminder finishes afterwards
- **THEN** the reminder is not handled

### Requirement: Poll when a timed follow-up is due
When a timed follow-up is set, the app SHALL start a poll at its due time, in addition to the regular polls (capability `reminder-rules`, "Timed follow-up fires once"). A poll already running at that time SHALL count.

#### Scenario: Due between regular polls
- **WHEN** the poll interval is 60 seconds and a follow-up after 1 minute is set 20 seconds after a poll
- **THEN** a poll starts when it is due, 1 minute after it was set, and not only at the next regular poll

#### Scenario: Quit before due
- **WHEN** a timed follow-up is pending and the app quits
- **THEN** no poll is started for it after quit

### Requirement: A settings change is not lost on quit
A settings change made in the Settings window SHALL be saved, also when the user quits right after making it.

#### Scenario: Quit right after a change
- **WHEN** the user chooses "Dark" and quits the app within one second
- **THEN** the configuration file holds `"appearance": "dark"` after the app has exited

### Requirement: Window icon
Every window of the app SHALL show the app icon (the exe's icon) in the taskbar and in Alt+Tab, packaged and from source.

#### Scenario: Settings window in the taskbar
- **WHEN** the user opens the Settings window or the Reminders window
- **THEN** its taskbar button shows the app icon, not Windows' default window icon
