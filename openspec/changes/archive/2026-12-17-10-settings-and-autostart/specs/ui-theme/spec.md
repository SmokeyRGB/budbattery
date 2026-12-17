# Spec Delta

## MODIFIED Requirements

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
