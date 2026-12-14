# Validation: 08-reminder-handlers (owner checks on hardware, group 11)

Windows 10 (build 19045), the owner's earbuds connected, app run from source with `--debug`. Device names and MACs stay out of this file. Times are Berlin time.

## 11.1 Tone, toast and dialog (2026-12-14) — pass

- 99% rule with tone, dialog and toast, fired at a live 40% about 17 s after start (23:22:12).
- The owner confirmed: the chime played once in the earbuds; the toast showed the device name with 40% and "Your 99% reminder"; the dialog appeared centred without taking focus from the window being typed in.

## 11.2 Remind again at a level (2026-12-14) — pass

- Config: only a 99% rule with tone, dialog and toast, armed (the 15% rule was removed for this check; the original config is kept as `config.json.bak-0814` in the app data folder).
- Fired at 23:43:01 at a live 40%. After the level change (task 9.4) the levels shown were 30%, 20%, 10%.
- The owner chose 30%. Log: `follow-up set at 30% (from the 99% reminder)` (23:43:34). `config.json` held `follow_up: {level: 30, rearm_above: 99, ...}`.
- Owner remark: the first build showed no level switch because a lower rule existed. Decision: levels are the live level minus 10, 20 and 30 above the next lower rule; the switch always shows (task 9.4).
- Owner remark: the minute labels were cramped; they now read `1m` … `15m`, with the full unit for screen readers.

## 11.3 Got it (2026-12-14) — pass, theme switch not checked

- Run 23:42–23:46: the 30% level follow-up fired at 23:44:44 at 30% ("threshold 30% at level 30% (follow-up)"). A 1-min timed follow-up from it fired at 23:46:01; the owner answered "Got it". No follow-up was logged or stored, and the next run (23:46:15–23:47:21) fired nothing: the fired flag was kept and the timed follow-up was not saved across the restart.
- Not checked: the dialog following a Windows theme switch while open (the owner skipped it on 2026-12-14).
- A later run (23:47:41) fired the 99% rule again: the owner had edited `config.json` between the runs (confirmed). Not a bug.

## 11.5 Remind again after 1 min, first half (2026-12-14) — pass

- With the 99% and 15% rules: fired at 23:22:12 at 40%, the owner chose 1 min at 23:22:37, the timed follow-up fired at 23:23:38 at 40% (log: `timed follow-up after 1 min fired at level 40%`).
- A second run (23:48:29 → 23:49:29) gave the same; the owner confirmed the toast text "Reminding you again after 1 min".
- Second half (2026-12-14), pass: the owner chose 1 min at 23:56:08, then disconnected the earbuds. Log at 23:56:17: `timed follow-up after 1 min dropped without firing` (state S1 → S6). Nothing fired after the reconnect at 23:58.

## 11.4 Missing tone falls back (2026-12-14) — pass

- The 99% rule named `custom/missing-tone.wav`; no custom tones folder exists. Fired at 23:55:45 at 30%; log: `tone 'custom/missing-tone.wav' not found; playing the default tone`. The owner heard the chime.
- Variant used instead of renaming the shipped default file: the missing default is covered by the unit tests (`test_a_missing_default_logs_an_error_and_plays_nothing`).

After the checks the owner's original config was restored from the backup.

## Hazard for change 11

- Qt logs at start: `Using Qt multimedia with FFmpeg version 9.0.2 LGPL version 2.1 or later` (the licence the installed files did not state, `spike.md`).
