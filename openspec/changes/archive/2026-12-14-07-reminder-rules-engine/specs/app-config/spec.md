# Spec Delta

## MODIFIED Requirements

### Requirement: Defaults when no file exists
When the configuration file does not exist, the configuration SHALL load with an empty tracked set, no last-seen records and no reminder entries. Loading SHALL NOT create the file. The app writes the defaults once at start (capability `app-runtime`, "Config file created on first start").

#### Scenario: Fresh start
- **WHEN** the configuration is loaded for the first time and the file does not exist
- **THEN** nothing is tracked, no reminder entries exist, and loading has not created the file

## ADDED Requirements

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
