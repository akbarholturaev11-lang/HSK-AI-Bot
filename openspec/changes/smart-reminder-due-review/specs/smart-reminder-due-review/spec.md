## ADDED Requirements

### Requirement: Due-review situation

A Smart study reminder SHALL use the `review` situation when the generic `daily` situation would otherwise apply, at least three distinct words are due on the learner's local day, and the delivering channel can open Practice; `streak`, `comeback` and `long_break` SHALL keep precedence.

#### Scenario: Words are due on an ordinary day

- **WHEN** a learner without a live streak or a break has three or more due words
- **THEN** the reminder names the number of due words and rotates among the review variants

#### Scenario: A streak is at stake

- **WHEN** the learner studied yesterday with a streak of two or more days and also has due words
- **THEN** the streak copy is used and the lesson opens

### Requirement: Practice destination

A reminder with a `review` key SHALL open Practice on Telegram (Mini App `tab=mashq`, no lesson), on the iPhone PWA (allowlisted push URL) and on Android (Practice deep link); every other key and Admin custom text SHALL keep the lesson destination.

#### Scenario: Telegram review reminder

- **WHEN** a review reminder is rendered for Telegram
- **THEN** its button opens the Mini App Practice tab and the open proof is attached as before

#### Scenario: Unknown PWA URL

- **WHEN** a push payload carries any URL other than the two allowlisted course paths
- **THEN** the service worker opens the existing course notice target

### Requirement: Older Android builds

The server SHALL NOT choose `review` copy for an Android claim that does not declare the Practice target, and SHALL render the default text if such a device receives a job whose stored key is `review`.

#### Scenario: Old APK claims a reminder

- **WHEN** an APK without `practice_target` claims a reminder for a learner with due words
- **THEN** it receives non-review copy and keeps opening the lesson
