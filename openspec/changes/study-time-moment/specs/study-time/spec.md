## ADDED Requirements

### Requirement: The first-day streak screen offers tomorrow's study time

When a once-only `ignite` moment is pending and the learner's study time is not known, the server SHALL send an offer with the moment, and every client SHALL name that time on the screen's existing button. The offered time SHALL be the learner's local time of the lesson that lit the streak, rounded down to ten minutes. The offer SHALL NOT add a screen or a required step.

#### Scenario: First lesson in the evening

- **WHEN** a learner with no fixed, learned or saved time finishes the first lesson at 19:43 local time
- **THEN** the lit streak screen's button says «Ertaga 19:40 da!» / «Завтра в 19:40!» / «Фардо соати 19:40!»
- **AND** a small «Boshqa vaqt» / «Другое время» / «Вақти дигар» stands above it

#### Scenario: The time is already known

- **WHEN** the learner has a fixed time, a learned habit or a saved reminder time
- **THEN** no offer is sent and the button stays «Ertagacha!»

#### Scenario: Reminders were turned off

- **WHEN** the learner turned study reminders off
- **THEN** no offer is sent

#### Scenario: Lesson after midnight

- **WHEN** the lesson ends between 00:00 and 04:00 local time
- **THEN** the button stays «Ertagacha!» and saves nothing, and «Boshqa vaqt» is still offered

#### Scenario: Small phone

- **WHEN** the lit screen is shown on a 320×568 screen in any of the three languages
- **THEN** the button and «Boshqa vaqt» are fully visible without scrolling

### Requirement: The offered time is kept softly

Pressing the button SHALL save the offered time as the account's saved time, below a fixed time and a learned habit. It SHALL NOT overwrite a fixed or an already saved time, and SHALL NOT change any reminder consent, channel, quiet hours or pause.

#### Scenario: Accepted time is used tomorrow

- **WHEN** the learner presses «Ertaga 19:40 da!»
- **THEN** the account's saved time is 19:40 in the phone's time zone and the next study reminder uses it

#### Scenario: The habit wins later

- **WHEN** the learner then studies on two days around 07:30
- **THEN** the study time becomes the learned one without any action

#### Scenario: Late request

- **WHEN** the request arrives after the learner has fixed 08:00 in Settings
- **THEN** 08:00 stays

### Requirement: A picked time is fixed until the learner changes it

A time chosen in the sheet or in Settings SHALL be saved as a fixed time with the phone's time zone, and SHALL win over the habit. «Panda o'zi topsin» SHALL return the account to automatic.

#### Scenario: Picking another time

- **WHEN** the learner opens «Boshqa vaqt», chooses «Ertalab 08:00» and presses «Shu vaqtda!»
- **THEN** 08:00 is fixed and the screen's button says «Ertaga 08:00 da!»

#### Scenario: Back to automatic

- **WHEN** the learner chooses «Panda o'zi topsin»
- **THEN** the fixed time is removed and the habit, the saved time or 21:00 is used again

#### Scenario: Saving fails

- **WHEN** the server cannot save the choice
- **THEN** the sheet stays open and says «Saqlanmadi, qayta bosing»; no time is shown as saved

### Requirement: The study time can be changed in Settings

The study settings SHALL have a «Dars vaqti» row that shows the time in use, or that Panda chooses it, and opens the same choices, on the Telegram Mini App, the iPhone PWA and Android.

#### Scenario: Time in use

- **WHEN** a learner whose time was learned as 07:30 opens «O'qish»
- **THEN** the row shows 07:30

#### Scenario: No time yet

- **WHEN** nothing is known about the learner's time
- **THEN** the row says that Panda chooses it

### Requirement: The Android home widgets follow a changed study time

After the server confirms a kept, picked or automatic study time, the Android app SHALL refresh the home widgets and a following launcher icon once, without waiting for the hourly refresh. It SHALL NOT ask for that refresh when nothing on the home screen follows the learner, when the time was only read, or when the change was not confirmed.

#### Scenario: Time changed in Settings

- **WHEN** a learner with a placed widget picks a study time that has already passed today
- **THEN** the card leaves the calm look for the waiting one as soon as the refresh returns

#### Scenario: Change refused or offline

- **WHEN** the server does not confirm the change
- **THEN** the widgets keep their state and no refresh is asked for

### Requirement: Only the verified owner can read or change a study time

The `study_time` field SHALL be accepted only on the existing authenticated preferences calls, for the caller's own account. A Telegram change SHALL require signed data at most 24 hours old. An unknown zone, a malformed time or an unknown mode SHALL be refused and change nothing.

#### Scenario: Stale Telegram proof

- **WHEN** a Telegram request with signed data older than 24 hours sends a new study time
- **THEN** it is refused with 401 and nothing changes
