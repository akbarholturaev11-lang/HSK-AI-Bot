# Tasks

Implements D38 "right time" (catalog ALR-14 c, NXT-016 worker latency). Found by a read-only production check on 2026-12-14. A checkbox records verified local evidence only.

## 1. Implementation

- [x] 1.1 Due-first serving with a time budget in `SmartReminderRuntime._tick`; tests.
  Evidence (2026-12-14): `tests/test_smart_reminder_observed_rules.py::TelegramChecks` — `test_due_job_is_sent_without_waiting_for_the_round_robin_turn` (fails on `origin/main`: no send while the page serves other accounts) `test_a_spent_budget_starts_no_account_and_keeps_the_page_turn` and `test_accounts_the_budget_did_not_reach_keep_their_page_turn` (the cursor stops after the last served account, so the rest are next).

## 2. Acceptance

- [x] 2.1 Smart suites on SQLite and PostgreSQL, coverage checker, OpenSpec strict validation.
  Evidence: isolated worktree. SQLite: 893 passed; the one failure was `HostTests::test_timeout_and_parent_cancellation_release_the_tick`, whose blocking stub now sits on the due-first read, and the module then passes (19). PostgreSQL 15: all 43 modules pass. Coverage checker and OpenSpec strict pass.
- [ ] 2.2 Pull request with required CI green.
- [ ] 2.3 After deployment (read-only): Telegram send delay after the scheduled time, median and p90, over the same three-day window, compared with 40.6 / 68.6 minutes.
