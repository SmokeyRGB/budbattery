# Spec Delta

## MODIFIED Requirements

### Requirement: UI never waits for a scan or a save
Scans and config saves SHALL NOT run on the UI thread. The UI SHALL receive each new snapshot as a notification and SHALL NOT wait on the service's lock to read one. This SHALL include both "Remind again" answers (capability `reminder-handlers`), rule edits (capability `reminder-settings`), and the copy and deletion of an uploaded tone (capability `custom-tones`).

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
