# Spec Delta

## MODIFIED Requirements

### Requirement: Tray menu items
The tray's context menu SHALL hold "Open budbattery", "Settings", a separator and "Quit", in that order. "Open budbattery" SHALL open the popup; "Settings" SHALL open the Settings window (capability `app-settings`); "Quit" SHALL quit the app.

#### Scenario: Quit from the menu
- **WHEN** the user right-clicks the tray icon and chooses "Quit"
- **THEN** the app shuts down as the app-runtime capability defines and the icon disappears

#### Scenario: Open from the menu
- **WHEN** the user right-clicks the tray icon and chooses "Open budbattery"
- **THEN** the menu closes and the popup opens next to the tray icon

#### Scenario: Settings from the menu
- **WHEN** the user right-clicks the tray icon and chooses "Settings"
- **THEN** the menu closes and the Settings window opens in front

### Requirement: Tray menu look
The menu SHALL be drawn by the app with tokens: rounded corners, a soft shadow, no check-mark column, and the hover and keyboard-focus states of the design components. Each item SHALL have an icon to the left of its text (open, settings, quit), drawn in the palette's muted text colour; the texts SHALL be drawn in the palette's standard text colour, with no status or error colour. The icons SHALL be crisp at 100%, 125%, 150% and 200% scaling.

#### Scenario: Standard text colour
- **WHEN** the menu is open
- **THEN** "Open budbattery", "Settings" and "Quit" are drawn in the standard text colour, each with its icon to the left and no check-mark column

#### Scenario: Hover
- **WHEN** the pointer rests on "Quit"
- **THEN** only "Quit" shows the hover background

#### Scenario: Icons follow the menu palette
- **WHEN** the taskbar is dark and the menu opens
- **THEN** the icons are drawn in the dark palette's muted text colour
