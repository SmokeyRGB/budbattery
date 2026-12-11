## REMOVED Requirements

### Requirement: Device rows
**Reason**: The list is no longer read-only; the requirement's last sentence and its "Read-only" scenario are false once rows can be selected.
**Migration**: Replaced by "Device row content" (row look) and "Select a device to track" (behaviour).

## MODIFIED Requirements

### Requirement: Keyboard use
Tab SHALL move focus through the popup's interactive elements in reading order: Refresh, the device rows and subgroup headers as they appear in the list, Quit. Enter and Space SHALL activate the focused element. Each SHALL show the focus indicator from the ui-theme capability. A focused row that is partly outside the visible part of the list SHALL be scrolled into view.

#### Scenario: Tab to Refresh
- **WHEN** the popup has just opened and the user presses Tab
- **THEN** Refresh shows the focus indicator

#### Scenario: Tab into the list
- **WHEN** Refresh has focus and the user presses Tab
- **THEN** the first device row shows the focus indicator

#### Scenario: Focused row scrolls into view
- **WHEN** "Not connected" holds 40 devices and is expanded, and the user tabs to the 30th row
- **THEN** that row is fully visible in the list

## ADDED Requirements

### Requirement: Device row content
Every row SHALL show the device's name and a radio indicator at its right edge: filled for the tracked device, empty for the others. A connected row SHALL also show `84%` or `—` without a level, and a bar coloured by battery status. Its second line SHALL read "Tracked in tray" for the tracked device and "Connected" otherwise. The tracked row SHALL have the selected fill. A row SHALL expose its tracked state and name to assistive technology. The list SHALL have the heading "Track this device".

#### Scenario: Tracked connected row
- **WHEN** the tracked device is connected at 84%
- **THEN** its row shows "Tracked in tray", `84%`, a filled radio indicator and the selected fill

#### Scenario: Untracked connected row
- **WHEN** another device is connected at 52%
- **THEN** its row shows "Connected", `52%`, an empty radio indicator and no selected fill

#### Scenario: Tracked row that is not connected
- **WHEN** the tracked device is not connected
- **THEN** its row stays muted, has no bar, and shows a filled radio indicator and the selected fill

### Requirement: Select a device to track
Activating a device row by click, Enter or Space SHALL make that device the tracked device and replace the previous one. Connected and not-connected devices SHALL be selectable. Activating the tracked device's row again SHALL change nothing. A selection SHALL NOT close the popup. The list SHALL offer no way to track nothing.

#### Scenario: Select a connected device
- **WHEN** "Example Buds" is tracked and the user clicks the row of the connected "Example Headset"
- **THEN** "Example Headset" is tracked, its row shows "Tracked in tray", and "Example Buds" shows "Connected"

#### Scenario: Select a device that is not connected
- **WHEN** the user presses Enter on the row of "Example Speaker", which is not connected
- **THEN** the card shows "Example Speaker" with the status line "Not connected · …" (S6)

#### Scenario: Select the tracked device again
- **WHEN** the user clicks the row of the device that is already tracked
- **THEN** the tracked device, the card and the list stay as they were

#### Scenario: Select while nothing is tracked
- **WHEN** the card shows S3 and the user selects "Example Buds"
- **THEN** the card shows "Example Buds" in S1 or S2, and the popup stays open

#### Scenario: The previous tracked device was not found
- **WHEN** the card shows S7 for "Example Earphones" and the user selects "Example Buds"
- **THEN** "Example Buds" is tracked and the S7 card is gone

#### Scenario: Selection persists
- **WHEN** the user selects "Example Headset" and restarts the app
- **THEN** "Example Headset" is still the tracked device, shown as connected or not as it is

### Requirement: Selection takes effect at once
After a selection, the card, the list, the tray icon and the tray tooltip SHALL show the new tracked device without waiting for the next poll. The selection SHALL be saved without blocking the popup: the popup SHALL stay responsive while the configuration file is written.

#### Scenario: Immediate card and tray
- **WHEN** the user selects "Example Headset" (52%) while "Example Buds" (84%) was tracked and the next poll is 25 s away
- **THEN** the card shows "Example Headset" and `52%`, and the tray icon and tooltip show 52% and "Example Headset", within the same second

#### Scenario: Slow disk
- **WHEN** saving the configuration takes 2 s and the user selects a device
- **THEN** the popup keeps responding to input during that time, and shows the new device when the save is done

#### Scenario: Save fails
- **WHEN** the configuration file cannot be written during a selection
- **THEN** the store logs the failure, the new device is tracked for the rest of the session, and the app keeps running (the choice is lost at the next start)

### Requirement: Selection cannot target a removed device
A row SHALL select the device it was built for even when a new snapshot arrives between the user's pointing at it and the click. A device that has left the list SHALL NOT be selectable.

#### Scenario: Snapshot arrives under the pointer
- **WHEN** a snapshot reorders the list at the moment the user clicks the row of "Example Headset"
- **THEN** "Example Headset" is tracked, not the device that moved into its place
