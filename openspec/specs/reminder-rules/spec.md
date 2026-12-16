# reminder-rules Specification

## Purpose

Decides when the tracked device's battery level calls for a reminder: the rules (level plus actions), the default rule, firing and re-arming, the one-time "Remind again at N%" follow-up, and what each reminder carries for the handlers that act on it.

## Requirements

### Requirement: Rule content
A rule SHALL hold a threshold level, a whole number from 1 to 99, and a non-empty set of actions drawn from tone, dialog and toast. A rule with a tone action SHALL name a tone or use the app's default tone. A device's rules SHALL have distinct levels. A rule with a level outside 1 to 99, no actions, or an unknown action SHALL be rejected.

#### Scenario: Valid rule
- **WHEN** a rule is made with level 40 and the actions tone and toast
- **THEN** it is accepted

#### Scenario: No actions
- **WHEN** a rule is made with level 40 and no actions
- **THEN** it is rejected with an error

#### Scenario: Level out of range
- **WHEN** a rule is made with level 0 or level 100
- **THEN** it is rejected with an error

### Requirement: Default rule
A tracked device that has no stored rules entry SHALL get one rule: level 15, the tone action, the default tone. A device whose stored rule list is empty SHALL keep no rules.

#### Scenario: First device tracked
- **WHEN** the user tracks `02:00:00:00:00:01` and the configuration holds no rules for it
- **THEN** its rules are one tone rule at 15% with the default tone, and they are saved

#### Scenario: Config from before reminders
- **WHEN** the app starts with `02:00:00:00:00:01` tracked and a configuration without a `reminders` key
- **THEN** the device has the default 15% tone rule

#### Scenario: All rules deleted
- **WHEN** the stored rule list for the tracked device is empty
- **THEN** after a restart it still has no rules and no reminder fires

### Requirement: Only confirmed live values count
Rules SHALL be evaluated only for the tracked device, and only on a successful poll whose tracked state is S1 (connected, confirmed, live, not stale). In any other state no rule SHALL fire or re-arm. A failed poll SHALL change nothing.

#### Scenario: Stale value
- **WHEN** the tracked device shows 10% in state S4 and its 15% rule is armed
- **THEN** no reminder fires

#### Scenario: Disconnected value
- **WHEN** the tracked device is not connected and its last value is 10%
- **THEN** no reminder fires

#### Scenario: Level not confirmed yet
- **WHEN** the tracked device just connected and is in state S2
- **THEN** no reminder fires

#### Scenario: Untracked device low
- **WHEN** an untracked connected device shows 5% live
- **THEN** no reminder fires

### Requirement: A rule fires once
An armed rule SHALL fire when a live level is at or below its threshold, and SHALL then count as fired. A fired rule SHALL NOT fire again until it re-arms. This SHALL hold for the first live level after an app start, a reconnect or tracking, too.

#### Scenario: Downward crossing
- **WHEN** the 15% rule is armed and the live level goes from 20% to 15%
- **THEN** the 15% rule fires once

#### Scenario: No repeat while low
- **WHEN** the 15% rule fired at 15% and the next polls show 15%, 14% and 10%
- **THEN** no further reminder fires

#### Scenario: Already low at first reading
- **WHEN** the 15% rule is armed and the first live level after start is 12%
- **THEN** the 15% rule fires once

### Requirement: Re-arm on rise
A fired rule SHALL re-arm when a live level is above its threshold. No rule SHALL fire on a rising level.

#### Scenario: Charged and drained again
- **WHEN** the 15% rule fired, a later live level is 80%, and later one is 15%
- **THEN** the 15% rule fires again at 15%

#### Scenario: Rise to the threshold only
- **WHEN** the 15% rule fired at 10% and the live level rises to 15%
- **THEN** the rule stays fired and nothing fires

### Requirement: Lowest threshold wins
When one evaluation reaches several armed rules, only the rule with the lowest threshold SHALL fire. The others SHALL count as fired without a reminder. At most one reminder SHALL fire per poll.

#### Scenario: Big drop
- **WHEN** rules at 40% and 15% are armed and the live level goes from 45% to 10%
- **THEN** only the 15% rule's reminder fires, and both rules count as fired

#### Scenario: One rule crossed
- **WHEN** rules at 40% and 15% are armed and the live level goes from 45% to 38%
- **THEN** the 40% rule fires and the 15% rule stays armed

### Requirement: Fired flags survive a restart
Which rules have fired SHALL be persisted, so a restart does not repeat a reminder for a level that has not risen above the threshold since.

#### Scenario: Restart while low
- **WHEN** the 15% rule fired at 12%, the app restarts, and the first live level is 12%
- **THEN** no reminder fires

#### Scenario: Restart after charging
- **WHEN** the 15% rule fired, the app restarts, and the first live level is 90%
- **THEN** the rule re-arms

### Requirement: Rules belong to a device
Rules, fired flags and the follow-up SHALL be kept per MAC. Tracking another device SHALL keep the previous device's rules. Tracking a different device SHALL clear its fired flags and follow-up, so its first live level is judged afresh.

#### Scenario: Switch back
- **WHEN** `02:00:00:00:00:01` has a rule at 30%, the user tracks `02:00:00:00:00:02` and then `02:00:00:00:00:01` again
- **THEN** `02:00:00:00:00:01` still has the rule at 30%

#### Scenario: Fresh judgment after tracking
- **WHEN** `02:00:00:00:00:02`'s 15% rule was marked fired, the user tracks it, and its first live level is 10%
- **THEN** the 15% rule fires

#### Scenario: Re-tracking the same device
- **WHEN** `02:00:00:00:00:01` is tracked, its 15% rule has fired, and the user tracks `02:00:00:00:00:01` again
- **THEN** the rule stays fired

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

### Requirement: Follow-up fires once
A pending follow-up SHALL fire when a live level is at or below its threshold, under the same conditions as rules, and SHALL then be removed. If a rule fires in the same poll, the lower threshold SHALL win, a rule winning a tie, and the follow-up SHALL be removed.

#### Scenario: Follow-up reached
- **WHEN** a follow-up at 7% is pending and the live level drops to 7%
- **THEN** a reminder fires with the follow-up's actions, marked as a follow-up, and the follow-up is removed

#### Scenario: Rule below the follow-up
- **WHEN** a follow-up at 7% and an armed rule at 5% are pending and the live level drops from 10% to 4%
- **THEN** only the 5% rule fires and the follow-up is removed

### Requirement: Follow-up removed on charge or disconnect
A pending follow-up SHALL be removed without firing when a live level rises above the threshold of the rule it came from, or when a successful poll shows the tracked device not connected. It SHALL survive an app restart otherwise.

#### Scenario: Charged
- **WHEN** a follow-up at 7% came from the 15% rule and the live level rises to 20%
- **THEN** the follow-up is removed

#### Scenario: Disconnected
- **WHEN** a follow-up at 7% is pending and the tracked device disconnects
- **THEN** the follow-up is removed

#### Scenario: Restart while connected
- **WHEN** a follow-up at 7% is pending and the app restarts while the device stays connected at 12%
- **THEN** the follow-up is still pending

### Requirement: Reminder content
A fired reminder SHALL carry the device's MAC, the threshold that fired, the live level, the actions, the tone, whether it is a follow-up, the floor, and for a timed follow-up its minutes. It SHALL carry no user-visible text; the handlers word it.

#### Scenario: Default rule fires
- **WHEN** the default rule fires at 10%
- **THEN** the reminder holds the tracked MAC, threshold 15, level 10, the tone action, the default tone, not a follow-up, floor 0, and no minutes

#### Scenario: Timed follow-up fires
- **WHEN** a follow-up after 10 minutes from the 15% rule fires at 12%
- **THEN** the reminder holds threshold 15, level 12, the rule's actions and tone, a follow-up, and 10 minutes

### Requirement: Reminder logic runs without Qt
The reminder logic SHALL run without Qt, without Windows and without Bluetooth hardware, and SHALL be deterministic for given inputs.

#### Scenario: No Qt import
- **WHEN** the reminder logic is imported and exercised with plain values
- **THEN** no Qt or PySide6 module is loaded and no device is accessed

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

### Requirement: Replace the tracked device's rules
The tracked device's rule list SHALL be replaceable as a whole, and the new list SHALL be saved at once. A request for a device that is not tracked SHALL be refused and change nothing. A list that breaks the rule content rules (levels 1 to 99, distinct levels, at least one action each) SHALL be rejected and change nothing. An empty list SHALL be accepted.

#### Scenario: Add a rule
- **WHEN** `02:00:00:00:00:01` is tracked with a 15% rule and its rules are replaced by rules at 40% and 15%
- **THEN** both rules are in effect and saved

#### Scenario: Device not tracked
- **WHEN** `02:00:00:00:00:02` is tracked and a replacement for `02:00:00:00:00:01` is requested
- **THEN** it is refused and no rules change

#### Scenario: Duplicate levels
- **WHEN** a replacement holds two rules at 15%
- **THEN** it is rejected and no rules change

### Requirement: Fired flags after a replacement
After a replacement, a rule whose level was in the old list SHALL keep its fired flag, even when its actions or tone changed. A rule with a new level SHALL start armed, so it can fire at the next poll when the live level is already at or below it.

#### Scenario: Tone changed on a fired rule
- **WHEN** the 15% rule has fired, the live level is 12%, and the rule's tone is changed
- **THEN** no reminder fires at the next poll

#### Scenario: Level changed
- **WHEN** the 15% rule has fired, the live level is 12%, and the rule is changed to 20%
- **THEN** the 20% rule fires at the next poll

#### Scenario: New rule above the level
- **WHEN** the live level is 35% and a 40% rule is added
- **THEN** the 40% rule fires at the next poll

### Requirement: Follow-ups after a replacement
After a replacement, a pending follow-up, level or timed, SHALL be removed without firing when the new list has no rule at the threshold of the rule it came from. Otherwise it SHALL stay pending unchanged.

#### Scenario: Originating rule deleted
- **WHEN** a follow-up at 7% from the 15% rule is pending and the 15% rule is deleted
- **THEN** the follow-up is removed and does not fire at 7%

#### Scenario: Other rule edited
- **WHEN** a timed follow-up from the 15% rule is pending and a 40% rule is added
- **THEN** the timed follow-up stays pending

### Requirement: Published state carries the rules
Every published state SHALL include the tracked device's current rules, so a view shows the saved rules. With nothing tracked it SHALL include no rules.

#### Scenario: After a replacement
- **WHEN** the tracked device's rules are replaced by a 30% rule
- **THEN** the state published for that replacement holds the 30% rule

#### Scenario: Nothing tracked
- **WHEN** nothing is tracked
- **THEN** the published state holds no rules

### Requirement: Remind again needs its rule
A "Remind again" request, at a level or after minutes, SHALL be refused and change nothing when the tracked device no longer has a rule at the threshold of the rule the reminder came from.

#### Scenario: Rule deleted while the dialog is open
- **WHEN** the 15% rule fired, the user deletes the 15% rule, and then asks to be reminded again at 10%
- **THEN** the request is refused and no follow-up is pending

#### Scenario: Timed request after the rule moved
- **WHEN** the 15% rule fired, the user changes it to 20%, and then asks to be reminded again after 5 minutes
- **THEN** the request is refused and no timed follow-up is pending
