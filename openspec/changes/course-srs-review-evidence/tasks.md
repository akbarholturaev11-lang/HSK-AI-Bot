# Tasks

Context and catalog: [ADAPTIVE_LEARNING_RETENTION_CONTEXT.md](../../../docs/learning-retention/ADAPTIVE_LEARNING_RETENTION_CONTEXT.md) (ALR-01). A checkbox records verified local evidence only; CI, deployment and production observation are recorded separately.

## 1. Storage

- [x] 1.1 Add the `course_word_review_daily` model and migration `0166` (composite primary key, checks, cascade FK); pin the new head and defer the table in the standalone QA initializer. Verify upgrade, empty downgrade, populated-downgrade refusal and re-upgrade on real PostgreSQL 15.
  Evidence (2026-12-13, PostgreSQL 15.17 local): `tests/test_course_review_evidence_postgres.py` compares the 0166 DDL under the Alembic naming convention with the model (columns, key, FK `CASCADE`, five `ck_` names, no extra index), refuses a populated downgrade and cascades account deletion; the Alembic CLI ran stamp 0165 → upgrade → downgrade → re-upgrade on a fresh database.
- [x] 1.2 Add bounded retention (90 days, at most three days per pass) to the existing hourly retention loop with a monitored failure site.
  Evidence: SQLite and PostgreSQL retention tests (three oldest expired days per pass, then two, then none; cutoff day kept); a failure returns unknown and is reported.

## 2. Capture

- [x] 2.1 Count review buckets in `apply_results()` (new/early/due/late/break, box before, grading source) and upsert them in a savepoint after the schedule flush, sorted by key. Test the bucket matrix, merge rule, unknown words, unchanged schedule and return value, failure isolation with a real PostgreSQL savepoint, concurrent same-learner reports and account deletion cascade.
  Evidence: `tests/test_course_review_evidence.py` (bucket matrix, merge, unknown words, unchanged schedule, local day, accumulation) and on PostgreSQL: a second report waits on the first row lock and both are counted; eight concurrent reports in mixed order neither deadlock nor lose counts; a CHECK violation rolls back only the savepoint and the schedule commits.
- [x] 2.2 Pass the grading source from every production writer (Telegram/PWA practice, Android practice, voice, mistake-review closure, Learning Loop) and add a guard that fails when a production caller omits it.
  Evidence: AST guard over `app/` (7+ production calls, all with `source`); the Android drill route test asserts `source="practice"`.
- [x] 2.3 Register the monitoring site and prove the failure reaches the Admin Inbox without private content (real PostgreSQL chain).
  Evidence: `tests/test_monitoring_server_chain.py::...test_srs_review_evidence_failures_reach_inbox_without_private_content` (capture and retention failures → PostgreSQL incident → authenticated Inbox; no word or exception text in logs).

## 3. Knowledge Retention reader

- [x] 3.1 Add `knowledge_retention` to the Admin Course analytics (Overall): grouped SQL only, per interval, learner-weighted, late return, new words, early share, by source, evidence start; no data instead of zero. Register it (Overall only, platforms not instrumented) and pin it in the V10 regression's added metrics.
  Evidence: reader tests on SQLite and PostgreSQL (values per interval, learner mean with the five-review minimum, late return, new words, early share, sources, window edges, no data instead of zero, Overall-only states); V10 regression golden unchanged except the pinned added key; coverage checker passes with reviewed exemptions.
- [x] 3.2 Render one Course panel in the Admin PWA with UZ/RU/TJ copy in the canonical catalogs; regenerate and check catalogs; browser check at mobile and desktop widths in the three languages with no console errors.
  Evidence: `tests/e2e/admin_pwa_browser.py` seeds evidence and checks the card (80%) and the first two rows in UZ/RU/TJ at 390 and 1440 px, no horizontal overflow and no uncaught page errors; platform filters list the metric as not instrumented. Catalogs regenerated; `--check` and the i18n baseline guard pass.

## 4. Acceptance

- [x] 4.1 Run the focused SRS/practice/voice/mistake/Loop regressions, the analytics coverage checker, monitoring coverage, i18n guards and strict OpenSpec validation; record results here and in the context file.
  Evidence (2026-12-13, local): full unit suite 5941 passed, 2 failed — both fail on `origin/main` `da408a7f5` too (rank_up checkout copy; `test_pwa_course_runtime` changed-anchor is order-dependent through `_PWA_RUNTIME_CACHE`). The 59 analytics-integrity modules pass on PostgreSQL 15 (fresh database each) and the monitoring chain proof is valid (26 pairs). Focused writer regressions pass after one test double gained the `source` argument. Coverage checker (pull_request mode), i18n `--check` and baseline guard, and OpenSpec 2.0.0 strict validation pass. Admin browser modules (analytics, UI cleanup, settings, MCP consent) pass.
- [x] 4.2 Promote through a pull request with the required CI green; record the merged commit. Production evidence (first rows, reader values) is observed after deployment and recorded as such.
  Evidence: PR #415 merged into `main` as `862d7f91f` (2026-12-13) with all required checks green on head `f2c19894a` (the Android emulator job passed on its third attempt; its first two failures were the repo-wide emulator flakiness also seen on main and other branches). Production observation (first rows, reader values) is still open.

## Workflow follow-up

- After at least four weeks of evidence: interval calibration (catalog ALR-03) and difficulty fit (ALR-08). FSRS/HLR only if the evidence shows a measurable gain that the current rule cannot reach.
