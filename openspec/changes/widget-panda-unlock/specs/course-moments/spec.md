## ADDED Requirements

### Requirement: Each streak day unlocks one widget look

The server SHALL keep a count of unlocked widget looks between 0 and 19 for each learner, add one on each day the learner's streak continues or starts, and seed a learner who has no count from `longest_streak`. The snapshot and the Android map progress SHALL carry `widget_looks` with `unlocked`, `total`, `newest_day` and `moment_key`.

#### Scenario: A streak day

- **WHEN** a learner with 3 unlocked looks finishes the first lesson of a day that continues the streak
- **THEN** `widget_looks.unlocked` becomes 4, `newest_day` is that day and `moment_key` is `widget-look:<day>`

#### Scenario: A second lesson the same day

- **WHEN** the same learner finishes another lesson that day
- **THEN** the count stays 4

### Requirement: The unlock screen shows once

The Android app SHALL show the widget unlock screen with «Vidjet uchun yangi panda ochdingiz! Ertaga ham qayting.» / «Вы открыли новую панду для виджета! Возвращайтесь и завтра.» / «Барои виҷет пандаи нав кушодед! Фардо ҳам баргардед.», a carousel with unlocked looks in colour and locked looks in grey, and «Davom etish» / «Далее» / «Идома», only when no other moment is waiting. It SHALL report `shown` and `close` for the key, and the server SHALL then return `moment_key` null.

#### Scenario: Closed once

- **WHEN** the learner closes the unlock screen for `widget-look:2026-12-16`
- **THEN** the map's `widget_looks.moment_key` is null and the screen does not show again that day

### Requirement: The widget uses only what was unlocked and what the server says

The widget SHALL choose looks only from the unlocked ones, feature the newest look on its day and the next, and show `new_user`, `comeback` or `streak_broken` only when the server's `widget_special` says so.

#### Scenario: A broken run

- **WHEN** a learner whose last lesson ended a 6-day streak two days ago has no freeze to cover the gap and has not studied today
- **THEN** `widget_special` is `streak_broken` with `streak` 6 and the widget shows «Seriya uzildi. Yangisini boshlaymizmi?»

#### Scenario: A first day

- **WHEN** a new learner finishes the first lesson ever
- **THEN** `widget_special` is `new_user` and, after that lesson, the widget shows «Birinchi kun! Ertaga ham kutaman.»
