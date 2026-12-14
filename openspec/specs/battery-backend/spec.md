# battery-backend Specification

## Purpose

The contract between the backend layer and the rest of the app. Each scan returns one reading per known Bluetooth device, with a connected verdict and a battery value, plus whether Bluetooth is off. A real Windows implementation and a fake implementation for tests both provide it.

## Requirements

### Requirement: One reading per known device
A scan SHALL return exactly one reading per Bluetooth MAC that Windows knows, connected or not. A reading SHALL carry the MAC as upper-case `AA:BB:CC:DD:EE:FF`, a device name, a battery level (`None` or an integer 0 to 100), a connected flag and a timestamp. Nodes without a recognisable MAC SHALL NOT produce a reading.

#### Scenario: Several nodes of one device
- **WHEN** a hands-free node, a device node and a BLE node all carry MAC `02:00:00:00:00:01`
- **THEN** the scan contains one reading for `02:00:00:00:00:01`

#### Scenario: Disconnected devices are included
- **WHEN** one device is connected and two others were connected in the past
- **THEN** the scan contains three readings, two of them with connected false

#### Scenario: Node without MAC
- **WHEN** a hands-free audio endpoint node has no MAC in its instance ID
- **THEN** it adds no reading and does not cause an error

### Requirement: Connected verdict
A reading SHALL be connected if and only if at least one node of its MAC has the connected property `{83DA6326-97A6-4088-9453-A1923F573B29} 15` set to true. Node presence SHALL NOT count as connected. A missing or unreadable connected property SHALL count as not connected for that node.

#### Scenario: Flag on one node
- **WHEN** the device node of a MAC has the connected property true and its other nodes have it false
- **THEN** the reading is connected

#### Scenario: Present but not connected
- **WHEN** every node of a MAC is present and none has the connected property true
- **THEN** the reading is not connected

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

### Requirement: Last-known battery value while disconnected
For a device that is not connected, the battery level SHALL be the last value Windows stored: from a present node if one carries a value, otherwise from the first node in discovery order that carries one. `None` SHALL mean no node carries a value. Consumers SHALL treat this value as not live.

#### Scenario: Stale value is kept
- **WHEN** a disconnected device has one not-present hands-free node with 100%
- **THEN** the reading is not connected and its battery is 100

#### Scenario: Present node preferred
- **WHEN** a disconnected device has a not-present node with 60% listed first and a present node with 70%
- **THEN** the reading's battery is 70

#### Scenario: No value anywhere
- **WHEN** no node of a disconnected device carries a battery value
- **THEN** the reading's battery is `None`

### Requirement: Battery value validation
Only integer battery values from 0 to 100 SHALL count as values. A value of 0 SHALL be reported as 0, not as `None`. Any other type or an out-of-range number SHALL be ignored as if the node carried no value.

#### Scenario: Zero is a value
- **WHEN** the only qualifying node of a connected device reports 0
- **THEN** the reading's battery is 0

#### Scenario: Out-of-range value
- **WHEN** a node reports 150 and another qualifying node reports 40
- **THEN** the reading's battery is 40

### Requirement: Device name
The reading's name SHALL be the name of a device-level node of the MAC (classic or BLE device node, not a service node), chosen in this order: a connected node, then a present one, then classic before BLE, then discovery order. If no device-level node has a name, the name of the node that supplied the battery value SHALL be used, then the first named node. If no node has a name, the name SHALL be the MAC.

#### Scenario: Service node names are not used
- **WHEN** a device's hands-free node supplies the battery value and is named "Example Buds Hands-Free AG", and its device node is named "Example Buds"
- **THEN** the reading's name is "Example Buds"

#### Scenario: Renamed device shows its current name
- **WHEN** a connected device has a connected device node named "Example Buds" and a not-present device node named "Old Buds" under another parent token
- **THEN** the reading's name is "Example Buds"

#### Scenario: Classic name before BLE name
- **WHEN** a disconnected device has a present classic device node named "_ME Example Buds" and a present BLE device node named "Example Buds"
- **THEN** the reading's name is "_ME Example Buds"

#### Scenario: No device-level name
- **WHEN** a device has no device-level node with a name and its battery-supplying hands-free node is named "Example Buds Hands-Free AG"
- **THEN** the reading's name is "Example Buds Hands-Free AG"

#### Scenario: No name at all
- **WHEN** no node of MAC `02:00:00:00:00:05` has a name
- **THEN** the reading's name is `02:00:00:00:00:05`

### Requirement: Bluetooth-off detection
A scan SHALL report Bluetooth as off when at least one Bluetooth node is known and none of them is present. A scan with no Bluetooth nodes at all SHALL report Bluetooth as not off and contain no readings. Detection SHALL NOT depend on any localised text.

#### Scenario: Radio off
- **WHEN** Windows knows 20 Bluetooth nodes and none is present
- **THEN** the scan reports Bluetooth off and still contains a reading per MAC with its last-known battery value and connected false

#### Scenario: No devices known
- **WHEN** Windows knows no Bluetooth nodes
- **THEN** the scan reports Bluetooth not off and contains no readings

### Requirement: Scan timestamp
Every scan SHALL carry the time it was taken as a timezone-aware UTC time, and every reading in it SHALL carry the same time.

#### Scenario: Readings share the scan time
- **WHEN** a scan returns three readings
- **THEN** all three readings have the scan's timestamp, in UTC

### Requirement: Failure handling
A failed read of one node's property SHALL NOT stop the scan; that node counts as not carrying the property. If the list of Bluetooth nodes cannot be obtained at all, the scan SHALL fail with a backend error instead of returning an empty result, so that a failure is never mistaken for "no devices".

#### Scenario: One node unreadable
- **WHEN** reading the battery property of one node fails and the other nodes read fine
- **THEN** the scan succeeds and that node's value is ignored

#### Scenario: Enumeration fails
- **WHEN** the call that lists Bluetooth nodes fails
- **THEN** the scan raises a backend error and returns no readings

### Requirement: Candidate logging
Each scan SHALL log, at debug level, every battery candidate of every device: value, node instance ID, connected flag, parent token, presence, whether the value is confirmed and how long its link has been up, plus the value chosen. A disagreement between present qualifying nodes with confirmed values SHALL be logged at warning level. Logging SHALL go through the standard logging mechanism, so the application decides where it ends up.

#### Scenario: Candidates are logged
- **WHEN** debug logging is enabled and a device has three battery-bearing nodes
- **THEN** the log contains one line per node with its value, connected flag, parent token, presence and confirmed state, and one line with the chosen value

#### Scenario: No warning while values are unconfirmed
- **WHEN** two present qualifying nodes report 70% and 90% and their link came up 2 seconds ago
- **THEN** no conflict warning is logged for that scan

### Requirement: Fake backend
A fake backend SHALL provide the same contract without hardware or Windows. It SHALL return scripted scans in order and repeat the last one once the script is exhausted, so tests and UI work can simulate connect, disconnect, battery drops and Bluetooth off.

#### Scenario: Scripted sequence
- **WHEN** the fake is given a scan with 80% connected followed by a scan with Bluetooth off
- **THEN** the first read returns the 80% connected scan, the second returns the Bluetooth-off scan, and a third read returns the Bluetooth-off scan again

#### Scenario: Same contract as the real backend
- **WHEN** the shared contract tests run against the fake backend and against the real backend fed with synthetic nodes
- **THEN** both pass

### Requirement: Runtime constraints
The real backend SHALL read device data directly from the Windows device configuration API. It SHALL NOT start a child process, require administrator rights, need Qt or add a runtime dependency. Its rule logic SHALL be testable on any operating system without Bluetooth hardware, using synthetic MACs and names only.

#### Scenario: Tests without hardware
- **WHEN** the test suite runs on a machine without a Bluetooth adapter
- **THEN** all backend tests pass

#### Scenario: No child process
- **WHEN** the real backend performs a scan
- **THEN** no console window or child process is started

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
