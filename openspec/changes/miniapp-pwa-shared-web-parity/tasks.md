# Tasks

## 1. Shared web parity
- [x] 1.1 Telegram routes for inline Pro opening, inline preview, exit offer and Shake Report reuse the existing services; verify route tests in `tests/test_checkout_opening_reliability.py` and `tests/test_pwa_shake_report.py`.
- [x] 1.2 Liquid Glass cards and bottom bar on `html.hsk-web`; verify `tests/test_pwa_notices_ui.js` and the Telegram glass nav e2e test in CI.
- [x] 1.3 PWA reward chest through the server; verify `tests/test_pwa_browser_auth.py` (auth, CSRF, not-ready refusal, verified actor).

## 2. Ads per platform
- [x] 2.1 Per-platform switches, legacy settings and attributed view stats; verify `tests/test_ad_placement_service.py`, `tests/test_pwa_learning_parity.py` and the Admin preset test.
- [x] 2.2 Migration 0167; verify the QA bootstrap head and postgres-locks-and-migrations in CI.

## 3. Microinteractions
- [x] 3.1 Web press, tab and verified counter; verify `tests/test_web_microinteractions.js`.
- [x] 3.2 Android tab colour, answer press, centre tab and verified counter; verify `tests/test_android_microinteractions.py` and android-ci Build, test and lint.

## 4. Integration
- [x] 4.1 Analytics and monitoring registry updated; verify `scripts/check_analytics_coverage.py`.
- [ ] 4.2 All required CI checks green on the final head.

## Device QA (separate from CI)
- [ ] Telegram iOS, Android and Desktop: glass, inline Pro and payment, Shake Report, reward chest, ads switch.
- [ ] Safari PWA and Home Screen: reward chest, ads switch, counters.
- [ ] Android Play and Direct: tab colour, answer press, counters with TalkBack and with animations off.
- [ ] Owner acceptance before NXT-019 and NXT-022 close.
