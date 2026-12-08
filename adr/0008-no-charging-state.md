# 0008: Charging state is not tracked

Status: Accepted (2026-12-08)

## Context
Earbuds disconnect when put in the case, and the HFP battery value reports only the earbud, so charging is likely unobservable. Not verified.

## Decision
No charging UI, no "fully charged" or "charging ended" rules or events. The "100% Fully charged" rule and the "Charging session ended" row were removed from the mocks. Change 01 dumps all node properties once to confirm no reliable charging flag exists. Only if one does is a separate `charging-state` change proposed.

## Consequences
- Rules only fire on falling levels (see 0006).
