# Panda · Character Bible and release review

**Draft, not a production acceptance.** Source audit baseline: `b5199c295`.
The lesson coach is the design anchor. The [editable Rive project](rive/README.md)
proves parts of the rig and state machine; it is **not** the app renderer. The
web fallback uses grouped SVG with native Web Animations and the Android
lesson fallback uses the existing Compose Canvas. They implement matching
beats but are not one exported cross-platform asset yet.

## Who this coach is

A patient, curious study partner. Panda looks at the question, considers it
and then looks back to the learner. Warmth is a soft eye line and open paw;
intelligence is a small pause before a confident nod. A slightly delayed ear
or unexpectedly high paw gives the joke, not a caption. On errors, lean
towards the learner and offer help, never recoil, scold, shake in alarm or
cry. A second miss gets the opposite paw. For small wins alternate a fist pump
(640 ms) and short hop (690 ms). Let the paw lead and head counter-tilt.
Reserve the full jump for a confirmed lesson result: gather at 143 ms,
kick the feet apart and spread both arms at 427 ms, compress on contact,
rebound and settle by 1140 ms. These are the web timings, not a delay
on Continue. Leave the learner in control.

### Model sheet

- Front silhouette: round dark ears above a cream circular face, small chin,
  pear-shaped body, short paws and two grounded feet. In the 100 × 110
  lesson space, head (50,40) r29, ears (28,18)/(72,18) r12, patches
  (38,38)/(62,38) rx9 ry12 rotated −12°/+12°, muzzle (50,53) rx11 ry8,
  nose at y49, lip pivot (50,57), shoulder pivots (34,68)/(66,68),
  feet (38,98)/(62,98) rx9 ry6. Floor y104. Rive adds safety margins.
- Ink `#29241F`, warm fur `#FFFDF7`, muzzle `#FFF2D9`, depth
  `#D9BE94` at 26%, blush `#F2B4BC`, mouth `#9A4036`, gold accents
  `#E9A916`. Preserve the warm outline and readable negative space.
- Keep the head frontal for feedback. For curiosity tilt around (50,62);
  watch with the pupils first. A tilt is **not** a turnaround. Three-quarter
  and side views need separately reviewed silhouettes before any yaw beyond
  this rig. The existing scarf and Pro halo are role accessories, not new identities.
- Web dock 92 × 100 CSS px nominal, secondary feedback 46 × 46, result
  92 × 92. Fit rather than stretch. The bubble, options and Continue own
  layout and taps. No extra text, overlay, remote image or audio dependency.
  Check the actual compact overrides at 320, 390 and 430 px.
- Other characters retain their own personality, silhouette and thresholds.
  Reuse the event vocabulary, not the Panda's movement curves.

## Baseline and boundaries

| Surface | Source and decision |
|---|---|
| Web, iPhone PWA, Telegram lesson | `app/static/course-v3.html` shares `assets/characters/hsk-character-{pack,motion}.js`. Previously whole-body effects could play in both feedback slots. Now one articulated coach owns the reaction and its small echo is still. |
| Shared Web, iPhone PWA, Telegram course | Everyday course-map and tour art uses the canonical front-view rig. Cape flight, roll and legacy cinematic poses retain their existing drawings. Voice Orb, approved profile art and the stage logic are unchanged. |
| Onboarding (both browser routes) | The shared guide wardrobe preserves the scarf, book and pencil. Selection acknowledges with a bounded nod/writing follow-through. Focus, tracks, login and progress remain unchanged. |
| Web Pro / Trial / checkout | Existing Pro lazy loader and shared asset tokens. Golden card, book, halo and verified exit-offer red ticket use the canonical silhouette. Generic Pro cannot select the offer-only ticket. Older standalone or cached clients retain the existing fallback drawing. |
| Android Play/Direct | Lesson, course, onboarding and Pro use the common Panda stage. Native completion already has its own landing and retains ownership. |
| Desktop | `desktop/ui/css/app.css` and `workspace.css` use different CSS parts. Audit only per freeze. No runtime added. |

Design references: [character development](https://blog.duolingo.com/building-character/),
[streak pacing](https://blog.duolingo.com/streak-milestone-design-animation/),
[sound-to-mouth timing](https://blog.duolingo.com/world-character-visemes/).
Use intent-specific poses, reserve strong beats for milestones, and never
infer timing from a generic looping mouth. The old illustration URL forwarded
to the design hub, not a verified proportions manual. No third-party art.
[Rive CLI](https://rive.app/docs/cli/getting-started),
[Web](https://rive.app/docs/runtimes/web/web-js) and
[Android](https://rive.app/docs/runtimes/android/android) are candidates,
not evidence of installed-runtime compatibility.

## Event and acceptance contract

The host owns the card, verdict, progress, entitlements and rewards. Panda
receives no answer strings, IDs to send, storage or analytics permissions.
On web: new card resets priority and cancels pending motion. Confirmed result
or prize > four correct answers > graded response > audio > idle. A delayed
audio callback cannot undo a verdict. No polling. No new requests. Never
emit a reward from elapsed time. Preserve existing combo at multiples of five,
Rabbit at one remaining heart, other cast choices, and ungraded challenges.
Daily streak is not an answer streak. Keep the existing server-confirmed
daily streak and checkpoint/level presenters in charge.

| Stage | Pass criterion and current evidence |
|---|---|
| 1 Audit | Map actual renderers and dual-feedback callers. Above, plus `showBar` → `reactLessonCoach` / `renderFeedbackCharacter`. Unreviewed surfaces remain migration work. |
| 2 Research | Sources linked and principles applied without copying shapes or promising platform parity. |
| 3 Bible | Personality, proportions, compact sizes and forbidden reactions listed. Owner visual review open. |
| 4 Vector | Grouped front view and original static avatar generator agree on extents; run `node scripts/sync_profile_avatar_drawables.mjs --check`. Side views and complete migration open. |
| 5 Rig | Independently movable head, ears, lids, gaze, mouth, limbs and shadow. RML bone proof in `rive/`. Hand-object contact/constraints and any required IK still need artist review. |
| 6 Motion | Compare old/new in local `app/static/character-lab.html`. Verify anticipation, arcs, delayed arms/ears, compression and settle. Lab includes greeting, gaze, listening, thinking, encouragement, joy, pride, surprise, laugh, focus, clap, dance, gift, trophy and finish. Distinct sadness, perfect and hard-exercise cues need approved event mapping. |
| 7 State machine | Run `rive/verify.sh`: triggers and visemes must differ from matched neutral frames. Exported artifact, production blending and real voice-aligned cues still open. Web cue ownership is tested with synthetic timestamps only. |
| 8 Behavior | Alternating small feedback and supportive gestures, no concurrent Panda owners, duplicate completion stays still. No new scoring, HP or streak policy. |
| 9 Lesson | Real answer buttons, result CTA, confirmed chest and reduced/no-motion fallback exercised in `tests/e2e/test_pwa_panda_motion.py` against mocked transport. No real learner/reward calls. |
| 10 Adapters | Shared Web and Android Play/Direct tests. Native completion remains separate. Signed export, cross-runtime parity, offline cache/eviction and full screen replacement are pending; Desktop blocked by freeze. |
| 11 Device | Required: installed iPhone PWA, Telegram WebView, Play and Direct on physical devices. Check interruption, audio stop/background, repeated failures, one-heart, duplicate save, no-network reopen, dynamic motion preference and return navigation. Not verified. |
| 12 Performance / UX | No new API request; onboarding reuses the versioned same-origin pack. No indefinite foreground lesson coach loop; main gestures finish within 2.3s. Compare cold/warm paint, dropped frames, peak RAM, CPU and battery against this baseline on weak hardware; reject any obstructed option, displaced CTA, stale expression or added wait. Hardware profiles, visual acceptance and required CI are release gates. |

Run focused checks from repo root:

```sh
python -m pytest -q tests/test_course_character_assets.py tests/test_iphone_pwa_asset_versions.py tests/e2e/test_lesson_streak_celebration.py tests/e2e/test_pwa_panda_motion.py
PWA_E2E_ENGINE=webkit python -m pytest -q tests/e2e/test_pwa_panda_motion.py -k authenticated
python -m pytest -q tests/e2e/test_li_onboarding_loading.py tests/e2e/test_li_onboarding_runtime.py tests/e2e/test_pwa_inline_pro.py
python scripts/build_pwa_icon_subset.py --check
(cd android && ./gradlew :app:testPlayDebugUnitTest :app:testDirectDebugUnitTest)
```

Rollback the presentation commit as a unit, retaining versioned assets;
no database, service, course-content or SDK migration is involved. Do not
merge or ship before owner visual approval, physical QA and mandatory CI.
