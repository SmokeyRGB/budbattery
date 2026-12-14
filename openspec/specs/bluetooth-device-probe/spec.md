# bluetooth-device-probe Specification

## Purpose

A diagnostic command that shows what Windows knows about Bluetooth audio devices: battery level and every available connected-state signal, grouped per device. It proves the backend approach and stays useful for debugging devices that misbehave.

## Requirements

### Requirement: Enumerate all known Bluetooth device nodes
The probe SHALL list every Bluetooth device node Windows has recorded, including nodes of devices that are currently disconnected or not present. It SHALL read device data directly from the Windows device configuration API, SHALL NOT start PowerShell or any other child process, and SHALL NOT require administrator rights.

#### Scenario: Previously connected devices are listed
- **WHEN** the probe runs while one headset is connected and two other headsets were connected in the past
- **THEN** all three devices appear in the output

#### Scenario: Runs as a standard user without child processes
- **WHEN** the probe runs from a non-elevated terminal
- **THEN** it completes without an access error and no console window or child process is started

### Requirement: Group nodes by Bluetooth MAC
The probe SHALL derive the Bluetooth MAC address from each node's device instance ID and SHALL print one entry per MAC. Each entry SHALL list the device name and the instance IDs of all nodes that belong to it. Nodes without a recognisable MAC SHALL be reported in a separate "ungrouped" section, not dropped.

#### Scenario: Several nodes of one device
- **WHEN** a hands-free node and a Bluetooth device node share MAC `02:00:00:00:00:01`
- **THEN** the output shows one entry for `02:00:00:00:00:01` listing both nodes

#### Scenario: Node without MAC
- **WHEN** a Bluetooth-enumerated node's instance ID contains no 12-digit hex MAC
- **THEN** that node is listed under "ungrouped" with its instance ID

### Requirement: Report battery level per device
For each device the probe SHALL report the value of property `{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2` and the node it was read from, and SHALL list the values on all other nodes of the device. The node SHALL be chosen by the application's single-scan ranking (qualifying, then present, then the lowest value); confirmation and recency need several scans. A missing property SHALL be reported as "none", distinct from `0%`. Percentages SHALL be printed as `84%` (no space).

#### Scenario: Battery present
- **WHEN** a device's hands-free node carries the battery property with value 84
- **THEN** the entry shows `battery: 84%` and names that node

#### Scenario: Nodes of one device disagree
- **WHEN** two nodes of one device carry different battery values, one present and one not present
- **THEN** the entry shows the value of the best-ranked node (connected transport, then present) as `battery:` and lists every other value as `battery also on:` with its presence and node

#### Scenario: Two nodes on the connected transport disagree
- **WHEN** two nodes sharing the parent token of the connected node carry 90% and 80%
- **THEN** the entry shows `battery: 80%` from the 80% node and lists 90% as `battery also on:`

#### Scenario: Ranking matches the application
- **WHEN** a connected device has a present node on the connected node's parent token with 80%, a not-present node on that token with 30%, and a present node on another token with 70%
- **THEN** the entry shows `battery: 80%` and lists 30% and 70% as `battery also on:`

#### Scenario: No node on a connected transport
- **WHEN** no node of a device qualifies, one present node carries 70% and a not-present node listed first carries 90%
- **THEN** the entry shows `battery: 70%`

#### Scenario: Battery absent
- **WHEN** no node of a device carries the battery property
- **THEN** the entry shows `battery: none`

#### Scenario: Unconfirmed value is still shown
- **WHEN** a device's only qualifying node has just come up with 70%
- **THEN** the probe shows `battery: 70%`, although the application reports no level until the value is confirmed

### Requirement: Report every connected-state signal side by side
For each device the probe SHALL report, separately and without combining them into a verdict: the value of property `{83DA6326-97A6-4088-9453-A1923F573B29} 15` per node, whether each node is currently present, and the WinRT Bluetooth connection status for that MAC. A signal that cannot be read SHALL be shown as unavailable together with the reason.

#### Scenario: All signals readable
- **WHEN** the probe runs with the optional WinRT support installed
- **THEN** each device entry shows the cfgmgr property value, node presence and the WinRT connection status

#### Scenario: WinRT support not installed
- **WHEN** the probe runs without the optional WinRT packages
- **THEN** the WinRT column reads "unavailable" with an install hint, and all other signals are still printed

#### Scenario: Property missing on a node
- **WHEN** a node does not carry the connected property
- **THEN** the entry shows the property as "none" for that node instead of failing

### Requirement: Full property dump
With a dump option the probe SHALL print every property key and decoded value of every listed node, so a property such as a charging flag can be searched for. Values of unknown type SHALL be printed as hex together with their type code.

#### Scenario: Dump includes unknown types
- **WHEN** the probe runs with the dump option and a node carries a property of a type the probe cannot decode
- **THEN** that property is printed with its key, type code and hex bytes

### Requirement: Redacted output
With a redact option the probe SHALL replace every MAC with a synthetic, locally administered MAC and every device name with a placeholder, consistently within one run (the same real MAC always maps to the same placeholder, also inside instance IDs and dumped values). Redacted output SHALL contain no real MAC in any common notation.

#### Scenario: Consistent placeholders
- **WHEN** the probe runs with the redact option and one device has three nodes
- **THEN** all three nodes and the device entry show the same synthetic MAC, and the real MAC appears nowhere in the output

### Requirement: Watch mode
With a watch option of N seconds the probe SHALL re-read all devices every N seconds and print a timestamped line for each device whose battery value or any connected signal changed, until interrupted. Interrupting with Ctrl+C SHALL exit cleanly without a traceback.

#### Scenario: Disconnect while watching
- **WHEN** the probe watches every 10 seconds and the connected headset is put in its case
- **THEN** within one interval a timestamped line shows which signals of that device changed and to what

#### Scenario: Clean exit
- **WHEN** the user presses Ctrl+C during watch mode
- **THEN** the probe exits with code 0 and prints no traceback

### Requirement: Testable without hardware
The probe's parsing, grouping, value decoding and redaction logic SHALL be testable on any machine without Bluetooth hardware and without Qt, using synthetic instance IDs and MACs only.

#### Scenario: Tests without hardware
- **WHEN** the test suite runs on a machine with no Bluetooth adapter
- **THEN** all probe tests pass
