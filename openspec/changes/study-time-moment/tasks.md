# Tasks

ALR-31. Owner approval of the drawn place and look: 2026-12-22. A checkbox records verified local evidence only.

## 1. Server

- [x] 1.1 `study_time.py`: the time in use and its source, the offer, the save; the shared study-day reader; the lesson's local time in the pending moment.
- [x] 1.2 `study_time` on the Telegram, PWA and Android preferences calls.
- [x] 1.3 `study_time_saved`, and the offer in `moment_shown`. Evidence for 1.1 – 1.3: `tests/test_study_time.py` (3 rule tests; 13 flow tests on SQLite and on PostgreSQL 16 through the real Telegram, PWA and Android authentication).

## 2. Telegram Mini App and iPhone PWA

- [x] 2.1 The button, «Boshqa vaqt» and the sheet on the streak screen.
- [x] 2.2 «Dars vaqti» in Settings.
- [x] 2.3 320×568: the button stays on screen. Evidence for 2.1 – 2.3: `tests/e2e/test_study_time.py` (16 Chromium tests, both hosts, UZ/RU/TJ). WebKit runs in CI only.

## 3. Android

- [x] 3.1 The same button and sheet on the streak screen.
- [x] 3.2 «Dars vaqti» in the study settings. Evidence for 3.1 – 3.2: `StudyTimeTest` (8 JVM tests), all unit tests and lint for the Direct and Play builds. The screen itself (`StreakMomentScreenTest`) is compiled, not run: no emulator here.
- [x] 3.3 A confirmed change refreshes the home widgets (`panda-home-presence`). Evidence: `onlyASavedChangeMovesTheHomeCards`, and the lab server on PostgreSQL: the widget context moved from the 21:00 default to the kept 16:50, the fixed 08:00 and back.

## 4. Records

- [x] 4.1 Preferences contract, project memory, analytics and monitoring registry.

## 5. Acceptance

- [ ] 5.1 Real devices: Telegram, iPhone PWA, Android. Android steps: `docs/smart-reminders/panda-widgets-icons/DEVICE_QA_TASK.md`, section 5.
- [ ] 5.2 Next-day return of learners who were offered a time, read from existing events.
