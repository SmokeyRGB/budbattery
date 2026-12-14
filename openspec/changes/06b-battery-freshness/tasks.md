# Tasks: 06b-battery-freshness

Legend:
- **[MANUAL – owner]** needs the owner on the Windows 10 machine with the real headset. Claude may run the spike or the app against real hardware (read-only) only when the owner agrees.
- Real names and MACs stay in chat and never go into the repo. All MACs and names in code, tests and docs are synthetic (`02:00:00:00:00:NN`, "Example Buds", "Example Headset").
- **No app code (`src/`) before task 3.1 is approved** (design D2).
- Numbers approved at the gate (owner, 2026-12-11): settle time 15 s, follow-ups at 5 s and 17 s, no WinRT. A third follow-up at 22 s added after the code review (owner, 2026-12-13, task 8.1).

Every group ends with `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` passing.

## 1. Branch and records (design D7)

- [x] 1.1 Create branch `feat/06b-battery-freshness` from an up-to-date main. Check first with `gh pr view 11` that PR #11 (change 06) is merged; if not, ask the owner which base to use. This change folder is untracked and carries over. Verify:
  - `git branch --show-current` names the new branch
  - `openspec status --change 06b-battery-freshness` lists all four artifacts as done
- [x] 1.2 Update ROADMAP.md:
  - Status: 06b in progress, spike first, 06c merged into it (owner, 2026-12-11)
  - the 06b row: name `battery-freshness`, scope covering 06c
  - remove the 06c row; it points to 06b
  - 07 keeps its dependency on 06b

  Create `adr/0024-battery-freshness-after-connect.md` with Status "Proposed; spike running (change 06b)" and the context from design D1. Add its row to `adr/README.md`. Verify that the ROADMAP Status line and the ADR Status line say the same, and that every link in `adr/README.md` resolves.

## 2. Spike (`spikes/battery_freshness/watch.py`, design D1)

- [x] 2.1 Write `spikes/battery_freshness/watch.py` per D1:
  - the 250 ms sampler on `read_nodes()`, printing changes per node and the per-token link state per MAC
  - `[event]` lines from `CfgmgrDeviceEvents`
  - the property diff via `dump_node_properties()` on each battery or connected change
  - the optional `--winrt` `DeviceWatcher` with the battery key, using lazy imports from the `spike` group
  - timestamped `--- note ---` lines from typed notes
  - a clean exit on Ctrl+C
  - a module docstring with the D1 steps

  No `src/` changes. Verify:
  - `uv run python spikes/battery_freshness/watch.py --help` prints the steps
  - `uv run ruff check spikes` passes
  - with the owner's OK, a 10 s run without device changes prints the subscription lines and exits cleanly on Ctrl+C

  Done 2026-12-11 with the owner's OK: a 10 s run printed `[event] subscribed`, the initial node and link states, no errors, and exited with code 0. It ended through end of input, not Ctrl+C (no console in Claude's shell); both take the same shutdown path, and the owner's run in 2.2 exercises Ctrl+C.
- [x] 2.2 **[MANUAL – owner]** Run the spike (with `--winrt` too, if `uv sync --group spike` works). Go through D1 steps 1–6 and paste the output into chat, or point to the local scratch file. Verify that every step is in the output, separated by the owner's notes.
- [x] 2.3 Write `openspec/changes/06b-battery-freshness/validation.md`, with real IDs replaced by synthetic ones. Per step and node, record:
  - link-up time
  - the value at link-up, and whether it equals the value before the disconnect
  - the time from link-up to the first change (min and max)
  - how long qualifying nodes disagreed
  - properties that moved with the battery value
  - the WinRT result

  Verify that `uv run pytest tests/test_repo_privacy.py` passes.

## 3. Gate: owner approves the rule's numbers (design D2)

- [x] 3.1 Propose in chat, from `validation.md` and the D2 rules:
  - the settle time
  - the follow-up schedule
  - the paper replay of steps 2–4 under the rule
  - each D2 escalation that applies: a refresh slower than 30 s, a node that never refreshed, a usable Windows timestamp, a fast WinRT notification

  **Wait for the owner's explicit approval.** Verify that the approval and its date are recorded in `validation.md`.
- [x] 3.2 Set ADR 0024 to Accepted. It records the rule, the numbers, the evidence and the rejected options. Add "Partially superseded by 0024" to the Status lines of ADR 0018 and ADR 0022, and update their rows in `adr/README.md`. Verify that every link in the three ADRs and `adr/README.md` resolves.
- [x] 3.3 If the gate changed a number or chose another mechanism (a Windows timestamp, WinRT), revise the specs, design D3–D5 and these tasks with `/opsx:update` before group 4. Otherwise record "no revision needed" in `validation.md`. Verify that `openspec validate 06b-battery-freshness --strict` passes.

## 4. Node history (`backend/freshness.py`, spec battery-backend "Confirmed battery value after a link comes up", design D3)

- [x] 4.1 Add `backend/freshness.py` with `NodeHistory`, which is pure: no ctypes and no Qt. It provides:
  - `observe(devices, now)`: link-up per `(MAC, parent token)`, cleared when the link is down; per instance ID, the last value and the time of the last observed change, where the first sighting is no change; entries for IDs missing from the scan are dropped
  - `confirmed(device, node, now, settle_s)`
  - `last_change(node)`
  - a lock around all state

  Tests in `tests/backend/test_freshness.py` with a fake monotonic clock and synthetic nodes:
  - link up, down and up again
  - a change is detected, and the first sighting is not a change
  - confirmed by a change before the settle time, and by the settle time without a change
  - a link already up in the first observation counts as coming up then
  - tokens compared only within one MAC
  - pruning of vanished IDs

  Verify that `uv run pytest tests/backend/test_freshness.py` passes and that a subprocess import of `budbattery.backend.freshness` loads no Qt module.
- [x] 4.2 CLAUDE.md planned layout: add `freshness.py` under `backend/`. Verify by `git diff CLAUDE.md` review that only that line changed.

## 5. Ranking, backend and probe (`backend/cfgmgr.py`, `backend/probe.py`, specs battery-backend and bluetooth-device-probe, design D4)

- [x] 5.1 Give `Device` a freshness-aware ranking per D4 (confirmed qualifying nodes; present first; observed change first; later change; lower value; discovery order). Without a history, it keeps today's order. `live_battery`, `battery_conflict` and `battery_confirmed` use it. `last_known_battery` and the name rule stay unchanged. Tests in `tests/backend/test_backend_rule.py` cover every scenario of the modified "Live battery value while connected" and of "Most recently changed value wins a disagreement". Verify that `uv run pytest tests/backend` passes.
- [x] 5.2 Wire it into `CfgmgrBackend`:
  - constructor arguments `settle_s` (default: the gate's value, as a module constant with the owner's date and ADR 0024 in a comment) and `monotonic` (default `time.monotonic`)
  - one `NodeHistory` per backend
  - `observe()` once per scan, before the readings are computed

  In `_log_device`, add `confirmed=` and `link_up_s=` to each candidate line, and warn about a conflict only between confirmed nodes (spec "Candidate logging"). Existing single-scan tests in `test_cfgmgr_backend.py`, `test_backend_contract.py` and `tests/test_logs.py` pass `settle_s=0`; no assertion in them changes. Verify:
  - `uv run pytest` passes
  - `git diff tests/` shows only the added `settle_s=0` arguments in those three files
- [x] 5.3 Replay tests in `tests/backend/test_cfgmgr_backend.py`: the 04b Bluetooth-on timeline (BLE up with a stored 70%, hands-free up 0.15 s later with 90%, the BLE value moving to 90% a few seconds later) and the step 2–4 timelines from `validation.md`, as synthetic node sequences with a fake monotonic clock. Assert:
  - no scan reports the stale value
  - S2 (`None`) lasts at most the settle time
  - the spec scenarios "Reconnect starts over" and "App start while the headset is connected" hold

  Verify that the tests pass.
- [x] 5.4 Probe: keep its single-scan choice. Add a line telling the reader that the app may hold an unconfirmed value back (spec scenario "Unconfirmed value is still shown"). Tests in `tests/backend/test_probe.py`: all existing scenarios unchanged, plus that line. Verify that `uv run pytest tests/backend/test_probe.py` passes.
- [x] 5.5 Update the CLAUDE.md "Backend facts and decisions" battery-rule bullet: values count only once confirmed (a change after link-up, or the settle time); recency before "lower value"; ADR 0024. Verify by `git diff CLAUDE.md` review that the bullet matches the spec and the ADR.

## 6. Follow-up schedule (`poller.py`, spec app-runtime "Poll on a device change", "Bursts of changes collapse", design D5)

- [x] 6.1 Replace `FOLLOW_UP_MS` with `FOLLOW_UPS_MS` (the gate's offsets, with the owner's date and ADR 0024 in a comment) and the constructor argument `follow_ups_ms`. One single-shot timer walks the schedule; `request_poll()` resets it; `stop()` cancels it. Update the callers (`app.py`, tests). Tests in `tests/test_poller.py` with injected short offsets:
  - the schedule runs in order
  - a report during the schedule restarts it from the first offset (spec "A report during the schedule")
  - a follow-up during a running poll is queued, not run alongside
  - `stop()` with a pending step → no further polls
  - `start()` runs the schedule once after the first poll, and a report during it restarts it (spec "Follow-ups after start")
  - existing burst tests adjusted to "one run of the schedule"

  Verify that `uv run pytest tests/test_poller.py tests/test_app.py` passes and `grep -rn FOLLOW_UP_MS src tests` finds nothing.
- [x] 6.2 Update the CLAUDE.md Architecture diagram line "Poller (immediate + follow-up poll)" to name the schedule and ADR 0024. Verify by `git diff CLAUDE.md` review.

## 7. Checks on the owner's machine

- [x] 7.1 **[MANUAL – owner]** Run `uv run python -m budbattery --debug`. Turn Bluetooth off and on 3 times with the tracked headset. Verify:
  - the icon never shows the stale BLE value (70% in 04b)
  - it shows "no level" for at most the settle time plus one follow-up, then the live value
  - the log shows `confirmed=` per candidate and no conflict warning while values are unconfirmed
- [x] 7.2 **[MANUAL – owner]** Put the earbuds in the case for at least 15 minutes, then take them out. Verify that the icon shows "no level" and then a fresh value, never the value from before the case, and that the value appears by the last follow-up poll, not at the 30 s tick (log times).
- [x] 7.3 **[MANUAL – owner]** Disconnect and connect 3 times, then quit and restart the app while the headset is connected. Verify that each connect and the restart show "no level" for at most the settle time, then the value.
- [x] 7.4 Record the results in `validation.md` (synthetic IDs, times from the log). Verify that `uv run pytest tests/test_repo_privacy.py` passes.

  Done 2026-12-13. The owner ran 7.1–7.3 extensively, without `--debug` and without noting times (owner, 2026-12-13): the visible checks passed; the log checks (`confirmed=` lines, no conflict warning, follow-up timing) were not done. The owner marked the checks complete.

## 8. Review and close

- [x] 8.1 Run `/code-review high`. Fix the findings the owner approves, sweeping each defect class and naming the sweep in the commit message. Record them in `validation.md`. Verify that `uv run pytest`, `ruff check`, `ruff format --check` and `openspec validate 06b-battery-freshness --strict` pass.
- [x] 8.2 Update ROADMAP.md: Status with the result and dates; Hazards updated with the spike's evidence for "a device whose BLE link is the connected one" and "two disagreeing nodes on the connected device"; remaining open points (Windows 11, BLE-only devices, slow refreshes). Verify by `git diff ROADMAP.md` review.

## Workflow follow-up

- Commits only when the owner asks; no `Co-Authored-By` line. Push and the PR need the owner's explicit yes each time.
- Archive the change on its branch and push the archive into the open PR before merge (owner's standing practice). The owner merges.
