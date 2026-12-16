# Tasks

Decision: Master Plan D38 (owner, 2026-12-14). Fixes NXT-016's in-between-day silence. A checkbox records verified local evidence only.

## 1. Implementation

- [x] 1.1 `HabitCalibration.recent_study_days` and `prefer_recent` (validated, default off); approved preset `smart-habit-adaptive-v2`; tests: two days, changed routine, tie, scatter, thin cluster, validation, old calibrations unchanged.
  Evidence (2026-12-14): `tests/test_smart_reminder_policy.py` D38 cases — one day keeps the saved time, two days within 60 minutes give a provisional habit, two far-apart days do not; a routine moves after four of the latest seven study days, not after three; a tie takes the newest cluster; scattered and thin clusters fall back; field validation; older explicit calibrations (`SIMULATION`) unchanged. Widget and offline tests now read the preset version.
- [x] 1.2 Observed cadence without the gap wait; tests for every-second/third-day and twice-weekly learners and study today.
  Evidence: `tests/test_smart_reminder_observed_rules.py` — twice-weekly and every-third-day learners are eligible the day after study (gap still reported); study today keeps `personal_cadence_cooldown`; D32 daily-break, weekly budget, same-day and guard tests unchanged.

## 2. Acceptance

- [x] 2.1 Smart suites on SQLite and PostgreSQL, widget and offline comparison, coverage checker, OpenSpec strict validation.
  Evidence: SQLite 1000 Smart/notification/widget/PWA tests; PostgreSQL 15 all 42 `tests/test_smart_reminder_*.py` modules (fresh `smart_reminder_qa_*` database each); coverage checker (pull_request mode); OpenSpec 2.0.0 strict.
- [ ] 2.2 Pull request with required CI green.
