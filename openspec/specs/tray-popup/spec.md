# tray-popup Specification

## Purpose
The popup is the app's main screen. It opens from the tray icon, explains the tracked device's state (S1–S8, ADR 0016), and lists every Bluetooth device Windows knows, grouped by connection.

## Requirements

### Requirement: Open from the tray icon
A left click on the tray icon SHALL open the popup when it is closed and close it when it is open. A click on the tray icon that closed the popup by taking its focus SHALL NOT reopen it, however long the button is held. When the icon's position is unknown, a click within 300 ms after a focus-loss close SHALL NOT reopen it. A double click SHALL behave like one click.

#### Scenario: Open
- **WHEN** the popup is closed and the user left-clicks the tray icon
- **THEN** the popup opens next to the tray icon and takes keyboard focus

#### Scenario: Click on the icon while open
- **WHEN** the popup is open and the user left-clicks the tray icon
- **THEN** the popup closes and stays closed

#### Scenario: Slow click on the icon while open
- **WHEN** the popup is open and the user presses the tray icon, holds the button for 1 s and releases it
- **THEN** the popup closes and stays closed

#### Scenario: Click elsewhere, then on the icon
- **WHEN** the popup is open, the user clicks another window and then clicks the tray icon 0.2 s later
- **THEN** the popup opens again

### Requirement: Close
The popup SHALL close when it loses focus, when the user presses Esc, and on a tray icon click while it is open. Closing SHALL fade the content out before the window hides, so the next open never shows the previous content for a moment.

#### Scenario: Focus loss
- **WHEN** the popup is open and the user clicks another window
- **THEN** the popup closes

#### Scenario: Esc
- **WHEN** the popup has focus and the user presses Esc
- **THEN** the popup closes

#### Scenario: No flicker on reopen
- **WHEN** the popup showing S1 at 84% is closed and later opened showing 70%
- **THEN** no frame showing 84% appears during the open

### Requirement: Position next to the tray
The popup SHALL appear next to the tray icon on the taskbar's side of the screen the icon is on, `gutterSm` (8 px) away from the taskbar, and SHALL lie entirely within that screen's work area. When Windows does not report the icon's position, the popup SHALL appear in the corner of the primary screen's work area nearest the taskbar.

#### Scenario: Taskbar at the bottom
- **WHEN** the taskbar is at the bottom and the user opens the popup
- **THEN** the popup's bottom edge is 8 px above the taskbar and its right edge is aligned with the icon's right edge, clamped to the work area

#### Scenario: Taskbar on the left
- **WHEN** the taskbar is on the left edge
- **THEN** the popup's left edge is 8 px right of the taskbar and the popup lies within the work area

#### Scenario: Auto-hidden taskbar
- **WHEN** the taskbar is set to hide automatically, so the work area equals the whole screen, and the taskbar is on the top edge
- **THEN** the popup opens below the tray icon on the top edge, clear of the taskbar's thickness, and lies within the screen

#### Scenario: Unknown icon position
- **WHEN** Windows reports an empty icon geometry and the taskbar is at the bottom
- **THEN** the popup opens in the bottom-right corner of the primary screen's work area, 8 px from its edges

#### Scenario: Unknown icon position, taskbar on the left
- **WHEN** Windows reports an empty icon geometry and the taskbar is on the left edge
- **THEN** the popup opens in the bottom-left corner of the work area, 8 px from its edges

#### Scenario: Double click
- **WHEN** the popup is closed and the user double-clicks the tray icon
- **THEN** the popup opens and stays open

### Requirement: First open is as fast as later opens
The popup's window and content SHALL be created at app start, hidden, so the first open does not wait for setup.

#### Scenario: First open after start
- **WHEN** the app has started and the user opens the popup for the first time
- **THEN** it appears and takes focus without a noticeably longer delay than on later opens

### Requirement: Live content
While the popup is open, each new snapshot and each poll failure SHALL update its content in place, without closing or reopening it.

#### Scenario: Level changes while open
- **WHEN** the popup shows S1 at 84% and a snapshot with 83% arrives
- **THEN** the popup shows 83% without closing

### Requirement: Tracked device card per state
The popup SHALL show one card for the tracked device's state. It SHALL use the headline and hint wording of ADR 0016 as amended by ADR 0023, with `{percent}` rendered as `84%`, and the hint in S3 extended when no device is connected. A device name SHALL be shortened with an ellipsis when it does not fit, and a status SHALL never be cut off with it.

#### Scenario: S1 live
- **WHEN** the state is S1 for "Example Buds" at 84%, polled 20 s ago
- **THEN** the card shows "Example Buds", `84%`, a bar filled to 84% in the healthy colour, and "Updated 20 s ago"

#### Scenario: S2 no level yet
- **WHEN** the state is S2
- **THEN** the card shows "No battery level yet" and the hint about hands-free calling

#### Scenario: S3 nothing tracked, nothing connected
- **WHEN** nothing is tracked and no device is connected
- **THEN** the card shows "No device tracked", "Pick a device from the list to see its battery here." and "Connect a device to see its live level"

#### Scenario: S4 stale
- **WHEN** the state is S4 at 68%
- **THEN** the card shows the name, `68%` and "Battery data may be outdated"

#### Scenario: S5 no devices
- **WHEN** the state is S5
- **THEN** the card shows "No Bluetooth devices found" and the pairing hint

#### Scenario: S6 with a last-seen time
- **WHEN** the tracked device is not connected, was last seen 3 h ago at 90%
- **THEN** the card shows the name and the status line "Not connected · Last seen 3 h ago: 90%" in the muted style, with no large percent and no battery bar

#### Scenario: S6 without a last-seen time
- **WHEN** the tracked device is not connected and its last-seen time is unknown, value 90%
- **THEN** the status line reads "Not connected · Last seen: 90%"

#### Scenario: S6 without a value
- **WHEN** the tracked device is not connected and no value is known
- **THEN** the status line reads "Not connected"

#### Scenario: S6 with a long name
- **WHEN** the tracked device "Example Wireless Noise Cancelling Headphones Pro Max Ultra 2" is not connected
- **THEN** the name is shortened with an ellipsis and the status line "Not connected · …" is shown in full

#### Scenario: S7 not found
- **WHEN** the tracked device "Example Buds" is not in the scan
- **THEN** the card shows "Example Buds", the status line "Not found" and "Windows no longer lists this device. It stays tracked until you pick another one."

#### Scenario: S8 Bluetooth off
- **WHEN** the state is S8
- **THEN** the card shows "Bluetooth is off" and "Turn on Bluetooth in Windows to see your device's battery."

### Requirement: Before the first scan
Until the first poll result arrives, the popup SHALL show "Looking for devices…" and no device list.

#### Scenario: Opened right after start
- **WHEN** the user opens the popup before the first poll finished
- **THEN** it shows "Looking for devices…" and no list

### Requirement: Backend errors
When polls fail after an earlier successful scan, the popup SHALL show "Can't read Bluetooth devices right now" and "Showing the last reading from {time} ago.", and keep the last card and list. When no scan has succeeded yet, it SHALL show only "Can't read Bluetooth devices right now", without a list. The next successful poll SHALL remove the error look.

#### Scenario: Error after success
- **WHEN** the last successful scan was 2 min ago and the latest poll failed
- **THEN** the popup shows the error message, "Showing the last reading from 2 min ago." and the last card and list

#### Scenario: Error before any success
- **WHEN** the first poll fails
- **THEN** the popup shows "Can't read Bluetooth devices right now" and no list

#### Scenario: Recovery
- **WHEN** a poll succeeds after failures
- **THEN** the error message disappears and the new snapshot is shown

### Requirement: Device list
Below the card, the popup SHALL list every device in the latest snapshot in two subgroups, "Connected" and "Not connected", each sorted by name. The list SHALL be hidden in S5, S8, before the first scan and when no scan has succeeded. When no device is connected, the "Connected" subgroup SHALL read "No devices connected".

#### Scenario: Grouping
- **WHEN** the snapshot holds "Example Buds" connected and "Example Earphones" and "Example Speaker" not connected
- **THEN** "Connected" lists "Example Buds", and "Not connected" lists "Example Earphones", then "Example Speaker"

#### Scenario: Hidden when Bluetooth is off
- **WHEN** the state is S8
- **THEN** no device list is shown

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

### Requirement: Not-connected rows
A not-connected row SHALL use the muted disconnected style and show neither a battery bar nor a percent at the right edge. Its second line SHALL read "Last seen 2 d: 60%", "Last seen: 60%" when the time is unknown, or "Not connected" when no value is known.

#### Scenario: Not connected row
- **WHEN** a device is not connected, last seen 2 days ago at 60%
- **THEN** its row is muted, has no battery bar and no percent at the right edge, and reads "Last seen 2 d: 60%"

#### Scenario: No value known
- **WHEN** a device is not connected and no value is known
- **THEN** its second line reads "Not connected"

### Requirement: Collapsible "Not connected" subgroup
Each time the popup opens, "Not connected" SHALL be collapsed when at least one device is connected and expanded when none is. Its header SHALL toggle it by click and by Enter or Space. A manual toggle SHALL hold until the popup closes.

#### Scenario: Collapsed while a device is connected
- **WHEN** the popup opens and one device is connected
- **THEN** "Not connected" is collapsed

#### Scenario: Expanded when nothing is connected
- **WHEN** the popup opens and no device is connected
- **THEN** "Not connected" is expanded

#### Scenario: Manual toggle survives a snapshot
- **WHEN** the user expands "Not connected" and a new snapshot arrives while the popup is open
- **THEN** the subgroup stays expanded

### Requirement: Fits on the screen
The popup SHALL never be taller than the work area of its screen, minus `gutterSm` on each side. When the content is taller, the device list SHALL scroll and the header, card and footer SHALL stay visible.

#### Scenario: Many known devices
- **WHEN** "Not connected" holds 40 devices and is expanded
- **THEN** the popup fits within the work area and the list scrolls

### Requirement: Refresh
The header SHALL have a Refresh button that starts a poll at once, or right after a running poll. It SHALL NOT schedule extra polls.

#### Scenario: Refresh
- **WHEN** the user activates Refresh and no poll is running
- **THEN** a poll starts at once, and when it finishes the card shows "Updated 0 s ago"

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

### Requirement: Relative times
Times since an event SHALL be shown as whole units, rounded down: under 60 seconds as "N s", under 60 minutes as "N min", under 24 hours as "N h", otherwise as "N d". A time in the future SHALL be shown as "0 s". While the popup is open, the shown times SHALL advance at least once per second.

#### Scenario: Boundaries
- **WHEN** the ages 0 s, 59 s, 60 s, 59 min 59 s, 1 h, 23 h 59 min and 24 h are formatted
- **THEN** they read "0 s", "59 s", "1 min", "59 min", "1 h", "23 h" and "1 d"

#### Scenario: Counting while open
- **WHEN** the popup is open and shows "Updated 20 s ago" and no poll finishes for 3 s
- **THEN** it shows "Updated 23 s ago"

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

### Requirement: Popup theme
The popup SHALL use the app theme (the ui-theme capability's appearance setting, System by default), not the taskbar theme, and switch live while open.

#### Scenario: Windows switches to dark while open
- **WHEN** the popup is open in light and Windows apps switch to dark
- **THEN** the popup shows the dark palette without closing

### Requirement: Translatable text
Every user-visible text in the popup SHALL go through Qt's translation system, with `%1` placeholders and no string concatenation.

#### Scenario: No untranslated literal
- **WHEN** the popup's source is checked
- **THEN** every user-visible string literal is wrapped in a translation call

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

### Requirement: Settings button in the header
The popup header SHALL have a Settings button with a gear icon to the right of Refresh, in every popup state. It SHALL close the popup and open the Settings window as the app-settings capability defines. It SHALL never be shown disabled.

#### Scenario: Open settings
- **WHEN** the popup is open and the user activates the Settings button
- **THEN** the popup closes and the window "budbattery Settings" opens in front

#### Scenario: Nothing tracked
- **WHEN** nothing is tracked (S3)
- **THEN** the header still has the Settings button
