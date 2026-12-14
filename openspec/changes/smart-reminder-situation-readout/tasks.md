# Tasks

Catalog ALR-12b (D37). A checkbox records verified local evidence only.

## 1. Implementation

- [x] 1.1 Model, migration `0168` with backfill and guarded downgrade, writer, retention; `situation_of`.
  Evidence (2026-12-14): `tests/test_smart_reminder_analysis.py` — `test_alr12b_delivered_attempts_are_split_by_copy_situation_only` (PWA `slipping.v2`: one provider-accepted bucket; reserved/in_flight are not split; totals unchanged; replay adds nothing), `test_alr12b_custom_or_unknown_copy_is_counted_as_none`, `test_alr12b_backfill_rebuilds_the_writer_buckets_and_populated_downgrade_refuses`, `test_alr12b_situation_buckets_expire_with_the_monthly_totals`; `test_smart_reminder_messages.py::SituationContractTests` (situations equal `none` plus the message pools); QA bootstrap head and deferred tables.
- [x] 1.2 Admin readout and table (UZ/RU/TJ).
  Evidence: `tests/test_admin_pwa_notifications.py` (delivered = accepted + posted across channels, current month only, missing stays null, order) and `tests/e2e/admin_pwa_smart_browser.py` (table rows and share at 1440/390 px in UZ/RU/TJ).

## 2. Acceptance

- [ ] 2.1 Smart suites on SQLite and PostgreSQL, catalogs, coverage checker, OpenSpec strict validation.
- [ ] 2.2 Pull request with required CI green; deploy runs migration `0168` and the backfill.
- [ ] 2.3 After deploy (read-only): the readout's December rows match a direct count of raw facts joined to job keys.
