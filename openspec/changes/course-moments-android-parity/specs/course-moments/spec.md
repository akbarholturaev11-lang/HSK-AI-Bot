## ADDED Requirements

### Requirement: The Android app shows the same streak moments as the web course

The Android app SHALL show the ignition, the goal step and the daily streak moment from the server's own payload, with the same copy in Uzbek, Russian and Tajik. It SHALL send the moment's acknowledgement and the chosen goal through the Android study preferences call, which SHALL use the same server helper as the Telegram Mini App and the PWA.

#### Scenario: First streak day on Android

- **WHEN** a learner completes a lesson on Android and the server returns `streak = 1` with a pending ignition moment that asks for a goal
- **THEN** the ignition screen shows, with the line «Kuniga bitta dars yetadi!» in Uzbek
- **AND** the app reports `shown` for that moment's key

#### Scenario: Choosing a goal on Android

- **WHEN** the learner picks 14 days on the goal step and presses «Maqsadga!»
- **THEN** the app sends `streak_target_days = 14` with the acknowledgement `goal`
- **AND** the server saves the goal, records `moment_completed` once, and returns `streak_target_days = 14`

#### Scenario: A later streak day on Android

- **WHEN** a lesson extends the streak to 6
- **THEN** the daily layout shows 5 rolling to 6 with the line «Sizdan faxrlanaman!» and the button «Qaytaman!»
- **AND** nothing is reported to the server

#### Scenario: A goal-only call keeps the study setup

- **WHEN** the Android app sends only `streak_target_days`
- **THEN** the learner's study answers are not changed

#### Scenario: Unknown goal

- **WHEN** the Android app sends `streak_target_days = 9`
- **THEN** the server answers 422 and saves nothing
