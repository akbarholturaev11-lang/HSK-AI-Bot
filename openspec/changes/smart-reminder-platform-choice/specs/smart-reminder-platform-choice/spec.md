## ADDED Requirements

### Requirement: The reminder goes to the app in use

For an account the switch opens, the server SHALL give the day's one Smart study reminder to the first that applies: the platform the learner locked; an Android app in use; an iPhone PWA opened within seven days; a working Telegram; any remaining reachable app.

#### Scenario: Android in use and Telegram

- **WHEN** a learner opened the Android app yesterday and also has a working Telegram
- **THEN** the reminder is given to the phone and nothing is sent to Telegram

#### Scenario: App unopened for eight days

- **WHEN** the Android app reported to the server today but no person opened it for eight days
- **THEN** the reminder is sent to Telegram

#### Scenario: Locked platform

- **WHEN** the learner chose Telegram themself
- **THEN** the reminder is sent to Telegram even when the Android app is in use

### Requirement: An Android app counts as in use only with proof

The server SHALL treat an Android app as in use only when notifications are allowed, the phone reported within 36 hours, a person opened the app or finished a lesson in it within seven days, and its version is at least the configured first version that judges a grant without the phone's clock.

#### Scenario: Background requests only

- **WHEN** a closed app keeps `last_seen_at` fresh with its hourly request
- **THEN** that is not counted as an opening

#### Scenario: Older build

- **WHEN** the installed version is below the configured first version, or none is configured
- **THEN** the reminder stays with Telegram

### Requirement: Telegram is the reserve only when the phone surely showed nothing

The server SHALL pass the day's job to Telegram when the phone did not ask for its grant within 15 minutes, or 5 minutes when less than 30 remain before midnight, or when the phone reported that it could not show the reminder. It SHALL send nothing more after a shown report or a grant without an answer.

#### Scenario: Phone switched off

- **WHEN** 15 minutes pass after the reminder's time without a request from the phone
- **THEN** the reminder is sent to Telegram, and a phone that wakes later is refused

#### Scenario: Grant without an answer

- **WHEN** the phone took the grant and never answered
- **THEN** nothing is sent to Telegram

#### Scenario: Lesson done during the wait

- **WHEN** the learner finishes a lesson before the reserve
- **THEN** nothing is sent

#### Scenario: Two server processes

- **WHEN** two processes reach the same silent job at once
- **THEN** one message is sent

### Requirement: The choice never cancels a planned day

The server SHALL keep the account's reviewed owner when the platform changes and SHALL move only the day's job. A reserve on one day SHALL NOT change the platform of the next day.

#### Scenario: One silent day

- **WHEN** Telegram took one day over and the phone reports again
- **THEN** the next day's reminder is given to the phone

### Requirement: The switch is closed by default

The server SHALL change nothing for an account that is neither listed nor within the configured percent. A larger percent SHALL keep every account of a smaller one.

#### Scenario: Default settings

- **WHEN** no account is listed and the percent is zero
- **THEN** every account with a working Telegram is served there as before
