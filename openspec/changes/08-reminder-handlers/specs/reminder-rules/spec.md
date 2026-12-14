# Spec Delta

## MODIFIED Requirements

### Requirement: Remind again at N%
After a reminder, a follow-up threshold N SHALL be accepted when N is a whole number from 1 to the reminder's level minus 1 and the tracked device is unchanged. The follow-up SHALL take the reminder's actions and tone and replace any pending follow-up of the device, a level or a timed one. Other requests SHALL be rejected and change nothing.

#### Scenario: Valid request
- **WHEN** the 15% rule fired at 15% and the user asks to be reminded again at 7%
- **THEN** a follow-up at 7% with the rule's actions is pending and saved

#### Scenario: N not below the level
- **WHEN** a reminder fired at 15% and the request is for 15%
- **THEN** it is rejected and no follow-up is pending

#### Scenario: Device switched meanwhile
- **WHEN** a reminder fired for `02:00:00:00:00:01`, the user tracks `02:00:00:00:00:02`, and then asks to be reminded again at 7%
- **THEN** the request is ignored and no follow-up is pending

#### Scenario: Replaces a timed follow-up
- **WHEN** a follow-up after 10 minutes is pending and the user asks to be reminded again at 5%
- **THEN** only the follow-up at 5% is pending

### Requirement: Reminder content
A fired reminder SHALL carry the device's MAC, the threshold that fired, the live level, the actions, the tone, whether it is a follow-up, the floor, and for a timed follow-up its minutes. It SHALL carry no user-visible text; the handlers word it.

#### Scenario: Default rule fires
- **WHEN** the default rule fires at 10%
- **THEN** the reminder holds the tracked MAC, threshold 15, level 10, the tone action, the default tone, not a follow-up, floor 0, and no minutes

#### Scenario: Timed follow-up fires
- **WHEN** a follow-up after 10 minutes from the 15% rule fires at 12%
- **THEN** the reminder holds threshold 15, level 12, the rule's actions and tone, a follow-up, and 10 minutes

## ADDED Requirements

### Requirement: Lower rule floor
Each reminder SHALL carry the highest rule threshold of the device that is below the reminder's level, or 0 when there is none.

#### Scenario: Lower rule exists
- **WHEN** the 99% rule fires at 40% and a 15% rule exists
- **THEN** the reminder's floor is 15

#### Scenario: No lower rule
- **WHEN** the 99% rule fires at 40% and the device has no other rule
- **THEN** the reminder's floor is 0

#### Scenario: Timed follow-up
- **WHEN** a timed follow-up of the 99% rule fires at 40% and a 15% rule exists
- **THEN** the reminder's floor is 15

### Requirement: Remind again after N minutes
After a reminder, a timed follow-up after N minutes SHALL be accepted when N is a whole number from 1 to 60 and the tracked device is unchanged. Its due time SHALL be N minutes after the request. It SHALL take the reminder's actions and tone and the threshold of the rule the reminder came from, and SHALL replace any pending follow-up of the device, a level or a timed one. It SHALL NOT be saved. Other requests SHALL be rejected and change nothing.

#### Scenario: Valid request
- **WHEN** the 15% rule fired at 14% and the user asks to be reminded again after 10 minutes
- **THEN** a timed follow-up due in 10 minutes with the rule's actions is pending, and the saved config does not hold it

#### Scenario: Replaces a level follow-up
- **WHEN** a follow-up at 7% is pending and saved, and the user asks to be reminded again after 5 minutes
- **THEN** only the timed follow-up is pending, and the saved config holds no follow-up

#### Scenario: Out of range
- **WHEN** the request is for 0 or 61 minutes
- **THEN** it is rejected and nothing changes

#### Scenario: Device switched meanwhile
- **WHEN** a reminder fired for `02:00:00:00:00:01`, the user tracks `02:00:00:00:00:02`, and then asks to be reminded again after 5 minutes
- **THEN** the request is ignored and no follow-up is pending

### Requirement: Timed follow-up fires once
A pending timed follow-up SHALL fire at the first poll at or after its due time whose confirmed live level is at or below the threshold of the rule it came from, under the same conditions as rules, and SHALL then be removed. A poll before the due time, or without a confirmed live level, SHALL NOT fire it and SHALL keep it. It SHALL NOT fire in a poll in which another reminder fires. The app SHALL poll when a timed follow-up is due.

#### Scenario: Due and still low
- **WHEN** a follow-up after 10 minutes came from the 15% rule and the first poll after 10 minutes shows a live 12%
- **THEN** a reminder fires with the rule's actions, marked as a follow-up after 10 minutes, and the follow-up is removed

#### Scenario: Not yet due
- **WHEN** a follow-up after 10 minutes is pending and a poll 9 minutes after the request shows a live 12%
- **THEN** nothing fires and the follow-up is still pending

#### Scenario: Due without a live level
- **WHEN** the follow-up is due and that poll has no confirmed live level (S2)
- **THEN** nothing fires, the follow-up is still pending, and it fires at the next poll with a live level at or below the threshold

### Requirement: Timed follow-up dropped
A pending timed follow-up SHALL be removed without firing when a live level rises above the threshold of the rule it came from, when a successful poll shows the tracked device not connected, when another reminder of the device fires, when another device is tracked, and when the app quits.

#### Scenario: Charged
- **WHEN** a follow-up after 10 minutes came from the 15% rule and the live level rises to 20%
- **THEN** the follow-up is removed

#### Scenario: Disconnected
- **WHEN** a follow-up after 10 minutes is pending and the tracked device disconnects
- **THEN** the follow-up is removed

#### Scenario: Later reminder fires
- **WHEN** a follow-up after 10 minutes came from the 15% rule, and 5 minutes later the 10% rule fires
- **THEN** only the 10% reminder fires, and the timed follow-up is removed

#### Scenario: Restart
- **WHEN** a follow-up after 10 minutes is pending and the app restarts
- **THEN** no timed follow-up is pending

## REMOVED Requirements

### Requirement: Default remind-again level
**Reason**: the dialog offers levels as steps below the live level, bounded by the next lower rule (owner, 2026-12-14); a default N is no longer needed.
**Migration**: `Reminder.suggested` is replaced by `Reminder.floor`; see "Lower rule floor".
