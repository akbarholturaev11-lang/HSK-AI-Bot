# Tasks

ALR-31 – ALR-41. Owner brief 2026-12-21/22. This file is the only checklist. The context and decisions live in `docs/learning-retention/ADAPTIVE_LEARNING_RETENTION_CONTEXT.md`. The research evidence is in `docs/learning-retention/duolingo-research/` (in the repository); start with `IMPLEMENTATION_REQUIREMENTS.md`.

## Ground rules for every stage

- One stage per PR, from the latest `main`.
- Every PR ships the Telegram Mini App, the iPhone PWA and Android together (Direct and Play). Play keeps only Play-allowed code.
- Every visible change is drawn first in Penpot (file "HSK AI") and approved by the owner before code.
- UZ / RU / TJ copy is short (ALR-23), new (never Duolingo's), and lives in the canonical catalogs.
- The Panda (#434 model) is the only character (ALR-28). Poses follow the research `CHARACTER_EMOTIONS.md`.
- Widgets and app icons are the widget agent's work. Do not edit their branch, plan or code.
- A checkbox means verified local evidence only. It does not mean merged, deployed or device-accepted.

## 0. Owner decisions (before the stage that needs them)

Working defaults for every decision below are in `docs/learning-retention/duolingo-research/ROADMAP.md` §2. Work proceeds on the defaults; a box is ticked only when the owner confirms, and each PR states which decision it used.


- [ ] 0.1 D1 earnback: minimum streak 3, lessons 3, window 3 local days; restore = lost streak + days studied since the break. Needed before Stage 3.
- [ ] 0.2 D3 ladder XP: 7 XP per day for rungs above 50. Needed before Stage 5.
- [ ] 0.3 D4 comeback XP boost: proposed **no**.
- [x] 0.4 D5 daily quests: moved to the separate `course-quests-hub` change (owner, 2026-12-22).
- [ ] 0.5 D6 late saver variant for the D39 follow-up (2026-12-28). Needed before Stage 7.
- [ ] 0.6 D7 tomorrow's reward: double XP on the next day's first lesson, once a day. Needed before Stage 4.
- [ ] 0.7 D8 mid-lesson Panda: inside the feedback bar, or a short card between cards. Needed before Stage 1.

## 1. Stage 0 — undelivered moments (ALR-31)

- [ ] 1.1 Read-only production query: every pending moment that expired unshown since 2026-12-14, grouped by:
  - kind;
  - platform and app version;
  - award path;
  - whether the course home was opened again that local day.
- [ ] 1.2 Reproduce each path that is a bug (onboarding first lesson in the Telegram host and the PWA; the Android build in production). Record each cause in the context file.
- [ ] 1.3 Server: an expiry fact with platform and path when a pending moment's local day ends unshown. Use the existing analytics pattern; add no table.
- [ ] 1.4 Fix the buggy paths. Add a test per path. The once-only rule stays.
- [ ] 1.5 Verification:
  - server tests on SQLite and PostgreSQL;
  - a browser walk-through in both web hosts;
  - Android JVM tests;
  - a read-only recount 7 days after deploy.

## 2. Stage 1 — in-lesson rhythm (ALR-32)

- [ ] 2.1 Penpot, at 320, 390 and 430 px, then owner approval:
  - run beat at 5 and 10, and the new-best beat;
  - run-broken line;
  - the four bar heat states;
  - the mid-lesson Panda (D8);
  - the perfect-lesson reaction;
  - the first-mistake line;
  - the quit prompt;
  - the listening skip.
- [ ] 2.2 Server:
  - `moment_state["run"]` and `["best_run"]`;
  - the completion route accepts `max_run` and `end_run`, bounded by graded cards;
  - both are returned in the gamification snapshot and on the course map.
  
  Tests: bound, same-day carry, new-day reset, missing fields.
- [ ] 2.3 Web (`course-v3.html`):
  - the run beat replaces the `comboPop` overlay (5/10/15/20/25, then every 5th past 25 graded cards, ≤ 1.2 s, no lock, reduced motion);
  - the run starts from the server value on the same day;
  - `edgeGlow` → bar heat;
  - ascending tone (3–5 new sounds);
  - run-broken line and best-run beat;
  - `max_run` and `end_run` sent on completion.
- [ ] 2.4 Web:
  - mid-lesson Panda;
  - perfect-lesson reaction;
  - first-mistake line;
  - quit prompt with real minutes left;
  - listening skip for the lesson.
- [ ] 2.5 Android: the same in `feature/lesson` (`LessonViewModel`, feedback, progress bar, quit dialog, listening skip), the DTO fields, and strings in three languages.
- [ ] 2.6 Verification:
  - lesson e2e in both web hosts (Chromium, WebKit) with runs of 4/5/6/10/25 and a second lesson the same day;
  - reduced motion and sound off;
  - the guards (i18n catalogs, analytics coverage, asset tokens);
  - Android JVM tests and lint;
  - before/after screenshots in UZ/RU/TJ.

## 3. Stage 2 — lesson result (ALR-38)

- [ ] 3.1 Penpot: «Dars tugadi!» beat; the result with the Panda, a one-word headline and three cards (XP, accuracy, time) with value labels. Owner approval.
- [ ] 3.2 Web and Android:
  - result cards and bands;
  - 2–3 Panda variants per band;
  - XP from the award;
  - the moment chain unchanged.
- [ ] 3.3 Verification: result for 100 %, 92 % and 60 % in three languages on both web hosts and Android; existing result and moment tests pass.

## 4. Stage 3 — streak earnback (ALR-33)

- [ ] 4.1 Penpot: earnback progress «2/3» and days left in the daily moment; course-home card; `earnback-done` celebration. Owner approval.
- [ ] 4.2 Server:
  - open, count, expire and complete `streak_freeze_state["earnback"]`;
  - restore through the repair path; the Pro repair closes it;
  - switch `COURSE_STREAK_EARNBACK_ENABLED` (default false);
  - `streak_earnback` in the snapshot and on the course map;
  - moment `earnback-done:<break day>` with its acknowledgement.
- [ ] 4.3 Server tests on SQLite and PostgreSQL. Cases:
  - below the minimum;
  - covered by freezes;
  - partial;
  - expired;
  - completion on day 1, 2 and 3;
  - practice not counted;
  - Pro repair during an earnback;
  - a second break;
  - timezone edges;
  - switch off.
- [ ] 4.4 Web and Android: progress and completion moment, copy in three languages.
- [ ] 4.5 Verification:
  - browser checks;
  - Android tests;
  - switch-on for owner QA on a test account;
  - production read-only count after 7 days.

## 5. Stage 4 — tomorrow's reward (ALR-39)

- [ ] 5.1 Penpot: locked reward on the result; ready reward on the course home. Owner approval.
- [ ] 5.2 Server:
  - `moment_state["tomorrow"]`: create on the first lesson of a day, use on the first lesson of `opens_on` (one XP event with a dedupe key), expire;
  - switch `COURSE_TOMORROW_REWARD_ENABLED` (default false);
  - `tomorrow_reward` in the snapshot and on the course map.
  
  Tests on SQLite and PostgreSQL: create once, use once, missed day, timezone edges, switch off.
- [ ] 5.3 Web and Android: result and course-home states, copy in three languages. Share the field with the widget agent (read-only).
- [ ] 5.4 Verification: browser checks, Android tests, owner QA over two real days.

## 6. Stage 5 — streak ladder (ALR-34)

- [ ] 6.1 Penpot: next-goal screen with 75/100/150; milestone style of the daily moment on day 100. Owner approval.
- [ ] 6.2 Server:
  - `GOAL_LADDER`;
  - `next_choices` = the next three rungs;
  - XP above 50 (D3);
  - day-one choices 7/14/30;
  - preferences accept the ladder values.
  
  Tests.
- [ ] 6.3 Web and Android: ladder choices and milestone style on 3, 7, 14, 30, 50, 75, 100, 125, 150, 200, 250, 300 and 365.
- [ ] 6.4 Verification: server tests (SQLite, PostgreSQL), browser checks, Android tests.

## 7. Stage 6 — comeback (ALR-35)

- [ ] 7.1 Server: `moment_state["comeback_day"]` set by the comeback ignition; the recap and Trial planners skip that local day. Tests.
- [ ] 7.2 Clients: the first-mistake line on the comeback lesson (from Stage 1). Check a 14-day return on a Monday in the browser and on Android.

## 8. Stage 7 — late streak saver (ALR-37)

- [ ] 8.1 After D6: write the requirement delta for the chosen variant here, then implement it in the D39 follow-up worker behind its setting.
- [ ] 8.2 Verification: Smart tests (SQLite, PostgreSQL); a 7-day shadow readout before switching on.

## 9. Close-out

- [ ] 9.1 Update the ALR context file's session log and catalog rows per stage. Run `openspec validate course-engagement-mechanics`.

## Workflow follow-up

- Each stage is merged to `main` only after mandatory CI and the owner's approval for that PR. The merge is a production deploy.
- Android changes reach learners only with the next APK release (owner).
- Separate OpenSpec changes, not built here:
  - daily quests (ALR-40, D5);
  - soft errors on choice cards and switching on the UIUX-007 repair (ALR-41).
- Archive this change after every stage is verified, together with the unarchived `course-moments-*` changes.
