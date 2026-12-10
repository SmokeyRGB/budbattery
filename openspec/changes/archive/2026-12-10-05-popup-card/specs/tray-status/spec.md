# Spec Delta

## ADDED Requirements

### Requirement: Tray menu items
The tray's context menu SHALL hold "Open budbattery", a separator and "Quit", in that order. "Open budbattery" SHALL open the popup; "Quit" SHALL quit the app.

#### Scenario: Quit from the menu
- **WHEN** the user right-clicks the tray icon and chooses "Quit"
- **THEN** the app shuts down as the app-runtime capability defines and the icon disappears

#### Scenario: Open from the menu
- **WHEN** the user right-clicks the tray icon and chooses "Open budbattery"
- **THEN** the menu closes and the popup opens next to the tray icon

### Requirement: Tray menu look
The menu SHALL be drawn by the app with tokens: rounded corners, a soft shadow, no check-mark or icon column, and the hover and keyboard-focus states of the design components. Both items SHALL be drawn in the palette's standard text colour, with no status or error colour.

#### Scenario: Standard text colour
- **WHEN** the menu is open
- **THEN** "Open budbattery" and "Quit" are drawn in the standard text colour, with no check-mark column to their left

#### Scenario: Hover
- **WHEN** the pointer rests on "Quit"
- **THEN** only "Quit" shows the hover background

### Requirement: Tray menu follows the taskbar theme
The menu's palette SHALL follow the taskbar theme, like the tray icon, not the app theme. A theme change SHALL apply the next time the menu opens.

#### Scenario: Dark taskbar, light apps
- **WHEN** Windows apps use light mode, the taskbar is dark and the user opens the menu
- **THEN** the menu uses the dark palette

### Requirement: Tray menu keyboard and dismissal
The menu SHALL be usable with the keyboard (arrow keys, Enter, Esc) and SHALL close without action when the user clicks elsewhere.

#### Scenario: Keyboard
- **WHEN** the menu is open and the user presses Down until "Quit" is highlighted, then Enter
- **THEN** the app quits

#### Scenario: Click elsewhere
- **WHEN** the menu is open and the user clicks the desktop
- **THEN** the menu closes and nothing else happens

## REMOVED Requirements

### Requirement: Tray menu
**Reason**: In change 04's check 8.3 (2026-12-10) the owner asked for a custom, token-styled menu, which replaces the native menu that held only "Quit".
**Migration**: See "Tray menu items", "Tray menu look", "Tray menu follows the taskbar theme" and "Tray menu keyboard and dismissal" above. "Quit" keeps its behaviour, and the menu gains "Open budbattery".

### Requirement: Left click does nothing yet
**Reason**: Change 05 adds the popup; a left click on the tray icon now opens or closes it.
**Migration**: See the `tray-popup` capability, requirement "Open from the tray icon".
