# 0010: QML for windows, Widgets for the tray

Status: Accepted (2026-12-09). The Windows 10 spike in change 00 passed every required criterion; results in [validation.md](../openspec/changes/archive/2026-12-09-00-design-system-adoption/validation.md).

## Context
The design needs many custom components (toggle, segmented control, battery bar, rule row, sparkline, chart), live light/dark switching and animations. Qt Widgets + QSS needs custom painting for most of these; QML is shorter.

## Decision
- QML (Qt Quick) for the popup, Detail and Settings windows and the reminder dialog. Tokens are exposed as a QML theme singleton backed by `tokens.py`.
- Qt Widgets only for `QSystemTrayIcon`, its menu and the `QPainter` icon rendering.
- Change 00 must first spike on Windows 10: frameless transparent popup with self-drawn corners and shadow near the taskbar, with the hero card and a toggle; also check tabular numerals support. If the spike fails, fall back to Widgets and record why in a new ADR.

## Consequences
- Two languages (Python, QML) and a larger exe; tests for QML components are harder than for Widgets.
- A frameless transparent popup flickers on open if it is hidden while opaque. It must fade its content to transparent and hide afterwards (found in the change 00 spike).
