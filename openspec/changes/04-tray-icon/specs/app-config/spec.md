# Spec Delta

## MODIFIED Requirements

### Requirement: Defaults when no file exists
When the configuration file does not exist, the configuration SHALL load with an empty tracked set and no last-seen records. Loading SHALL NOT create the file. The app writes the defaults once at start (capability `app-runtime`, "Config file created on first start").

#### Scenario: Fresh start
- **WHEN** the configuration is loaded for the first time and the file does not exist
- **THEN** nothing is tracked and loading has not created the file
