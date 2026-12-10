# Validation: 04-tray-icon

Run by the owner on the owner's Windows 10 machine on 2026-12-10. Real names and MACs are left out. Times are Berlin time, as the log file writes them.

## 8.1 Fake cycle in the real tray

- The owner watched `tools/fake_tray.py` cycle through None → S3 → S1 → S4 → S1 → S2 → S6 → S7 → S8 → S5, a scripted backend failure, the recovery, and a second cycle.
- Each step's icon and tooltip matched the spec table, the icon stayed centred and legible, and Quit worked: pass (owner: "Everything worked").
- The red Quit item was rejected during this check; it now uses the standard menu colour (task 5.4).

## 8.2 Real headset (usual headset tracked by hand in `config.json`)

| Time | Event | State |
|---|---|---|
| 09:41:44 | start | |
| 09:41:45 | first poll, headset disconnected | None → S6 |
| 09:42:15 | first poll after connecting | S6 → S1 |
| 09:42:45 | first poll after disconnecting | S1 → S6 |
| 09:42:50 | Quit | stopped |

- S1 with the right level within 30 s of connecting, S6 with the last level after disconnecting, tooltips as specified: pass (owner).
- No conflict warning appeared in the output: pass.

### Owner remarks and decisions (2026-12-10)

- The app does not create `%APPDATA%\budbattery\config.json`; the owner had to create it by hand. Decided: the app writes the default file at first start (task 6.5).
- Waiting up to 30 s for the level after connecting (and for the change after disconnecting) is too long. The owner asks for an update triggered by Windows when a Bluetooth device connects or disconnects. Decided: new change 04b `event-based-updates`, next after 04 (ROADMAP).

## 8.3 While the app runs

- **Taskbar theme switch.** First run failed: the icon kept the old theme until the next state change. Diagnosis with read-only probes and screenshots of the tray (2026-12-10): the registry notification and Qt delivery work, the app set the new icon at once, but Explorer removed the tray icons for about 15 s and then restored its stored old copy. Fixed by task 5.5. Re-test with `--debug`: both switches logged "tray icon shown again after a theme change; setting it again", and the icon showed the new theme about 15 s after each switch: pass. The owner finds 15 s long; almost all of it is Explorer's rebuild (the app adds at most 1 s).
- **Scaling change:** the icon stayed sharp: pass.
- **Second start:** still one icon, the log shows "started a second time; activation received": pass.
- **Menu:** native menu, Quit in the standard text colour: pass. The owner finds the empty check-mark column too wide and wants a custom, token-styled menu; moved to change 05 (owner, 2026-12-10).

## 8.4 Explorer restarted

- Windows Explorer restarted from Task Manager while the app ran: the icon came back with the current state, without restarting the app: pass.

## 8.5 Session end (simulated on the owner's real app)

The owner did not want to sign out (other work running). Instead, `WM_QUERYENDSESSION` and then `WM_ENDSESSION(FALSE)` were sent to every top-level window of the running budbattery only (6 windows, all delivered), the same check as task 6.3 but on the real app with the real config.

| Time | Event |
|---|---|
| 11:12:13 | start, first poll: tracked headset connected (S1), record unchanged, so no save |
| 11:12:24 | session-end messages: log "session end announced; saving the tracked device's record" |
| 11:14:45 | the app still ran: a second start was answered ("activation received") |

- `seen_at` in `config.json` afterwards: the first poll's time (11:12:13 Berlin, stored in UTC). Before, the file held the time from the previous instance's quit, so the session-end save wrote it: pass.
- The app kept running after the cancelled session end: pass.
- Not covered: whether Windows delivers the messages at a real sign-out. Windows documents that it sends them to every top-level window, and the app has a hidden one for this. The owner chose the simulated check instead of signing out (2026-12-10); a real sign-out or shutdown can confirm it when one happens anyway.
