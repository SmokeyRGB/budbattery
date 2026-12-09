# tray-icon-rendering Specification

## Purpose

Paints the tray icon at runtime, so the tracked device's battery level stays readable at the real tray sizes on light, dark and accent-coloured Windows taskbars, without shipping one image per percent.

## Requirements

### Requirement: Icon variants
The tray icon SHALL have exactly these variants:
- level: connected with a known level
- disconnected
- no level yet: connected, no level reported
- no device tracked
- device not found
- Bluetooth off

Only the level variant SHALL use a battery status colour or its container colour, taken from the level as the ui-theme capability defines.

#### Scenario: Level variant colour
- **WHEN** the level variant is painted for level 12
- **THEN** it uses the critical status colour

#### Scenario: Non-level variants are neutral
- **WHEN** the disconnected, no level yet, no device, not found and Bluetooth off variants are painted
- **THEN** none of them uses the healthy, warning or critical colour

#### Scenario: Variants are distinguishable
- **WHEN** all six variants are painted at the same size and taskbar theme
- **THEN** no two images are pixel-identical

### Requirement: Level shown as a number
The level variant SHALL show the level as digits, without a percent sign. Every level from 0 to 100, including the three-digit `100`, SHALL be drawn entirely inside the icon at every supported size. Digits SHALL NOT be clipped or overlap each other.

#### Scenario: Two digits at 16 px
- **WHEN** level 84 is painted at 16×16 pixels
- **THEN** the image shows `84`, and no digit pixel touches the image edge

#### Scenario: One hundred at 16 px
- **WHEN** level 100 is painted at 16×16 pixels
- **THEN** all three digits are drawn inside the image, horizontally condensed, with at least 1 px between the digits and the tile border

### Requirement: Painted at the device pixel size
The icon SHALL be painted at the exact pixel size requested: at least 16, 20, 24 and 32 pixels, which are 100%, 125%, 150% and 200% display scaling. It SHALL NOT be produced by scaling one image of another size. The app SHALL provide all sizes for the current scaling together, so Windows can choose.

#### Scenario: Sizes
- **WHEN** level 50 is painted at 16, 20, 24 and 32 pixels
- **THEN** four images of exactly those sizes are produced, each painted for its own size

### Requirement: Follows the taskbar theme
The icon SHALL be painted for the taskbar theme, light or dark, which Windows reports separately from the app theme. It SHALL NOT follow the app's appearance setting.

#### Scenario: App light, taskbar dark
- **WHEN** the app appearance is Light and the taskbar is dark
- **THEN** the icon is painted for a dark taskbar

### Requirement: One shape for every variant
Every variant SHALL be drawn as the same rounded tile with a 1 px border that fills the icon. Variants SHALL differ only in the tile's fill, the border's colour and style (solid or dashed), and the content (digits, a level bar, or a glyph).

#### Scenario: Shared outline
- **WHEN** all six variants are painted at the same size and taskbar theme
- **THEN** in each image the pixel in the middle of each of the four edges is opaque

### Requirement: Level bar
The level variant SHALL show a bar below the digits whose filled length is proportional to the level, at every size, including 16 px. The disconnected and no-level variants SHALL show the empty bar track.

#### Scenario: Bar follows the level
- **WHEN** level 100 and level 10 are painted at 32 px
- **THEN** the bar's filled length at 100 is at least five times its filled length at 10

### Requirement: Legible contrast
In every variant, the contrast ratio between the digits and the tile fill behind them SHALL be at least 4.5:1, and between a glyph and the tile fill at least 3:1, for both taskbar themes. The tile border SHALL have a contrast ratio of at least 3:1 against the default taskbar colour of its theme. The owner checks legibility on an accent-coloured taskbar on real hardware.

#### Scenario: Contrast check
- **WHEN** the contrast test computes the ratios from the token colours for every variant, status and theme
- **THEN** every digit ratio is at least 4.5:1, every glyph ratio is at least 3:1, and every border ratio is at least 3:1

### Requirement: No per-percent image assets
The app SHALL NOT ship one image file per level or per variant for the tray. Every tray icon image SHALL be painted at runtime from the variant, level, size and taskbar theme. The same inputs SHALL produce identical pixels.

#### Scenario: Deterministic
- **WHEN** level 42 is painted twice with the same size and theme
- **THEN** both images are pixel-identical

#### Scenario: No icon files
- **WHEN** the shipped assets are listed
- **THEN** none is a pre-rendered tray icon image
