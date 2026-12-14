# Tasks

ALR-05 and ALR-10. Owner brief 2026-12-15. A checkbox records verified local evidence only.

## 1. Server

- [x] 1.1 Migration `0171_course_streak_freeze`: `streak_freezes` (0..2, CHECK on PostgreSQL) and `streak_freeze_state`.
  Evidence (2026-12-15): on the scratch PostgreSQL (127.0.0.1:55439, host, port and database asserted from `app.config.settings` first) `alembic upgrade head`, `downgrade -1`, `upgrade head` all pass.
- [x] 1.2 `course_streak_freeze`: reserve, coverage of a missed gap at award time, earning at 7 streak days, the `freeze_used` moment, the freeze chest, the Pro repair (48 hours, once a month) on the preferences call with 409 `streak_repair_unavailable`; snapshot fields `streak_freezes` and `streak_repair` on the Mini App, PWA, Android and desktop progress.
  Evidence (2026-12-15):
  - `tests/test_course_streak_freeze.py`: SQLite 20 passed, 7 skipped; PostgreSQL 27 passed.
  - The broader SQLite set (moments, daily, milestones, preferences, Android goal sync, year review, gamification, chest, i18n adoption, 15 files): 246 passed, 19 skipped after the one fixed assertion.
  - Monitoring: the three preferences routes and `android_course_service.py` carry an updated exact-source exemption; `check_analytics_coverage.py --mode pull_request`: valid. `test_analytics_coverage_contract`, `test_monitoring_coverage_contract`, `test_i18n_miniapp_inline_adoption`: 59 passed, 1 skipped.

## 2. Telegram Mini App + iPhone PWA

- [x] 2.1 `course-moments.js`: the freeze-used moment with ice days in the week row, the «+1 muzlatish» badge, the freeze chest reward, the Pro repair offer and its success screen; host chest bar on `next_xp`; module token and reviewed baseline refreshed; `course-v3.html` line count unchanged (11345).
  Evidence (2026-12-15): `node --check` passes; `tests/test_course_streak_freeze_web.py` (exact copy in three languages, moment validation, ice days, repair offer validation, Android copy matches) and `tests/test_course_moments_milestones_web.py`: 10 passed. `i18n_build_all_catalogs.py --check`: 0 stale.
- [ ] 2.2 Browser checks in the Telegram host and the PWA (Chromium and WebKit), UZ/RU/TJ; screenshots.

## 3. Android

- [x] 3.1 DTO fields, `StreakMoment` kind `FREEZE_USED` with ice days and the earned badge, the freeze chest reward, `StreakRepairDialog` with `repairStreak()`, strings in three languages.
  Evidence: the Android CI Python checks all pass from `android/` (strings: 2579 in uz/ru/tg), plus `sync_profile_avatar_drawables.mjs --check`.
- [ ] 3.2 JVM tests in `StreakMomentPlanTest` (7 new, written, not run); `assembleDirectDebug`; emulator screenshots.

## Follow-up fixes

- [x] `MainActivity` read `streakFreezes` and `streakRepair` from the domain `CourseProgress`, which did not have them, so the app would not compile. The domain model and `CourseMapper` now carry both (bd215b01). The repository's static checks do not catch a missing member, so this is also on the local run list.
- [x] The moment copy is synced into the Android localization source (0 stale), and the T1–T4 fixes are merged here.
  Evidence (2026-12-15): the i18n, HSK 3.0 map, asset, coverage contract and streak freeze tests: 100 passed, 8 skipped; analytics check valid. The full unit suite on this branch was stopped by the executor's time limit at 69%; the full suite for T1–T6 together runs on the T6 branch.

## Blocked

- 2.2: Playwright browsers cannot be downloaded in the executor's environment (pending local run).
- 3.2: the Android SDK and Gradle dependencies cannot be downloaded in the executor's environment (pending local run).

## What to run locally

```
export DATABASE_URL=postgresql+asyncpg://postgres@127.0.0.1:55439/<scratch db>
alembic upgrade head && alembic downgrade -1 && alembic upgrade head
python -m pytest tests/test_course_streak_freeze.py tests/test_course_streak_freeze_web.py tests/test_course_moments.py tests/test_miniapp_preferences_api.py -q
```

Browser check, Telegram host and PWA (Chromium and WebKit):
- A learner with a 6-day streak finishes a lesson on day 7: check «+1 muzlatish».
- Skip one day, finish a lesson: check «Muzlatish seriyangizni saqlab qoldi!» with the frozen day drawn with ice in the week row.
- Open a chest while the reserve is below 2: check «+1 muzlatish» in the chest overlay.
- A Pro learner whose streak broke yesterday opens the course home: check the repair offer, tap «Tiklash», check «Seriya qaytdi! Davom etamiz.» and the restored streak. A Free learner sees no offer.
- Repeat in RU and TJ.

From `android/`:

```
./gradlew :app:testDirectDebugUnitTest :app:testPlayDebugUnitTest --tests 'com.pomp.hskai.feature.moments.*'
./gradlew :app:lintDirectDebug :app:lintPlayDebug :app:assembleDirectDebug
```

Screenshots: the freeze-used moment, the earned badge, the freeze chest and the repair offer and success, in Uzbek (Telegram host, PWA and Android) plus Russian and Tajik. Save them under `/mnt/project-files/hsk-ai/emotional-moments/t5/`.

## 4. Acceptance

- [ ] 4.1 Required CI; owner review of the copy and the repair rules in design.md.
