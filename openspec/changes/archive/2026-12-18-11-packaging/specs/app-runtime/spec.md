# Spec Delta

## ADDED Requirements

### Requirement: Window icon
Every window of the app SHALL show the app icon (the exe's icon) in the taskbar and in Alt+Tab, packaged and from source.

#### Scenario: Settings window in the taskbar
- **WHEN** the user opens the Settings window or the Reminders window
- **THEN** its taskbar button shows the app icon, not Windows' default window icon

## MODIFIED Requirements

### Requirement: Start without a window
Starting the app (`python -m budbattery` from source, or `budbattery.exe` from the packaged folder) SHALL show only the tray icon, with no window and no console window of its own. The app SHALL keep running until the user quits it or Windows ends the session.

#### Scenario: Normal start
- **WHEN** the app is started and no other instance runs
- **THEN** a tray icon appears, no window opens, and the first poll starts immediately

#### Scenario: Packaged start
- **WHEN** the user double-clicks `budbattery.exe` in the packaged folder and no other instance runs
- **THEN** a tray icon appears, and neither a console window nor any other window opens
