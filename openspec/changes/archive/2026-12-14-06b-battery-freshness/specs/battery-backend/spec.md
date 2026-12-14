# Spec Delta

The settle time is 15 seconds (gate, owner, 2026-12-11; ADR 0024). The scenarios below use it.

## MODIFIED Requirements

### Requirement: Live battery value while connected
For a connected device the battery level SHALL come only from a confirmed value on a qualifying node: one that carries a battery value and is a connected node or shares a parent token with one. Present qualifying nodes SHALL be preferred over not-present ones. Within that group the most recently changed value SHALL be used (changes since the node's link came up), then the lowest value. When no qualifying node holds a confirmed value, the battery level SHALL be `None`.

#### Scenario: Stale value on an unconnected transport is ignored
- **WHEN** a device has been connected for 16 seconds, with a hands-free node at 90% that shares its parent token with the connected node, and a present BLE node at 70% on another parent token
- **THEN** the reading's battery is 90

#### Scenario: Two qualifying nodes disagree
- **WHEN** two present battery nodes have shared the parent token of a connected node for 16 seconds, report 80% and 90%, and the backend has not seen either value change
- **THEN** the reading's battery is 80 and a warning is logged naming both values

#### Scenario: Frozen value on a not-present qualifying node
- **WHEN** a device has been connected for 16 seconds, with a present qualifying node at 100% and a not-present node on the same parent token at 30%
- **THEN** the reading's battery is 100 and no conflict warning is logged

#### Scenario: Only a not-present node qualifies
- **WHEN** a device has been connected for 16 seconds and its only qualifying battery node is not present and reports 60%
- **THEN** the reading's battery is 60

#### Scenario: Connected without a qualifying node
- **WHEN** a device is connected and its only battery value sits on a node with a different parent token
- **THEN** the reading is connected and its battery is `None`

#### Scenario: No confirmed value yet
- **WHEN** a device's only qualifying node came up 2 seconds ago with 70% and the value has not changed since
- **THEN** the reading is connected and its battery is `None`

### Requirement: Candidate logging
Each scan SHALL log, at debug level, every battery candidate of every device: value, node instance ID, connected flag, parent token, presence, whether the value is confirmed and how long its link has been up, plus the value chosen. A disagreement between present qualifying nodes with confirmed values SHALL be logged at warning level. Logging SHALL go through the standard logging mechanism, so the application decides where it ends up.

#### Scenario: Candidates are logged
- **WHEN** debug logging is enabled and a device has three battery-bearing nodes
- **THEN** the log contains one line per node with its value, connected flag, parent token, presence and confirmed state, and one line with the chosen value

#### Scenario: No warning while values are unconfirmed
- **WHEN** two present qualifying nodes report 70% and 90% and their link came up 2 seconds ago
- **THEN** no conflict warning is logged for that scan

## ADDED Requirements

### Requirement: Confirmed battery value after a link comes up
A qualifying node's value SHALL count as confirmed when the backend saw it change after the node's link came up, or when that link has been up for at least the settle time recorded in ADR 0024. A link comes up in the first scan in which a node with its parent token and the device's MAC is connected. It goes down in a scan where no such node is connected. A link that is already up in the backend's first scan SHALL count as coming up in that scan.

#### Scenario: Value changes soon after the link comes up
- **WHEN** a headset's BLE link comes up with a stored 70%, and 3 seconds later the node reports 90%
- **THEN** the scan at 3 seconds reports 90 as the battery

#### Scenario: Value unchanged until the settle time
- **WHEN** a headset's hands-free link comes up with 80% and the value does not change
- **THEN** scans in the first 15 seconds report a battery of `None`, and the first scan at or after 15 seconds reports 80

#### Scenario: Reconnect starts over
- **WHEN** a headset has been connected at 80% for an hour, disconnects, and reconnects with the same 80%
- **THEN** scans in the first 15 seconds after the reconnect report a battery of `None`

#### Scenario: App starts while the headset is connected
- **WHEN** the backend's first scan finds a headset that has been connected for an hour at 80%
- **THEN** that scan reports a battery of `None`, and the first scan at or after 15 seconds later reports 80

#### Scenario: Bluetooth turned on, stale BLE value first
- **WHEN** after Bluetooth is turned on, the BLE link comes up with a stored 70%, the hands-free link comes up 0.2 seconds later with 90%, and the BLE value changes to 90% 4 seconds later
- **THEN** no scan reports 70 as the battery; scans before the change report `None`, and the scan after it reports 90

### Requirement: A failed connected read keeps the link state
A scan in which the connected flag of a link's node could not be read (a failed property read, or a node that could not be located), and no node of that link read its flag cleanly, SHALL leave that link's state as it was: an up link keeps its link-up time, and a down link does not come up. A flag read cleanly as not connected on any node of the link SHALL take the link down.
#### Scenario: A failed read does not restart the link
- **WHEN** a headset has been connected at 80% for an hour and one scan cannot read its connected flag
- **THEN** the next scan that reads the flag as connected reports 80, without a new settle time

#### Scenario: A clean read wins over a failed one
- **WHEN** a headset disconnects, its device node reads not connected, and another node on the same link fails to read its connected flag
- **THEN** the link counts as down, and a reconnect starts the settle time over

### Requirement: Links are confirmed again after a long gap
When more than 90 seconds of wall-clock time have passed since the previous successful scan, or the wall clock went backwards, the backend SHALL treat every link as coming up in the current scan. A link may have dropped and come back unseen, for example while the computer slept.

#### Scenario: Resume from sleep
- **WHEN** the headset was connected at 80% with a confirmed value, the computer slept for 2 hours, and the first scan after resume finds the headset connected at 80%
- **THEN** that scan reports a battery of `None`, and the first scan at or after 15 seconds later reports 80

#### Scenario: A normal poll interval keeps the confirmation
- **WHEN** 60 seconds pass between two scans and the headset stays connected
- **THEN** the confirmed value is still reported

### Requirement: Most recently changed value wins a disagreement
When present qualifying nodes with confirmed values disagree, the value of the node whose change the backend saw most recently SHALL be used. A node whose value the backend has seen change since its link came up SHALL be preferred over one it has not; a change seen during an earlier link SHALL not count. Only when the backend has seen none of them change SHALL the lowest value be used.

#### Scenario: Live node beats a frozen one
- **WHEN** two present qualifying nodes have been up for 16 seconds, one changed from 95% to 90% 5 seconds ago and the other has stayed at 70% since its link came up
- **THEN** the reading's battery is 90 and a warning is logged naming both values

#### Scenario: A change during an earlier link does not count
- **WHEN** a BLE node changed from 70% to 90% during an earlier BLE link and has not changed since, and now its link and the hands-free link (80%, never changed) have both been up for 16 seconds
- **THEN** the reading's battery is 80 (the lower value, as neither changed since its link came up; before this rule the old change made 90 win) and a warning is logged naming both values

#### Scenario: Memory lasts for one run
- **WHEN** the app restarts while the two nodes still report 90% and 70%, and neither value changes during the settle time
- **THEN** after the settle time the reading's battery is 70 and a warning is logged naming both values
