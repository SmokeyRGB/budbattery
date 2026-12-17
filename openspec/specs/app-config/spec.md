# app-config Specification

## Purpose

Stores the user's configuration between runs in one file in the user's application data folder: today the tracked device set and the tracked devices' last-seen records, later the other settings.

## Requirements

### Requirement: Configuration file location
The configuration SHALL be one UTF-8 JSON file named `config.json` in a `budbattery` folder inside the user's roaming application data folder (`%APPDATA%`). The folder SHALL be created on the first write. Nothing SHALL be written inside the program's own folder or the repository.

#### Scenario: First save creates the folder
- **WHEN** no `budbattery` folder exists and the user tracks a device
- **THEN** `%APPDATA%\budbattery\config.json` exists and holds the tracked MAC

### Requirement: Defaults when no file exists
When the configuration file does not exist, the configuration SHALL load with an empty tracked set, no last-seen records, no reminder entries and the default settings (poll interval 30 s, appearance System). Loading SHALL NOT create the file. The app writes the defaults once at start (capability `app-runtime`, "Config file created on first start").

#### Scenario: Fresh start
- **WHEN** the configuration is loaded for the first time and the file does not exist
- **THEN** nothing is tracked, no reminder entries exist, the poll interval is 30 s, the appearance is System, and loading has not created the file

### Requirement: Tracked device set storage
The tracked set SHALL be stored as a list of MACs in the form `AA:BB:CC:DD:EE:FF`. Loading SHALL first normalise each entry and each record key (upper case, `-` replaced by `:`), then drop any entry that is still not a valid MAC, with a warning, and keep the rest. An empty list SHALL mean nothing is tracked.

#### Scenario: Hand-edited MAC
- **WHEN** the stored list is `["02-00-00-00-00-0a"]`
- **THEN** the tracked set is `{02:00:00:00:00:0A}`

#### Scenario: Round trip
- **WHEN** `02:00:00:00:00:01` is saved as tracked and the configuration is loaded again
- **THEN** the tracked set is `{02:00:00:00:00:01}`

#### Scenario: Invalid entry
- **WHEN** the stored list is `["02:00:00:00:00:01", "garbage"]`
- **THEN** the tracked set is `{02:00:00:00:00:01}` and a warning is logged

### Requirement: Last-seen records
For each tracked MAC the configuration SHALL store at most one record. A record holds the device name and, once known, the last live battery value (integer 0 to 100) and the last-seen time (UTC). Value and time SHALL be both present or both absent. Records for MACs that are no longer tracked SHALL be removed on the next save. A record with an invalid field SHALL be dropped on load, with a warning.

#### Scenario: Record round trip
- **WHEN** a record for `02:00:00:00:00:01` with name "Example Buds", 80% and 2026-12-09 09:00 UTC is saved and loaded
- **THEN** the loaded record has the same name, value and time

#### Scenario: Name-only record
- **WHEN** a record for `02:00:00:00:00:01` with name "Example Buds" and no value or time is saved and loaded
- **THEN** the loaded record has the name and no value or time

#### Scenario: Value without time
- **WHEN** a stored record has a battery value but no last-seen time
- **THEN** the record is dropped on load and a warning is logged

#### Scenario: Untracked device's record is removed
- **WHEN** `02:00:00:00:00:01` has a record and the user tracks `02:00:00:00:00:02`
- **THEN** after the save the file holds no record for `02:00:00:00:00:01`

### Requirement: Safe writes
Each save SHALL write the whole configuration to a temporary file in the same folder and then replace `config.json` with it. A crash during a save therefore leaves either the old or the new file, never a partial one.

#### Scenario: Interrupted save
- **WHEN** a save fails after the temporary file was written but before it replaced `config.json`
- **THEN** `config.json` still holds the previous configuration

### Requirement: Damaged file recovery
If `config.json` cannot be parsed as JSON for any reason (including nesting too deep) or its top level is not an object, loading SHALL rename it to `config.json.bad` and log an error. Loading SHALL then continue with the defaults. The app SHALL NOT stop because of a damaged file. A UTF-8 byte order mark at the start of the file SHALL NOT count as damage.

#### Scenario: Truncated file
- **WHEN** `config.json` contains `{"tracked": ["02:00`
- **THEN** it is renamed to `config.json.bad`, an error is logged, and nothing is tracked

#### Scenario: Byte order mark
- **WHEN** `config.json` was saved by an editor as UTF-8 with a byte order mark and tracks `02:00:00:00:00:01`
- **THEN** it loads normally and `02:00:00:00:00:01` is tracked

#### Scenario: Nesting too deep
- **WHEN** `config.json` contains 100,000 nested `[`
- **THEN** it is renamed to `config.json.bad` and loading does not raise

### Requirement: Earlier damaged files are kept
An existing `config.json.bad` SHALL be kept. A newly damaged file SHALL then be renamed to the first free name of `config.json.bad.1`, `config.json.bad.2` and so on.

#### Scenario: Second damaged file
- **WHEN** `config.json.bad` already exists and `config.json` is damaged again
- **THEN** the earlier `config.json.bad` is unchanged and the new damaged file is renamed to `config.json.bad.1`

### Requirement: Read failure protects the file
If `config.json` cannot be checked or read (for example, another program holds it), or a damaged file cannot be renamed to `config.json.bad`, or its `version` is present but not a whole number of 1 or lower (a newer or unknown format), loading SHALL continue with the defaults (or, for such a version, with what it can read) and log an error. Every save in that session SHALL then be refused so the file is not overwritten. The app SHALL keep working with the in-memory values.

#### Scenario: File locked at startup
- **WHEN** reading `config.json` fails with a permission error at startup and the user then tracks a device
- **THEN** the device is tracked in memory, the save is refused with an error logged, and `config.json` is unchanged

#### Scenario: Newer format version
- **WHEN** `config.json` has `"version": 2` and the user tracks a device
- **THEN** the save is refused with an error logged and `config.json` is unchanged

#### Scenario: Unknown version value
- **WHEN** `config.json` has `"version": "2"` or `"version": 2.0` and the user tracks a device
- **THEN** the save is refused and `config.json` is unchanged

### Requirement: Refused saves are logged once
In a session whose saves are refused, the first refusal SHALL log an error and later refusals SHALL log at debug level.

#### Scenario: Repeated refusals
- **WHEN** the store is read-only and three saves are attempted
- **THEN** one error is logged and the later refusals log at debug level

### Requirement: Saves never raise
A save SHALL NOT raise any exception to the caller and SHALL leave no temporary file behind. A device name that cannot be encoded as UTF-8 SHALL be written with replacement characters.

#### Scenario: Malformed device name
- **WHEN** the tracked device's name contains an unpaired surrogate character
- **THEN** the save succeeds with a replacement character in the name and no `.tmp` file remains

### Requirement: Duplicate record keys
When two record keys normalise to the same MAC, loading SHALL keep the first and log a warning.

#### Scenario: Lower- and upper-case key
- **WHEN** the file holds records under `02:00:00:00:00:0a` and then `02:00:00:00:00:0A`
- **THEN** the first record is kept and a warning is logged

### Requirement: Unknown keys are preserved
A save SHALL keep top-level keys it does not know, so settings written by a newer version or a later change are not lost. Every save SHALL write a format version of 1.

#### Scenario: Foreign key survives
- **WHEN** the file holds `"future_option": 45` and the user tracks a device
- **THEN** the saved file still holds `"future_option": 45`

### Requirement: Write failures do not stop the app
If a save fails (for example, the folder is not writable), the error SHALL be logged and the app SHALL keep the new values in memory. The next save SHALL try again.

#### Scenario: Read-only folder
- **WHEN** saving the tracked set fails with a permission error
- **THEN** an error is logged, the service still treats the new device as tracked, and no exception reaches the caller

### Requirement: Reminder entries storage
The configuration SHALL store at most one reminder entry per MAC: its rules (level, actions, tone), the levels of the rules that have fired, and the pending follow-up, if any. Entries of devices that are no longer tracked SHALL be kept. The format version SHALL stay 1.

#### Scenario: Round trip
- **WHEN** an entry for `02:00:00:00:00:01` with rules at 40% (toast) and 15% (tone, default tone), the 40% rule fired, and a follow-up at 7% is saved and loaded
- **THEN** the loaded entry has the same rules, fired flags and follow-up

#### Scenario: Untracked device keeps its entry
- **WHEN** `02:00:00:00:00:01` has a reminder entry and the user tracks `02:00:00:00:00:02`
- **THEN** after the save the file still holds the entry for `02:00:00:00:00:01`

#### Scenario: Empty rule list is kept
- **WHEN** an entry with an empty rule list is saved and loaded
- **THEN** the loaded entry has no rules

### Requirement: Invalid reminder data
On load, an invalid rule SHALL be dropped with a warning and the entry's other rules kept. An unknown action SHALL be dropped with a warning, and a rule left with no actions SHALL be dropped. A second rule with the same level SHALL be dropped with a warning. An invalid fired level or follow-up SHALL be dropped with a warning. An entry that is not an object, or whose rule list is not a list, SHALL be dropped with a warning.

#### Scenario: Rule out of range
- **WHEN** an entry holds rules at 150% and 15%
- **THEN** the 150% rule is dropped with a warning and the 15% rule is kept

#### Scenario: Unknown action
- **WHEN** a rule at 15% holds the actions tone and `vibrate`
- **THEN** `vibrate` is dropped with a warning and the rule keeps the tone action

#### Scenario: Damaged entry
- **WHEN** the entry for the tracked device is a string
- **THEN** it is dropped with a warning and the device gets the default rule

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
