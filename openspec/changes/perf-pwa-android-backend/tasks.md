# Tasks

Order: PWA → Android → Backend, as the owner asked. Android stays in the same
initiative and regression matrix.

Each package is its own pull request with its own tests. Every completion note
carries an "Analytics Impact:" and a "Monitoring Impact:" line. Every PWA HTML
edit re-anchors the i18n line counts and `reviewed_sha1` once, by exact line
identity.

## 1. PWA measurement baseline (no product code)

- [x] 1.1 Add `scripts/measure_pwa_lab.py`, built on the existing `ScreenPage`
  e2e fixture.
  - It serves the fixture over HTTP with production-like gzip, ETag and
    immutable headers, and fails if the first response lacks them.
  - It runs cold and warm, at 320, 390 and 430 px, on Chromium and WebKit,
    with slow 4G and 4× CPU, and prints JSON.
  - Document the command and the profile in
    `docs/PERFORMANCE_PWA_PROGRESSIVE_LOADING.md`.
  - Verify: the documented command runs as written, and two consecutive runs
    agree within 15% on FCP and course-ready.
  - Result (2026-11-22):
    - two full runs agreed within 7.5%;
    - the launch baseline is in the contract doc;
    - the network is shaped on the server, so both engines see the same
      network;
    - WebKit runs without a CPU slowdown, which Playwright cannot apply to it;
    - `tests/test_measure_pwa_lab.py` runs in the CI guard.
- [x] 1.2 Extend the harness fixture, reusing the lesson and practice
  fixtures already in `tests/e2e/`, to drive:
  - a real lesson open, one exercise advance, and lesson finish → result;
  - the five real practice pages and the Voice live page, plus a Test exam
    start and a Mistakes review start;
  - the login and onboarding first paint.

  Verify: the harness reports, per action:
  - time to the first usable exercise, the next exercise and the result
    screen;
  - each practice page's first useful frame;
  - how long the parent entry is the only thing visible;
  - whether and how long the panda was visible.
  - Result (2026-11-23):
    - `flow_fixture` extends `ScreenPage`. The course, the five practice
      pages and Voice come from `app/api/pwa_auth.py`'s own builders. The
      exam comes from the exam service's material helpers. A unit test
      checks that each lab route serves the file its production route
      serves.
    - Each action is timed inside the page, from the tap to its ready state
      plus one frame. Failed actions are reported as unmeasured.
    - Full run: 23 actions × 3 runs on both engines, all measured, with no
      page errors. The readings are in the contract doc.
    - The 1.1 launch numbers held within 3%. Warm launch transfer is now
      14 KB instead of 4.4 KB, because the fixture now serves real lesson
      content: the course prefetches lessons 1 and 2, as in production.
    - Not modelled:
      - first-time TTS synthesis (a cached phrase is served);
      - CSP on the three entry pages;
      - the live voice relay (Voice runs on a fake microphone).
      - Memorize has no PWA tile, so it opens through the same call a
        tile would make.
- [x] 1.3 Record the before baselines with 1.1 on both engines, and set a
  target per action from them. Record them in the contract doc, which closes
  its open items "every screen at 320/390/430", "filmstrip LCP/CLS/INP" and the
  Rating filmstrip.
  - Cold and warm launch, with the LCP element named per engine and the time
    until the Tabler icons are visible.
  - For the cold launch, what each parser-blocking `<head>` resource costs
    the first frame: the four character scripts and the stylesheets (design
    decision 13; the Telegram SDK is not on the PWA course route). With a
    held map request, the filmstrip from the first paint to course ready
    must show the shell skeleton, never a blank or "…" frame.
  - Today's pull-to-refresh on Course, Rating and Profile: release to the
    first new frame, and release to settled content (the before numbers for
    2.10).
  - Answer tap to feedback in the in-lesson personal review and in the
    Mistakes review, with the server held (the before numbers for 2.11).
  - The limit and Pro sheet, first and repeat open: tap to its first frame,
    and tap to plans with an active pay button. The checkout and trial
    layers: tap to the child's first paint (the before numbers for 2.12).
  - Login and onboarding first paint.
  - Tab switches.
  - First open of each layer: Dictionary, Phrases, five practice pages, the
    Voice live page, Inbox, Settings.
  - For every skeleton surface, the filmstrip of a warm (fast) open:
    - whether placeholder bars flash before content;
    - whether the shimmer runs as one synchronized sweep.

    A flash or competing waves becomes a fix inside the task that owns that
    surface (2.3, 2.8), or a new item with the filmstrip as evidence.
  - Dictionary search with hanzi, pinyin and a translation query, with the
    slowest event duration (INP proxy).
  - Swipe-back, from a layer and from a root tab.
  - Lesson open, exercise advance, and lesson finish → result.
  - Session starts: Test exam and Mistakes review.
  - For Dictionary and Phrases: when the child first paints, whether that
    first paint shows content, a skeleton or an empty list, and when the
    parent cover is removed.
  - The main-thread time of `telegram-web-app.js` before FCP, cold and warm,
    in the PWA child pages that still carry it (Dictionary, Phrases). If it
    exceeds 50 ms on Chromium 4×, that is evidence for a follow-up to defer
    it on the PWA path; nothing is changed in 1.3.
  - The console and page errors per action.

  Verify:
  - the table lists both engines;
  - every action has a number or is marked "unmeasured" with the reason;
  - every action has a target set by the rule in design decision 12;
  - the error count per action is recorded as the baseline for "no new
    error".
  - Result (2026-11-23):
    - Two full runs (`--parts all`) and two runs of `--parts refresh,pro`, on
      both engines. Every action has 6 measured runs on each engine, with no
      console or page error. The baselines, the decision 12 targets and
      their owners are in the contract doc, "Baselines and targets".
    - The harness now models the service worker:
      - an action part starts after the cold launch's icon font has arrived,
        and its context holds back the warm-up, so a first open means files
        not cached yet;
      - the warm launch is measured after the warm-up and the worker's
        takeover, and both are reported;
      - Dictionary, Phrases, checkout and trial are also opened as a
        returning learner, and pull-to-refresh is measured only that way;
      - a unit test checks the warm-up model.
    - Corrected: the Telegram SDK is not on the PWA course route (design
      decision 13). Its main-thread time in Dictionary and Phrases is 11 ms,
      under the 50 ms rule, so there is no follow-up.
    - No single head resource costs 100 ms. The four character scripts
      together cost 198 ms on Chromium, which is the evidence for 2.9.
    - The contract doc lists 8 findings that no task owns yet, for the owner.
      They include the icon font on a first launch, the 2.5 frame gate below
      today's baseline, and WebKit's cold shell, which head moves cannot bring
      to 1500 ms.
- [x] 1.4 Real-user launch timing (PWA only) through the existing `clog()`
  beacon to `/api/v3/clientlog`.
  - One beacon per launch after the course is ready.
  - Fields: navigation timing, FCP, LCP, CLS, the slowest event duration,
    course-ready time, cold/warm, 200/304, whether the service worker
    controls the page, viewport class, standalone or browser. The worker
    field shows whether Safari pays the WebKit takeover seen in 1.3 (owner,
    2026-11-23).
  - No account, text or token. No retry.
  - It fits the endpoint's limits: at most 14 context keys, each value at
    most 220 characters. The keys are named in the contract doc.

  Verify:
  - an e2e test asserts exactly one beacon per launch, with only the allowed
    keys, and none when the course fails;
  - the analytics and monitoring checker passes;
  - after deploy, 7 days of beacons are read with `railway logs` and their
    p50/p75 recorded in the contract doc.

  Status (2026-11-23):
  - The beacon and its tests are done. They are
    `tests/e2e/test_pwa_launch_timing.py` (Chromium and WebKit) and a lab
    cross-check. In it, FCP, LCP and the HTML end match the lab within 1 ms.
    Course ready matches within 1 ms on Chromium and is 26–58 ms earlier on
    WebKit. The keys and engine notes are in the contract doc ("Real-user
    launch beacon").
  - Status (2026-11-29): done. The owner accepted about 6 days of beacons
    as the reading: 78 launches from 2026-11-23 to 2026-11-28, read from
    every deployment's logs. p50/p75 per group are in the contract doc.
    Course ready p50 is 3654 ms overall: 3902 ms on the Home Screen when
    the worker controls the launch, against 2861 ms without it, and
    2255 ms in the browser. Every launch downloaded the full HTML (no
    `304`). Whether to act on the worker cost is the owner's decision
    (decision 3, decision 13).

## 2. PWA fixes (each its own pull request, after 1.3)

- [x] 2.1 One edge swipe = one back step: claim the left 16 px strip, keep a
  one-gesture token, and close before resetting the transform
  (`course-v3.html`). Verified on Chromium and WebKit
  (`tests/e2e/test_pwa_swipe_back.py`, which fails on the old code) and with
  iOS Simulator Safari. Merged in PR #346.
- [x] 2.2 The dragged dictionary word page is opaque, with its scene art
  (`hsk-lugat.html`). Verified by
  `test_dragged_word_page_is_opaque_and_closes_before_it_snaps_back`. Merged in
  PR #346.
- [x] 2.3 Inbox loading and error states (`iphone-pwa-notices.js`, the Inbox
  layer in `course-v3.html`). Show notice-shaped placeholder rows while the
  feed is pending. On an error, keep the existing error text and add an
  in-place retry labelled `courseLoadError.btn` (reviewed UZ/RU/TJ; no new
  copy). Owner-switch checks stay unchanged.
  Verify:
  - a held-request test in `tests/test_pwa_notices_ui.js` covers
    pending → rows, fail → error → retry → ready, and an owner switch;
  - a Chromium/WebKit geometry check at 320, 390 and 430 px shows ≤8 px;
  - the i18n guard passes;
  - lab Inbox open before/after from 1.1.

  Status (2026-11-23): done. The behaviour, geometry and lab numbers are in
  the contract doc ("Inbox loading and error states").
  - `tests/test_pwa_notices_ui.js`: pending, one feed settled, both settled,
    both failed, retry, partial failure and retry, and an owner switch on a
    retry and on a late answer.
  - `tests/e2e/test_pwa_inbox_states.py` (Chromium and WebKit): title, Back,
    list and first row move 0 px at 320, 390 and 430 px; error → retry →
    rows; the fade, and none under reduced motion.
  - The i18n guard passes. Only the two asset tokens change in
    `course-v3.html` and `subscription.html`.
  - Lab, 390 px: the timing is unchanged within noise and inside the
    targets on both engines.
- [x] 2.4 Embedded layers (Dictionary, Phrases): a matching skeleton, never a
  loading text, with Back and Retry (design decision 5, owner rule; PWA path
  only).
  - Before the child paints, the parent cover shows the real title, a working
    Back icon and, after 150 ms, bars shaped like the child's first viewport.
    It shows no "Yuklanmoqda…" or other loading text.
  - Each parent skeleton is drawn from a small table of the child's own
    measurements.
  - `hsk-lugat.html` gains static row placeholders in `#list` under
    `html.hsk-pwa-browser`, so its first paint is the same skeleton.
    Phrases keeps its `.phrase-skeleton`.
  - `hsk-lugat.html` and `hsk-gaplar.html` signal their first paint to the
    parent. The parent removes its skeleton then, with `load` as the
    fallback.
  - After 20 s without the signal, the skeleton gives way to
    `courseLoadError.body` with Retry and Back. Retry reloads the frame.
  - The Test and Mistakes hubs use the same cover through the practice boot
    (2.8).
  - On the PWA path, Dictionary and Phrases no longer load
    `telegram-web-app.js` (owner, 2026-11-23; 1.3 measured 0.08–0.58 s of
    cold first paint). First show that no code on those pages calls
    `Telegram.WebApp` on the PWA path unguarded. Telegram keeps the script.

  Verify, on Chromium and WebKit:
  - no frame of any open shows a loading text, fast, held or failing;
  - the PWA Dictionary and Phrases responses carry no `telegram-web-app.js`,
    and Telegram's still do;
  - a held child page shows the title, Back and the skeleton bars, and Back
    works;
  - the parent and child skeletons agree within 2 px for the header and the
    first three rows at 320, 390 and 430 px;
  - a fast child page shows no skeleton-bar flash;
  - a never-loading page shows the error after 20 s, and Retry recovers;
  - `test_pwa_swipe_back.py` still passes, the i18n guard passes, and the
    lab before/after from 1.3 is recorded;
  - Telegram is unchanged (`test_miniapp_smoke.py`).

  Status (2026-11-23): done for Dictionary and Phrases. The Test and Mistakes
  hubs follow in 2.8. Behaviour, geometry and lab numbers are in the contract
  doc ("Dictionary and Phrases cover").
  - The cover is drawn from `LAYER_COVER`, the child's measured layout. It
    reveals at the child's first-paint signal, which the PWA layer response
    adds; `load` is the fallback. After 20 s, or a non-layer page on `load`,
    it shows the error with Retry and Back.
  - Changed from the design: `hsk-lugat.html` gets no static rows. Its
    header is in Uzbek until init, which also draws the list, so the signal
    comes after init and the cover hands over straight to the real rows.
    The shared Telegram files keep their bytes; the SDK is dropped from the
    PWA responses only.
  - `tests/e2e/test_pwa_layer_cover.py` (Chromium and WebKit): no loading
    text; header and first three rows within 2 px at 320, 390 and 430 px; no
    bar flash for a fast child; Back before the child exists; the 20 s error
    and Retry; a failed request errors at once; no SDK request.
  - `tests/test_pwa_browser_auth.py`: the PWA responses carry the signal and
    no SDK, revalidate with 304, and Telegram's files are unchanged.
  - Lab, 390 px, median before → after: Dictionary first open 7396 → 1633
    ms on Chromium and 8637 → 2545 ms on WebKit. The cover no longer waits
    for the page's background `hsk-extra.js`. Repeat and returning opens
    stay within their targets. Phrases and Inbox opened right after the
    Dictionary now share the slow link with that download; opened without
    it, they are unchanged.
- [x] 2.5 Root-tab live peek, per design decision 6 (owner choice a).
  - At drag start, the back destination is shown as a fixed, inert underlay
    at its `App.show` scroll position.
  - The dragged tab is opaque.
  - Release lands through `goBack()`; cancel restores the tab.
  - Reduced motion: no follow, and the edge swipe still goes back one step.

  Verify:
  - `test_pwa_swipe_back.py` gains root-tab cases on Chromium and WebKit:
    - mid-drag, the uncovered strip shows the destination's painted content
      (never empty paper), for Course and for a tab-to-tab history;
    - release is one history step, and the destination anchor is within
      8 px of its underlay position at 320, 390 and 430 px;
    - cancel leaves `SCREEN` and history unchanged;
    - under reduced motion there is no underlay, and it is one step back.
  - The performance gate on Chromium with 4× CPU: no long task over 50 ms
    at drag start, and drag frames at p95 ≤19.8 ms: today's root-tab drag
    (18 ms in 1.3) + 10%, set by the owner on 2026-11-23. If it fails, stop and
    report to the owner (decision 6).
  - An iOS Simulator recording at 390 px.

  Status (2026-11-29): done; see "Root-tab live peek" in
  `docs/PERFORMANCE_PWA_PROGRESSIVE_LOADING.md`.
  - The tests pass on Chromium and WebKit.
  - The gate passes: no long task, drag frames p95 19 ms at 4× CPU. Course
    is laid out at the edge-strip touch, before the drag begins.
  - WebKit drag frames are slower (p95 27 and 34 ms, against 18 and 25 ms);
    release to settled is about 270–390 ms shorter on both engines.
  - The recording was made on iPhone 17 (402 pt) Safari; 390 px is covered
    by the tests. The owner checks the drag on a real iPhone (5.1).
- [x] 2.6 Back and scroll audit, one layer at a time:
  - Settings, Friends, Inbox and checkout;
  - lesson dialogs, the writer overlay and the five practice pages.
  - During an active lesson, test or Mistakes review, edge swipe must **not
    drag the screen**; a completed back gesture opens the existing exit
    confirmation flow instead. Cancel keeps the same question; confirmed exit
    follows existing save rules (no false resume promise). Other screens retain
    their swipe behavior. Cover this in iPhone WebKit regression tests.
    - **Lesson:** the existing "Darsdan chiqasizmi?" sheet. Verify that the
      promised resume holds on both paths (`saveLessonResume()` and
      `Foundation.pause()`).
    - **Test exam and Mistakes review (owner choice a):**
      - a confirmation sheet in each page's own style, with the copy in
        design.md (approved by the owner on 2026-11-22);
      - their ✕, the swipe and browser back all open it;
      - PWA only (`html.hsk-pwa-practice`); Telegram is unchanged.
    - **Tests** (WebKit and Chromium) for the lesson, the test exam and the
      Mistakes review:
      - during the gesture the session screen's transform stays 0;
      - after release the sheet is open and the question index is unchanged;
      - cancel returns to the same question with the same answers so far;
      - a confirmed exit leaves through the existing path (`confirmExitFlow`,
        `exitExam`, `closeReview`), with one history step;
      - outside a session (the hub, a list), the swipe still drags as today;
      - Telegram: `test_miniapp_smoke.py` passes, and the test page's ✕
        still exits at once there.

  Outside those active sessions, each layer must close in one step by edge
  swipe, browser back and Telegram BackButton, with no blank frame and the
  previous scroll kept. Fix only the defects found, adding each layer to
  `test_pwa_swipe_back.py`. Verify: Chromium and WebKit pass, and the swipe
  test's checker entry is unchanged.

  Status (2026-11-24): the active-session part is done (contract doc, "Back
  during an active lesson, test or Mistakes review"), with
  `tests/e2e/test_pwa_session_back.py` on Chromium and WebKit; the Telegram
  smoke has no new failure.

  Status (2026-11-29): the layer audit is done; see "Back outside a session"
  in the contract doc. It covered 12 layers, each closed by edge swipe,
  browser back and the BackButton path, on Chromium and WebKit. It found one
  defect, WebKit only and also on main: browser back over a scrolled course
  put the course at the top. It is fixed in `NavBack.onPop` (PWA only), with
  a regression test for the four affected layers in `test_pwa_swipe_back.py`.
  The swipe test's checker entry is unchanged.
- [x] 2.7 Lesson open, exercise advance and lesson finish → result.
  - If 1.3 shows one misses its target, trace it in Chromium and WebKit and
    fix only the top cause.
  - For finish → result, the only allowed change is the save state: the
    existing button's pending state while `lesson/complete` runs. No
    optimistic XP, rank or streak.
  - Lesson grading, progress and payment code are not changed.

  Verify: lab before/after, and the existing lesson e2e and unit suites pass
  (`test_lesson_streak_celebration.py`, `test_pwa_learning_parity.py`).
  Otherwise record "meets target".

  Status (2026-11-29): meets target; no code change. See "Lesson open,
  advance and finish" in `docs/PERFORMANCE_PWA_PROGRESSIVE_LOADING.md`.

- [x] 2.8 Panda only for a slow session start; skeletons for the hubs (design
  decision 9).
  - **Session starts:**
    - Lesson entry, Recognition, Pronunciation and Memorize on open, Test
      `openExam(...)`, Mistakes `startReview(...)`, and in-frame restarts.
    - They show the panda only if preparation passes 300 ms. Once shown, it
      stays at least 300 ms.
    - It is passed as a PWA-only option to `beginLessonEntry` and to the
      practice boot. The 720 ms lesson minimum stays for Telegram only.
  - **Hubs:**
    - Test centre (`#ex-list`) and Mistakes centre (`#content`) get
      layout-faithful skeletons in the child page, under
      `html.hsk-pwa-practice` only.
    - The boot reveals the frame at the child's first paint.
    - Until then, the parent entry is the decision-5 skeleton (title, Back,
      exam-card or target-row bars), with no loading text and no panda.
    - The Mistakes spinner and text become row placeholders on first load and
      on category change.
  - **Errors:** the 20 s boot fallback gains Retry, using
    `practiceGateError.retry`.

  Verify, on Chromium and WebKit:
  - a held request past 300 ms shows the panda, and a request answered
    within 300 ms opens the session with no panda frame;
  - the hubs open with a skeleton and never show the panda;
  - the parent entry and the child loader are never visible together;
  - the boot fallback's Retry reloads and recovers;
  - the hubs pass the 320/390/430 geometry check (≤8 px);
  - reduced motion uses the same timing with no animation;
  - Telegram is unchanged: `test_miniapp_smoke.py` passes, and a Telegram
    lesson entry still shows the panda;
  - the i18n guard passes, and the lab before/after from 1.2 is recorded.

  Status (2026-11-23): done. Behaviour and lab numbers are in the contract
  doc ("Practice entry: the panda only when slow, skeletons for the hubs").
  - The rule is passed as options to `beginLessonEntry` and to the practice
    boot; the course's practice entry follows it for the first open of the
    three word pages. Telegram passes no options and is unchanged.
  - The hubs' parent cover is `PRACTICE_COVER` in `course-v3.html`; its text
    lines and the review card hold the real strings, hidden, so they wrap
    like the child. The Mistakes list loads under placeholders.
  - Changed from the design: the Test centre gets no child skeleton. It
    draws its exam list in the same task as its first paint, so the cover
    hands over straight to the real cards.
  - `tests/e2e/test_pwa_practice_entry.py` is in the progressive-browser CI
    job, whose limit goes from 18 to 30 min (main's WebKit run timed out at
    18 min on 2026-11-23, 10 min of it the browser install).
  - Lab, 390 px: the panda first shows at ~310 ms for the lesson entry and
    the word pages, and never for the centres, `openExam` or `startReview`.
    Lesson entry is ~115 ms sooner on both engines.

- [x] 2.9 Launch: a shorter path to the first frame (design decision 13).
  - Move off the PWA first-frame path only the `<head>` resources that 1.3
    shows cost at least 100 ms of the cold first frame and the shell does
    not need. The character scripts are the first candidates.
  - Before a move, show that none of the resource's call sites run before
    it arrives. Keep each file's path, so its NXT-011 monitoring identity
    (`catalog.DEBUG_ASSETS`) stays the same.
  - On the PWA route the resource loads after the first paint. Telegram
    keeps today's order.
  - 1.3 result: no single resource reaches 100 ms. The four character
    scripts together cost 198 ms on Chromium (79 ms on WebKit), so they move
    as one group (owner, 2026-11-23).

  Verify, on Chromium and WebKit:
  - a held map request shows the shell skeleton from the first paint until
    course ready, with no blank or "…" frame;
  - cold time to the shell is within its 1.3 target on Chromium. WebKit's
    target is decided with 1.4's data (design decision 13). A warm launch is
    within 10% of its baseline;
  - the lesson entry and the five practice starts still work (the 1.2
    flows);
  - Telegram is unchanged (`test_miniapp_smoke.py`), and the lab
    before/after is recorded.

  Status (2026-11-30): done. The contract doc has the behaviour, the lab and
  the tests ("Launch: the character scripts off the first-frame path").
  - The PWA course response moves the four scripts from `<head>` to just
    before `/voice-live.js`. The shared HTML is unchanged, so Telegram keeps
    today's order.
  - Every caller is in the app's main script, later in the document. The
    server keeps today's order if any earlier code names their globals.
  - Lab, 390 px:
    - Chromium cold first paint: 1200 → 964 ms;
    - WebKit cold first paint: unchanged (2130 → 2145 ms);
    - warm launches: within 2%;
    - the filmstrip shows the shell from the first paint to course ready.
  - WebKit target: 1.4's iPhone p75 first paint is 3324 ms, above 1500 ms.
    By decision 13, a follow-up traces what holds WebKit's first paint. It is
    not part of 2.9.
- [x] 2.10 Pull-to-refresh: a spinning ring, region skeletons and one exact
  threshold (design decision 14), in `iphone-pwa-refresh.js` and the tabs'
  existing loaders.
  - The threshold is one constant: 140 px of finger travel. The arc fills
    with the distance, closes and takes the accent colour at exactly the
    threshold, and un-arms if pulled back short of it.
  - A release short of the threshold springs back with no request.
  - A release past it keeps the ring spinning until every refreshed region
    settles, for at least 600 ms.
  - Refreshed regions show their existing placeholders in place:
    - Course: the initial shell body;
    - Rating: the active sub-tab's skeleton;
    - Profile: the rings and the map-driven sections.

    The header, bell, settings and nav stay real.
  - Failure or timeout restores the previous content, with one
    `courseLoadError.body` toast.
  - The `Last-Modified` check reloads the page when the HTML is newer.
  - Another pull while busy is ignored. Reduced motion: no spin.

  Verify, on Chromium and WebKit, with held and failing requests:
  - a pull to 139 px does nothing, and a pull to 140 px arms;
  - after release, the ring spins and each tab's regions show skeletons
    within one frame, then settle with anchors moving ≤8 px;
  - a failure puts the old content back and shows the toast;
  - the tab stays at the top after the refresh;
  - a newer fixture HTML date causes exactly one reload, and an equal one
    none;
  - no refresh starts over a flow, sheet, paywall or layer;
  - release to first skeleton frame ≤200 ms, and release to settled content
    within the 1.3 baseline;
  - the i18n guard passes.

  Status (2026-11-24): done (contract doc, "Pull-to-refresh: one exact
  distance, a spinning ring, the tab refreshed in place"). The PWA course
  response now carries `Last-Modified`, which the pull compares with
  `document.lastModified`, from the address the page was loaded from.
  Lab, 390 px, median ms, before → after: release to the first frame with
  the tab's skeleton 420–480 → 14–17; release to settled 1936–2160 →
  614–617 (the 600 ms minimum spin). The version check is a 304 without a
  body (Chromium); on the iPhone it is to be confirmed on the device.
- [x] 2.11 Answers graded on the device in the in-lesson personal review and
  the Mistakes review (design decision 15; owner choice (a) on 2026-11-23
  covers both).
  - **Server:** when the request declares local grading, the adaptive plan
    and the review start responses carry each question's key. Older
    clients get today's shape. Recording, re-grading, "first answer is
    final" and all learning-state and XP rules stay unchanged.
  - **PWA (`course-v3.html` overlay, `course_v3_mistakes.html`):**
    - grade with the server's exact rule and show feedback at once;
    - post the answer in the background;
    - personal review: a failure goes into the existing outbox, flushed at
      the next plan load and after `lesson/complete` settles;
    - Mistakes review: answers are queued in order, and `review/complete`
      waits for them, keeping its existing error with retry.
  - Telegram keeps server grading.

  Verify:
  - a parity test grades every `mistake_drill_factory` format on the
    server and on the client and gets the same verdict;
  - on Chromium and WebKit with the answer request held, feedback appears
    within one frame (≤200 ms) and the lesson or review continues;
  - with the request failing, the personal review continues and the answer
    reaches the server on the next flush, and the review completes once the
    queue is committed;
  - real-Postgres tests show unchanged mistake-target, box, XP and
    duplicate-answer results;
  - an old client request without the field gets no key;
  - the analytics and monitoring checker and the Mini App smoke tests pass.

  Status (2026-11-29): done. See "Answers graded on the device" in
  `docs/PERFORMANCE_PWA_PROGRESSIVE_LOADING.md`.
- [x] 2.12 Pro, trial and limit windows (design decision 16; PWA only).
  - Sheet: no loading text; as many skeleton plans as the server last
    returned; the course page's actor is reused; a repeat open shows the
    remembered overview at once, and the pay button waits for the fresh
    one.
  - At the start of a preview lesson, the overview is fetched in the
    background with `inline_preview`.
  - Checkout and trial layers: the decision-5 skeleton cover, reveal at the
    child's first paint, a 20 s error with Retry and close.
  - The trial page joins the service worker's `WARM_PAGES`.

  Verify, on Chromium and WebKit:
  - no frame of the sheet shows a loading text;
  - the first open makes one request, not two, and an owner switch still
    closes the sheet;
  - a repeat open shows the plans within one frame, the pay button is
    disabled until the fresh answer, and a changed price updates in place;
  - the skeleton-to-plans swap and the layer handoff move anchors ≤8 px at
    320, 390 and 430 px;
  - a preview-lesson prefetch records no analytics entry;
  - payment start, return, polling and the exit offer behave as before (the
    existing checkout tests pass), and the i18n guard passes;
  - the lab before/after from 1.3 is recorded.

  Status (2026-11-24): the sheet part is done (contract doc, "Pro sheet: no
  loading text, one request, plans at once on a repeat open"): no visible
  loading text, the stored plan count, the course actor, the remembered
  overview with pay waiting for the fresh answer, and the preview-lesson
  prefetch. Lab: first open ready 358 → 208 ms (Chromium) and 357 → 191 ms
  (WebKit); a repeat open shows no placeholder.

  Status (2026-11-24): the layers are done too (contract doc, "Checkout and
  trial layers: the child's header at once, revealed at its first paint").
  Until the child paints, the layer shows the child's header with a working
  close and, after 150 ms, bars shaped like its first screen. The checkout
  reveals at its first paint, the trial when its intro is drawn. A 20 s
  error with Retry. The trial page is in `WARM_PAGES`. Lab: the
  child's own paint is unchanged; the layer's first frame (22–37 ms) now
  shows the header and close instead of empty paper. Still over target:
  the checkout's first open on WebKit (1306 ms vs 1000 ms). That is the
  checkout page's own first paint; its head has three parser-blocking
  scripts, and which one holds it is not measured yet (owner decision;
  see the contract doc).

  Status (2026-11-29): the owner asked for the Pro checkout and the limit
  sheet to open as fast and as smoothly as possible (contract doc, "Open
  speed and smoothness"). The PWA checkout no longer loads the Telegram
  SDK (the page sets `tg` to null there); the sheet is focused after its
  first render; the loading view keeps the country selector's row, and the
  checkout cover follows main's new PWA checkout header (PR #363), so
  nothing moves on either engine. Chromium at 4× CPU: checkout child paint 209 → 134 ms,
  sheet first frame 116 → 101 ms (first) and 69 → 46 ms (repeat).
- [x] 2.13 PWA condition matrix (design.md, §7). It runs last in group 2,
  after 2.14–2.16.
  - For every PWA cell marked ✔, run the named test once on this branch and
    record it.
  - For every PWA cell pointing at a task, confirm that task's verification
    covers it.
  - No new test is added outside 2.3, 2.4, 2.5, 2.6, 2.8, 2.9,
    2.10, 2.11, 2.12, 2.14, 2.15 and 2.16.

  Verify: the matrix in the contract doc shows each PWA cell with a test
  name or the task that owns it.

  **Status (2026-11-30):** done. The contract doc's "Condition matrix (task
  2.13)" names a test or an owning task for every PWA cell; background and
  process death stays "not applicable" (the browser owns the lifecycle).
  - Every named test ran once on `8197776f` and passed: 22 e2e cases on
    Chromium and on WebKit, 5 Chromium-only cases, 49 unit cases and the two
    Node suites.
  - Cold and warm start, slow network and the 4× CPU cell cite the 2.15 lab
    run on this branch.
  - No test was added.
- [x] 2.14 Icons on a first launch (owner, 2026-11-23; 1.3 finding 1).
  - On the PWA path, replace the cdnjs Tabler stylesheet and its 870 KB font
    with a subset that holds only the icons the learner pages use. Serve it
    from the app as a versioned, immutable asset, with a short
    `font-display` block, so no icon shows as "□".
  - A script builds the subset from the `ti-` names in the learner pages. A
    CI check fails when a page uses an icon the subset lacks.
  - The icons look the same: same glyphs, size and colour.
  - Telegram keeps today's stylesheet.

  Verify:
  - lab before/after on both engines: on a cold launch the icons are visible
    by course ready;
  - every `ti-` icon used on the learner pages renders from the subset;
  - the i18n and asset-version guards pass, and Telegram is unchanged
    (`test_miniapp_smoke.py`).

  Status (2026-11-30): done. Contract doc, "Icons on a first launch: the
  app's own icon subset".
  - The six PWA pages get `/course_v3_data/hsk-pwa-icons.css` in place of
    the cdnjs stylesheet. Its font holds the 179 icons the learner pages
    use, in 35 KB (was 870 KB), with `font-display: block`.
  - An icon outside the subset falls back to the full cdnjs font, which
    only icon code points can fetch.
  - `scripts/build_pwa_icon_subset.py` builds it and draws every kept
    character with both fonts in Chromium and WebKit: 0 pixel differences.
    Its `--check` runs in the performance contract workflow.
  - Lab, 390 px: on a cold launch the icons are visible at 3.25 s
    (Chromium, was 8.22 s) and 3.66 s (WebKit, was 8.75 s), before course
    ready on both. First paint, course ready and warm launches are within
    10%.
  - WebKit filmstrip with the map held 3 s: the first frame now comes about
    0.4 s later in most runs. The full font brings the earlier frame back;
    the subset alone does not cause it. This is recorded as a lead for the
    WebKit first-paint follow-up (decision 13).
  - Telegram smoke: the same 29 failures as main, the identical list.
- [x] 2.15 The worker's warm-up waits for the first launch (owner,
  2026-11-23; 1.3 finding 2).
  - The course posts `hsk-pwa-warm` only after the launch has finished:
    course ready, the icons visible, and the page idle. Today it posts 3 s
    after `load`.
  - The warm-up's list, its 12 h stamp and its cache stay as they are.

  Verify:
  - lab before/after: a cold launch with the warm-up allowed reaches course
    ready and visible icons within 10% of the 1.3 quiet-link baseline;
  - the warm-up still writes its stamp, and a returning learner's first
    Dictionary open stays within its 1.3 target;
  - the existing service worker tests pass.

  Status (2026-11-30): done. Contract doc, "The worker's warm-up waits for
  the first launch".
  - The course posts `hsk-pwa-warm` and registers the worker only after:
    3 s after `load` (as before), course ready, the icons drawn (at most
    10 s after ready), then idle. A launch that never gets ready warms 30 s
    after `load`. The list, the stamp, the cache and the worker are
    unchanged.
  - Lab, 390 px: course ready, icons and warm-up end are unchanged with the
    map at once, because after 2.14 a quick launch is already done by
    `load` + 3 s. The stamp is written in every run. A returning learner's
    first Dictionary open is 365 ms (Chromium) and 247 ms (WebKit), within
    its 1.3 target.
  - Three new browser tests on both engines; two of them fail on the old
    code.
- [x] 2.16 Rating repeat open shows the list it already has (owner,
  2026-11-23; 1.3 finding 4).
  - A repeat open of Rating shows the verified leaderboard already in memory
    at once, and refreshes it in place, as Profile does.
  - It reuses only the current verified session's in-memory state, never
    persisted data (contract, "Safe cached data"). An owner change drops it.
  - The placeholders show only on the first open, or after an error.

  Verify, on Chromium and WebKit:
  - lab before/after: a repeat open shows no placeholder frame, and the
    first open is unchanged;
  - the Rating geometry regressions pass at 320, 390 and 430 px;
  - an account switch never shows the previous account's list;
  - Telegram is unchanged (`test_miniapp_smoke.py`).

  Status (2026-11-23): done. Contract doc, "Rating repeat open: the list it
  has, refreshed in place".
  - `renderRating` reuses the leaderboard when `RATING_OWNER` is the
    current `PWA_COURSE_USER_ID`; a failed refresh keeps the list.
  - Lab: a repeat open is ready in 28–34 ms (was 180–197) with no
    placeholder frame; the first open is unchanged.

- [x] 2.17 Home Screen launch follow-up (owner report, 2026-12-10).
  - Existing launch beacons still show slow installed-iPhone starts. Trace
    the worker/navigation boundary using the fixed launch lab and current
    production timing; preserve the real shell and every session check.
  - Enable capability-checked navigation preload in the existing worker;
    consume the original navigation response without caching HTML, API data
    or credentials. Unsupported/failed preload falls back to one ordinary
    network read. Preserve Push, badge, click and versioned-static caching.
  - Verify real Chromium/WebKit worker navigation, one network request,
    authenticated redirects, failure/unsupported paths, existing Push tests,
    shell/loading/auth regressions and comparable launch readings.
  - PWA transport only; shared Mini App source/SDK, Android, Desktop and
    access/payment/progress decisions have no behavior change. Record lab
    limits separately from the owner's actual Home Screen acceptance (5.1).
  - Verified: actual Chromium/WebKit preload overlaps network/worker work,
    one original navigation request, cookie replacement/expired redirect,
    unsupported/rejected preload fallback, Push and cache isolation. The
    ordinary lab keeps a live worker and showed no material timing win;
    do not claim a physical worker-start improvement from it.

- [x] 2.18 Cache the course application code independently of its HTML.
  - The canonical course is 918964 bytes (259732 gzip); its main inline
    script alone is 708677 bytes (215956 gzip). Observed installed launches
    receive full 200 HTML responses even on repeat opens. The ordinary lab
    models warm HTML as 304, so add an explicit full-HTML repeat profile.
  - Derive an immutable versioned script directly from the unchanged shared
    source, at the same classic-script position. No generated source copy,
    new dependency, private cache, auth bypass or business logic change.
  - Preserve exact script bytes/order and shell geometry. Unknown versions
    must not cache mismatched code. Keep a recoverable localized load error.
  - Verify cold/full-HTML repeat launch, UZ/RU/TJ, error/retry, source/hash
    invalidation, private HTML/auth guards, monitoring and both web runtimes.
  - Verified: repeat full-HTML launch on the fixed 390px/slow-4G profile:
    Chromium 2357 → 899.5 ms; WebKit 2004 → 793 ms; 271.2 → 61 KB.
    The final low-priority script also improves WebKit cold first paint in
    an inline/extracted/extracted/inline comparison: 2066.5 → 1563.5 ms,
    course ready 3793 → 3573 ms. This is lab evidence, not physical iPhone
    acceptance; the 1500 ms cold-shell goal is still not established.
  - Source/hash/cache/auth tests, three-locale real browser repeat reads,
    failed/stalled load → existing error → explicit retry, dependency order
    and no new page exceptions pass. See the contract doc for method/limits.

## 3. Native Android (same initiative, after group 2)

- [x] 3.1 The dictionary list keeps its scroll when returning from a word
  (`DictionaryScreen.kt`). Verified by `DictionaryScrollRestoreTest` (Pixel_8,
  direct flavour; it fails on the old code) and by `testPlayDebugUnitTest`.
  Merged in PR #346.
- [x] 3.2 Startup baseline and first-drawn report.
  - Call `reportFullyDrawn()` once when the first useful Course frame (cached
    map or skeleton) is shown.
  - Measure cold and warm start for the play and direct release builds with
    `adb shell am start -W`: 10 runs, median `TotalTime` and fully-drawn
    time. Run on:
    - Pixel_8;
    - the mandatory low-end emulator profile (design decision 11: API 36
      image, 2 GB RAM, 2 cores);
    - the owner's real low-end phone, if the owner provides one.
  - In the same runs, record:
    - memory after Course is drawn (`dumpsys meminfo`, PSS);
    - network bytes and request count for one Course open, from the OkHttp
      event log on a debug build of each flavour.

    Two identical requests for the same resource in one open count as a
    duplicate repository request. That is a defect for 3.5.
  - The emulator also runs with a slow-network profile
    (`-netspeed`/`-netdelay`) matching the PWA lab.
  - Add a baseline profile only if the cold median exceeds warm by more than
    40% and a trace shows JIT or class loading dominating.

  Verify: a test asserts the report fires once; the before/after numbers are
  recorded in `ANDROID_CONTEXT.md` for Pixel_8 and the low-end profile. The
  owner's phone rows are filled in if one was provided; otherwise they are
  marked "not provided".

  Status (2026-12-06): done. `ReportDrawnWhen` reports once at the first
  Course frame (cached map or skeleton), verified by
  `CourseReportFullyDrawnTest`. Before (5442cfa0 plus the measurement hook)
  and after (62917566) were measured on Pixel_8 and on the low-end profile:
  10 cold and 10 hot starts per build and flavour in ABBA order, plus the
  slow 4G profile (150 ms, 1.6 Mbps) on direct. The numbers, method and
  limits are in `ANDROID_CONTEXT.md` §4.
  - Cold start differences between before and after are within noise on
    both profiles and on slow 4G. A cold start plus one Course open sends 8
    requests instead of 13 or 12 (direct) and 11 (play), and downloads
    8.9 KB instead of about 15 KB.
  - Warm start cannot be produced from the shell on the API 36 emulator, so
    hot start is recorded instead.
  - Requests and bytes were counted at the lab server; the app has no OkHttp
    event log.
  - The emulator's `network delay/speed` did not change TCP timing on this
    image, so slow 4G was applied by a host-side TCP proxy in front of the
    lab server.
  - Baseline profile: not added. Cold is about 2.4 times hot, but compiling
    the whole app ahead of time (`speed`, the most a profile can give)
    shortens the first frame by 16% (1294 → 1086 ms) and fully drawn by 21%,
    at +28 MB PSS. JIT and class loading do not dominate.
  - The launch splash is now one second (owner, 2026-12-06): fully drawn
    with animations on falls by 1.4 s on Pixel_8 and 1.5 s on the low-end
    profile. `HskLaunchTimelineTest`, `HskLaunchSplashTimingTest`.
  - The next startup cost is the serial auth chain (refresh, bootstrap,
    assistant status, then map and onboarding); recorded, not changed.
  - Owner's phone: not provided.
  Analytics Impact: none (no event or property changes).
  Monitoring Impact: none (no diagnostic code changes).
- [x] 3.3 Replace the two full-screen loaders with `HskSkeleton` compositions
  shaped like the ready screens: first-ever Course open (`CourseScreen.kt`,
  `map == null`) and Ready Phrases (`ReadyPhrasesScreen.kt`). Verify:
  instrumentation tests on the direct flavour show the header plus
  placeholders with no centred spinner, and the header and first row move by
  ≤8 dp when data lands. `testPlayDebugUnitTest` passes.

  Status (2026-11-30): done. `CourseMapSkeleton` and the Ready Phrases
  placeholders; `CourseFirstOpenSkeletonTest` and `ReadyPhrasesSkeletonTest`
  pass on Pixel_8 (direct flavour).
  Analytics Impact: none (no event or property changes).
  Monitoring Impact: none (no diagnostic code changes).
- [x] 3.4 Back and scroll audit:
  - Practice → Mistakes and Word drill;
  - Rating → user;
  - the Profile pages and settings;
  - lesson exit.

  Expect one back step with state retained. Add an instrumentation test for
  each defect found. Course re-centring on the current lesson is intended
  behaviour.

  Loading criteria in the same pass:
  - **Profile:** its compact inline loader must sit inside the final section
    bounds. The header and the first section move by ≤8 dp when data lands.
  - **Lesson, Voice, Assistant:** an action spinner stays inside its button
    or row. The screen stays usable while it runs, and a failed action
    leaves an error with retry in the same place, not a full-screen block.

  Verify: the new tests pass on the direct flavour.

  Status (2026-11-30): done. One defect: a drill, a learner's rating
  profile, a lesson or the dictionary replaced the tabs, and a run, a result
  or the Mistakes list replaced the Practice home, so list scroll and the
  open Test Centre group were lost and coming back took more than one step.
  `SaveableStateHolder`s keep them (`PracticeBackStateTest`,
  `RatingBackStateTest`). The Profile inline loader is a list row and the
  header and first section stay within 8 dp (`ProfileLoadingLayoutTest`).
  All pass on Pixel_8 (direct).
  Analytics Impact: none (no event or property changes).
  Monitoring Impact: none (no diagnostic code changes).
- [x] 3.5 Jank, ANR and duplicate requests.
  - Record frame stats (`adb shell dumpsys gfxinfo`) for Course and Dictionary
    scrolling on Pixel_8 and the low-end profile.
  - Read ANR and crash data:
    - from the owner's Play Console vitals export when provided;
    - otherwise from the app's own exit-reason diagnostics in production
      logs (`reportExitReasons()`, API 30+).
  - Fix only the top offenders and any duplicate request found in 3.2, each
    with a regression test.

  Verify: before/after frame stats are recorded in `ANDROID_CONTEXT.md`.

  Status (2026-12-07): done.
  - Duplicate requests: a cold start plus one Course open sent 13 (direct)
    or 11 (play) requests and now sends 8 (counted at the lab server).
    Course is no longer reloaded on top of its own load when the app returns
    to the foreground or the Course tab is shown:
    `CourseViewModel.refreshOnShow()` and `foregroundReturnObserver`, tested
    by `CourseRefreshQueueTest` and `ForegroundReturnsTest`.
  - Frame stats for Course and Dictionary scrolling, before and after, are
    in `ANDROID_CONTEXT.md` §4. Before and after are the same: group 3 did
    not change scrolling code. Course on Pixel_8: 52.6% → 51.7% janky
    frames, p90 101 → 99 ms; low-end: 41.6% → 43.1%, p90 89 ms both. The
    absolute values are emulator values on a loaded host.
  - ANR and crash read (2026-12-07, with the owner's permission, a
    read-only transaction, counts only). No Play vitals were provided.
    Production `diagnostic_incidents` has no Android `crash_uncaught`,
    `crash_native` or `anr` incident; the only Android incident is one
    `voice_practice` / `live_session_failed` on 1.7.35. Intake mode is
    `all`. So no top offender was found and no code changed for it.
  - Coverage is small, so this is not evidence of "no crashes". The
    reporter reached `main` on 2026-11-13, after the last published direct
    APK, 1.7.29 (60) of 2026-11-05. Of 24 Android devices seen in the last
    7 days, 18 run 1.7.29 and 1 runs 1.7.21 (no reporter); only 5 run
    1.7.32 or 1.7.35 (QA branches, with the reporter), for 4–5 days. Repeat
    the read (query in `ANDROID_CONTEXT.md` §4) once a release with the
    reporter reaches most users, or when Play vitals are provided.
  Analytics Impact: none (no event or property changes).
  Monitoring Impact: none (no diagnostic code changes).
- [x] 3.6 Reliability flows (design decision 11).
  - Record the mapping from each §4 flow to its existing test.
  - Add three tests:
    - **Real process death:** on Course and in a lesson, do Home, then
      `am kill`, then relaunch (UiAutomator). The app restores the screen and
      the lesson position, or returns to Course with progress intact. It
      never shows a blank screen or crashes.
    - **Account switch without a restart:** signing out and signing in as
      another account never shows the first account's cached course,
      profile or rating.
    - **Automatic reconnect:** with the network off, then on, the offline
      state clears without a tap.
  - Rotation is recorded as not applicable (`configChanges`; design
    decision 11).
  - Fix only what those tests find.

  Verify: the tests pass on the direct flavour, `testPlayDebugUnitTest`
  passes, and the mapping is recorded in `ANDROID_CONTEXT.md`.

  Status (2026-11-30): done. `ProcessDeathTest`, `AccountSwitchTest` and
  `AutomaticReconnectTest` live in `android/lab/` (UiAutomator, its own app,
  so the HSK AI process can be killed under it; included only with
  `-PPOMP_LAB_TESTS=1`). They pass twice in a row on Pixel_8 against the
  direct QA release and the local lab backend. The account-switch run found
  one defect: after the default network changed, the first request rode a
  pooled socket of the old network and failed as "no internet", because the
  client never retries (so a POST cannot be sent twice). `NetworkHandover.kt`
  now closes idle connections when the default network changes
  (`NetworkHandoverTest`). Rotation is not applicable (`configChanges`). The
  mapping is in `ANDROID_CONTEXT.md` §4.
  Analytics Impact: none (no event or property changes).
  Monitoring Impact: none (no diagnostic code changes).
- [x] 3.7 Android: the same rules as 2.11 and 2.12 (design decisions 15
  and 16).
  - `LessonAdaptiveReview` and the Mistakes review screens grade with the
    key and record in the background, using the existing in-memory outbox.
  - The native Pro, trial and limit screens (`SectionLimitOverlay.kt`,
    `LiOnboardingChoices`) show their structure at once, with no loading
    text, and no blank screen while data loads.

  Verify: unit tests for the grading parity and the background recording,
  an instrumentation test with a held answer request (feedback without
  waiting), and the 1.3-style before/after on Pixel_8 and the low-end
  profile.

  Status (2026-12-06): done. Local grading in both review screens
  with background recording, the Pro, trial and limit structure, and the
  parity and held-answer tests were done earlier. The 1.3-style before and
  after, median time from the Tekshirish tap to the verdict in Mistakes
  review (12 questions):
  - Pixel_8: 225 → 170 ms; with the answer request held 3 s, 3245 → 168 ms.
  - Low-end profile: 228 → 142 ms; held, 3237 → 158 ms.
  The limit sheet draws its title without waiting for the held subscription
  requests and shows no loading text (Pixel_8; it needs a free account
  whose allowance is spent). Lab tests: `ReviewFeedbackTimingTest`
  and `LimitSheetTimingTest` (`android/lab/`, run with `-e timing 1`).
  Analytics Impact: none (no event or property changes).
  Monitoring Impact: none (no diagnostic code changes).

## 4. Backend (after group 3)

- [x] 4.1 `POST /api/v3/lesson/complete`.
  - In a real-Postgres test, record the statement count and the time of each
    step: rank before, award, rank after, analytics, mistakes.
  - If the leaderboard dominates, replace both calls with one bounded query
    that returns the user's rank and the neighbour rows. A snapshot test
    asserts identical rank, rank-up flag and neighbour rows for leagues of 1,
    5 and 500 users with ties.
  - Check the new query's `EXPLAIN ANALYZE` on real Postgres before adding
    any index. Add an index only if the plan shows a sequential scan that
    matters at 500 users.
  - Progress, XP and streak stay in one transaction.

  Verify:
  - the query-count test before and after;
  - these pass:
    - `tests.test_course_map_template_cache` and
      `tests.test_course_today_service`;
    - `tests.test_miniapp_lesson_rank_up` and
      `tests.test_miniapp_course_context`;
    - `tests.test_pwa_learning_parity` and
      `tests.test_android_foundation_api`;
    - `tests.test_analytics_platform_chain`;
    - Android `CourseRepositoryTest`.

    `test_miniapp_lesson_rank_up` has a known failure on main
    (2026-11-22), so compare it with main and do not count it as a new
    failure.
  - production p50/p95 after deploy.

  Status (2026-11-30): the code and tests are done; the production reading
  after deploy is pending. Both rank reads now use one bounded
  `rank_window` query. At 5000 learners the completion went from 99.9 ms to
  56.3 ms on local PostgreSQL, and from 49 to 43 statements. EXPLAIN showed
  no index is needed. The parity and query-count test is
  `tests/test_lesson_complete_rank_window.py`, in CI on SQLite and real
  PostgreSQL. The named tests pass, apart from the known main failure. The
  Android `CourseRepositoryTest` is left to the Android owner; the JSON is
  unchanged. Contract doc, "Lesson completion: the rank window, not the
  whole league (task 4.1)".

  Status (2026-12-06): the production reading is recorded. After the
  2026-12-01 deploy the daily p50 is 179–260 ms and p95 273–873 ms, the same
  as before within noise; the production league is small. Only the Android
  `CourseRepositoryTest` is left, for the Android owner.

  Status (2026-12-07): done. The Android `CourseRepositoryTest` passes on
  main `cf738a34`, which holds the 4.1 code (#367): 40 tests, 0 failures
  (`testPlayDebugUnitTest`). It also passed in the full Android unit run and
  the Android CI of #399. The completion JSON is unchanged, so the Android
  client needed no change.
- [x] 4.2 `POST /api/v3/lesson/start` p90 ≈400 ms against p50 ≈62 ms. Find the
  slow mode (content load, cache miss or lock) from `railway logs --http` and a
  cold/warm timing test. Fix only if the cause is in the app. Verify:
  production p90 after deploy, or a recorded external cause.

  Status (2026-11-30): the cause is found and fixed; the production reading
  after deploy is pending. All 28 denied starts in 7 days took 383–431 ms,
  against a p50 of 59 ms for allowed starts. The cause is a lock: the
  `limit_hit` write on a second connection waited for the start's own user
  row lock, so each denial spent the whole 350 ms budget. The start now
  records it in its own transaction. A denied start takes 3 ms instead of
  357 ms on local PostgreSQL, and two denials at once record one row. The test
  is `tests/test_limit_hit_deferred_analytics.py`, in the CI PostgreSQL step.
  Contract doc, "Lesson start: a denied start no longer waits 350 ms
  (task 4.2)".

  Status (2026-12-06): verified in production. Denied starts went from a
  daily p50 of 398–399 ms to 57–119 ms. The route p90 went from 247–409 ms
  to 77–151 ms, except 692 ms on 12-05. That day's p90 is one of four rare
  slow allowed starts (692–865 ms in three days). The same tail was there
  before the fix, and it is not the lock. Its cause is not identified.
- [x] 4.3 `GET /api/v3/pwa/profile` p99 spike of 3.4 s. Find the slow call in
  the HTTP logs. Fix it, or record that the cause is external. Verify: the
  existing profile tests pass, and production p99 after deploy.

  Status (2026-12-01): the cause is recorded; there is no code change. The
  fix is the owner's decision. The 3.3 s spike happened once, at
  2026-11-24 08:43 UTC. It was a server-wide database wait: five requests
  from two learners finished in the same 0.4 s, and Smart jobs timed out.
  The other slow opens (285–845 ms) were on the server. The same learner
  took 45–105 ms just before or after. The likely cause is a cold read of
  the learner's whole answer history for the accuracy rings, one table page
  per answer: locally 579 page reads, 78 ms cold, 1.5 ms warm. The UI
  already keeps the profile header real while the rings load. A real fix
  needs stored answer totals, which is a new stored aggregate. The profile
  tests pass, 194 of 195; the one failure is a live-voice timing test that
  passes alone. Contract doc, "Profile: the 3.3 s spike and slow first opens
  (task 4.3)".

  Status (2026-12-06): no spike since. The daily p50 is 67–141 ms and the
  highest p95 365 ms, at 2–7 opens a day. The box stays open for the
  owner's decision on stored totals.

  Status (2026-12-07): closed by the owner's decision. The cause stays as
  recorded and there is no code change: no stored answer totals. Look at it
  again if the daily p95 of `GET /api/v3/pwa/profile` goes over 1 s.
- [x] 4.4 Network gap and payload sizes.
  - With 7 days of 1.4 beacons, compare client TTFB p75 to server p95 per
    platform.
  - Record the gzip size of the launch-path API responses: session, course
    map and profile.
  - A response over 20% of the cold launch bytes becomes a follow-up with
    evidence.
  - If the p50 gap between client TTFB and server time exceeds 500 ms,
    write the evidence for an edge or CDN decision for the owner.
  - There is no infrastructure change in this change.

  Verify: the numbers are recorded in the contract doc.

  Status (2026-12-01): recorded, with no code or infrastructure change.
  Across 83 launches the client `ttfb` p50 is 1248 ms. The server p50 for
  the course HTML is about 60 ms, so the p50 gap is 1.19 s. About 1.1 s of
  it is the Home Screen worker takeover (1.4, decision 13); an edge would
  not fix that part. The other 0.4–0.5 s is the network: the service runs in
  Railway's `sfo` region, and every request enters at `us-west2`. The
  evidence for an edge, CDN or region decision is written for the owner.
  gzip sizes: session 0.1 KB, course map 4.9–12.4 KB, profile 0.8 KB. No
  answer is near 20% of the 720 KB cold launch, so there is no follow-up.
  Contract doc, "Network gap and launch payload sizes (task 4.4)".
- [x] 4.5 External calls and AI responsiveness (design decision 10).
  - From `railway logs --http`, record p50/p95 for the learner AI endpoints
    named in design decision 10 (voice message, pronounce, Android
    assistant messages, live-socket connect), and the fallback-path share.
  - Check that no learner path holds a row lock or an open transaction
    while it waits on AI or TTS. Fix any violation with a test.
  - Give the OpenAI fallback client an explicit timeout and retry count, set
    from the primary client's settings, with a unit test on the configured
    values.
  - Confirm that the other external calls on learner paths keep their
    explicit bounds: TTS, push, identity and currency (design.md list).
  - Record the time to first useful response. If it is the user's main wait
    and the provider supports it, write the streaming evidence for the
    owner; nothing is built speculatively.

  Verify:
  - the unit test;
  - the existing AI service tests pass;
  - the numbers are recorded in the contract doc.

  Status (2026-12-01): partly done; the box stays open.
  - Done: the lock fix and the fallback bounds. Voice upload turns,
    pronunciation scoring and Live turn evaluation held an open transaction
    through every AI call. An upload turn also held the AI budget row and a
    key lock on the user row through the reply call. They now commit before
    the AI call and write both usage rows after both calls.
    `tests/test_voice_practice_ai_transaction.py` checks this on SQLite and
    PostgreSQL and fails on the old code. The OpenAI fallback now uses the
    primary's 30 s timeout and 2 retries instead of the SDK's 600 s. The test
    for this is in `tests/test_ai_provider.py`. The 23 voice and AI test
    modules pass (422 tests).
  - Not done: the production p50/p95 and fallback share, the check of the
    other external bounds, and the time to first useful response. Nothing
    is recorded in the contract doc yet.

  Status (2026-12-06): done, recorded in the contract doc, "External calls
  and AI responsiveness (task 4.5)".
  - Pronunciation is the only learner AI wait with traffic. Its p50 was
    1.3–2.1 s until 12-02. From 12-03 to 12-05 it was 1.6–5.7 s, and p95
    up to 14.4 s on Android. Gemini `503` "high demand" errors clustered in
    the same days, which points to the provider. The speech-to-text time is
    not logged, so this is not proven.
  - Voice message turns had one call in 7 days. The Android assistant POST
    takes 39–54 ms because the answer runs in the background; the answer
    time is not logged. Live connect time is not in the HTTP metrics.
  - Fallback share: 8 of about 490 calls, under 2%. One was the Gemini
    free-tier limit of 15 requests a minute; the fallback answered.
  - Every other external call on a learner path is bounded: TTS 9 s, 35 s
    and 5 s; push 6 s and 8 s; currency 5 s; Google and Apple sign-in 8 s;
    Lava 10 s.
  - For pronunciation the score is the first useful response, so streaming
    would show nothing earlier. Nothing is built.
- [x] 4.6 Inbox feed after Smart reminders (#349). Each Smart row now
  resolves its template with its own `notification_templates` query, up to
  20 per page.
  - Record the feed route's production p50/p95 and SQL statement count for
    a page with 20 Smart rows, before and after.
  - Only if the page is more than 10% slower than one with no Smart rows,
    resolve the template once per request. The per-language text library
    (D33) stays as it is.

  Verify: a real-Postgres test counts statements for a 20-row Smart page
  and shows the same texts in UZ, RU and TJ.

  Status (2026-12-06): the code and test are done; the production reading
  after deploy is pending. The cost appears only when a row's stored
  language differs from the reader's, after a language switch. Every route
  asks for the default 8-row page; 20 is the cap. Read in another language,
  the 8-row page issued 9 statements and the 20-row page 21. On local
  PostgreSQL it took 15.6–19.2 ms against 3.0–3.6 ms for a page with no
  Smart rows, far over 10%. The feed now reads each template once per page:
  2 statements and 3.1 ms at either size, with the same texts in UZ, RU and
  TJ for library, custom and disabled templates. The D33 library is unchanged.
  `tests/test_inbox_smart_feed.py` runs on SQLite and real PostgreSQL and
  fails on the old code. Production before the change:
  `/api/v3/pwa/notifications` p50 21–39 ms at 1–3 calls a day;
  `/api/v3/android/notifications` p50 43 ms. Contract doc, "Inbox feed: one
  template read per page (task 4.6)".

  Status (2026-12-07): still pending. #398 went live on 2026-12-06 at
  07:29 UTC. By 16:43 UTC neither feed route had a call after the deploy
  (Railway HTTP metrics: the last `/api/v3/pwa/notifications` call was on
  2026-12-04, the last `/api/v3/android/notifications` call on 2026-12-03).
  Read the routes again after about a week of traffic.

  Status (2026-12-10): post-deploy reading complete. Railway service-scoped
  HTTP logs from 2026-12-06 07:29 UTC through 2026-12-10 show 2 PWA calls
  (20, 28 ms; p50 24 ms, nearest-rank p95 28 ms) and 6 Android calls
  (24–40 ms; p50 31.5 ms, p95 40 ms), all 200. This is a small sample and
  carries no page-language/Smart-row dimension: it establishes no observed
  route regression, not a population-wide latency improvement. The isolated
  local PostgreSQL/SQLite regression passes again (8 tests, 48 subtests),
  including 8/20 rows, UZ/RU/TJ, custom/disabled templates and query counts.

### Server cost follow-up requested on 2026-12-13

Audit baseline: `da408a7f5`. These tasks extend the resource and cost requirement
in [§5.8](../../../docs/PERFORMANCE_BACKEND_PWA_GOALS_REQUIREMENTS.md).
The original 4.1–4.6 checks and the open device gate (5.1) keep their scope.
Compare equal workloads before and after each change. Record rows returned,
CPU time, bytes or provider attempts per useful outcome, plus errors and p95.
Keep a change only if outcomes are preserved. Revert the affected package if
delivery, access, account isolation, progress or billing changes. No production
configuration, paid service or schema change is implied by this audit.

- [x] 4.7 Remove avoidable scheduler reads first.
  `app/main.py:540` runs the scheduler after each 60 s sleep. In an isolated
  PostgreSQL 15 fixture at Thursday 12:35 UTC, 1,000 active learners with
  progress returned 1,000 joined rows for a Monday-only report. Another
  1,000 trial users already reset today returned 1,000 rows for zero resets.
  - In `course_reminder_service.py:166`, reject impossible minutes before
    querying. Integer-hour offsets preserve the minute, so minutes 03–59
    cannot qualify for Monday 09:00–09:02. Keep the per-user local day,
    week boundary, block and duplicate checks. Separately measure narrowing
    the daily reminder read at line 95 to candidates due in its existing window.
  - In `daily_reset_service.py:19`, select only null or pre-midnight UTC
    reset times. Preserve unused accounts' reset state and delivery rules.
  - Verify zero weekly selects outside the window and zero up-to-date trial
    rows returned on PostgreSQL. Compare recipients and writes at both
    boundaries, UTC offsets including zero, week rollover, null dates,
    restart and repeated ticks. Keep Smart routing, holdouts and ranking.
    Reuse NXT-017 pool evidence without assuming these reads caused a timeout.

- [x] 4.8 Avoid computing profile history when its result is unused.
  During 2026-12-08 through 12 UTC, Railway recorded 500 successful profile
  GETs (428 Android, 40 PWA, 32 Telegram). Each calls
  `study_miniapp_service.py:141`. Two ordered reads in
  `course_answer_accuracy_service.py:156` materialize the full matching
  answer and quiz history. Current learner web views have no consumer and
  Android declares the DTO. Verify older consumers before selecting a lighter
  path for clients that can explicitly omit the calculation. Keep the legacy
  response, grading and account ownership. No stored totals (decision 4.3).
  The Android subscription overview only reads the profile expiry
  (`android_features.py:682,1325`). Defer changes there unless traffic warrants.
  Verify unchanged visible profile and access, no history reads on the light
  path, and legacy accuracy parity on empty, mixed and large histories.

- [x] 4.9 Remove duplicate dictionary bytes and measure optional assets.
  WebKit warmed the same `/hsk-words.js` twice, 50,509 bytes each, with
  version keys 20260720 and 20260905. Align the public asset version in
  Dictionary, Recognition and Pronunciation. Test one fetch per version,
  update invalidation, offline return, locale and account changes.
  The same five UTC days yielded 39,013,450 response bytes for 35
  `/hsk-extra.js` reads. Compare on-demand loading with existing warm-up
  in `iphone-pwa-sw.js:116`. Check first detail latency, handwriting,
  examples and offline availability. Keep useful downloads. Assess smaller
  promo images separately against actual displays and conversions.

- [x] 4.10 Bound wasted speech work across client and server.
  On 2026-12-12 UTC the three pronunciation endpoints returned 44 HTTP 499
  and 24 HTTP 504 among 129 requests. Android read timeout is 30 s and
  `voice_practice_service.py:1535` allows 35 s for transcription.
  Measure disconnects, per-attempt latency, fallback, cancellation and
  provider usage through the first usable verdict. A 499 alone does not
  establish a paid or wasted provider call. Fit the full request, including
  fallback and transport, inside the client deadline. With slow and stalled
  providers, verify a bounded answer or retryable failure, single quota
  accounting, no duplicate verdict and no transaction held during inference.
  Compare successful verdicts and attempts per verdict across all three
  clients. Keep audio, transcripts and personal identifiers out of metrics.

Implementation evidence (2026-12-14, local acceptance):
- 4.7: equal PostgreSQL fixtures at an ineligible minute return zero of 1,000
  trial/lesson-reminder rows and issue zero weekly selects. UTC -5/0/+5/+12,
  Monday/year rollover, null/old/current/future reset dates and repeat ticks
  preserve recipients and writes.
- 4.8: 5,000 history rows become 5,016 returned rows / 24.15 ms before and
  16 rows / 5.63 ms after (local median). Compact responses skip two SELECTs.
  Other data/subscription remain equal; legacy callers retain full accuracy.
- 4.9: all word consumers share a version, saving a duplicate 50,509-byte
  compressed read. On-demand extra data delayed detail from 2.97 to 6.89 s
  without speeding the list, so retain background loading. An open word now
  refreshes when late examples arrive. Unmeasured promo media remain.
- 4.10: stalled primary/working synthetic backup previously failed at 35.04 s,
  now returns a verdict at 14.63 s. Both stalled stop at 24.01 instead of
  35.03 s. No DB transaction during inference. Success has one usage row,
  timeout none. 500 phrases / four concurrent requests each leave zero
  locks instead of 500 while preserving 500 syntheses.
- The Telegram-photo endpoint, lookup, disk cache and permanent per-ID locks
  are removed. Legacy Desktop keeps an empty avatar_url. Local initials and
  presets remain. No stored production files or DB data were deleted.
- Local Python startup RSS is 243 to 230 MiB. SDKs loaded during actual use
  can reduce this difference; do not forecast bill savings from startup RSS.

Checkboxes record implemented, locally tested changes. Actual deployed
cost/latency, real-provider disconnect billing and physical-device evidence
remain open under 5.1.

Analytics Impact: no event/funnel writer changes.
Monitoring Impact: provider/outcome/elapsed-only pronunciation timing logs.
Exact changed-source reviews live in the analytics coverage registry.

### 2026-12-14 regression reconciliation and remaining acceptance

Old smoke tests expected the removed full-height profile card/desktop chips
and former public-download API. Current tests use the profile carousel,
test_miniapp_app_routing.py and test_desktop_download_page.py. Obsolete tests
were removed, not counted as passing. The replacement map and preserved
transport/ownership expectations are in knowledge/bugs/learner-resource-cost.md.
A real deep-link defect was repaired: async profile replacement lost focus.
Restore it only when the previous card was detached, the profile is open and
the body has unclaimed focus.

iOS 26.4 iPhone 17 simulator WKWebView, 402 px, 150 ms / 1.6 Mbps, three
cold runs each against 23ded9554: median FCP 1681 to 800 ms, course ready
3770 to 3552 ms, 63 lesson nodes and zero JS errors in all six runs.
One new FCP is 1717 ms. Icons regress 3163 to 4117 ms. Prioritizing icons
regressed course readiness, so reject that experiment.
A separate 390 px lab has WebKit 1647.5 to 716 ms FCP, but Chromium readiness
4027.5 to 4197 ms and warm 999.5 to 1108 ms. Do not claim every device meets
1500 ms or every metric improved.

Keep NXT-001 at VERIFY for physical Home Screen/Android QA, live lesson-start
p95, comparable deployed RAM/cost and real-provider disconnect outcomes.
Local report/raw data live under output/performance-audit-20261213/.


## 5. Owner acceptance

- [ ] 5.1 Owner device QA on a real iPhone Home Screen PWA and a real Android
  phone. An edge swipe from word, list, Practice and Settings goes back one
  step with no white flash. Dragging back from a root tab shows the
  destination underneath and lands without a jump. A fast lesson or practice
  start opens with no panda, and a slow one shows the panda. The Test and
  Mistakes centres open with skeletons. During a lesson, a test or a Mistakes
  review, a swipe does not drag and asks for confirmation first. Inbox shows
  rows, then the feed, or an
  error with a working retry. Dictionary and Phrases never show a loading
  text, only their skeleton. A launch on a slow network shows the skeleton
  until the course is ready. Pull-to-refresh arms at a clear point, the ring
  spins and the regions show skeletons until the new content lands. On a
  slow network, personal review and Mistakes review answers show right or
  wrong at once, and the Pro, trial and limit windows open at once. The
  Android dictionary returns to the same row.
  Record the result in the contract doc.
  - Owner report (2026-12-10): installed iPhone launch is still slow on the
    preceding release. Tasks 2.17/2.18 repair the measured delivery costs;
    record actual post-deploy Home Screen results before closing this gate.
    The physical Android check and the WebKit cold-shell goal remain open.
- [x] 5.2 Record the owner's decisions in design.md before 2.5 starts:
  - root-tab drag (a);
  - panda only at a session start, with skeletons for the hubs;
  - the panda only when preparation takes over about 300 ms;
  - in an active session, a swipe does not drag and asks for confirmation;
  - the Test exam and the Mistakes review also get a confirmation (a);
  - no loading text on Dictionary and Phrases, a skeleton instead;
  - a fast launch, with the skeleton when it is slow;
  - pull-to-refresh with a spinning ring, region skeletons and one exact
    threshold;
  - answers in a learning session graded on the device and recorded later,
    including the Mistakes review (a);
  - fast, smooth Pro, trial and limit windows.

  Verify: the decisions are recorded in design.md.

## 6. Permanent workflow

- [x] 6.1 The existing guard now covers Android and navigation:
  - `check_backend_pwa_performance_contract.py` requires an Android `*Test.kt`
    co-change and the swipe-back regression;
  - the workflow runs that regression on Chromium and WebKit;
  - `AGENTS.md` and the contract doc carry the rules.

  Verified by `tests.test_backend_pwa_performance_contract` and the checker
  with `--enforce-change-tests`. Merged in PR #346.

## Workflow follow-up

- Archive this change once groups 1–5 are complete and owner QA (5.1) is
  recorded.
