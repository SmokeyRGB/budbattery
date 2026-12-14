# 0024: Battery value freshness after a connect

Status: Accepted (2026-12-11, owner, at change 06b's gate; evidence in `openspec/changes/archive/2026-12-14-06b-battery-freshness/validation.md`).
Partially supersedes [0018](0018-backend-scan-contract.md) (the battery rule while connected) and [0022](0022-event-triggered-polls.md) (the single 5 s follow-up poll).

## Context
The app can show a stale battery value as live right after a connect. Two cases were found on the owner's headset on 2026-12-10:
- **Two nodes disagree.** After Bluetooth was turned on, the headset's BLE node connected first and still held a stored 70%. Then the hands-free node (live 90%) qualified too, and ADR 0018's "lower value" tie-break kept the stale 70%. Evidence: `openspec/changes/archive/2026-12-10-04b-event-based-updates/validation.md`.
- **One node is not refreshed yet.** After a reconnect, Windows keeps the hands-free value from before the disconnect until the headset sends a new report. The old value is shown as live until the next 30 s tick.

Both put a wrong number in the tray icon, and change 07 would fire reminders from it. How long each node needs to become fresh is unknown. Change 06b's spike (2026-12-11, Windows 10, one headset) measured it: after 11 minutes in the case, the hands-free value stayed at the pre-case level for 12.7 s after the connect. After Bluetooth on, the BLE link was up for only about 3.5 s and its value stayed stale; the two nodes disagreed for 1–2.5 s in each of 3 runs. Plain reconnects showed no change (the data cannot tell "same value" from "no report").

## Decision
- **Confirmed values only.** While connected, a node's value counts once it is confirmed: it changed after the node's link came up, or the link has been up for the settle time. Until a qualifying node is confirmed, the battery is `None`, which the app shows as S2 ("No battery level yet"). No reminder can fire from it.
- **Most recently changed wins.** Among confirmed qualifying nodes, the node whose value the backend last saw change wins. The lower value is the last resort, when no change was seen (for example right after an app start). No fixed transport preference.
- **Memory** lives in the backend, per run: when each link came up and when each node's value last changed. Durations use a monotonic clock, not the scan timestamp.
- **Follow-up polls** after a device change become a short schedule instead of the single 5 s poll, ending just after the settle time.
- **Numbers (owner, 2026-12-11):** settle time **15 s**, the slowest measured refresh (12.7 s, earbuds out of the case) plus 2 s, rounded up. Follow-up polls at **5 s and 17 s** after the last device-change report, and the same schedule once after the first poll at app start.
- **Revised (owner, 2026-12-13, after change 06b's code review):** a third follow-up at **22 s**. The connected flag goes up 0.15–0.27 s after the report, so the immediate poll often sees the link down and the backend first sees it at the 5 s poll; 5 + 15 + 2 = 22. The start schedule counts from the end of the first poll. Only changes seen since a node's current link came up count for "most recently changed", and a scan that cannot read a connected flag leaves the link's state unchanged unless another node of the link read it cleanly. After more than 90 s of wall-clock time without a scan (for example sleep), every link counts as just up again.
- **Rejected:**
  - a Windows timestamp for the battery value: none exists; only the battery property moved with a change (spike, finding 3)
  - WinRT `DeviceWatcher` as a trigger: it does report battery changes within 0.3 s (finding 4), but it does not shorten S2 for unchanged values and needs four runtime packages. It can be its own change later.
  - "lower value" as the main tie-break: after Bluetooth on it shows the stale BLE value (04b, and 3 of 3 runs in this spike)
  - a fixed transport preference: CLAUDE.md, owner

## Consequences
- `Backend`, `Scan`, `Reading`, `FakeBackend`, the service and the UI stay unchanged. S2 already exists end to end.
- S2 shows after a connect, or after an app start, for up to about 22 s when the value does not change sooner, and for about 20 s after Bluetooth on (link flicker).
- The settle time rests on one measurement. A headset that reports later than 15 s still has its old value confirmed by waiting.
- Still unverified: Windows 11 and BLE-only devices.
