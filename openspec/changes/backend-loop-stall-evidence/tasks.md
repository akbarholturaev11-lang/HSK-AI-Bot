# Tasks

NXT-017, owner authorized on 2026-12-14 (audit + evidence-based fix). A checkbox records verified evidence only.

## 1. Audit (read-only, done 2026-12-14)

- [x] 1.1 Production logs from 12-07 to 12-14: 15 Smart capture timeouts at COMMIT (SQL 7–66 ms, pool 3–8 ms, lock 2.8–11.3 s); one new-connection timeout (12-12 20:47).
- [x] 1.2 Postgres: checkpoints every 5 minutes with sync ≤ 0.6 s; `synchronous_commit=on`, `track_wal_io_timing=off`, `log_min_duration_statement=-1`. Service metrics over 7 days: app CPU average 0.03 / max 0.07 vCPU, DB CPU about 0.01, disk 0.51 of 1 GB.
- [x] 1.3 12-14 00:40:33 and 06:09:56: timeout and an unrelated scheduler line logged in the same microsecond (sign of a frozen loop or process; not yet proof).

## 2. Measurement

- [x] 2.1 Event-loop watchdog with code-location stacks, rate limit and kill switch; lifespan wiring.
  Evidence: `tests/test_loop_watchdog.py` (real `time.sleep` stall is named with file and function, no argument values, source text or host paths; responsive loop silent; rate limit; invalid thresholds refused), passes three runs in a row; lifespan and Smart runtime tests pass.
- [x] 2.2 Pull request with required CI green; deploy.
  Evidence: PR #429 merged as `8bab4ae49`; production deploy 2026-12-14 11:21 UTC, `/health` 200.
- [x] 2.3 After the next capture timeouts, read-only: classify each by the table in design.md and record the cause or `unknown`.
  Evidence (read-only, 2026-12-14 11:22–14:30 UTC):
  - One capture timeout, at 12:55:29 (`reconciliation_capture`, failure at COMMIT; SQL 38 ms over 21 statements, pool 6 ms, elapsed 7.2 s). The watchdog logged **no** stall in that window (design row 3).
  - An unrelated scheduler line (`MotivationReminderService funnel`) was logged 0.12 ms after it. Two coroutines resuming together while the loop was not stalled points to both waiting on the database.
  - No Postgres checkpoint was running (12:52:36–12:53:25 and 12:57:36–12:58:20).
  - Since 12-07, all 16 timeouts (15 in the audit plus this one) failed at COMMIT, never during their statements (statements take about 38 ms, a COMMIT round trip a few ms). A random process pause would land mostly in statements.
  - Classification: **COMMIT latency on the database side (most likely WAL flush), not the event loop.** Server-side proof needs `log_min_duration_statement` / `track_wal_io_timing` (owner decision, design row 3). One watchdog-covered sample; a process pause cannot be fully excluded, because the watchdog thread and the loop race on resume.
  - Separate real loop stall: 13:35:37, 1233 ms. The stack is the module body of `google/genai/types.py`, imported lazily on first voice use (design row 1).

## 3. Fix (after 2.3)

- [x] 3.1 Narrow fix for the proven loop stall (row 1): the Gemini SDK is imported in a worker thread at startup (`app/services/provider_sdk_preload.py`, kill switch `PROVIDER_SDK_PRELOAD_ENABLED`); the lazy import at the call sites stays the fallback.
  Evidence: `tests/test_provider_sdk_preload.py` checks that it runs once, off the loop thread; that the kill switch and non-boolean values skip it; and that an unavailable SDK logs a warning and keeps the fallback. A mutation that runs it on the loop fails the test. Lifespan suites pass.
- [ ] 3.2 After deploy: no `google/genai` frames in `Event loop stalled` lines for 72 h.
- [ ] 3.3 COMMIT latency (row 3): owner decision on a bounded `log_min_duration_statement` (COMMIT ≥ 1 s) and `track_wal_io_timing` window. Alternatively, per transaction, `synchronous_commit = off` for the replay-safe Smart analysis writes only. Compare timeouts over 72 h before and after.
