# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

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
