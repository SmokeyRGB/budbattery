# Spec Delta

## ADDED Requirements

### Requirement: App settings storage
The configuration SHALL store the app-wide settings in one `settings` object: the poll interval in seconds (`poll_interval_s`: 15, 30 or 60) and the appearance (`appearance`: `system`, `light` or `dark`). A missing object or a missing field SHALL load as its default (30 and `system`). Every save SHALL write both fields. The format version SHALL stay 1. "Start with Windows" SHALL NOT be stored here (capability `autostart`).

#### Scenario: Round trip
- **WHEN** the settings 60 s and `dark` are saved and the configuration is loaded again
- **THEN** the poll interval is 60 s and the appearance is `dark`

#### Scenario: File from an earlier version
- **WHEN** the file has no `settings` object
- **THEN** the poll interval is 30 s and the appearance is `system`, and no warning is logged

### Requirement: Invalid settings
On load, a settings field with an invalid value SHALL fall back to its default with a warning, and the other field SHALL be kept. A `settings` value that is not an object SHALL load as the defaults with a warning. Unknown fields inside `settings` SHALL be kept on save.

#### Scenario: Unsupported interval
- **WHEN** the file holds `"settings": {"poll_interval_s": 45, "appearance": "dark"}`
- **THEN** the poll interval is 30 s with a warning, and the appearance is `dark`

#### Scenario: Unknown field survives
- **WHEN** the file holds `"settings": {"poll_interval_s": 30, "language": "de"}` and the user changes the appearance
- **THEN** the saved file still holds `"language": "de"` inside `settings`

## MODIFIED Requirements

### Requirement: Defaults when no file exists
When the configuration file does not exist, the configuration SHALL load with an empty tracked set, no last-seen records, no reminder entries and the default settings (poll interval 30 s, appearance System). Loading SHALL NOT create the file. The app writes the defaults once at start (capability `app-runtime`, "Config file created on first start").

#### Scenario: Fresh start
- **WHEN** the configuration is loaded for the first time and the file does not exist
- **THEN** nothing is tracked, no reminder entries exist, the poll interval is 30 s, the appearance is System, and loading has not created the file

### Requirement: Unknown keys are preserved
A save SHALL keep top-level keys it does not know, so settings written by a newer version or a later change are not lost. Every save SHALL write a format version of 1.

#### Scenario: Foreign key survives
- **WHEN** the file holds `"future_option": 45` and the user tracks a device
- **THEN** the saved file still holds `"future_option": 45`
