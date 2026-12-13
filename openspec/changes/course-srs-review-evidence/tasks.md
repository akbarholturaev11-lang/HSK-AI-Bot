# Tasks

Context and catalog: [ADAPTIVE_LEARNING_RETENTION_CONTEXT.md](../../../docs/learning-retention/ADAPTIVE_LEARNING_RETENTION_CONTEXT.md) (ALR-01). A checkbox records verified local evidence only; CI, deployment and production observation are recorded separately.

## 1. Storage

- [ ] 1.1 Add the `course_word_review_daily` model and migration `0166` (composite primary key, checks, cascade FK); pin the new head and defer the table in the standalone QA initializer. Verify upgrade, empty downgrade, populated-downgrade refusal and re-upgrade on real PostgreSQL 15.
- [ ] 1.2 Add bounded retention (90 days, at most three days per pass) to the existing hourly retention loop with a monitored failure site.

## 2. Capture

- [ ] 2.1 Count review buckets in `apply_results()` (new/early/due/late/break, box before, grading source) and upsert them in a savepoint after the schedule flush, sorted by key. Test the bucket matrix, merge rule, unknown words, unchanged schedule and return value, failure isolation with a real PostgreSQL savepoint, concurrent same-learner reports and account deletion cascade.
- [ ] 2.2 Pass the grading source from every production writer (Telegram/PWA practice, Android practice, voice, mistake-review closure, Learning Loop) and add a guard that fails when a production caller omits it.
- [ ] 2.3 Register the monitoring site and prove the failure reaches the Admin Inbox without private content (real PostgreSQL chain).

## 3. Knowledge Retention reader

- [ ] 3.1 Add `knowledge_retention` to the Admin Course analytics (Overall): grouped SQL only, per interval, learner-weighted, late return, new words, early share, by source, evidence start; no data instead of zero. Register it (Overall only, platforms not instrumented) and pin it in the V10 regression's added metrics.
- [ ] 3.2 Render one Course panel in the Admin PWA with UZ/RU/TJ copy in the canonical catalogs; regenerate and check catalogs; browser check at mobile and desktop widths in the three languages with no console errors.

## 4. Acceptance

- [ ] 4.1 Run the focused SRS/practice/voice/mistake/Loop regressions, the analytics coverage checker, monitoring coverage, i18n guards and strict OpenSpec validation; record results here and in the context file.
- [ ] 4.2 Promote through a pull request with the required CI green; record the merged commit. Production evidence (first rows, reader values) is observed after deployment and recorded as such.

## Workflow follow-up

- After at least four weeks of evidence: interval calibration (catalog ALR-03) and difficulty fit (ALR-08). FSRS/HLR only if the evidence shows a measurable gain that the current rule cannot reach.
