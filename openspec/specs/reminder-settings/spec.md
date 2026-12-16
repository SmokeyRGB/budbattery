# reminder-settings Specification

## Purpose
The Reminders window: a window for the tracked device that shows its reminder rules and lets the user add, edit and remove them, with the level, the actions and the tone, and preview a tone.

## Requirements

### Requirement: Open the Reminders window
The Reminders button on the tracked device's card in the popup SHALL close the popup and open the Reminders window in front, with keyboard focus. There SHALL be at most one Reminders window: opening it again SHALL show and activate the existing one.

#### Scenario: From the popup
- **WHEN** the popup shows the card of `Example Buds` and the user activates its Reminders button
- **THEN** the popup closes and the window "Reminders — Example Buds" opens in front

#### Scenario: Already open
- **WHEN** the Reminders window is open behind another window and the user activates the Reminders button again
- **THEN** the same window comes to the front and no second window opens

### Requirement: Window frame
The Reminders window SHALL be a top-level window without the Windows frame, drawn by the app like the popup: rounded corners, a soft shadow, the app theme. Its own title bar SHALL show the app icon, "Reminders — %1" with the tracked device's name, a minimize button and a close button. The window SHALL be shown in the taskbar with that title while open.

#### Scenario: Title bar
- **WHEN** the Reminders window of `Example Buds` is open
- **THEN** it has rounded corners and its own title bar reading "Reminders — Example Buds" with minimize and close buttons, and no Windows title bar

#### Scenario: Minimize
- **WHEN** the user activates the minimize button
- **THEN** the window is minimized to the taskbar and comes back from there

### Requirement: Move the window
Dragging the title bar SHALL move the window with Windows' own move, so snapping to screen edges works. The window SHALL have no manual resizing.

#### Scenario: Move
- **WHEN** the user drags the title bar
- **THEN** the window moves with the pointer

#### Scenario: No resize handles
- **WHEN** the user points at an edge of the window
- **THEN** the pointer does not change to a resize cursor and dragging does not resize the window

### Requirement: Window size
The window SHALL have a fixed width. It SHALL open centred on the primary screen's work area, and its height SHALL always follow its content, within the work area of the screen it is on: it grows and shrinks as editors, messages and rules appear and go. When it grows past the bottom of the work area, it SHALL move up so that it stays inside. Content taller than the work area SHALL scroll.

#### Scenario: Small screen
- **WHEN** the work area is 720 px high and the content is taller
- **THEN** the window fits inside the work area and its content scrolls

#### Scenario: Editor opens
- **WHEN** the window shows two rules and the user opens the rule editor
- **THEN** the window grows to show the editor, within the work area

#### Scenario: Growing near the bottom of the screen
- **WHEN** the window is centred with its top at 300 px on a 1040 px work area and the rule editor makes it 1000 px tall
- **THEN** the window moves up so its bottom stays inside the work area, and Save is visible

#### Scenario: Upload and save
- **WHEN** the user opens the editor, uploads a tone and saves
- **THEN** the window shrinks back to fit the rule list

### Requirement: Themed scroll bar
When the content is taller than the window, a scroll bar drawn with the app's tokens SHALL appear, not the system style; it SHALL follow the theme and show hover and pressed states.

#### Scenario: Long editor
- **WHEN** the content is taller than the window
- **THEN** a token-styled scroll bar appears and scrolls the content

### Requirement: Closing keeps the app running
Closing the Reminders window SHALL hide it and SHALL NOT quit the app. Quitting the app SHALL close the window.

#### Scenario: Close button
- **WHEN** the user closes the Reminders window with its title bar's close button
- **THEN** the window disappears and the tray icon stays

#### Scenario: Quit while open
- **WHEN** the Reminders window is open and the user chooses "Quit" in the tray menu
- **THEN** the window closes and the app quits

### Requirement: The window follows the tracked device
The window SHALL show the rules of the tracked device only. Its title and header SHALL name the device and say that the rules apply only to it. When another device is tracked while the window is open, the window SHALL show that device. When nothing is tracked, the window SHALL close.

#### Scenario: Tracked device changes while open
- **WHEN** the window shows the rules of `Example Buds` and the user tracks `Example Headset` in the popup
- **THEN** the window is titled "Reminders — Example Headset" and shows its rules

#### Scenario: Tracked device not connected
- **WHEN** the tracked device is not connected or not found
- **THEN** its rules are shown and can be edited

### Requirement: Reminders window theme
The Reminders window SHALL use the app theme (the ui-theme capability's appearance setting, System by default) and switch live while open. It SHALL use only design tokens for colours, type, spacing, radii and motion.

#### Scenario: Windows switches to dark while open
- **WHEN** the window is open in light and Windows apps switch to dark
- **THEN** the window shows the dark palette without closing

### Requirement: Reminders window keyboard use
Tab and Shift+Tab SHALL move focus through every interactive element in reading order, Enter and Space SHALL activate the focused element, and each focused element SHALL show the focus indicator from the ui-theme capability. Esc SHALL close an open editor without saving, and otherwise close the window.

#### Scenario: Esc in an editor
- **WHEN** a rule editor is open and the user presses Esc
- **THEN** the editor closes without saving and the window stays open

#### Scenario: Esc without an editor
- **WHEN** no rule editor is open and the user presses Esc
- **THEN** the window closes

### Requirement: Reminders window translatable text
Every user-visible text in the Reminders window SHALL go through Qt's translation system, with `%1` placeholders and `%n` plurals and no string concatenation. Percentages SHALL be written without a space (`15%`).

#### Scenario: No untranslated literal
- **WHEN** the window's source is checked
- **THEN** every user-visible string literal is wrapped in a translation call

### Requirement: Rule list
The window SHALL list the tracked device's rules, highest level first. Each row SHALL show the level (`15%`) in the colour of the battery status that level maps to, the rule's actions in the fixed order Tone, Dialog, Toast, the tone's display name or "No tone" when the tone action is off, and edit and delete buttons. Rows SHALL have no name of their own and no on/off switch.

#### Scenario: Default rule
- **WHEN** the tracked device has only the default rule
- **THEN** one row shows `15%` in the critical colour, "Tone" and "Chime"

#### Scenario: Several actions
- **WHEN** rules exist at 40% (toast and tone, bird tone) and 20% (dialog and toast)
- **THEN** the 40% row comes first with `40%` in the healthy colour, "Tone · Toast" and "Bird", and the 20% row shows `20%` in the warning colour, "Dialog · Toast" and "No tone"

### Requirement: No rules
When the tracked device has no rules, the window SHALL say "No rules for %1" with the device's name, explain that a rule gives a reminder when the battery drops to a level, and offer "Add rule".

#### Scenario: All rules deleted
- **WHEN** the user deletes the tracked device's last rule
- **THEN** the window says "No rules for Example Buds" and shows "Add rule"

### Requirement: Add a rule
"Add rule" SHALL open the rule editor for a new rule, preset to level 20%, the tone action and the default tone. Saving SHALL add the rule to the tracked device's rules.

#### Scenario: Add a 30% toast rule
- **WHEN** the user activates "Add rule", sets the level to 30, turns the tone action off and the toast action on, and saves
- **THEN** the list shows a 30% rule with "Toast", and it is saved for the tracked device

### Requirement: Edit a rule
Activating a rule's edit button SHALL open the rule editor with that rule's level, actions and tone. Saving SHALL replace the rule with the edited one; cancelling SHALL leave it unchanged.

#### Scenario: Change the tone
- **WHEN** the user edits the 15% rule, picks the marimba tone and saves
- **THEN** the 15% rule plays the marimba tone, and its row shows "Marimba"

#### Scenario: Cancel
- **WHEN** the user edits the 15% rule, changes its level to 10, and cancels
- **THEN** the rule is still at 15%

### Requirement: One editor at a time
At most one rule editor SHALL be open. Opening another editor, or "Add rule", while one is open SHALL first close the open one without saving.

#### Scenario: Switch editors
- **WHEN** the editor of the 40% rule is open and the user activates the edit button of the 15% rule
- **THEN** the 40% rule's editor closes unchanged and the 15% rule's editor opens

### Requirement: Editor checks
The editor SHALL accept only a whole-number level from 1 to 99 that no other rule of the device has, and at least one action. While a check fails, Save SHALL be disabled and the editor SHALL say what is wrong, until the input is fixed.

#### Scenario: Duplicate level
- **WHEN** the device has a 15% rule and the user sets a new rule's level to 15
- **THEN** Save is disabled and the editor says "A rule at 15% already exists for this device."

#### Scenario: No action
- **WHEN** the user turns off every action
- **THEN** Save is disabled and the editor says "Keep at least one action selected (Tone, Dialog, or Toast)."

#### Scenario: Level out of range
- **WHEN** the user enters 0 as the level, or clears the field
- **THEN** Save is disabled and the editor says "Battery level must be between 1% and 99%."

#### Scenario: At most two digits
- **WHEN** the level field holds 99 and the user types another digit
- **THEN** the field still holds 99

### Requirement: Tone choice
The tone list SHALL be shown only while the tone action is on. It SHALL list the shipped tones in their shipped order, the default tone marked as the default, then the uploaded tones by name. A rule saved without the tone action SHALL keep no tone.

#### Scenario: List content
- **WHEN** the user has uploaded `doorbell.wav` and turns the tone action on
- **THEN** the list shows Chime (marked default), Synth, Marimba, Bird, Ethereal, Hum, Chord, then "doorbell"

#### Scenario: Tone action off
- **WHEN** the user turns the tone action off in the editor
- **THEN** the tone list, "Preview" and "Upload…" are hidden

### Requirement: Tone preview
"Preview" SHALL play the selected tone once on the current default audio output. A new preview, or a reminder tone, SHALL replace a tone that is still playing. A missing tone SHALL play the default tone, as the reminder-handlers capability defines.

#### Scenario: Preview the bird tone
- **WHEN** the user selects the bird tone and activates "Preview"
- **THEN** the bird tone plays once

### Requirement: Delete a rule
Each rule row SHALL have a delete button that removes the rule at once, without a confirmation.

#### Scenario: Delete the 40% rule
- **WHEN** the device has rules at 40% and 15% and the user deletes the 40% rule
- **THEN** only the 15% rule is listed and saved

### Requirement: Edits are saved at once
Every add, edit and delete SHALL be saved for the tracked device at once, without a separate Save for the window. The list SHALL show the saved rules. When the change is refused because another device was tracked meanwhile, nothing SHALL change and the window SHALL show the newly tracked device.

#### Scenario: Restart after an edit
- **WHEN** the user adds a 30% rule and restarts the app
- **THEN** the tracked device has the 30% rule

#### Scenario: Edit of an outdated rule
- **WHEN** the user changes the 15% rule to 20% and, before that change is applied, edits the 15% rule again
- **THEN** the second change is not saved, and the window says "Your change was not saved because the rules changed. Please try again."

#### Scenario: Device switched during the save
- **WHEN** the user deletes a rule of `Example Buds` while a selection of `Example Headset` is being applied
- **THEN** the rules of `Example Buds` are unchanged and the window shows `Example Headset`
