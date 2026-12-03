# Spec Delta

## Purpose

Defines durable, bounded recovery for optional Smart reminder analytics and privacy-safe diagnostics for its background database work.

## ADDED Requirements

### Requirement: Reconciliation checkpoints preserve retryable source coverage

The system MUST record a source job's successful reconciliation checkpoint atomically with its derived facts and MUST make it eligible for another reconciliation no later than six hours later. A failed or cancelled capture MUST leave the checkpoint unchanged.

#### Scenario: Completed capture survives worker restart
- **WHEN** a source job's capture transaction commits and the worker restarts before its next pass
- **THEN** the job remains skipped until its six-hour recheck is due, without duplicating raw facts or monthly counts

#### Scenario: Failed capture is retried
- **WHEN** a source job's capture transaction times out, is cancelled, or fails before commit
- **THEN** no checkpoint is committed and a later reconciliation pass can retry the durable source

#### Scenario: Late source is recovered
- **WHEN** a relevant source update commits after a job checkpoint and its post-commit observation is missed
- **THEN** reconciliation revisits that job within six hours and retains the original source time and existing deduplication rules

### Requirement: Analytics timeout diagnostics are phase-specific and private

On an analytics operation timeout or database lock/statement timeout, the system MUST log the operation phase, elapsed time, connection checkout wait, SQL duration, held-owner-lock duration, statement count, and a fixed reason category without logging SQL text, parameters, user/job identifiers, or exception contents. Successful operations MUST emit a content-free timing record only when elapsed time is at least 750 ms, pool wait at least 100 ms, or held-owner-lock time at least 500 ms.

#### Scenario: Database timeout is diagnosable
- **WHEN** an analytics statement or lock exceeds its analytics-only PostgreSQL limit
- **THEN** the warning identifies statement timeout or lock wait and the phase that was running

#### Scenario: Python operation timeout is diagnosable
- **WHEN** the existing bounded analytics operation timeout expires during connection checkout, source reads, fact writes, or commit
- **THEN** the warning identifies that phase and its sanitized duration counters

#### Scenario: Diagnostic content is reviewed
- **WHEN** the warning is emitted for any source owner or job
- **THEN** no source SQL, SQL values, account/job identifiers, or raw database exception text is present

### Requirement: Baseline observations do not repeatedly reread unchanged history

The system MUST observe mature unobserved members at their frozen local-calendar D7 boundary and MUST defer successful-member source-history rechecks until at least six hours after the last successful check. Advancing a no-change recheck MUST NOT alter observed values, cohort counters, or the original `observed_at` time.

#### Scenario: Immature member is not locked
- **WHEN** a member's frozen local D7 window has not ended
- **THEN** bounded page traversal advances without opening the per-owner observation transaction

#### Scenario: Observed member is not yet due
- **WHEN** an observed member's last successful check is less than six hours old
- **THEN** the worker skips source-history queries and leaves all outcome and aggregate values unchanged

#### Scenario: Late learning arrives after observation
- **WHEN** additional verified learning evidence is present at a due six-hour recheck
- **THEN** the existing monotonic lower-bound rules update only supported values and preserve the original observation time
