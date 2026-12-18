# packaging Specification

## Purpose
Turns the app into a folder and a zip that run on a Windows 10 or 11 machine without Python, carrying every file the app needs and the licence texts and notices its bundled third-party code requires.

## Requirements

### Requirement: One build command
One documented command, run from the repo with the development tools installed, SHALL produce the app folder and the zip. It SHALL NOT need admin rights, network access after the dependencies are installed, or files outside the repo and its environment. A failed step SHALL stop the build with a non-zero exit code and a message naming the step.

#### Scenario: Build from a clean checkout
- **WHEN** the owner runs the build command in a fresh clone after installing the dependencies
- **THEN** the command exits with code 0 and the folder and the zip exist under `dist/`

#### Scenario: A step fails
- **WHEN** a required input of the build is missing
- **THEN** the command exits with a non-zero code and names what is missing, and no zip is written

### Requirement: One folder with the executable
The build SHALL produce a folder `budbattery` holding `budbattery.exe` and the libraries it loads as separate files. The executable SHALL run without an installed Python, from any folder the user can write to, and SHALL NOT unpack itself to a temporary folder at start.

#### Scenario: Run from a fresh folder
- **WHEN** the zip is extracted to a new folder on a Windows 10 machine without Python and `budbattery.exe` is started
- **THEN** the tray icon appears and the app works as when run from source

#### Scenario: Libraries are separate files
- **WHEN** the folder is inspected
- **THEN** the Qt and FFmpeg libraries are separate DLL files inside it, not packed into the executable

### Requirement: The folder carries every app file
The folder SHALL contain the fonts, icons and tones from `assets/` with their licence texts, and every QML file of the app, at the locations the app reads them from. A missing asset or QML file SHALL fail the build.

#### Scenario: Popup and windows load
- **WHEN** the packaged app runs and the user opens the popup, the Reminders window and the Settings window
- **THEN** each window loads, and the log shows no QML load error

#### Scenario: Shipped tones play
- **WHEN** the user plays each of the seven shipped tones in the packaged app, including the OGG and FLAC tones
- **THEN** each tone is heard

#### Scenario: Fonts load
- **WHEN** the packaged app starts
- **THEN** the log shows no font load warning and the popup uses the bundled font families

#### Scenario: Missing QML file
- **WHEN** a QML file of the app is missing from the built folder
- **THEN** the build fails and names the file

### Requirement: Custom tone upload works packaged
A tone file the user uploads SHALL be accepted or refused by the same rules as from source, including the duration check for WAV, OGG, FLAC and MP3 files.

#### Scenario: MP3 upload
- **WHEN** the user uploads a 3 s constant-bitrate MP3 in the packaged app
- **THEN** it is accepted, copied into `%APPDATA%\budbattery\tones\` and plays

### Requirement: Version resource names the app
`budbattery.exe` SHALL carry a Windows version resource with the product name and file description "budbattery" and the app's version. The version SHALL be the one in the project metadata, and the zip's name SHALL contain it.

#### Scenario: Explorer properties
- **WHEN** the user opens the properties of `budbattery.exe` in Explorer
- **THEN** the details show the file description "budbattery" and the version `0.1.0`

#### Scenario: Zip name
- **WHEN** the project version is `0.1.0`
- **THEN** the zip is named `budbattery-0.1.0-win64.zip`

### Requirement: Third-party licences ship with the build
The folder SHALL contain the app's own licence, the full licence texts of every bundled third-party component whose licence requires its text to be distributed, and a notices file. The notices file SHALL name each LGPL library and its version, say that it is a separate, replaceable file in the folder, and say where its source is published.

#### Scenario: LGPL libraries
- **WHEN** the user opens the notices file in the folder
- **THEN** it names Qt, PySide6 and Shiboken (LGPL-3.0) and FFmpeg (LGPL-2.1 or later) with their versions, says that they are separate files that can be replaced, and gives the address of each one's source, and the folder holds the LGPL-3.0, GPL-3.0 and LGPL-2.1 texts

#### Scenario: FFmpeg build information
- **WHEN** the folder is inspected
- **THEN** `licenses/` holds a text file that says how the bundled FFmpeg was configured and built, or where Qt publishes that configuration for this version

#### Scenario: Python runtime
- **WHEN** the folder is inspected
- **THEN** it holds the licence of the bundled Python runtime

#### Scenario: Licence text missing
- **WHEN** a licence text the notices file refers to is missing from the built folder
- **THEN** the build fails and names it

### Requirement: Zip of the folder
The build SHALL write a zip whose single top-level entry is the `budbattery` folder, so extracting it anywhere gives one folder that runs as built.

#### Scenario: Extract
- **WHEN** the zip is extracted with Windows Explorer
- **THEN** one folder `budbattery` appears, and starting `budbattery.exe` inside it starts the app

### Requirement: Packaged app starts with Windows
With "Start with Windows" turned on in the packaged app, the Run value SHALL hold the quoted path of the `budbattery.exe` that was running, and signing in to Windows SHALL start that executable with no console window.

#### Scenario: Sign out and in
- **WHEN** the user turns "Start with Windows" on in the packaged app, signs out and signs in again
- **THEN** the tray icon appears without a console window, and Task Manager's Startup tab lists the entry as "budbattery"

### Requirement: Use, update and removal are documented
The README SHALL be written for people who use the app, with developer content in a later section. It SHALL explain:
- what the app does
- how to install it from the zip and start it
- how to update it by replacing the folder in place
- how to remove it

It SHALL state that Windows 11's Smart App Control blocks the unsigned app, that "Start with Windows" must be turned off before the folder is moved or deleted, and where settings and logs remain.

#### Scenario: Reader installs the app
- **WHEN** a reader follows the README's installation steps
- **THEN** they download the zip, extract it to a folder of their choice, start `budbattery.exe`, and find the tray icon and the optional "Start with Windows" setting

#### Scenario: Reader removes the app
- **WHEN** a reader follows the README's removal steps
- **THEN** they turn off "Start with Windows", quit the app, delete the folder, and know that `%APPDATA%\budbattery` and `%LOCALAPPDATA%\budbattery` hold the remaining settings, tones and logs

### Requirement: Unsigned build warning and build-it-yourself path
The README SHALL warn, before the installation steps, that the exe is not signed and that Windows Defender (SmartScreen, possibly antivirus) will probably flag or block it. It SHALL say how to allow it, and that anyone who wants to avoid the warning, does not want to allow the exe in Defender, or does not trust a prebuilt exe should build the app themselves. It SHALL give the steps to do that.

#### Scenario: Reader does not trust the prebuilt exe
- **WHEN** a reader decides not to run the downloaded exe
- **THEN** the README gives them the steps to build the same folder from source (prerequisites, clone, install, the build command, where the result is) without needing the zip

#### Scenario: Warning comes first
- **WHEN** a reader opens the installation section
- **THEN** the warning about the unsigned exe and Defender appears before the first installation step
