# Tasks

Context and catalog: [ADAPTIVE_LEARNING_RETENTION_CONTEXT.md](../../../docs/learning-retention/ADAPTIVE_LEARNING_RETENTION_CONTEXT.md) (ALR-02). Builds on `course-srs-review-evidence` (same Admin files). A checkbox records verified local evidence only.

## 1. Readers

- [x] 1.1 Add `learner_lifecycle(db, now)`: D5 evidence of the last 30 days in one statement; states, declining, DAU/WAU/MAU, stickiness, weekly current-user retention and reactivation rate. Tests on SQLite and PostgreSQL: boundaries of every state and day bucket, partition sum, legacy Telegram ownership, Voice turns, passive rows ignored, zero denominators, no `SubPlan` in `EXPLAIN`.
  Evidence (2026-12-13): `tests/test_learner_lifecycle.py` (17 accounts across every state and day boundary — exactly 7 and 30 days, one second past, after `now`; legacy Telegram row; Voice turn and Voice session; passive card view and turn-less session ignored; partition sum; weekly rates; empty base) on SQLite and, via `tests/test_learner_lifecycle_postgres.py`, on PostgreSQL 15 with one statement and no `SubPlan` in `EXPLAIN`.
- [x] 1.2 Add D14/D30 to `return_retention` only; legacy `retention` and platform series unchanged. Update the B1 plan test and the cohort tests.
  Evidence: D14 (336–360 h) and D30 (720–744 h) matured cohorts tested with in/out-of-window returns; legacy `retention` keeps two windows; B1 plan test now expects six Overall statements and still finds no `SubPlan`.
- [x] 1.3 Register `course.lifecycle` (Overall only), pin it in the V10 regression; coverage checker passes.
  Evidence: registry entry `course.lifecycle` (Overall; platforms not instrumented with reason); state test for Overall and every platform; V10 golden unchanged apart from the pinned key; coverage checker (pull_request mode) passes.

## 2. Admin PWA

- [x] 2.1 One lifecycle panel and D14/D30 cohort rows in Course (Overall), UZ/RU/TJ in canonical catalogs; regenerate and check catalogs; browser check at 390/1440 px in three languages.
  Evidence: Admin browser e2e checks the panel (six rows, first label, DAU/MAU row) and the D14/D30 cohort rows in UZ/RU/TJ at 390 and 1440 px, platform filters unchanged; catalogs regenerated, `--check` and the i18n baseline guard pass.

## 3. Acceptance

- [x] 3.1 Synthetic scale run (20k accounts, 1M course events, 300k usage rows) within the 5 s statement limit; record timings.
  Evidence (synthetic PostgreSQL 15: 20k accounts, 1M course events, 300k usage rows, 50k Voice sessions): lifecycle 0.17–0.22 s; `return_retention` all time 1.5–2.7 s for four windows; whole all-time Course section 2.7–3.8 s (1.7–1.9 s without ALR-02); monthly 1.5–1.6 s; weekly 0.7–0.8 s. Limits: 5 s per statement, 8 s per section.
- [x] 3.2 Focused Admin analytics regressions, analytics-integrity list on PostgreSQL, i18n guards, OpenSpec strict validation; record results here and in the context file.
  Evidence (2026-12-13, local): the 61 analytics-integrity modules pass on PostgreSQL 15 (fresh database each) and the monitoring chain proof is valid (26 pairs); all Admin PWA SQLite tests (763) and the Admin browser checks pass; coverage checker, i18n `--check`, i18n baseline guard and OpenSpec 2.0.0 strict validation pass.
- [x] 3.3 Promote through a pull request with required CI green (after `course-srs-review-evidence`).
  Evidence: PR #416 merged into `main` as `e4f5b6e65` (2026-12-13) with all required checks green on head `e475ccf6e`; the production deploy succeeded and production logs show no Admin analytics read failures since. Panel values in production are the owner's check.
