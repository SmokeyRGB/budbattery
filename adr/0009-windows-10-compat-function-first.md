# 0009: Windows 10 + 11, function first, design second

Status: Accepted (2026-12-08)

## Context
The owner's machine is Windows 10 (build 19045). The design mocks assumed Windows 11 effects (Mica, acrylic, backdrop blur).

## Decision
- Windows 10 and 11 must both work. No Mica, acrylic, DWM system backdrop, Win11 DWM corners or Segoe UI Variable. Surfaces are solid or ~95% opaque; rounded corners and shadows are drawn by the app.
- Where a design detail endangers legibility or function (notably tray icons), function wins; within that the UI should look as modern as possible.

## Consequences
- Translucency in the mocks is an optional Windows 11 extra at most, not a design dependency.
