# Proposal

## Why

The owner requires the native Android Li onboarding to follow the current PWA sequence and presentation without invented content. The previous native adaptation deliberately omitted PWA introduction/habit/trial scenes and still shares its first three screens with legacy onboarding; its existing plan does not cover this expanded UI parity request.

## What Changes

- Port the applicable live PWA Li scenes, five-question progress, deliberate selections, streak scene, direct final signup and goal-aware trial introduction into the existing native flow.
- Reuse canonical UZ/RU/TJ Li copy and original PWA artwork, native insets, Back, verified providers, draft claim and trial services.
- Preserve the flag-off legacy form, server-owned completion/access, Play channel restrictions and native first-lesson launch. No Safari installation instructions, demo quiz, new offers, rollout or public APK publication.

## Capabilities

### New Capabilities

- `android-learner-onboarding`: Native Li scene order, choice presentation, signup handoff and truthful trial introduction. Continues the scoped requirements in `../android-pwa-feature-parity/specs/android-learner-onboarding/spec.md` and `../android-li-guest-onboarding/` (not yet archived into root specs).

### Modified Capabilities

None.

## Impact

Android onboarding Compose/ViewModel, signup presentation, canonical Li resource projection, original-art export and focused tests. No API/schema/payment/auth-proof changes. Reference: `docs/ANDROID_PWA_PARITY_20261111.md`, actual `course_v3_li_onboarding.html` + `li-onboarding-runtime.js`, and `.agents/skills/hsk-ai-ui/` at main `52aaee9d`.

Risks: draft/back transitions, server refresh races, trial status/start and small/large-text layouts. Rollback by reverting the native UI patch or keeping the existing independent native flag off, without deleting account/progress/draft/payment data.
