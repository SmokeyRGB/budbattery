# 0012: `./design` is the visual source of truth, adapted to decisions

Status: Accepted (2026-12-08)

## Context
The owner added HTML mocks and a token document. They contradict some decisions (charging, snooze/mute, Windows 11 effects, 32 px tray icon, theme toggles, `84 %` vs `84%`). A later session could restore removed elements.

## Decision
- `design/` is the visual reference; product decisions in `CLAUDE.md`, `ROADMAP.md` and these ADRs win over it.
- `design/README.md` is read first: it lists what to ignore in the mocks (preview controls, Tailwind, sample data) and every deliberate deviation.
- The mocks and `budbattery_design_system.md` were edited to match; each mock carries a banner pointing to the README.
- Percent format is `84%`, no space, everywhere.
- Missing: `components/*.html` sticker sheets (referenced but absent), rule editor, empty/error states, tray menu, focus styling, segmented control states. Change 00 adds them.
- Tokens map 1:1 to `tokens.py` / the QML theme; UI code uses tokens, not ad-hoc values.

## Consequences
- Any change to a decision must also update `design/README.md`.
