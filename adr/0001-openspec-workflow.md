# 0001: Plan and build through OpenSpec, one change per roadmap item

Status: Partially superseded by 0015

## Context
The app has many separable features. The owner wants each tackled individually with the OpenSpec library (`/opsx:*` commands), and planning approved before code.

## Decision
- Every feature is one OpenSpec change (`/opsx:explore` → `propose` → `apply` → `archive`), listed in `ROADMAP.md` with scope, dependencies and done-criteria.
- No code before a change's proposal, design and tasks are approved. Out-of-scope findings become their own change.
- Start with 01 (backend spike); 00 starts in parallel with design and licence work, its Qt spike waits for 01's pyproject (see 0015). Changes 01 and 02 stay separate.
- `openspec/config.yaml` points every artifact at `CLAUDE.md`, `ROADMAP.md` and `design/README.md`.

## Consequences
- `ROADMAP.md` is a living plan: keep Status, Hazards and Decisions current.
- Tasks must mark hardware-dependent checks as manual steps for the owner.
