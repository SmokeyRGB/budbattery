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
For a connected device the battery level SHALL come only from a node that carries a battery value and either is a connected node or shares a parent token with one (a qualifying node). Present qualifying nodes SHALL be preferred over not-present ones; within the preferred group, the lowest value SHALL be used. When no node qualifies, the battery level SHALL be `None`.

#### Scenario: Stale value on an unconnected transport is ignored
- **WHEN** a connected device has a hands-free node with 90% that shares its parent token with the connected node, and a present BLE node with 70% on another parent token
- **THEN** the reading's battery is 90

#### Scenario: Two qualifying nodes disagree
- **WHEN** two present battery nodes share the parent token of the connected node and report 80% and 90%
- **THEN** the reading's battery is 80 and a warning is logged naming both values

#### Scenario: Frozen value on a not-present qualifying node
- **WHEN** a connected device has a present qualifying node with 100% and a not-present node on the same parent token with 30%
- **THEN** the reading's battery is 100 and no conflict warning is logged

#### Scenario: Only a not-present node qualifies
- **WHEN** a connected device's only qualifying battery node is not present and reports 60%
- **THEN** the reading's battery is 60

#### Scenario: Connected without a qualifying node
- **WHEN** a device is connected and its only battery value sits on a node with a different parent token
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
Each scan SHALL log, at debug level, every battery candidate of every device: value, node instance ID, connected flag, parent token and presence, plus the value chosen. A disagreement between present qualifying nodes SHALL be logged at warning level. Logging SHALL go through the standard logging mechanism, so the application decides where it ends up.

#### Scenario: Candidates are logged
- **WHEN** debug logging is enabled and a device has three battery-bearing nodes
- **THEN** the log contains one line per node with its value, connected flag, parent token and presence, and one line with the chosen value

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
