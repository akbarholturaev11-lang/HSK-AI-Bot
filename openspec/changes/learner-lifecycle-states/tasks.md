# Tasks

Context and catalog: [ADAPTIVE_LEARNING_RETENTION_CONTEXT.md](../../../docs/learning-retention/ADAPTIVE_LEARNING_RETENTION_CONTEXT.md) (ALR-02). Builds on `course-srs-review-evidence` (same Admin files). A checkbox records verified local evidence only.

## 1. Readers

- [ ] 1.1 Add `learner_lifecycle(db, now)`: D5 evidence of the last 30 days in one statement; states, declining, DAU/WAU/MAU, stickiness, weekly current-user retention and reactivation rate. Tests on SQLite and PostgreSQL: boundaries of every state and day bucket, partition sum, legacy Telegram ownership, Voice turns, passive rows ignored, zero denominators, no `SubPlan` in `EXPLAIN`.
- [ ] 1.2 Add D14/D30 to `return_retention` only; legacy `retention` and platform series unchanged. Update the B1 plan test and the cohort tests.
- [ ] 1.3 Register `course.lifecycle` (Overall only), pin it in the V10 regression; coverage checker passes.

## 2. Admin PWA

- [ ] 2.1 One lifecycle panel and D14/D30 cohort rows in Course (Overall), UZ/RU/TJ in canonical catalogs; regenerate and check catalogs; browser check at 390/1440 px in three languages.

## 3. Acceptance

- [ ] 3.1 Synthetic scale run (20k accounts, 1M course events, 300k usage rows) within the 5 s statement limit; record timings.
- [ ] 3.2 Focused Admin analytics regressions, analytics-integrity list on PostgreSQL, i18n guards, OpenSpec strict validation; record results here and in the context file.
- [ ] 3.3 Promote through a pull request with required CI green (after `course-srs-review-evidence`).
