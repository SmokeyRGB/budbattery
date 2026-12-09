# Validation: 03-device-service

Run by the owner on the owner's Windows 10 machine on 2026-12-09 (tasks 8.1 and 8.2), with a scratch config file, not the real `%APPDATA%` one. Real names and MACs are left out; the times are UTC as the service reports them.

## 8.1 Smoke run (two polls, nothing tracked)

- Both polls returned without an exception, in 0.107 s and 0.096 s.
- The state was S3 (nothing tracked); Bluetooth was on; there was no error.
- Six devices were listed:
  - one connected at 100%, live, its last-seen time advancing with each poll
  - five disconnected, showing their stored values (90% or none) with an unknown last-seen time
- `close()` with nothing tracked wrote no config file.

## 8.2 Track, disconnect, restart (usual headset)

| Time (UTC) | Event | State | Battery | Last seen |
|---|---|---|---|---|
| 12:21:14 | start, headset tracked | S3 → S1 | 100%, live | 12:21:13 |
| 12:21:44 | poll, still connected | S1 | 90%, live (inferred from the record, see note) | 12:21:44 |
| 12:22:14 | poll after the disconnect | S1 → S6 | 90%, not live | 12:21:44 |
| 12:22:52 | restart without tracking again | None → S6 | 90%, not live | 12:21:44 |

- S1 → S6 on disconnect: pass.
- The last-seen time froze at the last connected poll: pass.
- After the restart, S6 showed the same value and last-seen time from the persisted record. Windows' stored value (90%) equalled the record, so the time was used: pass.
- Note: the 12:21:44 output line was lost when the terminal output was copied. Its 90% follows from the code:
  - a disconnected entry shows the service's remembered last live value
  - that value is set only from a connected reading with a level
  - the entry showed 90% after the disconnect
  - the only connected scan after the 100% one was at 12:21:44, the last-seen time

  The drop from 100% to 90% within 30 s after tracking fits 10% steps, and ADR 0018 notes that Windows briefly shows an older value right after a connection.

## Owner's note on time zones

The service stores and compares UTC times only, so durations ("Last seen 3 min ago", staleness) are correct whatever the local zone is. Any UI that shows an absolute date or time must convert it to local time (the owner is in CET). This concerns changes 05 and 13, not the service.
