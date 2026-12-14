# Tasks

NXT-017, owner authorized on 2026-12-14 (audit + evidence-based fix). A checkbox records verified evidence only.

## 1. Audit (read-only, done 2026-12-14)

- [x] 1.1 Production logs from 12-07 to 12-14: 15 Smart capture timeouts at COMMIT (SQL 7–66 ms, pool 3–8 ms, lock 2.8–11.3 s); one new-connection timeout (12-12 20:47).
- [x] 1.2 Postgres: checkpoints every 5 minutes with sync ≤ 0.6 s; `synchronous_commit=on`, `track_wal_io_timing=off`, `log_min_duration_statement=-1`. Service metrics over 7 days: app CPU average 0.03 / max 0.07 vCPU, DB CPU about 0.01, disk 0.51 of 1 GB.
- [x] 1.3 12-14 00:40:33 and 06:09:56: timeout and an unrelated scheduler line logged in the same microsecond (sign of a frozen loop or process; not yet proof).

## 2. Measurement

- [x] 2.1 Event-loop watchdog with code-location stacks, rate limit and kill switch; lifespan wiring.
  Evidence: `tests/test_loop_watchdog.py` (real `time.sleep` stall is named with file and function, no argument values, source text or host paths; responsive loop silent; rate limit; invalid thresholds refused), passes three runs in a row; lifespan and Smart runtime tests pass.
- [ ] 2.2 Pull request with required CI green; deploy.
- [ ] 2.3 After the next capture timeouts, read-only: classify each by the table in design.md and record the cause or `unknown`.

## 3. Fix (after 2.3)

- [ ] 3.1 Narrow fix for the proven cause, with the same 72-hour before/after comparison of timeouts.
