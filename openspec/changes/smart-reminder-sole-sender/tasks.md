# Tasks

Decision: Master Plan D38 (owner, 2026-12-14). A checkbox records verified local evidence only.

## 1. Implementation

- [ ] 1.1 Remove the legacy daily course reminder, the evening goal/streak, unfinished-lesson and D1 recovery reminders, and the Android study wake (and its flag); keep rating, weekly report and transactional notices.
- [ ] 1.2 Zero admission drain; Admin template list limited to rating and Smart.
- [ ] 1.3 Tests: removal checks, rating-only motivation run, day-one admission, veto still enforced where used, Admin list, Admin e2e editor on the rating template.

## 2. Acceptance

- [ ] 2.1 Smart, motivation, Android push, Admin notification and scheduler suites on SQLite and PostgreSQL; coverage checker; OpenSpec strict validation.
- [ ] 2.2 Pull request with required CI green, after `smart-reminder-adaptive-core`.
