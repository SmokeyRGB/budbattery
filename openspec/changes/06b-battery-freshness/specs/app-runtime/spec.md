# Spec Delta

The follow-up delays are 5, 17 and 22 seconds. Set at the gate as 5 and 17 (owner, 2026-12-11); 22 added after the code review (owner, 2026-12-13): a link often comes up just after the immediate poll, so the backend may first see it at the 5-second poll, and 22 = 5 + the 15-second settle time (battery-backend) + 2. ADR 0024.

## MODIFIED Requirements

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

### Requirement: Bursts of changes collapse
Several reports that arrive before the requested poll starts SHALL lead to one poll. Several reports that arrive during one running poll SHALL lead to one queued poll. Each report SHALL restart the follow-up schedule, so a burst leads to one run of the schedule, counted from the last report.

#### Scenario: One connect, many notifications
- **WHEN** one headset connect produces 6 reports within 300 ms
- **THEN** at most two polls run for the burst itself (one immediate, plus at most one queued), followed by one poll at each follow-up delay after the last report

#### Scenario: A report during the schedule
- **WHEN** a second report arrives 10 seconds after the first, before the 17-second follow-up
- **THEN** the pending follow-up is dropped, and follow-up polls run 5, 17 and 22 seconds after the second report

## ADDED Requirements

### Requirement: Follow-ups after start
When the first poll at start has finished, the app SHALL run the follow-up schedule once, counted from the end of that poll, as if a device change had been reported then, so a value that is confirmed by waiting after an app start is shown without waiting for a scheduled poll.

#### Scenario: App starts with the headset connected
- **WHEN** the app starts while the tracked headset is connected with an unchanged 80% and no device change is reported
- **THEN** polls run at start and 5, 17 and 22 seconds after the first poll finished, and the tray icon shows 80% by the 17-second poll

#### Scenario: A report soon after start
- **WHEN** a device change is reported 3 seconds after start
- **THEN** the schedule restarts from that report, as for any report, and the end of the first poll does not restart it again
