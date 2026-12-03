## Why

Android's Rating bell opens only challenges. The owner requests the PWA-style Profile bell and general inbox. A short delta records the new native read boundary and the shared PWA projection, beyond a cosmetic icon move. Authority: AGENTS.md, localization/README.md, docs/PERFORMANCE_PWA_PROGRESSIVE_LOADING.md and the existing PWA inbox source/tests.

## What Changes

- Move the bell beside Profile settings; remove it from Rating.
- Add an authenticated, bounded native inbox for the existing course/account notices and reviewed payments. Keep challenges reachable inside it.
- Preserve Play consumption-only policy, account isolation and delivery acknowledgements; no migration or notification-sender changes.

## Capabilities

### New Capabilities
- `learner-inbox`: owned read-only notices and native Profile navigation.

### Modified Capabilities
None.

## Impact

Android Profile/Rating/MainActivity, native feature API/repository, shared account-notice projection and existing PWA adapter. No new runtime dependency. Risks: cross-account leaks, accidental delivery ACK, Play promotion and Back-state loss; cover these with focused regressions. Rollback reverts the UI and additive GET plus extraction; no stored data changes. Desktop, push scheduling and public APK publication are outside scope.
