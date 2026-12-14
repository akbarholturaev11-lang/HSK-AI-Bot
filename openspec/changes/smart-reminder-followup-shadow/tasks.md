# Tasks

Master Plan D39 (owner, 2026-12-14). Catalog ALR-12 phase 2. A checkbox records verified local evidence only.

## 1. Shadow

- [x] 1.1 Decision rules with the owner numbers; tests for every boundary.
  Evidence (2026-12-14): `tests/test_smart_reminder_followup.py` — due 21:59 is a candidate and 22:00 is too late; studied; 2 versus 3 ignored days; OFF, pause and quiet hours (including over midnight); local day end.
- [x] 1.2 Observer, migration `0169`, flag, lifespan; real-table tests.
  Evidence: `tests/test_smart_reminder_analysis.py::*::test_d39_*` — one candidate fact at contact + 3 h, a second tick adds nothing, jobs and attempts unchanged (nothing sent), monthly total present, populated downgrade refuses; no decision before 3 h or for non-slipping copy; study 40 minutes after the contact yields `studied_since_contact`. QA bootstrap head `0169`; lifespan tests.

## 2. Acceptance

- [ ] 2.1 Smart suites on SQLite and PostgreSQL, coverage checker, OpenSpec strict validation.
- [ ] 2.2 Pull request with required CI green (after ALR-12b, which adds `0168`).
- [ ] 2.3 After about two weeks (read-only): daily candidates and suppression reasons, compared with the ALR-12b readout for `slipping`; owner go/no-go for the delivery change.

## 3. Delivery (separate change, not this one)

- [ ] 3.1 Second study job per day for candidates only, behind its own flag; D03/D31 wording updated by the owner; opt-out, block and ignored-day back-off preserved.
