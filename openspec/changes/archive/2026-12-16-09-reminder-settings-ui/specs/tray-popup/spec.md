# Spec Delta

## ADDED Requirements

### Requirement: Reminders button on the tracked card
Whenever a device is tracked, the tracked device's card SHALL have a Reminders button with a bell icon, in every card state. It SHALL open the Reminders window as the reminder-settings capability defines. With nothing tracked there SHALL be no Reminders button. The button SHALL never be shown disabled.

#### Scenario: Open reminders
- **WHEN** the card shows `Example Buds` and the user activates its Reminders button
- **THEN** the popup closes and the window "Reminders — Example Buds" opens in front

#### Scenario: Tracked device not connected
- **WHEN** the tracked device is not connected (S6)
- **THEN** the card still has the Reminders button

#### Scenario: Nothing tracked
- **WHEN** nothing is tracked (S3)
- **THEN** the card has no Reminders button

## MODIFIED Requirements

### Requirement: Keyboard use
Tab SHALL move focus through the popup's interactive elements in reading order: Refresh, the card's Reminders button when it is shown, the device rows and subgroup headers as they appear in the list, Quit. Enter and Space SHALL activate the focused element. Each SHALL show the focus indicator from the ui-theme capability. A focused row that is partly outside the visible part of the list SHALL be scrolled into view.

#### Scenario: Tab to Refresh
- **WHEN** the popup has just opened and the user presses Tab
- **THEN** Refresh shows the focus indicator

#### Scenario: Tab to Reminders
- **WHEN** a device is tracked, Refresh has focus and the user presses Tab
- **THEN** the card's Reminders button shows the focus indicator

#### Scenario: Tab into the list
- **WHEN** nothing is tracked, Refresh has focus and the user presses Tab
- **THEN** the first device row shows the focus indicator

#### Scenario: Focused row scrolls into view
- **WHEN** "Not connected" holds 40 devices and is expanded, and the user tabs to the 30th row
- **THEN** that row is fully visible in the list
