# Tasks

Decision: Master Plan D37 (owner, 2026-12-13). Catalog: ALR-12 phase 1. A checkbox records verified local evidence only.

## 1. Server

- [ ] 1.1 `smart_reminder_messages.py`: study days loader, `rhythm()`, `slipping` and `habit` pools and precedence; tests for every boundary, owner scope, the 28-day bound and stored-key reuse.
- [ ] 1.2 UZ/RU/TJ copy `smart.msg.slipping.v1–v6`, `smart.msg.habit.v1–v8`; catalog tests and size pin; regenerate and check catalogs.

## 2. Acceptance

- [ ] 2.1 Smart suites on SQLite and PostgreSQL, Admin notification tests, i18n guards, coverage checker, OpenSpec strict validation.
- [ ] 2.2 Pull request with required CI green.

## 3. Follow-ups (not this change)

- ALR-12b: situation dimension in the anonymous monthly Smart aggregate (migration, analysis writer, 12-month retention, backfill from 90-day raw facts) and the Admin Smart table by situation; then compare verified study after `slipping`/`habit` with `comeback`/`daily`.
- ALR-12 phase 2: second same-day contact for slipping learners (owner approves numbers after ALR-12b data).
- Android: worried panda art for `slipping` with the next APK (D28).
