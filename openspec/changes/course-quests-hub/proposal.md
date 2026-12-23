# Proposal

## Why

Owner brief 2026-12-22 (second version, it replaces the first draft of this change). The learner already has one daily list: the plan card on top of Course. A second list with its own quests, picker and counters repeats it. So the daily reward goes into the card, and the Quests page answers only the two longer questions: this week and this month.

Research: `docs/learning-retention/duolingo-research/QUESTS_RESEARCH.md` on `planning/duolingo-research-handoff-20261222`. Mechanics, order and poses are a reference; drawings, text and colours are our own.

## What Changes

- **Plan card.** At most two chests a day, opened in the card. `first`: the first finished task, 5 XP. `all`: every task the learner can open is finished, a streak freeze, or 10 XP when the reserve is full.
- **Quests page.** The week (a shared XP goal with the Panda) and the month (20 opened chests, a month badge). No daily tasks, no task states, no daily XP.
- **Way in.** A chest tile on Course in the place of the 2026 badge, which moves under it. The bottom menu and Practice do not change.
- **Removed from the first draft.** 1/2/3 quests by learner type, slots, a weighted draw, own progress counters, a chest per task, a chest for the daily XP goal, the Quests tab and the Practice page behind it.

## Capabilities

### New Capabilities

- `course-daily-quests`: the two chests of the daily plan.
- `course-monthly-challenge`: chest points and the month badge.
- `course-quests-hub`: the Quests page, the weekly quest and the way in.

### Modified Capabilities

None under `openspec/specs/`.

## Impact

- **Server:** `course_quests_service.py`, `course_quests` routes, `quests` in the course map. `DailyPlanService` and `CourseTodayService` keep deciding which tasks the day has.
- **Database:** no new table. A chest is one `course_xp_events` row; a waiting chest of yesterday is one mark in the profile JSON (proposal, needs approval).
- **Clients:** Mini App and PWA together, then Android Direct and Play.
- **Flag:** `COURSE_QUESTS_ENABLED` / `COURSE_QUESTS_ALLOWLIST`, off by default. Off means the card, Course, the menu and the 2026 badge look as they do today.
- **Later, separate PRs:** tomorrow's 2× XP reward; the friend quest (`course-friends`), which takes the weekly place after Quests is on `main`.
- **Not touched:** lesson, practice, test and mistakes screens, result screens, widgets and icon, onboarding, payment and PRO.
