# Spec Delta

## ADDED Requirements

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
