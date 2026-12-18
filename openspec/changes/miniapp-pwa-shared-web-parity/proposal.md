# Proposal

## Why
`NEXTATION.md` NXT-019 asks for one shared web product on two hosts (Telegram Mini App and the iPhone PWA, both served by `app/static/course-v3.html`) with only real platform differences kept apart, and NXT-022 asks for useful microinteractions on the shared web and Android Play/Direct. The work crosses the Telegram, PWA and Android clients, splits an existing Admin setting per platform and adds one nullable column (`course_ad_views.client`), so the AGENTS.md selective OpenSpec rule applies. The direct workflow is insufficient only for that reason.

Authorities: AGENTS.md (PWA + Android priority, the 11 platform exception areas), AI_RULES.md, PROJECT_MEMORY.md, `NEXTATION.md` NXT-019/NXT-022, `.agents/skills/hsk-ai-ui/references/guidelines/design-foundations/motion.md`, localization/README.md, `docs/analytics/FEATURE_ANALYTICS_COVERAGE.json`. Related changes stay authoritative for their own scope and are linked, not copied: `learner-pwa-foundation-ads-feedback` (PWA ad and feedback transports), `telegram-miniapp-pwa-android-handoff` (cross-client sign-in handoff).

## What Changes
- The shared web code paths that were PWA-only (inline Pro, exit discount, Shake Report, XP/Streak detail sheets, learning result, adaptive local grading) also run in Telegram, with Telegram-signed routes that reuse the existing services.
- The Liquid Glass cards and bottom bar move from `html.hsk-pwa-browser` to the shared `html.hsk-web` class.
- The PWA opens the same server-owned reward chest as the Mini App and Android instead of a local demo "+15 XP" overlay.
- Ads keep one engine and creative set; Admin switches each platform (Telegram, PWA, Android, Desktop) apart and sees views per platform. Settings saved before the split still serve the PWA.
- Web: press feedback, tab indicator and verified XP/Streak count-up. Android: tab colour transition, answer press depth, centre tab press scale and verified XP/Streak count-up.
- Owner extension (2026-12-15): close the remaining PWA-only gaps, including limit windows, the Pro/checkout UI flow and the PWA optimizations, in four packages (design.md, "Remaining gaps"); add the missing PWA placement test; guard future divergence with `tests/test_web_host_parity_guard.py`. Each package is its own PR. Checkout provider auth, return and receipt delivery stay per host, and payment, price and entitlement policy is unchanged.

## Capabilities

### New Capabilities
- `shared-web-parity`: one web product on two hosts, per-platform ads, server-owned rewards and platform-aware microinteractions.

### Modified Capabilities
None.

## Impact
Platforms: Telegram Mini App (iOS/Android/Desktop WebView), iPhone PWA (Safari/Home Screen), Android Play and Direct, Admin PWA (ad settings). macOS/Windows Desktop is frozen: compatibility review only, no Desktop code.

Excluded: payment, price, entitlement and Trial logic; Telegram auth and the PWA cookie/CSRF boundary; the shared profile layout (PR #421 owns it); new event names (the funnel table has a CHECK constraint); new dependencies, polling or storage for effects. Telegram pull-to-refresh came with PR #421; this change only keeps it off on clients that cannot turn off their own swipe to minimize (before Bot API 7.7), so pulling down never minimizes the Mini App.

Risks: double XP or reward (mitigated: chest readiness, amount and dedupe stay in `CourseGamificationService`); ad overfrequency after the split (one account-wide daily cap for all platforms); `backdrop-filter` cost on Android Telegram WebView (reduced-transparency fallback; real-device check required); mechanical merge conflicts with PR #421 in cache tokens and review manifests (whichever PR merges second regenerates them).

Rollback: revert the PR. Migration 0167 only adds a nullable column; its downgrade drops it and older code ignores it. Ad settings saved as version 2 are read by the old code as rules with the same `clients` list; a `pwa` entry is then ignored and the PWA follows `miniapp` again.

Analytics Impact: no new event names. Ad views write `course_ad_views.client` (`miniapp`, `pwa`, `android`; older rows stay unknown). Telegram inline Pro writes the existing `subscription_entry`/`checkout_opened` with client or transport `telegram`; Telegram events are never counted as iPhone PWA activation. The registry records `course_ads` and `learning_rewards` PWA coverage as partial.

Monitoring Impact: new Telegram routes and the PWA reward-chest route are in `app/services/monitoring/catalog.py` with reviewed exemptions; backend 5xx reporting applies; Shake Reports reach the existing admin feedback channel.
