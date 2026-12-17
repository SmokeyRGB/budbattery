# tray-status Specification

## Purpose
Shows the tracked device's state in the Windows notification area: which icon variant and level the tray shows for each service snapshot, the tooltip text, the taskbar theme it follows, the icon sizes it provides, and the tray menu.

## Requirements

### Requirement: Icon variant per state
The tray SHALL show the icon variant that ADR 0020 assigns to the tracked device's state:
- S1 and S4: the level variant
- S2: no level yet
- S3 and S5: no device
- S6: disconnected
- S7: not found
- S8: Bluetooth off

Before the first successful scan, the tray SHALL show the no-device variant.

#### Scenario: Live level
- **WHEN** a snapshot arrives in S1 with level 84
- **THEN** the tray shows the level variant with 84

#### Scenario: Stale keeps the level
- **WHEN** a snapshot arrives in S4 with level 40
- **THEN** the tray shows the level variant with 40, the same image as S1 at 40

#### Scenario: No devices known
- **WHEN** a snapshot arrives in S5
- **THEN** the tray shows the no-device variant

#### Scenario: Not scanned yet
- **WHEN** the app has started and no scan has succeeded yet
- **THEN** the tray shows the no-device variant

### Requirement: Disconnected icon shows the last level
In S6 the disconnected variant SHALL show the tracked device's display value, which is its last live value or, if none is known, its stored value. When the display value is unknown it SHALL show `–`.

#### Scenario: Last level known
- **WHEN** a snapshot arrives in S6 and the tracked device's display value is 60
- **THEN** the tray shows the disconnected variant with 60

#### Scenario: No level known
- **WHEN** a snapshot arrives in S6 and the tracked device has no display value
- **THEN** the tray shows the disconnected variant with `–`

### Requirement: Backend errors keep the last icon
When a snapshot carries a backend error, the tray SHALL keep showing the icon for the snapshot's state, which the service keeps from the last successful scan. The error SHALL change only the tooltip.

#### Scenario: Error after success
- **WHEN** the tray shows level 84 in S1 and the next snapshot is the same S1 data with a backend error
- **THEN** the icon still shows 84

### Requirement: Tooltip text
The tooltip SHALL use the ADR 0016 text for the state, with percent written like `84%`:

| State | Tooltip |
|---|---|
| S1, S4 | `{name} — {percent}` |
| S2 | `{name} — no level yet` |
| S3 | `budbattery — no device tracked` |
| S5 | `budbattery — no Bluetooth devices found` |
| S6 | `{name} — not connected` |
| S7 | `{name} — not found` |
| S8 | `budbattery — Bluetooth is off` |
| no scan yet | `budbattery — looking for devices` |

Every text SHALL go through Qt's translation system.

#### Scenario: Live tooltip
- **WHEN** a snapshot arrives in S1 for "Example Buds" at level 10
- **THEN** the tooltip reads `Example Buds — 10%`

#### Scenario: Not found tooltip
- **WHEN** a snapshot arrives in S7 for "Example Headset"
- **THEN** the tooltip reads `Example Headset — not found`

#### Scenario: Before the first scan
- **WHEN** no scan has succeeded yet and no error occurred
- **THEN** the tooltip reads `budbattery — looking for devices`

### Requirement: Tooltip during backend errors
While the snapshot carries a backend error, the tooltip SHALL be the state's tooltip followed by ` · can't update`. When the error comes before any successful scan, the tooltip SHALL read `budbattery — can't read Bluetooth devices`.

#### Scenario: Error after success
- **WHEN** the snapshot is S1 for "Example Buds" at 84 with a backend error
- **THEN** the tooltip reads `Example Buds — 84% · can't update`

#### Scenario: Error before any scan
- **WHEN** the first poll fails with a backend error
- **THEN** the tooltip reads `budbattery — can't read Bluetooth devices`

#### Scenario: Recovery
- **WHEN** a snapshot without an error follows an error
- **THEN** the tooltip loses the ` · can't update` suffix

### Requirement: Tooltip length limit
The tooltip SHALL be at most 127 characters, the Windows limit. When it would be longer, the device name SHALL be shortened and end in `…`, and the rest of the text SHALL stay whole.

#### Scenario: Very long device name
- **WHEN** a snapshot arrives in S1 at 50 for a device whose name is 200 characters long, with a backend error
- **THEN** the tooltip is at most 127 characters, ends in `50% · can't update`, and its name part ends in `…`

### Requirement: Icon updates only on change
The tray SHALL repaint and replace its icon only when the variant, the level shown, the taskbar theme or the set of icon sizes changes. It SHALL replace the tooltip only when its text changes.

#### Scenario: Unchanged poll
- **WHEN** two snapshots in a row are S1 at 84 for the same device
- **THEN** the icon is set once

### Requirement: Follows the taskbar theme at runtime
The tray SHALL paint the icon for the taskbar theme Windows reports (`SystemUsesLightTheme`), not the app theme. When the user switches the taskbar between light and dark, the icon SHALL be set for the new theme at once, without a restart. The app SHALL learn of the change from Windows, not by checking on a timer. If the setting cannot be read, the tray SHALL use the dark theme.

#### Scenario: Taskbar switched to light
- **WHEN** the tray shows a dark-taskbar icon and the taskbar setting changes to light
- **THEN** the icon is set for a light taskbar at once

#### Scenario: Other setting in the same place changes
- **WHEN** a Windows personalisation setting other than the taskbar theme changes (for example the app theme)
- **THEN** the icon is not repainted

### Requirement: Icon set again after Windows restores the tray
After a taskbar theme change, the app SHALL set the current icon and tooltip again within 2 seconds after Windows shows the tray icon again, and at the latest 60 seconds after the change. Windows 10 removes the tray icons for several seconds after a theme switch and then restores its own stored copy (observed on 2026-12-10).

#### Scenario: Windows restores the old icon after the switch
- **WHEN** the taskbar switches to light, Windows removes the tray icon, and about 15 seconds later shows its stored dark-taskbar copy again
- **THEN** within 2 seconds of the icon showing again, the app sets the light-taskbar icon and the current tooltip once more

### Requirement: Theme fallback without change notifications
If Windows refuses to notify the app of theme changes, the app SHALL log a warning once and re-read the taskbar theme with every poll, so a change shows at the latest one poll interval later.

#### Scenario: Notification unavailable
- **WHEN** the change notification cannot be set up and the taskbar switches to light
- **THEN** the icon is repainted for a light taskbar after the next poll

### Requirement: Icon sizes for the tray's screen
The icon SHALL contain images painted at 16, 20, 24 and 32 pixels, plus one painted at 16 × the primary screen's device pixel ratio, rounded to whole pixels, when that size is not already among them. Windows 10 and 11 show the notification area only on the primary screen's taskbar. When the primary screen changes or its scaling changes, the icon SHALL be rebuilt with the new sizes.

#### Scenario: 175% scaling
- **WHEN** the primary screen runs at a device pixel ratio of 1.75
- **THEN** the icon contains images of 16, 20, 24, 28 and 32 pixels, each painted at its own size

#### Scenario: Scaling changed while running
- **WHEN** the primary screen's scaling changes from 100% to 250% while the app runs
- **THEN** the icon is rebuilt and contains a 40-pixel image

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
