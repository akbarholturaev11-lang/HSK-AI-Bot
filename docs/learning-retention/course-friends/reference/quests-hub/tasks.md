# Tasks

ALR-43. Owner brief 2026-12-22, a separate workstream from `course-engagement-mechanics`. This file is the only checklist. Evidence is in `docs/learning-retention/duolingo-research/QUESTS_RESEARCH.md` (in the repository).

## Ground rules

- One stage per PR, from the latest `main`. Telegram Mini App, iPhone PWA and Android (Direct and Play) ship together.
- Every visible change is drawn first in Penpot and approved by the owner before code.
- Copy is short (ALR-23), new, and in UZ / RU / TJ in the canonical catalogs.
- The Panda (#434 model) is the only character.
- Widgets and icons belong to the widget workstream: only server fields are supplied here.
- A checkbox means verified local evidence only.

## 0. Owner decisions

Working defaults for every decision below are in `docs/learning-retention/duolingo-research/ROADMAP.md` §2. Work proceeds on the defaults; a box is ticked only when the owner confirms, and each PR states which decision it used.


- [ ] 0.1 D1 the first quests: slots by learner type as in the reference app (new 1, second day 2, regular 3, returning 1). A new learner's first quest is «1 lesson» (51 % of learners study on one day only, so the smallest goal first). Replaces the earlier «1 lesson, 2 lessons, 20 XP» set. Basis: `docs/learning-retention/duolingo-research/OPEN_DECISIONS_DUOLINGO_BASIS.md` §2.
- [ ] 0.2 D2 monthly threshold: 20 points, one point per quest.
- [x] 0.3 D3 real friend quest (Stage 5b): **decided yes by the owner, 2026-12-22.** The first step is the `course-friends` OpenSpec change (6.1).
- [ ] 0.4 D4 chest reward mix: XP, freeze while below maximum, tomorrow's reward.
- [ ] 0.5 D5 the Practice page name: «Amaliyot».

## 1. Stage 1 — measure Practice

- [ ] 1.1 Add a screen-open event for each Practice section: dictionary, ready phrases, recognition, pronunciation, test centre, mistakes, AI Voice. Web and Android.
- [ ] 1.2 Add it to the analytics coverage guard and the i18n guard where needed.
- [ ] 1.3 Read-only readout after 14 days. Decide the order inside Amaliyot and whether any section is a candidate to retire.

## 2. Stage 2 — daily quests

- [ ] 2.1 Penpot: quest card (progress, chest, timer) and the lesson-end line inside the daily streak moment. Owner approval.
- [ ] 2.2 Server: assignment by learner type, slots, overlap groups, a seeded draw, per-day stability, replacement of a quest that cannot be finished.
- [ ] 2.3 Server: progress hooks inside the award, with dedupe keys. Chest opening and the three reward kinds.
- [ ] 2.4 Server tests on SQLite and PostgreSQL:
  - the count for each learner type;
  - a stable set across requests;
  - overlap exclusion;
  - replay safety;
  - local-midnight reset and timezone edges;
  - freeze only below maximum;
  - XP cap per day.
- [ ] 2.5 `quests` in the course progress. Web and Android show quests and the chest.
- [ ] 2.6 Verification:
  - browser checks in both web hosts;
  - Android tests;
  - owner QA over two real days;
  - after 7 days a read-only count of assigned versus completed.

## 3. Stage 3 — monthly challenge

- [ ] 3.1 Penpot: the month card, midway beat, badge moment and share card.
- [ ] 3.2 Server: points per completed quest, threshold, midway and badge moments, bounded history of earned months.
- [ ] 3.3 Web and Android: the month card, the badge row and the moments.
- [ ] 3.4 Verification: tests for the month boundary, a timezone change, and the replay of a completion.

## 4. Stage 4 — Quests tab and navigation

- [ ] 4.1 Penpot: the bottom bar with Quests second, the Quests tab, and the Amaliyot page. Owner approval.
- [ ] 4.2 Server flag `COURSE_QUESTS_TAB_ENABLED` (default off).
- [ ] 4.3 Web: navigation, the Quests tab, `renderMashq` as Amaliyot, and the old entry kept for two weeks.
- [ ] 4.4 Android: `MainTab`, the Quests feature, and the Practice page. The diagnostics feature mapping is updated.
- [ ] 4.5 Verification:
  - e2e in both web hosts;
  - Android navigation tests;
  - mistake review reachable in at most two taps;
  - the flag off restores the old order.

## 5. Stage 5a — partner quest with the Panda

- [ ] 5.1 Penpot: the weekly card with the learner and the Panda side by side, and the optional community bar.
- [ ] 5.2 Server: the weekly goal, the Panda's disclosed pace, the weekly reward, and the weekly reset on Monday local.
- [ ] 5.3 Web and Android: the weekly section and its moment.
- [ ] 5.4 Verification: tests for the weekly boundary and an inactive week.

## 6. Stage 5b — friend quest (decided)

- [ ] 6.1 Write the `course-friends` OpenSpec change first: the friendship model (invite by link or code, two-sided consent, minimal shared fields as settled in `course-friends`, leave, block and mute), the table design, a migration tested up and down on a scratch PostgreSQL, privacy and account-deletion handling, and how an accepted `referrals` invite may pre-fill a friend request (an invite is not consent by itself).
- [ ] 6.1b Weekly pairing rules: both learners studied this week, neither is already in a quest, a learner can decline or leave without the other seeing why.
- [ ] 6.2 The nudge and the gift with cool-downs. They are social messages outside Smart (D38 covers study reminders only): define quiet hours, a per-day cap and a per-recipient mute, and make sure they never collide with Smart's reminder for the same learner.

## 7. Stage 6 — connections

- [ ] 7.1 Add `quests_left` and `month_badge_progress` to the widget snapshot, as read-only fields. Agree the field names with the widget workstream first.
- [ ] 7.2 Add one quests line to the Smart streak reminder. Tests for suppression and for opt-out.
- [ ] 7.3 Link a Learning Loop mission as a quest type, and check that the two systems do not both count the same lesson.

## 8. Close-out

- [ ] 8.1 Update the ALR context file's catalog and log. Run `openspec validate course-quests-hub`.

## Workflow follow-up

- Each stage is merged to `main` only after mandatory CI and the owner's approval for that PR. The merge is a production deploy.
- Android changes reach learners only with the next APK release.
