## ADDED Requirements

### Requirement: The day follows the time on the screen when the zone is wrong

When the switch is open and a phone's clock differs from the server's by more than 45 minutes and stands within 10 minutes of a whole number of hours, the server SHALL count the learner's day in the phone's zone moved by those hours.

#### Scenario: Moscow chosen, Tashkent on the screen

- **WHEN** a phone sends UTC+3 and a clock two hours ahead of the server
- **THEN** the streak's day, the quests and the rating are counted in UTC+5

#### Scenario: Only the clock is wrong

- **WHEN** the clock is wrong by 20 or by 90 minutes
- **THEN** the phone's own zone stands

#### Scenario: The date is lost

- **WHEN** the correction would give a zone outside UTC-12 to UTC+14, or one without whole hours
- **THEN** the phone's own zone stands

### Requirement: Clients follow the server's zone

The course map SHALL name the learner's zone only where it is not the phone's. The Mini App, the PWA and Android SHALL then use it for Smart, the study time, the widgets and the reminder, and SHALL send the phone's own offset and clock unchanged.

#### Scenario: The learner sets the phone right

- **WHEN** the zone in the phone's settings is changed after the server had named another
- **THEN** the phone's own zone is used at once, without waiting for an answer

#### Scenario: A client without the clock

- **WHEN** a request carries no phone clock
- **THEN** its offset is kept as it is and no zone is named

### Requirement: Saved zones of other devices are kept

A client SHALL replace the account's Smart zone only when it is this phone's own zone that proved wrong, or a fixed `Etc/GMT` zone while the phone has a real one.

#### Scenario: Zone saved on another phone

- **WHEN** the account keeps `Asia/Tashkent` and this phone has Moscow chosen
- **THEN** the account's zone is not changed

### Requirement: Zones are compared by their clock

The phone and the widget SHALL accept a reminder or a widget context whose zone has the same time on the clock as the learner's, whatever its name.

#### Scenario: Dushanbe and Tashkent

- **WHEN** the account keeps `Asia/Tashkent` and the phone `Asia/Dushanbe`
- **THEN** the reminder is shown and the widget keeps its personal look

### Requirement: Closed by default

`LEARNER_ZONE_FIX_ENABLED` SHALL be false by default. While it is closed no offset is changed and no zone is named.

#### Scenario: Closed

- **WHEN** a phone with a wrong zone loads the map
- **THEN** everything is as before

### Requirement: Countdowns run by the server's clock

A screen that counts down to a moment the server named SHALL use the server's time once it has been heard, on the web and on Android: the end of a short access, the trial's time left, the daily lesson limit, the quests' week and month. This part has no switch.

#### Scenario: A phone clock two hours ahead

- **WHEN** a trial ends in one hour and the phone's clock is two hours ahead
- **THEN** the profile says that time is left, and the access refreshes itself when it really ends

#### Scenario: The profile comes before the course map

- **WHEN** a short access was read while only the phone's own clock was known, and the map then brings the server's time
- **THEN** what is left is counted again from the server's time, so the access still refreshes itself at its end
