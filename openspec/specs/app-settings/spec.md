# app-settings Specification

## Purpose
The Settings window for app-wide settings: how it opens and looks, and the poll interval and appearance settings it changes, which apply at once and are kept between runs.

## Requirements

### Requirement: Open the Settings window
The Settings button in the popup header and the "Settings" item in the tray menu SHALL open the Settings window in front, with keyboard focus. Opening it from the popup SHALL close the popup. There SHALL be at most one Settings window: opening it again SHALL show and activate the existing one.

#### Scenario: From the popup
- **WHEN** the popup is open and the user activates its Settings button
- **THEN** the popup closes and the window "budbattery Settings" opens in front

#### Scenario: From the tray menu
- **WHEN** the user right-clicks the tray icon and chooses "Settings"
- **THEN** the menu closes and the window "budbattery Settings" opens in front

#### Scenario: Already open
- **WHEN** the Settings window is open behind another window and the user chooses "Settings" in the tray menu
- **THEN** the same window comes to the front and no second window opens

### Requirement: Settings window frame
The Settings window SHALL have the same frame as the Reminders window (capability `reminder-settings`: "Window frame", "Move the window", "Themed scroll bar"): drawn by the app with rounded corners and a soft shadow, its own title bar with the app icon, "budbattery Settings", minimize and close, moved by dragging the title bar, no manual resizing. It SHALL be shown in the taskbar while open.

#### Scenario: Title bar
- **WHEN** the Settings window is open
- **THEN** it has rounded corners and its own title bar reading "budbattery Settings" with minimize and close buttons, and no Windows title bar and no maximize button

#### Scenario: Move
- **WHEN** the user drags the title bar
- **THEN** the window moves with the pointer, and Windows' edge snapping works

### Requirement: Settings window size
The window SHALL have a fixed width and SHALL open centred on the primary screen's work area. Its height SHALL follow its content, within the work area of the screen it is on; content taller than the work area SHALL scroll with the themed scroll bar.

#### Scenario: Normal screen
- **WHEN** the window opens on a 1040 px high work area
- **THEN** all three groups (Updates, Startup, Appearance) are visible without scrolling and there is no empty space below them

#### Scenario: Small screen
- **WHEN** the work area is lower than the content
- **THEN** the window fits inside the work area and its content scrolls

### Requirement: Settings window content
The window SHALL show three groups in this order: "Updates" with "Poll interval" (15 s, 30 s, 60 s), "Startup" with the "Start with Windows" toggle (capability `autostart`), and "Appearance" with "Theme" (System, Light, Dark). Each setting SHALL have a one-line explanation. No hint SHALL name a Windows version. There SHALL be no Save button. Below the groups, the window SHALL show the third-party licences entry.

#### Scenario: Hints
- **WHEN** the window is open
- **THEN** the Appearance group says "System follows the Windows app theme." and "The tray icon always follows the taskbar theme."

#### Scenario: Current values shown
- **WHEN** the poll interval is 60 s, the appearance is Dark and the window opens
- **THEN** "60 s" and "Dark" are shown selected

#### Scenario: Licences entry last
- **WHEN** the window is open
- **THEN** the third-party licences entry is shown below the Appearance group

### Requirement: Settings apply at once
A changed setting SHALL take effect when it is chosen, without a Save button and without a restart, and SHALL be saved to the configuration (capability `app-config`). Closing the window SHALL NOT undo a change.

#### Scenario: Change and close
- **WHEN** the user chooses "60 s" and closes the window
- **THEN** the app polls every 60 seconds and the popup footer reads "Polling every 60 s"

#### Scenario: Kept after a restart
- **WHEN** the user chooses "Dark", quits the app and starts it again
- **THEN** the app uses the dark palette from the start

### Requirement: Poll interval setting
The poll interval SHALL be one of 15, 30 and 60 seconds, with 30 seconds as the default. A new interval SHALL apply from the moment it is chosen: the next scheduled poll SHALL come one new interval later, and choosing it SHALL NOT start a poll by itself. Polls triggered by device changes and their follow-ups SHALL NOT change.

#### Scenario: Shorter interval
- **WHEN** the interval is 60 s, the last poll was 10 s ago and the user chooses "15 s"
- **THEN** the next scheduled poll starts about 15 s after the choice, and every 15 s after that

#### Scenario: Same value
- **WHEN** the interval is 30 s and the user activates "30 s"
- **THEN** nothing changes and nothing is saved

### Requirement: Appearance setting
The Theme setting SHALL set the app's appearance (capability `ui-theme`). Choosing it SHALL switch every app-themed window that is open, including the Settings window itself, at once. The tray icon and the tray menu SHALL keep following the taskbar theme.

#### Scenario: Switch to light
- **WHEN** Windows apps use dark mode, the popup and the Settings window are open, and the user chooses "Light"
- **THEN** both windows show the light palette at once and the tray icon does not change

### Requirement: Closing the Settings window keeps the app running
Closing the Settings window SHALL hide it and SHALL NOT quit the app. Quitting the app SHALL close the window.

#### Scenario: Close button
- **WHEN** the user closes the Settings window with its close button
- **THEN** the window disappears and the tray icon stays

#### Scenario: Quit while open
- **WHEN** the Settings window is open and the user chooses "Quit" in the tray menu
- **THEN** the window closes and the app quits

### Requirement: Settings window theme
The Settings window SHALL use the app theme and switch live while open. It SHALL use only design tokens for colours, type, spacing, radii and motion.

#### Scenario: Windows switches to dark while open
- **WHEN** the appearance is System, the window is open in light and Windows apps switch to dark
- **THEN** the window shows the dark palette without closing

### Requirement: Settings window keyboard use
Tab and Shift+Tab SHALL move focus through every interactive element in reading order, each segment of a segmented control being its own stop. Enter and Space SHALL activate the focused element: a segment is chosen, the toggle switches. Each focused element SHALL show the focus indicator from `ui-theme`. Esc SHALL close the window.

#### Scenario: Choose with the keyboard
- **WHEN** the window has just opened, the user tabs to "60 s" and presses Space
- **THEN** "60 s" is selected and applied

#### Scenario: Esc
- **WHEN** the window has focus and the user presses Esc
- **THEN** the window closes

### Requirement: Settings window translatable text
Every user-visible text in the Settings window SHALL go through Qt's translation system, with `%1` placeholders and `%n` plurals and no string concatenation.

#### Scenario: No untranslated literal
- **WHEN** the window's source is checked
- **THEN** every user-visible string literal is wrapped in a translation call

### Requirement: Segmented control and toggle states
The segmented control and the toggle SHALL show the default, hover, keyboard-focus, selected (on) and disabled states of `design/components/code.html`, changing within the state-change motion token.

#### Scenario: Selected segment
- **WHEN** "Light" is the appearance
- **THEN** the "Light" segment is drawn in the selected state and the other two in the default state

#### Scenario: Toggle on
- **WHEN** "Start with Windows" is on
- **THEN** the toggle shows the knob on the right on the primary colour

### Requirement: Third-party licences entry
The Settings window SHALL end with a line "This software uses libraries from the FFmpeg project under the LGPLv2.1." and a "Third-party licences" link below the groups. Activating the link SHALL open the app's third-party notices file in the program Windows uses for text files. If the file cannot be found or opened, the window SHALL say so and the app SHALL log it.

#### Scenario: Open the notices
- **WHEN** the user clicks "Third-party licences" in the packaged app
- **THEN** `THIRD-PARTY-NOTICES.txt` from the app's folder opens in the default text program, and the Settings window stays open

#### Scenario: FFmpeg sentence
- **WHEN** the Settings window is open
- **THEN** it shows "This software uses libraries from the FFmpeg project under the LGPLv2.1." with "FFmpeg" spelled exactly so

#### Scenario: Notices file missing
- **WHEN** the notices file does not exist and the user clicks the link
- **THEN** the window shows a short note that the licence file could not be opened, and the log has a warning naming the path

#### Scenario: Keyboard
- **WHEN** the user tabs past the last Theme segment
- **THEN** the "Third-party licences" link gets focus with the focus indicator, and Enter or Space opens the notices
