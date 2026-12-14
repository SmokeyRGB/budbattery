# Spec Delta

## MODIFIED Requirements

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
