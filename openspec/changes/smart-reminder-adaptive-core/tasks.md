# Tasks

Decision: Master Plan D38 (owner, 2026-12-14). Fixes NXT-016's in-between-day silence. A checkbox records verified local evidence only.

## 1. Implementation

- [ ] 1.1 `HabitCalibration.recent_study_days` and `prefer_recent` (validated, default off); approved preset `smart-habit-adaptive-v2`; tests: two days, changed routine, tie, scatter, thin cluster, validation, old calibrations unchanged.
- [ ] 1.2 Observed cadence without the gap wait; tests for every-second/third-day and twice-weekly learners and study today.

## 2. Acceptance

- [ ] 2.1 Smart suites on SQLite and PostgreSQL, widget and offline comparison, coverage checker, OpenSpec strict validation.
- [ ] 2.2 Pull request with required CI green.
