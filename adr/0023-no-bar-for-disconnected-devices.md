# 0023: How devices that are not connected are shown

Status: Accepted (2026-12-10, owner, change 05 round-2 check; evidence in `openspec/changes/archive/2026-12-10-05-popup-card/validation.md`). Supersedes the row-style part of [0016](0016-tracked-set-and-device-list-states.md) ("a hollow dashed bar instead of a fill") and 0016's S6 and S7 headline layout.

## Context
ADR 0016 gave disconnected rows in the device list a hollow dashed bar instead of a filled one, so that a stored, not-live value could not be mistaken for a live level. Change 05 built it that way for the list rows and the S6 card. In the real popup (2026-12-10) the owner found the dashed outline odd-looking and asked for it to be removed.

## Decision
- A device that is not connected shows **no** battery bar, both in list rows and on the tracked-device card in S6.
- Such a row stays muted (disconnected tokens) and shows its value only as text: "Last seen 2 d: 60%", "Last seen: 60%", or "Not connected" when no value is known. The S6 card shows "{name} · Not connected" and "Last seen 3 h ago: 90%".
- Connected devices keep the filled bar coloured by battery status.
- Added on 2026-12-10 (owner, after change 05's third code review): a stored value is shown only as text, never as a large or right-aligned percent. The S6 card's headline is the name alone, shortened with an ellipsis if it does not fit. Under it a status line that is never cut off reads "Not connected · Last seen 3 h ago: 90%", "Not connected · Last seen: 90%", or "Not connected". There is no hero percent. Not-connected list rows have no percent at the right edge. This matches the CLAUDE.md rule "Only show a live value when connected".
- S7 likewise: the headline is the name alone, followed by the status line "Not found" and the existing hint. This replaces ADR 0016's S7 headline "{name} not found", so a long name can no longer hide the status.

## Consequences
- The muted text and the missing bar together mark a value as not live, so the old reason for the dashed style is still met.
- The `design/` mocks still draw the dashed bar; `design/README.md` says to ignore it.
- CLAUDE.md, ROADMAP.md and `design/README.md` point here. ADR 0016 marks its row-style bullet as superseded.
