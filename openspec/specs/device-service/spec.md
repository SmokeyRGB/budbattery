# device-service Specification

## Purpose

Turns the backend's stateless scans into application state that lasts across scans: which device is tracked, which of the states S1–S8 applies to it, what each known device shows, whether a live value is stale, and when a device was last seen connected.

## Requirements

### Requirement: Poll step and snapshot
Each poll SHALL read the backend once and return an immutable snapshot. The snapshot SHALL hold:
- the tracked device's state (S1–S8)
- the tracked device's entry
- one entry per known device
- the tracked device set
- whether Bluetooth is off
- the time of the last successful scan
- the current backend error, if any
- the reminder that fired in this poll, if any (capability `reminder-rules`)

Before the first successful scan the snapshot SHALL hold no state and no devices. A snapshot that did not come from a successful poll (a failed poll, tracking a device) SHALL hold no reminder.

#### Scenario: First poll
- **WHEN** the service polls once and the backend returns a scan with two devices
- **THEN** the snapshot lists two devices and its update time equals the scan's timestamp

#### Scenario: Nothing scanned yet
- **WHEN** the first poll fails with a backend error
- **THEN** the snapshot holds no state, no devices and the error

#### Scenario: Reminder only in its own poll
- **WHEN** a poll fires the 15% rule and the next poll fires nothing
- **THEN** the first snapshot holds the reminder and the second holds none

### Requirement: Tracked device state precedence
The service SHALL assign exactly one state to the tracked device, taking the first that applies in this order:
- S8 Bluetooth is off
- S5 no devices known
- S3 nothing tracked
- S7 tracked device not in the scan
- S6 tracked device not connected
- S2 connected without a battery level
- S4 connected with a stale level
- S1 connected with a live level

#### Scenario: Bluetooth off wins
- **WHEN** a device is tracked and the scan reports Bluetooth off
- **THEN** the state is S8

#### Scenario: No devices known
- **WHEN** nothing is tracked and the scan reports Bluetooth on with no devices
- **THEN** the state is S5

#### Scenario: Nothing tracked
- **WHEN** the tracked set is empty and the scan lists three devices, one connected
- **THEN** the state is S3

#### Scenario: Tracked device not found
- **WHEN** `02:00:00:00:00:01` is tracked and the scan lists only `02:00:00:00:00:02`
- **THEN** the state is S7 and the tracked entry carries the remembered name of `02:00:00:00:00:01`

#### Scenario: Tracked device disconnected
- **WHEN** the tracked device's reading is not connected
- **THEN** the state is S6

#### Scenario: Connected without a level
- **WHEN** the tracked device is connected and its battery is `None`
- **THEN** the state is S2

#### Scenario: Live level
- **WHEN** the tracked device is connected at 84% and the value changed 5 minutes ago
- **THEN** the state is S1 and the tracked entry shows 84%

### Requirement: Device entries
The snapshot SHALL contain one entry per device in the latest successful scan. Each entry SHALL carry:
- MAC and name
- connected flag
- display battery value
- whether that value is live
- whether the device is tracked
- whether the value is stale
- the last-seen time, or none when unknown

A value SHALL be live only while the device is connected.

#### Scenario: Connected and disconnected entries
- **WHEN** a scan holds a connected device at 70% and a disconnected device whose stored value is 60%
- **THEN** the first entry shows 70% as live and the second shows 60% as not live

### Requirement: Last live value is kept across scans
For a disconnected device, the display value SHALL be the last live value the service saw for it. If the service never saw a live value for it, the display value SHALL be the backend's stored value. A later scan SHALL NOT replace a remembered live value with an older stored value.

#### Scenario: Radio off returns an older stored value
- **WHEN** a device was seen connected at 100%, then a scan reports Bluetooth off and the device's stored value as 90%
- **THEN** the device's display value is 100%, not live

#### Scenario: Never seen connected
- **WHEN** a device has been disconnected since the service started and has no persisted record, and its stored value is 60%
- **THEN** its display value is 60% and its last-seen time is unknown

### Requirement: Last-seen time
A device's last-seen time SHALL be the timestamp of the last successful scan in which it was connected with a battery level, so the time and the value shown with it always belong together. A connected scan without a level SHALL NOT advance it. It SHALL be unknown when the service has never seen a live value for the device and holds no matching persisted record.

#### Scenario: Disconnect records the time
- **WHEN** a device is connected at 70% in the scan at 10:00 and not connected in the scan at 10:01
- **THEN** its last-seen time is 10:00

#### Scenario: Connected without a level does not advance it
- **WHEN** a device is connected at 70% at 10:00, connected without a level in every scan until 13:00, and not connected at 13:01
- **THEN** its entry shows 70% with last-seen time 10:00

### Requirement: Persisted last-seen record for tracked devices
The service SHALL persist the tracked device's name, plus its last live value and last-seen time once they are known. It SHALL save:
- when the device becomes tracked, even if no value is known yet
- when its live value changes
- when it goes from connected to not connected, or leaves the scan while connected
- when its name in the scan differs from the persisted name
- when the service shuts down

#### Scenario: Name change is saved
- **WHEN** the tracked device was tracked before it appeared in any scan, so its record holds the MAC as its name, and it then appears disconnected as "Example Buds"
- **THEN** the record is saved with the name "Example Buds"

#### Scenario: Tracked while disconnected keeps its name
- **WHEN** the user tracks the disconnected device "Example Buds", which the service never saw connected, and after a restart the device is missing from the scan
- **THEN** the state is S7 and the tracked entry's name is "Example Buds"

#### Scenario: Device leaves the scan while connected
- **WHEN** the tracked device is connected at 70% in the scan at 10:00 and missing from the scan at 10:01
- **THEN** the record is saved with 70% and last-seen time 10:00

### Requirement: Persisted record after a restart
After a restart, the record's value and time SHALL be used only if the device is not connected and its stored value equals the record's value in the first scan that lists the device. Otherwise the stored value SHALL be shown with no last-seen time, and the record SHALL keep only the name. A connected first scan without a level SHALL NOT use the record's value. A scan with Bluetooth off SHALL neither use nor reject the record; the check waits for a scan with Bluetooth on.

#### Scenario: Cold start with Bluetooth off
- **WHEN** the record holds 80% seen at 09:00 and, after a restart, the first scan reports Bluetooth off with the device's stored value 90%, and a later scan with Bluetooth on reports it disconnected with stored value 80%
- **THEN** the record is not replaced during the Bluetooth-off scan, and after the later scan the entry shows 80% with last-seen time 09:00

#### Scenario: Restart while disconnected
- **WHEN** the record holds 80% seen at 09:00 and, after a restart, the first scan reports the device disconnected with stored value 80%
- **THEN** the entry shows 80% with last-seen time 09:00

#### Scenario: Device used while the app was closed
- **WHEN** the record holds 80% seen at 09:00 and, after a restart, the first scan reports the device disconnected with stored value 40%
- **THEN** the entry shows 40% with an unknown last-seen time, and the next save keeps only the name in the record

#### Scenario: Restart while connected
- **WHEN** the record holds 80% and, after a restart, the first scan reports the device connected at 75%
- **THEN** the entry shows 75% as live and the record is updated to 75%

#### Scenario: Missing after a scan without a level
- **WHEN** the record holds 80% seen at 09:00 and, after a restart, the first scan reports the device connected without a level and the next scan does not list it
- **THEN** the state is S7 and the tracked entry shows 80% with last-seen time 09:00, the same as the record

#### Scenario: Missing after an outdated record was rejected
- **WHEN** the record holds 80% seen at 09:00 and, after a restart, the first scan reports the device disconnected with stored value 40% and the next scan does not list it
- **THEN** the state is S7 and the tracked entry shows 40% with an unknown last-seen time

#### Scenario: Tracking the tracked device again before the first scan
- **WHEN** the record holds 80% seen at 09:00, the user tracks the same device again before the first scan, and the first scan reports it disconnected with stored value 80%
- **THEN** the entry shows 80% with last-seen time 09:00

#### Scenario: Restart connected without a level
- **WHEN** the record holds 80% seen yesterday and, after a restart, the first scan reports the device connected without a level and the next scan reports it disconnected with stored value 40%
- **THEN** the entry shows 40% with an unknown last-seen time, and no record with 80% and a new time is saved

### Requirement: Stale live value
A connected device's value SHALL be stale when it has not changed for more than 60 minutes. The 60 minutes SHALL count from the first scan of the current connection that showed the value. A change of value or a new connection SHALL restart the count. A device missing from a scan counts as not connected, so its return is a new connection. A not-connected device or a `None` value SHALL never be stale.

#### Scenario: Unchanged for 61 minutes
- **WHEN** the tracked device has been connected at 70% in every scan from 10:00 to 11:01
- **THEN** the scan at 11:01 marks it stale and the state is S4

#### Scenario: Value changes
- **WHEN** the value has been 70% since 10:00 and drops to 60% at 10:59
- **THEN** it is not stale at 11:30

#### Scenario: Reconnect restarts the count
- **WHEN** the device was connected at 70% from 09:00, disconnected at 09:50 and reconnected at 70% at 10:30
- **THEN** it is not stale at 11:00

#### Scenario: Device leaves the scan and returns
- **WHEN** the device was connected at 70% from 09:00, missing from the scans from 09:30, and back connected at 70% at 10:30
- **THEN** it is not stale at 10:31

### Requirement: Tracked device set
The tracked set SHALL be loaded from the configuration at startup. Tracking a device SHALL replace the set with that one device and persist it at once, whether or not the device is connected or present in the latest scan. An empty set SHALL mean nothing is tracked. The service SHALL never pick a device on its own and SHALL never untrack a device because it disconnected or is missing.

#### Scenario: Track a disconnected device
- **WHEN** the user tracks `02:00:00:00:00:02`, which is not connected
- **THEN** the tracked set is `{02:00:00:00:00:02}`, it is persisted, and the next snapshot's state is S6

#### Scenario: Selecting another device replaces the first
- **WHEN** `02:00:00:00:00:01` is tracked and the user tracks `02:00:00:00:00:02`
- **THEN** the tracked set is `{02:00:00:00:00:02}`

#### Scenario: No auto-pick
- **WHEN** the tracked set is empty and exactly one device is connected
- **THEN** the tracked set stays empty and the state is S3

#### Scenario: Missing device stays tracked
- **WHEN** the tracked device is absent from 100 consecutive scans
- **THEN** it is still tracked and the state is S7

#### Scenario: Invalid MAC
- **WHEN** a caller asks to track `not-a-mac`
- **THEN** the request is rejected with an error and the tracked set is unchanged

### Requirement: Backend errors
When a poll fails with a backend error, the snapshot SHALL keep the previous devices and state and its last update time, and SHALL carry the error and when the failure streak began. The first failure of a streak SHALL be logged as a warning and the recovery at info level. The failed poll SHALL NOT be logged again at warning level. A successful poll SHALL clear the error.

#### Scenario: Error after a good scan
- **WHEN** a poll succeeds at 10:00 and the next poll at 10:01 fails
- **THEN** the snapshot keeps the 10:00 devices, state and update time, and carries the error

#### Scenario: Three failures in a row
- **WHEN** three consecutive polls fail and the fourth succeeds
- **THEN** exactly one warning and one recovery line are logged, and the fourth snapshot has no error

### Requirement: Runtime constraints
The device service SHALL run without Qt, without Windows and without Bluetooth hardware, so it can be tested on any machine with a fake backend. Polling, tracking and shutdown calls SHALL be safe to make from different threads.

#### Scenario: Tests without Qt
- **WHEN** the service tests run in an environment where PySide6 is not installed
- **THEN** they pass

### Requirement: Poll order
When polls overlap, the scan of a poll that started before the last applied poll SHALL be ignored. Scan timestamps SHALL NOT decide that order, so a clock set back does not stop updates. The same order SHALL apply to failures: an older poll's failure or success SHALL NOT override the result of a newer poll.

#### Scenario: Older poll fails late
- **WHEN** poll B started after poll A, B's scan is applied, and then A fails with a backend error
- **THEN** the snapshot carries no error and no warning is logged

#### Scenario: Overlapping polls
- **WHEN** poll A starts, poll B starts, B's scan is applied, and A's scan finishes afterwards
- **THEN** A's scan is ignored and the snapshot keeps B's data

#### Scenario: Clock set back
- **WHEN** a scan stamped 12:00 has been applied and the next poll's scan is stamped 11:00 because the system clock was set back
- **THEN** the 11:00 scan is applied, the update time is 11:00, and no value is marked stale because of the negative interval
