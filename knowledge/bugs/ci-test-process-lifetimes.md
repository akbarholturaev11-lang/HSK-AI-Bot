# Smart storage CI process lifetime

- **Sabab:** run `48674991663` completed all 1,600 tests successfully in
  1,413 seconds (52 guarded skips), then the combined Python process failed
  to finish before the 45-minute job deadline. Cancellation followed the
  successful summary, not a failing test assertion. The exact retained
  worker/finalizer is not established by that log.
- **Fix:** retain all 46 original modules in the same order, but run each in
  its own ordinary unbuffered Python process. Each must pass and exit normally
  within six minutes; any nonzero exit stops the existing fail-fast shell.
  The overall 45-minute job budget, both database engines and every assertion
  remain. No forced-success exit, worker daemon override, dependency downgrade,
  retry or production behavior is introduced.
- **Risk:** module import overhead increases. Cross-module mutable test state
  is no longer shared; tests still use their actual isolated schemas and
  explicit fixtures. A module that leaks a worker fails with its own visible
  test context instead of holding a completed 1,600-test process indefinitely.
- **Prevention:** compare the original/new module lists exactly and preserve
  normal process exit as part of CI success. Local diagnostic runs establish
  that the full SQLite/default suite exits with only the main thread; focused
  observer and terminal auth/notification groups also exit cleanly with real
  owned PostgreSQL. These do not certify every PostgreSQL module or a new CI
  pass; the full module-isolated candidate run is the required evidence.

Analytics/Monitoring Impact: CI process isolation only; no event, aggregate,
identity, payment, lesson result or runtime monitoring behavior changes.
