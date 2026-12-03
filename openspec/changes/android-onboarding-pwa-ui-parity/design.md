# Design

## Context

See proposal for scope. At `52aaee9d`, native Li uses legacy welcome/version/level plus steps 3–8 in `LiOnboardingChoices`. The PWA runtime uses five question scenes, separate hello/intro/ready/habit, direct signup from streak and eligible trialIntro/1/2/3/done/end. Its loadLesson only revalidates track metadata, not lesson completion. No demonstration quiz runs in the live journey.

## Goals / Non-Goals

Use the existing Compose/ViewModel transport and guest store. Avoid a WebView, browser cookies, duplicated course rules, fake waits, new copy, or changes to auth/progress/payment/rollout contracts.

## Decisions

- Named native Li scene constants keep legacy step handling isolated. Fresh Li values are unselected; only valid restored drafts populate choices. Refreshes update metadata without overwriting user input. Loading/retry uses real existing status/preview reads with generation fencing; Back cancels navigation authority.
- Reuse canonical `li_onboarding.json` through its existing generator, extending the native projection for existing level reactions, habit/streak/trial/demo text. No canonical wording changes or inline locale maps.
- Reuse native layout primitives with a Li-specific token-based layout: PompSpacing, scalable typography, 48 dp Back, five-question progress, scrollable content and fixed primary action. Legacy consumers retain their original presentation.
- Export original Li SVG poses from the actual PWA renderer as bundled transparent resources using the existing local Playwright art-export approach. No new illustration or dependency. Native one-shot selection/entry feedback respects reduced motion.
- Native signup keeps the existing LinkScreen proof/launch/wait callbacks but adopts the PWA final speech/panda/provider composition only for signup. Returning login stays native.
- After confirmed save, reuse ProfileViewModel trial status/start and existing server reconciliation. Trial pages are presentation state only; no lesson launch occurs until final continuation. Failure and active/ineligible cases retain truthful exits.
- Owner follow-up: omit the Later/Keyinroq button from every new onboarding scene, including trial loading/error/slides. Keep the existing retry and native system Back behavior.

## Risks / Trade-offs

- Draft/Back or late status response → ViewModel regression tests, no new credential storage, existing one-use bearer claim.
- Trial freshness → existing independently loaded server status; active AND expiry before success, pending disables duplicate actions.
- Raster pose scaling → high-density exact SVG export plus screenshot comparison, no approximate artwork.
- PWA-specific exceptions → omit Safari install, retain native provider availability and Play no-purchase policy. These are platform constraints under the skill's professional-default → conflict → minimal-adaptation rule.

## Verification / rollback

Direct/Play JVM, lint, focused Compose tests, all-language mobile screenshots and large text/Back tests; canonical generator and localization/analytics/monitoring guards. Revert native patch or retain native Li OFF; no schema/data reset. Actual providers and owner physical device acceptance remain distinct from fixture tests and source promotion.

Analytics Impact: reuse canonical onboarding_completed and native_li_guest_v1/native_li_v1; scene views remain unavailable, no fabricated denominator. Monitoring Impact: reuse ONBOARDING/auth/trial authenticated apiCall diagnostics, register exact UI-only exemptions where needed, preserve content-free crash/intake path.
