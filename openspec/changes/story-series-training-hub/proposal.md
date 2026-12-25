# Proposal

## Why

Owner request 2026-12-25: a place where a learner watches short serial Chinese cartoons the way people watch Reels, and learns from them. Today nothing in the product teaches through a story, and two tabs do one job: Practice (six tools) and AI Voice (one button). So the tools move next to AI Voice, that tab is renamed «Trenirovka», and the freed tab becomes the series.

It needs an OpenSpec change because it adds a module, a table set, an entitlement action and a navigation change on three clients at once. No existing plan covers it. Sources of truth it relies on: `AGENTS.md`, `docs/PERFORMANCE_PWA_PROGRESSIVE_LOADING.md`, `docs/analytics/ANALYTICS_INTEGRITY_IMPLEMENTATION_PLAN.md`, `docs/monitoring/MONITORING_CONTEXT.md`, `openspec/changes/pro-conversion-journey`, NEXTATION NXT-007.

## What Changes

- **Tabs.** Course / **Series** / **Trenirovka** (centre) / Rating / Profile. Series takes the place of Practice; Trenirovka takes the place of AI Voice.
- **Trenirovka** holds the AI Voice call and every Practice tool: dictionary, HSK test, recognition, pronunciation, mistakes. Old links and pushes to Practice or AI Voice open it.
- **Series («Lenta»).** A feed of 30–45 second parts. Hanzi, pinyin, a short meaning and a translation run under the picture; a tap on a word shows its meaning, plays it and can save it. «AI’dan so‘rang» opens a compact sheet: prepared questions first, a typed one goes to the existing assistant. Each part ends on a question of the story, one short check and «Davomini ko‘rish». A swipe goes to another series.
- **Content is prepared in advance.** No AI call, no transcoding and no media traffic on the application server per view.
- **Saved words** become account data and get a «Saved» filter in the dictionary (this part of NXT-007 only).
- **Ready phrases** have no card of their own in the owner's layout. They move into the dictionary or are removed from the root: `design.md`, decision 3, waits for the owner.
- **Analytics, monitoring and performance budgets are part of the first server stage**, not a later one.
- Everything sits behind one switch, off by default. Off means every client looks and behaves as it does today.

**Not in this change:** Learning Loop, Shop rules, XP and streak rules, Desktop, AI-made exercises, comments or likes, video uploaded by learners, licensed films. Runtime code is not part of this planning step.

## Capabilities

### New Capabilities

- `story-series`: the feed, the part, the check at its end, selection, limits, measurement and failure reports.
- `training-hub`: the Trenirovka tab, where the old Practice and AI Voice places lead, and what stays available offline or without HSK 3.0 access.
- `saved-words`: words a learner keeps, on every device of the account.

### Modified Capabilities

None under `openspec/specs/`.

## Impact

| Client | Effect |
|---|---|
| Learner PWA | Full scope, same task as the Mini App |
| Telegram Mini App | Full scope, same task as the PWA |
| Android Direct and Play | Full scope in a new release; Play shows no Pro offer. Installed older versions keep today's tabs |
| macOS / Windows | Frozen. The shared generated catalog must still build; nothing else changes |

- **Server:** one router for the three surfaces (the `course_friends.py` pattern), a series service, one entitlement action, `source="story"` in review evidence, an additive migration.
- **Media:** a public Cloudflare R2 bucket on its own host. The account and the zone already exist.
- **Web:** `course-v3.html` navigation, `renderMashq`/`renderVoice`, a lazily loaded series module, the dictionary page.
- **Android:** `MainScaffold`, `MainActivity`, `DeepLinkRouter`, `MediaUrl`, a series screen on the Media3 library the app already has.
- **Admin:** one panel in the existing Course analytics page; the existing Inbox for failures.

**Rollback:** switch off; the old tabs return on the next course map. The tables are additive and stay.
