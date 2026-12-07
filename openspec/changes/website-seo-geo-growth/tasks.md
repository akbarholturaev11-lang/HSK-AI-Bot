# Tasks



Planning: CLI scaffold succeeded in Actions run 47799057168. Validate this completed change before runtime edits. Owner authorized starting implementation; first package begins with read-only production verification. No task is complete until evidence is recorded.

### 1. Technical foundation and site structure (P0)
- [ ] In one audit, inventory existing URLs/aliases, both public hosts and deployed commit; check actual GET/HEAD, redirects, canonical, hreflang, robots, sitemap, metadata, internal links, existing llms.txt and GSC index status. For the three guide duplicates compare Google's crawl dates against live redirects; fix only demonstrated defects, not existing working code. Reuse existing public-site tests and CI; preserve API, OAuth, bot/webhook, PWA, assets, health, verification, legal and downloads. Record live evidence and request recrawl via GSC if needed; stale index alone does not block next package after technical gate.
- [ ] Combine competitor/keyword research and content audit into one RU/TJ/UZ URL-to-intent map (keep/update/merge/redirect/retire), prioritized by real demand, business relevance and useful original content. No invented volumes, speculative English, duplicate intents or mass pages. Capture GSC and standardized AI mention/citation baseline, current attribution gaps and page performance before redesign.

### 2. Website redesign + useful SEO/GEO content
- [ ] Use hsk-ai-ui and existing render/catalog/assets to simplify main landing, real demo, CTA/download, verified prices/limits, trust and FAQ. Move useful long copy into existing topic/guide pages, remove only redundancy. Preserve mobile/desktop header contract, all three languages, legal/store paths, iPhone video and language handoff, Android Direct/Play and future Shop extension without building Shop.
- [ ] Implement the evidence-selected pilot of useful human/AI-readable public pages by extending existing learn-chinese/hsk/ai-chinese-teacher/guide/FAQ content. Same canonical source and HTML for all visitors; Hanzi/pinyin/local translation, genuine examples, clear product facts, internal links; no duplicate AI-only pages, no unsupported claims or exposed private lesson answers. Update sitemap/hreflang/metadata/schema/llms.txt using the shared inventory only as necessary. Earn legitimate relevant mentions; no paid/fake links.
- [ ] One combined acceptance gate: actual mobile/desktop three-locale and JS-disabled render, accessibility, correct CTA/handoff, no console errors, performance baseline comparison (lab vs field labeled), valid canonical/index/crawler signals, no broken links or regressions; existing relevant download/public-site/i18n/Playwright CI and reversible deploy. Reuse analytics instrumentation or add only justified gaps before new CTA release.

### 3. Measurement and growth loop
- [ ] Reuse existing public-site analytics and Admin; measure organic/AI acquisition through visit, CTA, activation, registration and server-verified first paid conversion only with legitimate attribution and dedupe. Anonymous aggregates cannot prove account conversion; unknown remains unknown. Define denominators/windows, privacy and performance guards; no new platform or dashboard unless proven necessary.
- [ ] One weekly SEO/GEO report using GSC finalized periods, index/canonical health, branded/nonbranded visible queries, AI mention/citation samples, verified acquisition/conversion and next actions. Use existing scheduler/automation if needed, no auto-publishing or unapproved spend. Expand content only based on evidence. Previous 90-day 3,000 impressions/150 clicks are aspirational, not forecast or gate. Verify actual event chain or explicitly unavailable metrics; focused regression and readback.

## Execution

Planning prerequisite -> 1 -> 2 -> 3. Read-only research and baseline analysis can overlap technical checks; technical gate and intent map precede redesign. Measurement baseline starts in 1 and required tracking before launch in 2, not a second analytics project. Technical fix can ship separately if proven necessary. Each package has one scoped diff, relevant tests, Analytics/Monitoring Impact, rollback and mandatory CI; production deployment and Google reindexing verified separately. Do not mark a checkbox without evidence.



## Package 1 evidence — 2026-12-07

Actions run [47805465557](https://github.com/akbarholturaev11-lang/HSK-AI-Bot/actions/runs/47805465557) on `adc82c8747cd259884c63b8dc412ee3edb3a0ba1`: OpenSpec strict validation passed; live sitemap 33/33 GET 200, 30 self-canonicals, 3 legal pages without canonical; all three Railway guide GET/HEAD 301 to official path, legacy root GET/HEAD 301, download GET 301 but HEAD 405; robots and llms GET 200. No redirect rewrite justified. Scoped patch adds legal canonicals and download HEAD support without recording HEAD as visits, with regression tests. No claim of deployed fix or Google recrawl; CI and production readback pending. Remaining package 1: full metadata/alias acceptance, deployed commit, index reinspection, competitor/keyword/intent map. Analytics Impact: HEAD requests are excluded from visit counts, GET behavior preserved. Monitoring Impact: no new route paths, provider or private flow; existing errors unchanged. Affected clients: public site and platform download entry only; PWA, Telegram, Android and frozen Desktop handoff preserved, no learner feature changes.
