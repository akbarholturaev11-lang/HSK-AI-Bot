# Tasks

Decision: Master Plan D38 (owner, 2026-12-14). A checkbox records verified local evidence only.

## 1. Implementation

- [x] 1.1 Remove the legacy daily course reminder, the evening goal/streak, unfinished-lesson and D1 recovery reminders, and the Android study wake (and its flag); keep rating, weekly report and transactional notices.
  Evidence (2026-12-14): scheduler calls removed; `CourseReminderService` keeps the weekly report only; `MotivationReminderService` sends the rating message only (1060 → 392 lines); `send_due_study` and `ANDROID_PUSH_STUDY_ENABLED` removed; D1 constants kept for the 48-hour read.
- [x] 1.2 Zero admission drain; Admin template list limited to rating and Smart.
  Evidence: `LEGACY_DRAIN = 0`; `TEMPLATE_KEYS = (rating_overtaken, smart_study)`; stale i18n map classification removed (78 maps).
- [x] 1.3 Tests: removal checks, rating-only motivation run, day-one admission, veto still enforced where used, Admin list, Admin e2e editor on the rating template.
  Evidence: removal checks (course, Android); rating-only motivation run reads two queries and sends nothing; the evening run sends no study message to held or unheld learners; rollout admits on the next pass; a missing review plans only after admission reviews it; Android OFF / OS denial veto checked directly; Admin lists two templates; Admin e2e editor uses the rating template.

## 2. Acceptance

- [x] 2.1 Smart, motivation, Android push, Admin notification and scheduler suites on SQLite and PostgreSQL; coverage checker; OpenSpec strict validation.
  Evidence: after merging main (with D38 core): SQLite 958 Smart/motivation/Android/scheduler/Admin/i18n tests; PostgreSQL 15 all 47 modules (one timing-sensitive `analysis_diagnostics` run failed once under load and passed on two fresh reruns; this change touches neither that module nor analysis code); full SQLite unit suite before the merge: 5941 passed, failures only the two known main baselines plus two fixed here; coverage checker; OpenSpec 2.0.0 strict.
- [ ] 2.2 Pull request with required CI green, after `smart-reminder-adaptive-core`.
