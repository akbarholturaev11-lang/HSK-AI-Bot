# Tasks

Implements Master Plan D25/D32/D38 (no new decision). Found by a read-only production check on 2026-12-14 (catalog ALR-14). A checkbox records verified local evidence only.

## 1. Implementation

- [x] 1.1 Cadence: policy coverage limits refuse only outside observed mode; tests for observed mode, same-day study, missing observed evidence and strict calibration.
  Evidence (2026-12-14): `tests/test_smart_reminder_observed_rules.py::ProfileTests::test_uncorroborated_history_never_silences_observed_reminders` (partial, mixed and over-limit policy limits are eligible in observed mode; study today keeps `personal_cadence_cooldown`; without observed evidence and under the strict QA calibration the refusal stays) and `TelegramChecks::test_voice_and_other_level_history_do_not_silence_the_reminder` (real persisted voice, mistake-review and other-level lesson XP through the registered runtime: planned, then one Telegram send). Both fail on `origin/main` with `cadence_source_coverage_limited`.
- [x] 1.2 Habit time: partial-evidence limits no longer stop adaptation; truncated/unknown windows still do.
  Evidence: `tests/test_smart_reminder_policy.py` — `test_partial_evidence_still_adapts_from_corroborated_days` (same time and reason as without limits) and `test_truncated_or_unknown_history_prevents_adaptation` (over-limit, unknown calendar and a mix keep the saved time); offline tests unchanged.

## 2. Acceptance

- [x] 2.1 Smart suites on SQLite and PostgreSQL, Admin notification tests, coverage checker, OpenSpec strict validation.
  Evidence: isolated worktree `d7143a2ff`. SQLite: 884 passed; 3 date-boundary failures at 00:00 UTC pass on rerun. PostgreSQL 15: all 44 modules pass, each on a fresh database. Coverage checker and OpenSpec strict pass. CI fix in the same PR: the rollout test fixture is closed on skip.
- [ ] 2.2 Pull request with required CI green.
- [ ] 2.3 After deployment: the daily count of `cadence_source_coverage_limited` cancellations falls and Smart sends to those accounts (read-only production check).
