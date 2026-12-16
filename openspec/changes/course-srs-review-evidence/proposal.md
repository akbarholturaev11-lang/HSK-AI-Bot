# Proposal

## Why

The word spaced-repetition schedule (`course_word_mastery`, Leitner boxes 1→3→7→21 days) keeps only the current box, due date and two counters. Every graded review overwrites the row, and no other store keeps per-review outcomes. So nobody can tell whether learners still recall a word when it comes due, how often they forget after each interval, whether returning after a break hurts recall, or whether practice repeats words too early. The intervals were never calibrated, and FSRS/Half-Life Regression cannot be compared with the current rule, because the needed evidence does not exist. Evidence that is not captured today cannot be recovered later, which is why this is the first P0 task in the [adaptive learning and retention catalog](../../../docs/learning-retention/ADAPTIVE_LEARNING_RETENTION_CONTEXT.md) (ALR-01).

The existing plans do not cover it: the [Learning Loop](../unified-learning-loop-experiment/tasks.md) measures recall only for its own experiment probes (treatment and control accounts, paused), and the [adaptive lesson review](../course-adaptive-lesson-engine/tasks.md) keeps its own mistake-target state. Neither records ordinary SRS review outcomes. A database schema change requires this OpenSpec plan (`AGENTS.md`).

## What Changes

- Record one bounded evidence aggregate per learner, local day, skill, grading source, box before the review and review timing (new, early, on time, late, after a break), with correct and wrong counts. It is written at the single point where the SRS schedule changes, inside a savepoint, so it never changes or blocks the review result.
- Label each writer's grading source: practice (client-graded), voice, mistake-review closure and Learning Loop (server-graded).
- Keep evidence for 90 days, purged by the existing hourly retention loop; account deletion removes it with the account.
- Add a read-only **Knowledge Retention** metric to the existing Admin PWA Course analytics (Overall): recall at an on-time scheduled review per interval, recall after a late return, first-attempt accuracy on new words, share of early reviews, review-weighted and learner-weighted, by grading source, with the date evidence began.
- No learner-visible change, no change to the SRS rule, practice selection, XP, streak, progress, access or payments.

## Capabilities

### New Capabilities

- `srs-review-evidence`: bounded capture of graded SRS review outcomes and the Knowledge Retention reader built on it.

### Modified Capabilities

None.

## Impact

- Backend: `app/services/course_word_mastery_service.py` (single writer), the five existing callers (provenance only), new model and migration `0166`, hourly retention loop in `app/main.py`, Admin analytics `app/admin_api/pwa_analytics_learning.py`, monitoring site catalog.
- Admin PWA: one Course panel in `app/static/admin-pwa/app.js`, UZ/RU/TJ copy in canonical `localization/ui/*/miniapp.json`.
- Learner clients (Telegram Mini App, iPhone PWA, Android Direct/Play, Desktop): no change. Their existing practice/voice/mistake/Loop calls start producing evidence on the server.
- Storage: the production Postgres volume is close to full (see the catalog's operational risk). Rows are bounded by bucket cardinality per learner per day and by 90-day retention.
- Rollback: the evidence write is optional; reverting the code stops writes, and the migration downgrade drops only this table. The SRS state itself is never touched by this change.
