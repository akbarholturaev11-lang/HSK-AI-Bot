# Design

## Host model
`course-v3.html` serves both hosts. The PWA host is decided by path plus the PWA session (`PWA_COURSE_HOST`); Telegram by signed `Telegram.WebApp.initData`. `html.hsk-web` marks shared design rules on both hosts, and `html.hsk-pwa-browser` stays PWA-only. Every PWA call goes through `_apiGet`/`_apiPost`, which only reach routes in `PWA_COURSE_GET_PATHS`/`PWA_COURSE_POST_PATHS` and strip `initData`, `user_id` and `telegram_id`.

## Reward chest
The chest node renders on both hosts from `progress.reward_chest` in the shared map payload. Before this change the PWA had no route, `INIT_DATA` is empty there, and `App.openChest` showed the demo overlay with 15 XP that the server never wrote. `POST /api/v3/pwa/reward-chest/open` (`app/api/pwa_auth.py`) requires same origin, the PWA cookie and CSRF, rejects Telegram headers and any body field, and calls the existing `CourseGamificationService.open_reward_chest`. The demo overlay now only runs outside both hosts (local preview).

## Ads per platform
`app/services/ad_placement_service.py` stores `{version: 2, placements}`; each rule's `clients` lists `miniapp`, `pwa`, `android`, `desktop`. A version 1 rule that listed `miniapp` also serves `pwa`. Views store a validated `client`; unknown input stores NULL. `view_stats(days=7)` groups views and completions by placement and client and reports NULL as `unknown`. The account-wide daily cap is unchanged and shared by every platform. Migration `0167_course_ad_view_client` adds the nullable column behind an inspector guard.

## Microinteractions
Web (`course-v3.html`, tested by `tests/test_web_microinteractions.js`): press feedback on primary buttons and the tab bar; XP/Streak count up only when a server response raised them, and show the final value at once under reduced motion.

Android (tested by `tests/test_android_microinteractions.py`): `MainScaffold.NavItem` animates tint, label and pill colour for 150 ms and scales the centre tab to 0.94 on press; `LessonCards.OptionRow` sinks 2 dp for 90 ms while pressed (the web `.opt:active` translateY); `CourseScreen.StatChip` counts up from the last shown value only when the server value rose (240 ms + 8 ms per step, at most 700 ms) and snaps otherwise. Compose tweens finish at once when the system animator scale is 0. `HskButtons` already scales to 0.985 on press and is unchanged. Files that PR #421 edits (Dictionary, Voice, Profile, Practice, Mistakes) are not touched.

## Feature matrix (2026-12-13, this branch)
Status words: shared, platform exception, missing, partial, unverified (needs a real device). Desktop is frozen in every row.

| Area | Telegram Mini App | iPhone PWA | Android Play/Direct | Status |
|---|---|---|---|---|
| Course, lessons, practice, tests | course-v3 | course-v3 | native | shared; device QA unverified |
| Liquid Glass cards and bottom bar | `html.hsk-web` | `html.hsk-web` | native design system | shared; Android WebView cost unverified |
| XP and Streak detail sheets | shared sheets | shared sheets | native | shared |
| Inline Pro | inline sheet, subscription page fallback | inline sheet | native | shared; payment on device unverified |
| Exit discount | source `miniapp` | source `pwa` | native | shared |
| Shake Report | accelerometer (Bot API 8.0+) or `devicemotion` | `devicemotion` | native | shared; real shake unverified |
| Learning result, adaptive local grading | yes | yes | native | shared |
| Reward chest | server route | server route (this change) | server route | shared |
| Ads | per-platform switch, `client=miniapp` | per-platform switch, `client=pwa` | `client=android` | shared engine; Admin stats partial (no V10 measure) |
| Profile name and avatar | Telegram photo | own profile | native | platform exception |
| Profile layout | PR #421 | PR #421 | PR #421 | partial (owned by PR #421) |
| Inbox and in-app feedback | bot chat | inbox and push | native | platform exception |
| Duel and user chat | Telegram only | actions hidden (no Telegram id) | not offered | platform exception |
| Referral link | Telegram link | `/api/v3/pwa/invite` | native | platform exception (transport) |
| Checkout transport | Telegram | Lava PWA | Play/Direct | platform exception |
| Pull-to-refresh | Course tab only, while the native swipe to minimize is off (Bot API 7.7+; older clients keep their own pull) | Course, Rating, Profile | native | shared; real Telegram device QA unverified |
| Microinteractions | press, tab, counter | press, tab, counter | tab colour, answer press, centre tab, counter | shared; TalkBack/VoiceOver unverified |

## Remaining gaps (audit 2026-12-15, main 229f4687)
The owner confirmed on 2026-12-15 that the Mini App keeps only its own analytics, ads, sign-in/onboarding and Telegram-only features; limit windows, Pro/checkout UI and optimizations are shared. Tasks 5–9 close these rows.

| Area | Telegram Mini App | iPhone PWA | Package |
|---|---|---|---|
| AI Voice | inline call in `course-v3.html` | V8 page `iphone-pwa-voice.html` (topics, typing, what-to-say) | 4 (9.1) |
| Ready phrases | older look, no audio cache | prepared design, audio cache | 1 (6.1), done |
| Profile streak and goal | heading not a link; unchosen goal shown | link to the Streak sheet; chosen goal only | 1 (6.2), done |
| Pull-to-refresh | Course | Course, Rating, Profile | 1 (6.3), done |
| Icons | icon CDN | local subset | 1 (6.4), done |
| Lesson entry panda | at once, at least 720 ms | after 300 ms, at least 300 ms | 1 (6.5), done |
| Skeletons | launch splash and spinners | per-tab, Rating and layer skeletons | 2 (7.5), done |
| Rating repeat open, Top 5 | reloads; Top 5 from five learners | list kept, refreshed in place; Top 5 always | 1 (6.6), done |
| Settings | one bottom sheet | full screen and sheets | 2 (7.1), done |
| Launch | splash for at least 2.9 s | skeleton swap, no splash | 2 (7.2), done: Telegram logo 1 s over the skeleton (owner, 2026-12-16) |
| Course code cache | inside the HTML | `hsk-course-runtime.js` | 2 (7.3), done |
| Placement test | yes | hidden | 2 (7.4), done |
| Limit window | `ads.js` limit window, then the Pro sheet | Pro limit sheet at once | 3 (8.1), done |
| Pro from Profile and paywall | `subscription.html` page | sheet, trial offer, checkout layer | 3 (8.2), done: each host frames its own checkout and trial pages |
| Checkout price prefetch | no | after Profile settles | 3 (8.3), done |
| AI Voice | inline voice call, panda home | V8 page, orb home | 4 (9.1), done: both hosts, each with its own signed routes |
| Practice pages | in-course modules, no skeleton or panda | framed pages: hub skeleton, 300 ms panda, ask-before-leaving | 4 (9.2), done: both hosts |

Unchanged platform exceptions: sign-in and onboarding transport, bot chat vs Inbox/Push and in-app feedback, ads and analytics attribution, checkout provider auth/return/receipt, referral share, duel and chat, install guide and service worker.

## Desktop compatibility
The Tauri Desktop client keeps its own UI (`desktop/ui`) and does not load `course-v3.html`. A later Desktop revival can reuse the server parts of this change without new routes: `desktop` is already an ad client in Admin and the reward chest lives in `CourseGamificationService`, which `desktop_course_service.py` already reads. No Desktop code, build or stub is part of this change.

## Testing and rollback
Focused tests: `tests/test_ad_placement_service.py`, `tests/test_pwa_learning_parity.py`, `tests/test_pwa_browser_auth.py` (reward chest route and client map), `tests/test_web_microinteractions.js`, `tests/test_android_microinteractions.py`, the i18n review manifests and the analytics/monitoring registry checks. Android Kotlin compiles and its unit tests run in android-ci; Playwright runs in CI only. Rollback is in the proposal.
