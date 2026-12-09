# 0011: Tray icon is a runtime-painted number, DPI and taskbar-theme aware

Status: Accepted (2026-12-08); details decided in [0020](0020-design-system-in-code.md) (2026-12-09)

## Context
The owner wants the tray icon to show the tracked device's level (e.g. `84`). Windows shows tray icons at 16 px logical (20/24/32 px at higher scaling), so the mock's 32 px tile with border, number and bar would be unreadable at 100% scaling.

## Decision
- No per-percent assets. A `QPixmap` is painted with `QPainter` whenever level or state changes and set via `QSystemTrayIcon.setIcon`, as a `QIcon` with the sizes needed for the current DPI.
- Only the state variant differs: healthy, warning, critical, disconnected, no device.
- At small sizes the icon may simplify to a bold number on a status colour (no border, no bar). The mock's tile is the large-size variant.
- The icon follows the taskbar theme (registry `SystemUsesLightTheme`), not the app theme.
- Verify with real renders at 100/125/150/200% scaling before approval.

## Consequences
- `100` is condensed and the level bar shows at every size, including 16 px (ADR 0020).
