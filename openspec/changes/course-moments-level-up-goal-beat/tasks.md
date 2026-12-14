# Tasks

ALR-21. Owner brief 2026-12-15. A checkbox records verified local evidence only.

## 1. Server

- [x] 1.1 `CourseGamificationService.daily_goal_crossed` and `daily_goal_reached` on the award snapshot.
  Evidence (2026-12-15): `tests/test_course_daily_goal_beat.py` (rule, then the real award: the crossing lesson, a later lesson, a duplicate, the next day), SQLite and PostgreSQL (scratch 127.0.0.1:55439): 5 passed.

## 2. Web (Telegram Mini App and PWA)

- [x] 2.1 `course-moments.js`: `levelUp(label)` moment and the goal beat in `capture`, copy in UZ/RU/TJ; `course-v3.html` lesson-end call tries the moment first (same line, fallback kept); module token refreshed; the file stays 11345 lines.
  Evidence: `tests/test_course_level_up_goal_beat_web.py` runs the shipped module in Node (exact strings in three languages, the streak hand-off, once-a-day beat, nothing without real numbers, the host fallback line): 6 passed, 6 subtests.
- [ ] 2.2 Browser e2e `tests/e2e/test_course_level_up_goal_beat.py` (written, not run) in the Telegram host and the PWA (Chromium and WebKit), screenshots under `/mnt/project-files/hsk-ai/emotional-moments/t8/`.

## 3. Android

- [x] 3.1 `CourseGamificationDto.dailyGoalReached`, `DailyGoalBeat`, the beat on the lesson result, `moments_goal.xml` in three languages in res and the localization source.
  Evidence: the Android CI Python checks all pass from `android/`; `i18n_build_all_catalogs.py --check`: 0 stale (97 artifacts, 75 Android files).
- [ ] 3.2 JVM test `DailyGoalBeatTest` (3, written, not run); `assembleDirectDebug`; screenshot of the lesson result with the beat.

## Blocked

- 2.2: Playwright browsers cannot be downloaded in the executor's environment (pending local run).
- 3.2: the Android SDK and Gradle dependencies cannot be downloaded in the executor's environment (pending local run).
- Android level-up moment: out of scope (no level-end flow on Android; see design.md).

## What to run locally

1. `pytest tests/e2e/test_course_level_up_goal_beat.py tests/e2e/test_lesson_streak_celebration.py` (and with `PWA_E2E_ENGINE=webkit`), copying the screenshots from pytest's tmp folders to `/mnt/project-files/hsk-ai/emotional-moments/t8/`.
2. By hand in Telegram and the iPhone PWA: set a small daily goal, complete lessons until it is reached; check the beat shows once with the real numbers and not on the next lesson. Repeat in RU and TJ.
3. By hand: finish the last lesson of HSK 1 with HSK 2 released; check «HSK 2 ochildi!» with the panda, then the streak screen (if the streak grew) or the course, and that HSK 2 loads.
4. `cd android && ./gradlew :app:testDirectDebugUnitTest --tests 'com.pomp.hskai.feature.lesson.DailyGoalBeatTest'` and `./gradlew :app:assembleDirectDebug`.
5. On an emulator, the Android beat as in step 2.
