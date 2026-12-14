# Tasks

ALR-16b. Owner brief 2026-12-15. A checkbox records verified local evidence only.

## 1. Telegram Mini App + iPhone PWA

- [x] 1.1 `course-moments.js`: `daily(next, streak)` with the shared lit sequence, count roll, plural label, day lines, week, share and the day-1 / later button; one hook line in `course-v3.html`; fallback copy d3/d14 in the inline map and UZ/RU/TJ catalogs.
  Evidence (2026-12-15): `node --check` passes. A scratch jsdom run of the shipped module (not committed) showed, for UZ/RU/TJ and days 1, 2, 3, 6, 7, 8, 12, 21 and 22: the roll values, label, line and button from the plan, 4 checked days from the server week (1 with no real week), no preferences call, and `openCheckpointNext` for the checkpoint path.
- [x] 1.2 Unit test `tests/test_course_moments_daily.py` (lines, rotation, Russian plural, share placeholders, hook and fallback copy).
  Evidence: passes, with `test_iphone_pwa_asset_versions.py`, the i18n suite (`test_i18n*.py`) and `test_course_moments.py`. `i18n_build_all_catalogs.py --check`: 0 stale; `i18n_baseline_guard.py`: 0 blockers. The `course-v3.html` line count is unchanged, so no re-anchoring was needed. The copy1 hashes in `miniapp_inline_map_migration.json` were updated for the new d3/d14 values.
- [ ] 1.3 Browser checks: `tests/e2e/test_lesson_streak_celebration.py` (rewritten: day 6, checkpoint, days 1/2/6/7/8/21 in UZ/RU/TJ, no real week, already counted) and the PWA lesson-completion case in `tests/e2e/test_pwa_course_moments.py` (Chromium and WebKit); screenshots.

- [x] 1.4 Full unit suite on this branch (scratch worktree at `c1ba0daa`, SQLite, Python 3.12): 6022 passed, 1115 skipped, 16 failed.
  Evidence (2026-12-15): `test_pwa_course_runtime::test_changed_anchor_preserves_the_working_inline_fallback` is the known baseline failure. The other 15 are in `tests/test_native_account_rehearsal.py`. They fail the same way on the merge-base `b5199c29` without this change: 14 failed, 12 passed, `UnboundLocalError` at line 64, where a set comprehension's `table` shadows the module's `table()` under Python 3.12's inlined comprehensions. They are not caused by this change.

## Follow-up fixes

- [x] The course asset route did not list `course-moments.js`, so `/course_v3_data/course-moments.js` answered 404 and the moment module never loaded. It is now in the route's allow list (`app/main.py`).
  Evidence (2026-12-15): found by the T3 full unit suite (`tests/test_telegram_sdk_asset.py::test_html_course_scripts_and_stylesheets_are_served_by_real_routes`); after the fix that test passes (4 passed, 50 subtests) and `check_analytics_coverage.py --mode pull_request` is valid.

## Follow-up fixes

2026-12-15: GitHub's postgres-locks-and-migrations job failed on the migration rehearsal (`test_empty_qa_table_selection_runs_real_0103_through_reviewed_head_ddl`): it builds the latest metadata, then replays the migrations, so 0170 hit an existing `moment_state` column. 0170 (from the plan PR #436) now skips the column when it already exists, like 0154 and 0171. Before: 1 failed on scratch PostgreSQL 127.0.0.1:55439; after: passed, and `tests/test_admin_pwa_postgres.py` with the moment tests: 48 passed.

## Blocked

- 1.3: Playwright browsers cannot be downloaded in the executor's environment (the download hosts are not allowed by its network settings). The tests are written but were not run (pending local run); the owner will run them locally over the whole stack at the end.

## What to run locally

From the repository root, with Playwright browsers installed (`python -m playwright install chromium webkit`):

```
python -m pytest tests/e2e/test_lesson_streak_celebration.py -q
python -m pytest tests/e2e/test_pwa_course_moments.py -q
PWA_E2E_ENGINE=webkit python -m pytest tests/e2e/test_pwa_course_moments.py -q
python -m pytest tests/test_course_moments_daily.py tests/test_course_moments.py -q
```

Screenshots: the daily moment on day 6 in Uzbek (Telegram host and PWA), plus day 6 in Russian and day 2 in Tajik. Save them under `/mnt/project-files/hsk-ai/emotional-moments/t1/`.

## 2. Android

- [ ] 2.1 Same daily screen in the APK (T2, `course-moments-android-parity`).

## 3. Acceptance

- [ ] 3.1 Required CI; owner review of the screens and copy; deploy.
