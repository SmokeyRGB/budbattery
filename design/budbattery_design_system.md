---
name: "budbattery — Calm Tray Utility"
description: "A quiet design system for budbattery (Windows 10 and 11), pairing crisp tabular numerals and honest status semantics with tonal surfaces in light and dark modes."
---

> **Read `design/README.md` first.** It lists deliberate deviations from this document and the mocks (Windows 10 support, no charging, rule and dialog changes, tray icon sizing, percent format). Where this file disagrees with `CLAUDE.md` or `design/README.md`, those win.

## Overview

`budbattery` is a quiet Windows 10 and 11 system tray utility for Bluetooth headphone battery levels. It is not a dashboard: the user glances at the tray icon, occasionally opens a compact 2-second flyout, and only hears from the app when a battery threshold matters.

The visual language blends **Windows Fluent restraint (without Mica or other Win11-only effects)** with **high-legibility typographic hierarchy**. Every view has one hero—the battery percentage—supported by calm neutral surfaces, hairline 1px borders, and unambiguous semantic status colors (emerald for healthy, amber for low, crimson for critical, and neutral slate-grey for disconnected). All tokens are structured so they map 1:1 to a Python `tokens.py` module, Qt Style Sheets (QSS), and `QPainter` runtime drawing routines in PySide6.

## Colors

The palette pairs a warm alabaster light surface (`#F7F6F3`) and deep slate-ink dark surface (`#14171D`) with a restrained **Deep Indigo-Slate** (`#3B4D7A` / `#B3C5FA`) interactive primary. Semantic battery states are strictly reserved for status—never decorative—and use high-contrast foreground pairs in both light and dark modes.

- **Primary:** Used for active toggles, "Track this device" selection rings, and primary actions.
- **Healthy / Warning / Critical:** Encode battery level (100–31% green, 30–16% amber, 15–0% red) across tray icons, battery bars, and percentage numerals.
- **Disconnected:** Neutral slate-grey (`#5B616E` light / `#9AA0AC` dark) signals offline or stale state with dignity rather than an error look.

```yaml
colors:
  light:
    primary: "#233662"
    on-primary: "#FFFFFF"
    primary-container: "#DCE2F9"
    on-primary-container: "#151B2C"
    secondary: "#585E72"
    on-secondary: "#FFFFFF"
    secondary-container: "#EBEDF7"
    on-secondary-container: "#2A3042"
    background: "#F7F6F3"
    on-background: "#181C22"
    surface: "#F7F6F3"
    surface-dim: "#E6E5E0"
    surface-bright: "#FFFFFF"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F1F0EC"
    surface-container: "#EAE9E4"
    surface-container-high: "#E2E1DC"
    surface-container-highest: "#D9D8D2"
    on-surface: "#181C22"
    surface-variant: "#E1E2EC"
    on-surface-variant: "#4F535C"
    outline: "#74777F"
    outline-variant: "#D4D5DC"
    healthy: "#146C43"
    on-healthy: "#FFFFFF"
    healthy-container: "#D3F4E2"
    on-healthy-container: "#06371F"
    warning: "#C25700"
    on-warning: "#FFFFFF"
    warning-container: "#FCE6D2"
    on-warning-container: "#461E00"
    critical: "#B42318"
    on-critical: "#FFFFFF"
    critical-container: "#FEE4E2"
    on-critical-container: "#550D08"
    disconnected: "#5B616E"
    on-disconnected: "#FFFFFF"
    disconnected-container: "#E8EAEE"
    on-disconnected-container: "#2B2F36"
    error: "#B42318"
    on-error: "#FFFFFF"
  dark:
    primary: "#B3C5FA"
    on-primary: "#1C2F5A"
    primary-container: "#334572"
    on-primary-container: "#DAE2FF"
    secondary: "#C0C6DD"
    on-secondary: "#2A3042"
    secondary-container: "#2D3240"
    on-secondary-container: "#DCE2F9"
    background: "#101318"
    on-background: "#E6E8EE"
    surface: "#14171D"
    surface-dim: "#0E1015"
    surface-bright: "#2A2E37"
    surface-container-lowest: "#0C0E13"
    surface-container-low: "#191D24"
    surface-container: "#1E222B"
    surface-container-high: "#262B35"
    surface-container-highest: "#303642"
    on-surface: "#E6E8EE"
    surface-variant: "#2E333E"
    on-surface-variant: "#AEB4C0"
    outline: "#8B919E"
    outline-variant: "#2F3440"
    healthy: "#5FD397"
    on-healthy: "#05331C"
    healthy-container: "#0F4D2F"
    on-healthy-container: "#C7F6DC"
    warning: "#F5A65B"
    on-warning: "#421D00"
    warning-container: "#5C2B00"
    on-warning-container: "#FCE6D2"
    critical: "#F9897E"
    on-critical: "#540B06"
    critical-container: "#7A1610"
    on-critical-container: "#FEE4E2"
    disconnected: "#9AA0AC"
    on-disconnected: "#1D2026"
    disconnected-container: "#2A2E37"
    on-disconnected-container: "#D4D7DF"
    error: "#F9897E"
    on-error: "#540B06"
```

## Typography

**Plus Jakarta Sans** is used for hero percentages and headings (tabular numerals). **Instrument Sans** is used for UI labels and for timestamps and technical metadata (tabular numerals). Both fonts are bundled with the app (`assets/fonts/`).

```yaml
typography:
  display-hero:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 44px
    fontWeight: 700
    lineHeight: 48px
    letterSpacing: -0.03em
    fontFeature: "tnum"
  display-hero-mobile:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 36px
    letterSpacing: -0.02em
    fontFeature: "tnum"
  headline-lg:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 22px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: -0.015em
  title-md:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: -0.01em
  body-md:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0em
  body-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0.005em
  label-lg:
    fontFamily: "Instrument Sans"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0.005em
  label-sm:
    fontFamily: "Instrument Sans"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 14px
    letterSpacing: 0.02em
  mono-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0em
    fontFeature: "tnum"
```

## Layout & Spacing

A strict **4px base grid** keeps compact tray flyouts and utility windows aligned without wasted space. The tray popup is a focused 380px single-column flyout; Detail and Settings use a calm 680px centered utility window with a clean top header; the Reminder Modal is a 400px centered dialog.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  section: 24px
  page-margin: 20px
```

## Elevation & Depth

Surfaces follow Windows 11's **tonal layering + hairline border** model. Floating flyouts and modals sit on `surface-container-lowest` (light) or `surface-container-low` (dark) with a 1px `outline-variant` border and a soft diffused ambient shadow (`0 12px 32px rgba(0, 0, 0, 0.14)` in light mode, `0 16px 40px rgba(0, 0, 0, 0.45)` in dark mode). No acrylic, Mica or backdrop blur (Windows 10 must work): the outer window shell is solid or at most ~95% opaque, with self-drawn rounded corners and shadow.

### Fixed sizes (change 05)

Sizes of the tray popup and its parts, in a 1:1 token map (`SIZES` in `tokens.py`, `Theme.size` in QML). The popup card is 380px wide. The Reminders window is 520px wide (change 09; fixed width, the height follows the content, no manual resizing), and its level field 56px wide; its themed scroll bar is 8px wide. The Settings window is 520px wide (change 10, same frame). The toggle is a 40px by 24px track with a 16px knob. Icons come in four sizes: `icon-sm` 16px (hint icon), `icon-md` 18px (default, sub-group chevron, error icon), `icon-lg` 20px (header, device row, icon button), `icon-xl` 24px (card headline). The header is 32px high, the footer and the sub-group header 28px; an icon button is 32px square and a text button 28px high. The card's battery bar is 8px high, a device row's 4px. The popup slides 6px on open. Its shadow is offset 12px down with opacity 0.14 (light) or 0.45 (dark) in both modes, so the dark-mode shadow above is drawn with the same 12px offset in the popup. Shadows are black (`shadow.colour`); the tray menu draws its own shadow in eight 1px rings with the alphas in `shadow.menu-alphas` (0 to 255, outermost first).

```yaml
sizes:
  popup-card-width: 380px
  reminders-window-width: 520px
  settings-window-width: 520px
  toggle-width: 40px
  toggle-height: 24px
  toggle-knob: 16px
  scroll-bar-width: 8px
  level-field-width: 56px
  icon-sm: 16px
  icon-md: 18px
  icon-lg: 20px
  icon-xl: 24px
  header-height: 32px
  footer-height: 28px
  subgroup-height: 28px
  icon-button: 32px
  text-button-height: 28px
  bar-height: 8px
  row-bar-height: 4px
  popup-enter-offset: 6px
  shadow-offset-y: 12px
  shadow-opacity-light: 0.14
  shadow-opacity-dark: 0.45
  disabled-opacity: 0.38
  hover-opacity: 0.9
shadow:
  colour: "#000000"
  menu-alphas: [1, 1, 2, 2, 3, 3, 4, 4]
```

## Shapes

Corners are crisp and native to Windows 11: `10px` on windows and cards, `6px` on buttons, list rows, and inputs, `4px` on the segmented battery bar track, and `9999px` on pill toggles and status dots.

```yaml
rounded:
  bar: 4px
  sm: 6px
  DEFAULT: 8px
  md: 10px
  lg: 12px
  full: 9999px
```

## Focus

The keyboard focus ring is 2 px wide in `primary`, drawn 2 px outside the element and following the element's radius; it differs from the plain row border and from the selection style.

```yaml
focus:
  ring-width: 2px
  ring-offset: 2px
  ring-color: primary
```

## Taskbar reference colours

These are the Windows 10 default taskbar colours measured on the owner's machine on 2026-12-09 (100% scaling, accent colour and transparency off); they are used only for the tray icon contrast test and render sheet, not for UI surfaces.

```yaml
taskbar:
  light: "#EEEEEE"
  dark: "#101010"
```

## Motion & Micro-interaction

Motion is subtle and functional: the battery bar eases smoothly when percentage updates (`280ms`), the tray popup fades and slides up 6px on open (`180ms`), and interactive rows or toggles respond in `120ms`. Nothing loops or pulses decoratively.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  popup-enter:
    duration: 180ms
    delay: 0ms
    timingFunction: cubic-bezier(0.16, 1, 0.3, 1)
  bar-ease:
    duration: 280ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  dialog-enter:
    duration: 220ms
    delay: 0ms
    timingFunction: cubic-bezier(0.16, 1, 0.3, 1)
```

## Voice & Content Strategy

- **Tone:** Calm, factual, and neighborly. Never scold or alarm the user ("Time to plug in your Example Buds — 15% left" rather than "CRITICAL BATTERY WARNING!").
- **Honest uncertainty:** Show `"Updated 20 s ago"`, `"Battery data may be outdated"`, and `"Not connected · Last seen 3 h ago: 90%"` plainly, with muted slate styling instead of error red.
- **Capitalisation & numerals:** Sentence case for headings, labels, and buttons. Percentages use tabular numerals and no space (`84%`), including prose and status lines. Relative times use short units (`20 s ago`, `3 h ago`, `~6 h 40 m left`).

## Components

Component states (default, hover, focus, disabled) are in `design/components/code.html`. The `@components/*.html` references below are names only.

- **Battery Bar** → `@components/battery-bar.html` — `battery-bar-default`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Dialog** → `@components/dialog.html` — `dialog-default`
- **List Row** → `@components/list-row.html` — `list-row-default`
- **Rule Row** → `@components/rule-row.html` — `rule-row-default`
- **Toggle** → `@components/toggle.html` — `toggle-standard`, `toggle-label`, `toggle-description`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`
