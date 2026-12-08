# 0015: Change order and pyproject ownership

Status: Accepted (2026-12-08)

Supersedes the sentence in [0001](0001-openspec-workflow.md) that says changes 00 and 01 run fully in parallel.

## Context
Change 00 needs PySide6 for its Qt spike and `tokens.py`, but `pyproject.toml` is created by change 01. Running both in parallel would have two changes creating the same file. Separately, the device-selection change (selector) only adds the "Track this device" control; it needs the popup card to exist first.

## Decision
- Change 01 (`backend-spike`) creates `pyproject.toml`.
- Change 00 (`design-system-adoption`) starts right away with design and licence work. Its Qt spike and `tokens.py` wait until 01's `pyproject.toml` is on main; 00 then adds PySide6 to it.
- Popup-card (05) comes before device-selection (06). 05 renders the states, the card and the read-only grouped list; 06 adds only the "Track this device" selector.
- The tracked set (persisted tracked MACs, `config.py`) lives in change 03 (`device-service`), not in the selection change.

## Consequences
- Hazard: 00's Qt spike is blocked until 01's `pyproject.toml` is on main.
- 09 depends on 08 and 06; 13 depends on 12 and 05.
- ROADMAP.md, CLAUDE.md and 0001 are updated to match.
