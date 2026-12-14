# Proposal: 07-reminder-rules-engine

## Why

The app shows the tracked device's level but never tells the user it is running low. That is the main reason it exists, after the MVP. Reminders must fire on trustworthy values only. Change 06b made sure a connected value is confirmed before it is shown (ADR 0024), so the logic can now be built on top of the service's snapshots. This change adds the logic and its storage. Change 08 adds the sounds, the dialog and the toast that act on it.

## What Changes

- New pure module `reminders.py` (no Qt, no Windows, no I/O):
  - A **rule** is a level (1–99) plus a non-empty set of actions: tone, dialog and toast. A rule with a tone action names its tone or uses the app's default tone, which change 08 picks. The rule's colour is derived from its level by the UI and is not stored (ADR 0006).
  - **Firing** (owner, 2026-12-14). Each rule is armed until it fires:
    - The first confirmed live level at or below an armed rule's threshold fires it once. This also applies right after an app start, a reconnect or a newly tracked device.
    - A rule re-arms when a live level rises above its threshold.
    - Stale (S4), missing (S2) and not-connected values never fire a rule or re-arm one.
  - **Lowest wins** (owner, 2026-12-14). When one step reaches several armed rules, only the lowest threshold runs its actions. The others count as fired silently. At most one reminder fires per poll.
  - **"Remind again at N%"**: a one-time follow-up threshold below the level that fired. It fires once with the actions of the reminder it came from. It is removed when it fires, when a live level rises above the threshold that created it (the device was charged), or when the tracked device is not connected (owner, 2026-12-14). Only one follow-up is pending at a time.
  - **Default N** for the picker: half the fired level, rounded down, never below 1%. There is none (the button is hidden) when the level is 1% or a rule with a lower threshold exists (ADR 0007).
  - **Default rule**: a tone at 15% with the default tone.
- `DeviceService` runs the engine on every successful poll for the tracked device. CLAUDE.md's architecture already places alerts there. The snapshot gains a `reminder` field holding the reminder that fired in that poll, if any. The service gains `remind_again(level)` for change 08's dialog.
- `config.json` gains a `reminders` key: per MAC, the rules, which rules have fired, and the pending follow-up.
  - Rules are kept per device, including devices that are no longer tracked, so switching back restores them (owner, 2026-12-14).
  - A tracked device with no entry gets the default rule. This covers first runs and configs written before this change. Deleting every rule (change 09) leaves an empty list, and the default does not come back.
  - Fired flags are saved, so restarting the app at 12% does not repeat the 15% reminder (owner, 2026-12-14).
  - The format version stays 1, because older versions keep unknown keys.
- New ADR 0025 records these semantics. It amends ADR 0006 (what "fires once on a downward crossing" means at start and reconnect, lowest wins, per-device storage) and ADR 0007 (the follow-up's lifetime and the default-N formula). CLAUDE.md "Reminders", ROADMAP.md (Status, Decisions, Open question 2) and the ADR index are updated to match.

Out of scope:
- playing tones, showing the dialog or the toast, the handler registry, sourcing tones (change 08)
- wiring `Snapshot.reminder` to handlers and calling `remind_again` from the dialog (change 08)
- adding, editing and removing rules, which needs a `set_rules` API (change 09). Until then the only rule is the default.
- any visible change: the app looks and behaves the same until change 08
- hysteresis on re-arm (see design, Risks)

## Capabilities

### New Capabilities
- `reminder-rules`: The reminder rule model (level, actions, tone), the default rule, when a rule fires and re-arms, lowest-wins, the one-time "Remind again at N%" follow-up and its default N, and how the device service applies them to the tracked device.

### Modified Capabilities
- `device-service`: "Poll step and snapshot" adds the reminder that fired in the poll.
- `app-config`: new requirement for storing reminder rules, fired flags and the follow-up per MAC, kept for untracked devices. "Defaults when no file exists" also says that a new file holds no reminders.

## Impact

- Code:
  - new `src/budbattery/reminders.py`
  - `service.py`: runs the engine in `poll()`, adds the default rule and resets the fired flags in `track()`, adds `remind_again()`, adds `Snapshot.reminder`
  - `config.py`: `Config.reminders`, plus parsing and saving of the `reminders` key
  - No Qt code changes and no new dependencies.
- Tests: new `tests/test_reminders.py` (pure, table-driven); additions to `tests/test_service.py` and `tests/test_config.py`. Fake backend, fixed clock, temporary config path. No Qt, no hardware.
- Docs: ADR 0025 (new), ADR 0006 and 0007 (amended-by lines), `adr/README.md`, CLAUDE.md "Reminders" and planned layout, ROADMAP.md.
- Consumers: change 08 reads `Snapshot.reminder` and calls `DeviceService.remind_again()`. Change 09 edits the rules.
- Privacy: the `reminders` key is keyed by real MACs in the user's app-data folder, never in the repo. Tests use synthetic MACs.
