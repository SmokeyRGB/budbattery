# reminder-handlers Specification

## Purpose
What the app does when a reminder fires: it plays the rule's tone, shows a Windows notification and the reminder dialog with "Remind again" (after minutes or at a level) and "Got it", and ships the tone set those actions use.

## Requirements

### Requirement: Every action of a reminder runs
When a reminder fires, the app SHALL carry out each action the reminder holds (tone, dialog, toast) once, and no action it does not hold.

#### Scenario: Default rule
- **WHEN** the default 15% rule (tone only) fires at 15%
- **THEN** the tone plays once, and no dialog and no notification appear

#### Scenario: All three actions
- **WHEN** a rule with tone, dialog and toast fires
- **THEN** the tone plays, the dialog appears and one notification is shown

### Requirement: One failing action does not stop the others
If one action fails, the app SHALL log the failure and still carry out the reminder's other actions. A failure SHALL NOT stop the app or later reminders.

#### Scenario: Sound output fails
- **WHEN** a rule with tone and dialog fires and the tone cannot be played
- **THEN** the dialog still appears and the failure is in the log

### Requirement: Tone plays the rule's tone
The tone action SHALL play the tone the rule names once, without repeating. A rule that names no tone SHALL play the default tone. A new reminder's tone SHALL replace a tone that is still playing.

#### Scenario: Named tone
- **WHEN** a rule naming the bird tone fires
- **THEN** the bird tone plays once

#### Scenario: Default tone
- **WHEN** the default rule (no tone named) fires
- **THEN** the default tone plays

### Requirement: Missing tone falls back to the default
When the named tone is unknown, its file is missing, or the file cannot be played, the app SHALL play the default tone instead and log a warning naming the tone. The rule SHALL NOT be changed.

#### Scenario: Custom tone file deleted
- **WHEN** a rule names a custom tone whose file was deleted from the app data folder, and the rule fires
- **THEN** the default tone plays, a warning names the missing tone, and the rule still names it

### Requirement: Shipped tones
The app SHALL ship seven tones: chime, synth, marimba, bird, ethereal, hum and chord. The chime SHALL be the default tone. Each SHALL last at most 4 s. Each tone file SHALL be recorded in the asset licence list (source, author, licence CC0) before it is added, and SHALL be playable without network access.

#### Scenario: Tone set
- **WHEN** the app is installed
- **THEN** seven tones are available, each listed in `assets/LICENSES.md` with licence CC0, and the chime is the default

### Requirement: Toast
The toast action SHALL show one Windows notification from the tray icon. Its title SHALL be the device name and level (`Example Buds — 15%`), and its text SHALL say which reminder fired: "Your 15% reminder" for a rule, "Reminding you again at 7%" for a level follow-up, or "Reminding you again after 10 min" for a timed follow-up.

#### Scenario: Rule toast
- **WHEN** a rule at 15% with the toast action fires at 14% for `Example Buds`
- **THEN** a notification titled `Example Buds — 14%` with the text "Your 15% reminder" appears

#### Scenario: Follow-up toast
- **WHEN** a follow-up at 7% with the toast action fires at 7%
- **THEN** the notification text is "Reminding you again at 7%"

#### Scenario: Timed follow-up toast
- **WHEN** a follow-up after 10 minutes with the toast action fires at 12%
- **THEN** the notification text is "Reminding you again after 10 min"

### Requirement: Dialog does not take keyboard focus
The reminder dialog SHALL appear on top of other windows without taking keyboard focus from the window the user is typing in. Keys typed while it appears SHALL go to that window, so a stray Enter cannot answer the dialog.

#### Scenario: Typing during a game or call
- **WHEN** the dialog appears while the user types in another application
- **THEN** the typed text, including Enter, goes to that application and the dialog stays open

### Requirement: Dialog stays until answered
The dialog SHALL stay open and on top until the user chooses "Remind again" or "Got it". Losing focus, clicking elsewhere, or a later poll SHALL NOT close it. At most one reminder dialog SHALL be open; a newer reminder with the dialog action SHALL replace the open dialog's content.

#### Scenario: Click elsewhere
- **WHEN** the dialog is open and the user clicks on the desktop
- **THEN** the dialog stays open

#### Scenario: Second reminder while open
- **WHEN** the 40% reminder's dialog is open and the 15% rule fires with the dialog action
- **THEN** one dialog is open, showing the 15% reminder

### Requirement: Dialog content
The dialog SHALL show the device name, the level the reminder fired at with a battery bar, and which reminder fired (the rule's threshold, or that it is a follow-up). The level, the bar and the device icon tile SHALL use the level colour of the design tokens. The layout SHALL follow the owner's mock `design/reminder_modal_dialog/reminder_modal_dialog.html`, without its time left and tone name.

#### Scenario: Rule dialog
- **WHEN** the 15% rule fires at 14% for `Example Buds` with the dialog action
- **THEN** the dialog shows `Example Buds`, `14%` in the critical colour and that the 15% reminder fired

### Requirement: Keyboard use after activation
After the user clicks into the dialog, it SHALL accept keyboard input: Tab moves between controls, Enter or Space triggers the focused control, Esc in the choices goes back to the first step, and Esc in the first step acts as "Got it". Focus SHALL be visible.

#### Scenario: Keyboard answer
- **WHEN** the user clicks the dialog, presses Tab to reach "Got it" and presses Enter
- **THEN** the dialog closes

#### Scenario: Esc in the choices
- **WHEN** the choices are open and the user presses Esc
- **THEN** the first step with "Remind again" and "Got it" is shown and the dialog stays open

### Requirement: Remind again in two steps
The dialog's bottom row SHALL first show "Remind again" and "Got it". Choosing "Remind again" SHALL show the choices instead and hide "Got it"; a close button SHALL go back to the first step.

#### Scenario: First step
- **WHEN** a dialog reminder appears
- **THEN** the bottom row shows "Remind again" and "Got it"

#### Scenario: Open the choices
- **WHEN** the user chooses "Remind again"
- **THEN** "Got it" is hidden and the minute choices 1, 2, 5, 10 and 15 min are shown with the mode switch on minutes

### Requirement: Remind again choices
The choices SHALL have a switch between minutes (the default: 1, 2, 5, 10 and 15 min) and levels. Level choices SHALL be the live level minus 10, 20 and 30, shown as the target level, each above the reminder's floor and at least 1%. While the dialog is open the live level SHALL be the lowest seen: a lower one removes choices, a higher one adds none.

#### Scenario: No lower rule
- **WHEN** the 99% rule fires at 40% with no lower rule and the user switches to levels
- **THEN** the choices are 30%, 20% and 10%

#### Scenario: Lower rule bounds the choices
- **WHEN** the 99% rule fires at 40% and a 15% rule exists
- **THEN** the choices are 30% and 20%

#### Scenario: Level drops while open
- **WHEN** the choices are 30% and 20% and the live level drops to 30%
- **THEN** the choice is 20% only

### Requirement: When remind again is not offered
Minute choices SHALL be offered while the reminder's device is the tracked device and connected. The mode switch SHALL be shown whenever minutes are offered; when no level choice is left its levels segment SHALL be disabled (greyed, not clickable, skipped by Tab). "Remind again" SHALL be hidden when minutes are not offered. "Got it" SHALL always be offered in the first step.

#### Scenario: No level choice left
- **WHEN** the 99% rule fires at 22% and a 15% rule exists
- **THEN** "Remind again" offers minutes, and the levels segment is shown disabled

#### Scenario: Not tracked or disconnected
- **WHEN** the dialog is open and the tracked device disconnects, or another device is tracked
- **THEN** "Remind again" is no longer offered, the dialog returns to the first step, and "Got it" still is

### Requirement: Remind again answer
Choosing a minute choice SHALL close the dialog and set a timed follow-up after those minutes for the reminder's device. Choosing a level choice SHALL close the dialog and set a follow-up at that level. The UI SHALL NOT wait for either to be saved or scheduled. A refused request (device no longer tracked) SHALL be logged and change nothing.

#### Scenario: Timed follow-up set
- **WHEN** the user chooses "10m" after the 15% reminder
- **THEN** the dialog closes and a timed follow-up due in 10 minutes is pending

#### Scenario: Level follow-up set
- **WHEN** the user switches to levels and chooses "30%" after the 99% reminder at 40%
- **THEN** the dialog closes and a follow-up at 30% is pending and saved

### Requirement: Got it answer
Choosing "Got it" SHALL close the dialog and change no rule, fired flag or follow-up.

#### Scenario: Dismiss
- **WHEN** the user chooses "Got it"
- **THEN** the dialog closes and no follow-up is set

### Requirement: Dialog theme and text
The dialog SHALL use the app theme, as the popup does, switching live while open, and the design tokens for colours, type, spacing and radii. Every user-visible string in the dialog and the toast SHALL go through Qt's translation system with `%1` placeholders and no string concatenation, and SHALL write percentages as `84%`.

#### Scenario: Dark theme
- **WHEN** Windows apps use the dark theme and a dialog reminder fires
- **THEN** the dialog is dark

#### Scenario: No untranslated literal
- **WHEN** the dialog's and the toast's source is checked
- **THEN** every user-visible string literal is wrapped in a translation call
