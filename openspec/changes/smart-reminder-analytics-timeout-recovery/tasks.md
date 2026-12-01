# Tasks

## 1. Durable checkpoint storage

- [x] 1.1 Add the checkpoint model and additive Alembic migration after 0161; verify empty-database upgrade/downgrade and populated-row downgrade behavior with migration tests.
- [x] 1.2 Add the six-hour baseline recheck timestamp; verify observed members do not reread source history until due and populated-state downgrade is refused.
- [x] 1.3 Add retention for job checkpoints at the existing 90-day boundary; verify bounded deletion and preservation of source jobs/facts.

## 2. Restart-safe reconciliation

- [x] 2.1 Filter reconciliation pages by absent/due checkpoints and write a checkpoint only in a successful capture transaction; verify restart, six-hour due boundary, timeout rollback, and late-source recovery on SQLite and PostgreSQL.
- [x] 2.2 Verify two concurrent reconcilers keep one raw fact and one monthly increment per source stage under PostgreSQL.

## 3. Timeout diagnosis and limits

- [x] 3.1 Add bounded phase diagnostics, SQL timing/count, checkout timing, and fixed SQLSTATE categories; verify warnings contain no SQL text, parameters, identifiers, or exception contents.
- [x] 3.2 Apply analytics-local 1500 ms statement and 750 ms lock limits beneath the existing two-second worker timeout; verify statement timeout, lock timeout, pool wait, cancellation rollback, and another owner progressing on PostgreSQL.

## 4. Capture transaction efficiency

- [x] 4.1 Batch valid per-job fact inserts and grouped monthly increments from newly inserted rows only; verify duplicates, expiry, retry rollback, exact monthly totals, and SQL statement-count reduction.
- [x] 4.2 Reuse the identical progress read in target-day and 24-hour analysis while preserving late-receipt cutoffs; verify exact evidence and bounded-history behavior.

## 5. Baseline worker efficiency

- [x] 5.1 Page frozen baseline membership, skip observation transactions until exact local-calendar D7 maturity, and recheck observed members only every six hours; verify cursor fairness, DST boundaries, deletion/block guards, late-source recovery, and unchanged aggregate values on PostgreSQL.

## 6. Contract and integration evidence

- [x] 6.1 Update the canonical Smart analysis contract with checkpoint, retry, timeout diagnostics, and unchanged-data semantics; verify docs and OpenSpec validate strictly.
- [x] 6.2 Run focused Smart analytics regressions plus the requested backend suite against an isolated PostgreSQL cluster; compare pre/post query counts and timings and verify API/course/delivery guard regressions.
- [x] 6.3 Record retained-log limitations, production gap queries, exact test results, and the 72-hour production success criteria in the final report; verify no secrets or user identifiers are present.

## Workflow follow-up

- After a successful production deployment, observe the analytics warnings, pool checkout wait, SQL/lock timeout categories, reconciliation backlog, baseline maturity, monthly/raw parity, and request latency for 72 consecutive hours. Keep the existing default-false/production flag state unless already enabled by the owner.
