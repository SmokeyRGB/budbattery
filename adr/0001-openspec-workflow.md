# 0001: Plan and build through OpenSpec, one change per roadmap item

Status: Accepted (2026-12-08)

## Context
The app has many separable features. The owner wants each tackled individually with the OpenSpec library (`/opsx:*` commands), and planning approved before code.

## Decision
- Every feature is one OpenSpec change (`/opsx:explore` → `propose` → `apply` → `archive`), listed in `ROADMAP.md` with scope, dependencies and done-criteria.
- No code before a change's proposal, design and tasks are approved. Out-of-scope findings become their own change.
- Start with change 00 (design system adoption) and 01 (backend spike), which can run in parallel. Changes 01 and 02 stay separate.
- `openspec/config.yaml` points every artifact at `CLAUDE.md`, `ROADMAP.md` and `design/README.md`.

## Consequences
- `ROADMAP.md` is a living plan: keep Status, Hazards and Decisions current.
- Tasks must mark hardware-dependent checks as manual steps for the owner.
