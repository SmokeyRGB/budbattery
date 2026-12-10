# Spec Delta

## ADDED Requirements

### Requirement: Poll on a device change
When the device-change watcher reports a change, the app SHALL start a poll within 1 second, and one follow-up poll after the follow-up delay recorded in ADR 0022 (set from the spike), so a battery value that Windows stores after the connection is still picked up. The 30-second schedule SHALL continue unchanged.

#### Scenario: Headset connects between ticks
- **WHEN** the tracked headset connects 5 seconds after a scheduled poll
- **THEN** a poll starts within 1 second of the report, a second poll starts after the follow-up delay, and the next scheduled poll still runs 30 seconds after the previous one

#### Scenario: Headset disconnects
- **WHEN** the tracked headset disconnects
- **THEN** the tray icon shows the disconnected state within 2 seconds plus the scan time, without waiting for the next scheduled poll

### Requirement: A change during a running poll is not lost
When a change is reported while a poll is running, the app SHALL NOT start a second poll alongside it. It SHALL remember the request and start one poll as soon as the running poll ends. A scheduled tick during a running poll SHALL still be skipped as before.

#### Scenario: Connect during a slow scan
- **WHEN** the headset connects while a scheduled poll that takes 5 seconds is running
- **THEN** no second poll runs during those 5 seconds, and one poll starts right after the running one ends

### Requirement: Bursts of changes collapse
Several reports that arrive before the requested poll starts SHALL lead to one poll. Several reports that arrive during one running poll SHALL lead to one queued poll. Each report SHALL restart the wait for the follow-up poll, so a burst leads to one follow-up poll, after the last report.

#### Scenario: One connect, many notifications
- **WHEN** one headset connect produces 6 reports within 300 ms
- **THEN** at most two polls run for the burst itself (one immediate, plus at most one queued), followed by one follow-up poll after the delay

### Requirement: Timer-only polling without notifications
When the watcher cannot subscribe, the app SHALL keep polling once at start and every 30 seconds, with no change to icon, tooltip or menu.

#### Scenario: Watcher unavailable
- **WHEN** the watcher reported a failed subscription at start
- **THEN** polls run every 30 seconds and the tooltip carries no error mark because of it

## MODIFIED Requirements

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
