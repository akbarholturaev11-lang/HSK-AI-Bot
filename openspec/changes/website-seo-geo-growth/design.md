# Design

## Context

Make hskai.app the canonical public acquisition site, simpler for people, discoverable through search and AI search, and measurable through actual registrations/paid conversions. Preserve existing product, not rewrite backend/learner apps. Use the YummySEO approach (competitor gaps, technical fixes, useful original articles, earned links, measurement), not an obligation to install its plugin.

Google Search Console property sc-domain:hskai.app, finalized Web data Nov 7–Dec 4, 2026: 14 clicks, 103 impressions, CTR 13.59%, position 8.20; prior Oct 10–Nov 6: 9 clicks, 61 impressions, CTR 14.75%, position 7.31. Mobile: 12 of 14 clicks. Russia 29 impressions/4 clicks, Tajikistan 16/2, Uzbekistan 12/2. Visible queries: hskai 6 impressions/2 clicks; hsk ai 1/1, position 43; хитой тилини урганиш 1/0, position 33. Rare queries hidden; no extrapolation. Sitemap submitted 33 URLs, 0 warnings/errors, downloaded Nov 30; API indexed count not meaningful. Sample inspection: 10 indexed, three guide paths /ru/guide/, /uz/guide/, /tj/guide/ Google-selected Railway canonical (last crawled Nov 7 or 16), /en/ unknown (probe only, not an existing-language requirement). These are historic index observations, not proof of a current production redirect defect. AI citation/traffic, current keyword volumes, conversion baseline and live performance unknown.

## Verified source and constraints

- `app/api/public_site.py` already has LEGACY_PUBLIC_REDIRECT_PATHS, exact Railway-host GET/HEAD 301 logic, allowlisted query attribution, sitemap inventory, robots allowlist for Googlebot/Bingbot/OAI-SearchBot, /llms.txt and anonymous attribution. `app/public_site/render.py` already has official-origin fallback, canonical, hreflang and JSON-LD rendering. `app/main.py` uses the public router and redirect in the download route. Do not recreate these systems.
- `tests/test_public_site.py` already tests Railway HTML redirects and guide canonicals; `tests/test_public_site_analytics.py` tests existing anonymous tagged visits. Actual tests and deployed behavior not executed/verified in this session.
- Canonical copy: `localization/public_site/content.py` -> generated `app/public_site/content.py`, plus existing download localization. Follow `localization/README.md`. Current UZ/RU/TJ; use valid hreflang language codes (Tajik tg), preserve URL and account-language adapters. No speculative English launch.
- Follow `AGENTS.md`, `AI_RULES.md`, `PROJECT_MEMORY.md`, `openspec/config.yaml`, `.agents/skills/hsk-ai-openspec-planning/SKILL.md`, `.agents/skills/hsk-ai-ui/SKILL.md` and its required references before visual decisions. Preserve `docs/iphone-pwa/SITE_DOWNLOAD_HANDOFF_2026-11-09.md`. Reconcile NEXTATION and existing active changes; no competing tracker.
- Public website scope only; shared backend changes only if needed. Preserve PWA + Telegram Mini App parity, Android Direct/Play policy, current Desktop download compatibility (development freeze), login/OAuth/webhooks/API, referral, entitlement, payment, course/progress, admin and health checks. Do not redirect whole Railway host.

## Decisions — permanent rules

1. One official public origin and URL inventory; canonical, reciprocal hreflang, sitemap, robots, navigation, structured metadata and approved redirects generated/checked consistently. Maintain safe, narrowly scoped legacy redirects; never block a redirect from being crawled before migration is understood.
2. Human-first, mobile-first, accessible, server-rendered useful public content. Main landing contains concise product proposition, real evidence/demo, pricing/limits when verified, primary CTA and essential trust/FAQ/download links. Keep existing mobile/desktop navigation contract unless an explicit scoped design decision changes it. Remove redundant copy, not useful information or legally required content.
3. SEO/GEO information pages serve humans and machines equally: no cloaking, doorway pages, keyword stuffing, unreviewed bulk AI copy or duplicate AI-only HTML. Existing llms.txt is optional discovery aid, not a ranking guarantee. Any facts/price/platform data must use authoritative existing source or reviewed source-bound copy, not conflicting hardcoded mirrors. No unsupported claims/reviews/ratings. Use structured data only matching visible true content.
4. Preserve valuable URLs; changes require evidence-based keep/update/merge/redirect/retire mapping, no blanket home redirect; protect legal and app-store links and acquisition paths. New page needs distinct intent, useful reviewed content, internal link, localized metadata and indexing decision.
5. No unnecessary new servers, CMS, queues, databases, runtime AI calls, trackers or duplicate content engines. Use existing source, rendering, analytics, monitoring, CI and deployment. Site design uses hsk-ai-ui skill; no speculative shop build, leave extension path for approved Shop initiative.
6. Use verified metrics, denominators and attribution, never count crawlers/CTA clicks as customers or payment. Respect privacy, no raw PII/fingerprinting. Analytics/Monitoring Impact with evidence for changed flows; anonymous counts not silently equated to authenticated user attribution. No paid service without owner authorization.
7. All changes use focused CI, production checks and reversible release. Keep evidence separate from assumptions; no claiming index recovery on code merge. Update the canonical repository instruction with a short pointer to final SEO contract, not duplicated rulebooks. Mandatory CI must pass before main promotion, with remote SHA and deployment checked separately under existing repo policy.

8. Simplicity is mandatory (owner decision): group overlapping tasks by one outcome, one shared implementation and one acceptance check. Audit before adding, reuse existing routes/components/content/analytics/CI, no parallel SEO/GEO systems, no speculative abstractions, no new workflow when existing CI suffices. Keep one plan/tracker, one change, and only necessary supporting artifacts. Split only when independently testable risk or dependency requires it.


## Goals / Non-Goals

**Goals:** reliable public origin, simple mobile-first acquisition, unique useful RU/TJ/UZ content, verified measurement. **Non-goals:** full backend rewrite, AI-only mirrors, new CMS or analytics platform, learner redesign, speculative language/Shop/desktop development.

## Risks / Trade-offs

Existing redirects might already be deployed; verify before patching. Preserve indexing and app-store/legal/download links. Anonymous visits cannot prove individual paid conversion. Roll back scoped changes; CI, deployment and search reindexing are separate gates.
