# Tasks

Decision: Master Plan D37 (owner, 2026-12-13). Catalog: ALR-12 phase 1. A checkbox records verified local evidence only.

## 1. Server

- [ ] 1.1 `smart_reminder_messages.py`: study days loader, `rhythm()`, `slipping` and `habit` pools and precedence; tests for every boundary, owner scope, the 28-day bound and stored-key reuse.
- [ ] 1.2 UZ/RU/TJ copy `smart.msg.slipping.v1–v6`, `smart.msg.habit.v1–v8`; catalog tests and size pin; regenerate and check catalogs.
- [ ] 1.3 Smart readout by situation in `read_notices`; SQLite and PostgreSQL tests (started attempts only, custom text row, other accounts' and older jobs excluded, observation off).

## 2. Admin PWA

- [ ] 2.1 Compact table in the Smart drawer with UZ/RU/TJ labels; browser check at 390/1440 px.

## 3. Acceptance

- [ ] 3.1 Smart suites on SQLite and PostgreSQL, Admin notification tests, i18n guards, coverage checker, OpenSpec strict validation.
- [ ] 3.2 Pull request with required CI green.
- [ ] 3.3 After two weeks in production: compare verified study after `slipping`/`habit` with `comeback`/`daily`; owner decides phase 2 numbers.
