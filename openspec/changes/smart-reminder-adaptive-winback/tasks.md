# Tasks

Decision: Master Plan D37 (owner, 2026-12-13). Catalog: ALR-12 phase 1. A checkbox records verified local evidence only.

## 1. Server

- [x] 1.1 `smart_reminder_messages.py`: study days loader, `rhythm()`, `slipping` and `habit` pools and precedence; tests for every boundary, owner scope, the 28-day bound and stored-key reuse.
  Evidence (2026-12-13): `tests/test_smart_reminder_messages.py` — rhythm boundaries (drop of 2 vs 1, two-week drop, regular, intermittent, new, lapsed, 28-day bound, future days), precedence matrix (streak at risk, due words, no Practice channel, unchanged D33/D36 cases), study-day loader (owner scope, learning types only, positive XP, one day counted once) and an end-to-end stored `slipping` key.
- [x] 1.2 UZ/RU/TJ copy `smart.msg.slipping.v1–v6`, `smart.msg.habit.v1–v8`; catalog tests and size pin; regenerate and check catalogs.
  Evidence: 28 keys per language; catalog runtime tests (complete, unique, `{lesson}` only, length limits, no markup); size pin 177; catalogs `--check`. Copy is the agent's draft and awaits the owner's language review.

## 2. Acceptance

- [x] 2.1 Smart suites on SQLite and PostgreSQL, Admin notification tests, i18n guards, coverage checker, OpenSpec strict validation.
  Evidence: SQLite 973 Smart/notification/PWA tests; PostgreSQL 15 all 42 `tests/test_smart_reminder_*.py` modules (fresh `smart_reminder_qa_*` database each); SW and navigation-preload tests; i18n baseline guard and 592 i18n tests; coverage checker (pull_request mode); OpenSpec 2.0.0 strict.
- [ ] 2.2 Pull request with required CI green.

## 3. Follow-ups (not this change)

- ALR-12b: situation dimension in the anonymous monthly Smart aggregate (migration, analysis writer, 12-month retention, backfill from 90-day raw facts) and the Admin Smart table by situation; then compare verified study after `slipping`/`habit` with `comeback`/`daily`.
- ALR-12 phase 2: second same-day contact for slipping learners (owner approves numbers after ALR-12b data).
- Android: worried panda art for `slipping` with the next APK (D28).
