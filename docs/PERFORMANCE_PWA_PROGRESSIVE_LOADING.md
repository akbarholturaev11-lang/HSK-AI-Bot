# HSK AI — Performance audit acceptance: Backend and PWA

Historical scope **of the completed/older Backend + PWA-only work**: canonical backend, API, PostgreSQL, Cloudflare, Telegram Mini App shared assets and authenticated learner PWA. The older phase excluded `android/` changes, **but this restriction does not apply to the current owner-directed joint PWA + Android + Backend optimization initiative**. Use the evergreen goals/requirements document for current scope and plan all three together. Preserve native/Telegram shared API contracts.

## Required: Initial Render & Progressive Loading (PWA)

This is a **release acceptance criterion**, not an optional visual enhancement.

1. **Shell first:** On an authenticated course document, show the real HSK AI brand, navigation, layout and non-personalized placeholders before the slow map POST resolves. Do not cover the full viewport with a splash or leave a blank black screen. Never reveal a cached protected screen before verifying the current session.
2. **Independent sections:** Course, Practice, Voice, Rating and Profile have their own loading/empty/error states. Slow secondary requests must not prevent the course shell or other ready sections from displaying; fill each section when its verified response arrives. The first implementation provides PWA-only static shell and existing per-tab rendering; independent API boundaries remain a separate measured task.
3. **Prioritize first viewport:** Render the header, navigation and first course cards first. Critical logo/mascot imagery must not use offscreen lazy-loading. Consider preload and `fetchpriority="high"` only after measuring a real LCP bottleneck.
4. **Defer offscreen assets:** Use `loading="lazy"` for genuinely offscreen images and embedded content, reserve width/height or aspect ratio, prefer appropriately sized WebP/AVIF if supported and demonstrably smaller.
5. **Stable geometry:** Skeletons must approximate actual cards with reserved heights; measure and keep CLS low; respect `prefers-reduced-motion`. No spinner-only screen during network latency.
6. **Safe cached data:** Current authorized in-memory state may be reused while refreshing. Persisted account-bound data, trial/Pro status, lesson rights and progress **must not** be displayed without session/owner revalidation; don't cache payment results or tokens. If no trusted cache exists, show skeleton instead.
7. **Progressively settle:** While a request is pending, each area displays only its own skeleton. Replace it immediately after that area's verified response. Network failures must preserve functional navigation, a retry option and isolation of already loaded sections.
8. **Verify behavior:** Audit full-screen blocking pages and synchronous JavaScript. Test authenticated and unauthenticated entry, account changes, stale CSRF, slow/failed/timeout map, Safari WebKit, screen dimensions, reduced-motion and above-the-fold image priority. Protect Pro, login, sessions, subscriptions and lesson state.

## Mandatory: Layout-matched skeletons and smooth in-place settlement (all future learner PWA sections)

**Reference case: Rating/Reyting iPhone PWA.** A sparse generic two-line card is NOT an acceptable loading state if the loaded view contains a three-trophy league podium, league labels, participant/countdown row, weekly Top 5 heading, avatar/rank/name/score rows and fixed bottom navigation. The real screenshot currently demonstrates this mismatch; mark the Rating geometry remediation as **pending** until verified, not completed.

- **Reserve the real visual composition from first paint.** Draw the screen's non-private static layout immediately: title at its final top position, three aligned trophy/league slots (their exact positions and relative sizes), the member/countdown area, weekly heading and at least the first visible leaderboard rows, including rank, avatar, name and score placeholders. For other sections, skeleton structure must match **their own** actual UI, not be a recycled generic card.
- **No empty middle of the page.** Placeholder heights, grid columns, gaps, margins, paddings, border radii, visual anchors and breakpoints should closely match the intended populated layout. Preserve the existing artwork/background and fixed bottom navigation. Use realistic reserved dimensions for pictures/avatars/text, including the first viewport; do not block on network just to construct placeholders.
- **Independent in-place settlement:** once one section's verified data arrives, replace only its corresponding placeholder **in the exact reserved slot**; leave all sibling skeletons and loaded elements stable. The whole page, other ready sections and bottom nav must not rerender or visibly jump. Unknown list lengths may expand **below** the initially reserved rows without moving the top anchors.
- **Smooth but minimal:** use a short opacity cross-fade (approximately 150–250 ms) on content within the reserved geometry; avoid animating size, margins, top, left or global layout position. Do not make the user wait for the animation or use a fade that briefly hides the page. Under `prefers-reduced-motion: reduce`, settle instantly.
- **Security and accessibility:** skeleton content contains no unverified username, score, Pro status, lesson rights or private cached data. Mark loading regions with `aria-busy` / accessible status as appropriate; decorative placeholders are hidden from assistive technology. Errors must retain the stable shell and local retry without implying data was received.
- **Acceptance with real browsers:** run throttled Chromium and iPhone WebKit loading→partial→ready→error/retry tests. Capture geometry of matching anchors before/after: title, league podium, participant bar, Top 5 heading, first visible rows and fixed nav. As a starting acceptance threshold, strive for ≤8 px displacement at stable anchors and CLS ≤0.1 over the measured interaction; investigate any excess rather than hiding it with animation. Assert there are no duplicate API requests while re-rendering. Test 320/390/430 px mobile widths and reduced motion. Real content with unpredictable size may require justified exceptions documented alongside screenshots/filmstrip.
- **Every new feature inherits this:** new sections, cards, tables, search results, lists, profiles and image blocks must use their own layout-faithful skeleton from the initial implementation. Add a focused Playwright geometry test for the new screen using `tests/pwa_layout_geometry.py`, not just a check that any grey box is visible.

- [x] **Current Rating/Reyting example:** replace the sparse first-rating loading blocks with layout-faithful podium/leaderboard placeholders and verify in-place crossfade by Chromium/WebKit filmstrip. This is **not** marked implemented by adding the policy/CI guard. **Filmstrip, task 1.3 (2026-11-23):** on both engines the placeholders show from the tab's first frame, pulse as one wave and settle in place. The podium stays at the same position in every frame, then fades in over 200 ms, and settles at once under reduced motion. Repeat opens show the placeholders again for about 160 ms: a finding for the owner (1.3 section below).
- [x] **Course launch skeleton (owner decision, 2026-11-30):** the first paint is the course screen's own shape: the header (level, two chips; the goal ring left it on 2026-12-23), today's plan card, the foundation card, the lesson bar and the path with its line. The logo card is gone. The anchors match the HSK 1 screen with a plan within 8 px at 320/390/430 px in Chromium and WebKit (`tests/e2e/test_pwa_course_launch_shell.py`). HSK 2+ learners and a learner whose plan is still hidden see the same shape until the swap. The swap draws the path and scrolls to the current lesson before its first paint, then fades in over 200 ms (none with reduced motion), so the screen does not jump. Pull to refresh reuses the same parts, starting with the block the screen starts with. **WebKit:** a page paints early only once it holds a picture (an image or SVG of roughly 32×32 px or more). Text and CSS boxes do not count, nor does an SVG sized by CSS percentages. The logo used to provide that; now the path line does, as an SVG sized by its attributes.

## Mandatory retrofit: ALL EXISTING learner PWA functions

This requirement is **retroactive**: every currently implemented learner PWA screen, widget, list, form, in-place layer and future feature must use its OWN layout-matched loading state, not a generic card. Specifically review Course, Practice (six cards), Voice (Panda, quota and CTA), Rating podium/Top 5/ranks, Friends, Profile avatar/accuracy/calendar/achievements, Settings, dictionary, mistakes, tests, lessons, checkout and notifications. Preserve all existing functions during this retrofit.

- [x] The newest Chromium 320px run still measured 9.4px for Practice row 6 after the earlier first-group fix; the second-group first row had also wrapped beyond its 68px reserve. At <=340px it now reserves 80px for that row. Keep the exact <=8px acceptance and check Chromium/WebKit on the new HEAD before signing off.
- [x] WebKit at 320px independently measured two additional 10px position differences with 80px reserved rows (ready rows were 77–78px). Adjusted only 320px first-group rows 1/2/4 to 78px (390px still reserves 80px on row 2, 430px remains 68px). Preserve the strict 8px acceptance and verify both engines on latest HEAD; no additional framework/feature changes.
- [x] First real Chromium geometry result exposed additional measured Practice text-wrap mismatches: at 320px the fourth-to-sixth card positions moved up to 39.4px, and at 390px 8.1px. Reserved measured 80px slots on the first Practice group only for rows whose verified text wraps at 320/390px, preserving 68px on the others and 430px. Geometry limit remains 8px; newest-head Chromium/WebKit rerun still pending.
- [x] Verified that three Practice placeholder CSS rules targeted a nonexistent `.pwa-practice-shell` parent while the actual element is `.pwa-mashq-shell`. Corrected the scope so six placeholders receive the same 68px row reserve and padding as the real Practice cards; added browser computed-style assertion. Real geometry acceptance still requires newest-head Chromium/WebKit CI.
- [x] Practice skeleton rows are explicitly NOT real `.row-card` interactive cards; six geometry-matched PWA placeholders remain static until the first verified Practice visit. Existing PWA first-visit deferred-card regression remains strict.
- [x] Replaced the four existing generic **initial** Practice, Voice, Rating and Profile loading shells with non-personalized visual compositions shaped like their ready screens. Rating also uses the captured podium/row geometry during its independent API pending phase and retains reserved slots on error/retry. No verified account/progress/Pro data is emitted by the shell. Browser first-paint structural and real Rating-geometry/regression assertions added. **CI and real-device geometry signoff still pending.**
- [x] Profile analytics pending/ready/error/retry now preserves the same two-ring grid geometry; verified PWA response updates only the independent accuracy region, not Profile header, settings or carousel. Added real-browser box/identity regression; newest-head CI pending.
- [x] Added real Playwright geometry coverage for existing Practice screen: hold authenticated map unresolved, show six separate non-private placeholders, settle the first actual six cards, compare title, header, both sections, each card and nav at 320/390/430 px in Chromium/WebKit and reduced-motion. Test added; newest-head CI remains pending.
- [x] Measured Voice ready-panel mismatches in Chromium: first-paint heading was 8px taller because nested `.htop` missed the real-screen 6px top padding; Call placeholder width/height 190×48 differed from actual ~167×45. Corrected both only for PWA initial shell. The existing 620ms Panda entrance is retained; visual transform is measured after completion and reduced-motion immediately. Strict 8px geometry remains unchanged; newest-head CI pending.
- [x] Added real Voice static→verified-panel geometry regression at 320/390/430px (Chromium/WebKit, reduced-motion), capturing title/Panda/description/quota/Call button/nav while independent quota GET is pending and then verified. No static placeholder visibility or unverified owner data shortcuts; CI validation pending.
- [x] Added measured Profile static→verified DOM anchor regression (320/390/430, Chromium/WebKit, reduced motion): header, avatar, hero, friends row, two-ring accuracy container, calendar, achievements, bottom nav. Analytics GET stays pending to prove parent Profile settles independently and trial access remains correct; newest-head CI pending.
- [x] Real Chromium/WebKit initial Profile geometry exposed calendar 72px too tall and achievement cards 18–26px too short at 320/390/430px. Matched ONLY the unverified PWA skeleton calendar and achievement reserves to the existing ready DOM heights; left real calendar content and Pro/Trial/profile API behavior untouched. Latest geometry CI still pending.
- [x] Push Settings CI identified JS truthy-object coercion (`pushSupported()` could return the `Notification` object) in a strict Node DOM harness. Normalize capability result to a boolean; browser-disabled/pending guard, session owner verification and permission flow unchanged. Added pending synthetic click no-mutation checks; update content-addressed PWA script version to avoid stale Service Worker assets. Latest CI pending.
- [x] Short (1–4 person) verified PWA Rating lists preserve the already-reserved Top-5 header before the first real leaderboard row; Telegram Mini App keeps its prior five-user threshold. Added Chromium/WebKit 320/390/430px first-row geometry regression; zero-user empty state still needs independent acceptance, and newest CI is pending.
- [x] Authenticated PWA Rating at **zero users** now keeps the actual podium/Top-5/empty-result layout with a 305px reserved neutral content region (no fabricated users, no infinite spinner). Telegram Mini App retains its prior empty state. Extended 320/390/430px real browser geometry regression for 0/1/4 users; newest CI pending.
- [x] Verify EVERY existing PWA screen at 320/390/430px on Chromium/WebKit, reduced motion, slow/failed requests, partial/ready transitions, account switch and real mobile Safari. Compare actual DOM anchors and CLS; mere presence of placeholder does not close a screen. **Closed by task 1.3 (2026-11-23), with the rest owned:**
  - Timed on Chromium and WebKit on the slow-network lab profile: the launch and every root tab at 320/390/430 px; every layer, practice page and session at 390 px (baselines below). The geometry regressions hold the DOM anchors at the three widths.
  - Reduced motion, failed requests and account switch, per screen: the condition matrix (OpenSpec task 2.13, "Condition matrix" below) names each one's test or owning task, and each named test passed on 2026-11-30.
  - Real mobile Safari: owner device QA (task 5.1).
- [x] Push status owner revalidation changed `iphone-pwa-notices.js` bytes; the Service Worker cache-first script reference in `course-v3.html` now includes the exact new Git-blob content digest (`?v=20261109-43bdd79d0370`) so installed PWA clients cannot keep stale script bytes. Existing asset-version CI contract retained.
- [x] Confirmed existing iPhone PWA Push status had a late-response owner-switch gap (unlike Inbox feed). After reading Push status, revalidate current cookie session owner before setting any Push UI; redirect on changed owner. Added deterministic delayed-status account-switch regression to `tests/test_pwa_notices_ui.js`. Latest-head CI pending.
- [x] Push Settings status GET failure now leaves a localized error in the reserved Push panel, with a working in-place retry CTA that only rechecks owner/Push state (no automatic permission prompts, subscribe or payment write). Held-status/fail-once Node regressions cover pending→error→retry→verified ready; newest-head CI pending.
- [x] Confirmed Push Settings initially rendered `Off` from an unset/stale local state before authenticated server status arrived. It now shows a localized pending status and disabled, reserved CTA slot until the owner-verified GET settles, without requesting iOS system permissions automatically. Added held-request Node UI regression; checkout/entitlements unchanged. Latest-head CI pending.
- [ ] Audit the current in-place embedded resources, Settings, Friends, notifications, Pro checkout, lesson dialogs, long lists and dynamically added widgets separately: they are not covered just because parent tab has a skeleton.
- [x] Record actual before/after filmstrip, LCP/CLS/INP and API/SQL p50/p95 measurements. Keep unverified product-wide acceptance open. **Before: task 1.3 (below):** filmstrip, LCP, CLS and the INP proxy. Each group 2 task records its after with the same harness and targets. API p50/p95 is in the backend tasks (4.1–4.4).

## Implementation / verification checkpoints

- [x] Identified course startup blocker: original shared source has a full-screen splash and a single `…` placeholder, and waits for the authenticated map before calling `renderAll`.
- [x] Reconciled against main `e5026949` and later `9b75f132` (Foundation audio success and PWA transient map retry retained): **one authoritative native PWA first paint** remains in shared `app/static/course-v3.html`, guarded by PWA path/CSS, while Telegram retains its original splash. Removed the redundant response-side injected skeleton from `pwa_auth.py`. The authenticated backend route still owns session/CSRF and never injects user/Pro state into static shell. Main Li Onboarding and runtime scripts are preserved. Latest reconciled HEAD requires new Chromium/WebKit, Mini App, auth, Postgres and Android CI.
- [x] Replace PWA-only course placeholder with layout-sized neutral skeletons and visible brand/nav; don't show account or Pro data before the map verifies owner.
- [x] PWA-only splash no longer hides the authenticated shell while waiting for the map, and nav remains inert until verified map or terminal auth/error state settles.
- [x] Unit regression tests check source isolation, ETag revalidation, 304, and non-course screens.
- [x] Browser slow-network filmstrip and LCP/CLS measurements (baseline and after). Baseline: task 1.3 (below). After: each group 2 task.
- [x] Verified Friends API failure discarded reserved invite/summary/row placeholders on PWA; now failed Friends GET and local Retry retain the same independent geometry while preserving Telegram's existing error UI. Added Chromium/WebKit mock-503 → error-anchor → retry → success regression. Latest-head CI pending.
- [x] Independent Rating and Friends loading boundaries: in-flight deduplication, no premature empty state on locale re-render, per-section skeletons, and separate failure/retry paths.
- [x] Profile accuracy placeholder while its own API is pending; on successful response replace the placeholder without blocking the profile header, navigation, account controls or Pro gate.
- [x] Verified duplicate PWA Voice quota GET on locale re-render while the first request is pending; reuse a single in-flight Promise, then fetch fresh quota on a later visit. Chromium and WebKit mocked-route regression covers both cases; Telegram transport is unchanged.
- [x] Verified the Course XP goal ring previously called both `App.show('profile')` and `renderProfile()`, even though navigation already renders Profile; now the click performs one render. Added a real Chromium/WebKit synchronous call-count and screen-navigation regression; no access/Pro/Trial code changed. Latest-head CI pending.
- [x] Confirmed offscreen Profile repaint via course-progress refresh and post-onboarding Trial callback despite PWA lazy-render contract. PWA now defers both Profile paints until the Profile tab is active; Telegram Mini App behavior remains eager. Added Chromium/WebKit regression for initial onboarded Course and progress refresh. Run latest-head CI before release.
- [x] Source-verified account-switch failure: authenticated Voice status responses now identify the owner and both inline/standalone PWA Voice clients reject changed owner or 401 before displaying quota. Added API and Chromium/WebKit regression cases; latest-head CI is pending.
- [x] Code-confirmed PWA Voice empty-status failure: HTTP 503, malformed/missing quota and network rejection no longer leave the quota area silently hidden. It now has a localized independent loading/error/retry state; only browser PWA behavior changes, existing Telegram Voice requests stay untouched. Added Chromium/WebKit mocked HTTP failure-and-recovery regressions (latest-head CI pending).
- [x] Confirmed unbounded pending Voice GET after stalled network: PWA Voice quota now uses the existing 10-second `boundedSectionRequest` with an abortable fetch and the same section-local retry. Chromium/WebKit stalled-route regression advances a virtual browser clock, verifies retry, and confirms the next owner-verified response renders. Telegram Voice unchanged; latest-head CI pending.
- [x] Verified unnecessary initial PWA Practice DOM work: `renderAll()` previously built six offscreen Practice cards on the Course first paint, although `App.show("mashq")` already has a first-visit renderer. PWA now defers these cards until that first visit, retains Telegram eager behavior and locale refresh for previously mounted Practice, with real Chromium/WebKit behavioral assertions. This establishes avoided DOM work, not a measured LCP/p95 improvement.
- [ ] Split **additional optional course-map sub-sections** into independent API boundaries only after access/query dependency and row-lock analysis.
- [ ] Audit and convert genuinely offscreen images to responsive WebP/AVIF without regressing visible mascot/brand.
- [ ] All affected iPhone Safari flows with live-like latency, including auth replacement and Pro/lesson updates.

## Repeatable lab profile (learner PWA)

One command measures the learner PWA under the same conditions every time.
Use it for every before/after claim (OpenSpec `perf-pwa-android-backend`,
task 1.1):

```bash
.venv/bin/python scripts/measure_pwa_lab.py --out lab.json
```

- **Fixture:** `flow_fixture`, the existing e2e `ScreenPage` (UZ, onboarded,
  Free) extended for task 1.2, served over real local HTTP.
  - The course, practice and Voice HTML are built by production's own
    builders in `app/api/pwa_auth.py`; the exam by the exam service.
  - `--parts` selects what runs; the default `all` takes about 41 minutes.
    - `launch`, `flows` (the 1.2 learner actions at `--flow-widths`, 390)
      and `entry` (the entry pages);
    - the task 1.3 parts: `tabs` (at `--tab-widths`, 320/390/430),
      `layers`, `search`, `swipe`, `answers`, `pro`, `refresh`, `blocking`
      (lab-only removal of each `<head>` resource, `--blocking-runs` cold
      loads each), `film` and `sdk`.
  - Every action records the console errors and uncaught exceptions it
    raised.
  - No production account or secret is used.
  - The only outside request is one fetch per run of the cdnjs icon
    stylesheet. It is then served like every other file.
- **Network:**
  - One shared link, shaped on the server: 150 ms to the first byte of each
    response, 1.6 Mbps down. Chromium and WebKit see the same network.
  - TLS setup is not modelled. Real-user launch timing (task 1.4) covers it.
- **Delivery mirrors production** (`app/main.py`, `app/api/pwa_auth.py`):
  - gzip for every body of 1 KB or more;
  - HTML: `private, no-cache` plus ETag/304;
  - `immutable` for versioned files, `/assets/` and the offline word-audio
    scripts;
  - `no-store` for API answers;
  - the real service worker.

  The run stops if the browser does not receive these headers.
  `tests/test_measure_pwa_lab.py` pins the rules in the CI guard. On
  2026-11-22, all 38 static URLs of a cold launch matched production's
  `Cache-Control` and `Content-Encoding`.
- **Browsers:**
  - Chromium with a 4× CPU slowdown. Playwright cannot slow WebKit's CPU,
    so WebKit runs at full speed.
  - 320, 390 and 430 × 844 px, DPR 2, touch.
- **Cold and warm:**
  - Cold is a new browser context.
  - Warm re-navigates the same page, so the HTTP cache and the service
    worker apply. Playwright's WebKit keeps its HTTP cache only within one
    page.
  - The warm launch is measured after the worker's warm-up and after the
    first launch under the worker's control, which is reported as the
    takeover.
  - An action part starts in a first session. The worker's warm-up is held
    back, so the files it would cache are not cached yet. `layers` and
    `pro` also open their layers as a returning learner, after the warm-up;
    `refresh` runs only that way.
- **Metrics:**
  - Recorded inside the page from navigation start: FCP, LCP, CLS
    (`unsupported` where the engine has no entry type), course-ready
    (`MAP.authenticated`) and response end.
  - Recorded at the server: network KB and requests.
  - Each figure is the median of three cold/warm pairs.
- **Not covered:** a real iPhone, a weak Android phone and production
  latency. Real-user timing and owner device QA cover those.

**Launch baseline, 2026-11-22.** Measured at `fbbdfde9` (main `50231bee`
plus plan docs only). Each figure is the median of 6 launches (two full
runs). Times in ms, sizes in KB.

| Engine | Width | Cold FCP | Cold LCP | Cold course-ready | Cold KB | Warm FCP | Warm course-ready | Warm KB |
|---|---|---|---|---|---|---|---|---|
| Chromium 153 (4× CPU) | 320 | 1282 | 3682 | 3432 | 608–646 | 288 | 665 | 4.4 |
| Chromium 153 (4× CPU) | 390 | 1238 | 3790 | 3578 | 608–646 | 296 | 686 | 4.4 |
| Chromium 153 (4× CPU) | 430 | 1242 | 3844 | 3618 | 646 | 302 | 702 | 4.4 |
| WebKit 26.6 | 320 | 2190 | 2470 | 3697 | 647 | 266 | 682 | 4.4 |
| WebKit 26.6 | 390 | 2178 | 3683 | 3658 | 647 | 260 | 682 | 4.4 |
| WebKit 26.6 | 430 | 2156 | 3712 | 3682 | 647 | 256 | 665 | 4.4 |

- **Repeatability:** the two runs agree within 7.5% on FCP and course-ready.
- **CLS:**
  - Chromium: ≤0.011 in all 36 launches.
  - WebKit: has no layout-shift entries, so the WebKit geometry regressions
    remain its stability check.
- **Warm launch:** the HTML answers 304, and every asset comes from cache.
- **Chromium's cold size varies by 38.5 KB.** The icon stylesheet is a
  non-blocking `media=print` load with low priority, and it sometimes
  finishes after the measurement window.
- **Per-action baselines** (tab switch, layers, search, swipe-back, lesson
  open, exercise advance) are recorded in task 1.3, below.

**Action readings, 2026-11-23 (task 1.2).** Measured at `ff244e04` with
`--parts flows,entry`, at 390 px, as the median of 3 runs per engine. These
are the first readings. Task 1.3 adds a second run and the targets.

How the actions are timed:
- **Ready:** from the tap (pointerdown) to the ready state, plus one frame,
  so the change is painted.
- **Parent only:** how long the practice entry was the only thing visible,
  before the page frame was revealed.
- **Panda:** how long the lesson-entry or study-preparing panda was
  visible. Every run that waits showed it.

Times in ms; Chromium has the 4× CPU slowdown.

| Action | Chromium ready | Chromium parent only | Chromium panda | WebKit ready | WebKit parent only | WebKit panda |
|---|---|---|---|---|---|---|
| Lesson open → first card | 828 | — | 804 | 826 | — | 812 |
| Exercise advance | 27 | — | 0 | 26 | — | 0 |
| Lesson finish → result | 385 | — | 0 | 228 | — | 0 |
| Recognition, first / repeat | 1733 / 947 | 1731 / 933 | 1718 / 920 | 1934 / 950 | 1913 / 933 | 1898 / 918 |
| Pronunciation, first / repeat | 1004 / 831 | 990 / 819 | 975 / 806 | 1047 / 834 | 1031 / 817 | 1015 / 802 |
| Memorize, first / repeat | 1115 / 716 | 1112 / 708 | 1105 / 691 | 3053 / 747 | 3020 / 730 | 3017 / 719 |
| Test centre, first / repeat | 285 / 203 | 271 / 190 | 257 / 176 | 283 / 201 | 268 / 189 | 252 / 174 |
| Test exam start | 241 | — | 222 | 279 | — | 250 |
| Mistakes, first / repeat | 604 / 522 | 596 / 507 | 581 / 493 | 612 / 556 | 597 / 538 | 581 / 522 |
| Mistakes review start | 190 | — | 170 | 196 | — | 165 |
| Voice → opening line, first / repeat | 1818 / 906 | 804 / 300 | 793 / 286 | 1763 / 879 | 790 / 338 | 775 / 323 |

First paint of pages opened directly. Ready means:
- **Login:** the provider buttons are shown.
- **Li onboarding:** the first scene and its button are shown.
- **Course onboarding:** the start button is shown.

| Page | Chromium FCP / ready, cold | Chromium warm | WebKit FCP / ready, cold | WebKit warm |
|---|---|---|---|---|
| Login | 432 / 819 | 396 / 751 | 476 / 864 | 378 / 749 |
| Li onboarding | 528 / 770 | 264 / 483 | 771 / 796 | 288 / 500 |
| Course onboarding | 744 / 1021 | 220 / 260 | 1049 / 1049 | 279 / 278 |

What the readings show, as input for 1.3 and group 2:
- **Practice pages reveal only when ready.** The parent-only time is almost
  the whole wait, and the panda shows for all of it. That includes the Test
  centre (≈0.25 s) and both session starts (0.17–0.25 s), which are under
  the 300 ms panda bar (task 2.5).
- **Lesson open:** the panda shows for ≈0.8 s, which includes the 720 ms
  minimum.
- **Slowest first opens:**
  - Recognition: 1.7–1.9 s.
  - Memorize on WebKit: 3.1 s, against 1.1 s on Chromium. It has no PWA
    tile today.
  - Voice: 1.8 s to the opening line. The frame is revealed at 0.8 s; the
    rest is the microphone and the session start.
- **Not modelled:**
  - first-time TTS synthesis (a cached phrase is served);
  - CSP on the three entry pages;
  - the live voice relay (fake microphone, `live_available: false`).

**Baselines and targets, 2026-11-23 (task 1.3).** Measured on the app code
of `ad11cc71` with `--parts all` in two full runs, plus two runs of
`--parts refresh,pro` (below). Each figure is the median of 6 runs (3 per
run), at 390 px unless stated. The launch and the tabs were also measured at
320 and 430 px. These readings replace the 1.2 table above as the baseline.

How the runs were set up:
- **First session:** each action part starts from a cold launch whose icon
  font has arrived. Its context drops the service worker's background
  warm-up, so a first open means "files not cached yet" on a quiet link.
  - In 1.2, the icon font and the warm-up shared the link with the actions.
    That is why 1.2 shows WebKit Memorize at 3.1 s and Recognition at
    1.7–1.9 s: on a quiet link they take 1.04 s and 1.43–1.60 s.
- **Returning learner:** the warm-up is done, and one launch has already run
  under the worker's control. Dictionary, Phrases, checkout and trial are
  opened in this state too. Pull-to-refresh is measured only in this state.
- Times are in ms. Chromium has the 4× CPU slowdown.
- **Repeatability:** the two full runs agree within 12.6% on every reading of
  100 ms or more, and most agree within 5%. Readings under 100 ms agree
  within 10 ms. The two `refresh,pro` runs agree within 4.1%.
- **Errors:** no console or page error in any action, launch or part, on
  either engine. This is the "no new error" baseline for every group 2
  package.
  - One earlier run, which did not wait for the worker to take control, logged
    a WebKit error `…/iphone-pwa/sw.js due to access control checks.` A pull
    had reloaded the page while the worker was registering.
  - The registration already catches its failure; WebKit still reports the
    aborted fetch.

How each target is set (design decision 12). The harness computes it for
every action and engine (`with_targets` in `scripts/measure_pwa_lab.py`):
- **Bounds:**
  - an interaction (tap to the first visible response): 200 ms;
  - an opening (tap to a usable screen): 1000 ms;
  - a cold launch to the shell: 1500 ms;
  - a warm launch and refresh-to-settled have no bound: they keep their
    baseline.
- **Inside its bound,** a reading may not get more than 10% worse: the target
  is the baseline + 10%, never above the bound.
- **Outside its bound,** the target is the bound. The owning task reaches it,
  or records an owner-approved exception with the evidence. These readings
  are **bold** below.

**Launch.**

| Engine | Width | Cold shell (FCP) | Cold course ready | Cold icons visible | Warm FCP | Warm course ready | Warm icons | Cold shell target |
|---|---|---|---|---|---|---|---|---|
| Chromium | 320 | 1198 | 3564 | 8338 | 256 | 618 | 285 | 1318 |
| Chromium | 390 | 1194 | 3544 | 8198 | 240 | 602 | 268 | 1313 |
| Chromium | 430 | 1198 | 3579 | 8175 | 252 | 592 | 272 | 1318 |
| WebKit | 320 | **2152** | 3679 | 8744 | 212 | 612 | 251 | 1500 |
| WebKit | 390 | **2157** | 3613 | 8662 | 197 | 591 | 238 | 1500 |
| WebKit | 430 | **2138** | 3666 | 8740 | 209 | 611 | 252 | 1500 |

- **LCP element:** the Foundation card's description
  (`.foundation-entry .ft small`), at ≈3.8 s on Chromium and 3.65–3.70 s
  on WebKit. On WebKit at 320 px it is `body.hsk-scene-page`, at 2.43 s.
- **Warm launch target:** no bound, so each warm reading's target is that
  reading + 10%.
- **CLS:** 0.0001 on Chromium. WebKit has no layout-shift entries.
- **Size:**
  - cold: 662 KB in 46–48 requests;
  - warm: 16.9 KB in 8–9 requests, with the HTML answered 304.
- **Chromium's cold first paint has two modes:** 0.91–0.96 s or
  1.18–1.35 s, with a median of 1.19 s. It is fast only when the four
  character scripts arrive in time (head table below).
- **Warm-up:** after a first launch, the worker's warm-up downloads
  1586 KB (Chromium) or 1879 KB (WebKit). It finishes 24.2–24.4 s or
  30.6–30.7 s after the launch started.
- **Takeover:** the first launch under the worker's control costs 272–280 ms
  and 14 KB on Chromium, and 903–914 ms and 133 KB on WebKit. WebKit fetches the
  course's files again, through the worker. The warm readings above are the
  launches after it.
- **Icons on a first launch:**
  - They appear at 8.2 s (Chromium) and 8.7 s (WebKit), 4.6–5.1 s after the
    course is ready.
  - The icon stylesheet does not block, but its font is one 870 KB woff2 for
    the whole Tabler set. The course uses about 74 of its icons.
  - The `@font-face` has no `font-display`. Until the font arrives, each icon
    slot is empty. After the font's 3 s block period, each one shows a "□"
    box (1.3 screenshots).
  - On a warm launch the icons are visible at 0.24–0.29 s.

**Launch filmstrip, 390 px.** It records the course screen's state on every
frame, with the map request answered at once or held 3 s.

| Engine | Launch | Map | First frame | Shell skeleton | Course content | Icons | Blank or "…" frames |
|---|---|---|---|---|---|---|---|
| Chromium | cold | at once | 194 | 1184 | 3572 | 8190 | none |
| Chromium | cold | held 3 s | 194 | 1142 | 6494 | 8186 | none |
| Chromium | warm | at once | 161 | 234 | 616 | 280 | none |
| Chromium | warm | held 3 s | 164 | 240 | 3646 | 296 | none |
| WebKit | cold | at once | 234 | 2470 | 4747 | 11150 | none |
| WebKit | cold | held 3 s | 240 | 2152 | 6650 | 8648 | none |
| WebKit | warm | at once | 166 | 219 | 576 | 234 | none |
| WebKit | warm | held 3 s | 163 | 208 | 3580 | 226 | none |

- Before the first paint, the browser keeps showing the previous screen:
  blank in Playwright, the launch image on a phone. The filmstrip is judged
  from the first paint.
- From the first paint until the course is ready, every frame shows the
  shell skeleton, on both engines, cold and warm, with the map answered at
  once or held 3 s.

**Actions and targets, 390 px.** The reading is "ready" unless the row says
otherwise.

| Action | Chromium | WebKit | Target Chromium / WebKit | Owner |
|---|---|---|---|---|
| Lesson open → first card | 828 | 810 | 911 / 891 | 2.7 |
| Exercise advance | 29 | 26 | 32 / 29 | 2.7 |
| Lesson finish → result | 337 | 231 | 371 / 254 | 2.7 |
| Recognition, first | **1432** | **1600** | 1000 / 1000 | 2.8 |
| Recognition, repeat | 838 | 854 | 922 / 939 | 2.8 |
| Pronunciation, first | 897 | 918 | 987 / 1000 | 2.8 |
| Pronunciation, repeat | 842 | 848 | 926 / 933 | 2.8 |
| Memorize, first | 972 | **1042** | 1000 / 1000 | 2.8 |
| Memorize, repeat | 678 | 679 | 746 / 747 | 2.8 |
| Test centre, first | 277 | 282 | 305 / 310 | 2.8 |
| Test centre, repeat | 202 | 200 | 222 / 220 | 2.8 |
| Mistakes centre, first | 596 | 614 | 656 / 675 | 2.8 |
| Mistakes centre, repeat | 521 | 517 | 573 / 569 | 2.8 |
| Voice → opening line, first | **1750** | **1723** | 1000 / 1000 | 2.8 |
| Voice → opening line, repeat | 946 | 862 | 1000 / 948 | 2.8 |
| Test exam start | 240 | 280 | 264 / 308 | 2.8 |
| Mistakes review start | 190 | 196 | 209 / 216 | 2.8 |
| Dictionary, first session | **7462** | **8557** | 1000 / 1000 | 2.4 |
| Dictionary, returning learner | 346 | 264 | 381 / 290 | 2.4 |
| Dictionary, repeat | 30 | 32 | 33 / 35 | 2.4 |
| Phrases, first session | 870 | 883 | 957 / 971 | 2.4 |
| Phrases, returning learner | 648 | 624 | 713 / 686 | 2.4 |
| Phrases, repeat | 54 | 31 | 59 / 34 | 2.4 |
| Search 学, slowest keystroke | 88 | 24 | 97 / 26 | 2.4 |
| Search xue, slowest keystroke | 26 | 30 | 29 / 33 | 2.4 |
| Search kitob, slowest keystroke | 27 | 30 | 30 / 33 | 2.4 |
| Inbox, first | 346 | 354 | 381 / 389 | 2.3 |
| Inbox, repeat | 355 | 356 | 391 / 392 | 2.3 |
| Settings, first / repeat | 30 | 30 | 33 / 33 | 2.6 |
| Swipe-back from a layer, drag first frame | 28 | 23 | 31 / 25 | 2.5 |
| Swipe-back from a root tab, drag first frame | 24 | 54 | 26 / 59 | 2.5 |
| Pull-to-refresh, Course: first frame | **420** | **466** | 200 / 200 | 2.10 |
| Pull-to-refresh, Reyting: first frame | **426** | **480** | 200 / 200 | 2.10 |
| Pull-to-refresh, Profil: first frame | **426** | **480** | 200 / 200 | 2.10 |
| Pull-to-refresh, Course: settled | 1936 | 1968 | 2130 / 2165 | 2.10 |
| Pull-to-refresh, Reyting: settled | 2028 | 2132 | 2231 / 2345 | 2.10 |
| Pull-to-refresh, Profil: settled | 2060 | 2160 | 2266 / 2376 | 2.10 |
| Personal review answer, server now | 184 | 190 | 200 / 200 | 2.11 |
| Personal review answer, server held 1 s | **1192** | **1198** | 200 / 200 | 2.11 |
| Mistakes review answer, server now | 192 | 198 | 200 / 200 | 2.11 |
| Mistakes review answer, server held 1 s | **1191** | **1196** | 200 / 200 | 2.11 |
| Limit/Pro sheet, first: plans with an active pay button | 364 | 355 | 400 / 391 | 2.12 |
| Limit/Pro sheet, repeat | 190 | 195 | 209 / 215 | 2.12 |
| Checkout, first session: child first paint | 451 | **1310** | 496 / 1000 | 2.12 |
| Checkout, returning learner: child first paint | 193 | 188 | 212 / 207 | 2.12 |
| Trial, first session: child first paint | 498 | 818 | 548 / 900 | 2.12 |
| Trial, returning learner: child first paint | 270 | 513 | 297 / 564 | 2.12 |
| Login, cold: first paint / ready | 398 / 799 | 434 / 862 | 879 / 948 | new item |
| Login, warm: first paint / ready | 376 / 726 | 364 / 754 | 799 / 829 | new item |
| Li onboarding, cold: first paint / ready | 484 / 787 | 758 / 792 | 866 / 871 | new item |
| Li onboarding, warm: first paint / ready | 270 / 486 | 288 / 514 | 535 / 565 | new item |
| Course onboarding, cold: first paint / ready | 700 / **1008** | 1056 / **1056** | 1000 / 1000 | new item |
| Course onboarding, warm: first paint / ready | 216 / 268 | 278 / 277 | 295 / 305 | new item |

- Every action was measured in all 6 runs on both engines; none is
  unmeasured.
- The entry pages are opened directly. Their target applies to "ready": the
  provider buttons (Login), the first scene and its button (Li onboarding),
  the start button (Course onboarding).
- No task owns the entry pages: "new item" means a reading outside its bound
  becomes a new item, as Course onboarding cold does (findings below).

Tab switches at 320, 390 and 430 px (tap to the tab's first frame):

| Tab | Chromium 320 / 390 / 430 | WebKit 320 / 390 / 430 |
|---|---|---|
| Course, first | 48 / 48 / 50 | 60 / 58 / 62 |
| Course, repeat | 46 / 43 / 43 | 48 / 50 / 48 |
| Mashq, first | 54 / 58 / 55 | 32 / 32 / 28 |
| Mashq, repeat | 28 / 26 / 26 | 26 / 26 / 27 |
| AI Voice, first | 29 / 29 / 30 | 31 / 31 / 32 |
| AI Voice, repeat | 30 / 30 / 30 | 32 / 31 / 32 |
| Reyting, first | 30 / 29 / 28 | 35 / 36 / 36 |
| Reyting, repeat | 29 / 30 / 29 | 30 / 31 / 32 |
| Profil, first | 42 / 40 / 40 | 34 / 32 / 33 |
| Profil, repeat | 30 / 28 / 29 | 35 / 34 / 32 |

Every tab is inside the 200 ms bound at every width. Its target is the
reading + 10%, per width (2.5).

**What each parser-blocking `<head>` resource costs the cold first paint**
(390 px; lab-only removal; the median of 10 cold loads per variant, 5 per
full run):

| Removed | Chromium FCP | Saves | WebKit FCP | Saves |
|---|---|---|---|---|
| Nothing | 1210 | — | 2117 | — |
| `hsk-character-pack.js` | 1212 | −2 | 2107 | 10 |
| `hsk-character-motion.js` | 1198 | 12 | 2108 | 9 |
| `hsk-study-preparing.js` | 1192 | 18 | 2116 | 1 |
| `hsk-lesson-presentation.js` | 1200 | 10 | 2114 | 3 |
| Each of the other nine stylesheets | 1148–1240 | −30 to 62 | 2086–2122 | −5 to 31 |
| `desktop-download.css` | 1062 | 148 (see below) | 2100 | 17 |
| The four character scripts | 1012 | **198** | 2038 | 79 |
| The ten stylesheets | 536 | 674 | 1690 | 427 |
| Everything above | 472 | 738 | 2248 | −131 |

- **No single file costs 100 ms.**
  - `desktop-download.css` only looks like it does. Chromium's first paint
    has two modes, and 5 of that variant's 10 loads landed in the fast mode,
    against 3 of 10 with nothing removed.
  - Its download ends at 716 ms, long before the character scripts
    (1160 ms), so it is not what the paint waits for.
- **The four character scripts, together, cost 198 ms on Chromium:**
  without them, 24 of 25 cold loads across the five 1.3 runs paint in the
  fast mode. On WebKit they cost 79 ms. This is the evidence for 2.9: the
  scripts move as one group, or not at all.
- **The stylesheets style the shell,** so they stay on the first-frame path.
- **WebKit's 1500 ms target cannot be reached by moving head resources:**
  - with every stylesheet removed, it still paints at 1.69 s;
  - with everything removed, at 2.25 s;
  - its first paint comes 0.7 s before the HTML finishes (2.9 s), so it is
    not waiting for the whole document either (findings below).

**Embedded layers, first open** (child = the page in the layer's frame):

| Layer | State | Engine | Child's first paint shows | Child first paint | Child content | Cover removed | Ready |
|---|---|---|---|---|---|---|---|
| Dictionary | first session | Chromium | empty list | 604 | 1690 | 7446 | **7462** |
| Dictionary | first session | WebKit | empty list | 2617 | 2617 | 8552 | **8557** |
| Dictionary | returning | Chromium | empty list | 210 | 314 | 334 | 346 |
| Dictionary | returning | WebKit | content | 210 | 210 | 246 | 264 |
| Phrases | first session | Chromium | skeleton | 407 | 779 | 394 | 870 |
| Phrases | first session | WebKit | skeleton | 418 | 876 | 418 | 883 |
| Phrases | returning | Chromium | skeleton | 203 | 586 | 200 | 648 |
| Phrases | returning | WebKit | skeleton | 181 | 620 | 182 | 624 |

- **Dictionary, first session:** the child shows its words at 1.7 s
  (Chromium) and 2.6 s (WebKit). The parent's cover hides them until the
  frame's `load` event at 7.4 s or 8.6 s. That event waits for
  `hsk-extra.js` (strokes and examples, 1.1 MB gzip), which the page loads
  `async` so that the list can show first. This is the cover that 2.4
  replaces.
- **Dictionary's first child paint is an empty list,** not a skeleton.
  The row placeholders that 2.4 adds (decision 5) fill it.
- **Repeat opens** remove the cover in 14–50 ms and are ready in 30–54 ms.
- **The 150 ms anti-flash window (decision 5) holds:**
  - repeat opens never reach it;
  - a returning learner's first open hands over to the child at 180–210 ms,
    so the cover's bars would show for at most 60 ms before the child's
    matching skeleton.
- **Inbox** shows its loading text for 320–328 ms on the first open and
  again on the repeat open. It is ready at 346–356 ms (2.3). Since 2.3 the
  wait shows notice-shaped placeholder rows instead (section "Inbox loading
  and error states").

**Skeletons on a fast open** (how long placeholders stay visible, and whether
their pulse is one synchronized wave):
- **Rating:**
  - The first open shows the placeholders for 152–169 ms, at all three
    widths on both engines. The content settles at 193–215 ms.
  - Every repeat open shows them again, for 150–166 ms (findings below).
  - The 28 placeholders pulse as one wave: one animation
    (`hsk-pwa-layout-pulse`) with no phase spread.
  - The content settles in place. In every frame from skeleton to content,
    the podium stays 64 px from the top. Then it fades from 0.82 to full
    opacity over 200 ms, on both engines. Under reduced motion it settles at
    once. (A per-frame probe at 390 px.)
- **Profile:** the first open shows its 2 placeholders for 163–176 ms, as
  one wave. The repeat open shows none.
- **Pro sheet:** its loading state (`.hip-skeleton` or `.hip-loading`) shows for
  286–324 ms on the first open, and again for 146–162 ms on every repeat open
  (2.12, decision 16).
- The Test and Mistakes centres reveal only when they are ready (1.2), so
  there is nothing to flash yet. Their skeletons come in 2.8.

**Other readings:**
- **Search:**
  - the slowest keystroke is ≤30 ms, except the hanzi query on Chromium
    (88 ms);
  - the slowest event, the INP proxy, is ≤64 ms on Chromium and 16 ms on
    WebKit, the smallest duration Event Timing reports;
  - each query returns its results (5, 5 and 2).
- **Swipe-back:**
  - drag frames: p95 18–19 ms on both engines from a layer and on Chromium
    from a root tab; 28 ms on WebKit from a root tab;
  - release to settled: 233–234 ms from a layer, 500–517 ms from a root tab;
  - every release is one history step.
- **Answers:**
  - feedback takes 184–198 ms when the server answers at once;
  - with the server held 1 s it takes 1.19–1.20 s, because the feedback
    waits for the server (2.11).
- **Pull-to-refresh** (as a returning learner):
  - today's pull reloads the whole page: a 238 KB HTML answer with status 200
    on every pull;
  - the first new frame comes 420–480 ms after the release, and the content
    settles at 1.94–2.16 s;
  - in a first session on WebKit, the first pull is also the worker's
    takeover, and its first frame takes 2.25 s.
- **Pro, trial and checkout:**
  - the sheet's first frame comes 62 ms (Chromium) or 91 ms (WebKit) after
    the tap, and 26–38 ms on a repeat open;
  - checkout is one of the warm-up's pages. In a first session WebKit fetches
    its files again through the worker (as in the takeover): 1.31 s against
    0.45 s on Chromium. After the warm-up it takes 0.19 s on both;
  - trial is not a warm-up page: 0.50 s or 0.82 s in a first session, and
    0.27 s or 0.51 s as a returning learner.

**`telegram-web-app.js` in the child pages** (cold and warm, with the script
and with it removed in the lab):

| Page | Engine | Cold FCP with / without | Warm FCP with / without | Main-thread time, cold / warm |
|---|---|---|---|---|
| Dictionary | Chromium | 1090 / 984 | 216 / 204 | 11 / 4 |
| Phrases | Chromium | 1030 / 904 | 212 / 196 | 11 / 5 |
| Dictionary | WebKit | 2862 / 2282 | 203 / 204 | unsupported |
| Phrases | WebKit | 1002 / 920 | 181 / 184 | unsupported |

- **Main-thread time:** 11 ms cold and 4–5 ms warm on Chromium with 4× CPU,
  under the 50 ms rule. So there is no follow-up to defer it.
- **Download:** the cold difference is the extra parser-blocking download on
  this link, not script time:
  - 106–126 ms on Chromium;
  - 82 ms on WebKit Phrases and 580 ms on WebKit Dictionary.
- **Warm:** the difference is ≤16 ms.

**Findings that no task in this change owns yet (for the owner):**
1. **Icon font on a first launch.** Icons appear 4.6–5.1 s after the course
   is ready. Until then their slots are empty, then "□" boxes. The cause is
   one 870 KB font for about 74 icons, with no `font-display`.
2. **The worker's warm-up shares the link with the first session** for
   24–31 s (1.6–1.9 MB). An action in that window waits behind it. For
   example, a WebKit Recognition repeat took 3.4 s in such a run.
3. **WebKit worker takeover.** The first launch under the worker's control
   costs 0.9 s and 133 KB on WebKit, against 0.27 s and 14 KB on Chromium.
   This may be how Playwright's WebKit keeps its cache. A real iPhone (5.1)
   shows whether Safari pays it.
   The same refetch makes a first-session checkout open take 1.31 s on
   WebKit, against 0.45 s on Chromium.
4. **Rating repeat open shows the placeholders again** for about 160 ms;
   Profile's repeat open does not. Evidence: the skeleton readings above.
5. **Course onboarding, cold:** 1.01 s (Chromium) and 1.06 s (WebKit), over
   the 1000 ms bound.
6. **The 2.5 performance gate is below today's baseline.** The gate requires
   drag frames at p95 ≤16.7 ms on Chromium 4×. Today's layer and root-tab
   drags already run at 18–19 ms there, and the root-tab peek is not built
   yet. As written, 2.5 would stop and report on today's code.
7. **WebKit's cold shell (2.15 s) is not held by the head resources** (head
   table above). 2.9 can reach 1500 ms on WebKit only by finding what holds
   that first paint, or by an owner-approved exception. Real-user launch
   timing (1.4) shows whether real iPhones are affected.
8. **The Telegram SDK's download** delays the cold first paint of Dictionary
   and Phrases by 0.08–0.58 s. Its script time is under the 50 ms rule, so
   1.3 opens no follow-up. The owner can open one on the download cost.

**Owner decisions on these findings (2026-11-23),** recorded in the OpenSpec
design ("Decisions on the 1.3 findings"):
1. Icon font: a subset served by the app (task 2.14).
2. Warm-up: it starts after the first launch has finished (2.15).
3. WebKit takeover: no fix now; 1.4 records whether the worker controls
   the launch.
4. Rating repeat open: shows the list it has and refreshes in place (2.16).
5. Course onboarding, cold: an approved exception; its target is the
   reading + 10%.
6. 2.5 frame gate: p95 ≤19.8 ms, today's root-tab drag + 10%.
7. WebKit cold shell: 2.9 moves the four character scripts; the WebKit
   target is decided with 1.4's data.
8. Telegram SDK: removed from Dictionary and Phrases on the PWA path only
   (2.4).

**Still open after 1.3:**
- Real Safari on an iPhone (5.1) and real-user timing (1.4).
- Reduced motion, failed requests and account switch per screen: the
  condition matrix (2.13, "Condition matrix" below) names each one's test
  or owning task.
- Not timed: the Friends sub-tab, and the shimmer inside the Phrases child.
- "After" readings: each group 2 task records its own, with this harness and
  these targets.

## Real-user launch beacon (task 1.4)

The PWA course (`/iphone-pwa/course` only, never the Telegram Mini App) sends
one `clog()` beacon per page load to `POST /api/v3/clientlog`. The server
writes it as one line:
`CLIENTLOG event=pwa_launch msg=<launch> <html> ctx={...}`.

**When.** The beacon goes 10 s after the course is ready, or earlier when the
page is first hidden or left. Course ready is the moment the verified map has
rendered and the start tab is shown. Nothing is sent in these cases:
- the course map fails, or the session sends the learner back to sign-in;
- onboarding redirects;
- the page was hidden before the course was ready, because background
  timers distort its timings.

There is no retry. A page restored from the back-forward cache sends nothing
new.

**`msg`** is two words:
1. Launch: `cold` when more than half of the page's versioned (`?v=`)
   scripts and styles came over the network (`transferSize > 0`); otherwise
   `warm`.
2. HTML: `200` (the body was downloaded), `304` (revalidated: the headers
   only), or `cache` (`transferSize` is 0).

Either word is `na` when the browser does not report `transferSize`.

**`ctx`** holds 14 keys, the endpoint's limit. Times are milliseconds from the
start of the navigation, as whole numbers. An empty value means the browser
does not report that entry type.

| Key | Value |
|---|---|
| `ua` | User agent (from `clog()`) |
| `plat` | `standalone` (Home Screen app) or `browser` |
| `tgver` | Empty on the PWA (from `clog()`) |
| `page` | `/iphone-pwa/course` (from `clog()`) |
| `ttfb` | Navigation `responseStart` |
| `html_end` | Navigation `responseEnd` |
| `fcp` | First contentful paint |
| `lcp` | Largest contentful paint up to the beacon |
| `cls` | Layout shift up to the beacon, 3 decimals |
| `slowest_event` | Longest Event Timing duration up to the beacon (≥16 ms; `0` if none) |
| `ready` | Course ready |
| `sw` | `1` if the service worker controlled the page when it started, else `0` |
| `kb` | Same-origin KB reported by the page up to the beacon: HTML, scripts, styles, API answers, images. The icon font from cdnjs is not counted |
| `vp` | Viewport width class: `320` (<375 px), `390` (375–413), `430` (414–599), `tablet` (600–1023), `desktop` |

The beacon carries no account ID, name, text, query or token.

**Engine notes, from the lab cross-check (2026-11-23, 390 px).** The beacon
and the lab harness were read on the same launches.
- **Chromium:** `fcp`, `lcp`, `ready` and `html_end` match the lab within
  1 ms on cold, takeover and warm launches. `msg` was `cold 200`, then
  `warm 304`, then `warm 304`.
- **WebKit:** `fcp`, `lcp` and `html_end` match the lab within 1 ms. `ready`
  is 26–58 ms earlier than the lab's, because the lab polls for the rendered
  course. `msg` was `cold 200`, then `warm cache` (takeover), then
  `warm cache`.
  - When the worker answers the page, WebKit reports `ttfb` as 0.
  - WebKit also counts worker-served responses in `kb`.
  - So, for the 4.4 TTFB comparison, use only launches with HTML `200` or
    `304`.
  - A takeover shows as `sw=1` with a slower `fcp` than other `sw=1`
    launches.
- **Lab only:** the lab serves the icon font from its own origin, so its
  WebKit `kb` includes it. Production serves it from cdnjs, which `kb` leaves
  out.

**Reading.** Use `railway logs` filtered on `CLIENTLOG event=pwa_launch`
(memory: `railway-logs-debugging`). Group by `plat`, `sw`, `vp` and `msg`.
Report p50 and p75 of `fcp`, `lcp`, `ready` and `ttfb`.
- **The readings after deploy** (owner, 2026-11-29: about 6 days are
  enough). Every deployment since #347, 2026-11-23 09:20 to 2026-11-28
  14:28 UTC: 78 launches, 70 at `390` and 8 at `430`. p50 / p75, ms:

  | Group | Launches | `ttfb` | `fcp` | `lcp` | `ready` |
  |---|---|---|---|---|---|
  | All | 78 | 1113 / 1634 | 2611 / 3324 | 3954 / 4426 | 3654 / 4303 |
  | Home Screen, worker (`standalone`, `sw=1`) | 51 | 1552 / 2056 | 2846 / 3470 | 4050 / 4709 | 3902 / 4632 |
  | Home Screen, no worker (`sw=0`) | 7 | 456 / 716 | 1355 / 2904 | 3307 / 4125 | 2861 / 3762 |
  | Browser, no worker | 17 | 579 / 702 | 1655 / 1807 | 1860 / 2364 | 2255 / 2488 |
  | Browser, worker | 3 | 443 / 519 | 689 / 820 | 955 / 955 | 1281 / 1289 |

  - `msg`: 56 `warm` and 22 `cold`. The HTML word was `200` on all 78: no
    launch revalidated the course HTML (`304`) or took it from the cache.
  - `ttfb` is 0 on 9 Home Screen worker launches (`kb` 33–60, the
    worker-answered case above). They are left out of `ttfb` only.
  - `lcp` and `slowest_event` are empty on 11 launches from engines
    without those entries (older Safari, in-app browsers). `cls` is empty on
    all 78: WebKit has no layout-shift entries.
  - Kept outliers: two Home Screen launches with `ttfb` 11.4 s and 13.6 s,
    and one whose first paint came at 76.9 s. They move p95, not p50/p75.
  - **Finding for decision 3: Safari pays the worker takeover.** On the
    Home Screen, a launch the worker controls gets the first HTML byte
    about 1.1 s later (`ttfb` p50 1552 against 456 ms) and is course-ready
    about 1 s later (p50 3902 against 2861 ms) than a launch without it.
    The browser without the worker is ready at p50 2255 ms.
  - These worker launches are the everyday case (51 of 78). Each one
    downloads the full HTML (`kb` p50 297), never a `304`.
  - Whether to act is the owner's decision (decision 13, the WebKit
    target); nothing is changed here. The no-worker Home Screen group is
    small (7 launches).
- **Tests:** `tests/e2e/test_pwa_launch_timing.py` (Chromium and WebKit).
  - One beacon after ready, with only these keys and no account data.
  - It is sent at once when the page is hidden, and never twice.
  - None when the map fails, when the page was hidden before ready, or in
    the Telegram Mini App.
- **The lab:** `scripts/measure_pwa_lab.py` keeps `/api/v3/clientlog` out of
  its network log, so the beacon never adds a request to a measured window.

## Inbox loading and error states (task 2.3)

`iphone-pwa-notices.js` and `iphone-pwa-glass.css`; no new copy.
- **Pending:** the list is `aria-busy="true"` and shows three placeholder rows
  in the notice row slot: a title line and two body lines of the shared
  `pwa-layout-ink`, pulsing with `hsk-pwa-layout-pulse`, hidden from
  assistive technology. The old loading text ("Hisoblanmoqda...") is gone.
- **Ready:** the list waits for both feeds, then draws the merged,
  date-sorted list once (no re-sort in view). The rows fade from 0.82 to
  full opacity over 200 ms; at once under reduced motion.
- **Error:** the existing `subscriptionPage.error` text stays, with a retry
  button below it labelled `courseLoadError.btn` (reviewed UZ/RU/TJ). If one
  feed loaded, its rows stay and the error sits below them.
- **Retry:** reads only the failed feeds again, in place. Rows already shown
  stay; the retried feed gets one placeholder row below them (three if
  nothing is shown). It never opens the payment dialog. Closing the inbox
  still drops late answers, and every owner check in `fetchFeed` is
  unchanged: a changed owner closes the inbox and goes to sign-in.

**Geometry** (`tests/e2e/test_pwa_inbox_states.py`, Chromium and WebKit, 320,
390 and 430 px): title, Back and list move 0 px from placeholder to content.
The first row keeps its slot (top, left edge, width: 0 px). A placeholder row
is 86 px, the height of a notice with a two-line body. A notice with a
one-line body is 68 px, so the rows below the first move up 18 px per row.
This is content-sized height below the first row (the "unknown list lengths"
rule); the test allows it on the first row's height only (≤24 px).

**Lab, Inbox open at 390 px** (`measure_pwa_lab.py` profile, 6 runs per
engine, median ms; before → after):

| Open | Placeholder first shown, Chromium | WebKit | Ready, Chromium | WebKit | Target |
|---|---|---|---|---|---|
| First | 13.5 → 13.0 | 13.0 → 13.5 | 346 → 361 | 364 → 364.5 | 381 / 389 |
| Repeat | 14.0 → 13.5 | 13.5 → 14.0 | 348 → 347.5 | 362 → 364 | 391 / 392 |

The timing is unchanged within run-to-run noise, and both engines stay inside
the targets. What changed is what the learner sees during the ~320 ms wait.

## Dictionary and Phrases cover (task 2.4)

PWA path only (`PWA_COURSE_HOST`). Telegram keeps its pre-warm and its
status text. No new copy.

- **Before the child paints,** the course covers the layer with the child's
  first viewport:
  - a working Back, in the child's own box and glyph (←);
  - for the Dictionary, the real title: `dictionaryPage.title`, the child's
    own string;
  - after 150 ms, the bars, so a fast open never flashes them.
    - Dictionary: the search field, the count, and word rows (hanzi, pinyin,
      meaning, level pill) in the 88 px row slots, in the shared
      `pwa-layout-ink` and pulse.
    - Phrases: the search field, the two category chips, and rows that copy
      the child's own static `.phrase-skeleton`, so the handoff changes
      nothing.

  The cover shows no other visible text. Its `role="status"` keeps the
  `resourceFrame.loading` label for screen readers, visually hidden.
- **One geometry source:** `LAYER_COVER` in `RESOURCE` (`course-v3.html`)
  holds the child's measured PWA layout: Back, title, field, chips, and row
  top, height and gap.
  - `tests/e2e/test_pwa_layer_cover.py` compares it with the child at 320,
    390 and 430 px on Chromium and WebKit. The header and the first three
    rows must agree within 2 px.
  - If a child's layout changes, that test fails until the table follows.
- **Reveal:** the PWA layer response (`_pwa_layer_html` in
  `app/api/pwa_auth.py`) adds a signal before `</body>`. After two
  animation frames, so after the first paint, it calls
  `RESOURCE.layerPainted(window)`. The course then hides the cover and wires
  the child's swipe. The iframe `load` stays as the fallback, for example for
  an older page cached without the signal.
- **Error:** the cover shows `courseLoadError.body` with Retry
  (`courseLoadError.btn`) and keeps Back:
  - after 20 s without the signal;
  - at once, when `load` brings a page that is not the layer, such as the
    browser's network error page.

  Retry rebuilds the frame and the cover.
- **No Telegram SDK on the PWA path:** `_pwa_layer_html` drops the
  parser-blocking `telegram-web-app.js` from `/iphone-pwa/dictionary` and
  `/iphone-pwa/phrases`. Every `Telegram.WebApp` use in both pages is
  guarded (`window.Telegram && window.Telegram.WebApp`), checked before the
  change. Telegram's `/hsk-lugat.html` and `/hsk-gaplar.html` keep their
  bytes, the SDK included.
- **Why the Dictionary page has no static placeholder rows** (a change from
  design decision 5): its static header is in Uzbek until its init localizes
  it and draws the list, in the same task. So the signal comes after init,
  and the cover hands over straight to the real rows. Static rows in the
  child would never be seen, so the shared file stays as it is. Phrases
  already draws its own skeleton, and the cover matches it.

**Lab, 390 px** (`measure_pwa_lab.py --parts layers`, 3 runs per engine,
median ms; before → after):

| Open | Chromium ready | WebKit ready | Target, Chromium / WebKit |
|---|---|---|---|
| Dictionary, first | 7396 → 1633 | 8637 → 2545 | 1000 / 1000 |
| Dictionary, repeat | 32 → 32 | 31 → 29 | 35 / 32 |
| Dictionary, returning learner | 366 → 395 | 261 → 285 | 435 / 314 |
| Phrases, first (right after Dictionary) | 894 → 1156 | 875 → 1001 | 1000 / 1000 |
| Phrases, repeat | 55 → 59 | 31 → 31 | 65 / 34 |
| Phrases, returning learner | 634 → 649 | 641 → 619 | 714 / 681 |

- **Dictionary, first open:** the cover used to wait for `load`. That
  includes `hsk-extra.js` (~1.1 MB of strokes and examples), which the page
  loads without blocking after the word list. The cover now goes when the
  list paints: 5.8 s sooner on Chromium, 6.1 s on WebKit. What is left
  (1.5 s and 2.5 s) is the page's own word data on the lab's 1.6 Mbps link.
  It stays over the 1000 ms target, as before, and is outside this task.
- **Phrases and Inbox right after Dictionary:** in the lab order they open
  while the Dictionary's `hsk-extra.js` is still downloading on the same
  slow link. Before, the learner could not leave the Dictionary until that
  download ended. Opened without that download running, both are
  unchanged (Chromium, 3 runs): Phrases first, opened before Dictionary,
  1092 → 1062; Inbox, opened before Dictionary, 361 → 346 (first) and
  347 → 347 (repeat).
- **Returning learner, Dictionary:** 25–30 ms later. The cover now waits
  two frames after the list for the child's paint signal, where `load` came
  slightly earlier on a cached page. Both engines stay within the target.

## Practice entry: the panda only when slow, skeletons for the hubs (task 2.8)

PWA path only (`PWA_COURSE_HOST`, `html.hsk-pwa-practice`). Telegram keeps
its panda at once and its 720 ms lesson minimum. No new copy.

- **One rule for a session start** (design decision 9), passed as options to
  the two existing components:
  - `HSKLessonPresentation.beginLessonEntry(..., showAfterMs:300,
    minVisibleMs:300)` for the lesson entry;
  - `iphone-pwa-practice-boot.js` (`PANDA_AFTER_MS`, `PANDA_MIN_MS`) for
    starts inside an open practice page: again, retry, Test `openExam(...)`
    and Mistakes `startReview(...)`;
  - the course's practice entry (`mountPracticeFrame`) for the first open of
    Recognition, Pronunciation and Memorize.

  For the first 300 ms nothing new is drawn. The overlay is there but
  transparent (`is-waiting`), so a second tap cannot start a second session,
  and the screen the learner tapped from stays: the map, or the finished
  practice screen. A start ready by then opens with no panda. Otherwise the
  panda appears at 300 ms and stays at least 300 ms from its first frame.
  Reduced motion uses the same timing.
- **First open of a word page:** the course entry shows only Back for the
  first 300 ms, then the panda. The frame is revealed when the child is
  ready, but not sooner than 300 ms after the panda's first frame (counted
  from the frame, not the insert, so a slow phone still shows it 300 ms;
  CI WebKit showed 275–285 ms before this). Behind the hidden frame the
  child's own loader takes no part, so the learner sees one loader at a time.
- **Test and Mistakes centres:** no panda. Until the child paints, the
  course draws the centre's first viewport (`PRACTICE_COVER` and
  `practiceCover` in `course-v3.html`), the same way as the Dictionary
  cover (decision 5):
  - Back and the title at once; after 150 ms the bars: the subtitle lines,
    then three exam cards (Test), or the review card, two chips and three
    target rows (Mistakes);
  - the text lines and the review card hold the real strings, hidden, so
    they wrap like the child in every language and width;
  - no other visible text; `resourceFrame.loading` stays for screen readers;
  - after 20 s, or when `load` brings a page that is not the centre, the
    error (`courseLoadError.body`) with Retry (`courseLoadError.btn`) and
    Back. Retry reloads the frame.

  The boot reveals the frame as soon as the centre is in the page, without
  waiting for its data.
- **Mistakes list:** the spinner and "Yuklanmoqda…" become placeholders, on
  the first load and on a category change: the review card (sized by its own
  hidden copy), two chips and three target rows at the list's sizes. "Yana
  ko'rsatish" keeps its button state. Telegram keeps the spinner. A list
  request that hangs keeps the placeholders until the browser ends it, then
  the page's own error with Retry; Back works throughout. (Before, the panda
  covered the page and the 20 s fallback showed.)
- **Boot fallback:** after 20 s the message now has Retry
  (`practiceGateError.retry`, reloads the page) before Back.
- **Changed from the design:** the Test centre gets no child skeleton. It
  draws its exam list in the same task as its first paint (`renderHub()`
  from the URL level), so a placeholder there would never be seen. The
  parent cover hands over straight to the real cards.
- **Known, unchanged:** if a review cannot start for a reason other than the
  limit, the Mistakes page shows its alert and the loader stays until the
  20 s fallback, as before this task.

`tests/e2e/test_pwa_practice_entry.py` (Chromium and WebKit) checks the
timing rule for each start, the one-loader rule in every frame, the cover
against the centre at 320, 390 and 430 px in all three languages (within
8 px), the Mistakes placeholders against the list, both 20 s errors with
Retry, and the Telegram lesson entry.

**Lab, 390 px** (`measure_pwa_lab.py --parts flows`, 3 runs per engine,
median ms, before → after; "before" is the 2.4 commit, measured with the same
lab). Ready is the tap to the session or page on screen; "panda" is when the
panda first became visible, "—" when no run showed it.

| Start | Chromium ready | Chromium panda | WebKit ready | WebKit panda |
|---|---|---|---|---|
| Lesson entry | 810 → 695 | 25 → 376 | 793 → 675 | 13 → 343 |
| Recognition, first | 1361 → 1435 | 13 → 312 | 1581 → 1548 | 14 → 314 |
| Recognition, repeat | 830 → 829 | 14 → 313 | 835 → 831 | 16 → 315 |
| Pronunciation, first | 899 → 883 | 14 → 313 | 914 → 883 | 15 → 315 |
| Pronunciation, repeat | 835 → 830 | 14 → 313 | 847 → 818 | 15 → 315 |
| Memorize, first | 982 → 958 | 7 → 317 | 1027 → 997 | 10 → 303 |
| Memorize, repeat | 680 → 675 | 11 → 308 | 678 → 660 | 10 → 308 |
| Test centre, first | 264 → 270 | 14 → — | 282 → 267 | 15 → — |
| Test centre, repeat | 201 → 201 | 13 → — | 198 → 205 | 16 → — |
| Mistakes centre, first | 601 → 588 | 13 → — | 597 → 593 | 14 → — |
| Mistakes centre, repeat | 514 → 516 | 14 → — | 520 → 526 | 16 → — |
| Test `openExam` | 241 → 240 | 9 → — | 279 → 268 | 13 → — |
| Mistakes `startReview` | 192 → 192 | 8 → — | 196 → 186 | 12 → — |

- **The panda** now appears only after 300 ms, and never for the centres or
  for a start ready within 300 ms. Lesson entry is ~115 ms sooner on both
  engines: the PWA no longer waits for Telegram's 720 ms minimum.
- **Mistakes centre:** the centre's own page takes over from the course's
  cover at 256 ms on both engines; before, the panda covered it until
  587 ms (Chromium) and 581 ms (WebKit).
- **Recognition, first open, Chromium:** 1361 → 1435 in this pair, with runs
  from 1351 to 1437. An earlier pair of the same code measured 1415 → 1413,
  and WebKit is 33 ms faster. Before and after it is over the 1000 ms
  target, which is the page's word data on the lab link, outside this task.
- **Not in this task:** the Voice open (the Voice tab's start button) still
  shows its panda at once (13 ms Chromium, 14 ms WebKit), unchanged.
- **Lab change:** `lab.pandaShown` now also requires every ancestor to be
  opaque (`lab.opaque`). The earlier lab counted the panda inside the
  transparent `is-waiting` overlay as visible, so it reported a panda at
  7–14 ms for starts that never showed one.

## Rating repeat open: the list it has, refreshed in place (task 2.16)

PWA path only (`PWA_COURSE_HOST`). Telegram is unchanged. No new copy.

- **Before:** every return to Course refreshes the course progress, which
  marks Rating for a reload (`ratingLoaded=false`). The next Rating open
  then drew the 28 placeholders again for 150–167 ms, although the
  leaderboard from a moment ago was still in memory (1.3 finding 4).
- **Now:** a repeat open draws the leaderboard this page already verified,
  in the same task as the tap, and asks for the fresh one. When it arrives,
  the rows update in place, with no placeholder frame.
  - Only in-memory state of the current verified session is reused, never
    stored data (rule 6, "Safe cached data"). `applyRatingPayload` records
    the owner (`RATING_OWNER`, the verified `PWA_COURSE_USER_ID`); another
    owner gets the placeholders and its own request. An owner change also
    reloads the page, as before.
  - A failed or timed-out refresh keeps the list on screen, with no error
    card; the next open tries again.
  - The placeholders still show on the first open, after an error, and for
    another owner.

`tests/e2e/test_pwa_progressive_sections.py`
(`test_rating_repeat_open_shows_the_list_it_has_and_refreshes_in_place`, 320,
390 and 430 px, Chromium and WebKit) checks: the kept list in the tap's own
task, one refresh request, no placeholder in any frame, the title, podium,
member count, first row and nav within the layout bound against the first
open, a failed refresh that keeps the list, and an owner change that shows
only placeholders.

**Lab** (`measure_pwa_lab.py --parts tabs`, 3 runs per width, median ms,
before → after; 320 / 390 / 430 px):

| Rating open | Chromium ready | WebKit ready | Placeholders shown |
|---|---|---|---|
| First | 207/196/207 → 208/194/207 | 200/202/201 → 206/206/209 | 152–168 → unchanged |
| Repeat | 180/195/195 → 30/28/30 | 192/197/194 → 32/34/33 | 152–167 → none |

Other tabs are within run spread.

## Pro sheet: no loading text, one request, plans at once on a repeat open (task 2.12, sheet)

PWA path only (`iphone-pwa-inline-pro.js`). The checkout design, colours,
copy and payment logic are unchanged: the price is still the server's, and
`lava/start` sends only the plan and email. No new copy.

- **No loading text.** The sheet draws its header, benefits, plan skeletons
  and the disabled pay button; "Tariflar yuklanmoqda…" stays for screen
  readers only (`role="status"`, visually hidden).
- **As many skeleton plans as the server last sent.** The main view stores
  only its plan count (`hsk_pwa_pro_plan_slots_v1`, 0–2, default 2). Each
  skeleton holds a real card's lines, hidden (term, reference, price, and
  per month on the year card), so it has the card's height at every width.
- **One request instead of two.** On the course page, and in a practice
  frame inside it, the sheet reuses the course's verified actor
  (`pwaCourseActor()`), so the overview no longer waits for its own
  `pwa-auth/session` read. The course's owner check stays: on a return with
  another owner the course leaves for sign-in, sheet included. A standalone
  practice page keeps its own session read.
- **Repeat open.** The last overview for this owner and source shows at once
  from memory and is refreshed quietly; prices update in place. The pay
  button stays disabled until the fresh answer. A failed refresh is a failed
  load (error and Retry): a remembered overview is never paid from.
  - Memory only, because it holds the email; it is dropped when the owner
    changes and after a payment. A remembered paid, pending or blocked
    state is never shown; those opens load as before.
- **Preview lesson.** A preview lesson always opens the sheet at its half.
  At the lesson start the course calls `HSKPwaInlinePro.prefetch` with the
  lesson's source (`v3_locked_lesson`). The request carries `inline_preview`,
  so the server records no analytics entry, and the client sends no event.
  That answer is the opening's fresh answer once, within 10 minutes; later
  opens revalidate.
- **Profile → checkout (owner decision, 2026-11-30).** When Profile opens
  for a learner without Pro (FREE, EXPIRED, TRIAL_ACTIVE, TEMP_ACCESS), the
  course calls `HSKPwaInlinePro.prefetch` with `profile_subscription`, 800 ms
  after Profile so its own reads go first, at most once in two minutes
  (`maxAge`). The request carries `inline_preview`: no visit is recorded.
  - The embedded checkout reads that answer from the course
    (`HSKPwaInlinePro.prefetched`: plans only, the same verified owner, at most
    10 minutes old, a copy). After its own session read confirms the same
    owner, it shows those plans and drops the cover at once.
  - The page stays busy, so the pay button stays off until its own overview
    answer, which records the visit as before. A failed answer shows the
    existing error with no kept prices.
  - Other sources, a campaign, a feedback discount, a receipt resume or an
    inline manual route keep the old path: the cover waits for the answer.
  - Lab, 390 px, the checkout's own answer held 700 ms (3 runs, ms from the
    open to the plans on screen): Chromium 840 → 236/108/250, WebKit 904 →
    147/164/149. `tests/e2e/test_pwa_checkout_prefetch.py`.
- **Server, Lava catalog (all overviews).** After its 60 s TTL the last
  catalog answers the overview at once while one shared read refreshes it,
  for at most 300 s past the TTL and never after a failed read
  (`LavaRuntime.products(allow_stale=True)`). Before, the first overview
  after the TTL waited for that read (up to 3 s). Invoice creation
  (`lava/start`) still waits for a fresh catalog, so a price change reaches
  every new invoice as before. `tests/test_lava_live_pricing.py`,
  `tests/test_lava_payments.py`.

`tests/e2e/test_pwa_pro_sheet.py` (Chromium and WebKit) checks: no visible
loading text in any frame, one overview and no session request on the first
open, the skeleton-to-plans swap within 8 px at 320/390/430, the stored plan
count, a repeat open with plans in the tap's own task and pay disabled until
a changed price arrives, a failed refresh, an owner switch, and the
prefetch.

**Lab, 390 px** (`measure_pwa_lab.py --parts pro`, 3 runs, median ms, before →
after). Ready is the pay button active with no skeleton.

| Sheet open | Chromium ready | Chromium placeholders | WebKit ready | WebKit placeholders |
|---|---|---|---|---|
| First | 358 → 208 | 317 → 162 | 357 → 191 | 286 → 122 |
| Repeat | 193 → 189 | 162 → none | 190 → 191 | 150 → none |

On a repeat open the plans are on screen in the first frame; ready is when
the fresh answer enables the pay button. The checkout and trial layers are
the next part of this task.

## Checkout and trial layers: the child's header at once, revealed at its first paint (task 2.12, layers)

PWA path only (`App.openPwaCheckout` in `course-v3.html`). The checkout and
trial pages, their design, copy and payment logic are unchanged; Telegram's
`/subscription.html` keeps its bytes. No new copy.

- **Until the child paints, the layer is the child's first viewport.** It
  opens with the child's own header at the child's positions: the
  checkout's close, centred "HSK AI PRO" title and help place (main's PWA
  checkout header since PR #363), or the trial's "HSK AI PRO" brand and
  close. Back and close work at once (`pwaCheckoutBack`, the same path
  as the edge Back). After 150 ms, bars shaped like the first screen
  appear: for the checkout the help circle, the three step bars, the title
  and text lines and the price box; for the trial the panda's place and
  the button. There is no visible loading text; `resourceFrame.loading` is
  for screen readers.
- **Reveal.**
  - Checkout: at its first paint, through the layers' existing signal
    (`_PWA_LAYER_READY_SCRIPT` calls `RESOURCE.layerPainted`), which the
    server adds only to the PWA checkout response.
  - Trial: when the page drops `li-trial-pending`, that is, when its intro
    (or its own error) is drawn. The trial's own waiting screen stays under
    the cover, so the learner sees one header from tap to intro.
  - `load` is the fallback. A page that is not ours (the browser's error
    page) shows the error at once.
- **Error.** After 20 s without the child, `courseLoadError.body` with Retry
  (`courseLoadError.btn`); the header and its close stay. A late paint still
  reveals the child.
- **Warm-up.** The trial page (`/iphone-pwa/onboarding/li?embedded=1&offer=trial`)
  joins the service worker's `WARM_PAGES`, next to the checkout.

`tests/e2e/test_pwa_checkout_cover.py` (Chromium and WebKit) checks the
cover against the child at 320/390/430 px in uz, ru and tj: the header
within 2 px and the panda's place within 4 px. It also checks that there is
no loading text, that the checkout reveals before its `load` and the trial
only after its waiting screen, that Back and close work before the child
exists, the 150 ms bar window, the 20 s error with Retry, and a failed
request.

**Lab, 390 px** (`measure_pwa_lab.py --parts pro`, 3 runs, median ms, before →
after). The child paint is the tap to the child page's first contentful
paint.

| Layer open | Chromium child paint | WebKit child paint |
|---|---|---|
| Checkout, first | 449 → 470 | 1295 → 1306 |
| Checkout, returning | 189 → 192 | 188 → 187 |
| Trial, first | 454 → 499 | 815 → 805 |
| Trial, returning | 269 → 254 | 520 → 516 |

- **The child's own paint is unchanged** within run-to-run spread (Chromium
  trial, first: 434–518 ms across runs). The cover does not make the child
  faster; it fills the wait.
- **What changes is the layer's first frame**, 22–37 ms after the tap: it
  now shows the child's header and a working close instead of empty paper.
- **Still over target: the checkout's first open on WebKit** (1306 ms, target
  1000 ms). The checkout's head loads three parser-blocking scripts: the
  Telegram SDK and two i18n catalogs. Which of them holds the paint is not
  measured yet. The 1.3 owner decision removed the SDK from Dictionary and
  Phrases only, so the checkout page needs its own owner decision. The owner
  asked for it on 2026-11-29; see "Open speed and smoothness" below.

### Open speed and smoothness (owner, 2026-11-29)

The owner asked for the Pro checkout and the limit sheet to open as fast and
as smoothly as possible. PWA path only; Telegram is unchanged.

- **No Telegram SDK in the PWA checkout.** On `/iphone-pwa/checkout` the page
  sets `tg` to null, and its other scripts read `window.Telegram` only when
  it exists, so the SDK was only a parser-blocking script before the first
  paint. The route drops it, as for the course, Dictionary and Phrases.
  Telegram's `/subscription.html` keeps its bytes, the SDK included.
- **The sheet is focused after its first render.** Focusing first made the
  browser lay the sheet out twice before its first frame. The dialog still
  gets the focus in the tap's own task.
- **Nothing moves when the plans arrive.** The loading view keeps an empty
  country-selector row (a hidden `select`, so each engine draws its own
  height). Without it the title moved 26 px on Chromium and 9 px on WebKit
  when main's selector arrived.
- **The checkout cover follows main's new PWA checkout header** (PR #363):
  close at the left, the centred "HSK AI PRO" title and help at the right
  in a 48 px row, within 2 px of the child on both engines.
- **An owner recheck drops the course's actor only while a sheet is open,**
  so a later preview prefetch does not read its own session.

Not changed, measured: the checkout's `focus()` costs no extra layout (3 ms
at 4× CPU); warming the country lookup would save 1 ms on WebKit and 6 ms at
4× CPU on Chromium, too little for more code.

A/B on the same page, Chromium at 4× CPU, 390 px, median of 5 runs (ms).
Each row switches one change off and on.

| Open | Before | After |
|---|---|---|
| Checkout: tap to the child's first paint (SDK) | 209 | 134 |
| Limit sheet, first: tap to first painted frame (focus) | 116 | 101 |
| Limit sheet, repeat: tap to first painted frame (focus) | 69 | 46 |

With the changes, WebKit at 390 px: the sheet's first frame 43 ms after the
tap (repeat 13 ms), plans 17 ms after the overview answer, the checkout cover
16 ms and the checkout page 143 ms after the tap (median of 5, local
fixture). The longest frame during an open was 36 ms on WebKit and 41 ms
on Chromium at 4× CPU (the checkout page's own scripts).

## Pull-to-refresh: one exact distance, a spinning ring, the tab refreshed in place (task 2.10)

PWA path only (`iphone-pwa-refresh.js` on `/iphone-pwa/course`). The Telegram
Mini App has no pull-to-refresh and is unchanged. No new copy.

- **One exact distance.** The threshold is one constant: 140 px of finger
  travel (the same distance as before). The ring follows the finger as
  before. An arc around the icon fills with the distance. At exactly 140 px
  the arc closes and the ring takes the accent colour (`--cin`). Pulling back
  short of it un-arms it, and a release short of it springs back and asks
  nothing.
- **Released armed.**
  - The ring stays where it armed and spins, one turn per 0.8 s (Web
    Animations). With reduced motion it is a still, full ring.
  - It spins for at least 600 ms, until the tab's regions settle.
  - Another pull while it spins is ignored. Leaving the tab hides the ring,
    and its regions still settle.
  - No refresh starts over a flow, a sheet, the paywall, the Pro sheet, a
    layer or the shake report.
- **The tab refreshes in place** (`pwaPullRefresh` in `course-v3.html`). The
  header, bell, settings and nav stay real.
  - Course: `refreshCourseProgress()`. Below the real header, the course
    body waits behind the initial shell's body, taken once at boot. Its
    first card lines up with the first content block.
  - Rating: the active sub-tab's request (`loadLatestRating` or
    `loadReferrals`), shown with `ratingLoadingHtml()`.
  - Profile: the course map, and `loadProfileDetail(true)` past its 30 s
    guard. The name and avatar stay real. Everything below them waits behind
    the profile shell's placeholders, and the accuracy rings behind their own.
- **Settle.**
  - Success renders the new content where the old content was. The tab
    stays at the top.
  - A failure, or the regions' 10 s deadline, puts the previous content back
    unchanged, with one `courseLoadError.body` toast. Held nodes are hidden
    while the refresh runs, not rebuilt. Rating re-renders its unchanged
    state. Profile keeps its verified stats instead of showing their error.
  - A page that cannot refresh in place (its course failed to load, or
    access is locked) keeps the previous full reload.
- **A new version still arrives.**
  - The PWA course response now carries `Last-Modified`: the newest of the
    page and its injected install-guide files. In production that is the
    deploy's build time.
  - In parallel with the regions, the page reads the address it was loaded
    from with `cache: "no-cache"`. The page rewrites its own query after
    loading, and only the loaded address is in the browser's cache, so this
    is normally a 304. An unchanged page's body, if one comes, is cancelled.
    It reloads only when that date is newer than `document.lastModified`;
    the ring then spins until the page leaves.
  - After a deploy that did not change the page, an open app's next pull
    still reloads once, as every pull did before.

`tests/e2e/test_pwa_pull_refresh.py` (Chromium and WebKit) checks:

- 139 px does nothing, and back from 150 to 130 px un-arms; exactly 140 px
  arms in the accent colour;
- for each tab:
  - the skeleton is in the first frame after the release;
  - the ring spins (800 ms per turn) for at least 600 ms;
  - the header and nav do not move;
  - each skeleton part lies within 8 px of where its content lands, and the
    content lands where it was;
  - the tab stays at the top;
  - a second pull asks nothing;
- a failure on each tab gives back the same text with one toast (Uzbek);
- leaving the tab hides the ring, and the region still settles;
- an equal page date gives one conditional read of the loaded address and
  no reload, and a newer one exactly one reload, to the same tab;
- no refresh over a sheet or the Pro sheet;
- with reduced motion, a still, full ring.

`tests/test_pwa_browser_auth.py` checks the `Last-Modified` header on the
course response and on its 304.

**Lab, 390 px** (`measure_pwa_lab.py --parts refresh`, 3 runs, median ms,
before → after). Before is the 1.3 baseline, a full reload of the page. The
first frame is the release to the first frame showing the tab's skeleton
(before: the reloaded page's first paint). Settled is the release to the tab
ready with the ring gone.

| Pull on | Chromium first frame | Chromium settled | WebKit first frame | WebKit settled |
|---|---|---|---|---|
| Course | 420 → 16 | 1936 → 615 | 466 → 14 | 1968 → 614 |
| Rating | 426 → 17 | 2028 → 616 | 480 → 16 | 2132 → 616 |
| Profile | 426 → 17 | 2060 → 617 | 480 → 17 | 2160 → 616 |

- **Settled is the 600 ms minimum spin.** The lab answers each read in
  about 150 ms. On a slower network the tab settles when its reads do.
- **The version check costs almost nothing.** Chromium: a 304, no body
  (the page is 246 KB compressed). Playwright's WebKit keeps no HTTP cache
  for the page, so it gets a 200; the page cancels its body once the date is
  seen, after at most 8 KB. The lab notes such cancelled answers apart from
  its request log (`html_status` `200-cancelled`). On an iPhone, whether
  Safari sends the conditional read is to be confirmed on the device.

## Back during an active lesson, test or Mistakes review (task 2.6, sessions)

PWA path only. Telegram keeps today's behaviour, including the test's and the
review's immediate ✕.

- **Lesson** (`NavBack` in `course-v3.html`, behind `PWA_COURSE_HOST`):
  - While the lesson (`#flow`) is the top layer, an edge swipe is still
    claimed but the lesson does not follow the finger: no transform, no
    scrim.
  - A completed swipe goes back at once through the same swipe path, which
    opens the existing "Darsdan chiqasizmi?" confirmation
    (`App.requestExitFlow`). The browser's own history swipe for the same
    gesture is still deduplicated.
  - Browser back and the Telegram BackButton already opened it; a second
    back closes the question.
  - Cancel keeps the same card. A confirmed exit keeps the promised resume on
    both paths:
    - `saveLessonResume()`: the same card when the part opens again;
    - `Foundation.pause()`: the same Foundation step.
- **Test exam and Mistakes review** (owner choice a; the copy approved on
  2026-11-22):
  - While an exam's questions or a review's answers are on screen, the ✕,
    the edge swipe and browser back open one confirmation:
    - in the test, a bottom sheet built from the page's own card and buttons;
    - in the review, the style of its limit sheet.
  - Its copy is in the Mini App catalog (`ui.course_v3_test.exitConfirm`,
    `ui.course_v3_mistakes.exitConfirm`), with the shared `action.exit`
    label, in Uzbek, Russian and Tajik. It says the attempt is not saved and
    promises no resume: the exam's answers live only in memory, and mistake
    progress is written only by the review's completion.
  - The practice boot's back (`swipeBack`) closes an open question first, so
    browser back is one step.
  - Cancel keeps the same question and the answers so far. A confirmed exit
    leaves through `exitExam()` or `closeReview()` to the hub, with nothing
    sent; the next back leaves the hub as today.
  - Once a result is being saved or shown, nothing is asked. A missing
    catalog also leaves at once.
- **Outside a session** nothing changes. A sheet over the course still
  follows the finger, and a hub's swipe still leaves at once.

`tests/e2e/test_pwa_session_back.py` (Chromium and WebKit, in the
progressive-browser CI job) checks:

- **Lesson:**
  - the lesson's transform stays `none` during the gesture;
  - after the release the confirmation is open on the same card;
  - cancel keeps the card;
  - a short swipe asks nothing;
  - browser back asks, and a second back closes the question;
  - a confirmed exit resumes the same card, and the Foundation the same
    step.
- **Test and review:**
  - the swipe moves neither the page nor the layer;
  - the confirmation's copy in all three languages;
  - cancel keeps the same question and answers;
  - the ✕ and browser back ask, a second back closes the question;
  - a confirmed exit returns to the hub with no completion request;
  - the next back leaves the layer.
- **Unchanged:**
  - a sheet over the course follows the finger;
  - a hub swipe leaves at once;
  - outside the PWA route, the test's ✕ leaves at once with no question.

## Back outside a session: every layer in one step (task 2.6, layers)

Audit on 2026-11-29, PWA path, Chromium and WebKit at 390 px. Each layer was
opened where a learner opens it. It was then closed three ways: the edge
swipe, browser back, and the Telegram BackButton's path (`NavBack.goBack()`).

- **Layers:**
  - Settings and Friends, from the profile;
  - Inbox, the lesson sheet, the writer overlay and the limit sheet (a
    `NavBack` layer since main's PR #363), over the course scrolled to
    400 px;
  - the checkout layer;
  - the five practice pages.
- **Checked for each:**
  - one step back: the same screen and top layer as before;
  - the same scroll as before;
  - no blank frame during the close;
  - no page error.

**One defect, WebKit only, also on main.** Browser back from a layer over a
scrolled course (Inbox, lesson sheet, writer, limit sheet) closed the layer,
then put the course at the top. After the popstate, WebKit restored the
scroll saved with the base history entry. The swipe and the in-page Back
kept the place.

**Fix** (`NavBack.onPop`, behind `PWA_COURSE_HOST`): during the popstate,
the base entry's `history.scrollRestoration` is `manual`. The browser's back
now does exactly what the in-page Back does. The current entry gets `auto`
back right after, so a reload still restores its place. Chromium already
kept the place, and Telegram is unchanged.

**Test:** `test_browser_back_closes_a_course_layer_where_the_course_was` in
`tests/e2e/test_pwa_swipe_back.py` covers the four layers. It checks that:

- the layer is closed;
- every painted frame shows the course at 400 px;
- the current entry is back to `auto`.

Without the fix, it fails on WebKit: the course is at 0 px.

## Lesson open, advance and finish (task 2.7)

Lab on 2026-11-29 (`--parts flows`, 390 px, median of 3 runs per engine;
Chromium at 4× CPU), against the 1.3 baselines. Every action meets its
target, so nothing is changed: the finish keeps today's hidden button while
`lesson/complete` runs, with no optimistic XP, rank or streak.

| Action | Chromium, 1.3 → now | WebKit, 1.3 → now | Target Chromium / WebKit |
|---|---|---|---|
| Lesson open → first card | 828 → 693 | 810 → 672 | 911 / 891 |
| Exercise advance | 29 → 29 | 26 → 25 | 32 / 29 |
| Lesson finish → result | 337 → 350 | 231 → 244 | 371 / 254 |

- **Lesson open is about 140 ms faster** since 2.8: the panda waits for a
  slow start and the PWA has no 720 ms minimum.
- **The fixture answers `lesson/complete` at once.** Production's server
  time (p95 ≈490–670 ms) adds to the finish on a phone.
- **Suites:** `test_pwa_learning_parity.py` (unit and e2e) passes.
  `test_lesson_streak_celebration.py` passes except the checkpoint case,
  which fails the same way on main (`07d515a0`): the Telegram Mini App now
  opens the limit overlay, not `#paywall`.

## Root-tab live peek (task 2.5)

Design decision 6, owner choice (a). PWA path only (`PWA_COURSE_HOST`), in
`NavBack` in `course-v3.html`. Telegram is unchanged.

- **What is under the finger.** An edge drag on Practice, Voice, Rating or
  Profile shows the screen back opens: the last one in `SCREEN_HISTORY`, else
  Course.
  - That screen is shown under the dragged tab in a fixed, non-scrolling box
    (`.nb-under`), `inert` and `aria-hidden`.
  - It sits at the scroll `App.show` will give it: Course at its current
    lesson (the same 42% rule as `scrollToCurrentNode`), a tab at the top.
  - The box is its own scroll container, so Course's sticky header sits
    where it does on the open screen.
  - The document scroll does not change. The dragged tab is opaque (paper)
    down to the bottom edge (`.nb-tab`). The existing scrim dims the peek.
- **Release past the threshold.** The tab finishes off-screen, then the
  existing `goBack()` runs `App.show`. In the same task the box is removed
  and the page is scrolled to the peeked position, so no frame shows
  anything in between. The old `translateX(-22%)` slide-in is skipped for
  this path; it stays for Telegram's BackButton and browser back.
- **Cancel** (a short drag, or the system taking the touch). The tab snaps
  back, then the box is removed. `SCREEN`, `SCREEN_HISTORY`, the history
  length and the scroll are unchanged. A new drag during that snap-back takes
  the box over.
- **Reduced motion.** The tab does not follow the finger and there is no
  peek. A completed swipe still goes back one step at once.
- **Wide layout** (at least 900 px, Course's two columns): no peek; the drag
  is as before.

**Lab** (`scripts/measure_pwa_lab.py --parts swipe`, 390 px, 5 runs,
median; before is `ac8bc491`). Chromium runs at 4× CPU; WebKit is not
throttled and reports no long tasks.

| Swipe | Engine | Drag frames p95, ms | First drag frame, ms | Release to settled, ms |
|---|---|---|---|---|
| Tab → Course | Chromium 4× | 19 → 19 (runs 18–20) | 26 → 53 | 619 → 233 |
| Tab → tab | Chromium 4× | 18 → 18 | 22 → 23 | 499 → 218 |
| Layer | Chromium 4× | 18 → 18 | 29 → 29 | 233 → 234 |
| Tab → Course | WebKit | 18 → 27 (runs 26–28) | 24 → 55 | 534 → 295 |
| Tab → tab | WebKit | 25 → 34 (runs 26–44) | 47 → 55 | 501 → 234 |
| Layer | WebKit | 18 → 17 | 30 → 29 | 233 → 233 |

- **The gate passes** on Chromium at 4× CPU: no long task in any run
  (0 ms), and drag frames at p95 19 ms against 19.8 ms.
- **Course is laid out when the finger touches the 16 px edge strip,**
  before the drag begins. Laid out on the first drag frame instead, it made
  a 55 ms long task and a p95 of 58 ms.
- **Release is about 270–390 ms shorter:** the destination is already in
  place, so the slide-in is gone.
- **WebKit drag frames are slower** (p95 27 and 34 ms, against 18 and
  25 ms): painting the screen underneath costs frames there. The owner
  checks the drag on a real iPhone (5.1).
- **Chromium's mobile emulation widens the layout viewport** while a tab is
  held off its place, which clamps the dragged tab's scroll. This was the
  same before the change; WebKit keeps the viewport and the scroll.
- **iOS Simulator** (iPhone 17, 402 pt, Safari): mid-drag the strip shows
  Course at its current lesson, and the release opens it in that same place.
  390 px is covered by the tests.

**Tests** (`tests/e2e/test_pwa_swipe_back.py`, Chromium and WebKit):

- **Peek and landing**, for Course and for a tab-to-tab history, at 320, 390
  and 430 px:
  - mid-drag, the strip left of the tab shows the destination's own content;
  - the release is one step, with no history entry added;
  - the destination's anchor (Course's current lesson, else the first card)
    lands within 8 px of where the peek showed it.
- **Cancel:** a short drag and a system cancel leave everything as it was.
- **Reduced motion:** no peek, no follow, one step back.

## Answers graded on the device (task 2.11)

Design decision 15, owner choice (a). PWA only (`PWA_COURSE_HOST`,
`PWA_MISTAKES_HOST`). Telegram and Android keep server grading.

- **Key.** The adaptive plan and the Mistakes review start take
  `local_grading: true`. Only then does each question carry `key`: the
  choice index or the builder's token order, with `correct_answer` and
  `explanation`. One serializer builds it,
  `mistake_drill_factory.public_question(..., local_grading=True)`, from the
  same question the server grades. An old request gets today's shape.
- **Grading.** `localGrade` is the same function in `course-v3.html` and
  `course_v3_mistakes.html`. It normalises text like the server
  (`re.sub(r"\s+", " ", s).strip()[:200]`) and needs a builder answer to use
  every shown token, so it never grades an answer the server would refuse.
  Feedback is drawn in the same task as the tap.
- **Recording.** The server re-grades every answer against its own snapshot.
  The first answer stays final, and targets, boxes and XP come from the
  server only. The device sends its verdict as `local_correct`. The server
  never uses it, and only logs a warning when it differs
  (`Local grading mismatch (<surface>, <kind>): <item>`).
  - Personal review: the answer is posted at once. A failure goes into the
    existing outbox, which is sent at the next plan load and after
    `lesson/complete` settles.
  - Mistakes review: answers are posted one by one, in order. Finish waits
    until all are recorded. On a failure it shows the existing error, and
    Finish again is the retry.

Lab on 2026-11-29 (`--parts answers`, 390 px, median of 3 runs per engine;
Chromium at 4× CPU, 150 ms latency). Answer tap to the feedback's first
frame, against the 1.3 baselines:

| Action | Chromium, 1.3 → now | WebKit, 1.3 → now | Target Chromium / WebKit |
|---|---|---|---|
| Personal review answer, server now | 184 → 25 | 190 → 22 | 200 / 200 |
| Personal review answer, server held 1 s | **1192** → 24 | **1198** → 23 | 200 / 200 |
| Mistakes review answer, server now | 192 → 26 | 198 → 28 | 200 / 200 |
| Mistakes review answer, server held 1 s | **1191** → 22 | **1196** → 28 | 200 / 200 |

- **The feedback no longer waits for the network.** Before, even an
  instant server cost one round trip. The lab fixture now returns keys as
  the server does (`local_grading: true` in the request).
- **On a phone** the Mistakes Finish can still wait for the last answers'
  round trips. Today it waited for the same requests, one per tap.

**Tests:**

- `tests/test_local_grading_parity.py` (in the CI adaptive step):
  - the page grader and both server graders (adaptive `_grade`, Mistakes
    `answer_review_question`) give the same verdict for every answer to every
    factory format: words, sentences, authored gap and dialog questions, and
    replays;
  - whitespace is normalised the same way;
  - an old request gets no key.
- `tests/test_course_adaptive_pwa.js`: PWA feedback before the reply, the
  outbox, and the builder; Telegram sends no `local_grading`.
- `tests/e2e/test_pwa_local_grading.py` (Chromium and WebKit):
  - with the answer held, feedback within one frame and the lesson or review
    goes on;
  - with the answer failing, the personal review sends it after
    `lesson/complete`;
  - the Mistakes review completes only once every answer is recorded, in
    order.
- API and service tests:
  - the flag reaches both services;
  - a mismatch is only logged;
  - a key answer is graded right by the server.
- Real PostgreSQL: `test_course_adaptive_lesson_service` passes, including
  the duplicate-answer and shared-plan lock tests. The Mistakes service has
  no real-PostgreSQL module; its target, box, XP and duplicate tests
  (`test_course_mistake_targets_flow`, `test_course_mistake_service`) pass.

## Launch: the character scripts off the first-frame path (task 2.9)

Design decision 13. PWA course response only.

- **Change.** `_pwa_character_scripts_after_shell` in `app/api/pwa_auth.py`
  moves the four character scripts out of `<head>`:
  `hsk-character-pack.js`, `hsk-character-motion.js`,
  `hsk-study-preparing.js` and `hsk-lesson-presentation.js`.
  - They go to just before `/voice-live.js`, the first body script after the
    shell markup, with the same URLs and order. Their stylesheets stay in
    `<head>`.
  - The shared `course-v3.html` is not edited (10635 lines), so Telegram
    keeps today's order.
  - The file paths are unchanged, so NXT-011's `DEBUG_ASSETS` identity holds.
- **No caller runs before they arrive.** Every caller is in the app's main
  script, later in the same document, and classic scripts run in document
  order:
  - the lesson and practice entries;
  - the feedback characters;
  - the course switch;
  - the Profile avatar.

  The server also checks that no inline code before the new place names
  `HSKCharacters`, `HSKCharacterMotion`, `HSKStudyPreparing` or
  `HSKLessonPresentation`. Otherwise the response keeps today's order and
  logs `pwa_character_scripts_tag_changed`. It does the same when a tag or
  the anchor is not the expected one.
- **Lab, 390 px** (`--parts launch,film --runs 5`, main `25babc5e` before,
  this change after). Medians, ms:

  | Engine | Reading | Before | After |
  |---|---|---|---|
  | Chromium | Cold FCP | 1200 | 964 |
  | Chromium | Cold shell (filmstrip, map at once / held 3 s) | 1169 / 1158 | 912 / 925 |
  | Chromium | Cold course ready | 3687 | 3706 |
  | Chromium | Warm FCP / course ready | 244 / 600 | 244 / 610 |
  | WebKit | Cold FCP | 2130 | 2145 |
  | WebKit | Cold shell (map at once / held 3 s) | 2508 / 2124 | 2547 / 2159 |
  | WebKit | Cold course ready | 3861 | 4039 |
  | WebKit | Warm FCP / course ready | 214 / 605 | 200 / 589 |

  - **Chromium.** Every cold run now paints in 940–1080 ms. Before, 3 of 5
    runs took 1200–1308 ms, the slow mode of the 1.3 baseline (1238).
  - **WebKit.** The head move does not change its cold first paint, as 1.3
    predicted. Cold course ready is bimodal on both sides: 3827–4044 ms
    before and 3803–4064 ms after, so the median difference is the mode,
    not the change.
  - **Warm launches** are within 2% on both engines.
  - **Filmstrip.** Every frame from the first paint to course ready shows
    the shell, cold and warm, with the map at once or held 3 s, on both
    engines. There are no page errors.
- **WebKit target (decision 13).** 1.4's real-user p75 first paint is
  3324 ms (Home Screen with the worker: 3470 ms), above 1500 ms. So, by
  decision 13, a follow-up traces what holds WebKit's first paint. It is not
  part of 2.9. The 1.4 reading already shows one cause on real iPhones: the
  worker's launches get their first byte about 1.1 s later (finding for
  decision 3).
- **Tests:**
  - `tests/test_pwa_initial_shell.py`:
    - the PWA head has none of the four;
    - they sit once, in order, after the shell and the nav, right before
      `/voice-live.js`;
    - no inline code or classic script file before them names their
      globals;
    - the shared file keeps them in `<head>`;
    - an unexpected markup keeps today's order and logs the warning.
  - `tests/e2e/test_pwa_initial_shell.py`, on Chromium and WebKit:
    - with the map held, every frame from the first paint shows the shell,
      never blank or "…";
    - with the four scripts held, the shell still paints, and the app code
      runs only once they arrive.
  - The e2e `pwa_document()` now applies the same production function, so
    the lesson, practice-entry, session, grading and trial suites run on
    this document.

## Icons on a first launch: the app's own icon subset (task 2.14)

1.3 finding 1. PWA responses only: the course and the five practice pages.

- **Change.** `_pwa_inline_html` in `app/api/pwa_auth.py` swaps the cdnjs
  Tabler 3.30.0 stylesheet for `/course_v3_data/hsk-pwa-icons.css`.
  - The app serves the stylesheet and `hsk-pwa-icons.woff2` from the
    `course_v3_data` allowlist in `app/main.py`, versioned and immutable
    like the other course assets.
  - The shared HTML files are not edited, so Telegram keeps the cdnjs
    stylesheet.
- **The subset.** `scripts/build_pwa_icon_subset.py` builds both files from
  the pinned 3.30.0 files. It checks their SHA-256 first.
  - The font keeps the glyphs of every icon the learner pages use: each
    `ti-<name>` in the six pages and the local scripts they load, plus every
    quoted Tabler name in our own scripts, because some pages build the
    class from a string (`'ti-'+icon`). Today that is 179 icons in 35 KB,
    against 870 KB for the whole set.
  - It also keeps the font's 37 text characters (0–9, `_`, a–z), so text
    inside an icon element draws as before.
  - The outlines, advances and font metrics are the source's own. The CSS
    keeps every one of Tabler's 5918 `.ti-*` rules, so size and colour are
    as before.
  - **Position.** The source's `head` flag says each glyph's left side
    bearing equals its left edge, but its `hmtx` says 0. fontTools clears
    that flag on save, and then both engines drew every icon shifted left
    by its left edge (180 of 216 characters differed). The build sets each
    bearing to the glyph's left edge, so the flag holds again.
  - **The build checks its own output.** It draws every kept character at
    100 px with the source font and with the subset, in Chromium and WebKit,
    and writes nothing unless every pixel and width is identical. Today: 216
    characters, 0 differences on both engines.
  - The face has `font-display: block`, as the issue asked, so no icon
    shows as "□".
- **A missing icon never shows as an empty slot.** The `.ti` rule names the
  subset first and the full cdnjs font second. The second face covers only
  Tabler's icon code points (`U+ea02-10137`), so the browser fetches the
  full font only when a page draws an icon the subset lacks. Spaces and
  other text never fetch it.
- **CI check.** `build_pwa_icon_subset.py --check` runs in the performance
  contract workflow. It fails when a learner page uses a `ti-<name>` icon
  that the subset lacks, or when the stylesheet's font token no longer
  matches the font file. A new icon means a rebuild; the build needs the
  pinned files, `fonttools` and `brotli`.
- **Lab, 390 px** (`--parts launch,film --runs 5`; before = this branch
  with 2.9, after = this change). Medians, ms:

  | Engine | Reading | Before | After |
  |---|---|---|---|
  | Chromium | Cold icons visible | 8222 | 3254 |
  | Chromium | Cold first paint / course ready | 964 / 3706 | 956 / 3634 |
  | Chromium | Warm first paint / course ready / icons | 244 / 610 / 279 | 244 / 613 / 280 |
  | WebKit | Cold icons visible | 8746 | 3657 |
  | WebKit | Cold first paint / course ready | 2145 / 4039 | 2158 / 3916 |
  | WebKit | Warm first paint / course ready / icons | 200 / 589 / 231 | 213 / 619 / 254 |

  - **Icons.** On a cold launch they are now visible before the course is
    ready on both engines, about 5 s sooner. Every cold run is within
    3.23–3.27 s (Chromium) and 3.48–3.67 s (WebKit).
  - **Warm launches** stay within 10% of the 1.3 baseline. WebKit's are
    13–30 ms slower: the stylesheet and font now come from the worker's
    cache, not the browser's.
  - **Size.** A cold launch downloads about 835 KB less. The same-origin count
    rises from 685 to 720 KB, because the 35 KB font is now same-origin.
  - **Warm-up.** It finishes sooner: 26.0 → 21.9 s (Chromium) and
    32.8 → 27.9 s (WebKit), since the 870 KB font no longer shares the link.
  - **Filmstrip.** Every frame from the first paint to course ready shows
    the shell, cold and warm, with the map at once or held 3 s, on both
    engines. There are no page errors.
- **WebKit, map held 3 s (filmstrip only).** The shell's first frame now
  comes at 2.33–2.69 s in 9 of 10 runs. Before, it came at 2.12–2.16 s in 8
  of 10 runs (two interleaved sets each).
  - With the subset stylesheet but the full font, the fast frame returns in
    10 of 10 runs.
  - Applying the icon stylesheet only after the first paint does not bring
    it back. Neither does a 400 ms delay of the first body script.
  - So the early frame came from the 870 KB download sharing the link
    before the first paint, not from the subset. What that download delays
    is not identified.
  - Not affected: the cold launch reading above, where WebKit paints at
    2.12–2.20 s in every run before and after, and the filmstrip with the
    map at once.
  - This is a lead for the WebKit first-paint follow-up (decision 13). In
    the filmstrip, a slow first frame also means course content about 1 s
    later, before and after this change.
- **Tests:**
  - `tests/test_pwa_initial_shell.py`:
    - each of the six PWA pages references the subset once, with the
      stylesheet's own token, and no cdnjs stylesheet;
    - each shared file keeps the cdnjs stylesheet once (Telegram);
    - the CI check passes, the CSS keeps the 5918 rules and both faces,
      and the font stays under 60 KB.
  - `tests/test_telegram_sdk_asset.py`: the real route serves both files
    with their types, `immutable` and the exact bytes.
  - `tests/e2e/test_pwa_initial_shell.py`, on Chromium and WebKit: every
    icon the learner pages use draws 1 em wide from the subset, with no
    cdnjs request. An icon outside the subset then fetches the full font.
  - The e2e `pwa_document()` applies the same swap, so the other PWA suites
    run with the subset.

## The worker's warm-up waits for the first launch (task 2.15)

1.3 finding 2. PWA course only (`PWA_COURSE_HOST`); Telegram never runs this
code.

- **Change.** In `course-v3.html` the course now posts `hsk-pwa-warm`, and
  registers the worker, only when all of these hold:
  - 3 s after `load`, as before, so it never starts sooner than today;
  - the course is ready (the same point that 1.4's launch beacon marks);
  - the icons are drawn (a loaded Tabler face), or 10 s after course ready
    if they never load;
  - then the page is idle (`requestIdleCallback`, 4 s timeout, as before).
- **A launch that never gets ready** (a failed or held map) still warms
  30 s after `load`, so the worker is always registered.
- **Unchanged:** the warm-up list, its 12 h stamp, its cache and the
  worker. The edit is line-neutral (10635 lines).
- **Why it matters after 2.14.** With the 35 KB icon font, a quick launch
  is already done before `load` + 3 s, so the lab with the map at once shows
  no difference. The rule now holds on slow launches too, where the map or
  the icons arrive after `load` + 3 s; before, the 1.6–2.0 MB warm-up then
  shared the link with them.
- **Lab, 390 px** (`--parts launch,layers --runs 5`; before = 2.14). Medians,
  ms:

  | Engine | Reading | Before | After |
  |---|---|---|---|
  | Chromium | Cold course ready / icons | 3666 / 3256 | 3658 / 3261 |
  | Chromium | Warm-up done | 21914 | 21704 |
  | Chromium | Dictionary, returning learner | 361 | 365 |
  | WebKit | Cold course ready / icons | 3932 / 3630 | 3899 / 4024 |
  | WebKit | Warm-up done | 27842 | 27860 |
  | WebKit | Dictionary, returning learner | 247 | 247 |

  - The warm-up still writes its stamp in every run.
  - A returning learner's first Dictionary open is within its 1.3 target
    (381 ms Chromium, 290 ms WebKit).
  - WebKit's cold icons are bimodal, 3.43–3.72 s or 4.02–4.15 s, before and
    after. The 4024 ms median is that mode: two more interleaved sets of
    five gave medians of 3470 and 3632 ms before, and 3654 and 3599 ms
    after.
- **Tests:** `tests/e2e/test_pwa_initial_shell.py`, on Chromium and WebKit.
  A probe stands in for the worker API (the e2e origin is plain http) and
  records when the course registers it:
  - with the map held past `load` + 3 s, nothing starts until the course is
    ready, and the warm-up then starts with the icons drawn;
  - a quick launch still starts no sooner than 3 s after `load`;
  - a launch that never gets ready starts it at 30 s after `load`, not
    before 8 s.

  The first and third fail on the old code.

## Condition matrix (task 2.13)

The PWA column of the design's §7 matrix. Each cell names its test, or the
task whose verification covers it. Every named test ran once on this branch
on 2026-11-30 (`8197776f`), on Chromium and WebKit where the test takes
`PWA_E2E_ENGINE`, and passed. 2.13 adds no test.

| Condition | PWA test, or the task that owns it |
|---|---|
| Cold / warm start | Lab 1.1: `measure_pwa_lab.py --parts launch` (cold and warm pairs). The 2.15 run on this branch (5 cold and warm pairs per engine, 390 px; later commits change only tests), medians: Chromium cold first paint 964 ms, course ready 3658 ms; warm 244 ms and 612 ms. WebKit cold 2192 ms and 3899 ms; warm 214 ms and 613 ms. No page errors. |
| Slow network | Lab profile 1.1: the 1.6 Mbps shaped link with production gzip and cache headers. `tests/test_measure_pwa_lab.py` keeps the profile in CI; every lab reading in this document uses it. |
| Background, process death, resume | Not applicable: the browser owns the page lifecycle. |
| Intermittent network, timeout | Friends answering 503, then Retry, and Voice's stalled GET timing out at 10 s: `test_pwa_progressive_sections.py::test_course_ready_while_rating_referrals_and_profile_stats_load_independently`. Settings Push held status: `tests/test_pwa_notices_ui.js`. Inbox (2.3): `test_pwa_inbox_states.py::test_error_keeps_its_text_and_retries_in_place`. Embedded layers, 20 s (2.4): `test_pwa_layer_cover.py::test_a_child_that_never_paints_shows_the_error_and_retry_recovers`. |
| Request failure → retry | Practice: `test_practice_bootstrap.py::test_failed_gate_keeps_retry_after_late_helper_and_rechecks_permission`. Friends and Settings: the tests above. Rating: `test_pwa_progressive_sections.py::test_rating_retry_keeps_podium_and_rows_in_place`. Inbox (2.3): the test above. Dictionary and Phrases (2.4): `test_pwa_layer_cover.py::test_a_failed_child_request_shows_the_error_at_once`. Practice boot and hubs (2.8): `test_pwa_practice_entry.py::test_the_boot_fallback_offers_retry_after_20_s_and_retry_recovers`, `::test_a_hub_that_never_paints_shows_the_error_after_20_s_and_retry_recovers` and `::test_a_failed_hub_request_shows_the_error_and_retry_recovers`. |
| Offline recovery | The cached-shell contract. The course document keeps one shell with a private ETag (`tests/test_pwa_initial_shell.py`) and answers 304 on revalidation (`tests/test_measure_pwa_lab.py`). The worker caches only versioned same-origin assets (`tests/test_iphone_pwa_asset_versions.py`). A transient map failure recovers without retrying sign-in (`test_pwa_progressive_shell.py::test_first_pwa_course_map_recovers_transient_failure_but_never_retries_auth`). |
| Large lists | Dictionary virtual list guard: `tests/test_dictionary_virtual_list.js` and `tests/e2e/test_dictionary_virtual_list.py` (`dictionary-performance-guard.yml`). Mistakes paging by `limit=30&offset`: `test_pwa_browser_auth.py::test_pwa_mistakes_review_reuses_canonical_engine_and_scored_xp`; its list placeholders (2.8): `test_pwa_practice_entry.py::test_the_mistakes_list_loads_under_row_placeholders_on_open_and_on_a_category`. |
| Session / account change | Practice actor check: `test_pwa_browser_auth.py::test_practice_frames_require_verified_actor_and_allow_only_same_origin`. Inbox owner switch, kept in 2.3: `tests/test_pwa_notices_ui.js` and `test_pwa_browser_auth.py::test_account_switch_keeps_dual_inbox_and_receipt_owner_isolated`. Diagnostics: `test_pwa_diagnostics.py::test_switch_and_unauthorized_response_drop_only_that_owner`. |
| Reduced motion | Root-tab peek (2.5): `test_pwa_swipe_back.py::test_root_tab_drag_with_reduced_motion_has_no_peek_and_goes_back_one_step`. Panda rule (2.8): `test_pwa_practice_entry.py::test_pwa_lesson_entry_ready_within_300_ms_opens_with_no_panda` and `::test_pwa_lesson_entry_shows_the_panda_at_300_ms_for_at_least_300_ms`, each with and without reduced motion. Also Inbox rows (2.3): `test_pwa_inbox_states.py::test_rows_fade_in_unless_reduced_motion`. |
| Weak device | 4× CPU lab: every Chromium lab run uses a 4× CPU slowdown (WebKit has no throttle in Playwright), including the launch run above. |

**Run on this branch** (`8197776f`, 2026-11-30):
- e2e: the 15 named browser tests (22 cases with their parameters) passed on
  Chromium and on WebKit. The Chromium-only ones (map recovery, Practice gate
  retry, Dictionary virtual list: 5 cases) passed.
- Unit: `test_measure_pwa_lab`, `test_iphone_pwa_asset_versions` and
  `test_pwa_initial_shell` (46), and the three named `test_pwa_browser_auth`
  cases, passed.
- Node: `test_pwa_notices_ui.js` and `test_dictionary_virtual_list.js` passed.
- The cells owned by 2.3, 2.4, 2.5 and 2.8 are also covered by each task's
  own verification, recorded in its section above.

## Lesson completion: the rank window, not the whole league (task 4.1)

`POST /api/v3/lesson/complete` (Telegram and PWA share
`_v3_complete_lesson_for_canonical_actor`) read the weekly rank twice, before
and after the XP award. Each read was the full `leaderboard()`: the profile
snapshot (three reads) and then every learner with a Mini App profile, sorted
in Python, only to keep one number and, on a rank-up, three rows.

Now both reads use `CourseGamificationService.rank_window`. It ranks the same
league with the same order (`weekly_xp desc, user id asc`) through
`row_number()` in a CTE and returns only the user's row, or the user and the
two neighbours after the award. The response is unchanged: `rank_before`,
`rank_after` and `rank_up_board` with the same row keys. `leaderboard()` and
`rank_window` share the league query and the row builder, so they cannot
drift. The first-known-rank write (`last_known_rank`) is kept. Progress, XP
and streak still commit in the one transaction.

**Measured** on local PostgreSQL 15, 5 completions per league size, 10 XP
events per learner this week, medians (scratch harness, not committed):

| Learners | Before: completion / both rank reads | After |
|---|---|---|
| 500 | 22.0 ms / 11.4 ms | 17.1 ms / 6.7 ms |
| 2000 | 56.2 ms / 38.3 ms | 29.2 ms / 16.0 ms |
| 5000 | 99.9 ms / 78.6 ms | 56.3 ms / 42.7 ms |

At 1 and 5 learners the completion takes about 12 ms both before and after.
Statements per completion: 49 before, 43 after (the rank reads went from 6 + 6
to 3 + 3). The award is 22 of the 43, mostly analytics events; that is outside
4.1.

**EXPLAIN ANALYZE** (5000 learners): one WindowAgg over the league. The cost
is the weekly HashAggregate over `course_xp_events` and its sort.
`course_xp_events.week_start` is already indexed. The plan's sequential scan
appears only because every seeded event is in the current week, so no index
was added.

**Production baseline** (Railway HTTP metrics, 7 days to 2026-11-30):
`/api/v3/lesson/complete` daily p50 194–247 ms, p95 217–1098 ms;
`/api/v3/pwa/lesson/complete` p50 164–339 ms.

**After deploy** (#367, live 2026-12-01; Railway HTTP metrics to
2026-12-05): `/api/v3/lesson/complete` daily p50 179–260 ms, p95
273–873 ms, at 9–16 completions a day. `/api/v3/pwa/lesson/complete` p50
161–204 ms. That is the same as before, within day-to-day noise. The
production league is small, so the bounded read saves little there today.
The gain measured above appears at hundreds of learners.

**Tests** (2026-11-30):
- `tests/test_lesson_complete_rank_window.py`, on SQLite and, with
  `PWA_PARITY_TEST_DATABASE_URL`, on real PostgreSQL:
  - for leagues of 1, 5 and 500 with ties, learners without XP this week and
    without a progress row, `rank_window` gives the same rank and neighbour
    rows as the full leaderboard;
  - across three awards, the same rank before and after, rank-up decision and
    board;
  - the first known rank is stored as before;
  - a real completion never calls `leaderboard()`, returns the same
    `rank_before`, `rank_after` and `rank_up_board`, makes exactly two rank
    reads of at most three statements and three rows each, and issues the
    same number of statements for 5 and 500 learners. Against the old code it
    fails.
- CI: the SQLite cases join the "course context" unittest step; the
  PostgreSQL cases join the PostgreSQL step, which rejects skips.
- The 21 backend modules that touch the rating or the completion (544 tests,
  including those named in 4.1), `test_analytics_platform_chain` on
  PostgreSQL, and the whole CI PostgreSQL step (92 cases, 0 skipped) passed.
  The one failure, `test_miniapp_lesson_rank_up::test_checkpoint_celebration_returns_to_original_checkout_flow`,
  reads only `course-v3.html` and is the known failure on main.
- Android `CourseRepositoryTest` was not run here: Android belongs to another
  agent. The JSON it reads is unchanged.

**Not changed:** `AndroidCourseService._safe_rank` still reads the full
leaderboard for the Android API. It is the Android path, so it is left to its
owner; `rank_window` can replace it the same way.

## Lesson start: a denied start no longer waits 350 ms (task 4.2)

**The slow mode.** Railway HTTP logs, 2026-11-23 to 2026-11-30, 215 calls of
`POST /api/v3/lesson/start`:

| Response | Calls | p50 | p90 | Fastest |
|---|---|---|---|---|
| 200 (allowed) | 187 | 59 ms | 193 ms | 24 ms |
| 403 (denied) | 28 | 399 ms | 431 ms | 383 ms |

All 28 denials took at least 383 ms. They are the 13% that make the
route's p90 about 400 ms. It is not a cache miss: the time since the previous
start does not separate slow from fast calls, and the nhsk2 grammar patch
takes about 2 ms (0.7 s once per process for its catalog).

**The cause is in the app.** A start locks the user's row
(`get_by_telegram_id_for_update`, then `LessonAccessService.status`). On a
denial, `EntitlementEngine._record_limit_hit` writes `limit_hit` on a second
connection and waits up to 350 ms (`LIMIT_HIT_ANALYTICS_TIMEOUT_SECONDS`).
That row references the user, so its foreign-key check waits for the start's
row lock. `pg_stat_activity` shows the `INSERT INTO conversion_funnel_events`
waiting on a `Lock`. So the write can never finish inside the budget: every
first denial of the day spent the whole 350 ms, and the row landed after the
commit.

**The fix.** `_start_lesson_for_user` (Telegram and PWA) commits after every
decision. It now asks `LessonAccessService.status(...,
limit_hit_in_transaction=True)`, and the engine records `limit_hit` in the
start's own transaction under a savepoint. This is the pattern of
`ConversionFunnelService.record_in_transaction`, written for the same lock
problem in trial activation. The row lands with the commit, before the
response. The row lock also makes the once-a-day check exact: two denied
starts at the same moment record one `limit_hit`. With the old second
connection they could record two. A failing analytics write still never
changes the limit decision. Every other caller keeps the old path; the
default is off.

**Measured** on local PostgreSQL 15, `LessonAccessService.status` on a denied
start: 357 ms before, 3 ms after. Allowed starts are unchanged at 3–11 ms.
Twenty learners each made two denied starts at once, and twenty each made
three back-to-back: one `limit_hit` per learner. The first denial in a fresh
process also pays a one-time lazy import (`app/bot/utils/i18n.py`, about
0.2–0.4 s), before and after; it is not the production mode.

**Tests** (2026-11-30):
- `tests/test_limit_hit_deferred_analytics.py`:
  - `LessonStartLimitHitPostgreSQLTests` runs on real PostgreSQL and is in
    the CI PostgreSQL step. With a 3 s budget, a denied start returns in
    under 1 s and its `limit_hit` is already stored, once. Two denied starts
    at once store one row. Against the old code, the first case waits 3.26 s
    and the second stores two rows.
  - A source check keeps `_start_lesson_for_user` passing the flag and
    committing after it.
- The 33 modules that touch lesson start, limits or `limit_hit` passed: 748
  tests. The whole CI PostgreSQL step passed: 94 cases, 0 skipped.

**Not changed, same wait on a denial.** A denied consume also locks the
user's row on these paths, and on each of them a denial waits for the 350 ms
budget too:
- the lesson-complete limit check in `main.py`;
- the desktop/Android native course service;
- the bot's trial lesson;
- the PWA practice gate.

Those that commit after the denial can take the same flag. The legacy
lesson-flow service returns without a commit, so it must keep the
second-connection write.

**Production after deploy** (#367, live 2026-12-01; Railway HTTP
metrics):
- Denied starts (`403`) on `/api/v3/lesson/start`: daily p50 398–399 ms on
  2026-11-29 and 11-30, then 57–119 ms from 12-02 to 12-05. On the PWA
  route: 387 ms before, 47 ms after.
- Allowed starts (`200`) are unchanged: p50 49–67 ms.
- Route p90, all answers: 247–409 ms before. After: 77–151 ms from 12-01 to
  12-04, and 692 ms on 12-05.

The 12-05 figure is not the lock. With 13 starts that day, the p90 is the
second slowest one. From 12-04 to 12-06 four allowed starts took
692–865 ms; the others took 39–60 ms. Two of the four came from one
learner. This tail was there before the fix too: allowed p95 385–586 ms and
p99 459–748 ms on 11-29 and 11-30. Its cause is not identified, and it is
not the mode this task fixed.

## Profile: the 3.3 s spike and slow first opens (task 4.3)

**The logs.** Railway HTTP logs, 2026-11-23 to 2026-11-30, about 70 calls of
`GET /api/v3/pwa/profile`. All returned 200. The daily p50 was 66–137 ms.
There were two separate slow modes.

**The 3.3 s spike was a server-wide stall, not the profile.** It happened
once, at 2026-11-24 08:43 UTC. Five requests from two unrelated learners
finished within the same 0.4 s, after waiting 3.3–8.3 s:
- the profile;
- two course map loads (an earlier one was abandoned by the client after
  7.6 s);
- a Mini App event write;
- an adaptive answer.

At the same time, session and status reads stayed at 12–83 ms. Two Smart
analysis jobs logged `reason=timeout` in the same seconds. No deploy was
near. The cause was outside the profile code: the requests waited on the
database, and that wait was not inside one request. The same learner's next
profile, 48 s later, took 79 ms.

**Seven isolated slow opens, 285–845 ms.** Railway's upstream time shows the
time was spent on the server, not on the network. No other request from the
same learner ran at the same time, and no background job logged anything. In
every case, the same learner's profile took 45–105 ms just before or after.
So the cause is not a lock, and not the size of the history on its own.

**The likely cause: a cold read of the answer history.** The accuracy rings
(`CourseAnswerAccuracyService.summarize`) read every graded answer event of
the learner, with its payload, on every open. Learners' events are
interleaved in `course_miniapp_events`, so each answer sits on its own table
page. The first open after a while has to fetch one page per answer from
storage. Later opens find them in memory.

Local PostgreSQL 15, 572 answers spread like production (300 learners
interleaved), after a server restart:

| Read | Pages fetched | Time |
|---|---|---|
| Cold | 579 | 78 ms |
| Warm | 0 (593 in memory) | 1.5 ms |

The local disk is an SSD, with the files likely still in the OS cache. On
network storage, 579 single page reads match the 285–845 ms opens. The
production database was not inspected, so this is the best-supported
cause, not a proven one.

**Profile cost, warm, local PostgreSQL** (`get_profile_payload`, 29
statements in every case):

| Graded answers of the learner | Whole payload | Accuracy step |
|---|---|---|
| 0 | 8 ms | 0.6 ms |
| 500 | 10 ms | 2.9 ms |
| 2500 | 24 ms | 14.5 ms |
| 7144 | 50 ms | 41 ms |

Entitlements take 17 of the 29 statements (4 ms), and the rest are single
reads.

**No code change.** The learner already sees the profile header, navigation
and account controls at once. The stats and the accuracy rings wait behind
their own placeholders ("Implementation / verification checkpoints" and
task 2.10). Two fixes are possible, and both are the owner's decision:
- store running answer totals per learner, which needs a migration, a
  backfill and a change in every graded-answer write;
- or a product change to what the rings count.

Neither is built here.

**Tests** (2026-12-01): the profile tests pass, 194 of 195. These are
`test_profile_answer_accuracy`, `test_pwa_browser_auth`,
`test_native_account_learning`, `test_native_account_acceptance`,
`test_telegram_link_acceptance`, `test_iphone_pwa_navigation_contract` and
`test_monitoring_routes`. The one failure,
`test_pwa_live_voice_requires_origin_cookie_csrf_flag_and_session_owner`, is
a live-voice timing test. It does not call the profile, and it passes when
run alone.

**After 2026-12-01** (Railway HTTP metrics to 12-04): no spike recurred.
`GET /api/v3/pwa/profile` daily p50 67–141 ms, highest p95 365 ms, at 2–7
opens a day. That is too little traffic to say the cause is gone, so the
stored-totals decision stays with the owner.

**Decision** (owner, 2026-12-07): close 4.3 without stored totals. The cause
above stays the record. Look at it again if the daily p95 of
`GET /api/v3/pwa/profile` goes over 1 s.

## Network gap and launch payload sizes (task 4.4)

No code change and no infrastructure change. These are readings.

**Client wait against server time.** The client figure is the 1.4 beacon
`ttfb` (navigation `responseStart`). It comes from 83 PWA launches,
2026-11-24 to 2026-11-30, every one with HTML `200`. The 9 launches with
`ttfb` 0 (the worker-answered case) are left out. The server figure is
Railway's time for `GET /iphone-pwa/course` over the same 7 days: p50
57–60 ms, p95 102–114 ms (one day reached 145 ms).

| Group | Launches | Client `ttfb` p50 / p75 / p95 | Gap at p50 (client − server) |
|---|---|---|---|
| All | 74 | 1248 / 1722 / 3432 | 1.19 s |
| Home Screen, worker (`sw=1`) | 51 | 1599 / 1961 / 7418 | 1.54 s |
| Home Screen, no worker | 8 | 486 / 978 / 1390 | 0.43 s |
| Browser, no worker | 14 | 570 / 708 / 896 | 0.51 s |
| Browser, worker | 1 | 595 | 0.54 s |

The server's p95 (114 ms) is a small part of every group's p75.

**The gap is over 500 ms, so here is the evidence for the owner's edge
decision.** It has two parts:
1. **The worker takeover on the Home Screen, about 1.1 s.** It is the
   difference between the worker and no-worker Home Screen groups (1.4's
   finding, decision 13). It happens on the phone before the request leaves.
   An edge or CDN would not remove it.
2. **The network, about 0.4–0.5 s, on every launch.** This is the gap with
   no worker.
   - The service and its database run in Railway's `sfo` region (US West).
   - Every sampled request entered Railway at the `us-west2` edge. A filter
     for any other edge returned none.
   - The learners use UZ, TJ and RU, so every request crosses from Central
     Asia or Russia to the US West coast. A new connection needs several of
     those round trips before the first byte.

   Two options are open, both owner decisions:
   - serve the course HTML and static files from an edge or CDN near the
     learners;
   - move the service and its database to a closer Railway region.

   Either would shorten these round trips. API calls would still go to the
   origin unless the service moves.

**Launch API answer sizes.** These are the real routes, read through the
production `GZipMiddleware` (level 9, 1 KB minimum). The account is a test
account with a Pro subscription. Map requests with `lang` set to UZ, RU and TJ
gave the same sizes.

| Answer | Raw | gzip | Share of a cold launch (720 KB) |
|---|---|---|---|
| `GET /api/v3/pwa-auth/session` | 0.1 KB | 0.1 KB (under 1 KB, sent plain) | <0.1% |
| `POST /api/v3/pwa/map`, HSK 1, 0 or 12 lessons done | 29.0–29.5 KB | 4.9–5.0 KB | 0.7% |
| `POST /api/v3/pwa/map`, HSK 4, 30 lessons done | 76.7 KB | 12.4 KB | 1.7% |
| `GET /api/v3/pwa/profile` | 2.2 KB | 0.8 KB | 0.1% |

The cold launch is 720 KB of same-origin bytes (task 2.14). No API answer
comes near 20% of it, so none becomes a follow-up. The largest single
launch answer is the course HTML itself, 246 KB compressed. Every Home
Screen worker launch downloads it in full (1.4: `kb` p50 297, never a
`304`). That is already 1.4's open owner decision, not a new one.

## External calls and AI responsiveness (task 4.5)

**Code changes** (#367, live 2026-12-01):
- Voice upload turns, pronunciation scoring and Live turn evaluation
  commit before every AI call. Before, they held an open transaction through
  it. An upload turn also held the AI budget row and a key lock on the user
  row through the reply call. Both usage rows are now written after both
  calls. `tests/test_voice_practice_ai_transaction.py` checks this on SQLite
  and PostgreSQL, and fails on the old code.
- The OpenAI fallback client uses the primary's timeout
  (`AI_PRIMARY_TIMEOUT_SECONDS`, 30 s) and 2 retries. Before, the SDK
  default applied: 600 s per attempt. `tests/test_ai_provider.py` checks the
  configured values.

**AI endpoints** (Railway HTTP metrics, `200` answers, 2026-11-29 to
12-05). Pronunciation scoring is the only learner AI wait with real traffic.

| Route | Calls, 11-29 to 12-05 | p50, 11-29 to 12-02 | p50, 12-03 to 12-05 | p95, 12-03 to 12-05 |
|---|---|---|---|---|
| `/api/voice-practice/pronounce` (Telegram) | 312 | 1.4–2.0 s | 1.6–3.2 s | 8.8–9.3 s |
| `/api/v3/android/voice/pronounce` | 130 | 1.6–2.1 s | 4.1–5.7 s | 11.3–14.4 s |
| `/api/v3/pwa/voice/pronounce` | 47 | 1.3–2.0 s | 1.9–2.4 s | 2.3–4.0 s |

- Before 12-03 the p95 was 1.8–5.7 s on every platform. The slowdown starts
  two days after the deploy. Database-only routes did not slow down in the
  same days. Seven of the week's eight fallbacks (below) came from Gemini
  between 12-03 and 12-05, which points to the provider. The app does not
  log how long the speech-to-text step takes, so this is not proven.
  Android grew the most; an Android client change in the same days is not
  ruled out.
- Voice message turns: one call in 7 days (`/api/voice-practice/message`).
  The PWA and Android message routes had none.
- Android assistant: `POST …/assistant/conversations/{id}/messages` answers
  in 39–54 ms. It only queues the request; the answer runs in the
  background, and the client polls `…/assistant/requests/{id}`. The time to
  the answer is not logged (`assistant_completed` is not in the Railway
  logs), so it cannot be read.
- Live voice: two socket connects in the week. The HTTP metrics carry no
  duration for a WebSocket upgrade, so connect time cannot be read.

**Fallback share.** Eight fallback warnings from 11-29 to 12-06, against
about 490 pronunciation calls alone, so under 2%:
- six speech-to-text fallbacks on Gemini `503` "high demand" (one on 11-29,
  five from 12-03 to 12-05);
- one chat fallback on `503` (12-05);
- one chat fallback on `429` (12-04). The Gemini project hit its free-tier
  limit of 15 requests a minute for `gemini-3.5-flash-lite`. The fallback
  answered, so the learner was not affected.

**Other external calls on learner paths** all have an explicit bound:

| Call | Bound | Source |
|---|---|---|
| TTS | 9 s; 35 s with 5 s connect; 5 s with 3 s connect | `app/services/tts_service.py` |
| Android push (FCM) | 6 s | `app/services/android_push_service.py` |
| Web push | 8 s | `app/services/webpush_transport.py` |
| Currency rates | 5 s | `app/services/subscription_currency_service.py` |
| Google and Apple sign-in | 8 s | `app/services/google_auth.py`, `app/services/apple_auth.py` |
| Lava checkout | 10 s, 5 s connect | `app/services/lava/client.py` |

The design's earlier "push, currency and OIDC use 5–6 s" was not exact; the
table has the real values.

**Time to the first useful response.** For pronunciation the useful answer
is the score, and the score needs the whole AI answer, so streaming would not
show anything earlier. Reply turns, which could stream, have almost no
traffic. So there is no streaming evidence to write, and nothing is built.

**For the owner:**
- If pronunciation stays slow, a timing line for the speech-to-text and
  reply steps (durations only, no learner data) would show whether the
  provider is the cause. This is a proposal; nothing is added.
- The Gemini free-tier limit (15 a minute per model) was reached once. More
  learners at once would send more calls to the paid fallback. Moving the
  Gemini project to a paid tier is a billing decision.

**Tests** (2026-12-01): the 23 voice and AI test modules pass, 422 tests.

## Installed iPhone repeat launch: cache code separately (tasks 2.17–2.18)

Existing December 3–10 launch beacons still show slow Home Screen opens:
24 worker-controlled launches have course-ready p50 3917 ms/p75 5094 ms.
Seven without a worker have p50 2602 ms. These small, unmatched groups are
a lead, not causal proof. Installed launches frequently redownload the
entire HTML as 200; an ordinary warm lab 304 did not model that cost.

The main classic-script block is now derived byte-for-byte from the
unchanged canonical shared HTML and addressed by its SHA-256. Only that
public code can be immutable; HTML still passes the server's session gate
and stays `private, no-cache`, and APIs remain private. Unknown script
versions are no-store 404. One bounded compilation cache uses source file
metadata. No generated source copy, database migration or dependency.
The current HTML is 45047 gzip bytes, versus 259732 bytes for the shared
inline source; the runtime itself is unchanged. Its fetch priority is low
so first-viewport render assets take precedence on a cold open.

Run the existing lab with the observed full-HTML repeat behavior:

```bash
.venv/bin/python scripts/measure_pwa_lab.py --parts launch --widths 390 --runs 2 --course-html-200 --out lab.json
```

The flag changes only course conditional-GET handling in the synthetic
fixture; compression, network shaping, static caching, service worker,
auth-shaped fixture and HTML cache headers retain the documented profile.
Before: canonical inline application code plus task 2.17's preload.
After: the identical code in the versioned script. Two cold/warm pairs per
engine, 390 px, 150 ms/1.6 Mbps, Chromium 4x CPU, WebKit unthrottled:

| Repeat full-HTML open | Before | After |
|---|---:|---:|
| Chromium course ready | 2357 ms | 899.5 ms |
| WebKit course ready | 2004 ms | 793 ms |
| Transferred bytes, either engine | 271.2 KB | 61.0 KB |
| Chromium CLS | 0 | 0 |
| Page exceptions | 0 | 0 |

A final WebKit cold comparison alternated inline/extracted/extracted/inline
on the same harness: median first paint 2066.5 → 1563.5 ms, course ready
3793 → 3573 ms. The low-priority runtime avoids competing with the shell's
critical assets. This is better than the inline baseline but does **not**
establish the 1500 ms cold-shell goal or real Home Screen process startup.
Physical acceptance remains task 5.1; do not archive the whole initiative.

Navigation preload starts the authenticated network read during worker
startup where supported, consumes its original status/redirect and never
caches a document. Unsupported/failed preload uses the original fetch.
Real-browser delayed-dispatch tests prove overlap and one request. The
ordinary live-worker/304 lab showed no material timing win from preload
alone. Disable preload before reverting to a worker that cannot consume it.

Failed or ten-second stalled runtime loading shows the existing course
error card with canonical UZ/RU/TJ `courseLoadError.*` and explicit reload
retry. Dependent scripts retain their original parser order/scope and are
not initialized after a missing runtime. Tests cover exact source bytes,
hash rotation/unknown versions, bounded cache, private/authenticated HTML,
three-locale browser repeat caching, failure/stall/retry, Push and cookie
replacement/expiry on Chromium and WebKit. Shared Mini App source and SDK,
Android/API/payment/grade contracts, and frozen Desktop code are unchanged.
Analytics Impact: existing readiness beacon/events are unchanged; failed
pre-runtime launches have no readiness beacon. Monitoring Impact: existing
page-level course diagnostics and private intake remain unchanged.

## Inbox feed: one template read per page (task 4.6)

**Where.** `CourseNotificationService.list_for_user` builds the Inbox feed
for `/api/v3/pwa/notifications`, `/api/v3/android/notifications`, the
course map (`/api/v3/map` and `/api/v3/pwa/map`) and the desktop course.
Every caller asks for the default page of 8 rows (`MAX_FEED_ITEMS`); 20 is
the cap.

**When it costs.** A row keeps the text it was sent with. If the learner
now reads in another language, rows with an Admin template are rebuilt in
that language. Since #349 each Smart row read `notification_templates`
again for this. Other template keys were already read once per page. A row
in the reader's own language needs no read.

**Before** (local PostgreSQL 15, `list_for_user`, median of 400 runs):

| Page | Statements | p50 |
|---|---|---|
| 8 rows, no Smart rows | 1 | 3.0 ms |
| 8 Smart rows, same language | 1 | 2.3 ms |
| 8 Smart rows, another language | 9 | 19.2 ms (+548%) |
| 20 rows, no Smart rows | 1 | 3.6 ms |
| 20 Smart rows, another language | 21 | 15.6 ms (+335%) |

That is far over the 10% threshold, so the template is now read once per
key per page. `feed_variant` (`app/services/smart_reminder_messages.py`)
applies each row's stored variant to the template that was already read.
The D33 text library is unchanged. `resolve_for_feed`, which the push copy
uses for one row, behaves as before.

**After:** 2 statements at either page size. A Smart page read in another
language takes p50 3.1 ms for 8 and for 20 rows, against 2.3–2.6 ms for a
page with no Smart rows in the same run. What is left is the one template
read. The machine was under heavy load during both runs, so compare rows
within a run, not across runs.

**Production** before the change (Railway HTTP metrics, 7 days to
2026-12-05): `/api/v3/pwa/notifications` daily p50 21–39 ms, 1–3 calls a
day; `/api/v3/android/notifications` p50 43 ms, p95 45 ms, 6 calls on one
day. A cross-language Smart page is rare, so the route p50 will barely
move.

**Post-deploy reading (2026-12-10).** Service-scoped Railway HTTP logs from
the #398 deploy (2026-12-06 07:29 UTC) through December 10 contain two PWA
reads (20 and 28 ms, median 24 ms, nearest-rank p95 28 ms) and six Android
reads (24–40 ms, median 31.5 ms, p95 40 ms). All return 200. This small
sample shows no observed route regression; it cannot establish a typical
cross-language Smart-page improvement because logs do not identify that
page composition. On December 10, the isolated PostgreSQL and SQLite
regression passes again: 8 tests and 48 UZ/RU/TJ/page/template subtests.

**Test.** `tests/test_inbox_smart_feed.py`, on SQLite and, with
`PWA_PARITY_TEST_DATABASE_URL`, on real PostgreSQL. It reads an 8-row and a
20-row Smart page in UZ, RU and TJ. It checks that the page equals the
per-row build from #349, and that the RU and TJ pages show the library
variant in that language. It runs this with no template row, with a custom
RU text, and with the template disabled. A page read in another language
issues 2 statements, one of them the template read. A same-language or
non-Smart page issues 1. The test fails on the old code (9 and 21
statements).

## Backend course-map template cache

- Cache only seven public, static level templates in bounded process memory. Key on file metadata so changed files invalidate automatically.
- Deep-copy for each request; apply all user data and entitlements **after** copying.
- Keep authenticated PWA POST map `no-store`, owner header and CSRF untouched.
- Do not cache a shared personalized response, payment status, or authentication credentials.
- Synthetic performance tests are useful for algorithmic changes but cannot replace production PostgreSQL p50/p95, query-plan inspection, or Safari timing.

## Release gate

No merge to `main` or production deployment until the latest targeted backend tests, real isolated PostgreSQL integration and PWA WebKit checks pass. Label incomplete UX work as incomplete rather than treating a skeleton alone as fully progressive API loading.


## Mandatory engineering workflow while CI runs

Do not idle while a CI workflow is pending. Inspect all changed code and direct callers/consumers in parallel: authentication and account ownership, Trial/Free/Pro entitlements, session/CSRF boundaries, request deduplication/cancellation, failure/retry and cache invalidation, Mini App and Android shared API contracts, and real frontend lifecycle behavior. Record findings with exact files/functions and add a focused regression test for any confirmed defect. Keep unverified tests **pending** (not passed) and keep all changes on a Draft PR until the final commit has green required checks.

An earlier CI failure traced to a browser test running at `about:blank` instead of `/iphone-pwa/course`; test routing was corrected without weakening PWA path guards.


## Backend performance master checklist

This is the **full scope for Backend + learner PWA**, not an instruction to install every listed technology. Each item requires a code-path audit, evidence of actual need, a minimal fix where justified, and an affected regression test. An unchecked item means **not yet accepted across the product**, even when a narrower course-map optimization has already shipped in this branch. Track measured before/after results and any justified "not needed" decision next to the relevant item; do not mark unchecked work complete based on a passing CI badge.

- [ ] **Baseline and bottlenecks:** map route-to-DB/service dependencies; measure cold/warm API p50/p95, SQL count/latency and relevant request errors, on controlled and production-like environments.
- [ ] **Duplicate and redundant work:** deduplicate equivalent in-flight reads per user/session/parameter, cancel obsolete queries where safe, avoid unnecessary DB/HTTP work on re-render; never dedupe writes across distinct intents.
- [ ] **N+1 SQL:** inspect actual slow endpoints and query plans; batch or eager-load only where the N+1 is demonstrated. Record before/after query counts.
- [ ] **PostgreSQL queries and indexes:** check filters, joins, sort order, SELECT only necessary columns and add indexes only after EXPLAIN ANALYZE / workload evidence; avoid unnecessary write overhead.
- [ ] **Pooling and transaction boundaries:** audit existing database connection pooling, leaked sessions and long-held locks; move network/CPU tasks outside transactions; preserve atomic business logic.
- [ ] **Pagination and bounded responses:** use cursor/keyset or page-based pagination appropriate to list stability; cap page size and response payload for histories, dictionaries, analytics and other long results.
- [ ] **HTTP efficiency and resilience:** validate timeouts, retry/backoff (only for safe/idempotent operations), explicit cancellation and failure states for every external service; independently executable requests should run concurrently with safe bounds.
- [ ] **Compression and static serving:** verify Brotli/Gzip delivery and CDN/browser caching rules, cache-control, compression ratios and correct MIME/ETag behavior; do not compress tiny/already-compressed bodies blindly.
- [ ] **Cache safely:** audit Cloudflare/CDN, browser and bounded in-process caches before suggesting Redis; define cache keys, TTL, owner isolation and invalidation. Never share auth, payments, Pro/Trial entitlements or private progress through public caches.
- [ ] **Deferred/background work:** profile slow synchronous tasks, use the existing safe queue/worker pattern where necessary, and handle retries, idempotency and user-visible status. Do not add a queue with no measured need.
- [ ] **AI response streaming:** evaluate first-token latency and product/client support before token streaming; ensure authorization, cancellation, safe markdown display and failure handling. Do not fake streaming.
- [ ] **Service footprint:** audit unused dependencies, excessive imports, event-loop blocking and server-to-PostgreSQL/network distance; consider load balancing or more app replicas only if capacity evidence demands it.
- [ ] **Observability:** collect route/SQL performance and slow-query diagnostics with bounded, privacy-safe labels; prefer existing instrumentation, adopt OpenTelemetry only if a gap is demonstrated. No tokens, prompts or student data in logs.
- [ ] **Capacity tests:** reproduce likely concurrent user load, check pool limits and lock contention, and verify shared API compatibility for Mini App and Android clients.

## PWA performance master checklist

The existing **Required: Initial Render & Progressive Loading** section remains mandatory. These additional items cover PWA surfaces beyond the initial course shell. Check them individually after validating the actual routes and components; do not claim product-wide coverage from one course test.

- [ ] **First paint / real shell:** visible brand, header, navigation, first viewport and safe geometry without waiting for slow API; only the data-bearing section shows an appropriately sized neutral skeleton.
- [ ] **Independent section lifecycle:** Course, Practice, Voice, Rating, Friends, Profile and every future learner PWA section implement separate loading, empty, error, retry and ready states; one failed/slow request must not blank other ready sections.
- [ ] **First-viewport imagery:** prioritize real HSK AI logo/mascot and visible essential assets; do not lazy-load LCP imagery. Preload/fetchpriority only with a measured LCP benefit.
- [ ] **Images and layout stability:** genuinely offscreen images/embeds lazy-load with reserved dimensions; compare responsive WebP/AVIF against originals for real bytes/quality; prevent CLS and broken mascot paths.
- [ ] **Requests and user input:** no duplicate in-flight GETs across tab/locale rerenders; cancel stale or no-longer-relevant requests, debounce search/autocomplete with abort of superseded work; never debounce payment/lesson submission writes.
- [ ] **Lists and heavy screens:** paginate API-backed data, virtualize long lists if profiling warrants it, and avoid eagerly rendering inactive tabs.
- [ ] **Code and asset delivery:** measure JS/CSS bundle weight, route-based splitting, delayed third-party scripts, self-hosted minimal font weights, static CDN, immutable hashed asset caching and safe service worker update/invalidation behavior. Assess SSR/SSG for eligible public pages only; never send personalized private course data via prerendered static HTML.
- [ ] **Rendering and update behavior:** eliminate unnecessary re-renders; parallelize independent reads, revalidate trusted in-memory cached state without flashing stale private content, use optimistic UI only for reversible non-sensitive changes.
- [ ] **Failures, access and sessions:** navigation is not dead on timeout; per-section retry is possible. Never display another account's data or imply Pro access while ownership/entitlement status is uncertain.
- [ ] **Device and real-user evidence:** test iPhone Safari/WebKit, reduced motion, slow network, low-end device, stale cookies/CSRF, account switching, session expiry; collect LCP/CLS/INP and error rates (with privacy-safe RUM if appropriate).

## Future feature invariant

**Permanent Definition of Done for all new or materially modified Backend APIs and learner PWA features, including features added after this performance project is merged:**

1. Read this document **before designing or coding** a new PWA screen, tab, card, search, list, image or backend API endpoint. New features inherit these constraints automatically; never wait for a later "performance optimization" task.
2. Every new learner PWA view must render a useful authorized shell before its slow data requests settle, with its **own** skeleton and loading/empty/error/retry states. Protect authentication first: an unverified session can show only public/non-personalized shell, not stale account data, Pro badges or lessons.
3. Prioritize visible logo/mascot/above-the-fold assets, defer genuinely offscreen resources, reserve image/card geometry, reduce request duplication and avoid blocking unrelated sections. Add debounce, pagination, virtualization, optimized image formats and code splitting where the usage profile warrants them.
4. Every new API must consider bounded response size, correct SQL/query count, transaction/pool behavior, timeout/cancellation, cache ownership and invalidation, and safe parallel work **at implementation time**. If not applicable, document the reason rather than adding a service or technology.
5. For the **historical Backend/PWA-only implementation phase described in this document**, Android native was not modified. This is **not a prohibition for the current combined PWA + Android + Backend initiative**, which must include Android native work and appropriate client-specific tests. Preserve contracts consumed by Android, Telegram bot and Mini App, and check all shared API changes for compatibility.
6. Preserve user isolation, CSRF/session checks, course progress, Trial/Free/Pro decisions, purchases, refunds and expiry. No optimistic entitlements and no public caching of private data.
7. **Native Android** screens follow the same rules with the existing Compose/ViewModel architecture: useful first frame, per-section loading/empty/error/offline states, lifecycle-aware cancellation, no duplicate reads. State that must survive a detail-and-back round trip (list scroll, search, filters) is owned above the branch that leaves composition, so returning lands where the learner left.
8. **Back navigation is one step per gesture** on every surface: PWA edge swipe, Telegram BackButton, browser/Android history back and the system back all end in one `NavBack.goBack()` (PWA) or one `BackHandler` step (Android). A new PWA layer registers in `NavBack.LAYERS` (or as a nested `RESOURCE` target), is opaque while dragged and closes before its transform resets; extend `tests/e2e/test_pwa_swipe_back.py` when adding one.

## Performance acceptance for every future change

- In each PR changing Backend/PWA behavior, record the **affected routes/sections**, expected performance effect, cache/auth/privacy implications, and chosen measurements. Distinguish "not applicable" from "not checked".
- Include a focused regression test for each new feature or meaningful logic change. PWA tests must verify independent shell/skeleton/ready/failure/retry behavior and avoid extra API calls under slow-network, locale re-render and navigation when relevant. Backend tests must verify query count/ownership/timeout where relevant.
- Run the CI workflow `.github/workflows/backend-pwa-performance-contract.yml`. Its guard requires this document and permanent links in `AGENTS.md` / `AI_RULES.md`, and refuses Backend/PWA/Android implementation changes without accompanying regression tests on pull requests and main integration (Android: a changed `android/app/src/test` or `androidTest` `*Test.kt`; Android CI runs the JVM suite, instrumentation runs locally on the `direct` flavour) (intermediate feature-branch pushes check the permanent policy without demanding a test in each small commit). PWA changes also run Chromium and WebKit shell/section and swipe-back regressions; applicable backend changes run targeted course-map tests.
- **CI is a guardrail, not proof of performance:** a test file being modified does not prove it covers every new component. Review the test assertions and use slow-network filmstrips, p50/p95, LCP/CLS/INP and database evidence to sign off the affected behavior.
- Do not silently turn incomplete measurements or failed checks into green checkboxes; a future feature is not finished merely because it renders or its PR CI passes.
