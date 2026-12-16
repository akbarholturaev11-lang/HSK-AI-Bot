# Learner resource cost and regression coverage

- **Sabab**. The minute scheduler loaded ineligible users. Profile reads
  aggregated unused history. Telegram photos retained per-user locks.
  Pronunciation waited beyond the Android read deadline; provider chains
  constructed unused HTTP clients.
- **Fix**. Filter before materialization, opt into compact profile reads,
  retire the photo route, initialize provider clients lazily, bound STT and
  use weak idle TTS locks. Keep legacy full summaries and useful content.
- **Risk**. Faster first paint can delay icons/readiness. A cancelled provider
  call may already be billed. Local RSS cannot forecast a monthly bill.
- **Prevention**. Scheduler/account/voice/TTS regressions, equal PostgreSQL
  boundaries/history fixtures and separate browser/simulator metrics.

## Current replacement coverage

Old Mini App smoke assertions expected the full-height .pdd-card, profile
Mac/Windows chips and the old desktop-download/public-status API. Restoring
those controls would contradict the current carousel/website product.

| Former scenario | Current regression owner |
| --- | --- |
| Profile discovery, language, deep-link focus/scroll | test_miniapp_smoke.py Apps tests |
| APK explicit choice, unavailable and retry | test_miniapp_smoke.py Android/profile tests |
| Targeted ad, APK/Play/PWA routing, single session slot | test_miniapp_app_routing.py |
| Installer and localized Mac/Windows guide | test_desktop_download_page.py |
| Token-free sharing/copy/fallback/referrals | test_desktop_download_page.py and test_desktop_download_api.py |
| Carousel geometry, swipe, original actions | test_profile_identity_carousel.py |

Obsolete assertions about hidden desktop choices were removed, not counted
as passing. Public-site actions use the current API/server fixture.
API identity/access tests remain independent.

## Async profile refresh can discard deep-link focus

- **Sabab**. Details replaced the once-focused Apps carousel node.
- **Fix**. Restore focus only if that node detached, Profile is still open
  and the body has unclaimed focus.
- **Risk**. Unconditional restoration would steal user focus.
- **Prevention**. The browser deep-link test keeps scroll/tab/focus assertions
  against the current carousel.
