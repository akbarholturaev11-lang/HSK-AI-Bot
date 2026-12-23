## MODIFIED Requirements

### Requirement: Each streak day unlocks one widget look

The server SHALL keep each learner's open scenes of the 20 with the day each was opened. Scenes 4 to 20 SHALL open in this order, one on each day the learner's streak continues or starts. Scene 1 SHALL open with a lesson from 6 to 12 o'clock, scene 2 with a lesson from 18 to 24 and scene 3 with the lesson that returns after a day a freeze covered, only when the streak is at least four days, the day is no streak milestone and the scene is not open yet; when several fit, one is chosen at random. A learner with `n` looks from before SHALL have the first `min(n, 17)` daily scenes open, and a learner without a count is seeded from `longest_streak`. The snapshot and the Android map progress SHALL carry `widget_looks` with `unlocked`, `total`, `open`, `newest`, `newest_day` and `moment_key`.

#### Scenario: A streak day

- **WHEN** a learner with 3 daily scenes finishes the first lesson of a day that continues the streak at 14:00
- **THEN** scene 7 is open with that day, and `moment_key` is `widget-look:<day>:7`

#### Scenario: A second lesson the same day

- **WHEN** the same learner finishes another lesson at 15:00
- **THEN** nothing more opens

#### Scenario: A morning lesson

- **WHEN** a learner whose streak becomes 5 finishes the day's first lesson at 7:00 for the first time
- **THEN** scene 1 opens, and the daily scene opens on the next streak day

#### Scenario: A milestone day

- **WHEN** the same lesson makes the streak 7
- **THEN** the daily scene opens and scene 1 waits

#### Scenario: Looks from before the collection

- **WHEN** a learner had 19 looks
- **THEN** all 17 daily scenes are open without a date, and no screen announces them

### Requirement: The unlock screen shows once

The Android app SHALL show the new scene's screen once on its day: the reason, «Vidjetga yangi Panda ochildi» / «Для виджета открыта новая Панда» / «Барои виҷет пандаи нав кушода шуд», the widget's picture with the streak, and a row of all scenes with the open ones in colour. Where the reminder asks are open it SHALL be the last word of a lesson, unless the day's widget offer was; otherwise, and for a day whose lesson end did not show it, it SHALL come on the course home when no other moment is waiting. It SHALL report `shown` and `close` for the key, and the server SHALL then return `moment_key` null. On a phone without a widget, for a learner who may be offered one, its main button SHALL be «Vidjet qo‘shish».

#### Scenario: Closed once

- **WHEN** the learner closes the screen for `widget-look:2026-12-16:7`
- **THEN** `moment_key` is null and the screen does not show again that day

#### Scenario: The day's offer came first

- **WHEN** a learner without a widget is shown the day-two offer at a lesson's end
- **THEN** no screen for that day's scene follows, at the lesson's end or on the course home

### Requirement: The widget uses only what was unlocked and what the server says

Once today's streak day is kept, the square widget SHALL draw one of the open scenes: on the day a scene was opened that scene, on other days the open scenes in turn, the same one all day. Before that, and without an open scene, it SHALL draw its state's own pictures, which are open to everybody. It SHALL show `new_user`, `comeback` or `streak_broken` only when the server's `widget_special` says so.

#### Scenario: One lesson, goal not met

- **WHEN** a learner finishes one lesson that opens scene 7 and the daily goal is not met
- **THEN** the widget draws scene 7 with the streak until the end of the day

#### Scenario: A broken run

- **WHEN** a learner whose last lesson ended a 6-day streak two days ago has no freeze to cover the gap and has not studied today
- **THEN** `widget_special` is `streak_broken` with `streak` 6 and the widget shows «Seriya uzildi. Yangisini boshlaymizmi?»

## ADDED Requirements

### Requirement: The collection has a page

The widget's row in Android's Settings SHALL open a page with the count of open scenes and all 20 of them: the open ones in colour, the locked ones grey with their condition. An open one SHALL open large with its reason and its day, where the day is known. Without a widget the page SHALL offer to add one.

#### Scenario: A locked scene

- **WHEN** the learner taps a grey scene
- **THEN** nothing opens, and its condition stands under it

#### Scenario: An older server

- **WHEN** the map brings no collection of 20
- **THEN** the row opens the widget screen as before
