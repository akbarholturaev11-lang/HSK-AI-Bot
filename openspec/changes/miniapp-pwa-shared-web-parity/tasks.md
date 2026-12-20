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
- [x] 4.2 All required CI checks green on the final head. Done: package 4 merged as #467 (`db28ffa2a`, 2026-12-20) with every required check green; the Android CI `LiOnboardingChoicesTest` emulator timeout was ignored on the owner's instruction (the PR changes no Android file).

## 5. Full parity guard (owner, 2026-12-15)
- [x] 5.1 AGENTS.md/CLAUDE.md state that limit, Pro/checkout UI and optimizations are shared; `tests/test_web_host_parity_guard.py` ratchets host gates and PWA-only assets against `tests/fixtures/web_host_parity_baseline.json` in backend-ci. Each package below lowers the baseline.

## 6. Package 1: low-risk shared screens and loading
- [x] 6.1 Ready phrases: the prepared design and the Chinese audio cache on both hosts (`hsk-gaplar.html`).
- [x] 6.2 Profile: the Streak heading opens the Streak sheet; the goal shows only when the learner chose it.
- [x] 6.3 Pull-to-refresh on Rating and Profile in Telegram under the existing Bot API 7.7 swipe guard.
- [x] 6.4 Both hosts load the local icon subset; the PWA response no longer swaps the icon CDN.
- [x] 6.5 Lesson entry: the panda only after 300 ms, then at least 300 ms, on both hosts (Telegram waited at least 720 ms). Skeletons moved to 7.5.
- [x] 6.6 Rating: a repeat open keeps the list and refreshes it in place; the same Top 5 heading. The empty state moved to 7.5.

## 7. Package 2: launch, settings and placement
- [x] 7.1 Settings as the same full screen with Study and Notifications sheets; Telegram rows keep the bot reminder transport. Telegram: no iPhone push row and no PWA sign-out; its BackButton replaces the header Back; Back returns to the previous screen on both hosts (shared screen history).
- [x] 7.2 Telegram launch without the 2.9 s splash: the course skeleton swaps in place like the PWA. Owner, 2026-12-16: the Golden Logo stays in Telegram but plays its 2,920 ms timeline in one second like Android (sound and haptics on the same beats), runs apart from the course code and never waits for the map; the shared course skeleton waits instead. The PWA keeps no logo.
- [x] 7.3 Course code cached apart from the HTML for Telegram too (`hsk-course-runtime.js`): `/course-v3.html` is built by `pwa_auth.miniapp_course_response` with the same runtime tag, recovery screen and gated follow-up scripts, and none of the PWA-only changes.
- [x] 7.4 PWA placement test through the PWA practice gate (reverse gap; the Mini App already has it): `/api/v3/pwa/practice/daily-gate` (verified actor + CSRF); the Test centre cover now draws the placement card too.
- [x] 7.5 Launch, tab, Rating (with its empty state) and Dictionary/Phrases cover skeletons on both hosts: one CSS scope move from `hsk-pwa-browser` to `hsk-web` for the skeleton rules, the Telegram header geometry for the layer covers, and per-host geometry tests. Practice-hub skeletons stay with the PWA practice layers; Telegram opens the in-page practice modules. Done: one CSS scope move (`hsk-pwa-browser` to `hsk-web`), Practice/Profile render when opened and a tab tapped before the map keeps its shell on both hosts, the Telegram cover geometry measured from the Telegram children (no in-page Back), and per-host geometry tests (`test_pwa_course_launch_shell.py`, `test_pwa_layer_cover.py`). The Voice tab shell keeps its PWA look until package 4.

## 8. Package 3: limit windows and Pro (UI shared, provider transport stays per host)
- [x] 8.1 Every server-confirmed limit opens the Pro limit sheet directly on both hosts; the `ads.js` limit window retires; `paywall_seen` sources unchanged. Shared `openLimitPro` in the course code (Telegram loads the sheet on the tap; its manual receipt and a failed load keep the subscription page); the PWA bridge no longer intercepts course limits. Note: Telegram's `checkout_opened` now counts limit-sheet openings (the sheet records its own opening), as the PWA's sheet funnel does.
- [x] 8.2 Profile and paywall Pro open the same sheet with the unused-trial offer and the in-page checkout layer; Telegram keeps its auth, provider return and receipt delivery; `subscription.html` colours unchanged. Done: the trial offer, `beforePurchase` and the checkout layer moved from the PWA bridge into the course (both hosts); each host frames its own pages (Telegram: `/subscription.html` and Li trial scenes, using the parent's Telegram WebApp for initData, payment links and BackButton), declared once in `CHECKOUT_LAYER_HOST`. The HSK 3.0 unlock checkout uses the same layer. Telegram keeps `checkout_opened` and `trial_started`; the bot's direct `/subscription.html` and the limit sheet's manual receipt page are unchanged.
- [x] 8.3 Checkout prices fetched quietly once Profile settles, on both hosts. Done: Telegram loads the shared sheet on Profile and prefetches `profile_subscription` (`inline_preview`, no analytics); the embedded Telegram checkout shows them at once for the same owner.

## 9. Package 4: AI Voice V8 on Telegram
- [x] 9.1 Telegram opens `iphone-pwa-voice.html` through its signed voice routes (session, mode, message, end) with the same AI budget and Live checks; the inline voice call retires after device QA. Done: the course's practice layer opens AI Voice V8 on both hosts (Telegram at `/course_v3_ai_voice.html`, the course's Telegram WebApp, `/api/voice-practice/*` and the Live socket's initData proof); the AI Voice home card is shared; a voice limit opens the course's Pro sheet. The inline voice call stays as the fallback until device QA.
- [x] 9.2 (owner, 2026-12-17) Telegram opens Recognition, Pronunciation, Test and Mistakes as the same practice pages in the course's practice layer: the hubs open under their skeleton, Recognition/Pronunciation and an exam or review start show the panda from 300 ms (at least 300 ms), Back asks first during a session, and a limit opens the course's Pro sheet. The framed pages use the course's Telegram WebApp (signed initData); a page opened on its own in Telegram is unchanged. The in-course practice modules stay as the fallback until device QA.

## Device QA (separate from CI)
- [ ] Telegram iOS, Android and Desktop: glass, inline Pro and payment, Shake Report, reward chest, ads switch.
- [ ] Safari PWA and Home Screen: reward chest, ads switch, counters.
- [ ] Package 4 on Telegram iOS, Android and Desktop: Recognition, Pronunciation, Test and Mistakes open in the practice layer (hub skeleton, 300 ms panda, Back asks first in a session, BackButton); AI Voice V8 opens, the microphone works inside the framed page, and a voice limit opens the Pro sheet. Then retire the in-course practice modules and the inline voice call.
- [ ] Android Play and Direct: tab colour, answer press, counters with TalkBack and with animations off.
- [ ] Owner acceptance before NXT-019 and NXT-022 close.
