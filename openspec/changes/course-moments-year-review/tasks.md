# Tasks

ALR-19. Owner brief 2026-12-15. A checkbox records verified local evidence only.

## 1. Server

- [x] 1.1 `course_year_review.py`: facts, window, persona, home offer; `course_moments` year key, cards and acknowledgement; three read-only endpoints; course home moment on Telegram, desktop and Android maps.
  Evidence (2026-12-15): `tests/test_course_year_review.py` (pure rules, Telegram route, SQLite and PostgreSQL checks), `tests/test_android_course_api.py::test_year_review_is_the_learners_own_and_read_only`, `tests/test_pwa_browser_auth.py::test_pwa_year_review_is_the_verified_owners_and_read_only` and `tests/test_android_daily_goal_sync.py`.
  - SQLite, together with `test_course_moments*`, `test_miniapp_preferences_api`, `test_desktop_course_api`, `test_iphone_pwa_navigation_contract` and `test_i18n_miniapp_inline_adoption`: 330 passed, 11 skipped.
  - PostgreSQL (scratch database on 127.0.0.1:55439): 330 passed.
- [x] 1.2 Monitoring routes and analytics registry.
  Evidence: `scripts/check_analytics_coverage.py --mode pull_request`: valid. `tests/test_analytics_coverage_contract.py` and `tests/test_monitoring_coverage_contract.py`: 50 passed, 1 skipped.

## 2. Telegram Mini App + iPhone PWA

- [x] 2.1 `course-moments.js`: story cards, pager, tap and swipe, reveal, persona, share tiles, share per card, once-only reports; PWA path mapping in `course-v3.html`; module version token and reviewed baseline refreshed.
  Evidence (2026-12-15):
  - `node --check` passes.
  - `tests/test_course_year_review_cards.py` (exact copy in three languages, zero cards skipped, Russian plurals, share text, PWA path mapping): 5 passed.
  - A scratch jsdom run of the shipped module (not committed) walked intro → facts → reveal (no button) → swipe up → persona → share tiles → done, and reported `shown/intro`, `share/days` and `done/share`. The story did not replay.
  - `i18n_build_all_catalogs.py --check`: 0 stale. The `course-v3.html` line count is unchanged (11345).
- [ ] 2.2 Browser checks: the year story in the Telegram host and the PWA (Chromium and WebKit) in UZ/RU/TJ; screenshots.

## 3. Android

- [x] 3.1 `YearReviewPlan`, `YearReviewScreen`, `YearReviewRepository`, DTOs, course home wiring, strings in three languages.
  Evidence: the Android CI Python checks all pass, run from `android/`: `check_interface_fakes`, `check_named_arguments`, `check_flavor_parity`, `check_play_release_contract`, `check_strings_translated`, `check_palette_matches_miniapp`, `check_stroke_assets`, `check_dictionary_assets`, `check_unresolved_references`, plus `sync_profile_avatar_drawables.mjs --check`.
- [ ] 3.2 JVM test `YearReviewPlanTest` and direct-flavour UI test `YearReviewScreenTest` (written, not run); `assembleDirectDebug`; emulator screenshots.

## Follow-up fixes

- [x] Full unit suite on the T3 branch (6f8b293d, scratch worktree): 6054 passed, 1123 skipped, 19 failed. Fixed here: the HSK 3.0 map test compiled the map body without its new moment helper (`NameError`), the year copy had no canonical Android source, and the RU intro has no year while UZ/TJ had a `%1$d` slot (the catalog's placeholder check refused it). Fixed on T1 and merged: `course-moments.js` answered 404. Fixed on T2 and merged: `moments.xml` had no canonical source. Left: 14 `tests/test_native_account_rehearsal.py` failures and `test_pwa_course_runtime::test_changed_anchor_preserves_the_working_inline_fallback`, all present at the merge base.
- [x] The intro is now `{year}-yil natijalaringizni ko'ring!` / «Оцените свой прогресс за год!» / `Натиҷаҳои соли {year}-ро бинед!` with `formatted="false"` in all three, and `YearReviewScreen` puts the year in for the token, so the plan copy stays word for word. The map's moment helper returns the current moment when no local date is known.
  Evidence (2026-12-15): `i18n_build_all_catalogs.py --check`: 0 stale (69 Android files, 91 artifacts); the i18n, HSK 3.0 map, asset, coverage contract and year review tests: 97 passed, 8 skipped; analytics check valid.

## Follow-up fixes

2026-12-15: Android lint on CI (lintPlayDebug) failed with ImpliedQuantity on the four Russian tile-label plurals, which carry no %d because the number is drawn above them. They now carry tools:ignore="ImpliedQuantity" with a comment (8fe49c78).

## Blocked

- 2.2: Playwright browsers cannot be downloaded in the executor's environment (pending local run).
- 3.2: the Android SDK and Gradle dependencies cannot be downloaded in the executor's environment (pending local run).

## What to run locally

From the repository root, with Playwright browsers installed (`python -m playwright install chromium webkit`):

```
python -m pytest tests/test_course_year_review.py tests/test_course_year_review_cards.py tests/test_android_course_api.py tests/test_pwa_browser_auth.py -q
```

Browser check, by hand or with a small e2e: give a test learner 3 or more active days in 2026, set the date between Dec 20 and Jan 10, and open the course home in the Telegram host and the PWA (Chromium and WebKit). Walk the story to the end in UZ, RU and TJ. Then reload and check that it does not show again.

From `android/`:

```
./gradlew :app:testDirectDebugUnitTest :app:testPlayDebugUnitTest --tests 'com.pomp.hskai.feature.moments.*'
./gradlew :app:lintDirectDebug :app:lintPlayDebug :app:assembleDirectDebug
./gradlew :app:connectedDirectDebugAndroidTest -Pandroid.testInstrumentationRunnerArguments.class=com.pomp.hskai.feature.moments.YearReviewScreenTest
```

Screenshots: the intro, a fact card, the reveal, the persona and the share card in Uzbek (Telegram host, PWA and Android), plus the days card in Russian and Tajik. Save them under `/mnt/project-files/hsk-ai/emotional-moments/t3/`.

## 4. Acceptance

- [ ] 4.1 Required CI; owner review of the cards and copy; deploy before 2026-12-20.
