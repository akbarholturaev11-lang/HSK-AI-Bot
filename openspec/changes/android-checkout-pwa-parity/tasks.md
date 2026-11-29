## 1. Android presentation
- [x] 1.1 Share Pro header, paper surfaces, plan anatomy and bottom actions between provider/manual checkout.
- [x] 1.2 Port the PWA inline limit offer to Direct, preserve Play access-only behavior and nested Back.
- [x] 1.3 Reuse/add canonical UZ/RU/TJ labels and regenerate native resources without editing PWA.

## 2. Payment return regression
- [x] 2.1 Add bounded foreground pending refresh, canonical recovery and honest success/failure presentation.
- [x] 2.2 Cover delayed confirmation, duplicate starts, lost replies and offer dismissal with JVM tests.

## 3. Verification and delivery
- [x] 3.1 Run Direct/Play compilation, relevant unit/static/localization and analytics/monitoring guards.
- [x] 3.2 Exercise native header/Back, provider/manual/limit states and locales on an emulator; retain screenshots.
- [x] 3.3 Review scoped diff and record local evidence, real-provider limits and delivery requirements below.

## Verification evidence
- Initial presentation candidate: Direct 26/26 and Play 5/5 API 36 emulator checks passed; PWA-derived country labels, limit footnote removal, Play support, UZ/RU/TJ/200% text, manual/HSK30 receipts and delayed foreground Lava confirmation.
- Analytics extension: actual native Google bearer on an account without Telegram → bounded/idempotent UI route → real fake-provider invoice → verified ledger/refund → cookie-authenticated Admin Android/Overall. PostgreSQL native/PWA/regression tests cover forged financial stages, account separation, replay, paid/reversed/unlinked/cohort/history and additive migration/downgrade refusal. Optional observer timeout preserves the invoice and later verified paid truth.
- Native JVM: Direct 798 and Play 719 passed, including explicit exit-offer decline, old-backend correlation compatibility, verified-failure → canonical plans within the same attempt, failed recovery fences and paid preservation. The added manual sequence test confirms TJ bank, China wallet and foreign-card routing with the selected tariff and exact quote fields. Final API 36 emulator checkout run: 43/43 Direct and 5/5 Play passed, including the full-screen exit offer with one shared header/Back, owner-requested marketing and no small footer; manual tariff→bank→quote, provider More→manual→Back, country/More preservation, email validation, cancellation confirmation, enlarged QR, support dismissal, UZ/RU/TJ/200% text and telemetry actions. Screen-by-screen review: [verification.md](verification.md).
- Admin browser: actual SQL and virtual WebAuthn browser suite passed, including UZ/RU/TJ, 390/1440 widths, platform separation and the Android/PWA panels. This is fixture evidence, not physical biometric or provider/3DS acceptance.
- Localization: 85 generated artifacts current; 17 focused catalog tests and frozen-source guard passed. Strict OpenSpec validation passed. The initial, analytics and compatibility candidates passed required Analytics CI, including monitoring chain proof; the final head still requires its fresh check before main promotion.
- Analytics Impact: native Direct limit offers add the PWA-equivalent Android attempt funnel with server-owned invoice/paid stages. Existing manual/HSK30/Finance writers remain authoritative; historical/unlinked and unprojected auxiliary UI events remain explicit rather than fabricated conversions.
- Monitoring Impact: new learner route is mapped to checkout_payments; native apiCall(DiagTags.PAYMENT), authenticated diagnostics intake and existing incident/Admin Inbox consumer are retained. checkout_payments:android and subscription_entries:android already have real PostgreSQL route-to-Inbox chain coverage, re-exercised here. The earlier UI-only monitoring exemptions are removed. Admin's new read-only aggregation adds no learner interaction or management action.
- Learner PWA and Desktop sources are unchanged. The owner deferred their requested PWA header/copy/footer additions to a separate PR; the draft is isolated on `codex/pwa-pro-owner-additions-20261129` and is not part of this candidate. No real charge, production DB mutation or APK/store publication was performed.

## Workflow follow-up
- Promote only the tested candidate after the required Analytics integrity check and verify origin/main. Publish/install acceptance remains separate from a source merge; no real purchase or provider credential change was performed.
- Existing local/cloud AI refs diverge from main; preserve their work rather than force-resetting them during this UI task.

## 4. PWA-equivalent Android analytics
- [x] 4.1 Add nullable native invoice correlation and allowed Android Pro events; test migration upgrade and safe downgrade refusal.
- [x] 4.2 Add authenticated, bounded and idempotent native UI intake plus server-only invoice/ledger stages; test replay, cross-account, forged financial events and Play rejection.
- [x] 4.3 Wire a session-bound native attempt reporter and actual UI actions; test nonblocking delivery, close/Back/retry and account replacement.
- [x] 4.4 Add Android/Overall Admin projection and localized read-only consumer using the PWA cohort algorithm; prove platform/refund/unlinked/cohort rules with PostgreSQL route-to-Admin tests.
- [x] 4.5 Run affected local native/backend/PWA-preservation, localization, migration, analytics and monitoring checks; prepare the reviewed candidate. Required CI and origin/main ref verification remain delivery gates, not claims made by this checkbox.
