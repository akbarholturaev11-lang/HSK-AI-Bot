# Proposal

## Why

NXT-017 (owner authorized on 2026-12-14: a read-only audit, then a narrow fix backed by evidence). The audit used production logs from 2026-12-07 to 12-14 and found:

- **15 Smart analysis capture timeouts.** All have the same shape: `failure_phase=commit`, SQL 7–66 ms in total, pool wait 3–8 ms, owner lock held 2.8–11.3 s. The time is lost between the last statement and the end of the COMMIT, not in SQL or in the pool.
- **The database disk is not the cause.** Postgres checkpoints run every 5 minutes, with sync times of 5–600 ms.
- **The database server is idle.** App CPU averages 0.03 vCPU, max 0.07 of 8. Postgres CPU is about 0.01. Memory is far below its limit. Disk is 0.51 of 1 GB.
- **One 10-second wait for a new connection**, on 12-12 at 20:47 (`pool._invoke_creator`), not pool exhaustion.
- **A sign that the process itself froze.** On 12-14, two of the timeouts (00:40:33 and 06:09:56) were logged in the same microsecond as an unrelated scheduler line (`MotivationReminderService funnel`). Two independent coroutines resuming together fits a frozen event loop or process better than a slow database commit.

The database cannot tell the two cases apart. `track_wal_io_timing` is off and `log_min_duration_statement` is −1, so no server-side commit latency exists. NXT-017 says not to raise pools or timeouts blindly, and to propose a measurement without personal data when evidence is missing.

## What Changes

- `app/services/monitoring/loop_watchdog.py`: an asyncio heartbeat (100 ms) and a daemon thread.
  - When the heartbeat is more than 1 s old, the thread logs the event-loop thread's stack once. Each frame is relative file, line and function name only: no locals, arguments or source text.
  - When the loop runs again, it logs the stall length. At most 30 reports per hour.
- Started first in the app lifespan, stopped on shutdown. Kill switch: `EVENT_LOOP_WATCHDOG_ENABLED` (default on).
- No change to pools, timeouts, Smart behavior or the database.

## Capabilities

### New Capabilities

- `backend-loop-stall-evidence`: production evidence for event-loop stalls.

### Modified Capabilities

None.

## Impact

- Backend only. Cost: one sleeping task and one thread waking every 100 ms.
- Rollback: set `EVENT_LOOP_WATCHDOG_ENABLED=false`, or revert.
