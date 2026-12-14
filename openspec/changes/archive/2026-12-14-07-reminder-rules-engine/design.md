# Design: 07-reminder-rules-engine

## Status

- 2026-12-14: proposed. Owner answers on 2026-12-14:
  - fire once from the first live level at or below the threshold, with the fired flag saved
  - lowest threshold wins
  - rules per device, kept after switching
  - a follow-up is dropped on charge or on disconnect and saved otherwise
- 2026-12-14: approved by the owner (`/opsx:apply`); implementation on `feat/07-reminder-rules-engine` by a Sonnet subagent, reviewed by the planner. D3's signature gained `mac` before the hand-over (D2 puts the MAC on `Reminder`).
- 2026-12-14: tasks 1.1–7.1 done; planner reviewed the full diff (deleted lines included), reran pytest (985 passed), ruff check and ruff format. Open: 7.2 (owner, optional) and 7.3 (`/code-review high`). Review nit for 7.3: `_is_int` exists in both `config.py` and `reminders.py`.
- 2026-12-14: `/code-review high` found 6 issues, all verified. The owner approved fixes for 2, 3, 4 and 6 (tasks group 8). Findings 1, 4 (the routing) and 5 go to change 08's scope, and for 5 the picker keeps N below the current level. The `_is_int` nit is not fixed: a shared helper would need a new public function in `reminders.py` or `backend/base.py` for a two-line check.

## Context

Motivation and scope: [proposal.md](proposal.md). Required behaviour: [specs/reminder-rules/spec.md](specs/reminder-rules/spec.md), [specs/device-service/spec.md](specs/device-service/spec.md), [specs/app-config/spec.md](specs/app-config/spec.md).

Current state (main at `b561e80`, after PR #12):
- `service.py`: `DeviceService.poll()` and `track()` run under one lock and return a frozen `Snapshot` (state S1–S8, `tracked: DeviceEntry`, `seq`). The service holds the only in-memory `Config` and is the only code that calls `ConfigStore.save()` (`service.py`: `poll`, `track` and `close`).
- S1 means connected, confirmed (ADR 0024: changed since link-up or 15 s up) and not stale (ADR 0019: changed within 60 min). S2 is connected without a confirmed level.
- `config.py`: `Config(tracked, last_seen, extra)`. `_KNOWN_KEYS = {"version", "tracked", "last_seen"}`; other top-level keys survive a save in `extra`. Records of untracked MACs are dropped on save.
- `poller.py` passes snapshots to the UI thread and drops one whose `seq` is older than the last one passed on (`_deliver`).
- Nothing in the code knows about reminders yet.

## Goals / Non-Goals

**Goals:**
- All reminder decisions in one pure module, tested with plain values (no clock, no Qt, no I/O).
- One config writer, so rules, fired flags and last-seen records cannot overwrite each other.
- A reminder event that change 08 can act on without any decision logic of its own.

**Non-Goals:**
- No API to add, edit or remove rules (change 09). Tests build `Config` values directly.
- No Qt wiring and no handlers (change 08). The app's behaviour does not change visibly.
- No time-based logic: no snooze timers, no rate limits.

## Decisions

### D1. Pure `reminders.py`, run by `DeviceService`

- `reminders.py` holds the value types and three pure functions (D2, D3, D6). It imports nothing from `service.py` or `config.py`, so both can import it without a cycle.
- `DeviceService` calls the engine inside `poll()` under its lock, keeps the per-device state in its `Config`, and saves it with the same `ConfigStore` as before.
- Why in the service: it is the only config writer. A separate engine with its own save, for example in the UI thread, would load the config at start and later write back a stale copy of `tracked`/`last_seen` (or the service would overwrite the rules): a lost update. CLAUDE.md's architecture already lists "alerts" in `DeviceService`.
- Alternative rejected: a `ReminderService` class with its own lock that shares `ConfigStore`. It needs a shared config owner or a merge on save; that is more code for one caller (YAGNI). The split point, if the service grows, is "config owner" versus "state derivation".

### D2. Types

```python
class Action(StrEnum):
    TONE = "tone"; DIALOG = "dialog"; TOAST = "toast"

@dataclass(frozen=True)
class Rule:
    level: int                       # 1..99
    actions: frozenset[Action]       # non-empty
    tone: str | None = None          # tone id; None = the app's default tone (change 08)

@dataclass(frozen=True)
class FollowUp:
    level: int                       # 1..rearm_above-1
    rearm_above: int                 # threshold of the rule it came from
    actions: frozenset[Action]
    tone: str | None

@dataclass(frozen=True)
class DeviceReminders:               # one per MAC
    rules: tuple[Rule, ...]          # distinct levels, stored order kept
    fired: frozenset[int] = frozenset()   # levels of fired rules
    follow_up: FollowUp | None = None

@dataclass(frozen=True)
class Reminder:                      # what fired; carried on Snapshot.reminder
    mac: str
    threshold: int
    level: int
    actions: frozenset[Action]
    tone: str | None
    follow_up: bool
    suggested: int | None            # default N for "Remind again at N%"
    rearm_above: int                 # threshold of the originating rule (for a follow-up)

DEFAULT_RULES = (Rule(15, frozenset({Action.TONE})),)
```

- Constructors validate (`__post_init__`, `ValueError`), as `Reading` and `LastSeen` do.
- **A rule is identified by its level.** Levels are unique per device (spec "Rule content"), so `fired` is a set of levels. There are no ids to keep in sync. Consequence for 09: changing a rule's level makes it a new, armed rule. `fired` entries that match no rule are dropped.
- `tone=None` means "the default tone". Change 08 picks that tone (ROADMAP open question 2), so 07 does not name a tone that does not exist yet. `tone` is kept even when the tone action is off, so 09 can toggle the action without losing the choice.
- `Action` is a `StrEnum` so new kinds are one line. Change 08's handler registry is keyed by it.
- `Reminder` carries the MAC so `remind_again` can refuse a request for a device that is no longer tracked (D5).

### D3. Evaluation: `evaluate(state, mac, level, connected) -> (state, Reminder | None)`

Inputs come from the service (D4): `mac` is the tracked MAC, copied into the `Reminder`; `level` is the tracked device's battery when the state is S1, else `None`; `connected` is whether the tracked entry is connected. The function returns the next state and at most one reminder:

1. Not connected: drop the follow-up and return (no reminder). This covers S5–S8.
2. `level is None` (S2, S4): return unchanged.
3. Re-arm: remove from `fired` every level below `level`. If `level > follow_up.rearm_above`, drop the follow-up.
4. Candidates: armed rules with `rule.level >= level`, plus the follow-up if `level <= follow_up.level`.
5. No candidates: return. Otherwise the lowest threshold wins, and a rule beats a follow-up on a tie. Mark every candidate rule fired and drop the follow-up if it was a candidate. Build the `Reminder` with `suggested` from D6.

- Re-arm (`< level`) and candidates (`>= level`) never overlap, so the order of steps 3 and 4 does not matter.
- "Lowest wins" means one reminder per poll, so a tone and a dialog never come back to back from one drop.
- Step 1 runs for S5–S8 with no level. It does not touch `fired`: a disconnect is not a charge.
- The function needs no time. Freshness and staleness are already in the state code.

### D4. Service integration

- `Config` gains `reminders: Mapping[str, DeviceReminders]`.
- **Load:** if a MAC is tracked and has no entry, the service adds `DeviceReminders(DEFAULT_RULES)` in memory. It is saved with the next save. Only a fire, a follow-up or a track triggers a save, so a pre-07 config is not rewritten at start.
- **`poll()`:** after `_apply(scan)` and only for a poll that is not superseded:
  - build the snapshot
  - if a MAC is tracked, call `evaluate` with that MAC, `level = tracked.battery if state is S1 else None` and `connected = tracked.connected`
  - if the device's `DeviceReminders` changed, store it and save, once per poll together with the existing D4 save triggers of change 03
  - publish with `reminder=` set
  - failed polls do not evaluate
- **`Snapshot.reminder: Reminder | None = None`**, a new last field with a default, so existing constructors in tests keep working. `_build()` never sets it; only `poll()` passes one to `_publish`, so `track()` and error snapshots hold none (spec "Poll step and snapshot").
- **`track(mac)`** with a different MAC: the entry keeps its rules, or gets `DEFAULT_RULES` if it has none; `fired` and `follow_up` are cleared. The same MAC changes nothing. Saved by the save `track()` already does.
- **Logging:** `info` when a reminder fires (threshold, level, follow-up or not) and when a follow-up is set or dropped; `debug` on re-arm. No per-poll logging.

### D5. `remind_again(reminder, level) -> bool`

- Under the lock: return `False` (and log at info level) when `reminder.mac` is not the tracked MAC. Raise `ValueError` when `level` is not an int from 1 to `reminder.level - 1`, because that is a caller bug: the dialog's picker must enforce it.
- Otherwise set `follow_up = FollowUp(level, rearm_above, reminder.actions, reminder.tone)` and save. `rearm_above` comes from `Reminder.rearm_above`: the rule's threshold for a rule reminder, and the original rule's threshold, carried over, for a follow-up reminder. So a follow-up made from a follow-up still drops when the device is charged above the first rule. Alternative rejected: recomputing it from the current rules, which breaks when a rule was edited in between.
- It does not publish a snapshot. Nothing visible changes until the next poll.
- The pure helper `with_follow_up(state, reminder, level)` in `reminders.py` does the validation and building. The service method only adds the lock, the MAC check and the save.

### D6. Suggested N

`suggested(level, rules) = None if level <= 1 or any(r.level < level for r in rules) else max(1, level // 2)`.
- "Roughly half" (ADR 0007) becomes "rounded down": 15 → 7, 10 → 5, 3 → 1.
- With "lowest wins" every rule below the fired level is still armed, so "a lower rule exists" means another reminder will come anyway. That is the case ADR 0007 hides the button for.

### D7. Config format

```json
"reminders": {
  "02:00:00:00:00:01": {
    "rules": [{"level": 15, "actions": ["tone"], "tone": null}],
    "fired": [15],
    "follow_up": {"level": 7, "rearm_above": 15, "actions": ["tone"], "tone": null}
  }
}
```

- `"reminders"` joins `_KNOWN_KEYS`. Every entry is written, not only the tracked MAC's (spec "Untracked device keeps its entry"). `fired` is written sorted.
- **Format version stays 1.** An older build loads the key into `extra` and writes it back unchanged, so the data survives a downgrade. A version bump would make every older build refuse to save (ADR 0019).
- Parsing follows the existing record parser's style: one helper per level of nesting; every drop is logged at warning level with the MAC. Keys are MAC-normalised, and the first duplicate is kept. Per spec "Invalid reminder data":
  - an invalid rule, unknown action or duplicate level drops only that item
  - a `fired` item that is not an int or matches no rule drops only that item, with a warning; a `fired` value that is not a list, or a malformed `follow_up`, drops only that field (per-item `fired` handling: code review finding 3, 2026-12-14)
  - a non-object entry, or `rules` that is not a list, drops the whole entry, so the device gets the default rule again
- An unknown action written by a later version is lost on the next save. This is accepted: the format has no forward-compatible action list, and adding one now is speculative.

### D8. Docs

- `adr/0025-reminder-engine.md`: D1, D3 (latch at start and reconnect, lowest wins), per-device storage kept for untracked devices, follow-up lifetime, D6 formula, no hysteresis. It marks 0006 and 0007 "Amended by 0025" and adds a row to `adr/README.md`.
- CLAUDE.md "Reminders":
  - "A rule fires once when the level crosses the threshold downward" becomes the latch wording
  - add lowest wins and per-device storage
  - "Default N and picker UI are open questions" becomes "default N: half, rounded down (ADR 0025); picker in 00b/08"
  - planned layout: `reminders.py` comment unchanged
- ROADMAP.md: Status line for 07; Decisions (the four answers); Open question 2 notes that rules store "default tone" and 08 picks it.

## Risks / Trade-offs

Pre-mortem: "change 08 shipped, and reminders are annoying or missing. Why?"

- [A device with 1% steps hovers at 15/16%, so the 15% rule fires again on every dip] → ADR 0006 says re-arm "when the level rises above it", with no hysteresis. Earbuds report in 10% steps (CLAUDE.md), and ADR 0024's confirmation already removes node flicker. Recorded as a hazard; if seen, a hysteresis margin is a one-line change in `evaluate` plus an ADR.
- [Reminder lost: `poller._deliver` drops a poll snapshot when a `track()` snapshot with a higher `seq` was delivered first] → Needs a selection during the poll that fires. Tracking another device clears the fired flags anyway (judged afresh). Re-tracking the same device keeps the flag and loses that one reminder. Accepted as rare in 07; change 08 must deliver reminders so this cannot happen (owner, 2026-12-14, code review finding 1).
- [The user answers "Remind again at 7%" late, after the level dropped to 5%: a second reminder at the next poll] → Change 08's picker keeps N below the current live level (owner, 2026-12-14, code review finding 5).
- [Fired flag saved, device charged and drained elsewhere while the app was closed: no reminder at the next start] → The cost of the owner's "latch saved" choice. A full charge seen live re-arms. Recorded in ADR 0025.
- [Bluetooth link flicker after Bluetooth on (ADR 0024: about 3.5 s) drops a pending follow-up] → The owner chose "dropped on disconnect". The rule itself stays fired, so no repeat. Accepted.
- [A read-only config session (ADR 0019) cannot save fired flags, so a restart may repeat a reminder] → Rare. The existing error log covers it.
- [S1 needs a confirmed value, so the first reminder after a start or connect comes up to about 22 s late (ADR 0024)] → Intended: never fire from an unconfirmed value.
- [Editing a rule's level in change 09 re-arms it and fires at the next poll if the level is already below it] → Consistent with "judged afresh". Recorded for 09.
- [The config now holds data for untracked devices] → One small entry per device ever tracked. No cleanup (YAGNI).

## Migration Plan

- No migration step. A pre-07 `config.json` has no `reminders` key, so the tracked device gets the default rule in memory, saved at the first fire, follow-up or track.
- Rollback: an older build keeps the key in `extra` (D7). No data is lost.

## Open Questions

- Which shipped tone is "the default tone" (ROADMAP open question 2). Change 08 decides; 07 stores `null`.
- Whether change 08 delivers reminders on the snapshot signal or on a dedicated one (see the second risk). It does not change 07's API.
