# ui-theme Specification

## Purpose

Gives every UI surface one source for colours, type, spacing, radii, motion and battery status colours, in light and dark appearance, so the tray, popup, windows and dialog look consistent and follow the design system.

## Requirements

### Requirement: Tokens match the design system document
The app's design tokens (light and dark colours, typography, spacing, radii and motion) SHALL have the same names and values as the YAML blocks in `design/budbattery_design_system.md`. A token present in one and missing in the other, or a different value, SHALL fail the test suite.

#### Scenario: Values agree
- **WHEN** the test suite runs on an unchanged repository
- **THEN** the token drift test passes

#### Scenario: Document edited without code
- **WHEN** `light.healthy` is changed in the design document but not in the code
- **THEN** the token drift test fails and names `light.healthy`

### Requirement: UI code uses tokens only
Colours, font sizes, spacing, radii and durations in UI code (Python UI modules and QML) SHALL come from the tokens. Literal colour values SHALL appear only in the token definitions.

#### Scenario: No literal colours outside tokens
- **WHEN** the test suite scans the UI source and QML files other than the token definitions
- **THEN** no hex colour literal is found

### Requirement: Battery status from level
A battery level SHALL map to exactly one status: healthy for 31–100, warning for 16–30, critical for 0–15. A device that is not connected SHALL use the disconnected status regardless of its last value. Status colours SHALL be used only to encode battery status, never for decoration.

#### Scenario: Boundaries
- **WHEN** the levels 100, 31, 30, 16, 15 and 0 are mapped
- **THEN** the statuses are healthy, healthy, warning, warning, critical and critical

#### Scenario: Disconnected overrides level
- **WHEN** a device's last value is 90 and it is not connected
- **THEN** its status is disconnected

### Requirement: Appearance follows the system by default
The appearance SHALL be one of System, Light and Dark, with System as the default. System SHALL use the Windows app theme (light or dark). Every themed surface SHALL switch to the other palette while visible, without a restart. The user's choice SHALL be saved (capability `app-config`) and applied at start, before the first themed window is shown.

#### Scenario: Default follows Windows
- **WHEN** no appearance is chosen and Windows apps use dark mode
- **THEN** the UI uses the dark palette

#### Scenario: Live switch
- **WHEN** Windows switches apps from dark to light while a themed window is open
- **THEN** the window shows the light palette without being reopened

#### Scenario: Explicit choice wins
- **WHEN** the appearance is Light and Windows apps use dark mode
- **THEN** the UI uses the light palette

#### Scenario: Saved choice at start
- **WHEN** the saved appearance is Dark, Windows apps use light mode and the app starts
- **THEN** the first time the popup opens, it uses the dark palette

### Requirement: Bundled fonts
The app SHALL load its fonts from the files it ships and SHALL NOT depend on fonts installed on the machine. If a bundled font cannot be loaded, the app SHALL log a warning once and fall back to the Windows UI font, and it SHALL keep running.

#### Scenario: Fonts available on a clean machine
- **WHEN** the app starts on a machine where the design fonts are not installed
- **THEN** text renders in the bundled design fonts

#### Scenario: Font file missing
- **WHEN** a bundled font file is missing or damaged
- **THEN** one warning is logged, text renders in the Windows UI font and the app keeps running

### Requirement: Tabular numerals for numbers
Percentages, times and other numbers that update in place SHALL render with tabular (equal-width) digits, so that a value change does not shift the surrounding layout.

#### Scenario: Width stays constant
- **WHEN** the hero percent changes from `11%` to `88%`
- **THEN** the rendered width of the number is unchanged

### Requirement: Visible keyboard focus
Every interactive element SHALL show a visible focus indicator when it receives focus from the keyboard. The indicator SHALL differ from the plain row border and from the selection style, and SHALL be drawn with tokens.

#### Scenario: Tab to a toggle
- **WHEN** the user presses Tab until a toggle has focus
- **THEN** the toggle shows the focus indicator, and no other element shows it

### Requirement: One Controls style on every Windows version
The app SHALL use Qt Quick Controls' Basic style on Windows 10 and Windows 11, from source and packaged, so that controls the app does not restyle itself look the same everywhere and the packaged app needs only that style. The style SHALL be set before the first window's QML loads.

#### Scenario: Windows 11
- **WHEN** the app starts on Windows 11, where Qt would pick the FluentWinUI3 style by default
- **THEN** the Basic style is used and every window loads

#### Scenario: Packaged app
- **WHEN** the packaged app starts and opens the popup
- **THEN** the popup loads with the bundled Basic style and the log shows no "module is not installed" error
