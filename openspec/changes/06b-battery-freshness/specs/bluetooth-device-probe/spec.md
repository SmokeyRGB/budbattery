# Spec Delta

## MODIFIED Requirements

### Requirement: Report battery level per device
For each device the probe SHALL report the value of property `{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2` and the node it was read from, and SHALL list the values on all other nodes of the device. The node SHALL be chosen by the application's battery ranking as it applies to a single scan: qualifying, then present, then the lowest value. Confirmation and "most recently changed" need scans over time and do not apply. A missing property SHALL be reported as "none", distinct from `0%`. Percentages SHALL be printed as `84%` (no space).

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
