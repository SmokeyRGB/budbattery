# Spec Delta

## ADDED Requirements

### Requirement: One Controls style on every Windows version
The app SHALL use Qt Quick Controls' Basic style on Windows 10 and Windows 11, from source and packaged, so that controls the app does not restyle itself look the same everywhere and the packaged app needs only that style. The style SHALL be set before the first window's QML loads.

#### Scenario: Windows 11
- **WHEN** the app starts on Windows 11, where Qt would pick the FluentWinUI3 style by default
- **THEN** the Basic style is used and every window loads

#### Scenario: Packaged app
- **WHEN** the packaged app starts and opens the popup
- **THEN** the popup loads with the bundled Basic style and the log shows no "module is not installed" error
