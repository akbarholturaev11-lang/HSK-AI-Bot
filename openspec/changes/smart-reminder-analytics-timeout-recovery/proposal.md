# Proposal

## Why

Production emits repeated Smart analysis and baseline timeout warnings, while its fixed logs cannot distinguish pool checkout, SQL/lock waits, source calculation, or commit. The current worker also revisits unchanged 90-day jobs after each full pass and restarts from the beginning after deployment; an idempotent durable recheck checkpoint can reduce that work without treating missing facts as zero.

The existing Smart Reminder handoff and analysis contract are authoritative for delivery, privacy, source, retention, and metric semantics, but they do not define durable per-job reconciliation progress or phase diagnostics. This delta adds only those operational guarantees after confirming them against `origin/main`, production PostgreSQL, and retained Railway logs.

## What Changes

- Add a bounded per-job reconciliation checkpoint, committed atomically with captured analysis facts and rechecked after six hours to preserve recovery of late or missed sources.
- Store the last successful baseline observation check and revisit unchanged observed members only after the same six-hour interval.
- Align analytics PostgreSQL statement/lock limits beneath the existing two-second operation limit, and add sanitized phase timing for connection checkout, SQL, locks, source reads, writes, and commit.
- Batch each job's raw fact inserts and increment monthly buckets only for newly inserted facts.
- Reuse the identical course-progress lookup within one capture while preserving distinct target-day and 24-hour source cutoffs.
- Avoid opening baseline observation transactions for members whose frozen local-calendar D7 window has not matured or whose six-hour recheck is not due.
- Preserve source ownership, deletion checks, retention, fact timestamps, deduplication, and all delivery/course behavior.

## Capabilities

### New Capabilities
- `smart-reminder-analytics`: durable, bounded reconciliation and privacy-safe timeout diagnostics for optional Smart analytics.

### Modified Capabilities
- None.

## Impact

- Backend: Smart analysis and baseline services, analysis models and retention, two additive Alembic migrations, focused tests, and `docs/smart-reminders/SMART_REMINDER_ANALYSIS.md`.
- Database: one small checkpoint table keyed by source job, its due-time index, and a nullable baseline recheck timestamp; no new learning-source indexes.
- Platforms: shared backend only; no client/API contract, UI, provider, or dispatch changes.
- Risks: first rollout must replay existing eligible source jobs once because no checkpoint exists yet and recheck existing observed baseline members once because the new timestamp is null; current production source counts are bounded and writes remain idempotent. Six-hour recheck bounds recovery latency for a missed late source. Rollback is the existing default-false analysis switch and additive schema that can remain unused.
- Validation: isolated PostgreSQL tests for statement/lock timeout, rollback, concurrent capture, checkpoint restart behavior, baseline maturity, query counts, and before/after SQL counts; production remains read-only during this change.
