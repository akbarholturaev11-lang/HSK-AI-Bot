# Tasks

Decision: Master Plan D34 (owner, 2026-12-13). Catalog: ALR-04. A checkbox records verified local evidence only.

## 1. Server

- [x] 1.1 `smart_reminder_messages.py`: due-word fact, `review` situation and pool, `allow_review`, `opens_practice`; tests for precedence, threshold, local day, cap, stored-key reuse and the old-APK fallback.
  Evidence (2026-12-13): `tests/test_smart_reminder_messages.py` — precedence and threshold matrix, `allow_review=False`, only `review.*` opens Practice, distinct due words on the local day across skills, owner scope, the cap, stored key with count, old-APK and stale-key fallbacks, inbox feed re-render.
- [x] 1.2 UZ/RU/TJ copy `smart.msg.review.v1–v6` and `reminder.reviewWords`; catalog tests allow `{words}` for review keys only; regenerate and check catalogs.
  Evidence: 13 keys per language; `tests/test_notification_catalog_runtime.py` allows `{words}` only on review keys and requires it in their bodies; catalog size pin updated (149); catalogs `--check`, i18n baseline guard and 592 i18n tests pass. Copy is the agent's draft and awaits the owner's language review.
- [x] 1.3 Telegram: Practice URL without lesson, review button, URL guard per destination; tests.
  Evidence: Telegram content test — review copy with count, button `reminder.reviewWords`, Mini App URL `tab=mashq` without `lesson`, open proof kept, in UZ/RU/TJ.
- [x] 1.4 PWA: payload URL per destination; service worker allowlist; tests (Python and the worker).
  Evidence: PWA dispatcher test (payload URL, inbox `words`); `node tests/test_pwa_push_worker.js` (Practice target through push and click; extended, absolute, foreign-origin and other-tab URLs fall back).
- [x] 1.5 Android claim: optional `practice_target`; tests for old and new claims.
  Evidence: Android claim tests — review only with `practice_target: true`, older claim gets non-review copy and key, non-boolean value refused (422).

## 2. Android

- [x] 2.1 Claim sends `practice_target`; `StudyNotifications` opens `AppDestination.Practice()` for usable `review` copy; JVM tests; Direct and Play build. No version bump (D28).
  Evidence: Android JVM — claim encodes `practice_target: true`; `SmartReviewDestinationTest` (only `review` opens Practice; default targets unchanged; deep link round trip); Play 805 and Direct 156 tests pass. No version bump.

## 3. Acceptance

- [x] 3.1 Smart suites, notification catalogs, analytics coverage and monitoring checks, i18n guards, OpenSpec strict validation.
  Evidence: SQLite 969 Smart/notification/PWA tests and 108 push/widget tests; PostgreSQL 15 all 42 `tests/test_smart_reminder_*.py` modules (fresh `smart_reminder_qa_*` database each); coverage checker (pull_request mode); OpenSpec 2.0.0 strict.
- [x] 3.2 Pull request with required CI green.
  Evidence: PR #418 merged into `main` as `b0e9be0f8` (2026-12-13) with all required checks green on head `87f1c4483`; the production deploy succeeded with no Smart content errors in its logs. Android users see the change only after an APK release (D28).
- [ ] 3.3 Owner devices: review reminder on Telegram, iPhone PWA and the new APK opens Practice (recorded separately from server evidence).
