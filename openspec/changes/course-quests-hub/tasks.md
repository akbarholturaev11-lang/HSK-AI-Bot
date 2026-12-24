# Tasks

ALR-43. This file is the only checklist. A box means verified local or CI evidence. Nothing here is checked on a real phone until the task says so.

## 0. Owner decisions

- [x] 0.1 The mock is approved (owner, 2026-12-22).
- [x] 0.2 The proposals in `design.md` are approved with the mock (pace, week goal, weekly chest, midnight).
- [x] 0.3 The daily plan change (`28e20c066`) leaves this branch and becomes its own draft PR.

## 1. Server

- [x] 1.1 `first` and `all` replace the chest per task and the XP goal chest; both together with one task.
- [x] 1.2 A locked or ad task does not hold `all` back.
- [x] 1.3 Yesterday's waiting chest.
- [x] 1.4 The week with the Panda and the weekly chest.
- [x] 1.5 The month: points, at most two a day, the badge once.
- [x] 1.6 SQLite and PostgreSQL tests: replay, two requests at once, midnight and time zone, plan rebuilt during the day, locked task, reserve full, flag off.
- [x] 1.7 Analytics and monitoring registries.

## 2. Mini App and PWA, together

- [x] 2.1 The card: ready chest, one main button, also after the plan is finished.
- [x] 2.2 The reward screen and the badge screen.
- [x] 2.3 The Quests page: month and week only.
- [x] 2.4 The tile, the 2026 badge under it, the free column.
- [x] 2.5 Texts in UZ, RU and TJ in the canonical catalogs.
- [x] 2.6 Chromium and WebKit on both hosts, 320 and 390 px; the tile covers no node, label or Panda; flag off looks as today.
  Evidence (2026-12-22, PR 481, `266477f5`): `tests/e2e/test_course_quests_web.py` in both engines in CI. With the flag off the Course page and the menu equal PR 473's, element by element, on both hosts at 320, 390 and 1100 px (Chromium). No real iPhone.

## 3. Android

- [x] 3.1 The same card, page, reward and tile.
- [x] 3.2 JVM and Compose tests; Direct and Play build and lint in CI.
- [x] 3.3 Flag off looks as today.
  Evidence (2026-12-22, PR 481, `266477f5`, Android CI run 51088109433): unit tests and lint of both flavours, the emulator lists (Direct 205, Play 161, no failure) with `CourseQuestsScreenTest`, debug and release builds. Not tried with a live server or on a phone: `docs/learning-retention/course-quests/DEVICE_QA_TASK.md`.

## 3b. Sound and movement (owner's request, 2026-12-23)

- [x] 3b.1 One score for web and Android (`hsk-cues.js` = `HskCues.kt`), made in the app; the rhythm of the owner's reference, our own notes.
- [x] 3b.2 The chest knocks, opens after a breath of silence and pours its coins while the number climbs; ice, the month's badge, the bars, the tile's +1 and the chest that lands on its step.
- [x] 3b.3 Reduced motion shows the prize at once; a silent phone stays silent; the button is there from the first frame of the prize.
  Evidence: `tests/e2e/test_course_quests_web.py` (what sounds and when), `QuestMotionTest`, `HskCuesTest`, `docs/learning-retention/course-quests/DEVICE_QA_REPORT.md`.
- [ ] 3b.4 The owner hears it on a real phone, in Telegram and in the iPhone PWA.

## 4. Close-out

- [x] 4.1 `PROJECT_MEMORY.md` topic line.
- [ ] 4.2 Owner's check on a real phone.
  Found on the owner's iPhone (2026-12-23): the strip with the clock stayed cream over the red page. Now it takes the colour that the page or the chest screen has at its top, and so does Telegram's header; `test_what_is_above_the_page_has_the_colour_of_its_top`, `test_quests_take_the_status_bar_from_the_band_and_give_it_back`. The phone showed that this was not enough (2026-12-23, evening): the strip stayed cream, and a swipe back uncovered a red path without its header. The strip follows what is stuck to the top edge, not `theme-color`; Quests has a thin edge there now, nothing behind the course is coloured, and the header stays (`tests/e2e/status_strip.py`, `test_a_swipe_back_shows_the_course_as_it_was`). To be seen on the phone again.
- [ ] 4.3 Merge and the flag, each with the owner's permission.

## 5. Tomorrow's 2× XP (ALR-39; owner, 2026-12-23: finish it with the friend quest)

- [x] 5.1 Server: the first lesson after a day with a lesson gives its XP twice, once a day; the state in the course map and in the lesson's own answer.
  Evidence (2026-12-23): `tests/test_course_quests_service.py`, `tests/test_course_quests_postgres.py` (three lessons at the same moment, one doubled; the real routes of the three surfaces).
- [x] 5.2 Mini App and PWA: the row on the Quests page, «2×» on the lesson step of the card, the lesson result.
  Evidence (2026-12-23): `tests/e2e/test_course_friend_quests_web.py` on both hosts in Chromium.
- [x] 5.3 Android: the same places. Verify: unit and screen tests of both flavours in CI.
  Evidence (2026-12-23): Android CI, https://github.com/akbarholturaev11-lang/HSK-AI-Bot/actions/runs/51302042768, commit 07902c8d0: `CourseQuestsTest`, `CourseQuestsScreenTest`, `LessonStreakCelebrationTest`. No real phone.
- [ ] 5.4 The owner sees it on a real phone, two days in a row.

The friend quest in the weekly place is in `course-friends`, stage 3.
