# asset-licensing Specification

## Purpose

Keeps every file the app ships (fonts, icons, later tones) usable for private and commercial purposes, by recording its origin and licence and failing the test suite when a shipped asset has no recorded, accepted licence.

## Requirements

### Requirement: Every shipped asset is recorded
Every file under `assets/` SHALL have a row in `assets/LICENSES.md` with:
- its path
- the kind (font, icon, tone)
- the author
- the source URL
- the licence
- whether attribution is needed
- the date checked

Licence texts and `LICENSES.md` itself are exempt. A file without a row SHALL fail the test suite.

#### Scenario: Unrecorded file
- **WHEN** `assets/icons/new.svg` is added without a row in `assets/LICENSES.md`
- **THEN** the asset licence test fails and names `assets/icons/new.svg`

#### Scenario: Stale row
- **WHEN** `assets/LICENSES.md` lists a path that does not exist
- **THEN** the asset licence test fails and names that path

### Requirement: Only accepted licences
Each recorded licence SHALL be one of: CC0 / public domain, OFL-1.1, Apache-2.0, MIT, or CC-BY. Assets under NonCommercial, NoDerivatives, share-alike or GPL licences, or under custom "personal use" terms, SHALL NOT be added. Where there is a choice, CC0 SHALL be preferred.

#### Scenario: Rejected licence
- **WHEN** a row records the licence `CC-BY-NC-4.0`
- **THEN** the asset licence test fails and names the row

### Requirement: Licence texts ship with the assets
For every licence that requires its text to be distributed (OFL-1.1, Apache-2.0, MIT), the licence text SHALL be stored next to the assets it covers, so it ships with them.

#### Scenario: Font licence present
- **WHEN** a font licensed under OFL-1.1 is in `assets/fonts/`
- **THEN** the OFL text for that font family is in `assets/fonts/` too

### Requirement: Attribution shown in the app
An asset under CC-BY SHALL be marked "attribution needed" in `assets/LICENSES.md`, and its attribution SHALL be shown in the app before the asset ships.

#### Scenario: CC-BY asset recorded
- **WHEN** a row records the licence `CC-BY-4.0`
- **THEN** that row's "attribution needed" column says yes
