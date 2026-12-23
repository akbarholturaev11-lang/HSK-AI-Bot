# Android course and checkout lifecycle regressions

Audit: 2026-10-08, based on `codex/local-ai` after the HSK 3.0 checkout repair.

## Causes and fixes

| Trigger | Failure | Required behavior and regression |
| --- | --- | --- |
| Pro checkout → HSK 3.0 checkout in one login | The session owner reused a ViewModel with the old immutable origin | Key by API origin; use the pending payment's actual plan. `SubscriptionCheckoutHostTest`, `SubscriptionCheckoutPaymentReviewTest`. |
| Close/reopen checkout while reads or receipt submission are pending | Old response overwrites the new offer or closes a different screen | Check checkout/receipt generations; collect navigation only in the displayed host. Still watch a successfully committed payment. `SubscriptionCheckoutLifecycleTest`, delayed receipt cases in `SubscriptionCheckoutHostTest`. |
| Image picker returns after changing product or payment step | An old receipt attaches to a different quote | Capture both model and receipt selection generation when launching the picker; invalidate preparation on changes. `pickerResultFromPreviousPaymentStepCannotAttachToNewQuote`. |
| Switch course while practice/exam/review has state or pending requests | Old questions, results and retries survive | Register the canonical fresh map level; reset old course state and reject requests before send and after response. `PracticeCourseChangeTest`. |
| A slower Profile read/save arrives after a course or access refresh | Old level/access overwrites the new profile | Preserve mutation flags/revision; reject superseded reads and reload after stale successful mutations. A failed old mutation must not cancel a newer refresh. `ProfileViewModelTest`. |
| Verified payment decision arrives during an existing access request | Approval is invisible until another navigation/notification click | Emit all authenticated decisions independently of notification permission. Coalesce Course refreshes and supersede Voice status reads. `PaymentDecisionMonitorTest`, `CourseRefreshQueueTest`, `VoiceCourseChangeTest`. |
| Leave Voice during start, send or delayed microphone initialization | Late responses revive the session or microphone | Invalidate session ownership, close abandoned sessions, stop on Back/disposal/tab exit, synchronize live engine start/stop. `VoiceCourseChangeTest`, `VoiceScreenBackTest`. |
| Start a skip test for a genuinely locked lesson | The normal playable-lesson endpoint correctly rejects it | Fetch only quiz material through `/api/v3/android/course/skip-test/{order}`. Validate owned active level/order/material refs; never populate the playable lesson cache or consume a lesson start. `SkipTestRepositoryContractTest`, `SkipTestViewModelTest`, Android course/Foundation API tests. |
| A skip unlock request arrives after the active course changes | An old test can advance the newly selected course | New APKs send `expected_level`; check it under the existing server user lock before any progress mutation. Treat it as a precondition, never a course override. Keep the preview → switch → old unlock API regression. |
| A lesson completion request arrives after the active course changes | The old result can award progress/XP to the newly selected course | Send the immutable lesson level and check the optional `expected_level` precondition under the same fresh user lock before progress, allowance, mistakes or XP writes. Keep delayed-dispatch client and preview → switch → old completion server regressions. |
| Open a lesson while the course map refreshes | Android/Desktop lesson start locked progress before the account, while the map locked the account first; PostgreSQL detected a deadlock and returned `503` | Lock and refresh the canonical account before deriving the lesson level or locking progress, matching map/completion. Keep the PostgreSQL parallel map/lesson regression in `tests/test_native_course_lesson_locking.py`; an APK update cannot repair this server lock inversion. |

| Process stops after replacement credentials persist but before widget relink | The previous account cache can survive beside the new credentials | Clear only the old widget projection before persisting replacement credentials, retain the existing post-token link callback, and hold the auth-generation lock through widget acceptance. `AuthRepositoryTest` injects an interrupted credential write; `WidgetPersonalContextTest` covers late success/401, epoch/revision/time replays and foreground invalidation. |
| Restore Pro after a cancelled Lava term expires | The old contract hides every buy action in Direct checkout | Preserve the cancellation status while paid access is active. Expose the current plan catalog once that access ends. The Android Lava API regression verifies expiry, restore attribution and a new invoice. |
| Reopen a personalized lesson after its picture deck or optional-card plan changes | A rendered numeric index points at different material, skipping an unshown pronunciation/teaching card | Persist the existing `material_ref` beside the original-deck index atomically. Resolve legacy indices through the original served order; an omitted optional card falls forward to retained material. `LessonPictureReviewTest` covers removed plans, old APK positions, omitted cards and the same synthetic deck; `PictureReviewDeckTest` verifies real DataStore write/clear compatibility. |
| Replace or clear an account while an old lesson save/completion is pending | Global per-level resume keys could carry the old learner's position to the next account | Clear resume positions at both auth lifecycle boundaries and bind each lesson's existing store to that local generation. Check the generation inside DataStore edits, including completion clears. The native DataStore regression proves a late old write/clear cannot affect the new login. |
| Checkout instrumentation starts the real application | The app can fall through to auth or network setup beyond the fixture; a script-line export is lost because the emulator runner starts each line in a fresh shell | Set the invalid HTTPS QA origin in the runner step's `env`, inherited by every Gradle command, with the separate QA app identity. The native DataStore test fails closed unless the package is `.qa`. Stub both checkout transports and assert current fake request ownership. Keep the unchanged Direct/Play signature guard. |
| Press Back while a native settings sheet owns focus on headless API 35 | A global accessibility Back can miss the fixture; default Espresso can select the obscured Activity, and `isDialog()` alone can select an obscured parent dialog | Use the existing Espresso Back action with `focusedDialogRoot()` for lesson/checkout modals, or the fixture Activity's exact decor view for onboarding. The shared matcher requires both dialog identity and current window focus, so nested support cannot choose the still-visible checkout. Keep the original five-second waits, dismissal, visible lesson, zero-exit and subsequent confirmation assertions. This injects Android input; it does not call a Compose callback or dispatcher directly. |

The earlier accessibility-idle/global-action workaround did not eliminate
headless Google API 35 input failures: PR #404 run `48272488701` accepted all
five Back actions but timed out waiting for their effects. Explicit Espresso
window matching retains the actual input and all ownership assertions. On a
fresh Google API 35 ARM emulator the five failing Direct cases pass together;
Direct/Play JVM totals remain 877/796, zero failures. The original CI x86 image
must still pass on the pushed candidate before claiming CI repair. A first-boot
emulator startup ANR before any test is not a Back result: inspect exit-info,
wait for initial system setup to settle, and rerun the unchanged assertions.
Do not remove the Back case or extend its original timeout to mask a failure.

Run `48586714353` exposed the nested variant: plain `isDialog()` chose the
visible checkout under support (`has-window-focus=false`). The shared focused
dialog matcher now passes all 39 Direct checkout/lesson/rating cases and 18
Play lesson/rating cases on API 35 ARM. That CI run also lost its emulator
mid-rating with an empty failure and incomplete instrumentation; keep device
loss separate from an assertion failure and require fresh x86 CI evidence.

## Rules for future changes

- When moving a shared content heading into a modal header, check every inline
  caller too. The checkout METHOD stage still needs its own localized title;
  `PaymentMethodsContent` also renders inside `HskCenteredModal`. Keep the
  full-stage UZ/RU/TJ and 200% font emulator checks, and assert the shared modal's
  scroll body and pinned footer rather than its former call-site implementation.
  A Close text action migrated to an accessible X must retain real click and
  dismissal assertions using its content description.
- Trap both Tab directions explicitly in the two-action PWA cancellation dialog.
  iOS WebKit can skip buttons during default Tab navigation even though they
  accept programmatic focus. The existing UZ/RU/TJ Chromium/WebKit regression
  verifies focus cycling, Escape, focus restoration, CSRF and exactly one
  confirmed cancellation request; retain it when updating reviewed source hashes.
- A session-owned ViewModel must not keep an immutable screen parameter under an unrelated key.
- A server-confirmed course change closes temporary destinations and invalidates course-dependent work. Cached or failed map reads cannot confirm a switch.
- After a successful track POST, retry its map GET; repeating the level POST can reset progress.
- Do not silently discard access refresh requests while another request is running. Coalesce or supersede them, without an automatic infinite retry.
- A payment notification is a hint. Verify current login, device epoch, payment ID and decision before refreshing access or showing rejection UI. Preserve deduplication.
- Closing a UI cannot undo a payment or progress mutation already committed by the server. Suppress stale UI actions and reread authoritative state.
- Keep Foundation, HSK 3.0 entitlement, daily allowance and normal lesson-order checks. Skip-preview is quiz material, not permission to open or complete a lesson.
- Bind a course mutation to the course where its attempt began. UI generation checks alone cannot protect a server request already sent before navigation.

## CI emulator disappearance during refresh

- **Sabab:** PR #404 runs `48586714353` and `48655523250` lost the emulator
  during the real leaderboard pull-to-refresh case. The latter completed all
  170 Direct cases, then lost the device during the 125-case Play suite. The
  failed case has no app assertion message, and the runner could no longer
  reach emulator port 5554. A passing run (`48592274301`) used the same
  Ubuntu 26.04 image and emulator 37.3.10 build 16970787, so neither version
  drift nor a specific host exit cause is established by the old logs.
- **Fix:** retain GLES rendering with `-feature -Vulkan`, following the
  [Android emulator troubleshooting guidance](https://developer.android.com/studio/run/emulator-troubleshooting#vulkan),
  and capture best-effort host memory, emulator process, filtered kernel and
  bounded ADB diagnostics on failure. Preserve the original test/capture exit
  status and all Direct/Play test classes; no automatic retry.
- **Risk:** guest Vulkan rendering is excluded from this headless regression
  job. This is a CI mitigation, not a physical-device or rendering acceptance
  claim. Local API 35 ARM uses emulator 37.1.11, unlike CI's x86 build.
- **Prevention:** report-capture regressions verify diagnostics on failure
  without masking it (4 passed). With the GLES option, actual rating/refresh
  input tests passed 8/8 in Direct and 8/8 in Play locally. Keep full-suite CI
  and its diagnostics authoritative for the pushed candidate.

## Automatic prevention and release order

Run `48668611459` confirmed that disabling guest Vulkan alone was insufficient:
Direct 170 passed, then the emulator disappeared in Play's leaderboard profile
case (76/125 received). Host diagnostics found no emulator process, roughly
9.9 GB available RAM and no matching kernel OOM/segfault record. This proves
host-device loss, not an app assertion or a specific graphics crash cause.
The legacy `swiftshader_indirect` backend is deprecated in current
[Android graphics guidance](https://developer.android.com/studio/run/emulator-acceleration).
The shared regression action now uses supported `-gpu software` and a distinct
fresh AVD/process for each distribution. Every original class/assertion remains;
Direct failure still stops the action, with no retry. Failure-only diagnostics
also retain host disk space and a bounded emulator coredump index when available.
Supported software rendering boots on the local API 35 ARM fixture and its
actual rating/input cases pass 8/8 per flavor. GitHub x86 must validate this
mitigation; local ARM and prior GLES results do not establish that result or
physical-device acceptance.

Run `48674991708` reached Direct 170 complete and Play 114/125 with zero
reported failures; both new emulator processes remained alive. The composite's
old 25-minute step budget expired while Play was still progressing. CI and
release callers now allow 40 minutes for both cold boots, builds, complete
test sets and report collection, inside the unchanged 60-minute job budget.
Per-test waits and assertions are unchanged. The same supported-software
configuration passes the entire local API 35 ARM run on fresh processes:
Direct 170 total (169 passed, one Play-only case skipped), Play 125 passed,
zero failures. Release artifact safety checks pass 25 tests / 57 subtests.

## Foreground input precondition

- **Sabab:** run `48701657234` kept both emulator processes alive and completed
  Direct 170 and Play 125. Four Play Back cases failed because neither their
  Activity nor dialog had window focus. A resumed/displayed fixture was assumed
  to own foreground input; the earlier snapshots do not identify which system
  window owned focus at those failures.
- **Fix:** bring only the fixture Activity's exact owned `AppTask` to the front
  before opening lesson settings or injecting onboarding Back, then require
  actual window focus within five seconds. Keep the focused-dialog/exact-decor
  matchers, real Espresso Back injection and every original result assertion.
  No callback, dispatcher, root focus flag or product behavior is overridden.
- **Risk:** this is instrumentation setup, not an Android runtime or physical
  device fix. Fresh complete x86 CI remains necessary. The new bounded,
  allowlisted power/window summaries describe the post-run device state; they
  cannot reconstruct an earlier focus owner.
- **Prevention:** an additional onboarding case sends the fixture behind Home,
  restores the same task and requires exactly one real Back callback with no
  primary action. Merely waiting for focus fails this case; explicit task
  restoration passes. Both affected classes pass all 25 cases in each flavor
  on separate local API 35 ARM emulator processes. Five capture regressions
  preserve test/capture exit status and exclude unrelated dumpsys fields.
- **Recurrence (2026-12-22):** in 98 finished Direct lists
  `systemBackFromRestoredTask…` still failed 30 times and
  `supportSheetReturnsToTheSameManualDraft` 12 times, also on `main`. The first
  waited after Home only for lost window focus, which comes before the Activity
  stops, so the task could be brought back while it was still leaving. The second
  opened its sheet without the precondition above.
- **Fix:** after Home wait until the Activity is really below `STARTED`;
  `bringActivityToForeground` requires focus and `RESUMED`; the checkout case
  calls it first. `LearningLoopLeaseGuardTest` already waited for the stop and
  never failed alone. No product code or result assertion changed.
- **Proof still needed:** only repeated complete CI lists can show that the rate
  dropped; one green run does not.

`.github/actions/android-flow-regressions/action.yml` runs actual Compose course,
skip-offer, Voice and payment-monitor regressions for Direct and Play, plus the
Direct checkout cases. Both `android-ci.yml` and `android-release.yml` call it;
release runs it before signing and publication. JVM, lint, interface/flavor,
translation and content checks remain enabled. Emulator reports are retained.

Deploy the authenticated skip-preview backend endpoint before releasing an APK
that calls it. Existing APKs require a new signed release to receive native fixes.
No database migration, lesson content rewrite, price or approval-policy change is
required. Validate the signed build's course switch, receipt picker and Voice
microphone behavior on the affected physical phone after release; fake API and
emulator tests cannot establish physical-device or production-provider behavior.


## Learning Loop execution and viewport evidence

- **Sabab:** the composite action's explicit class filters compiled the Loop
  UI, result and Profile words tests but never selected them. A named 430 dp
  screenshot also did not prove that width: `Modifier.width` clamped it to
  the 1080 px / 420 dpi host window (about 411 dp). Both scene and Profile
  viewport assertions fail against that original fixture.
- **Fix:** retain every old Direct/Play class and add the Loop UI, result,
  Profile words and interruption classes to both existing CI/release filters.
  Fit only the test-local density to the host window, set the requested
  configuration width and assert the actual 320/430 dp viewport before capture.
  Production lesson layout, fonts, translations, grading and rewards do not change.
  The native default-loss handler also stops rereading `activeNetwork` inside
  `onLost`: the framework event is authoritative, while a synchronous snapshot
  can already describe another state and suppress invalidation. The
  [Android callback contract](https://developer.android.com/reference/android/net/ConnectivityManager.NetworkCallback#onLost(android.net.Network))
  explicitly warns against synchronous connectivity lookups inside callbacks.
  The exact old callback timing was not captured; do not describe it as a
  measured cache-state diagnosis. Already shown items retain the ViewModel's
  existing completion path.
- **Risk:** these are synthetic emulator/browser checks. Native speaker,
  microphone, provider, physical-device and operational sixty-second stop
  acceptance remain separate. The radio case refuses physical devices and
  restores the guest's original Wi-Fi/mobile-data values in `finally`.
- **Prevention:** a source guard requires all four client/interruption classes
  in both filters. Real Home/restore and default-network loss must invalidate
  the actual pending lease; a fresh request remains usable afterward. Removing
  either callback makes the corresponding event wait fail. Shared web checks
  now use actual browser offline/online emulation and ensure reconnecting does
  not revive an old receipt; removing the offline listener fails both hosts.
  Keep failed controls distinct from the fresh-guest passing runs, and
  never infer a tested viewport or an executed class from a filename or compile.
