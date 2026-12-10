# Spec Delta

## MODIFIED Requirements

### Requirement: One instance per Windows user
Only one instance SHALL run per Windows user. A second start SHALL notify the running instance and exit with code 0 within 2 seconds, without showing a tray icon or writing the config file. The running instance SHALL log the activation and open its popup. Two starts at the same moment SHALL still leave exactly one instance. Instances of different Windows users on the same machine SHALL NOT block each other.

#### Scenario: Second start
- **WHEN** the app runs and the user starts it again
- **THEN** the second process exits with code 0, the running instance logs that it was activated and opens its popup next to the tray icon, and exactly one tray icon remains
