# HSK AI — Adaptive Learning & Retention: shared context

> One context file for this work direction (state, evidence matrix, task
> catalog, decisions, next step). Checklists live only in the OpenSpec
> `tasks.md` of each implemented change. Read at session start; update
> "Current state" and the catalog at session end.

## Goal

Make HSK AI learn from each learner's actions, take individual learning
decisions, and help regular study — by reusing, fixing or completing the
existing mechanisms, never by building a parallel system. The owner's brief
(2026-12-13) lists nine mechanisms (3.1–3.9) and the priority P0 → P3.

**Working rule for this direction (owner, 2026-12-13):** do not spread the
effort across every item at once. Keep one catalog, then finish one verified
task at a time with tests, before starting the next.

## Baseline

- Audited source: `origin/main` `03f4377e5` (2026-12-13).
- Authorities: `AGENTS.md`, `AI_RULES.md`, `PROJECT_MEMORY.md`,
  [Learning Loop](../../openspec/changes/unified-learning-loop-experiment/tasks.md),
  [adaptive lesson](../../openspec/changes/course-adaptive-lesson-engine/tasks.md),
  [analytics integrity](../analytics/ANALYTICS_INTEGRITY_IMPLEMENTATION_PLAN.md),
  Smart Reminder changes under `openspec/changes/smart-reminder-*`.
- Evidence levels used below: **code** = read in source on the baseline;
  **test** = an existing test asserts it; **runtime/prod** = observed in a
  deployed environment. Nothing below is marked runtime/prod unless stated.

## Evidence matrix (2026-12-13)

| # | Mechanism | Exists? | What is there (evidence) | Confirmed gap |
|---|---|---|---|---|
| 3.1 | Knowledge profile / adaptive engine | Partial, several parts | Word × skill SRS `course_word_mastery` (recognition, pronunciation; `app/db/models/course_word_mastery.py:23-30`). Mistake targets + in-lesson adaptive review ≤3 items (`app/services/course_adaptive_lesson_service.py`, flag `COURSE_ADAPTIVE_ENABLED` default false, `app/config.py:141`). Learning Loop knowledge collection, probes, planner (treatment arm only, experiment paused, tasks 7.4). | No single learner profile: SRS, adaptive targets and Loop evidence are separate stores by design. Difficulty fit ("too easy/too hard") is not measured anywhere outside the experiment. Production flag state of adaptive review not verified. |
| 3.2 | Spaced repetition / retention | Yes (Leitner) | Boxes 0→1→3→7→21 days, wrong → box 0, correct advances only when due (`course_word_mastery_service.py:81`). Practice mixes ≤4 due reviews per drill (`:45`). Callers: practice (Telegram/PWA/Android), voice, mistake-review closure, Learning Loop receipts. | **Every review overwrites the row (`_schedule`, `:283`); no per-review evidence is kept anywhere (no review-log model in `app/db/models/`).** Recall at a scheduled review, lapse rate per interval, recall after a break and over-review cannot be measured, so the 1/3/7/21 intervals were never calibrated and FSRS/HLR cannot be compared. Practice recognition is client-graded; provenance is not recorded. |
| 3.3 | Learning Loop | Yes, large | `unified-learning-loop-experiment`: scenes/missions, probes, receipts, planner, Admin report; 21 tasks done, 6.1–6.3 and 7.4 open; owner pause in force. | Not to be duplicated. Remaining work is owner-gated (shadow/T0). |
| 3.4 | Lifecycle states (new / regular / declining / at-risk / dormant / reactivated) | No | Only `users.last_active_at` (any bot interaction, `app/repositories/user_repo.py:137`) and Smart Reminder gap tones. Access state (Free/Trial/Pro) is separate (`app/services/entitlements/`) — correct separation. | No lifecycle classification, no reactivation definition, no at-risk segment. Can be derived from existing server XP days (`course_xp_events.activity_date`) without new capture. |
| 3.5 | Smart Reminder | Yes, large | Orchestrator, consent, cadence, shadow, analysis with verified study after attempt (`smart_reminder_analysis.py`). Content picks `daily / streak / comeback / long_break` by gap and streak (`smart_reminder_messages.py:64`). | Content does not use due review words or the unfinished lesson (brief 3.5). 18 orchestrator tasks open (`smart-reminder-account-orchestrator`). |
| 3.6 | Habit formation | Partial | Course streak (local day, display resets to 0 when broken, `course_gamification_service.py:61,203`), longest streak, weekly XP league, streak target (7/14/30/50). | No streak freeze or repair: one missed day resets to 1. Cosmetic "energy" (derived from weekly XP, never blocks study, `:205`) and an XP-for-XP "reward chest" (`:204`) are rewards without learning value. Second, legacy bot streak `users.daily_practice_streak` (UTC day, `daily_practice_service.py:32`) is what the admin user card shows as `streak` (`app/main.py:1891`) — two streak sources. |
| 3.7 | Onboarding / activation | Yes | Onboarding pages and goal selection; Starter 0 foundation funnel; PWA/handoff activation metrics (analytics R2). | Not re-audited end to end in this session; open tasks in `android-li-guest-onboarding`, `analytics-pwa-activation`. |
| 3.8 | Visible progress | Partial | Lessons/levels, XP, streak; Loop "My words" block (treatment arm only, paused). | Outside the experiment learners see no real knowledge progress (mastered/fading words, fixed mistakes, weekly change). |
| 3.9 | Analytics | Yes, large | DAU/WAU/MAU per platform, D1/D7 `retention` and `return_retention` (`app/admin_api/pwa_analytics_learning.py:109`), funnels, finance, activation, Smart Reminder outcome facts, Loop report. | D14/D30 absent (D30 removed by owner 2026-11-09, `ANALYTICS_INTEGRITY_IMPLEMENTATION_PLAN.md:591`), no DAU/MAU ratio, no reactivation rate / current-user retention, **no Knowledge Retention metric** outside the experiment. |

### Platform matrix for the mechanisms above

Shared backend owns SRS, adaptive plans, streak/XP, Loop and analytics; the
clients render. Telegram Mini App and iPhone PWA share `course-v3.html`;
Android Direct/Play share one implementation (checkout differs only).
macOS/Windows are frozen (base path). Bot chat lessons keep the base path.
Real-device acceptance for every row is the owner's and is not claimed here.

## Operational risk found during the audit

- `PROJECT_MEMORY.md:156`: the production `postgres-volume` is 500 MB, held
  ~340 MB on 2026-11-10 and grew ~130 MB/month — on that trend it fills around
  mid-December 2026. A full volume stops every write (lessons, payments).
  **Not verified now:** reading production database stats was refused in this
  session's permission mode. Owner action: check the volume and grow it or
  remove bulk data before it fills. Any new table in this direction must be
  storage-bounded by design until then.
- 2026-12-13: the owner grew the Postgres volume to 1 GB. At the recorded
  ~130 MB/month it would fill again around May 2027; new tables stay bounded.

## Task catalog (priority by evidence)

Status: **done** (merged and tested), **in progress**, **planned**,
**blocked** (needs an owner decision or access).

| ID | Pri | Task | Why now | Status |
|---|---|---|---|---|
| ALR-01 | P0 | SRS review evidence + Knowledge Retention metric (OpenSpec `course-srs-review-evidence`) | Measurement-first: evidence is lost every day it is not captured; every later SRS/adaptive decision (interval calibration, FSRS/HLR comparison, difficulty fit) depends on it. Storage-bounded daily per-learner aggregates. | done (merged `862d7f91f`; production observation open) |
| ALR-00 | P0 | Verify production Postgres volume headroom | Platform-wide write outage risk (see above). | done (owner grew the volume to 1 GB, 2026-12-13) |
| ALR-02 | P0 | Learner lifecycle read model (new, current, at-risk, dormant, reactivated) + reactivation rate and D14/D30 in Admin (OpenSpec `learner-lifecycle-states`) | Retention analysis and reminder strategy need it; derived from the existing D5 verified return evidence, so no new capture. | done (merged `e4f5b6e65`) |
| ALR-03 | P1 | Interval calibration of the Leitner schedule from ALR-01 data (target recall band per box; lapse to box−1 vs box 0) | Only after ≥4 weeks of ALR-01 evidence; FSRS/HLR only if it shows a measurable gain. | planned (data-gated) |
| ALR-04 | P1 | Smart Reminder content from real state: due review words open Practice (Master Plan D36, OpenSpec `smart-reminder-due-review`); unfinished lesson already named by `{lesson}` | Brief 3.5; reuses the D33 situation path and the existing verified-study outcome. | done (merged `b0e9be0f8`; Android needs an APK release; owner device check open) |
| ALR-05 | P1 | Streak freeze / easy return after a break | Brief 3.6; needs owner decision on how a freeze is earned and its Pro/Free policy. | blocked (owner decision) |
| ALR-06 | P1 | One streak source for admin views (course streak, not legacy bot streak) | Single source of truth; admin card shows a different streak than the learner. | planned |
| ALR-07 | P1 | Knowledge progress outside the experiment (mastered/fading words, weekly change) | Brief 3.8; reuse the Loop collection projection after the experiment decision, not a second page. | blocked (Loop evaluation) |
| ALR-08 | P2 | Difficulty fit: first-attempt accuracy and recall per learner feeding practice selection | Uses ALR-01 evidence. | planned (data-gated) |
| ALR-09 | P2 | Reminder message A/B or bandit | Only after enough reminder outcome volume; reuse existing analysis facts. | planned (data-gated) |
| ALR-10 | P3 | Fake-reward cleanup (energy, XP chest) | Owner decision; touches visible UI on all clients. | blocked (owner decision) |
| ALR-11 | P3 | Social/competition follow-up | Already the Learning Loop's next priority; not duplicated here. | owned by Learning Loop |
| ALR-12 | P1 | Adaptive win-back (Master Plan D37): phase 1 rhythm-aware `slipping`/`habit` copy (OpenSpec `smart-reminder-adaptive-winback`); ALR-12b per-situation readout in the anonymous monthly aggregate; phase 2 second same-day contact for slipping learners | Owner direction 2026-12-13; phase 2 touches the one-job-per-day ledger and D03/D31, so it waits for ALR-12b data and owner numbers. | phase 1 done (merged `58922b987`); ALR-12b in progress (OpenSpec `smart-reminder-situation-readout`); phase 2 = Master Plan D39 (owner 2026-12-14, conservative): shadow in progress (OpenSpec `smart-reminder-followup-shadow`), delivery after ~2 weeks of data |
| ALR-13 | P0 | Smart as the only study reminder, day-one coverage and fast, continuous adaptation (Master Plan D38; OpenSpec `smart-reminder-adaptive-core`, `smart-reminder-sole-sender`; NXT-016) | Owner direction 2026-12-14; legacy senders duplicated Smart and D1 recovery blocked it for 48 hours. | done: adaptive core (merged `8642d144a`), sole sender (merged `fc080d1e7`) |
| ALR-14 | P0 | Smart coverage gaps found in production (read-only check 2026-12-14): (a) the observed cadence refused learners with any uncorroborated history row — voice, mistake review, challenge or another level's lesson (151 accounts in three days, 131 idle a week+) and froze their habit time (OpenSpec `smart-reminder-partial-evidence`); (b) Android-only learners held for Smart get no study reminder: 43 Android-only accounts active in 30 days are held since 2026-11-22, no Android Smart job was ever created, and the app stays server-only once held | D32/D38: Smart must cover every account; these learners were silent. | (a) PR #425; (b) in progress (owner 2026-12-14: "fix it fully, an APK release is fine if needed"; server-only fix, OpenSpec `smart-reminder-android-delivery`) |
| ALR-14c | P0 | Smart reminders sent late: Telegram median 40.6 / p90 68.6 minutes after the personal time (read-only, 3 days to 2026-12-14) because due jobs waited for a ~68-minute round-robin cycle over ~1,100 reviewed accounts (OpenSpec `smart-reminder-due-first`) | D38 "right time"; NXT-016 worker latency. | in progress |

## Decisions

- 2026-12-13 — ALR-01 goes first: data that is not captured cannot be
  recovered later, while lifecycle (ALR-02) can be computed retroactively from
  existing events.
- 2026-12-13 — ALR-01 stores daily per-learner aggregates, not raw per-review
  rows: bounded by bucket cardinality, no cross-learner hot rows, account purge
  by FK cascade, 90-day retention. Per-item FSRS fitting is out of scope until
  storage headroom and volume are verified.

- 2026-12-13 — ALR-02 reads the existing D5 verified return evidence (the
  `return_retention` definition), not XP days or `users.last_active_at`, so
  Admin has one definition of verified use. States are a snapshot at report
  time over 30 rolling 24-hour days; D14/D30 are added to the cross-app
  return series only. D30 was removed from the analytics integrity plan's
  scope on 2026-11-09; the owner's 2026-12-13 brief asks for it again.

## Current state

- 2026-12-13: audit matrix and catalog written. ALR-01 merged into `main`
  (PR #415, `862d7f91f`) with required CI green; deployment and production
  observation (first evidence rows, Knowledge Retention values) not yet
  recorded.
- ALR-01 shape: `course_word_review_daily` (migration `0166`) holds per-learner
  daily counts by skill, grading source, box before the review and timing
  (new/early/due/late/break); 90-day retention in the hourly loop; failures
  report `lessons/server_exception` at `srs_review_evidence` and never change
  the schedule. Admin: Course › Overall › Knowledge Retention card and panel
  (on-time recall overall and per 1/3/7/21-day interval, learner mean ≥5
  reviews, late return, new words, early share, per source with client/server
  grading). Platform filters show it as not instrumented.
- Known limits: practice answers are client-graded (shown separately from
  server-graded voice, mistake review and Learning Loop); adaptive in-lesson
  review (UIUX-007, flag off) keeps its own state and is not in this
  evidence; Admin window uses UTC dates against learner-local days (±1 day).
- ALR-02 merged into `main` (PR #416, `e4f5b6e65`), deployed:
  Course › Overall › "Learner state (now)": new / current (declining subset)
  / reactivated / at risk / dormant, DAU/WAU/MAU, DAU/MAU, weekly
  current-user retention and reactivation rate; D14/D30 rows in the cohort
  table. One statement, no correlated subquery. Synthetic scale (20k
  accounts, 1M course events, 300k usage rows, 50k Voice sessions): lifecycle
  0.17–0.22 s; all-time Course section 2.7–3.8 s with ALR-02 vs 1.7–1.9 s
  without (limits 5 s per statement, 8 s per section).
- How to measure after deployment: first rows within a day of practice; the
  on-time recall per interval is the input for ALR-03 after ≥4 weeks. Watch
  Postgres volume (ALR-00) — the table is bounded but the volume itself is
  unverified.

## Session log (newest first)

- 2026-12-14 — #425 and #426 merged and deployed (`c3cd669c1`, `40b04de9c`); first 36-hour phone report and native review seen in production at 06:33 UTC. Measured send delay → ALR-14c.
- 2026-12-14 — ALR-14 (b): Android Smart never delivered (capability tied to the 15-minute token); fixed server-side: 36-hour report, FCM wake, Telegram keeps a working path, phones are destinations only for a native owner. Also fixed a CI hang (rollout test fixture left open on skip).
- 2026-12-14 — #423 merged and deployed. Read-only production check found ALR-14 (a) and (b); ALR-12b parked, ALR-14 (a) fixed first (PR #425).
- 2026-12-14 — D38: #419 (ALR-12 phase 1) and #420 (adaptive habit, no gap wait) merged and deployed; Smart sole-sender PR next.
- 2026-12-13 — ALR-12 phase 1 implemented locally; D34/D35 renumbered to D36/D37 (numbers were taken).
- 2026-12-13 — ALR-04 merged (#418, `b0e9be0f8`), deployed. Next: ALR-12 phase 1.
- 2026-12-13 — ALR-04 implemented and verified locally (server, Telegram, PWA worker, Android); owner gave D37 (ALR-12).
- 2026-12-13 — ALR-02 merged (#416, `e4f5b6e65`); ALR-00 closed (volume 1 GB). Next: ALR-04.
- 2026-12-13 — ALR-01 merged (#415, `862d7f91f`).
- 2026-12-13 — ALR-02 implemented locally (readers, panel, D14/D30, tests, scale run); PR after ALR-01.
- 2026-12-13 — ALR-01 capture, retention, monitoring, Admin reader and panel implemented; SQLite, PostgreSQL 15, monitoring chain, coverage checker, V10 regression, i18n and Admin browser checks pass locally. Merged `origin/main` `da408a7f5` into the branch.
- 2026-12-13 — Audit of 3.1–3.9 on `03f4377e5`; catalog created; ALR-01 started.
