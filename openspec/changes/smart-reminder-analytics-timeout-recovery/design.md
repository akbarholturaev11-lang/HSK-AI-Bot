# Design

## Context

See proposal.md. The canonical product contract is `docs/smart-reminders/SMART_REMINDER_ANALYSIS.md`; the scoped feature ledger is `docs/smart-reminders/SMART_REMINDER_MASTER_PLAN.md` §17.101. Production currently shares the application SQLAlchemy pool, has 5,245 eligible source jobs and 608 baseline members, and has no mature unobserved baseline members. The live source tables have single-column `user_id`/`created_at` indexes but no relevant composite index; the sampled event plan was already sub-millisecond with buffer hits. The captured Railway warnings do not identify their phase.

## Goals / Non-Goals

**Goals:** Make reconciliation progress durable, avoid repeatedly locking immature baseline members, bound analytics database waits beneath the existing worker timeout, improve diagnosis without disclosing source data, and reduce write round-trips while preserving exact fact semantics.

**Non-Goals:** Change reminder dispatch, user/API behavior, source coverage, report semantics, retention windows, shared-pool sizing, or learning-source indexes. Do not infer the historical phase of warnings that were logged without phase data.

## Decisions

- Add one checkpoint row per captured source job, keyed by the existing job FK. A successful capture upserts `checked_at` in the same transaction as fact writes; failed/cancelled captures cannot advance it. The page query admits jobs with no row or a row at least six hours old. A late missed source is therefore recovered within six hours, while the existing source hook can capture it immediately. Retention removes checkpoints older than the existing 90-day analysis window. No checkpoint is a measured analytic fact.
- Add nullable `last_reconciled_at` to retained baseline membership. A D7-mature unobserved member remains immediately due; after its first successful observation, the same source history is revisited only every six hours. A successful no-change pass advances this operational timestamp without changing observed values or counters. The row lock rechecks due time so overlapping worker replicas do not both recompute it.
- Keep the process-local keyset cursor as a page traversal optimization. Checkpoints, rather than a shared global cursor, provide restart safety and avoid multi-replica cursor races. Unique source-stage keys remain the duplicate guard.
- Use analytics-local `statement_timeout=1500ms` and `lock_timeout=750ms` inside PostgreSQL transactions, beneath the existing two-second asyncio operation timeout. These limits apply only to optional analytics transactions; a timeout rolls back the transaction for a later retry. The shared pool and its normal checkout policy remain unchanged because production has no historical checkout-wait evidence.
- Measure explicit connection checkout, SQL duration/count and the current fixed phase through SQLAlchemy connection events plus bounded phase markers. Timeout logs report only fixed reason/phase names and integer timings; never SQL, parameters, exception text, account IDs, or job IDs. This improves future diagnosis but cannot reconstruct old warning phases.
- Buffer a single job's valid source facts, insert them in bounded multi-row chunks with the existing `(user_id,event_key)` conflict rule, then increment only buckets represented by returned newly inserted rows. Group monthly increments by `(month,stage,channel)` in the same transaction. The standalone client-open and reservation writers keep the existing single-fact path.
- Read frozen baseline membership fields in the bounded page and compute D7 maturity with the same Python `windows()`/`ZoneInfo` function used by observation. Only mature unobserved members or observed members whose six-hour recheck is due enter an owner-lock transaction; page traversal still advances over immature and not-yet-due rows.
- Keep source reads with different target-day and 24-hour/late-receipt windows separate where merging would change 512-row coverage limits or receipt cutoffs. Reuse the identical course-progress lookup within one capture; separately validate query counts for the remaining deliberately distinct reads.
- Do not add a `user_id + created_at` source index. Live plans and table size do not show a justified index change; the checkpoint's `checked_at` index exists only for bounded expiry cleanup.

## Risks / Trade-offs

- [Missed post-commit source waits for the next checkpoint window] → Existing hooks remain immediate; a missed source is retried within six hours and retains its original source timestamp.
- [First deployment has no checkpoint rows] → The first pass may replay current eligible jobs once; unique keys and returned-row-only aggregates make it safe. Exercise this full replay against isolated PostgreSQL before release.
- [Database timeouts increase deferred analytics retries] → Limits are analytics-only, statement/lock SQLSTATEs are recorded privately, transaction rollback is tested, and the two-second caller envelope remains unchanged.
- [Checkpoint retention/index add database storage] → One narrow row per eligible job is bounded to 90 days; production storage is checked after migration, and downgrade is additive-safe.
- [Historical timeout cause remains unknown] → Keep the confirmed mismatch and query/transaction work as root-cause contributors, and use phase telemetry plus the 72-hour production criteria after rollout to confirm remaining causes.

## Migration Plan

1. Apply the additive checkpoint table/index migration through the normal application migration path; do not run it directly against production during this code change.
2. Deploy with the existing default-false analysis switch and unchanged capture enablement. The first enabled pass creates checkpoints while idempotently replaying source facts.
3. If operational rollback is needed, disable the existing analysis switch and roll back application code; leave the empty/retained checkpoint table in place. Do not drop populated operational rows as part of rollback.

## Open Questions

None. The historical retained log set is incomplete by two supplied warnings, and cannot identify the phase of those warnings; this is a known evidence limit, not a design decision.
