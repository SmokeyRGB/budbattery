# Spec Delta

## ADDED Requirements

### Requirement: Settings button in the header
The popup header SHALL have a Settings button with a gear icon to the right of Refresh, in every popup state. It SHALL close the popup and open the Settings window as the app-settings capability defines. It SHALL never be shown disabled.

#### Scenario: Open settings
- **WHEN** the popup is open and the user activates the Settings button
- **THEN** the popup closes and the window "budbattery Settings" opens in front

#### Scenario: Nothing tracked
- **WHEN** nothing is tracked (S3)
- **THEN** the header still has the Settings button

## MODIFIED Requirements

### Requirement: Footer
The footer SHALL show "Polling every {n} s" with the app's current poll interval in seconds and a "Quit budbattery" button that quits the app as the app-runtime capability defines. When the poll interval changes, the footer SHALL show the new value without the popup being reopened.

#### Scenario: Interval shown
- **WHEN** the poll interval is 30 seconds
- **THEN** the footer reads "Polling every 30 s"

#### Scenario: Interval changed
- **WHEN** the user chooses 60 s in the Settings window and then opens the popup
- **THEN** the footer reads "Polling every 60 s"

#### Scenario: Quit from the popup
- **WHEN** the user activates "Quit budbattery"
- **THEN** the app shuts down and the tray icon disappears

### Requirement: Keyboard use
Tab SHALL move focus through the popup's interactive elements in reading order: Refresh, Settings, the card's Reminders button when it is shown, the device rows and subgroup headers as they appear in the list, Quit. Enter and Space SHALL activate the focused element. Each SHALL show the focus indicator from the ui-theme capability. A focused row that is partly outside the visible part of the list SHALL be scrolled into view.

#### Scenario: Tab to Refresh
- **WHEN** the popup has just opened and the user presses Tab
- **THEN** Refresh shows the focus indicator

#### Scenario: Tab to Settings
- **WHEN** Refresh has focus and the user presses Tab
- **THEN** the Settings button shows the focus indicator

#### Scenario: Tab to Reminders
- **WHEN** a device is tracked, the Settings button has focus and the user presses Tab
- **THEN** the card's Reminders button shows the focus indicator

#### Scenario: Tab into the list
- **WHEN** nothing is tracked, the Settings button has focus and the user presses Tab
- **THEN** the first device row shows the focus indicator

#### Scenario: Focused row scrolls into view
- **WHEN** "Not connected" holds 40 devices and is expanded, and the user tabs to the 30th row
- **THEN** that row is fully visible in the list
