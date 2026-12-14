# Tasks: 07-reminder-rules-engine

Legend: **[MANUAL – owner]** needs the owner's machine and headset. All MACs and names in code, tests and docs are synthetic (`02:00:00:00:00:NN`, "Example Buds"). Real output stays in chat.

Every group ends with `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` passing.

## 1. Branch

- [x] 1.1 Create branch `feat/07-reminder-rules-engine` from an up-to-date main. Verify with `git branch --show-current`, and check that `openspec/changes/archive/2026-12-14-06b-battery-freshness/` exists on the branch.

## 2. Decision record and project docs (design D8)

- [x] 2.1 Write `adr/0025-reminder-engine.md` per D8:
  - the engine runs in the service (D1)
  - the latch with saved fired flags (D3)
  - lowest wins
  - rules per device, kept for untracked devices
  - the follow-up's lifetime (dropped on charge or disconnect)
  - the default-N formula (D6)
  - no hysteresis, with the accepted risks
  
  Add "Amended by 0025" lines to ADR 0006 and 0007 and a row to `adr/README.md`. Verify every link between 0006, 0007, 0025 and the README resolves.
- [x] 2.2 Update CLAUDE.md "Reminders" (latch wording, lowest wins, per-device storage, default N) and ROADMAP.md:
  - Status line for 07
  - the four owner answers of 2026-12-14 under Decisions
  - Open question 2: rules store "default tone"; 08 picks it

  Verify: `grep -n "Default N and picker UI are open questions" CLAUDE.md` finds nothing, and `uv run pytest tests/test_repo_privacy.py` passes.

## 3. Pure types (`reminders.py`, design D2, spec "Rule content", "Default rule")

- [x] 3.1 Add `Action`, `Rule`, `FollowUp`, `DeviceReminders`, `Reminder` and `DEFAULT_RULES`, with `__post_init__` validation raising `ValueError`:
  - rule level 1–99; actions non-empty, all `Action`
  - follow-up `1 <= level < rearm_above <= 99`
  - `DeviceReminders`: distinct rule levels; `fired` entries that match no rule are dropped

  Verify with `tests/test_reminders.py`:
  - "Valid rule", "No actions", "Level out of range" (0 and 100; also a bool and a float)
  - a duplicate level is rejected
  - `DEFAULT_RULES` is one tone rule at 15 with `tone=None`

## 4. Evaluation (`reminders.py`, design D3 and D6)

- [x] 4.1 Add `suggested_remind_again(level, rules)` per D6. Verify with table tests: "Half the level" (15 → 7), "Lower rule exists", "Floor" (2 → 1), "Nothing below" (1 → none), and 10 → 5.
- [x] 4.2 Add `evaluate(state, mac, level, connected)` per D3. Verify with table-driven tests in `tests/test_reminders.py`, one per spec scenario:
  - "Downward crossing", "No repeat while low", "Already low at first reading"
  - "Charged and drained again", "Rise to the threshold only"
  - "Big drop", "One rule crossed"
  - "Follow-up reached", "Rule below the follow-up", a tie (rule wins, follow-up removed)
  - "Charged" (follow-up dropped above `rearm_above`), "Disconnected" (follow-up dropped, `fired` unchanged)
  - `level=None` while connected changes nothing
  - level 0 fires the lowest rule
  - "Default rule fires" (every `Reminder` field, including `rearm_above`)
- [x] 4.3 Add `with_follow_up(state, reminder, level)` per D5. Verify:
  - "Valid request" (actions and tone copied, `rearm_above` from the reminder)
  - "N not below the level" and N = 0 raise `ValueError`
  - a second request replaces the first
  - a follow-up made from a follow-up reminder keeps the first rule's `rearm_above`
- [x] 4.4 Verify spec "Reminder logic runs without Qt": a test runs `python -I -c "import budbattery.reminders, sys; assert not any(m.startswith('PySide6') for m in sys.modules)"` in a subprocess and asserts exit code 0.

## 5. Configuration (`config.py`, design D7, app-config spec)

- [x] 5.1 Add `Config.reminders` and parse the `reminders` key per D7: MAC normalisation, the first duplicate key kept, and the drop rules of spec "Invalid reminder data". Add `"reminders"` to `_KNOWN_KEYS`. Verify in `tests/test_config.py`:
  - "Fresh start" (no entries)
  - "Rule out of range", "Unknown action", "Damaged entry"
  - `rules` not a list drops the entry
  - a duplicate level is dropped with a warning
  - a bad `fired` value or `follow_up` drops only that field (corrected in 8.2: a bad `fired` item drops only that item)
  - each drop logs a warning (`caplog`)
- [x] 5.2 Save every entry (not only tracked MACs), `fired` sorted, version 1. Verify:
  - "Round trip" (rules, fired flags, follow-up)
  - "Empty rule list is kept"
  - "Untracked device keeps its entry"
  - the existing test "Foreign key survives" still passes
  - a file without `reminders` saves without the key until an entry exists

## 6. Service integration (`service.py`, design D4 and D5)

- [x] 6.1 Add `Snapshot.reminder` (last field, default `None`). In `__init__`, give a tracked MAC without an entry the default rules (in memory, no save). Verify in `tests/test_service.py`:
  - "Config from before reminders"
  - "All rules deleted" (empty list stays empty after a restart)
  - loading a pre-07 config does not write the file
- [x] 6.2 Run `evaluate` in `poll()` per D4: tracked device only; level only in S1; not on failed or superseded polls; at most one save per poll; info log on fire. Verify with `FakeBackend` scans and a fixed clock:
  - "Reminder only in its own poll"
  - "Stale value" (S4), "Disconnected value", "Level not confirmed yet" (S2), "Untracked device low"
  - a failed poll keeps the state and holds no reminder
  - "Restart while low" and "Restart after charging" (two service instances on one config path)
  - a poll that fires saves the fired flag once, and a poll that changes nothing saves nothing
- [x] 6.3 Update `track()` per D4: a different MAC keeps or creates its rules and clears `fired` and `follow_up`; the same MAC changes nothing. Verify:
  - "First device tracked" (default rule saved)
  - "Switch back", "Fresh judgment after tracking", "Re-tracking the same device"
  - the snapshot returned by `track()` holds no reminder
- [x] 6.4 Add `DeviceService.remind_again(reminder, level) -> bool` per D5. Verify:
  - "Valid request" (follow-up saved; a new service instance loads it)
  - "Device switched meanwhile" returns False and sets nothing
  - an out-of-range N raises `ValueError`
  - "Restart while connected" (follow-up still pending after a reload while the device stays connected)
  - the follow-up fires through `poll()` with `follow_up=True`

## 7. Checks

- [x] 7.1 Run `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` on the whole repo. Verify all pass and that `git diff --stat main` touches only the files named in design D1–D8, the tests and the docs.
- [x] 7.2 **[MANUAL – owner, optional]** With the app closed, set the tracked device's rule in `%APPDATA%\budbattery\config.json` to a level above the headset's current level, for example `{"level": 99, "actions": ["toast"], "tone": null}`. Start the app with `--debug` and keep the headset connected. Verify that the log shows one "reminder fired" line within about 25 s and none on later polls, and that a restart shows no new line. Nothing visible happens until change 08. Afterwards restore the rule or delete the `reminders` key. Result (owner, 2026-12-14): the 99% rule fired and `"fired": [99]` was saved in the config; the owner considered the check passed.
- [x] 7.3 Run `/code-review high` on the branch and fix the findings the owner approves. When fixing a finding, fix its whole defect class and name the sweep in the commit message.

## 8. Code review fixes (owner approved findings 2, 3, 4 and 6 on 2026-12-14)

- [x] 8.1 Finding 2: `_publish` stores the snapshot without the reminder and attaches it only to the returned one. Sweep: every path that returns the stored snapshot (the two superseded paths and the `snapshot` property). Verify: `test_a_superseded_poll_does_not_hand_out_the_reminder_again` fails with the old `_publish` and passes with the fix.
- [x] 8.2 Finding 3: a `fired` item that is not an int, or matches no rule, drops only that item with a warning (spec "Invalid reminder data"). Design D7 is corrected to match. Verify: `test_a_bad_fired_level_drops_only_that_level`, `test_fired_that_is_not_a_list_is_dropped`, `test_fired_without_a_matching_rule_is_dropped_with_a_warning`.
- [x] 8.3 Finding 4: `remind_again`'s docstring says to call it from a worker thread. Change 08's scope in ROADMAP.md names the routing, finding 1 (delivery) and finding 5 (picker bound). ADR 0025's Consequences record findings 1, 4 and 5. Verify by reading the diff.
- [x] 8.4 Finding 6: ROADMAP.md "Decisions so far" no longer states the old crossing rule without pointing to ADR 0025. Verify: `grep -n "Fires once on a downward crossing while connected;" ROADMAP.md` finds nothing.
- [x] 8.5 Run `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .`, all passing.

## Workflow follow-up

- Commit only when the owner asks. Push and open the PR only after the owner's explicit yes.
- Archive the change on its branch and push it into the open PR before merge (`/opsx:archive`), then update ROADMAP.md Status with the archive path.
- The owner merges the PR.
