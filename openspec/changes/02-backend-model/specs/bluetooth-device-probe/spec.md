# Spec Delta

## MODIFIED Requirements

### Requirement: Report battery level per device
For each device the probe SHALL report the value of property `{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2` and which node it was read from, ranked as the application ranks them: among nodes that are connected or share a parent token with a node whose connected flag is true, present nodes first and within that group the lowest value; if none qualifies, a present node, then discovery order (the application uses such a fallback value only for a disconnected device). It SHALL list the values on all other nodes of the device. A missing property SHALL be reported as "none", distinct from a value of `0%`. Percentages SHALL be printed as `84%` (no space).

#### Scenario: Battery present
- **WHEN** a device's hands-free node carries the battery property with value 84
- **THEN** the entry shows `battery: 84%` and names that node

#### Scenario: Nodes of one device disagree
- **WHEN** two nodes of one device carry different battery values, one present and one not present
- **THEN** the entry shows the value of the best-ranked node (connected transport, then present) as `battery:` and lists every other value as `battery also on:` with its presence and node

#### Scenario: Two nodes on the connected transport disagree
- **WHEN** two nodes sharing the parent token of the connected node carry 90% and 80%
- **THEN** the entry shows `battery: 80%` from the 80% node and lists 90% as `battery also on:`

#### Scenario: Battery absent
- **WHEN** no node of a device carries the battery property
- **THEN** the entry shows `battery: none`
