# Spec Delta

## MODIFIED Requirements

### Requirement: UI never waits for a scan or a save
Scans and config saves SHALL NOT run on the UI thread. The UI SHALL receive each new snapshot as a notification and SHALL NOT wait on the service's lock to read one. This SHALL include both "Remind again" answers (capability `reminder-handlers`).

#### Scenario: Slow backend
- **WHEN** a scan takes 5 seconds
- **THEN** during those 5 seconds the tray menu opens and responds without delay

#### Scenario: Remind again during a slow save
- **WHEN** a config save takes 2 seconds and the user chooses the "5%" choice of "Remind again" during it
- **THEN** the dialog closes at once, and the follow-up is saved after that save

## ADDED Requirements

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
