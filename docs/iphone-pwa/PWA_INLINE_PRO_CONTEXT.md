# PWA Inline Pro — implementation context (2026-11-08)

Source of truth: GitHub `main` commit `4ca0d2d1c7e89e517f6d9e6ab781c12963287b9a`.
Scope: learner **PWA only**. Telegram Mini App, Android Direct/Play, and existing standalone subscription UI must not change behavior.
This is the **single context/handoff file** for this work. Update status here as implementation advances.

## Product contract
1. A limit paywall offers the two Lava plans `1_month` and `12_months` immediately, with an explicit CTA. Prices/currency/term availability are server-owned, not hardcoded; missing products must not show a fake price or a dead CTA.
2. `Другие тарифы` opens the other Lava terms (`3_months`, `6_months`) plus existing manual checkout choices (bank Visa, Alipay, WeChat) **inside the paywall context**. Existing receipt/manual-review logic is reused, not forked.
3. A user dismissing via X may see a **real 20% exit offer**. It is account-scoped, server-validated, time-limited, idempotent; never stack with other discounts. Claim must cause a genuine Lava promo-code-discounted invoice; fail closed without configured `exit_offer:20` provider promo mapping. Declining closes the UI. Renewal is at the regular provider price and this needs to be disclosed.
4. Default price view: actual pay amount plus a presentational 30%-higher `.99` comparison figure (nearest `.99` above the actual price). Comparison must never enter API, invoice, DB, analytics as a payment amount, or be described as a verified former price. Real discounts replace that comparison with the actual base price crossed out and actual discounted price displayed. Revert when no server discount is active.
5. Safely return focus and resume the same course/practice after dismiss, return, provider failure, or verified Pro activation. Do not treat provider redirect as payment proof.
6. Supported languages `uz`, `ru`, `tj`; iPhone Safari Home Screen, browser PWA, and all PWA limit entry points. Use explicit names and i18n, responsive safe area, back/gesture support.
7. Respect `manual_only`, `lava_only`, `both` server flags; no unauthorized fallback to Lava if disabled. No new Play or Telegram checkout features.

## Existing paths
- Course shell/paywall: `app/static/course-v3.html` `App.openPaywall`, `App.goPay`, `App.openPwaCheckout`, `RESOURCE.openPracticeCheckout`.
- Practice pages: `app/static/course_v3_voice.html` and `course_v3_{recognition,memorize,pronunciation,test,mistakes}.html`; iframe bridge `app/static/course_v3_data/iphone-pwa-practice-boot.js`.
- Shared existing checkout: `app/static/subscription.html` `PWA_CHECKOUT_HOST`, `API.overview`, `lavaStart`, `lavaStatus`, `submit`, `paymentStatus`, `returnToCourseFromCheckout`.
- PWA auth/router: `app/api/pwa_auth.py`; CSRF/session from `/api/v3/pwa-auth/session`.
- Lava: `app/api/lava_checkout.py`, `app/services/lava/{checkout,config,terms,ledger,events}.py`.
- Manual: `app/services/subscription_miniapp_service.py`, `app/services/subscription_price_service.py`.
- Promotions: `app/services/discount_service.py`, `app/db/models/discount_campaign.py`, admin control `app/admin_api/pwa_lava.py`.
- PWA cache: `app/static/iphone-pwa-sw.js`. Version-pinned static assets use cache-first and need updated URL revisions.
- Tests: `tests/e2e/test_pwa_checkout_navigation.py`, `tests/test_pwa_browser_auth.py`, `tests/test_lava_promo_codes.py`, `tests/e2e/test_limit_and_release_regressions.py`.

## Implementation plan
- [x] Audit repository architecture and PWA entry points.
- [x] Create isolated feature branch and this context file.
- [x] Build standalone, PWA-only inline paywall module, server-owned plans and safe checkout state transitions.
- [x] Integrate all PWA limit triggers without modifying Telegram conditions; cover voice separately.
- [x] Implement 20% exit offer eligibility/claim in backend, schema migration, and Lava promo mapping with automated test cases (execution pending).
- [x] Preserve manual checkout in an embedded iframe inside the paywall; no navigation to a standalone subscription section from the limit surface.
- [ ] Verify UI and server behavior in the real browser; locale strings, version-pinned CSS/JS, safe areas and Pro refresh are wired. Exit-offer record provides offer/claim/consumption evidence; aggregated analytics remains future work.
- [ ] Run tests + review diff + create draft PR (do not merge until verified).

## Known constraints / outstanding verification
- GitHub code knows all four Lava periodicities, **but live** enabled terms, two-method mode, and `exit_offer:20` promo code need production configuration checks.
- Lava provider checkout may require external secure browser/3DS. It must not be misrepresented as an internal final payment step.
- Provider webhooks verify invoice status and authorize Pro. Client-side success/return cannot grant entitlement.
- Existing legacy discounts/referral/admin flows must retain current semantics; no unearned discounts.
- iOS popup blocking with asynchronous `window.open` requires direct gesture-safe payment start plus a manual reopen fallback.
- Do not claim automated tests passed before executing them.

## Coding status at last update
- PWA UI: `app/static/course_v3_data/iphone-pwa-inline-pro.{js,css}`; seven limit entry screens wired.
- Backend: PWA CSRF endpoint; per-account `pwa_exit_offers` table (Alembic `0152`), real Lava promo consumption by verified webhook.
- Admin PWA: added `exit_offer:20` promo-code editor; without a real code saved in the provider and admin this offer must remain unavailable.
- Tests authored: `tests/test_pwa_exit_offer.py`, `tests/e2e/test_pwa_inline_pro.py`, a CSRF test in `tests/test_pwa_browser_auth.py`. They have not yet been executed.
- The PWA mode `exit_discount` applies to Lava only, not manual bank/QR; manual checkout keeps its existing discount rules and its full original screens.
- Still must inspect CI, validate 1m and 12m live term enablement, actual payment popup/3DS return, and user account rights after payment; no merge until those checks.

## UI refinement — 2026-11-08 (owner-approved)
- Applied `.agents/skills/hsk-ai-ui/SKILL.md` (mobile-first, one primary CTA, premium and compact) and `.agents/skills/webapp-testing/SKILL.md` (mobile Playwright verification).
- Default limit sheet opens synchronously, before API returns: panda SVG art at top, bold limit headline, three concise Pro benefits, immediate two-card skeleton for Lava 1-month and 12-month plans, one primary checkout button and short «Другие тарифы» link. No redundant explanatory paragraphs.
- Motion: 190ms backdrop and 330ms spring-like rising sheet; no artificial timeout or wait for API to display sheet. Reduced-motion preference disables all animations.
- Current server price and UI-only higher comparison (rounded to a .99 ending) appear next to each other inside each plan. True discount replaces visual comparison with the real base amount, and the provider invoice remains the source of truth.
- X flow still checks server entitlement and offers real 20% only when configured. Existing manual/Lava alternate navigation remains.
- PWA route injects version-pinned CSS and JS without modifying source-reviewed Telegram/Mini App HTML. Update both blob-hash URLs when either asset changes.
- PWA E2E now asserts headline, panda SVG, exactly 3 benefit lines, entry animation, 2/4 plans and exit discount.
- QA not yet finalized; inspect latest PR #279 checks before merge; production Lava promo and actual mobile browser checkout must be verified.


## Audit follow-up — all PWA limit surfaces and analytics

**Not verified complete. Do not merge based on the 7 route wrappers alone.**
- PWA inline Pro bridge wraps the course `App.openPaywall`, voice `showPaywall`, and 5 independent practice gates (`recognition`, `memorize`, `pronunciation`, `test`, `mistakes`). In practice pages, `showLimitNow` currently calls the original UI before opening the new overlay: verify that dismissing leaves no duplicate legacy limit modal or broken navigation. Other internal PWA gates must be enumerated and checked.
- Existing `/api/v3/pwa/subscription/overview` writes `SubscriptionEntryEvent` and generic `checkout_opened`. The new inline JS/bridge writes no specific UI telemetry: `paywall_seen`, plan selection, other plans, payment-method selection, X/dismiss, offer shown/declined/claimed, return or checkout failure. The one-time `pwa_exit_offers` row records offered/accepted/consumed state but is **not** a complete analytics funnel.
- Critical: inline offer claim reloads `overview` with the same `attempt_id`, and overview writes `checkout_opened` again. Check and enforce session/attempt deduplication before counting conversion. Conversely, the course wrapper bypasses legacy `App.openPaywall` tracking, potentially missing `paywall_seen`. Do not report funnel percentages as accurate without this correction.
- The manual iframe URL sets `embedded=1` but the checkout bridge listens for `inline_manual=1`: verify intended bank/QR landing and eliminate double/navigation fallback.
- Only the synthetic course-host Playwright test was exercised; it does not establish functional coverage of all practice routes, PWA Safari/iOS native screens, analytics aggregations, checkout provider callbacks, or production settings.
- Follow-up implementation must add server-attributed, deduplicated, per-account events with distinct source, session/attempt, plan and payment method; preserve existing conversion counters and ensure dashboard/statistics consumers can surface them correctly. Add end-to-end tests for all 7 entry routes, return/retry, payment success/failure and analytics counts before declaring finished.


## Follow-up implementation: coherent PWA UI and server analytics

Branch-only follow-up to the additional audit. Changes are authored, **not deployed**:
- PWA `overview` now accepts `inline_preview: true`; when true it does **not** write `subscription_entry_events` or legacy `checkout_opened`. Re-fetching after the exit offer therefore cannot double count an attempted checkout.
- New CSRF/session-protected endpoint `/api/v3/pwa/subscription/inline-event` validates source, stage, plan, method and attempt/event IDs; rejects untrusted ownership IDs and server-only payment stages. Account locking and event ID lookup make client retries idempotent.
- Added explicit PWA funnel event names + labels and admin funnel rows for open, plan, other tariffs, payment method, exit 20% shown/claimed/declined, dismissal, actual Lava invoice start, failed checkout and verified payment. Existing `ConversionFunnelService.counts_by_event` and `unique_users_by_event` aggregate these without overwriting the original funnel.
- Lava checkout starts are counted only **after a real provider invoice** exists and only for whitelisted inline sources. Invoice fields `pwa_inline_attempt_id` and `pwa_inline_source` retain attribution through the provider webhook. Successful payment is written in the same DB transaction as Pro granting; retries cannot count again. Other PWA/Telegram checkouts are excluded from inline funnel counters.
- Migration `0153_pwa_inline_funnel` extends the funnel CHECK and adds two nullable invoice attribution fields. It follows historical migration `0076` in discovering physical CHECK names and preserves SQLite skip behavior; QA expected head updated to 0153.
- New tests cover PWA event origin/CSRF, retry deduplication, repeated overview preview, provider verified paid attribution, and Playwright entry from all PWA course/voice/practice routes plus manual iframe navigation.
- The manual iframe now passes `inline_manual=1` to the existing checkout, matching its bridge and preserving bank/QR/receipt business rules.
- A course `App.goPay` bridge intercepts *only* recognized practice-limit sources; profile/onboarding purchases continue along the existing flow.

### Outstanding checks and boundaries
- Wait for GitHub CI on the final commit, **inspect** rather than assume tests pass; fix failing suites before considering merge.
- Distinguish underlying blocked practice state from the one visible Pro modal on each route; an underlying legacy gate is retained as safe fallback when the Pro modal is dismissed.
- Production: validate Lava's live 1m/12m configuration, the actual `exit_offer:20` provider code, Safari popup/3DS return, and manual receipt/Pro refresh.
- Do not claim R2/private analytics exports or admin KPI dashboards have been updated just because the primary admin funnel text now shows new events; audit export pipelines separately.
- Never let UI telemetry grant Pro, affect payment amounts or count an unverified payment as paid.


## 2026-11-08 — production iPhone UX follow-up PR #283

Actual iPhone PWA screenshots exposed six defects in the merged inline paywall. PR #283 fixes PWA-only assets; the original shared Telegram/Mini App HTML is byte-identical.

- **Full screen:** `#hsk-inline-pro` + `.hip-sheet` fill the full dynamic viewport (100dvh), support iPhone safe areas, and keep the content scrollable. Both methods/email/waiting states share a consistent page instead of a half-height bottom sheet. Long headers reserve back/close button space.
- **Colors:** CSS uses HSK's existing `--hsk-paper`, cinnabar, jade, ink and divider tokens with the same fallback hex values as the course UI; removed independently invented green CTA/theme.
- **Mascot:** original distorted inline bear/book replaced with a proportioned panda with feet, body and book. SVG remains local (no network/image/font dependency).
- **No duplicate limit:** PWA practice wrappers intercept `showLimitNow` *before* rendering the original full-page lock. For internal course modules (whose `showLimit` is private), a scoped MutationObserver detects the explicit locked CTA, removes the legacy view and opens the one PWA Pro surface. Dismissing a practice modal navigates to the existing back handler, not the old lock screen. Unmodified Telegram conditions remain as before.
- **Manual path:** selecting manual inside PWA sets `state.path='manual'` and filters the generic `card` choice from the original flow on this PWA iframe only. The user sees manual countries/plans/receipt immediately, without being asked again whether to pay with Visa. Parent sheet header hidden while the complete manual checkout iframe is displayed.
- **Lava URL:** removed the premature `window.open("about:blank")` call that left a blank Safari tab when the asynchronous invoice was returned. A valid HTTPS `lava.top` subdomain URL from the backend appears as a real `<a target="_blank" rel="noopener noreferrer">` only after invoice creation. User taps the link to open payment; cannot produce a pre-opened blank tab. Unexpected hostnames are rejected. Provider webhook remains the only source of Pro access.
- **Tests:** E2E checks viewport dimensions, canonical colors, header button overlap, legible panda, no independent-practice legacy calls, manual card-question suppression, valid/invalid checkout domain, and no preopened popup. Existing auth/analytics, payment, Android and localization CI remain intact.
- Asset SHA references in `app/api/pwa_auth.py` must always match current .css/.js/.bridge blob SHA to invalidate old iPhone PWA caches.
- **Validation boundary:** mocked browser link opening does not prove a real Lava credit-card transaction. Confirm actual provider invoice in the user browser after deployment, and never create a live charge just to test presentation.

## 2026-11-08 — owner UI pass: no provider step, course panda, bottom actions

Branch `fix/pwa-limit-paywall-premium-20261108` (from `main@8ffe7d55`, which already contains PR #283). PWA-only assets; shared Telegram/Mini App HTML untouched.

- **No provider choice / names.** "Other plans" is one screen: all sellable terms (1/3/6/12 months) + one primary CTA + the regular method row (bank card, Alipay, WeChat → existing manual iframe). The old "Visa / Mastercard — Lava.top" step is gone, and no learner-visible string names the provider (waiting step: "To‘lov sahifasi tayyor" / "To‘lovga o‘tish"). API paths and analytics `method:"lava"` are unchanged.
- **Course mascot.** The inline SVG is the course-v3 `pandaChar` geometry/colours with a pose per moment: `pro` (gold PRO card, limit/loading), `gift` (red −20% card, exit offer), `read` (book, waiting/status), `celebrate` (paid). `.hip-panda[data-pose]` drives the halo colour.
- **Layout.** Plain icon Back/X (no card behind), content scrolls, actions pinned to the bottom bar (`.hip-actions`); email form keeps its button under the input for keyboard safety. Dialog (not the X) takes focus on open. Every screen has its own title (email, waiting, success, status no longer repeat "Limit tugadi").
- **Behaviour fixes.** `manual_only` (no card block) shows "Pro olish" → manual checkout instead of a false "unavailable" error; start errors map `invalid_email` / active-subscription codes to specific copy and return to the screen the learner came from; X during invoice creation or with an open checkout closes without starting the exit offer; back is hidden on the waiting step; 12-month and other multi-month plans show a display-only "≈ X / month" equivalent of the same server amount.
- **Strings** are still the module's inline `WORDS` (pre-existing exception, now with `perMonth` in UZ/RU/TJ); migrate to canonical catalogs together with the rest of this module, not piecemeal.
- **Tests run:** `tests/e2e/test_pwa_inline_pro.py`, `test_pwa_inline_pro_routes.py`, `test_pwa_lava_link.py` (Chromium 17 + WebKit 17 pass), `test_pwa_checkout_navigation.py` (2 pass), `tests.test_pwa_browser_auth` (116 OK). Real `course-v3.html` with the route's exact injected tags opened via `App.openPaywall` in Chromium + WebKit with no page errors. `tests.test_iphone_pwa_asset_versions` has 5 failures that are identical on clean `main` (it does not recognise the `dict.fromkeys` allowlist in `app/main.py`); not caused by this change.
- **Not verified:** physical iPhone Home Screen PWA and a real provider invoice.

## 2026-11-08 — direct card checkout, provider return, full-screen manual

- **One tap to the payment page.** "Pro ⭐️ olish" creates the invoice and opens the verified `*.lava.top` URL with `location.assign` in the same window (async `window.open` is blocked on iPhone; top-level navigation is not). The intermediate "To‘lov sahifasi tayyor" step is removed. A spinner state is shown while navigating; if the page is still visible after 4 s (in-app browser overlay) or the learner comes back via Back/bfcache, it switches to "To‘lov tekshirilmoqda…" with a re-open link and keeps polling.
- **Provider return (payment-flow change, UI only).** For PWA invoices started from the inline paywall (`is_inline`: `source=pwa` + allowlisted `ui_source` + `attempt_id`), `LavaCheckoutService.start(pwa_inline_return=True)` sets success/failure/cancel URLs to the fixed same-origin path `/iphone-pwa/course?lang=…&pro_checkout=<invoice id>&pro_return=success|fail|cancel`. All other sources keep the neutral `/pay/lava/return`. The inline module strips both params, then: `success` → polls `/lava/status` (only `paid` shows success; the webhook still owns Pro), `fail` → plans with an error, `cancel` → plans (X then asks the server for the 20% offer). Ids are validated as positive integers; the status endpoint enforces ownership. Risk: a learner whose PWA session expired lands on `/iphone-pwa` login and loses the resume UI, but access is unaffected.
- **Regular (manual) checkout** fills the whole screen: the parent hides its Back/X, the iframe is edge to edge, and the PWA bridge (only with `inline_manual=1`) reads the app window's measured safe areas (`HSKPwaInlinePro.safeArea()`) so the header sits under the status bar and "Davom etish" sits on the bottom edge. The checkout's header back chevron becomes the single X (closes an open sheet first, otherwise returns to the Pro plans). Shared `subscription.html` bytes and Telegram behaviour are unchanged.
- **20% exit offer** is unchanged and server-owned: X shows it only when Admin PWA → Lava has a real `exit_offer:20` promo code, the account has no active Pro end date and the 24 h single-use window is open. Production `exit-offer` calls on 2026-11-08 returned 200 with no offer; the promo code mapping must be checked in Admin PWA.
- **Tests:** `test_pwa_lava_link.py` (direct navigation, invalid host, return success/cancel/malformed), `test_pwa_inline_pro_routes.py::test_real_manual_checkout_fills_screen_with_header_x_and_bottom_button` (real `subscription.html` + bridge), `tests.test_lava_payments` return-URL unit test. Chromium 21 + WebKit 19 e2e pass; 158 related unit tests pass.

## 2026-11-24 — external checkout from the iPhone PWA limit

Production report: the Profile checkout opens Lava externally, while the inline limit payment remains on a loading screen. Railway HTTP logs showed successful start responses taking about 6–9 seconds; a status request disconnected. This supports investigating the client navigation but does not prove the precise physical-iPhone failure.

- Supersedes the same-window navigation decision above for **inline PWA only**. Keep the original PWA open and request the validated provider URL using the Profile PWA pattern, `window.open(url, "_blank", "noopener")`, after the invoice response. Never pre-open a blank window. The waiting view immediately retains a real `target="_blank"` link to the same invoice (fresh user gesture if asynchronous open is blocked); clicking it does not start a second invoice.
- Keep existing server-created invoice, source/attempt attribution, discount resolution, status polling, webhook-only access authority and provider return URLs. Profile, shared checkout, manual methods, Android, Telegram and database are unchanged. A separate purchase after closing the surface still follows the existing backend policy; this is not a new global invoice-idempotency contract.
- Follow-up audit: on a server-confirmed failed invoice, clear the previous payment URL and polling lock before reloading plans. Reload increments the request generation, so the old polling request's finally handler could not release the lock. The regression test checks that an intentional retry receives a new invoice and its own server status; no changes to backend invoice policy.
- Analytics Impact: no new event or KPI; preserve server-only checkout-start/paid and existing failure events. Monitoring Impact: preserve existing `pwa_pro_checkout` route/asset coverage and checkout failure signals. Popup refusal is not reliably detectable from a noopener return value, so it must not be falsely recorded as a billing failure. No URLs or invoice data in monitoring.
- Regression: `tests/e2e/test_pwa_lava_link.py` covers external open arguments, refused/throwing popup, real user-gesture fallback, host rejection, single start request and verified status; the existing return and all limit-entry suites remain. Run Chromium and WebKit CI plus auth/payment regressions. Actual installed iPhone and real Lava checkout opening require owner QA; no real charge is needed. No claim of passing until executed. Rollback: revert the scoped JS, test and matching asset-token change together.

## 2026-11-28 — regional label dependency and plan badges

The owner observed a blank country caption and invisible Other plans text in the installed PWA. Both depend on canonical regional catalog keys. With a missing/older catalog the button remains in the DOM with empty text; the shared page's previous catalog tag was not pinned by the PWA checkout injector. The renderer now pins that one canonical dependency to its actual content version, replacing an old tag in place or adding a missing tag before the checkout module. No duplicated catalog, inline translation dictionary or account cache reset is introduced. The old renderer fails both absent/old-tag regressions; the corrected renderer passes. This establishes the failure condition and delivery repair, not a remotely inspected root cause on the physical iPhone.

Actual course and recognition documents retain named country options and visible Other plans in UZ/RU/TJ; Chromium and WebKit checks cover the button's viewport position and navigation. Subscription checkout alone continues to omit Other plans. Its Lava cards reuse canonical Best choice/value labels; a value badge requires a lower actual same-currency monthly equivalent. Narrow 2/3-card arrangements keep every badge on the duration row without shrinking the text. Prices and purchase/return mechanisms are unchanged by this presentation patch.

The subsequent owner-requested live-price and USD/RUB/both policy delta is planned separately in `openspec/changes/lava-live-regional-pricing/`; do not confuse its planning validation with implementation or CI completion.

### Live Lava prices and dual currency policy (2026-11-28 follow-up)

The payment handoff's [live catalog contract](../payments/LAVA_TOP.md#regional-checkout-on-pr-357) supersedes stored-price-only checkout. Existing Russia→RUB / Other→USD routing is unchanged. The single Admin currency selector supports USD, RUB or both; it preserves the old client's default and uses the existing signed settings command. Price edits in Lava refresh on the next checkout read after the 60 s cache expires, without Admin Save. Quotes/cache reads create no conversion or entitlement; account, attempt/source, actual invoice totals and webhook authority are unchanged.

Focused local evidence: 82 affected payment/API/Admin/native/PWA cases plus 17 subtests; 46 Chromium and 46 WebKit checkout/UI cases; six UZ/RU/TJ mobile/desktop Admin selector cases. Five real PostgreSQL monitoring chains include catalog failure→subscription entry incident→authenticated Admin Inbox. Four real PostgreSQL Lava concurrency cases pass. The separate CI SQLite fixture repair also passes 19 PostgreSQL return-analysis cases plus two subtests. Tests use isolated databases and synthetic provider/auth transports. New-head CI and real merchant/physical iPhone payment acceptance remain separate; no APK release.

Owner visual follow-up (2026-11-28): expiry uses the existing canonical Panda's concerned face on PWA and native Android, without celebration effects. Restore remains primary and dismissal stays readable/reachable. Approved expiry copy, server eligibility, notice deduplication, modal ownership and checkout/source are unchanged. Actual-document Chromium/WebKit checks cover all UZ/RU/TJ at 320/390/430 px and short/tall viewports; the native existing expiry case covers Direct presentation and Play exclusion. This is a source/test change; it does not publish an APK.

Checkout header follow-up: existing title and44px actions were top-aligned, placing their centres9.28px apart in WebKit. One flex alignment value now centres the row. Geometry checks retain one-line titles and accessible Back/support at320/390/430px in UZ/RU/TJ; checkout/price/attribution behavior is unchanged.

## 2026-11-29 — owner header and offer copy follow-up (separate PWA PR)

Android's audited adaptation is on main at `455b6567`. The owner explicitly
requested these presentation additions on PWA too, then required separate PRs.
This PWA delta supersedes the old header-X-only/manual-exit presentation above;
Android, payment policy and schema are unchanged here.

- Inline and regular checkout center **HSK AI PRO**, place the single first-step
  X at left, subsequent Back at left and plain headphones at right. Manual
  iframe no longer clones every Back into X. Bank → requisites → Back preserves
  the selected tariff and returns one step before leaving the child.
- Inline headphones reuse the already-loaded authenticated `support_url` and
  canonical support copy through a bundled shared reference; no extra API,
  automatic contact or new message is sent. Back returns to its preceding view.
- QR enlargement reuses the same header, with no duplicate footer Back. Support
  closes before the QR, then Back restores the same quote. Telegram keeps its
  existing header, QR and local navigation branches.
- Exit copy matches the owner's native UZ/RU/TJ marketing: buy Pro now and get
  20% on the **first** payment. The small exit footer is removed as requested;
  the final owner clarification also removes renewal disclosures from email, ordinary provider plans and active-subscription descriptions. The active screen keeps only its actual paid-through date; the provider hosts its own billing copy. Eligibility,
  claim and actual invoice discounts stay server-owned. Exit Back preserves the
  draft; the next X does not loop through the same offer.
- Course Pro registers with the existing NavBack layer/gesture/history guard.
  Embedded checkout gestures delegate to that guard rather than doing a second
  local Back when the browser emits popstate for the same gesture.
- Fixed copy is canonical and bundled. Authenticated HTML pins the changed
  asset bytes; generated shared catalog cache-token changes on other reviewed
  pages are delivery dependencies, not other product UI development.

Validation: targeted owner headers/support/email/exit in UZ/RU/TJ at
320/390/430 px; actual manual bank/wallet/requisites/QR with nonzero safe areas;
existing provider return/owner isolation and course one-step swipe/popstate.
Screenshots: `/tmp/hsk-pwa-owner-audit/` and its `-webkit` peer. The QR fixture is
an inert checkerboard, not a payable code. Local auth, initial-shell,
localization and real PostgreSQL Pro-funnel chain: 158 tests +155 subtests pass.
Generated artifacts: 85 current; 812 frozen sources/746 lessons, zero blockers.
Initial Chromium 68/68 and WebKit 68/68 passed before the final disclosure removal; the fresh locale/browser checks are reported on the PR. The CI outcome is reported on the separate PR; this
note is not physical iPhone/3DS or production acceptance.

Analytics Impact: keep the same account/attempt, event types, server invoice,
ledger paid and refund aggregation. Back emits the existing decline/dismiss
observations; no new support KPI is invented. Monitoring Impact: retain existing
authenticated diagnostics/catalog/Inbox chains and the partial subscription-entry
coverage; reviewed exact source exemptions describe this narrow navigation/copy
delta without upgrading coverage claims. No API/SQL/private-cache change.
