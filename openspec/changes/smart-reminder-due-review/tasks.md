# Tasks

Decision: Master Plan D34 (owner, 2026-12-13). Catalog: ALR-04. A checkbox records verified local evidence only.

## 1. Server

- [ ] 1.1 `smart_reminder_messages.py`: due-word fact, `review` situation and pool, `allow_review`, `opens_practice`; tests for precedence, threshold, local day, cap, stored-key reuse and the old-APK fallback.
- [ ] 1.2 UZ/RU/TJ copy `smart.msg.review.v1–v6` and `reminder.reviewWords`; catalog tests allow `{words}` for review keys only; regenerate and check catalogs.
- [ ] 1.3 Telegram: Practice URL without lesson, review button, URL guard per destination; tests.
- [ ] 1.4 PWA: payload URL per destination; service worker allowlist; tests (Python and the worker).
- [ ] 1.5 Android claim: optional `practice_target`; tests for old and new claims.

## 2. Android

- [ ] 2.1 Claim sends `practice_target`; `StudyNotifications` opens `AppDestination.Practice()` for usable `review` copy; JVM tests; Direct and Play build. No version bump (D28).

## 3. Acceptance

- [ ] 3.1 Smart suites, notification catalogs, analytics coverage and monitoring checks, i18n guards, OpenSpec strict validation.
- [ ] 3.2 Pull request with required CI green.
- [ ] 3.3 Owner devices: review reminder on Telegram, iPhone PWA and the new APK opens Practice (recorded separately from server evidence).
