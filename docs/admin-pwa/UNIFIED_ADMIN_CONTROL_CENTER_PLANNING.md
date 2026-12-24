# HSK AI — Unified Admin Control Center V9.4 (W0 consolidated handoff)

**Status:** supporting decision/evidence document for the official OpenSpec change; D27/S41–S44 added 2026-12-05. Planning merge only; no implementation authorization. Historical sections describe their original evidence checkpoints. Supersedes V1–V9.3 as the working draft; V9.4 retains D01–D25 and incorporates the anti-overengineering audit as mandatory D26, S39–S40 and §11; §8 retains the inventory, §9 records dependency decisions, and §10 is the authoritative remaining-evidence handoff. §11 is the binding minimal-delta classification, not approval to add schemas or infrastructure.  
**Baseline:** remote `main` verified 2026-12-04 at `43027339dce09ee95fa25a75882332219f82538c`. Proposed change slug `unified-admin-control-center`.  
**Skill:** `.agents/skills/hsk-ai-openspec-planning/SKILL.md`, project `openspec/config.yaml` (schema spec-driven). Node 22.16.0 meets requirement; no local repository checkout, no `openspec` or `graphify` executable; npm registry lookup failed `EAI_AGAIN`. Therefore no resolved CLI context, generated artifacts, strict validation, runtime/CI or production QA. This single document is preparation for the real CLI, NOT a handcrafted OpenSpec directory. No GitHub modifications.

## 1. Proposal / scope

Keep the existing standalone Admin PWA as one workspace, independent of Telegram for admin authorization and all general product operations. Every actual owner-operable existing function must be discoverable and have an explicit management classification, with multi-select platform controls where applicable. Admin can understand which accounts, surfaces, placements, channels and settings are affected before applying an operation. Preserve one canonical account, payment/access state, progress, rewards, partner balance, and existing security. Reuse domain services and existing UI, not a second admin or configuration engine.

OpenSpec is justified by cross-client contracts, admin auth, billing/media, data and delivery changes. It is not a replacement for current scoped handoffs. Authorities: `AGENTS.md`, `AI_RULES.md`, `PROJECT_MEMORY.md`, `NEXTATION.md`, `docs/admin-pwa/MCP_NEXT_CHAT_HANDOFF.md`, `BROWSER_UI_CONTRACT.md`, `MANAGEMENT_COMMANDS_CONTRACT.md`, `openspec/config.yaml`, `.agents/skills/hsk-ai-ui/SKILL.md`. Also use actual analytics/monitoring registry, payment, Smart Reminder, performance and localization handoffs; inspect active OpenSpec deltas before adding anything. Current source/test evidence takes precedence over outdated descriptions. No unrelated refactoring, new paid service, framework, CMS, general ops console, new product feature, publishing or migration of learner Telegram away from current flows. Desktop compatibility only (freeze); future native iOS only a future capability boundary, not scaffolding. Public site only relevant handoff/acquisition controls. Preserve Android Play policy; no bypass. Owner-approved intent: existing admin, no duplication, platform multiselect. Detailed choices below are proposed design defaults for owner review, not already enacted decisions.

## 2. Resolved design decisions (D01–D27)

### D01 — Scope vocabulary and capability

Separate learner surface (PWA browser/iPhone, Android Play, Android Direct, Telegram Mini App, Telegram Bot), OS/device, acquisition source, release channel, and delivery transport (Web Push, FCM, Telegram, existing in-app surface). PWA browser/iPhone is one surface until a verified capability requires split. Android parent is a selection shortcut for its two supported children, not another stored target. Telegram parent likewise expands to supported children. Telegram Bot is not a course-ad display surface unless actual code proves that capability. Desktop appears only where current compatible data/controls exist; no development. Unknown/unverified attribution remains unknown; no inference from a user agent, OS or untrusted query channel. Existing Android channel evidence and PWA auth surface must be audited; unsupported write is rejected, not faked. Keep one capability vocabulary by reusing existing contracts, not parallel catalogs. Public acquisition is not a learner delivery channel.

### D02 — Read context is not mutation scope

Persist permitted read context through same-session navigation/back. Explicit union multi-select one/many/all, no duplicate parent+child. Read selection `all` means all authorized supported known surfaces plus explicitly labelled unknown where the read metric permits; empty read selection shows no results, not a silent reset. Mutation `all` expands at prepare time to explicit currently eligible leaves, never an open wildcard. Excluded or unsupported leaves are visibly unavailable; direct API tampering returns denial/validation error. A write editor displays frozen selected scope and effective target; changing read context never changes an open draft. Scope reselect invalidates preview/proof. Empty mutation selection cannot save; to turn off all select supported scope then explicitly set OFF. Global/default and shared-account operations have distinct scope labels, never inferred from read filters.

### D03 — Effective settings and precedence

Only platform-capable controls get overrides. Hard platform/store/security policies and emergency disable win first. For normal settings: explicit platform override (ON/OFF or approved typed value) > global default. Effective availability also requires all independent domain gates (e.g. global placement policy AND per-creative availability AND valid version/capability). Global default OFF permits an explicit local ON only where domain policy allows; an emergency kill disables every affected leaf even if local ON. Never implement an unrestricted generic key/value editor. Reuse existing domain policy and setting storage; add only missing scoped fields/records with constraints after tracing actual models. Existing behavior is the migration baseline; no mass reset or implicit activation. Distinguish source default/override/policy block from final effective state in the UI.

### D04 — Batch changes, reset and new platforms

Global default change retains existing overrides, shows inheriting and unaffected counts. Explicit reset of selected override(s) restores inheritance; do not erase unselected overrides. Mixed batch values shown as mixed, with no change until a value is explicitly chosen. Compare server before/after and revisions; atomically apply a single domain mutation to its authorized target set or reject whole command. No partial setting write. New leaves do not inherit active historic creatives/campaigns or platform rollout access automatically; require explicit supported capability/onboarding and owner-reviewed migration. Shared account state remains canonical; new clients honoring existing shared rights are not treated as campaign activation. Existing eligible old leaves continue behavior unless separately changed.

### D05 — User filtering and counts

User directory must separate signup origin, installed/linked evidence, last observed foreground surface, active within chosen interval, and currently reachable channel. Default directory platform membership: evidence-backed observed or linked surface (explicitly labelled “known presence”, not active use or installation), with no activity time constraint unless one is chosen. Unknown provenance is a separate category; specific activity, acquisition, installation and reachability predicates must be explicitly selected and supported. See D22. Use canonical `users.id`, reuse `account_identity`, `admin_user_target`, `UserClientPresence`/device inventory. Selected leaves OR/union, segment predicates AND. Count distinct canonical accounts for total, overlapping platform counts explicitly non-additive; separate device/channel count. Unknown and missing telemetry visible, no guessed Play/Direct. Time window and freshness displayed. Use the same membership predicate in directory and campaign audience when identical filters selected; consent/reachability exclusions applied separately. No `telegram_id IS NULL` owner matching.

### D06 — Delivery destinations and dedupe

Distinguish matching audience from where to deliver. Default one logical message per account per campaign/reward; choose one allowed reachable transport. Reuse existing channel preference/eligibility/consent rules and existing delivery ledger; for a tie with no existing authoritative priority use explicitly reviewed deterministic preference: most recent verified foreground eligible destination, then existing native/PWA/Telegram priority where supported; unknown recency uses stable domain ordering documented in implementation. Do NOT replace Smart Reminder's distinct existing policy. Multiple destination deliveries require explicit existing-supported broadcast semantics, separate preview and distinct transport counts; no implicit fanout. No automatic fallback to unselected destination or after uncertain attempt. Fallback only before an attempt or confirmed no-effect, inside signed selected scope and disclosed at preview, subject to existing durable claim safeguards. Existing `notification_delivery_service.py:179–254` may enqueue PWA and also send Telegram: do not assume its default automatically satisfies selected-channel/dedupe contract; adapt the selected-scope path without changing unrelated notices. Telegram chat/media vs Mini App/PWA display and push are not interchangeable. Required transactional/security notices remain governed by their protected domain contracts.

### D07 — Scheduling and mutable audience

Keep existing reviewed outbound cap of 1000 accounts, private payload TTL one hour and current session-bound scheduling (maximum 30 min ahead and before session expiry; `pwa_campaign_schedule.py:35–38`); no new unattended long-running scheduler. Prepare freezes canonical IDs/digest, counts, eligibility predicate, locale content, destination candidates and revision; save rechecks exactly, mismatch rejects without consuming proof. At scheduled execution use only the frozen audience; never add newly eligible accounts. Recheck current consent, capability, block/deletion, scope, actor role/session, campaign status before claim. Remove/skip newly ineligible with reason; unknown attempt never retried; expired/revoked session pauses remaining work; signed resume selects pending only and respects existing expiry. A changed targeting edit requires new preview/signature, not a change to queued recipients. Long-lived legacy scheduling: preserve existing authorized legacy behavior until parity decision; no silent expansion of first-party session authority. If required for owner workflow, separate scoped security decision before allowing long-horizon scheduling. No newly added send-count or time-limit relaxation.

### D08 — Independent admin enrollment/recovery

Reuse current canonical account and verified WebAuthn session/step-up. Existing owner mapping seeded only from verified current allowlisted admin + verified account ownership; no email matching, synthetic Telegram IDs, public role creation or self-elevation. Owner enrolls a second independently controlled passkey (using existing verified registration semantics) before Telegram-independent cutover. Owner provisioning of other roles requires exact proof, current owner and explicit recipient canonical ID/role/scope. Do not remove the last owner or last trusted recovery path. Recovery when all passkeys lost: fail closed; operator-controlled existing deployment/DB maintenance procedure with independently verified owner, explicit approval and audited single-use bounded enrollment; never a public bypass, static recovery password or auto email recovery. Exact operational recovery procedure and dry-run must be approved before enabling independent auth; no invented secret or live credential. Telegram approval stays compatible optional, not required for independent owner login. Existing OAuth/MCP/read-only grants, step-up, cookies, CSRF/origin, fresh login, session revocation and all async workers must enforce current authority.

### D09 — Role/action matrix

Default deny. Start migration with verified current owner only; do not activate additional operators automatically. Proposed smallest roles below; permission checks apply at API, query/data projection, prepare, execute, worker claim, direct deep links, exports, and asset retrieval; menu hiding only UX. Scope per resource/action and authorized platform leaves where meaningful. Owner-only grants/role changes/recovery, deletion, shared policy/prices/commission/FX, destructive or irreversible operations, payout completion and high-risk approval unless explicitly delegated by owner through an approved contract. Finance may review/approve/reject normal payment under existing exact receipt guards; no unrestricted balance changes. Support sees only needed account/support data, not payment receipt/raw secrets. Marketing may draft and manage approved creatives/campaigns, send only explicitly granted scopes, no arbitrary monetary eligibility or reward amount changes; monetary discount publication Owner by default. Roles with unauthorized scopes cannot read aggregates leaking restricted data. MCP remains statistics-only and narrower than interactive permissions. Existing immutable hashes do not store private message bodies/receipt bytes. No new role assigned during planning. D26 narrows initial delivery to the existing verified Owner; the other role rows are a future default-deny authorization design boundary, not a requirement to implement a role-management suite, activate delegated operators or create their workflows now. Preserve the ability to add approved scoped grants without a second identity system.

| Action family | Owner | Marketing | Support | Finance |
|---|---|---|---|---|
| Permitted aggregate / own scoped reports | yes | marketing | support | finance |
| Account lookup/detail | yes | minimal audience preview | necessary support view | necessary billing view |
| Messages / ads / news draft and publish | yes | scoped grant | only support replies | no |
| Discount draft / financial eligibility & publication | yes | draft only | no | read financial effect only |
| Partner approval / commission / payout completion | yes | promotion/report only | no | read/reconcile, no completion by default |
| Payment review (exact receipt proof) | yes | no | no | explicit grant |
| Block/delete / grant or revoke Pro/Trial | yes | no | no | no |
| Shared configuration / roles / security | yes | no | no | no |

### D10 — Concurrent writers and compatibility

One authoritative setting/value and domain owner. Trace old Bot/Mini App/admin writers, new PWA APIs and async jobs; both write via same domain validation, revision/CAS and audit. Old clients read backwards-compatible projection; legacy mutation cannot bypass current permissions or silently remove overrides. Lock/compare current revision after waits; stale commands fail closed, UI rereads and requires new signed intent. Preserve unchanged fields, including hidden values; use existing transaction/advisory locks/guards. Where legacy cannot represent scoped changes, leave compatible read, limit unsafe mutation with clear redirect only after equivalent Admin PWA control is verified and owner-approved cutover. Do not introduce a shadow DB or dual mutable sources.

### D11 — Audit, correction and rollback semantics

Reuse existing command audit and domain revisions: canonical actor, action, target/scope, time, before/after hashes/revisions, outcome and correlation ID. Present permitted content-free history; historical Telegram IDs retained as provenance, no fake mapping. Safe setting restore is a new signed mutation using current revision and revalidated policy. If prior safe value was not retained in an existing approved store, no one-click restore; enter correct value explicitly, no new general snapshot store. Never rollback sent messages, historic payment, earned credit, access grant or immutable provider record by deleting evidence. Manual ledger correction uses existing service, audit and finance aggregates. For ambiguous HTTP/provider result reread current state, do not retry blindly or show success. Rollback of feature rollout stops new claims, retains records, keeps compatible old readers; additive schema and resumable backfill, no destructive downgrade on nonempty new data.

### D12 — Saved versus effective versus observed

Save means server committed and revision confirmed, not device applied or message delivered. Show effective rule source, configuration revision/update time and applicable capability. For affected clients distinguish pending refresh, last verified applied version, unavailable telemetry and provider outcome; never claim per-device ack without instrumentation. Use existing analytics/error registry and Inbox when needed; no new polling. Proposed acceptance for online compatible clients: next authoritative fetch/read or supported refresh applies latest server rule; no stale request bypasses policy. W0 measure cache TTL and fetch cadence and record exact feature-specific time bound before implementation; server deny effective immediately after commit for next fresh request, offline client status explicitly unknown. Do not promise remote real-time removal from offline device.

### D13 — Version/old clients and rollout

Audit actual PWA service-worker/cache/auth consumer and Android Play/Direct version/channel evidence; capability matrix per action identifies minimum compatible version only from real code/test evidence, not guessed numbers. Preserve existing paid access and learning/progress. Backward-compatible payload defaults reproduce existing behavior; server enforces security and monetary/display eligibility at authoritative fetch/checkout/receipt validation. Client-only presentation unsupported on older version remains explicitly unsupported, no misleading success. For unsafe legacy behavior use existing supported version policy only with separate approval; never force upgrade or enable release automatically. Rollout flags off by default, staging → test account allowlist → bounded rollout → owner approval. Preserve Desktop compatibility without new Desktop work.

### D14 — Discounts and money

Three distinct controls: offer visibility surface, notice delivery destinations, redemption eligibility in actual checkout. Default global redemption for existing canonical eligible offers; visibility changes never alter existing entitlement/price/committed reservation. Channel-specific redemption only for an existing business-approved offer type with server capability, signed price/currency/method/term/region/policy and exact preview. Owner-only monetary changes by default. Current paid users, repeat/quota, expiry, historical payments, QR and Lava semantics preserved; no new per-platform trial or reward balance. Preview shows price after discount, currency, plan, audience, where shown, where usable, excluded policy, existing reservation impact. Incompatible Play policies override all switches. Never expose external payment flows where prohibited.

### D15 — Media and receipts

Audit existing independent private asset/volume/object storage, audio and public creative storage. Reuse correct trust boundary; opaque owned asset reference, content hash, type/size/expiry and exact signed scope, existing quotas/retention; public creatives not equal private receipts. New receipt/QR/payout proof/media works with Telegram unavailable on supported independent clients. Legacy Telegram file IDs readable via existing adapter while available; migrate only needed verified historical assets with resumable idempotent copy, checksum/ownership/row-count verification and bounded cost; retain original reference and no destructive cleanup until separately approved. If unavailable explicitly show unavailable, do not fabricate preview or approve without existing proof. Avoid new bucket/server until reuse and resource measurements show necessity; no separate storage bill without owner approval.

### D16 — Navigation and discovery

Retain V10 seven routes, responsive sidebar/mobile tabs and existing Inbox. One searchable action catalog from actual permitted routes/actions; adapt legacy `admin.html:3200–3215` pattern, not new frontend library. Localized UZ/RU/TJ names/synonyms, section/group and target scope; desktop Ctrl/Command+K and one discoverable mobile entry. Never execute from search. D21 governs every changed UI surface and D22 governs context, filters and result consistency. Reuse existing navigation state and, if already available, recent permitted sections local to current admin/session without private account targets. Do not build favorites or a recent-items store in this change (D26). Proposed navigation target: from any main screen, search → select within two interactions after entry; common routes within three taps incl More, verify 10 representative flows mobile/desktop. Breadcrumb/context in existing header without extra toolbar. Sensitive state cleared on logout/session/role change; focus/keyboard/screen reader/back behavior follows current contract. No duplicate menu paths or buttons.

### D17 — One editor, exact preview and unsaved changes

Existing one-window interaction stays authoritative: no extra before/after modal, generic passkey button or bottom Cancel. Inline preview in original editor shows platform selection, audience predicate and unique count, overlapping channel counts, excluded/unreachable/unknown, content/locale/media/CTA, placement/destination, time, and effective policy. Setting preview shows changed and unchanged leaves, default vs override, monetary impact if applicable. Use existing prepare/execute exact proof; debounce/cancel stale preview reads, freeze fields during ceremony, bind actor/current permissions/sorted target set/audience digest/payload/media hash/revision/schedule. Native passkey immediately follows the contextual Send/Save action; if preview drift detected, show updated inline preview and require renewed intent, never silently sign broader scope. Unchanged Save disabled; X/swipe/back follows existing draft preservation; dirty draft kept in same-session bounded memory and ask discard only where loss unavoidable; no extra button. On cancellation preserve draft, confirmed success existing checkmark/auto-close ~2.5s, uncertain read-current only. One gesture = one level.

### D18 — Full control inventory; no blind toggles

Every actual legacy/current admin command, existing setting writer and product feature must have evidence and a classified disposition: existing usable, missing parity, shared/global, scope-capable, inherently platform-only, read-only, retired (owner-approved), or unsupported (reason). No undefined `other` bucket. Owner-operable adjustable options get a discoverable safe editor; invariant/security/secret/immutable curriculum/grade/financial truth are not arbitrary toggles. Inventory every feature, but not a new product control without existing capability or approved business requirement. Never treat missing source evidence as implementation gap or invent a function. W0 is a planning gate, not code implementation.

### D19 — Performance, resources and measurement

No new framework/dependency/service/DB/cache/worker by default; reuse existing storage, bounded fanout, indexed queries, pagination and current concurrency. Preserve existing 1000 audience bound, two worker slots, no DB connection across provider IO, current aggregate freshness, no new polling/scans, no hidden translation/AI costs. Proposed hard resource gate: zero new recurring service spend without explicit approval; W0 records current representative dataset, request count/p95, query plan, memory and storage baseline. For affected unchanged common operations target no additional round trips/N+1 and p95 no worse than baseline +10% under comparable staging conditions (proposal, not measured result). New preview/scope query must be bounded, indexed, timed out, observable; define numeric budget from measured baseline before implementation. Any justified deviation requires recorded owner decision. Reuse canonical UZ/RU/TJ catalog, analytics and monitoring impact with evidence; unavailable metrics never zero.

### D20 — Closure and dependencies

Plan is complete only when all action/setting rows have evidence, disposition, applicable leaf matrix, writer/readers, permission, failure/rollback and test anchors, no unmapped critical paths, existing active plans reconciled, and real CLI validates. Preserve A01–A46 and dependency refinements in §9; no numeric completeness claim. Unknown runtime evidence is a gate, not a made-up decision. Authoritative handoffs win over speculative defaults. W0 closes audit before affected implementation. Owner authorizes actual coding/release separately. Graphify is supplementary, use if available with HEAD freshness and source verification; manual grep/call-site review is valid substitute per AGENTS. No new parallel progress tracker.

### D21 — Mandatory Design System Compliance Contract

**Normative, not optional.** For each changed Admin PWA screen, drawer, reusable component or state, read `.agents/skills/hsk-ai-ui/SKILL.md`, its `references/README.md`, `PROFESSIONAL_FIRST_CONTRACT.md`, `APPROVED_DECISIONS.md`, `guidelines/hsk-ai-product-ux-contract.md`, then the relevant complete component/foundation/pattern guidelines. The corpus has 45 guideline pages: read applicable pages, not blindly all 45 for every screen. The Admin-specific `docs/admin-pwa/BROWSER_UI_CONTRACT.md` and `MANAGEMENT_COMMANDS_CONTRACT.md` remain binding. The learner design corpus is not a mandate to transplant learner chrome into the admin. Current source and tests establish shipped behavior; owner-approved specific admin rules win in their narrow scope. Security, accessibility, truthful data, payment and permissions are hard boundaries. Do not silently resolve a real authority conflict or import historical vendor assets.

- **Single existing design language:** retain V10 shell, component roles and navigation; use existing tokens/components or extend them once. Apply relevant layout families, 4-point spacing, consistent typography, semantic colors, borders, icon family, responsive geometry, tables/chart/controls, loading and focus rules. Avoid introducing a second CSS/token system or arbitrary duplicated components. Compare actual admin tokens and applicable guideline before changing them; document narrow deviations. Do not force learner-specific visual assets or fixed page heights. Keep contrast and keyboard/screen-reader semantics; verify applicable modes supported by the current app, not a new dark-mode project.
- **Minimal one-editor interaction:** no generic second confirmation screen, duplicate save/close/reset control, or redundant text. Preserve X, swipe/back, single contextual action and verified WebAuthn. Admin-specific one-line optional hint rule takes precedence over the learner two-line disclosure rule; essential scope, data freshness, price, recipients, errors and safety information must stay visible, never collapsed as optional copy. Changes requiring a new independent control need owner-approved purpose; reuse existing header/drawer and selection controls first.
- **Required states:** actual loading/progressive skeleton where appropriate, partial/unavailable/stale data, empty vs filtered-empty vs measured zero, error/retry, disabled/busy, mixed/override/blocked, draft, confirmed success and uncertain outcome. Reuse existing loading/feedback, never display success on unconfirmed write. UZ/RU/TJ canonical catalog (no inline parallel dictionary); long translations, focus, Escape/back, safe areas/keyboard, reduced motion and actual touch target sizes according to applicable guidelines. Validate mobile/tablet/desktop *admin browser* widths; no Desktop learner development. Use 320, 390, 768 and 1280 CSS px as proposed representative QA viewports, plus installed iPhone admin PWA and desktop keyboard interaction where affected; no forced layout redesign beyond scoped changes.
- **Enforced evidence:** W0 maps each planned changed screen/control to exact existing component, applicable guideline path/section, admin-specific contract, decision and intended test. W4 records actual before/after screenshots (synthetic data), state/locale/viewport matrix and focused WebKit/Chromium regression assertions. A visual screenshot cannot substitute for API, permission or data correctness. Existing V10 regression, shell, browser/UI cleanup/step-up tests are reuse anchors; verify actual files at HEAD. Every changed surface needs a review result or explicit reason not applicable. No unresolved material compliance defect at W5; no blanket waiver or claim of automatic full design compliance. Document `Design System Impact` in the same completion notes as analytics/monitoring, not a new parallel tracker. Add focused existing CI assertions where machine-checkable; human visual review remains mandatory, not falsely represented as an automated proof.

### D22 — Mandatory Unified Cross-Platform Filter Contract

**One semantics, not one universal query:** reuse one normalized scope vocabulary and filter interaction/predicate contract across existing applicable readers. Each domain retains its authoritative data grain, source, permitted scope and metric denominator. No parallel runtime catalog/query framework. At W0 record per reader the supported filter keys, evidence source, time anchor, grain, default, unsupported/unknown behavior, exact API/query/cache and tests. Use the skill's `guidelines/design-patterns/filter-and-sort.md`, `design-components/active-filters.md`, `clear-filter.md`, `checkbox-group.md`, `dropdown-select.md`, `search-field.md`, `date-filter.md`, `data-tables.md` and applicable chart/report guidelines. Keep D01–D07, D09, D12, D17 and existing analytics contracts authoritative.

1. **Selection:** one/many/all permitted supported leaves; Android and Telegram parents are shortcuts, not extra rows; selecting Android parent plus Play yields Play+Direct once, never three platforms. Canonicalize stable ordered unique leaf IDs server-side. Parent shows none/partial/all from children. Required read context is non-clearable by optional filter reset. Explicit read empty = no results; `all` is a distinct sentinel, not empty. Read all includes unknown only when metric and permission allow, with explicit unknown label. Unsupported selected leaves remain visibly unavailable; never silently widen/narrow or treat unsupported data as zero. Unknown is not a writable target. Mutation `all` resolves to exact authorized applicable leaves at prepare, and empty mutation selection is rejected. Never derive a write solely from viewing filters.
2. **Predicate logic:** OR within the same multiselect dimension (PWA OR Direct); AND across dimensions (platform AND plan/status AND supported level AND period AND search). Defaults and time anchors must be explicit per domain; omit an optional constraint only when its neutral state is selected. Reject invalid values/unsupported API combinations with explicit errors; no silent overall fallback. A directory predicate is based on canonical owner and labelled presence/activity/acquisition/reachability evidence, not arbitrary OS, Telegram link or unverified Android query value. Time interval, boundary/timezone and unknown semantics are defined by existing metric contract; no unapproved rewrite of historical measures. For membership queries use distinct `users.id`/EXISTS or equivalent; avoid multiplying rows by devices, identities or channels.
3. **Filter UI:** reuse header and filter bar; primary controls visible, advanced ones collapsed when applicable, no duplicate controls. Optional multiselect values have individual removable active chips (accessible remove label), one per value; optional status/level/date chips as applicable. Required context visibly shows selected leaves and is edited through its own selection control, not presented as a removable optional chip. Clear all optional filters clears all optional applied narrowing (including toggle, even if no chip), preserves search text, required platform/date scope and sort, and never resets a form or mutation draft. Clearing search is separate; removing one chip preserves all others. No clear button when no optional filters applied. An existing non-clearable date default remains unchanged. Use one Apply only if the existing control is explicitly staged; otherwise apply on change. Never add another confirmation for read-only filtering.
4. **Navigation and concurrency:** persist permitted read context across applicable pages/back during same admin session; retain page-specific search/optional filters on back, do not apply irrelevant filters on another page. Unsupported dimension: visibly label not applicable/unavailable, do not silently substitute overall. Reset sensitive context on logout/account/role change; no private cross-account cache. A read filter change resets pagination/cursor and starts a fresh request generation; preserve sort unless deliberately changed, cancel old requests when possible, and discard every stale response/error/export status from a superseded generation even if cancellation fails. Keep filtered rows, counts, charts, labels and export bound to their applied query generation; show old data only clearly marked stale for that previous scope, never as current scope. Loading and errors must not clear unrelated panels or trigger an unfiltered retry. Existing aggregate freshness and time windows remain honest.
5. **Read parity:** list/detail scope where applicable, total counts, cards, charts, report/export and campaign preview reuse the same normalized request and underlying predicate for the same metric/grain/snapshot. Filter before aggregation/pagination, never merely filter the loaded page. Rows/counts/export may differ only by explicitly declared pagination, snapshot time, grain, metric contract, eligibility or permission; label the difference. Export uses authorized exact filter/time/metric snapshot (or visibly explicit data timestamp); stale export never labelled current. Overlapping platform account counts not additive: account on PWA+Direct counts once in union, once under each applicable platform; transaction/event counts use their own verified event/source grain and distinct event/payment identity as applicable. Ratios recomputed from canonical deduplicated numerators and denominators, never average/sum platform rates. Shared metrics (e.g. global finance/AI cost where no attribution exists) remain explicitly global or unavailable in scoped reports, not allocated by guesses. Unknown/missing, zero, no result and not instrumented remain different. Reuse current statistics/export/MCP authority; MCP stays read-only, do not expose private targeting or add write paths.
6. **Per-domain coverage:** directory (signup/known presence/last foreground/activity/reachable separate), analytics (verified source/denominator), feedback/Inbox (real source/platform/version and permission; existing no-extra-control boundary in §10.1), payment/partner reports (canonical payment or acquisition source, not device of owner), campaigns (audience predicate vs permitted delivery/display destinations), settings (shared vs scoped capability and effective values). Do not attach a meaningless platform filter to shared-only objects. Current supported read-only desktop data may remain visible under freeze; no new desktop feature or future iOS scaffolding. W0 determines applicable readers, not a promise every domain has every metric. Use directory membership predicate for equivalent campaign audience, then apply separate consent, reachability, role, capacity and domain rules. Preview shows unique eligible accounts, overlaps, excluded/unknown/unreachable and exact destination list; frozen signed scope and scheduler/recheck semantics remain D06/D07/D17.
7. **Authorization and performance:** enforce permission/surface restrictions and strict normalization server-side for reads, exports, previews and execution; client controls are not authority. Cache keys include relevant normalized scope, predicate, time, metric version, permissions and existing owner isolation. Bound inputs, page size, queries and export using existing contract; use indexes/pagination and measured baseline D19; no new polling, scans or unapproved dependency. Preserve existing legacy single-platform requests through reviewed compatibility parsing; no broadened default for old writers. W0 resolves actual provenance and unsupported evidence before implementation. Never replace existing Smart Reminder policy, shared entitlement/payment rules or experiment assignment to achieve filter symmetry.

**Required test fixtures:** canonical accounts A (PWA+Direct), B (Play only), C (PWA only), D (unknown), E (PWA+Direct but restricted role/audience), each with explicit test timestamps, plan/status and observed/linked provenance. For an authorized unrestricted fixture containing A–D, PWA+Direct known-presence returns A,C once each (2 unique; PWA=2, Direct=1), Play only B (1), all with permitted unknown A–D (4); explicit empty 0. E is a separate restricted-access fixture and must never leak through a count, chart, search, export or preview. Pro/level/search/period AND filters use explicitly seeded values; compare computed expected IDs not only totals. Add linked-but-not-active, stale/missing evidence, unknown Play/Direct, identical account across several devices, different verified event/payment sources, unsupported scope and invalid values. Assert export/summary/detail parity for the same contract; compare weighted ratios and dedupe. Test parent/child permutations for all supported leaves; at least all 32 subsets for the five named learner leaves including empty, plus all sentinel and unknown cases, with role/capability restrictions. Test late responses out of order, back/navigation, chip removal, optional clear, stale export and cancelled/changed preview. Existing `tests/test_admin_pwa_platform_scope.py`, `test_admin_pwa_read.py`, `test_admin_pwa_statistics_export.py`, `test_user_device_inventory_service.py`, `test_admin_pwa_outbound.py`, `test_admin_pwa_inbox_filters.py` and actual browser suites are anchors, not evidence of new tests passing.

### D23 — Mandatory unified messaging, targeting and profile contact contract

**User intent:** one existing Messages workspace and the same editor from a learner profile. Every supported active app must be independently targetable and multiple/all selected together; a native-only/PWA-only learner must not require a Telegram identity. “All apps” means every selected, authorized, technically eligible destination, not guaranteed push display on every device. Desktop stays frozen; native iOS is future-only. This is a proposed mandatory implementation delta, not a claim of deployed behavior. D01–D07, D09, D11–D17, D21–D22 remain binding; protected transactional/Smart Reminder/monitoring paths are not replaced.

**Current evidence, pinned main `43027339dce09ee95fa25a75882332219f82538c`:**
- `app/admin_api/pwa_outbound.py:45–176` already has direct/broadcast/test, strict UZ/RU/TJ text (2–3500 UTF-16 units), 11 filter dimensions, canonical target ID, bounded 1000-account audience and signed hash/count. `_deliverable` at 141 requires positive Telegram ID; recipient snapshot at 135–165 binds Telegram and account state but no explicit surface/transport. Native-only direct recipients are rejected today (`tests/test_admin_pwa_outbound.py:108–120`).
- `app/static/admin-pwa/app.js:1216,1348–1363,2104–2105,3704` already has profile direct-message action and shared editor; direct copy is currently repeated across three locale fields, broadcast keeps separate locale drafts. `:1801–1811` already renders count, filter summary and copy preview. Extend rather than duplicate. Existing `users/search` segment schema (`pwa_read.py:63–85`) does not provide platform filtering.
- `notification_delivery_service.py:179–343` can enqueue PWA and send Telegram/Android in the same logical path. `learner_pwa_push.py:162–181,379–395,555+` uses account-bound subscriptions and notice source IDs; `app/api/android_push.py:158–182` provides notice retrieval/ack. `learner_inbox_service.py:15–34` queries account notice rows by owner and currently has no destination filter; `account_notice_delivery.py:21–35` contains existing title/body/action/status. `learner_pwa_push_copy.py:47–68,122+` bounds/normalizes preview text. W0 must trace all actual inbox/API/push readers and writers, copy projection and supported keys, expiry/deletion and Android build provenance before choosing minimal schema/adapter changes. No global change to shared notices or claim that an existing push capability equals generic admin-message support.

1. **Entry points and direct contact.** Keep Marketing → Messages → New message and profile header/action area → Send message (relocate existing overflow action per D24, not duplicate), plus self-test in the same editor. A profile-originated draft is locked to the exact server-resolved `users.id` and displays name/ID, account language, verified known surfaces and reachable/unavailable channel status; no broadcast recipient fields, no retarget on list/back/scope change, no identity inferred from name, username or Telegram absence. Open the same editor without a second chat system, return to the same profile/filter/scroll on close. Provide authorized contact via selected existing app channel, even without Telegram; an optional verified Telegram contact/link is shown only if already supported and access/consent permit, never as a required route. Do not fabricate an external handle or expose phone/token. Show bounded recent outbound delivery status for this account via existing jobs/recipient metadata where still retained; no permanent private-text archive. If the learner can reply via existing support/Inbox, link the verified same-account thread and reply using its existing ownership rules. If reply is not implemented on a destination, label as one-way; two-way chat/live messenger is not implied or newly built. Do not send to blocked/deleted accounts or unauthorized targets; no bypass via profile, test, direct API or old legacy sender.
2. **Message composition.** One editor with mode (broadcast/test or locked profile recipient), explicit destination scope, language tab/selector, message text, optional supported title, then audience filters and inline preview. Reuse existing text editor and canonical localization (UZ/RU/TJ); broadcast requires reviewed nonblank copy for every selected recipient language, show missing copy and prevent send. Direct uses one exact operator-entered text in the recipient's verified language, allow deliberate alternate language with preview; existing server three-locale compatibility may repeat identical reviewed copy without pretending translation. No automatic translation, extra AI call, hidden generated text or silent fallback to a different language; unknown locale handled by explicit reviewed existing fallback or excluded with reason. Keep 2–3500 UTF-16 text bound, exact escaped copy and current native/PWA title/notification bounds; if title unsupported on TG, render reviewed combined/plain variant and bind hash. Long push shows truthful truncated preview and opens the authorized full notice on existing inbox only where supported; no sensitive message in lock-screen push by default (use generic localized notification for private direct/support content). No arbitrary HTML, unsafe URLs, raw identity/token, or payment bypass. Optional image/video/button only where existing validated campaign asset and supported safe rendering can be reused, explicitly preview each destination; unsupported payload cannot silently be dropped or sent as blank; allow text-only revision instead. Baseline direct/broadcast remains text-first, not a new media editor; do not block basic delivery on new media capability.
3. **Audience filters (broadcast only).** Reuse all current `MessageFilters` fields: `languages`, `status`, `track`, `level`, `mode`, `payment_status`, `payment_method`, `plan`, `discount`, `course_promo`, `activity`. Keep exact existing enum/predicate meanings; `active` is existing entitlement-status predicate, not guessed from a payment. Include currently verified term/method enum additions only after tracing current payment catalog (no fabricated filters). Extend with D05/D22 surface membership (known presence / signup source / activity within interval / last foreground / reachable as explicit separate predicates), verified Play/Direct, optional supported app-version, country/region only if server-owned source and policy allow, verified blocked/unreachable exclusion. Important primary filters: target platforms, language, Free/Trial/Pro/Expired and activity. Secondary course HSK 2.0/3.0, level, mode, payment status/method/plan, discount/promo and verified additional criteria collapsed in existing filter control. OR within multiselect; AND across dimensions; canonical union dedupe, permission/consent intersect separately. Empty optional filter = no narrowing; required mutation target cannot be empty. D22 removable chips, clear optional filters preserves target selection, editor text, language and scope. Missing/unsupported filters explicitly unavailable, never approximate, never load/filter only a paginated list. Directory uses matching predicate but delivery eligibility may reduce counts. No silent filter widening; zero eligible = disable Send; 1001+ = bounded rejection and explicit narrower audience (do not silently truncate or automatically split to evade cap).
4. **Destination selector (independent of audience).** Explicit multi-select all/one/many supported leaves: PWA browser/iPhone → existing account Inbox and Web Push where subscribed; Android Play / Direct → existing account Inbox and FCM with authenticated build/device capability; Telegram Bot → reachable verified bot chat; Telegram Mini App → current authenticated in-app notification surface only if verified, otherwise disabled with reason (Telegram Bot message is not proof of a Mini App delivery). No new fake transport. Select All resolves to supported authorized leaves at prepare, not to an open wildcard or unverified channel. Desktop freeze and future iOS excluded. For Android unknown-channel devices, never treat unknown as either selected child; shared Android both-channel mode may be enabled only if current capability and policy support unknown without bypass, disclosed explicitly, otherwise skip. Platform membership, app Inbox visibility and push transport are three distinct concepts. A scoped marketing notice stored in shared account Inbox must be visible only on selected authorized surfaces; scope enforcement on every read, detail and push route, including deep links and old clients, is required before enabling partial targeting. Preserve existing shared notices unchanged; no fake per-surface inbox count. If legacy clients cannot enforce scope, the new scoped message is not exposed to them until compatible capability is proven.
5. **Delivery policy, explicit modes.** Keep D06 default `once per account` using one allowed reachable destination; add deliberate `all selected apps` for this user requirement, one logical message ID and one intended notification per verified selected surface/transport (not one duplicate for every linked device); reuse bounded existing channel registry and choose one eligible endpoint per surface where possible. Explicitly show one canonical account count versus total intended surface/transport deliveries; same app Inbox + its push are one logical delivery, not two people. When Telegram Mini App and Bot share a transport, do not double-send chat; only independently verified in-app appearance is counted separately. When multiple devices/platforms overlap, stable endpoint selection and durable idempotency `(job_id, canonical_user_id, surface_or_transport_target)` or equivalent existing ledger constraint; do not add a second account notice or new queue solely for fanout. In all-selected mode, selected eligible destinations are intentional independent sends, not fallback after unknown; never expand scope for convenience. If only one device can be reached, show exactly that, not “all apps delivered.” No automatic fallback to excluded platform or after ambiguous provider effect; within once-mode pre-attempt/confirmed-no-effect fallback only as D06. Existing push consent, categories, blocked account, store rules, active capability and revocation rechecked at claim; for marketing use applicable opt-out, do not reinterpret Smart consent as marketing opt-in. Missing permission does not authorize another unselected channel. Never send private message through a shared/foreign session or raw token supplied by admin.
6. **Preview, commit, schedule and readback.** Inline in the original editor (D17) show recipient account ID/name for direct or exact normalized audience for broadcast; unique matched / eligible / excluded / unknown counts, selected surfaces with per-channel eligible and overlap, selected once/all mode, locale-specific exact full text and real truncated push/Telegram rendering, optional assets/CTA, planned time/timezone, blocked reasons and whether in-app only vs push is available. Direct count is one or zero. Use one contextual Send and native passkey; no second confirmation window. Any copy, target, filters, delivery mode, locale, asset, schedule or eligibility snapshot change invalidates preview/proof; reprepare and explicitly review. Sign compact hash of canonical audience and resolved destinations/allowed fallback, revision, content/variant hashes and actor permission, commit existing job/recipient claims before IO. Keep D07 1000 cap, one-hour private job payload TTL and 30-minute/live-session campaign window where current scheduling is supported; no extension of first-party authority or new unattended scheduler. Immediate send default; scheduling only through existing supported session-bound path once verified for the message type. Newly eligible users never enter frozen job; skip ineligible/deleted/revoked, cancel pending only, accepted/unknown not replayed, lost response reread; no automatic retry. For messages whose full content is legitimately kept in existing learner inbox, define existing owner/retention/account deletion rules separately from one-hour private outbound job copy; no extra retention or plaintext audit. Distinguish queued, skipped/reason, attempting, provider accepted (not delivered/read), app acknowledged only if verified, in-app available/seen only if actual evidence, failed/no-effect, uncertain, stopped, expired, removed. Per-destination and unique account counts reconcile; no invented delivery/read receipts. Admin sees results in existing job detail and permitted profile history. No global polling, no unbounded fanout or new paid provider.
7. **Mandatory implementation proof.** W0 map C07/C14/C20/C22 through profile and editor → exact API → `UserRepository` filter + authority → current job/recipient claims → account notice/learner inbox/FCM/Web Push/TG → client reads, ack, deep link and deletion/retention. Record per-surface capability, trusted source, policy, scope and positive/negative test, including real supported app/device evidence. Adapt existing adapters only; avoid duplicate message store, route family, campaign scheduler, preference system or support inbox. Preserve C07 test contracts (`test_admin_pwa_outbound.py`, `e2e/admin_pwa_outbound_browser.py`), existing campaign/discount and native/PWA notice tests; add scope/ownership/locale/delivery mode regressions and cross-platform user deletion. Actual app provider delivery verified with authorized test accounts, not by sending to customers. UZ/RU/TJ, mobile/desktop Admin PWA design rules, analytics/monitoring privacy and performance gates apply. No role elevation: Marketing/Support direct and broadcast rights separately enforced by approved D09 matrix; direct support message does not imply bulk marketing permission.

### D24 — Mandatory universal, minimal Admin UX and operator journey contract

Apply D21 and D22 to the existing V10 workspace, not a redesign or second navigation system. Preserve the binding Admin PWA one-editor, X/swipe, contextual action and native Passkey rules. The following workflows are mandatory acceptance targets, not implemented features. Retain all existing supported functions; reveal advanced controls progressively rather than deleting them. Use one reusable pattern only where the same purpose and state genuinely recur.

1. **Shared shell and contextual state.** Keep the seven existing routes, responsive navigation and one searchable action catalog (D16). A persistent permitted read-platform context is visible where relevant; shared-account/global screens explicitly say shared/global, rather than presenting a fake platform filter. Do not repeat the same platform selector in header and list. An editor's independently selected write scope and a message's audience membership and delivery destination are distinct and visibly named; read selection never silently retargets writes. Keep search, optional filters, sort, scroll/row anchor and current route across detail/back in the same authenticated session; refresh authoritative results on return, retaining a nearby valid anchor if the row disappeared. Clear sensitive state on logout, role/account change or session expiry. No redundant buttons, competing headers, new dashboard, or mandatory identical page anatomy.
2. **Messages — broadcast and test.** Marketing → Messages → New message uses the existing editor. Primary audience controls: membership platform, language, subscription state, activity; remaining supported D23 criteria in a single advanced filter disclosure. Keep active optional constraints visible/removable even when collapsed. Keep “Who?” separate from “Where?”; defaults may be suggested from permitted context but mutation destinations must be explicit and reviewed. For one eligible delivery target hide the redundant delivery-mode selector (resolve to the equivalent single destination, not a different signed command). For multiple destinations show once-per-account default versus explicit all-selected mode. Use one inline preview and one Send + native Passkey, not a second confirmation page. Show unique matched and eligible accounts, excluded/unknown reasons, intended delivery counts separately; after commit distinguish queued, confirmed provider acceptance, unknown, skipped, expired and verified read evidence (D23/D25). Reuse previous retained authorized job's filter metadata via one contextual reuse action only if the existing history can support it and it reduces clicks; create a fresh unsigned draft, not a copy of prior approval, target list or text. Re-normalize against current capabilities/permissions and calculate new preview. No permanent preset store or extension to private payload retention solely for this convenience; mark unavailable when history expires. Existing 1000 cap and authorization are unchanged.
3. **Payments.** Existing Inbox or Payments pending list → same payment detail/receipt → explicit approve or reject → Passkey → authoritative financial result. Present canonical account ID, payment ID, actual method/source, amount/currency, plan, discount and protected receipt; no default decision. Rejection reason is shown/required only for explicit rejection, using the existing editor (no extra confirmation screen, no redundant Save or generic Passkey control). Preserve the distinct approve and reject decisions and verified-receipt gate. Re-read signed snapshot before mutation. After confirmed result return to previous list/filter/anchor or originating profile/Inbox; refresh pending totals. Separate approved/rejected financial status and notification status; delivery failure never reverses access or re-applies a payment. Provider-managed Lava state remains authoritative, not an arbitrary manual approve flow. Preserve one canonical Pro/financial ledger.
4. **Find user.** Users → search and filters → exact canonical profile; preserve existing ID/name/username semantics and show ID type unambiguously (numeric search is canonical account ID, not Telegram ID). When no match in current read scope, show an explicit option to search other authorized supported surfaces, preserving query and optional criteria; do not silently broaden results, expose excluded accounts/counts or bypass role restrictions. Distinguish genuinely empty results, unavailable attribution and read errors. Once a profile is open show one account and all permitted verified presence/availability details, not duplicate platform-specific profiles. Back restores query/filter/sort/list anchor. Late responses cannot replace newer results (D22).
5. **Disable a creative on selected platforms.** Marketing → existing course ads list → existing creative editor → choose applicable leaves → explicit OFF → inline affected/unaffected effective states → Save + Passkey. List shows compact effective status/mixed state, not duplicate action controls. Reuse one creative ID, assets, shared cap and history; hide unsupported leaves with reason, retain unchanged siblings and distinguish global disable, placement policy and per-creative scope. No misleading applied indicator for old/offline devices or unknown Play/Direct provenance. Server admission and view recording enforce the same scope; previously displayed media cannot be remotely recalled. D03/D04/D12/D13/D25 remain binding.
6. **Direct profile contact.** Move the existing authorized Send message action from profile overflow to a prominent profile header/action area; remove the old duplicate. Keep exact ID/name, known reachable channels and account language; default to verified recipient language with deliberate alternative if supported. Hide broadcast filters and reuse D23 editor, locked target and explicit destination. Return to same profile after cancellation or confirmed send, without losing directory context. Show permitted recent delivery history in existing profile section, with bounded retained metadata and existing support-thread link only where verified; no new chat system, archive or redundant contact buttons. If no channel is reachable, show why, never offer fake send. Role permissions apply to every path.
7. **Measurable operator acceptance.** Verify the five journeys above and five other representative existing high-frequency flows chosen from W0 evidence (D16); from each main route, common section discovery within three navigation taps including More, search entry then selection within two interactions, profile contact one action from visible profile. Count navigation actions separately from mandatory content entry, explicit target choices, receipt inspection and Passkey; no removal of security steps to meet a click target. Compare before/after route, taps, error recoverability, state restoration and task completion in supported narrow phone, tablet and desktop Admin PWA browsers with UZ/RU/TJ and keyboard/accessibility states per D21. Capture actual screen/trace evidence with synthetic or authorized staging accounts. Failed security, correctness or navigation regression blocks completion. No fabricated timings, new favorites or separate shortcut system in this change; any later measured need requires separate scope approval under D26.

**Evidence at pinned main:** `app/static/admin-pwa/app.js:583–604` (directory search/segment and payments list), `:1180–1221` (profile, direct action in overflow), `:1348–1363,1801–1811` (message editor and preview), `:1758–1797` (creative editor global status), `:2740–2823` (receipt load and decision, reject reason always visible, native Passkey/readback). `app/admin_api/pwa_read.py:240–253` (canonical ID/name/username search and pagination); `pwa_payment_review.py:29–81,134–185` (exact snapshot and atomic decision); `pwa_marketing.py:155–173,858–859` (global creative toggle). These are source observations, not measured usability results. D24 narrows D23 entry-point placement and visual presentation; no second editor or changes to business semantics.

### D25 — Mandatory failure recovery, concurrency and data integrity contract

Preserve the existing financial/authorization/outbox invariants. Apply to all materially changed admin flows, with category-specific retry/consent contracts; do not replace payment, Smart Reminder, operational alert or provider-managed checkout rules with marketing policy. Failure handling is part of normal operation, not a new admin section. Use existing DB/command audit, domain revisions, bounded workers and status readback; no second queue, recovery database, paid service or background retry engine.

1. **Connection loss and uncertain commit.** Distinguish definitely unsubmitted input, known server rejection, confirmed commit and unknown commit after submit. Before submission preserve same-session dirty non-secret draft in bounded memory, including filters, scope, locale, text and safe media staging reference; do not store raw receipts, proofs, tokens or private message text in persistent browser storage or service worker cache. After submission freeze the exact target and operation and preserve a minimal owner-bound correlation reference (reuse existing command/step-up/job identifiers and audit; W0 verify actual authorized lookup, add only minimal missing readback). On reconnect use authorized read-current/result lookup first; if commit proved, show actual result, not another Send/Save; if outcome still unknown, remain uncertain, no blind resubmit or auto-send. Fresh user intent, current preview and fresh proof only when authoritative evidence establishes no effect or a separately approved safe correction. A pre-submit network error/cancel preserves editor; session expiry/logout/role change clears protected local data and requires current authentication for readback. Do not guarantee restoration of private drafts after browser process death. Keep exact receipt/media hash gates. Provide one relevant retry/read-current action rather than a new modal. Existing `app.js:2300–2320` clears `managementDraft` on non-Passkey failure; close this gap without weakening rejection/replay safety.
2. **Concurrent admins and legacy writers.** Existing lock order, CAS and one-use signed mutation remain mandatory across new and old paths. Compare current domain revision and signed field/leaf set under lock after waiting; reject stale whole-command with 409 and no partial write/proof/side effect. Re-read latest state, preserve safe unsaved input, show conflicting fields and exact proposed change, require renewed preview/Passkey. No last-write-wins, silent merge, overwriting unselected leaves or stale JSON replacement. Disjoint PWA/Android changes may serialize or require fresh review; never erase a committed sibling. For same pending payment concurrent approve/approve, approve/reject or legacy bot/PWA race: one financial commit, one entitlement/partner effect and one notification outbox; loser sees authoritative outcome. Lock/proof expiry and revoked roles rechecked at final write/claim; no automatic retry after timeout. Existing PostgreSQL race tests are regression anchors, not proof for the new scope model.
3. **Partial message delivery and changed audience.** Use D23 frozen canonical recipients and intended destination claims, persist claim before external IO. At each pending claim re-evaluate all relevant signed broadcast predicates with the same shared directory/audience semantics (including subscription, activity interval/time anchor, language, track, level, payment and promo criteria), not only existing `recipient_hash`. Freeze absolute cohort/time bounds at prepare where applicable and recheck current membership/consent/capability without admitting newly matching users. Skip changed/ineligible/deleted/revoked targets with bounded reason; do not silently redirect. Keep a unique logical account and separate per-selected-destination claim/state; one shared inbox notice with scoped access, not duplicated content. Distinguish pending, attempting, provider accepted (not necessarily displayed/read), confirmed no effect, skipped, uncertain, stopped, expired, removed; verified client acknowledgment only when supported. Mixed channel outcomes remain mixed, not all-delivered. Reconcile original intended target count against current terminal/nonterminal/removed counts. Once mode never retries unknown or chooses fallback after unknown; all-selected mode can continue independently approved pending destinations, not repeat ambiguous ones. Signed resume only includes still-pending eligible claims; skip/reconcile uncertain without new attempt. Respect existing per-message 1000 account cap, bounded endpoints and provider-specific retry policy for unrelated existing transactional/operational push. Do not treat an exception-free return as provider acceptance without documented adapter acknowledgment. Existing `pwa_outbound.py:135–165,323–370` rechecks limited identity/hash and Telegram reachability for ordinary broadcast; filter drift (e.g. Free → Pro) needs full predicate check. Existing job complete means no pending recipients, not successful delivery.
4. **Restart and worker recovery.** Reuse current durable job/recipient rows, run-token fencing, short transactions, current two worker slots, one-hour private payload TTL and session-bound 30-minute scheduled campaign window. At restart distinguish committed ready/pending, running/attempting with unknown provider effect, finished and expired. Before any new claim verify current actor/grant/session, scope, consent, expiry and source state. Existing ready scheduled poller can resume eligible due ready jobs under current rules; ordinary immediate ready work or stale running work must be discoverable via authorized existing Messages/detail readback and require existing explicit run or fresh signed resume as applicable. Do not automatically replay interrupted calls or widen authority; fresh session requires fresh signed resume. Current two-minute stale signal is based on `started_at`, not proof worker is dead: W0 verify maximum batch duration/lease semantics and ensure safe takeover fencing; a late old worker cannot acquire a new target, overwrite a newer claim/outcome or cause duplicate side effects. An already in-flight call can finish; report it distinctly. Test process termination before transaction commit, after commit before claim, after claim before provider IO, during IO, after provider ACK before DB status, after terminal commit before HTTP reply; use controlled barriers and disposable staging DB/provider stubs. No restart of production or automatic scheduler expansion. Payment outbox pending/attempting recovery follows existing payment reconciliation contract; never reapply finance to restore a notice. At expiry purge private payload only under current retention policy, preserve permitted content-free audit evidence. No unbounded new scans/polling.
5. **Provider, media, cache and permission failures.** Telegram outage cannot block independent authorized PWA/native operations, but Telegram-only commands/legacy-only proofs clearly unavailable; do not pretend all apps reachable. FCM/Web Push failure cannot leak into an unselected channel. For R2/media outage preserve existing asset reference, fail closed for unverified receipt/proof, clean only newly staged unreferenced assets on failure (D15); retain existing Android manifest/fallback semantics in §10.2. DB outage/lock timeout cannot yield false success; use scoped error/retry and re-read. Revocation or account deletion stops future claims and clears unauthorized views; cannot retract already accepted delivery. After ad OFF commit, new authoritative fetch/record admission respects effective scope; no unsupported promise to erase offline/cached display, preserve honest historical view semantics. Invalidate/revision-fence relevant caches and show saved/effective/observed status (D12/D13). Existing transactional alerts, Smart Reminder and monitoring keep category-specific policy; no new blanket fallback change.
6. **Evidence and release gate.** W0 trace actual status, ownership, correlation/reconciliation lookup, transaction boundaries and retry semantics for each relevant command, including legacy and workers. W1–W4 add focused tests to existing modules; W5 run actual PostgreSQL race and controlled network/worker/provider fault tests plus Chromium/WebKit recovery journeys. Use deterministic fixtures and test-only endpoints or mocks, not production sends, restarts or actual money. Assert zero duplicate finance effects, zero unauthorized/new targets, no duplicate ambiguous delivery attempt, no stale write or lost sibling change, truthful UI state and unchanged applicable privacy/resource bounds. Record actual fault stage, durable rows/claims and results; no false passing assertion. Analytics/Monitoring Impact: reuse existing approved catalog/audit/metrics without text, raw tokens or sensitive payload logging; operator-facing failure reason codes bounded and localizable. No new alerts/monitoring service by default.

**Evidence at pinned main:** `app/admin_api/pwa_outbound.py:180–221` (owner-only readback, two-minute stale signal), `:222–273` (atomic proof/job and TTL), `:288–390` (claims, timeout, run token and bounded batches), `:448–494` (signed pending-only resume/close); `pwa_campaign_schedule.py:35–92` (ready scheduled poller, live session, two slots); `pwa_payment_review.py:134–185` (financial transaction); `pwa_payment_outbox.py:1–64` (durable pre-IO claim and uncertain reconciliation); `app/static/admin-pwa/app.js:2300–2320` (draft loss), `:2740–2823` (review and uncertain readback). Existing test anchors read, NOT executed: `tests/test_admin_pwa_outbound.py:73–95,131–154,164–200,226–239`, `test_admin_pwa_postgres.py:228–300,424+`, `test_admin_pwa_settings_postgres.py:99+,180+`, `test_admin_pwa_payment_review.py:275+,415–449`, `test_admin_pwa_campaigns.py:174–212,269+,340–397`, `test_admin_pwa_campaign_schedule.py:56+,86+,122+`, `test_admin_pwa_marketing.py:663+,712–748`, `test_admin_pwa_push_dispatch.py:196+` (existing admin push bounded retry is not marketing resend permission). No real network fault, DB race or restart was executed in this planning audit.

### D26 — Mandatory anti-overengineering / minimal-delta contract

The existing Admin PWA, canonical domain owners, proof/session model, scheduler, databases, analytics, storage and UI system remain the starting point. The 43 grouped controls have a reviewed reuse/extend/conditional-new classification in §11: R = reuse 16, E = extend 25, N? = 2 possible persistent-information gaps, not preapproved new tables. R may still require verified parity or a read projection; E may require additive fields, but neither label authorizes an unnecessary new subsystem. D26 must be applied to each concrete changed artifact, not just its group. Functional, security, financial, accessibility, delivery and platform requirements in D01–D25 are not optional and may not be removed to reduce code.

**Mandatory artifact justification before implementation:** for every proposed new component, route/API, service, persistent field/table/index, job, dependency or infrastructure resource, attach to the existing W0 action ledger: user need and action ID; actual owning component/file@SHA; present behavior and evidence of the gap; reuse and extension alternatives; smallest safe delta; why a new artifact is unavoidable if proposed; concurrency/privacy/retention and compatibility impact; resource/cost evidence; test and rollback; approval where required. Missing evidence means unapproved, not permission to invent a solution. A narrow typed domain extension is preferred over a generic mutation endpoint, configuration engine, orchestration layer or cross-domain abstraction. Do not duplicate existing settings, identity, account state, campaign, payment or monitoring authority. If a safe extension cannot yet be proven, resolve it in W0; do not suppress a required function or promise fake parity.

**Conditional structural candidates only:** (1) Telegram-independent canonical admin membership/revocation authority, reusing User, session, passkeys and existing trusted enrollment; (2) per-destination durable claims and outcomes under the existing message job when existing ledgers cannot enforce scope, uniqueness, expiry, fencing and partial outcomes. Exact storage and migration choices require actual caller/schema review. Extend typed domain settings/creative records and verified private asset references first; no speculative new config or media tables. Use existing owner-bound read/prepare/save or the minimum narrow route when the actual contract cannot safely extend. Shared financial and learning rules remain shared; do not force distinct domains through a generic abstraction.

**Out of scope:** favorites, permanent templates/saved audiences, additional private-message archive or chat, separate role-management suite/activation, generic workflow or settings engine, new dashboard/framework/token system, parallel schedulers/queues, new Redis/server/database/storage provider, additional recurring spend, desktop learner changes or native iOS implementation. Existing same-session filter reuse and retained permitted history remain; do not increase retention, audience cap or authorization duration for convenience. Preserve current 1000-account and one-hour outbound limits and existing scoped scheduling. Keep direct/readback/consent/financial/Smart Reminder policies distinct. No new external service or recurring spend without separate owner approval.

**Enforcement:** W0 assigns justification/decision to each actual artifact; W1–W4 must conform to that reviewed ledger; W5 compares the final diff, migrations, dependency manifest, job registrations and resource changes with it and rejects unexplained additions. Reuse existing test infrastructure: 32 platform subsets are covered at pure scope-contract level with representative critical E2E journeys plus negative permissions/capability cases, not 32 duplicate full E2E suites for every screen. All prior acceptance requirements remain. No new CI framework solely for D26; use the existing review/CI process and evidence.

### D27 — One Admin PWA, two business contexts; NXT-018 Shop compatibility (owner decision 2026-12-05)

Current main NXT-018 binds Shop to this change (NEXTATION.md:204–213 at fb31766c). The owner chooses visibly distinct HSK AI and HSK AI SHOP workspace switches within the same Admin PWA, session, authorization, native Passkey, action catalog, UI components, source analytics and Marketing/Ads domain. HSK AI retains its seven routes. Shop exposes exactly four minimal business sections: Products; Batches; Finance; Demand & Recommendations. This is a business context, not a sixth client platform or alternative admin. Switching restores separate safe list/filter state, never silently retargets a pending mutation or shares stale data. No fake enabled controls before implementation. No independent app, RBAC, scheduler, ad pipeline, media service, analytics pipeline, cart, checkout, order/customer/delivery management, warehouse ERP or LakLak Seller statistics replica.

- Products: stable product identity, existing media/CTA reference, short label, listed price/currency, validated LakLak listing URL, eligible HSK levels, verified purchase region and active/available state with as-of time. One canonical product edit/activation/stop path in existing Marketing/Ads; Shop entry is a contextual view, not a second CRUD. Reuse CourseAdCreative, AdPlacementService and CourseAdService only where their real contract fits. A stable product may map to localized creatives without duplicating product facts. Unknown/stale price, region, link or availability means no recommendation under the approved policy. No scraping or assumed LakLak API.
- Batches: purchase lot/reference, receipt date, sellable received quantity, acquisition amount/currency, directly attributable additional cost (including transport only if incurred), documented exchange rate/date if needed, unit landed cost. Only necessary dated aggregate sold/returned/remaining quantity from verified seller summary or owner reconciliation for cost attribution and availability; no order or stock-movement ledger. Loss/damage where relevant; retain source/revision. Approve cost allocation and cost-of-sold-units method before use. Unknown lot reconciliation means unknown COGS.
- Finance: separate Shop costs/profit from HSK AI Pro/payment/partner accounting. Same product/lot or period and normalized currency. Actual sales/refunds/fees or net proceeds from verified seller aggregate; only minimum necessary inputs. No double deduction when already net. Landed unit cost = attributable acquisition plus additional cost divided by sellable units. Profit = realized net sales proceeds minus matched COGS minus attributable selling expenses not already deducted; margin = profit / net sales proceeds if positive. Label gross/net, estimate/realized, incomplete/unknown, pending settlement separately. Unsold batch cost is not sold COGS. No duplicate LakLak charts. Actual costs, supplier data, revenues and receipts are private, never public repo, learner events or logs.
- Demand & Recommendations: reuse canonical learner aggregate by eligible known purchase region and HSK level, approved impression/click instrumentation and product mapping where verified. Unique eligible learners, impressions, clicks, CTR with same cohort/window/definition. Verified attributed purchases only if trustworthy linkage exists; separately labeled manually reconciled total LakLak sales. No individual learner export or speculative matching. Prioritize next batch from actual demand, sell-through and margin only where known; clicks do not imply sales. No automatic procurement, AI API or fabricated forecast.
- Preserve every NXT-018 pilot constraint: PWA+Android only, voluntary card after successful lesson, known eligible region (not inferred from language), matching level and available product, default OFF/kill switch, 48h new-account exclusion, max 1 per canonical account/3 days and same product not repeated for 7 days, existing ad caps/cross-device dedupe, no mandatory video/timer/entitlement change, nonintrusive Pro, UZ/RU/TJ, timeout/error fail-closed without blocking lesson. Compare completion, D7 retention and Pro conversion to control with preapproved thresholds. No new Desktop/Bot-only scope.
- D26 applies to every additional field/route/index. Existing CourseAdCreative and CourseAdView at app/db/models/course_ad.py:10–107 on current main provide creatives/media/view facts, not verified physical-product lot costs or LakLak sales. Reuse those only for appropriate purpose. W0 must prove minimal typed product/lot/reconciliation persistence if existing suitable records cannot express required private facts; no preapproved table count, no accounting abuse of ad rows or subscription ledger. Existing authorization, revision/CAS, exact signed sensitive mutation, audit, media lifecycle and failure/readback apply. Use existing analytics and monitoring contracts; verify actual event availability before adding minimum event. No live integration or purchase until separately authorized.
- Scope boundary: merge the admin planning contract now; Shop pilot remains PLANNED and separately owner-authorized. Admin foundation may proceed only after its existing W0 gates. Implement the shared shell and compatible domain boundaries once; Shop tasks only when authorized, with a reconciled OpenSpec delta in the same execution sequence or linked Shop change with exclusive ownership of its own tasks. Do not duplicate implementation or block admin foundation on unavailable LakLak API. Recheck current main, NXT-018 and merge order before either implementation. Default OFF; rollback disables only Shop recommendations and retains private factual records; no lesson/access/financial rollback or deletion.

## 3. Acceptance scenarios (requirements for subsequent CLI specs)

| ID | Given / when | Required observable result |
|---|---|---|
| S01 | Owner with verified non-Telegram passkey; bot unavailable | Can login, use independent account operations/receipts/QR/support, no Telegram prerequisite; Telegram-only operations degraded explicitly; legacy file unavailable handled safely. |
| S02 | Unknown provider identity or revoked role/session | All relevant direct reads/writes/asset/worker/MCP paths fail closed; no self escalation or leaked data. Last owner protected; independent recovery dry-run evidenced. |
| S03 | Creative enabled PWA + Direct; edit Play only or disable Android parent | One creative ID/counters retained, only selected leaves change; excluded leaves never render/record eligible view, invalid/empty/tampered scope denied. |
| S04 | Mixed overrides, global default update, reset and emergency OFF | Unselected values preserved, inheritance correctly resolves, explicit reset only selected; emergency/policy wins; new surface not auto-enrolled. |
| S05 | Multi-platform account with overlapping devices and known/unknown attribution | Read union counts one account, overlapping subcounts labelled; signup/last-use/installed/reachable distinct; unsupported channel never guessed. |
| S06 | Message preview, audience changes before save, later consent revoked | Save drift rejected without proof consumption; after schedule only frozen eligible pending recipients; skip revoked, never add new; no excluded fallback/duplicate/unknown replay. |
| S07 | News/feedback campaign targeted version/surface | Only eligible destination, response attributed from trusted source/unknown, existing rewards once per canonical account; retain historical media. |
| S08 | Discount visible on PWA+Direct, Play excluded, existing paid/reserved offer | Display, notice and checkout separate; actual monetary authority unchanged unless signed approved explicit policy; no retroactive charge/rights change. |
| S09 | Old writer and new editor race on same setting | Stale CAS fails, no hidden overrides lost; re-prepare, no duplicate record, audit actor and scope. |
| S10 | Unsaved editor/back, stale preview, cancelled passkey, uncertain result | One editor; draft preserved, one level back, no unauthorized retarget/automatic retry; success only confirmed. |
| S11 | Legacy receipt/QR/proof, new independent upload and provider outage | Correct owner/hash binding, no public leak, no approval without verified proof; rollback retains original reference and financial truth. |
| S12 | Marketing/Support/Finance restricted role uses direct API and UI | Only explicit grant/resource/surface allowed; denied operations neither visible as usable nor executable; worker revocation enforced. |
| S13 | Old APK, offline PWA, updated supported client | Existing paid rights/progress retained; next authoritative supported fetch enforces new policy; unsupported/unknown status explicit, no false applied claim. |
| S14 | Representative 10 operator flows on desktop/mobile browser | Existing menu retained, search/keyboard/mobile entry works within proposed interaction targets, no extra redundant actions, UZ/RU/TJ and focus/back tested. |
| S15 | Existing legacy finance/partner/Trial/FX/media/release/ads controls | Each actual operation mapped to safe equivalent or approved exclusion, no regression in existing domain arithmetic/quotas/access. |
| S16 | Provider timeout, DB contention, aborted upload, restart | Bounded claims, no duplicated attempts, no connection across IO, safe cleanup/read-current; audit/monitoring and existing resource bounds. |
| S17 | Coverage matrix compared against route registration, writers, clients, tests | No unclassified reachable action or critical setting; justified exclusions, unsupported and unknown distinguished; all 46 existing evidence IDs accounted for, plus the dependency refinements in §9. |

| S18 | Every changed admin screen/component with applicable guideline and admin contract | D21 mapping, actual before/after state/viewport/locale evidence, no material unresolved design or accessibility failure; preserve one-editor WebAuthn and V10. |
| S19 | Five-leaf selection permutations, parent shortcuts, optional filter intersections, unknown and restricted accounts | D22 canonical OR/AND semantics, exact fixture IDs/counts, no leakage, no silent widening, supported/unsupported/unknown distinguished. |
| S20 | Directory/report/card/chart/export/preview for same normalized scope, grain and snapshot | Expected distinct IDs, totals, dedupe, correct weighted ratios, explicit metric/eligibility/snapshot differences; no client-page-only filtering. |
| S21 | Remove a chip, clear optional filters, change page/back, change session or request ordering | Context/search/sort preserved as specified; stale response discarded, cursor reset, no stale export or unintended mutation; correct loading/error/empty behavior. |
| S22 | Change read context during open editor, change target after preview, tamper scope/API | Frozen target remains independent, re-prepare exact signed scope on change, empty mutation rejected, unsupported or unauthorized leaf never affected. |
| S23 | Broadcast copy in UZ/RU/TJ, missing locale, text length/unsafe input, mixed-capability media | D23 exact locale rendering, no silent translation/fallback or truncation of full notice; supported variant previews, missing/unsupported blocked; one editor and signed exact copy. |
| S24 | Existing 11 filters + multi-platform membership, overlapping accounts, zero and over-1000 audience | D22/D23 same canonical predicate, independent destination eligibility, exact matched/eligible/excluded counts, no duplicate accounts, no silent broadening/truncation; reset retains text and target. |
| S25 | All-selected vs once-per-account on PWA-only, Play-only, Direct-only, TG-only and linked multi-device accounts | Selected reachable endpoints only; no duplicate shared inbox rows, no fanout to excluded/unknown, exact claims and per-surface counts; disabled consent/version skipped; actual provider acknowledgment distinguished from read. Telegram outage does not block eligible native/PWA paths. |
| S26 | Direct message opened from profile, switch list/scope, stale owner, absent Telegram, restricted role | Canonical recipient locked and visible, supported channel available without Telegram, no other recipient, no broadcast escalation, ownership/role checked server-side, same profile restored; existing support reply only where verified. |
| S27 | Push disabled/unsupported Mini App, scoped inbox reads, account switch and deep link, old app, copy/target drift, stop/timeout/restart | No false all-app delivery or cross-surface leak; no unselected fallback; no replay after uncertainty; pending-only stop and valid signed resume; privacy, deletion and existing transactional notice regressions; current provider/device QA recorded. |

| S28 | Broadcast Free users on PWA+Direct, reopen retained previous filters, change audience/destination | D24 one editor, four primary audience filters and optional disclosure, fresh audience/preview and proof, no prior authorization reuse; one/multiple target mode correct; counts distinguish unique and channel outcomes. |
| S29 | Pending manual payment from Inbox/list/profile, approve or reject after verified receipt | Exact account/amount/receipt, reason required only on reject, no preselected decision, one proof, finance and notification separate; back to originating context and refreshed authoritative status. |
| S30 | Search canonical ID/name/username, no match in selected platform, inspect detail and back | No hidden scope expansion; explicit authorized broaden search only, query/filter/sort/anchor retained, no leak or late response replacement; correct account only. |
| S31 | Disable a creative only on Direct while PWA/Play/Mini App remain eligible | Existing creative editor, one ID/media/cap, exact affected/unaffected effective state; server fetch/record scope and policy validated, historical data preserved, old/offline/unknown honest. |
| S32 | Profile contact from top action, native-only account, one reachable target, close/send and back | One visible authorized action, same editor, fixed recipient and verified language, no broadcast filter, no duplicate old action, return to same profile and directory state, bounded existing history. |
| S33 | Ten operator journeys on supported narrow/medium/desktop viewports, three locales, keyboard and touch | Actual before/after tap/route and state evidence meets D24 discovery targets, one editor and native Passkey, no redundant control or lost safe draft; design/accessibility checks pass. |
| S34 | Disconnect before submit, during Passkey, after server commit but before HTTP response | Safe same-session draft retained for pre-submit loss; unknown mutation frozen and authorized exact readback, no duplicate submission or invented success; expired session clears protected local data. |
| S35 | Concurrent same/disjoint platform edit, stale legacy writer and revoked/expired proof under lock | Atomic CAS/409, no overwrite of sibling or partial write, current state and conflict shown, fresh signed intent, denial on revoked/expired authority. |
| S36 | Two concurrent payment approvals or approve/reject, legacy vs PWA, notification failure or restart | Exactly one financial commit/entitlement/commission effect and outbox, unchanged money on uncertain delivery, authoritative reconciliation; no payment reapplication. |
| S37 | Partial multi-destination send, changed plan/filter/consent, stop/resume, newly eligible or deleted recipient | Frozen recipients/destinations, full predicate recheck, skip without expansion, separate counts, one logical message, pending-only safe resume, no repeat after ambiguous attempt, no unauthorized fallback. |
| S38 | Restart at each D25 claim/commit/provider boundary, stale worker and expiry, Telegram/FCM/Web Push/R2/DB failure, cache stale | Durable state restored or explicitly uncertain, valid session/role required for new claims, no replay of unknown or late stale worker effect, honest status and independent unaffected operation, preserved asset/financial state and TTL/audit; real fault-test evidence. |
| S39 | D26 artifact justification and full change-diff audit | Every added component/API/service/schema field/table/index/job/dependency/infra resource maps to an approved W0 action and evidence-backed minimality decision; R/E/N? classification reviewed; no unapproved duplicate authority, subsystem, deferred feature or recurring cost. Actual mandatory functionality, scope and safety remain intact; existing tests reused. |
| S40 | Conditional structural gaps and resource bounds | Prove why existing membership/authorization and destination ledgers cannot safely express the required independent authority or multi-destination outcomes before approving new storage. If extension suffices, no new table; if not, smallest typed addition only with migration/rollback, ownership, uniqueness, fencing, retention and actual tests. Existing 1000-account/one-hour bounds, shared settings/finance/learning invariants and independent private asset references preserved; no new queue, scheduler, vendor or blanket abstraction. |

| S41 | Two business contexts | One authenticated Admin PWA; HSK AI retains seven routes, SHOP four sections; permission-aware context switch retains safe state, no stale cross-context reads or retargeting, one Marketing/Ads mutation path. No placeholder readiness. |
| S42 | Minimal product and batch cost records | Verify unique product identity, valid link/availability and lot input, currency/date, sellable count, allocation and source/revision. Correct landed unit cost; unknown or stale source explicit, no replicated orders/warehouse or duplicate CRUD. |
| S43 | Finance and source reconciliation | Actual verified seller aggregate and same period/lot, matched COGS, refunds/fees deducted once, unsold cost excluded from sold COGS, unknown when missing; separate Shop and HSK AI financial facts; no buyer records or sensitive data leakage. |
| S44 | Demand signal and pilot safety | Eligible region/HSK cohort, comparable impressions/clicks, attributed sales only with verified linkage; separately labeled aggregate sales; existing NXT-018 caps, default OFF, kill switch, nonblocking lesson/Pro, old client and failure controls, preapproved control metrics. |

## 4. Work packages / ordered tasks (no checkboxes marked complete)

| Package | Depends on | Scope and tasks | Exit evidence |
|---|---|---|---|
| W0 — planning closure | none | Re-fetch branch; read complete authoritative docs and relevant code/tests; enumerate admin/legacy/current routes, UI actions, setting keys/writers, jobs, DB migrations, clients, feature registry. Reverse-map each writer/reader. Resolve conflicts with existing plans. Record capability and role/action matrix, data source/freshness, cache/latency/cost baseline and rollback. Add D21 screen/component guideline mapping, D22 per-reader filter/metric/snapshot/permission contract and D23 messaging endpoint/inbox/locale/delivery/profile ledger to existing inventory. Add D24 operator journey/state restoration and D25 failure/claim/readback/legacy concurrency evidence to the same action rows. Apply D26 and §11 to all proposed artifacts, prove minimal delta and resolve conditional storage choices before implementation; do not approve new resources by default. Use Graphify if available, manual otherwise. Verify production flag/config read-only only if authorized. | Evidence rows with no unresolved critical scope; exact tests, measured baseline, owner review of recovery/role/monetary decisions; actual CLI status/validation. |
| W1 — canonical authority | W0 + approved implementation | `pwa_sessions`, enrollment/grants, WebAuthn, step-up, `admin_access`, current legacy guards, actor models, push/campaign scheduler and MCP: additive compatible identity/authorization, current role checks, owner recovery. | S01/S02/S09/S12/S36/S38; migration/backfill, denial/CSRF/step-up/concurrency, owner recovery staging. |
| W2 — independent private media and finance | W1; parallel with W3 only on disjoint code | Existing receipt/QR/review, payment notify/outbox, partner payout, campaign media, audio and storage. Preserve financial contracts and independent loading. | S01/S08/S11/S15/S16/S29/S36/S38; PostgreSQL, exact proof, outage, retention/backfill/rollback. |
| W3 — scope resolution and delivery | W1; media-dependent parts after W2 | Extend existing per-domain settings/creative placement, canonical user/audience queries, notification delivery, campaign/news/discount/feedback and worker claims. Shared capability/target vocabulary, no parallel engine; migration and old readers. Implement D23 in existing outbound jobs and per-destination claims, with scoped inbox reads, consent, existing 11 filters and all-selected/once mode. Apply D25 full predicate recheck, durable destination claims, restart/readback and stale worker fencing; preserve unrelated retry policies. | S03–S09/S12/S13/S16/S19/S20/S22–S27/S31/S34–S38; scope/role matrix, native and PWA adapters, session-bound schedules, exact audience regression. |
| W4 — admin UX and existing control parity | W1; integrated write UI after W2/W3 APIs | Existing V10 nav, search, inline preview, role-aware discovery, platform multiselect and effective state. Migrate confirmed legacy-only controls, preserve shared global settings, support/inbox, analytics and release metadata. Can prepare navigation catalog after W0; no premature fake controls. Implement D21–D23 together using existing controls, request generation and context-safe reset; extend same message editor and locked profile contact entry, locale/target preview and result history. Apply D24 five journeys, advanced filter disclosure, profile action relocation, safe prior-filter reuse and return anchors; implement D25 safe draft preservation and explicit outcome readback. | S10/S13–S15/S17–S33/S35/S38; browser mobile/tablet/desktop, 10 flows, state/locale/viewport visual evidence, filter/response-race and export/preview parity, actual API rights, no duplicate controls. |
| W5 — staged release acceptance | W1–W4 | Focused CI + PostgreSQL/migration + WebKit/Chromium + physical Android Play/Direct and PWA, eligible Telegram flows, bot outage/recovery and provider QA with designated test accounts. Record actual design system/analytics/monitoring impact, performance baseline comparison and rollback rehearsal. D21–D26 failures block completion; run S28–S38 operator journeys and controlled fault/concurrency/restart tests; include actual authorized delivery and scoped inbox/device/identity acceptance, not just cosmetic review. Enforce D26 via S39–S40: compare actual diff/migrations/dependencies/jobs/resources against the justified inventory, reject unapproved additions or lost required capability. | All applicable S scenarios, mandatory CI and owner acceptance; no production activation or merge without existing Git policy. |

**Cross-package gate:** W1–W4 must reference the approved D26 artifact rows before creating or expanding any persistent structure, API, service, UI component, job or resource. W5 requires S39–S40 alongside all other applicable cases.

Risk-based existing test anchors (verify current HEAD and actual files at W0): `tests/test_admin_pwa_outbound.py` (tamper, expiry/revoke, uncertain, stop/resume, worker claim, purge); `tests/test_admin_pwa_payment_qr.py` (exact QR price, provider failure, compensation); existing admin session/step-up/WebAuthn/MCP, campaign, partner payout, legacy/entitlement, learning/analytics/monitoring tests discovered by route inventory; Android changed Kotlin must have corresponding tests, PWA navigation changes extend existing relevant e2e. Do not invent passing test results. If Graphify becomes available, check freshness against HEAD; no graph was available, exported or committed in this audit. Include `Analytics Impact` and `Monitoring Impact` in implementation notes with applicable registry/route/consumer evidence, plus localization and performance contracts. 

## 5. Scope inventory / coverage closure

Extend each relevant inventory row with D21 guideline/component, D22 filter key/grain/predicate/snapshot/permission/cache/consumer/test references, D24 operator entry/exit state and D25 failure/recovery/claim/concurrency contract (or justified not applicable). D26 extends the same inventory with owning artifact, reuse/extend/conditional-new decision, evidence of necessity, smallest delta, alternatives, resource effect, approval, rollback and test; no parallel inventory. Inventory row schema: stable action ID | UI/legacy path | actual API route | service/writer | repository/model/migration/config key | consumers/jobs | platform × capability status | shared vs scoped | role | current behavior & proposed change | test anchor | failure/rollback | evidence file:line@SHA | status. Use actual source, no speculative files. Every relevant admin API module (76 entries), legacy `admin.html` and 28 bot handlers, `app/main.py`, 34 API entries, 216 services, 76 DB models, 20 repositories, migration and client consumers classified as relevant or justified exclusion. 12,081 tree entries enumerated previously, not 12,081 source files audited. 22 admin docs and 11 static resources enumerated. No claim complete until reverse mapping and actual tests/CLI gates. The canonical registry below is a cross-check, not duplicate runtime registry.

### 5.1 Functional families
| Existing domain | Independent settings/filter to evaluate | Must remain shared or protected |
|---|---|---|
| User directory/profile | signup origin, active surface/time, device presence, Play/Direct when proven, linked/unlinked, platform filters, selected segment and target preview | one account, canonical identity, block/delete and purchased access |
| Direct messages / broadcast / profile contact | D23: same direct/broadcast/test editor, locked canonical profile target; 11 current filters plus evidence-backed surface predicates, language copy, explicit once/all-selected delivery, scoped Inbox/push, existing supported media/schedule, outcome and profile history | canonical recipient dedupe, consent, signed preview, bounded existing jobs, no extra chat/queue, immutable delivery evidence |
| In-course ads | per-creative scope plus global placement/client enable, type, placement, duration, language, scheduling if already supported, links, exposure counts | one creative ID/media, view validation and reward/limit rules |
| Campaign ads / app promo | target audience and display/delivery surface vs CTA destination; Play/Direct routing; pause individual campaign | existing campaign/asset IDs and quotas |
| Discount campaigns / personal discounts | promotion display scope, notice channels, offer eligibility only if business-approved; term/method/region/version when applicable | canonical reservation/quota/expiry, payment and entitlement authority |
| News / release feedback / rating | platform/version/feature audience, delivery scope, rating/comments/attachments, report filters, existing reward policy | canonical response/reward, verified response attribution |
| Partners/referral/creator program | promotion platform, referral source/landing, availability by surface, reports and existing management controls | one partner/account, attribution, commission and payout balance; Creator pilot remains existing separate plan |
| Notifications / Smart Reminder | category, eligible channels, platform preferences, templates, routing, rollout, diagnostics and existing cadence settings | account consent, local-day ledger, dedupe, quiet rules and existing Smart Reminder handoff |
| Support/Inbox/monitoring | source/platform/version filters, intake and reply channels, attachments, triage, admin push | incident evidence, access control, privacy, retention and nonblocking intake |
| Course/HSK/learning features | platform/version rollout or visibility for existing features: lesson, vocabulary/dictionary, grammar, quiz, review, adaptive learning, flashcards, streak/XP, widgets, AI chat/voice, exercises and onboarding as applicable | curriculum truth, grading, progress, rewards, purchased rights; no new learning features in this task |
| Limits/Trial/Free/Pro | feature availability and presentation per compatible surface; shared rule management | account quota, trial abuse prevention, subscription and entitlement invariants |
| Prices/checkout/QR/Lava/finance | permitted methods and checkout visibility by region/channel, verified catalog, receipt and reconciliation, reports | currency/price truth, payment state, refund/renewal rules and outstanding obligations |
| Release/download/update | Play vs Direct actual release metadata, update control, supported versions, PWA update and existing app-promo handoff | signing, distribution policy, explicit release approval; no automatic builds/publishing |
| Course audio/content/media | existing audio types and supported consumer visibility; asset availability | canonical curriculum/assets; do not build CMS unless proven necessary |
| Help/contact/video/localization | platform-appropriate destinations, UZ/RU/TJ content and enabled help features | shared localization source, safe links and accessibility |
| Analytics/exports | all supported platform/source/period filters, channel unknowns, platform control outcome attribution | canonical dedupe, metric definitions, freshness and privacy |
| Admin identity/MCP/roles | operator permissions, session/device management, scoped admin push | no platform override of authorization or security; MCP statistics-only |
| Public website and Telegram-only settings | relevant acquisition/download links, app promo and Telegram channel/membership configuration | no forced Telegram prerequisite for unrelated platforms, preserve existing legacy paths |

For each row record every current UI control, editor, endpoint, writer, stored rule/default, consuming client/route, legacy equivalent, existing test, unsupported reason and intended scope. Add rows for any unmapped feature, not merely the examples in this table. Do not create a toggle for a hypothetical feature, or expand Desktop development.

### 5.2 Canonical flow cross-check
This is a **planning coverage mapping**, not proof that controls, readers and tests are exhaustive or implemented. Preserve canonical registry, add no parallel runtime registry; use it as evidence source. For each row trace all entries/consumers and existing config keys, including server routes, PWA JS, Android UI/ViewModel and legacy Bot/Mini App as applicable.

| Registry flow | Required explicit inventory and classification |
|---|---|
| client_activity | identity, last foreground, device inventory/revocation, session and presence, unknown attribution |
| distribution_handoff | app promotion, download/redirect, install/source, Play vs Direct, update and supported version policies |
| onboarding_activation | Li/guest onboarding, level test, first lesson autostart, review-only, notification primer, activation tracking |
| course_track_selection | HSK 2.0/3.0 levels, access and one-time unlock, canonical progress |
| foundation | beginner foundation eligibility, entry/visibility and verified learning results |
| lessons | dialogue/vocab/grammar/exercises/quiz, audio, interactive cards, lesson completion and access |
| practice | word drills, ready phrases, dictionary/handwriting/saved words where applicable, existing availability and limits |
| assessments | placement/skip tests, results and grading rules; no platform-specific score manipulation |
| mistake_review | error collection, review and completion, no loss of history |
| adaptive_review | adaptive lesson/review settings and rollout, preserve current experiments |
| voice_practice | voice/translator, provider/model/availability, quotas and fallback; protect existing permissions |
| chat_ai | AI model/config, context, availability, rate limits/budgets, safe error handling |
| learning_rewards | XP, streak, leaderboard, challenges, goals, widgets and existing rewards; no duplicate or platform-separated balances |
| course_ads | per-creative scope, placement, exposure, skip, view counts, policy and reward |
| subscription_entries | paywall/offer display, entry point, sales experiments and attribution |
| checkout_payments | methods/regions/channel policy, QR/receipt, Lava, review/reconciliation and notifications |
| pwa_pro_checkout | PWA-specific offer/checkout visibility, progress and payment authority |
| notifications | direct/broadcast, campaign delivery, templates, consent, reminders, notification history, Admin Push |
| feedback | support/bug reports, release news/ratings, attachments, triage, response and reward |
| referrals | referral link/source, invite and partner program, signup bonus, commission, payout, attribution |
| desktop_client_sync | preserve existing shared compatibility; freeze, no new Desktop development |

Cross-cutting features to classify separately from flow IDs: account protection/deletion, localization UZ/RU/TJ, offline/cached UI, version-specific update policies, public landing/help contacts, monitoring incident lifecycle, finance/ledger, admin auth/role/recovery, statistics-only MCP, retention/cleanup and safe storage. These are not additional feature implementations. Use relevant current OpenSpec changes for coordination, not duplicated plans.

## 6. Evidence ledger — all 41 prior findings retained

Pinned baseline: https://github.com/akbarholturaev11-lang/HSK-AI-Bot/blob/43027339dce09ee95fa25a75882332219f82538c/ . Evidence below is prior source audit; some are confirmed gaps and others are scope-review anchors, not all proven missing functionality. Resolve conflict in favor of D01–D20 and current canonical contracts.

| Finding | Source / evidence | Required outcome |
|---|---|---|
| A01 / P0 | `app/admin_api/pwa_sessions.py:26-72`: actor requires Telegram ID, `_authorized_admin` reads `admin_id_list` on every session; `pwa_step_up.py:106` also uses it. | Canonical admin identity and current role authorization, independent of Telegram. Reuse sessions/passkeys and exact-operation WebAuthn; preserve revoke, blocked-state, CSRF/origin and fail-closed guards. |
| A02 / P0 | `pwa_approval.py:35-37,82-166`, `pwa_enrollment.py:141-165`, `pwa_bot_approval.py:56-128`; browser `app.js:158-159,1035-1045`: initial enrollment includes Telegram approval. | Reviewed non-Telegram enrollment/recovery with explicit trusted owner provisioning and verified passkey; never email matching or public self-elevation. Keep Telegram enrollment as optional compatible path until safe cutover. |
| A03 / P0 | `pwa_payment_receipts.py:26-32,67-72`; `pwa_payment_review.py:88-104`; `pwa_read.py:99,311`: receipt relies on `screenshot_file_id` and Bot API download. | Private provider-neutral receipt reference/loader; native/PWA receipt independently accepted and viewable; legacy Telegram reference still readable; maintain owner/revision/size/MIME and exact approval safeguards. |
| A04 / P0 | `pwa_payment_qr.py:277-314,360-380`: QR uploads to admin's Telegram chat and stores provider file ID; `tests/test_admin_pwa_payment_qr.py:97-126` explicitly covers that contract. | QR stored and loaded independently; maintain verified price/currency/campaign bindings and existing Telegram consumer fallback. Provider outage must not block PWA/Android QR replacement. |
| A05 / P1 | `pwa_outbound.py:135-168`: direct/broadcast eligibility requires positive `telegram_id`; test `test_admin_pwa_outbound.py:108-120` explicitly exercises native-target rejection and bounded audience. | Canonical audience and channel eligibility; direct message, broadcast and campaign delivery to supported Android/PWA/Telegram endpoints with dedupe, opt-in, platform policy and explicit delivery states. |
| A06 / P1 | `pwa_campaign_assets.py:47-54,83-129,230-237`: asset upload derives actor Telegram ID and requires provider file ID. `pwa_campaigns.py:338,470-486` binds provider media and legacy creator identity. | Reuse existing private media infrastructure after auditing capability; opaque owned media reference independent of Telegram; existing file IDs continue working. Preserve signed media hashes, quotas, expiry and bounded encode. |
| A07 / P1 | `pwa_discount_notices.py:33-82`: existing canonical target plus Android-enabled or Telegram reachability; no independent PWA reachability branch in this selector. | Reuse this notification domain and shared delivery instead of a parallel service. Audit PWA capability and Play restrictions before extending reachability; retain discount quotas/reservations and single-round dedupe. |
| A08 / P1 | `pwa_inbox.py:51-54,235+,315-329,434-452` includes platform filter, legacy release feedback/receipt references. `pwa_inbox_attachments.py:69,113,144-187` already has Android attachment and Telegram loader branches. Browser `app.js:256-263` feedback filter enumerates bot/release/Android. | Preserve existing unified Inbox/triage and diagnostics. Audit PWA feedback intake, reply ability, independent acceptance and attachment source. Use canonical support owner and platform provenance; notification failure must not lose accepted report. No speculative full ticket system. |
| A09 / P1 | `pwa_partners.py:85-106,206-212`, `pwa_payout_completion.py:76-98,117-143,191-203,280-287`: partner lookup, actor reservations, proof and payout notice include Telegram dependency. | Canonical partner/account/actor resolution and independent proof storage; do not change commission, payout amount or payment completion semantics. Existing partners/payout history retained. |
| A10 / P1 | `pwa_user_management.py:69-86,133-154`: canonical targets already exist, Telegram unblock notice and cache conditional, protected admins identified by Telegram allowlist. `pwa_access_grants.py:75-98` already uses canonical target. `pwa_read.py:240-299` canonical numeric search and account-based pagination already work. | Keep current operations; fill only proven gaps: canonical admin protection, cross-platform notification, account-linked devices/activity/lookup capabilities. No duplicate account list or entitlement service. |
| A11 / P1 | `pwa_analytics_platforms.py:21-86`: native inventory and platform-specific metrics; iPhone PWA card branch only for explicit iPhone filter in this function; Telegram foreground uses distinct source; `BROWSER_UI_CONTRACT.md:332-383` defines platform truth. | Verify end-to-end aggregator and browser coverage before declaring Overall broken. Ensure same metric definitions, canonical dedupe, platform attribution, channel/version evidence, clear unavailable/freshness. Preserve 24h aggregates; payment/account queues remain live. |
| A12 / P1 | `pwa_channels.py:45-93,209` Telegram channel config; `pwa_notifications.py:205`, `pwa_portfolio.py:129` writes legacy Telegram actor attribution. `pwa_settings.py:53-145` already supports payment details, AI, help, Android update and learning-loop settings. | Keep inherently Telegram-only configuration in clearly scoped platform settings; migrate cross-platform audit identity and review actual policy consumers. Avoid exposing raw secrets or adding arbitrary operations. |
| A13 | `app/bot/handlers/admin_android.py:199-249,351-466` | Inventory legacy APK upload/publish/preview/withdraw/update URL controls against existing Android release workflow, `app/api/android_update.py:33-96`, and Admin PWA Android update settings. One authoritative release record; independently manage existing supported release metadata/artifact references, preserve signing, Play/Direct distinction and explicit production release gates. Do not add binary build/publish automation without separate approval. |
| A14 | `app/bot/handlers/admin_audio.py:204-246,390-467` | Audit lesson-audio management parity and all audio consumers. Legacy upload stores Telegram `file_id`. If needed, reuse independent storage and existing audio metadata; retain existing course data, audio types and legacy references. Test all applicable clients; no duplicate audio catalog. |
| A15 | `app/services/admin_access.py:15-30`; `app/api/admin_entitlements.py:51-138`; `app/static/admin.html`; `app/bot/handlers/admin.py` | Canonical authority must extend to shared admin guards and existing command entry points, not only Admin PWA sessions. Map legacy trial-risk/revoke, ad placements and other controls against Admin PWA and preserve business behavior. Keep legacy fallback until parity and permission regression confirmed. |
| A16 | `app/admin_api/pwa_course_access.py:153`, `pwa_limits.py:156`, `pwa_subscription_prices.py:195`, `pwa_marketing.py:775-813`, `pwa_partner_payouts.py:92-93,164-167` | Explicit actor migration for course access, limits, prices, marketing creator/updater, payout claim/release/reject/deadline. Historical Telegram actor IDs remain historical; canonical actor attribution and reservations must work without synthetic IDs. Test concurrent edits and payout claims. |
| A17 | `app/admin_api/pwa_campaign_schedule.py:74`, `pwa_push_outbox.py:73-82`, `app/services/admin_pwa_push_dispatch.py:149-180` | Scheduled jobs and Admin Push recipient/authorization queries have direct Telegram allowlist dependencies. Include asynchronous execution, cancel/revoke, expiry, incident delivery and worker authorization in W1; a canonical admin gets eligible alerts without Telegram, revoked actor cannot execute old jobs. |
| A18 | `app/admin_api/pwa_mcp_oauth.py:265`, `pwa_mcp_resource.py:106`, `pwa_webauthn_login.py:183`, `pwa_enrollment_grants.py:105-118` | Explicitly verify MCP token issuance and resource authorization, existing grants/revocation, passkey login and one-time enrollment grants after canonical authority migration; retain statistics-only external MCP. |
| A19 | `app/services/support_contact_service.py:16-27`, `admin_notify_service.py:179-273,399+` | Support entry/contact remains Telegram-oriented in this helper; audit actual PWA/Android contact buttons, ticket/report pathways, operator replies, and payment/feedback notification fanout. Ensure independent accepted intake and operator visibility; provide an independent contact/reply path where existing channels cannot serve a non-Telegram user. |
| A20 | `app/services/payment_qr_code_service.py:57-92`, `pwa_inbox_triage.py:205-216`, `admin_payment_review_service.py:56-96`, `payment_notify_service.py:64-126` | Trace upstream QR repository, receipt-presence flags, triage eligibility, payment review and downstream payment notifications. Changing only the preview route is insufficient. Test pending/rejected/approved/manual/Lava/HSK3.0, receipt ownership, legacy references and notification failure; no financial write depends on notification success. |
| A21 | `app/services/notification_delivery_service.py:179-220,255-359`, `admin_broadcast_service.py:107-137,193-212` | Shared notification service already has PWA subscription lookup/enqueue. Reuse it; distinguish selector gap from transport absence. Include legacy broadcast compatibility, consent, per-account dedupe, unknown provider outcome, bounded fanout, delivery capability and Play-safe copy. No parallel push stack. |
| A22 | `app/services/account_identity.py:19-45`, `admin_user_target.py:10-37`, `pwa_analytics_learning.py:146-187`, `pwa_analytics_finance.py:64`, `pwa_analytics_freshness.py:71` | Audit legacy-to-canonical ownership joins and attribution, not mechanical replacement of every Telegram ID. Preserve correct fallback, unowned rows, dedupe, historical reporting, account deletion and privacy. Verify source-grain and freshness for every metric. |
| A23 | `app/admin_api/pwa_marketing.py:155-176,203-235`; `app/db/models/course_ad.py:58-63`; `app/services/course_ad_service.py:517-587` | Course-ad creation/editing has placements, language, type, global active state but no per-creative delivery platform scope. Add one shared creative's target/exclusion configuration, independently editable after creation; enforce in listing, detail, render and view receipt paths. `platform_links` is destination metadata, not an ad-display selector. |
| A24 | `app/services/ad_placement_service.py:55-66,94-110,157-168,286-303,350-361`; `app/api/miniapp_ads.py:35,109-112,164-168`; `app/api/android_features.py:763-834` | Existing placement rules already have client toggles (`miniapp/android/desktop`) and Android has channel ad-type policy. Reuse them; distinguish verified PWA from Telegram and Android Play from Direct wherever evidence permits. Avoid a second placement engine. Audit empty-list semantics (current rule treats empty as unrestricted); explicit none must never mean all. Preserve Play restrictions regardless of overrides. |
| A25 | `app/admin_api/pwa_outbound.py:59-89,141-168`; `app/repositories/user_repo.py:285-361`; `pwa_marketing.py:355-400` | Ordinary message and ad-campaign audience schemas lack target platform; Telegram eligibility still filters users. Distinguish audience membership from actual delivery channel; allow inclusion/exclusion and one account-level recipient by default. Preview exact audience, copy, destination and consent before signing. Recheck exclusions before send; never silently broaden or reroute excluded destinations. |
| A26 | `app/admin_api/pwa_campaigns.py:130-153`; `app/db/models/discount_campaign.py:24-41`; `app/services/discount_service.py:84-155,198-222` | Discount eligibility has status/language/level/personal/method/term but no explicit platform scope in these contracts. Separate promotion visibility, notice destinations and actual checkout eligibility. Default shared entitlement and quota across platforms; any approved channel-specific offer is server-enforced at checkout and respects Play/Lava policy, pending reservations, currency, expiry and already issued contracts. Never cancel paid access on another platform. |
| A27 | `app/admin_api/pwa_campaigns.py:84-107`; `app/db/models/release_feedback.py:13-42,63-81,102-126`; `app/static/admin-pwa/app.js:251-263` | Release feedback has feature/segment filters but not target surface in the campaign contract; response model has canonical user ID but no explicit response platform in inspected fields. Audit actual writers and adapters. Target update/news announcement by platform/version/feature, collect rating/comment/attachment with independently verified origin, allow cross-platform read/reply and distinguish unknown historical origin. Existing trial/discount reward is account-owned and issued at most once under existing policy. Do not duplicate campaign/history. |
| A28 | `app/admin_api/pwa_read.py:49-85,240-299`; `app/db/models/user_client_presence.py:21-48`; `app/services/user_device_inventory_service.py:19-24,137-188,277-298` | Stats has platform filter, user directory request has segment but no platform filter. Reuse canonical account, linked device and verified presence evidence. Distinguish registration source, current/last observed usage, installed/linked device and delivery reachability. Allow multi-platform users and unknown; overall count is deduplicated, platform counts can overlap. Do not infer Play/Direct from OS or spoofable query parameter. |
| A29 | `app/admin_api/pwa_notifications.py:47-87`; `app/services/notification_template_service.py:168-174,230-261`; shared `notification_delivery_service.py` | Notification enable/copy is currently keyed by template without per-platform fields in inspected editor. Add explicit allowed channel/feature controls where relevant, including existing reminders, payment notices, lesson/reward notices and campaigns; preserve consent, priority, quiet time, dedup and required transactional/security messages. Reuse the existing notification pipeline. |
| A30 | `app/admin_api/pwa_partners.py:37-71,85-106`; `app/db/models/partner.py:22-89`; `pwa_partner_payouts.py` | Review partner/referral source and destination separately, shared canonical link/attribution, applications, statuses, credits, payouts, referral landing/handoff and per-platform campaign availability. Permit platform-specific promotion/landing selection without duplicating partner balances or changing commission. Verify any missing platform filter/setting against UI and repository before implementation. |
| A31 | `app/admin_api/pwa_limits.py:38-69`; `pwa_hsk30_settings.py:64-83,191-192`; `pwa_settings.py:95-145`; `pwa_course_access.py:60-82`; `pwa_lava.py:68-84` | Existing editors are domain-specific and mostly shared. Inventory every setting and consumer, including global entitlement, limits/trial, HSK3.0, AI, learning loop, help, payment mode and region. Add platform enable/visibility overrides only for independently controllable features; shared account policy must stay global unless a separately approved business exception is necessary. No arbitrary env/secret editor. |
| A32 | `app/bot/handlers/admin_partner.py:663-795` exposes percentage/fixed commission mode, commission percentage/fixed USD, signup bonus, minimum payout, USD/TJS and USD/CNY rates. `app/admin_api/pwa_partners.py:37-74` accepts status read and approve/reject/block/unblock only. | Inventory all existing partner economic settings; expose safe canonical editors with exact signed before/after, no duplicate balance, preserve already earned credits, existing payout contracts and rounding. Channel scope applies to recruitment/promotion and attribution, not multiple partner balances. Verify no equivalent elsewhere before adding code. |
| A33 | `app/bot/handlers/admin.py:1396-1480` has automatic FX toggle and manual fallback rate by currency; `app/admin_api/pwa_subscription_prices.py:47-61,104-118` exposes amount/method/plan. | Audit existing subscription currency service and all regional/manual/Lava consumers; preserve auto/manual/fallback settings and displayed source/freshness. Never confuse subscription rates with partner rates, duplicate provider values, or retroactively recalculate payment history. |
| A34 | `app/bot/handlers/admin.py:1780-1863` edits manual portfolio entries; `app/admin_api/pwa_portfolio.py:104-140,165-171` prepares/saves a new manual entry. | Explicit parity decision for correction of manual income/expense type, amount, currency and note, using existing ledger service; immutable provider payments; signed revisions, audit and finance aggregates. Do not permit unrestricted edits or deletions of financial history. |
| A35 | `app/main.py:5547-5624` legacy notification media upload/clear; `app/services/notification_template_service.py:218-276` resolves and stores photo/video; `app/admin_api/pwa_notifications.py:58-87,104-116,240-245` edits enabled/text and returns media-presence, not media replacement. | Restore existing applicable media preview/replace/clear through safe independent UI; reuse storage and signed hashes, strict media bounds, current supported templates and text-only fallback where client cannot render media. No automatic change to Smart Reminder media policy. |
| A36 | `app/api/admin_entitlements.py:119-175` trial-risk report and explicit trial revoke; `app/admin_api/pwa_limits.py:38-69,89-100` handles global trial config and preserves unexposed rules. | Audit read-only risk signals and targeted revoke as separate privileged commands; never reset trial_used, revoke paid Pro, expose raw IP/device fingerprints or create per-platform trial resets. Explicitly classify AI budgets and unexposed existing rules, and only expose documented safe owner-operable settings. |
| A37 | `app/api/admin_entitlements.py:176-234` entitlement shadow report and rollout save. | Inventory all existing experiment/rollout controls, including entitlement shadow, course sales A/B, learning loop, adaptive learning and Smart Reminder. Keep current authoritative handoffs, assignment stability and kill switches. Expose only supported approved operational controls, otherwise documented read-only/retired/unsupported reason. Do not silently enable experiments. |
| A38 | `app/api/admin_entitlements.py:89-116` legacy ad placement editor; `app/services/ad_placement_service.py:94-111,208-249` has enabled, audience, daily cap, skip-after, clients; `app/admin_api/pwa_marketing.py:155-211,401` per-creative create/toggle/media schema. | Preserve the *global placement* editor (all five fields), independent *individual creative* targeting, and app promo target settings as distinct scopes. Audit content editing (title, link, duration, language, type) and existing limits before adding controls. Empty selected client scope must not normalize back to all/default. Server applies effective rules and counts safely. |
| A39 | `app/bot/handlers/admin_discount.py:758-999,1091,1352` supports start time, usage, quota, repeat, notification/media, edit and disable; `app/admin_api/pwa_campaigns.py:130-165` has create/send/state command variants. | Per-action parity for editable discount draft/live fields, start/expiry, audience, plan/method, quota/repeat, notice and QR/media. Use current canonical eligibility and signed revision; classify fields unsafe to edit after reservations/payments; keep payment commitments and already granted rights. A platform exposure switch is not a discount eligibility or money mutation. |
| A40 | `app/bot/handlers/admin_ads.py:717,861-918,1000-1068` send count, start/schedule, test/list/disable; `app/bot/handlers/release_feedback.py:821-866,941-1054` schedule/test/statistics/stop; `app/admin_api/pwa_campaigns.py:70-110,153-165` and existing outbound controls. | Match existing advertising and release campaign test send, target count/round limits, schedule, list, pause/stop, feedback results and reward configuration. Distinguish pending, already attempted, expired and unknown. Existing signed outbound stop/resume may cover part; trace before adding. Long-lived unattended legacy schedules must not bypass current session-bound security. Preserve existing rewards, one response/benefit, rating/comment/attachment semantics and platform attribution. |
| A41 | `docs/analytics/FEATURE_ANALYTICS_COVERAGE.json` has 21 canonical flow IDs; actual Android feature packages include dictionary, foundation, lesson, practice, rating/challenge, offline, feedback, profile/inbox, update, assistant, voice, onboarding, auth, hint and limit. | Classify each canonical flow and each concrete supported feature/setting against the matrix below; no vague “course features” umbrella. Add feature-specific safe visibility/rollout/controls only when actual capability and owner need justify it; shared truth remains server-owned. |

### External UX patterns (reference only)
| Reference repository | Pattern to evaluate | HSK AI disposition |
|---|---|---|
| [Refine](https://github.com/refinedev/refine) | Resource navigation, breadcrumb, permission-aware actions | Existing responsive navigation retained; adapt context and permissions. No framework migration. |
| [Kbar](https://github.com/timc1/kbar) | Searchable command palette | Adapt existing legacy search (`app/static/admin.html:3200-3215`), no mandatory library. |
| [PostHog](https://github.com/PostHog/posthog) | Persistent workspace context | Adapt for platform filters; never treat read context as authorization to mutate. |
| [Unleash](https://github.com/Unleash/unleash) | Environment-scoped controls | Adapt global default + supported platform override semantics using existing services. |
| [GrowthBook](https://github.com/growthbook/growthbook) | Targeting and rollout visibility | Reuse current experiment assignments/flags and expose effective state, not a new experimentation engine. |
| [Listmonk](https://github.com/knadh/listmonk) | Campaign preview and audience review | Extend existing audience-bound prepare/confirm flow. |
| [Novu](https://github.com/novuhq/novu) | Channel-aware delivery | Reuse current notification delivery service; no separate provider orchestration server. |

These are reference patterns, not approved dependencies or copied code. Verify specific upstream implementation and license if reuse beyond independently authored patterns is proposed. External applications were not installed or device-tested during this planning audit.

## 7. Real OpenSpec handoff / blockers

In the authenticated project checkout (not a synthetic root), perform:

```sh
node --version
openspec --version
openspec context --json
# only after correct root/context and confirming the change does not already exist:
openspec new change "unified-admin-control-center"
openspec status --change "unified-admin-control-center" --json
# for each actual artifact ID, in CLI-reported dependency order:
openspec instructions <artifact-id> --change "unified-admin-control-center" --json
# populate returned paths/templates only; use this document as planning input
openspec status --change "unified-admin-control-center" --json
openspec validate "unified-admin-control-center" --strict
```

If CLI missing, use documented official install only in allowed environment; no fake directory or context. If existing change, inspect it instead of creating again. Validate actual CLI flags via help if needed. Once generated, split this input into actual returned artifacts (proposal/specs/design/tasks and other artifacts only if schema instructs), refer to the evidence ledger without copying long historical handoffs. Close W0 gaps before calling the proposal ready. If Graphify unavailable, manual source dependency audit remains mandatory and sufficient under AGENTS; graph is never substitute for tests. No checkout/CLI installation possible in this environment (npm DNS failure); no repository writes, runtime changes or actual tests. Proposed role matrix, recovery approach, scheduling preservation and performance/UX targets are explicit decisions for owner review; only owner-approved activation/coding proceeds. No second status tracker after actual CLI change becomes canonical.


## 8. W0 source-to-control closure increment (2026-12-04, V7)

**Status: partial W0 evidence, not W0 signoff.** Remote main rechecked at `43027339dce09ee95fa25a75882332219f82538c`. Recursive Git tree response explicitly `truncated=false`. The existing V6 D01–D20 and A01–A41 are retained, not replaced. This section supersedes any less precise assumption about current platform attribution or ad admission. All paths below are relative to this pinned commit. Repository source was read through GitHub; local checkout, Graphify and OpenSpec remain unavailable (`node v22.16.0`, no CLI binaries, prior npm DNS failure). No tests executed, no production data accessed, no changes pushed. Counts are inventory counts, not a percentage of complete audit.

### 8.1 Current control-to-contract matrix

Notation: `A` = account/domain-global; `S` = surface-scoped only where supported; `T` = delivery transport scope (separate from audience); `R` = read/filter only; `P` = inherently platform-specific; `X` = compatibility/security boundary. API routes abbreviated after `/api/admin/v1/`; legacy paths remain explicit. Test filenames below were verified in the pinned tree; particular test behavior is asserted only where source was read (8.3). All rows are **source-traced or evidence-anchored planning rows**, not verified implementation of the proposed scope. Roles follow D09; every write requires existing signed command path except existing explicitly authorized non-step-up operations. Each row inherits D02/D10/D11/D17 failure/rollback contract: reject stale/unsupported scope, no effect on unselected settings, preserve old record, explicit reread; irreversible results never undone by deleting evidence.

| ID | Existing action and route / source anchor | Current scope → target disposition | Existing test anchor (under `tests/`) | Specific acceptance / risk |
|---|---|---|---|---|
| C01 | Login/session: `pwa_sessions.py:26–72`; approval/enrollment/Google/WebAuthn modules | X: Telegram allowlist → canonical admin authority, no platform scope | `test_admin_pwa_sessions.py`, `test_admin_pwa_identity_chain.py`, `test_admin_pwa_enrollment.py` | Owner passkey and recovery independent of bot; deny revoked actor |
| C02 | Step-up proof: `pwa_step_up.py`, transport, WebAuthn registration/login | X: exact signed scope, retain | `test_admin_pwa_step_up.py`, `test_admin_pwa_webauthn_login.py`, `test_admin_pwa_webauthn_registration.py` | Proof binds target set, revision, recipient and command; no replay |
| C03 | MCP grants/OAuth/resource/security modules | R/X: statistics only; no arbitrary admin mutation | `test_admin_pwa_mcp_oauth.py`, `test_admin_pwa_mcp_resource.py`, `test_admin_pwa_mcp_readonly.py` | Current role revoked → read denied; no new MCP write surface |
| C04 | `users/search`, `users/detail`, `users/payments` (`pwa_read.py:63–85,501–509`); `admin_user_target`, `user_device_inventory_service` | R: segments/query → union of evidence-backed surface filters | `test_admin_pwa_read.py`, `test_user_device_inventory_service.py` | Account counted once, installed vs last-active vs reachable separately |
| C05 | `users/prepare-management`, `users/manage` (`pwa_user_management.py:195–199`) | A: block/unblock/delete account, not independent platform blocks | `test_admin_pwa_user_management.py`, `test_admin_pwa_user_management_postgres.py` | Canonical protected admin, account deletion propagation, notice outcome separate |
| C06 | `users/prepare-access`, `users/grant-access` (`pwa_access_grants.py:157–161`) | A: manual paid access; no per-device Pro duplication | `test_admin_pwa_access_grants.py` | Shared entitlement and exact duration, no implicit unblock |
| C07 | `messages/read/prepare/save/run/stop/prepare-control/control` (`pwa_outbound.py:546–566`), `UserRepository.get_filtered_users` | S audience + T destination; direct/broadcast/self-test and stop/resume; D23 profile entry and once/all-selected modes, same editor | `test_admin_pwa_outbound.py`, `e2e/admin_pwa_outbound_browser.py` | Signed frozen audience, bounded 1000, only selected channels; scoped Inbox and per-target claims, no duplicate/unknown retry; S23–S27 |
| C08 | Campaign draft `marketing/*` (`pwa_marketing.py:355–400,976–1079`), campaign asset staging | S/T: language/track/level/active policy → platform selection, supported media | `test_admin_pwa_campaign_assets.py`, `test_admin_pwa_campaign_buttons.py`, `test_admin_pwa_marketing.py` | One creative/asset, content hash, CTA distinct from target; unselected destination never receives |
| C09 | Ad campaign send `campaigns/prepare/save` (`pwa_campaigns.py:70–83,647–655`); legacy `admin_ads.py:717,861–918,1000–1068` | S/T: test, count, schedule, disable parity | `test_admin_pwa_campaigns.py`, `test_admin_pwa_campaign_schedule.py` | No second legacy scheduler/round; pending-only cancellation |
| C10 | Course ad create/edit/delete/replace (`pwa_marketing.py:155–235`); `CourseAdCreative`; `CourseAdService` | S: per-creative scope, preserve one ID/media | `test_admin_pwa_marketing.py`, `test_course_ad_media.py`, `test_course_ad_photo_media.py` | No unrelated creative toggled; actual serve AND view admission checked |
| C11 | Global ad placement settings, legacy `/api/admin-miniapp/ad-placements[/save]` (`admin_entitlements.py:89–116`); `AdPlacementService:94–172,208–249` | S: existing placement policy plus distinct creative selection; explicit no-target | `test_ad_placement_service.py`, `test_course_ads_module.py` | Shared per-account local-day cap, paid policy; empty scoped list never broadens to default |
| C12 | App-install promo `marketing/*` `desktop_promo` (`pwa_marketing.py:109–154`); device inventory/app promo service | S/P: eligible target app distinct from display surface and CTA | `test_admin_pwa_marketing.py`, `test_user_device_inventory_service.py` | Keep Play URL validation, Direct fallback, current iOS handoff, suppression rules |
| C13 | Discount create/state/send (`pwa_campaigns.py:130–165`), `DiscountCampaign`, `DiscountService`; legacy edit | S/T + A: visibility, notice, redemption three separate fields; owner financial authority | `test_admin_pwa_campaigns.py`, `test_universal_personal_discounts.py`, `test_native_payment_discounts_finance.py` | No retroactive price/rights, exact QR, quota/repeat and paid exclusion |
| C14 | Discount notice adapter (`pwa_discount_notices.py`) → notification ledger/service | T: native/TG reachability and PWA eligibility trace | `test_admin_pwa_discount_notices.py` | Current silent Play ack, no unselected fallback, offer drift skip |
| C15 | News/release campaign (`pwa_campaigns.py:84–107`); `ReleaseFeedbackCampaign/Delivery/Response`; legacy `release_feedback.py:821–1054` | S/T: feature/version/language scope, test/stop, responses/reward | `test_admin_pwa_campaigns.py`, `test_bot_release_feedback_localization.py` | Canonical reward once, trusted response source or unknown; no fabricated rating |
| C16 | Partners approve/reject/block/unblock (`pwa_partners.py:37–74,255–261`), partner service | A; R source filters, T for status notices | `test_admin_pwa_partners.py`, `test_partner_payment_ownership.py` | Shared partner state and bonus once; stale status/notice proof rejected |
| C17 | Partner commission/fixed/bonus/minimum/rates: legacy `admin_partner.py:663–795` | A: owner-only existing finance settings; parity missing in partner command schema | `test_admin_pwa_partners.py` (approval baseline), `test_partner_payment_ownership.py` | Add focused rate/commission editor and old-vs-new race tests; historical credits frozen |
| C18 | Partner payout deadline/claim/release/reject `partner-payouts/read/prepare/save` | A: canonical reservation and money; no platform balances | `test_admin_pwa_partner_payouts.py` | Exact payout owner and deadline; protect reserved state |
| C19 | Payout upload/read/complete (`pwa_payout_completion.py:221,258,307–312`) | A/X: independent private proof and exact amount | `test_admin_pwa_payout_completion.py`, `e2e/admin_pwa_payout_browser.py` | No proof leak, cross-owner access, duplicate completion |
| C20 | Notification templates `notifications/read/prepare/save` (`pwa_notifications.py:47–87,240–245`); `NotificationTemplateService`; legacy media upload/clear | S/T for optional category/channel/copy/media; existing protected notice policies remain | `test_admin_pwa_notifications.py`, `test_admin_pwa_push.py` | Signed pause blocks claim; media revision invalidates old proof; no new template service |
| C21 | Smart Reminder control via same notice editor; `smart_reminder_*` services | A consent + T existing channel policy; rollout/diagnostic R | `test_smart_reminder_destination.py`, `test_smart_reminder_preferences.py`, `test_smart_reminder_rollout.py`, `test_smart_reminder_pwa.py` | No extra activation prompt, no second job/day, explicit OFF and quiet rules authoritative |
| C22 | Support feedback/detail/Inbox/unread (`pwa_read.py:513–525`), triage (`pwa_inbox_triage.py:313,338`), attachments | R/S source filters, T verified supported reply; canonical incident ownership | `test_admin_pwa_inbox_filters.py`, `test_admin_pwa_inbox_triage.py`, `test_admin_pwa_inbox_attachments.py`, `test_admin_pwa_native_reports.py` | PWA/Android source truthful, unknown labelled, independent report retained on TG outage |
| C23 | Admin Push `push/list/subscribe/revoke` (`pwa_push.py:235–243`) and dispatch/outbox | X: admin devices and current authority, not learner consent | `test_admin_pwa_push_dispatch.py`, `test_admin_pwa_push_outbox.py`, `test_admin_pwa_push_eligibility.py` | Revocation affects queued admin push, private data not leaked |
| C24 | `payments/list`, receipt `/payments/{payment_id}/receipt`, inspect/prepare/review | A: review and canonical ownership, independent media | `test_admin_pwa_receipts.py`, `test_admin_pwa_payment_review.py`, `test_admin_pwa_payment_review_transport.py` | Receipt hash and exact pending state, outage unavailable rather than approval |
| C25 | QR `payment-qr/read/prepare/media/save` (`pwa_payment_qr.py:411–419`) | A/P: method/term/amount/campaign scope; independent asset | `test_admin_pwa_payment_qr.py` | No cross-price QR, upload rollback, preserve old reference |
| C26 | `payment-deliveries/read/prepare/save` reconciliation | A/X: finance delivery status, not payment mutation | `test_admin_pwa_payment_reconciliation.py` | Never convert uncertainty into retry or change payment state |
| C27 | `subscription-prices/read/prepare/save`; legacy FX in `admin.py:1396–1480` | A: shared price/FX, P permitted method visibility only | `test_admin_pwa_subscription_prices.py` | Exact price/QR + currency; add auto/manual FX parity regression |
| C28 | `settings/*` payment details (`pwa_settings.py:57–70`) | A/P method/region and permitted checkout surface | `test_admin_pwa_settings.py`, `test_admin_pwa_settings_postgres.py` | No prohibited Play payment entry, no credential disclosure |
| C29 | `lava/read/catalog/prepare/save/prepare-action/action` (`pwa_lava.py:498–518`) | A/P: actual regional provider configuration and verified invoice; no arbitrary platform price | `test_admin_pwa_lava.py` | Preserve existing invoice and webhook, verified catalog/cache, no live charge as test |
| C30 | `portfolio/read/prepare/save`; legacy `admin.py:1780–1863` manual edit | A: ledger add/correction parity, immutable provider truth | `test_admin_pwa_portfolio.py` | No edit of provider transaction; signed correction history and aggregate reconciliation |
| C31 | `course-access/read/prepare/save` (`pwa_course_access.py:193–201`) | A: shared course access policy; S presentation only | `test_admin_pwa_course_access.py`, `test_admin_pwa_course_policy_transport.py` | No different purchased rights per platform; preserve expiry |
| C32 | `hsk30/read/analytics/prepare/save` (`pwa_hsk30_settings.py:231–243`) | A: HSK3 live levels and access/price; S compatibility rollout only | `test_admin_pwa_hsk30_settings.py`, `test_admin_pwa_hsk30_settings_locking.py` | Preserve one paid unlock and valid levels |
| C33 | `limits/read/prepare/save` (`pwa_limits.py:196–204`); legacy `/trial-risk`, `/trial/revoke` | A: shared quotas/trial; R risk; S only presentation/feature availability | `test_admin_pwa_limits.py`, `test_trial_risk_entry_points.py`, `test_trial_risk_service.py` | No trial regrant by platform switching; hidden budgets preserved |
| C34 | `marketing/*` sales experiment; `settings/*` learning loop; legacy `/entitlement-shadow[/rollout]` | A assignment/eligibility, S capability, R results | `test_admin_pwa_marketing.py`, `test_admin_pwa_settings.py`, `test_admin_pwa_analytics.py` | Existing cohorts not reset, legacy control parity, no duplicate experiment engine |
| C35 | `settings/*` AI model (`pwa_settings.py:71–94`) | A provider/model setting; S feature availability only if existing domain supports it | `test_admin_pwa_settings.py` | Existing budget/model rules; no arbitrary keys or new providers |
| C36 | `settings/*` Help/contact (`pwa_settings.py`); dedicated Help tutorials retired by owner | S where meaningful destination, locale; safe shared fallback | `test_admin_pwa_settings.py`, `test_help_video_retirement.py` | Keep normal support and known-409 contact re-review. Legacy tutorial lists stay empty, not setup/deletion requests. No Telegram prerequisite on independent surfaces. |
| C37 | `settings/*` Android update (`pwa_settings.py:129–133`), `/api/v3/android-update/*`; legacy bot APK release actions | P Android Play vs Direct and current release metadata; no automatic build/publish | `test_admin_pwa_settings.py`, `test_user_device_inventory_service.py` (inventory only) | W0 still trace release services/CI exact tests; no signing/distribution bypass |
| C38 | `channels/read/prepare/save` (`pwa_channels.py:249–255`) | P Telegram-only mandatory channel, not global | `test_admin_pwa_channels.py` | PWA/Android not silently gated; legacy behavior preserved |
| C39 | `statistics`, export and analytics transport (`pwa_read.py:493–497`) | R: distinct route-owned attribution; multiple surface union | `test_admin_pwa_platform_scope.py`, `test_admin_pwa_analytics.py`, `test_admin_pwa_statistics_export.py` | Shared revenue and unknown not copied into leaf; Desktop unavailable remains explicit |
| C40 | Manual aggregate refresh/R2/stats cache modules | R/X: current bounded refresh and freshness, no new polling | `test_admin_pwa_manual_aggregate_refresh.py`, `test_admin_pwa_daily_r2_cache.py`, `test_admin_pwa_report_freshness.py` | Preserve current refresh permission and stale/unknown status |
| C41 | Feedback analytics/cache and export (`pwa_feedback_analytics.py`) | R: platform/source/version, missing vs zero | `test_admin_pwa_feedback_analytics.py` | No fake response/source attribution; bounded export |
| C42 | Audio list legacy `app/main.py:5460–5485`, `admin_audio.py:390–467` upload | A curriculum asset, S playback capability; independent audio management | Existing audio-specific test paths not yet verified in this increment | W0 exact consumer/storage/test trace needed; no new CMS |
| C43 | Existing `app.js:166–188,921–927` navigation/legacy `admin.html:3200–3215` search | R/X: role-aware search and frozen mutation scope | `test_admin_pwa_v10_regression.py`, `test_admin_pwa_shell.py`, `e2e/admin_pwa_ui_cleanup_browser.py` | No second window; search never executes, draft preserved, UZ/RU/TJ |

### 8.2 Critical source corrections and requirements (A42–A46)

| New finding | Verified current source | Decision and acceptance requirement |
|---|---|---|
| A42 / P0 — empty scope broadening | `app/services/ad_placement_service.py:136–168`: empty `clients` list is replaced with defaults. `PlacementRule.allows_client` treats an empty tuple as unrestricted (`101–102`). | Do not represent explicit none using old empty-list semantics. Preserve historical defaults for missing legacy fields; new explicit none must be a separate, unambiguous state and not reopen clients. Strict target enum, empty write denied except explicit OFF action. Test absent/empty/unknown/parent+child/reset and corrupt config migration. |
| A43 / P0 — Play/Direct attribution trust boundary | `app/api/android_features.py:763–765` reads `channel` from query parameters with fallback. `789–834` uses it for allowed ad types but `status(...client="android")` remains shared. `user_device_inventory_service.py:137–173` records platform, not proof of distribution. | Query channel may remain a compatibility hint but cannot alone prove user membership or authorize a more permissive protected policy. Before distinct Play/Direct enforcement trace authenticated release/device provenance; no invented attestation, no spoofable grant. If unverified, label Android channel unknown, do not show a restrictive/paid/externally directed offer on basis of untrusted Direct hint. No unsafe store bypass. |
| A44 / P0 — read/view path mismatch | `app/api/android_features.py:845–893` calls `record_view` without client/placement authorization context. `app/api/miniapp_ads.py:174–225` does similarly, while PWA route `63–125` rechecks `next_ad` ID. `app/services/ad_placement_service.py:388–430` loads ad by ID, records view without active/platform/placement gate. | New scoped admission must be enforced in every serve/list and corresponding view path. Bind existing eligibility and verified served context to canonical account, ad, placement, surface, revision and event identity as needed; reuse current service and avoid duplicate counters. Reject spoofed/excluded new claims; define legitimate in-flight completions after disable as explicitly historical (no new eligible exposure/reward), not fictitious new display. Test GET→disable→POST, ad-ID substitution, old clients and direct service callers. Preserve shared cap/paid behavior; do not declare existing production exploitation. |
| A45 / P1 — shared delivery fanout | `notification_delivery_service.py:200–254` PWA enqueue plus Telegram send; `255–343` PWA enqueue plus native FCM and possible TG fallback. | Existing domain notices may intentionally fan out. D06 strict selected-scope mode must gate all enqueue/attempt/fallback paths, without changing protected existing notices or Smart policy. Preview distinguishes logical audience and transport attempts. Test PWA-only, Android-only, TG-only, linked multi-device, blocked bot, provider unknown, and current behavior of legacy callers. |
| A46 / P1 — PWA installation is not measured | `user_device_inventory_service.py:152–173` explicitly uses live session; browser cannot tell server whether Home Screen installation exists. | Show verified PWA session/presence and not an installed-iPhone count; no fabricated split by install mode. Use verified `users.id`, overlap and time window. Keep unknown distribution and unavailable denominators explicit. |

### 8.3 Read test contracts (not run)

- `test_admin_pwa_platform_scope.py:46,66,79,86,94,107,140,149,154,162,180,196,245,255,271,279`: server-set payment/route attribution, cross-platform renewal, overall unknown preserved, no global values mislabelled, Desktop unavailable. New multi-select aggregation must retain this contract.
- `test_user_device_inventory_service.py:134,166,202,242,268,296,450,465`: revoked device not installed, foreground distinct from background, canonical provider-only inventory, no copied foreground or foreign metadata, overlapping Mini App/native cohort, current PWA promo suppression.
- `test_ad_placement_service.py:154,213,231,268,287,307,341,362,397,411`: account-wide cap across devices, separate placements, local day, paid and referral bonus access, audience/placement/client switches, corrupt defaults and unknown placement denial. Add A42–A44 scenarios, not replace current assertions.
- `test_admin_pwa_campaigns.py:73,110,130,158,174,192,212,228,251,269,287,318,340,352,379`: exact proof, one reserved round, personal discount native ownership, exact QR, drift, bounded 1000, stop/uncertainty, no duplicate send. `test_admin_pwa_campaign_schedule.py:43,56,86,103,122,151,175` current short session/UTC and pending resume. Preserve 30-minute max and current one-hour TTL.
- `test_admin_pwa_marketing.py:117,168,185,223,290,313,330,366,402,449,485,517,558,579`: multilingual creative, file/hash proof, no open transaction during encoding, rollback, validated destination, shared old assets and no proof replay.
- `test_admin_pwa_sessions.py:64,68,73,77,82,85,94,107,114`: allowlist, cookie, revocation, blocked/nonadmin, no forged identity header, canonical origin and disabled backend. Extend for independent role authority, don't weaken old checks.
- `test_admin_pwa_partners.py:60,82,95,106,143,159,173,184,204,222,248,275,306`: signed decision, bonus once, atomic job/audit, no invented recipients, stale legacy status, expiry after locks.
- `test_admin_pwa_discount_notices.py:58,83,93,112,126,143,162,191,217,232`: canonical native reachability, no access grant, offer drift, one round, unknown no auto fallback, bounded SQL/native fanout and silent Play ack.
- `test_admin_pwa_notifications.py:34,64,96,111,131,162,178,193,202,215,231,271,323`: Smart current data/rollout, exact pause, templates, media/text stale proof, safe placeholders and lock serialization.

### 8.4 Active plan conflicts / preserved contracts

Inspected proposal.md of the following active changes at pinned HEAD. These are proposal-level reconciliations, not full task/status reconciliation; W0 still requires affected design/tasks/actual implementation review.

| Existing change | Constraint on unified admin |
|---|---|
| `learner-pwa-foundation-ads-feedback` | Existing PWA uses Mini App placements and account caps; new PWA distinction must be intentional compatible migration, not new ad engine. |
| `android-checkout-pwa-parity` | Play consumption-only, Direct checkout/review parity, verified pending state; no extra store payment link. |
| `iphone-pwa-learner-navigation-and-delivery` | Reuse existing Inbox/Settings, consent, verified session and Live limits; no new learner navigation project. |
| `smart-reminder-account-orchestrator` | Account consent/preference authority and one reserved study job/local day, one selected endpoint, no unknown fallback. |
| `smart-reminder-default-on-all-accounts` | Preserve explicit Smart OFF, account master OFF, applicable learner notification switch, 30-day admission and current PWA/Android consent policy. Do not treat legacy TG reminder OFF as Smart OFF. |
| `unified-learning-loop-experiment` | Immutable account A/B assignment and symmetric capability; admin scope must not reset/randomize cohorts. |
| `lava-live-regional-pricing` | Existing verified USD/RUB provider catalog, bounded cache, historical invoices, webhook and regional routing. No second price engine. |
| `telegram-miniapp-pwa-android-handoff` | Existing app-promo flags, Play link and Direct fallback; no duplicate migration flags. |
| `value-first-learning-pro` | Preserve existing Free value, Trial, Pro entitlements, Play restrictions and historical experiment semantics. |
| `unified-error-monitoring` | Reuse canonical registry/intake/Inbox and current privacy rules; proposal background is historical, not current runtime proof. |

### 8.5 Remaining W0 evidence gate (do not call complete)

1. Close exact row-level model/config-key, migration and all caller/consumer reverse mapping (especially Android trusted release provenance and auth/role migration, receipts/QR/audio storage, notification workers, all legacy controls, account deletion, actual learner feature/version clients). Section 8.1 is a 43-row grouped map, not one row for every method/setting; split by actual action where required. The 76-module family index in 8.6 is an inventory, not fully reviewed code.
2. Trace `app/main.py`, Android Kotlin and PWA JS consumers, all legacy Telegram handlers and exact source-specific tests for C37/C42 and other unresolved branches. Verify old settings defaults and migrations in an authenticated checkout, including cross-client data changes.
3. Resolve active design/tasks conflicts (not only proposal files), scope matrix per applicable leaf, and classify unsupported capabilities explicitly. No new feature toggles just because a learner screen exists.
4. Close the D21 screen/component mapping and D22 reader/predicate/metric/filter matrix against real code; verify existing filter and design tests and define new focused assertions. Measure actual staging baseline, flag/config and cache/fetch bounds, existing storage/volume budgets, device/release capability. These cannot be inferred from Git source alone; no production mutation. Recovery procedure and proposed roles/monetary rules require owner review prior to activation.
5. In real repo checkout use actual CLI and instructions from V6 section 7. Strict validation and focused test/physical-device evidence are distinct. Do not fake scaffolding, status or passing CI. Graphify optional if available; manual source trace still required. No implementation or merge authorization inferred from this plan request.

### 8.6 Admin API module family inventory

All 76 entries from the complete pinned `app/admin_api` tree assigned a primary review family below (including `__init__.py`); filenames are not evidence of completed internal audit. Reuse this index to reverse-map routes and helpers rather than starting a new runtime catalog. Test path names in 8.1 are real tree entries, not proof of passing.

| Review family | Count | Modules (`.py` omitted) |
|---|---:|---|
| Authority, enrollment, auth and proof | 15 | `pwa_approval`, `pwa_bootstrap`, `pwa_bot_approval`, `pwa_enrollment`, `pwa_enrollment_grants`, `pwa_enrollment_transport`, `pwa_google_transport`, `pwa_oidc`, `pwa_sessions`, `pwa_step_up`, `pwa_step_up_transport`, `pwa_webauthn_login`, `pwa_webauthn_login_transport`, `pwa_webauthn_registration`, `pwa_webauthn_transport` |
| MCP read-only boundary | 8 | `pwa_mcp_consent_transport`, `pwa_mcp_grants`, `pwa_mcp_http`, `pwa_mcp_management`, `pwa_mcp_oauth`, `pwa_mcp_readonly`, `pwa_mcp_resource`, `pwa_mcp_security` |
| Analytics, feedback reports, cache, export | 20 | `pwa_analytics`, `pwa_analytics_android_pro`, `pwa_analytics_cache`, `pwa_analytics_course_platform`, `pwa_analytics_experiments`, `pwa_analytics_finance`, `pwa_analytics_freshness`, `pwa_analytics_learning`, `pwa_analytics_platforms`, `pwa_analytics_pwa_pro`, `pwa_analytics_states`, `pwa_analytics_transport`, `pwa_feedback_analytics`, `pwa_feedback_cache`, `pwa_full_refresh_manifest`, `pwa_manual_aggregate_refresh`, `pwa_metrics`, `pwa_r2_aggregate_store`, `pwa_statistics_cache`, `pwa_statistics_export` |
| Users, reads, inbox and operator push | 8 | `pwa_read`, `pwa_user_management`, `pwa_access_grants`, `pwa_inbox`, `pwa_inbox_attachments`, `pwa_inbox_triage`, `pwa_push`, `pwa_push_outbox` |
| Marketing, campaigns and notices | 7 | `pwa_campaign_assets`, `pwa_campaign_schedule`, `pwa_campaigns`, `pwa_discount_notices`, `pwa_marketing`, `pwa_notifications`, `pwa_outbound` |
| Finance, payment and partnerships | 12 | `pwa_lava`, `pwa_partner_payouts`, `pwa_partners`, `pwa_payment_outbox`, `pwa_payment_qr`, `pwa_payment_receipts`, `pwa_payment_reconciliation`, `pwa_payment_review`, `pwa_payment_review_transport`, `pwa_payout_completion`, `pwa_portfolio`, `pwa_subscription_prices` |
| Course, platform and shared settings | 5 | `pwa_channels`, `pwa_course_access`, `pwa_hsk30_settings`, `pwa_limits`, `pwa_settings` |
| Package marker | 1 | `__init__` |


## 9. W0 dependency closure increment — V8 (2026-12-04)

**Evidence boundary:** remote `main` rechecked at `43027339dce09ee95fa25a75882332219f82538c`. Read the six existing design/tasks pairs below, the authority/credential and release/audio source modules listed below, and the V7 document itself. This refines existing findings rather than inflating the defect count. No runtime, CI, migrations, production flag reads, Git writes, or actual OpenSpec generation. Local `node v22.16.0`; no local checkout, `openspec` or `graphify` executable. No repeated npm install attempt after the prior network failure. All checkbox counts below describe repository documents only, not test outcomes.

### 9.1 Reconcile actual design/tasks contracts

| Existing OpenSpec change | Actual design/tasks evidence | Binding decision / ownership boundary for this change |
|---|---|---|
| `smart-reminder-account-orchestrator` | `design.md:28–142` canonical preferences, one logical study job, version fence, one endpoint and protected notice separation; `tasks.md:91–114` 18 of 70 items unchecked in the current file, including production/device/rollback checks | Keep existing Smart preference, hold, routing, worker, daily reservation and signed Smart pause/restart-at-stage-one. Platform selector can narrow eligible channels only through the existing policy; cannot re-enable explicit account OFF, override OS permission, restart rollout accidentally, create second job or send. Do not add another scheduler, consent prompt, widget state or ML optimizer. Existing change owns its open acceptance; this change adds only scoped admin contracts and affected regressions. |
| `smart-reminder-default-on-all-accounts` | `design.md:7–41`, `tasks.md:11–28` all 10 boxes checked; migration `0160_smart_routing_pwa_state`, PWA-only routing, 30-day default admission and 21:00 default | Do not restore the old Telegram ON prerequisite or duplicate enrollment. Preserve explicit Smart OFF, account master OFF, relevant learner switch and existing channel consent. Do not infer live success from checked tasks. Use current default/admission semantics when estimating eligible audience. |
| `learner-pwa-foundation-ads-feedback` | `design.md:9–13` explicitly reuses Mini App placement policy for PWA; `tasks.md:4–9` foundation persistence, cap and contextual feedback tests (6/6 boxes checked) | Split the authenticated PWA versus Mini App surface only as an additive policy refinement; migration maps old miniapp policy to both compatible surfaces. Keep existing two placements and canonical cap, authenticated view recording, foundation result and feedback cooldown; no new ads/feedback engine or learner overlay. |
| `android-checkout-pwa-parity` | `design.md:24–34` authenticated optional analytics compatibility; `tasks.md:2–34` 13/13 boxes checked, CI/delivery still explicit gates | Direct and Play remain different checkout capabilities, not different account rights. No external checkout link or forbidden offer on Play. Scope changes must preserve native correlation, backend authority, paid rights and route attribution; existing checkout UI is not rebuilt. |
| `unified-learning-loop-experiment` | `design.md:80–97,144–153,194–204` immutable account assignment, neutral receipt, capability and concurrent experiment constraints; `tasks.md:15–63` 15 of 21 boxes unchecked, including real-client and outcome validation | Use signed existing `off|shadow|ab` and veto setting. Never create independent per-platform randomization, reassign existing accounts or silently alter an enrolled cohort. Multi-select can limit **future eligibility** only if compatible with preregistered capability/symmetric enrollment; otherwise mark unavailable. No experiment implementation duplicated. |
| `lava-live-regional-pricing` | `design.md:13–25,30–33` immutable merchant cache, 60s successful TTL, 3s fetch deadline, SQL/provider separation, actual invoice authoritative; `tasks.md:5–15` one of five boxes unchecked | Keep one signed currency/offer policy, no duplicate price editor/cache. Visibility and permitted destination can be scoped, not historical invoices or already purchased rights. Retain verified price, currency, regional selection, webhook, reservation and no duplicate invoice POST. Open delivery gate stays with that change. |

The other four proposal-level reconciliations in §8.4 (`iphone-pwa-learner-navigation-and-delivery`, `telegram-miniapp-pwa-android-handoff`, `value-first-learning-pro`, `unified-error-monitoring`) were reviewed in V9; see §10.1. Their existing restrictions in §8.4 continue to apply.

### 9.2 C37 — Android release authority and concrete acceptance

**Source:** `app/services/android_release_service.py:1–34,63–138,237–251` existing R2 manifest-backed release takes precedence, with cached Telegram file ID only a transport copy; legacy `bot_settings` JSON release is distinct. `app/services/android_release_manifest_service.py:9–15,70–82,104–136` validates schema, HTTPS, digest and immutable fingerprint, rejects invalid or rollback candidates; the resolver may retain a last-known-good manifest. `app/api/android_update.py:30–56,60–96` separately queries Direct manifest history and Play publication history; no invented version-code history. `android_play_release_history_service.py:27–82` is the existing Play history reader; `android_update_policy_service.py:9–20` the existing allowed-version resolver; `app_downloads_service.py:54–106` serves public availability from release evidence. Relevant test files verified in tree: `tests/test_android_release_manifest.py`, `test_android_update_api.py`, `test_android_update_gate_contract.py`, `test_app_downloads_status.py`. The V9 increment reads the key assertions listed in §10.2; none were executed.

**Decision:** Admin PWA exposes current source, availability, version, last verified history and current supported-version policy. Direct and Play are distinct controls only where existing authority supports them. Manifest is read-only for admin when canonical publication lives in release pipeline; do not add an APK publishing/signing system, write fake Play history or misrepresent the existing legacy fallback as a current manifest release. Preserve the actual fallback contract described in §10.2. Keep necessary legacy publish/withdraw action parity only through the existing authoritative source, and distinguish legacy manual release from manifest-backed status. Telegram artifact delivery is optional; verified Direct download does not depend on the bot. No auto publish, forced upgrade, signature rotation or real distribution actions authorized by this plan. Separate approval for switching release source and for release execution.

**Acceptance:** manifest present + bot unavailable → valid Direct release still resolves; configured manifest invalid/unavailable → retain last-known-good manifest if available, otherwise existing legacy fallback (if available), distinctly labelled; no available release → unavailable; a Direct-only build never enters Play published ledger; changing allowed-version policy does not change signing, publish version or previously purchased rights; stale revision rejected; any unknown actual publication or signature evidence is not reported as verified. Add targeted tests to existing files after reading assertions and tracing CI/artifact callers.

### 9.3 C42 — Audio authority and migration boundary

**Source:** `app/db/models/course_audio.py:9–21` stores nonnull Telegram `file_id`. `app/repositories/course_audio_repo.py:14–66` get/upsert by level, lesson order and audio type, list/count coverage. `app/bot/handlers/admin_audio.py:36–37,245–347,389–467` old admin allowlist, coverage, lesson/type selection and Telegram upload. Migration `alembic/versions/0015_add_course_audio.py` exists. Verified separate audio paths in tree: `app/services/tour_audio.py:17`, `app/static/audio/words-client.js`, `words-index.js`, `.github/workflows/offline-hsk-audio-pilot.yml` and `offline-hsk-audio-rollout.yml`; `tests/test_offline_hsk_audio.py`, `test_tour_audio_route.py`, `test_voice_live_audio.mjs` exist. Their existence does not prove that they consume `CourseAudio`.

**Decision:** do not replace all audio systems with one new admin CMS. Reuse the existing curriculum audio identifiers, list/status/upload/replace for the owner-operable legacy asset. Trace actual `CourseAudioRepository.get/upsert` callers, current offline word audio/TTS and learner routes separately before choosing storage schema. Only migrate the Telegram-backed asset family needed for independent admin; keep old reference, verified hash, idempotency and lesson/type uniqueness. Do not change offline word audio, tour clips or Live Voice unless real shared dependency requires it. User-facing media playback capability may differ by client but source curriculum and scoring remain one canonical asset. New asset must not overwrite shared files before the signed transaction commits. No production copy or deletions during planning.

**Acceptance:** same level/order/type resolves existing compatible audio; replacement failure leaves old valid audio; unauthorized or mismatched asset rejected; canonical audio availability unaffected by merely hiding a player on a platform; newly supported independent uploads/read work during bot outage; legacy Telegram-only audio explicitly unavailable if not recoverable, not silently substituted with invented content. Exact storage/consumer migration remains a W0 gate, not a claimed closed path.

### 9.4 W1 authority dependency refinement

**Source:** `app/db/models/admin_pwa.py:21–34` sessions already bind `user_id`; `admin_pwa_webauthn.py:31–46` credentials have canonical `user_id`, unique credential ID, sign counter, revocation. `pwa_sessions.py:26–66`, `pwa_approval.py:35–37,114,143–144`, `pwa_enrollment_grants.py:105–106`, `pwa_webauthn_login.py:183`, `pwa_step_up.py:106`, `pwa_mcp_resource.py:106`, `app/services/admin_access.py:15–30` still gate on Telegram ID or the shared legacy predicate. Prior evidence also covers campaign poller, push/outbox, actor-attribution fields and protected legacy readers.

**Decision:** keep existing canonical session and credential tables and WebAuthn ceremonies rather than invent a parallel login/credential store. Introduce only the missing durable authorization relation/revision after exact model and lifecycle audit. Do not treat credential existence, Google email, Telegram link or a learner account as admin grant. Bootstrap only the verified owner, keep separate canonical admin permission checks from learner block policy where contract requires it, preserve immediate revocation and exact operation proof. Migration must preserve historical actor provenance, not convert unverified old IDs to owner. Legacy env allowlist is transitional input, not an independent second source that grants broader scope. Old writer may not bypass newly restricted role or overwrite scopes. No dynamic custom roles UI beyond the proposed minimum until owner approves; owner recovery remains an activation blocker. For long-running work check live authority again at claim. Existing read-only MCP grant is strictly a subset, never a side door into writes.

**Acceptance:** former owner session/role revoked during lock or worker wait → no new command/claim; valid independent owner credential + current grant with no Telegram ID → normal permitted login; known learner with passkey but no grant → denied; role downgrade invalidates old signed write and scoped aggregate/export/asset permission; all credentials lost → fail closed with approved independently verified operator recovery, not a public bypass. Retain CSRF, origin, one-use proof, fresh-login, cancellation, immutable audit and current domain tests.

### 9.5 Concrete W0 closure checklist (authoritative remaining work)

| Gate | V8 result | What remains before W0 signoff |
|---|---|---|
| Baseline and grouped API inventory | Pinned HEAD; 76 entries / 43 grouped controls from §8; reviewed additional authority/release/audio anchors | Exact action-level route/UI/writer/reader/model/key/migration ledger and per-leaf applicability; check all runtime call sites and critical settings with a checkout. |
| Current plan reconciliation | Ten design/tasks pairs reviewed for relevant contracts (see §10.1) | Confirm current source versus scoped handoffs in the local checkout, do not duplicate or overwrite their status. |
| Release and audio | Existing authority identified; release tests and separate audio paths located | Release key test assertions reviewed in §10.2; trace CI/artifact publication and all audio call sites; resolve legacy migration/storage and compatibility. |
| Role and recovery | Canonical session/credential storage established; proposed D08/D09 clarified | Owner review of grants, recovery and monetary defaults; dry-run recovery design and precise migration/revocation contract. |
| Platform provenance | V7 A43/A44: query channel not proof, view paths differ | Verify authenticated device/build/channel evidence end-to-end; if unavailable explicitly unsupported/unknown, no client-asserted authority for security/payment. |
| Resource and staging evidence | Existing code limits identified, no measured live baseline | Authorized representative staging baseline, cache/fetch/apply bounds, storage size and migration estimate; actual enabled flags and compatible versions only from verified read-only evidence. |
| OpenSpec generation/validation | Node meets requirement; local repository, CLI, Graphify unavailable | Actual project context and CLI-driven change, artifact instructions in dependency order, strict validation. Graphify supplementary only; source audit remains mandatory. |

**Work-package correction:** W0 is not closed by adding more prose. Complete the unresolved evidence gates above in the real repository; W1–W5 remain planning only, no implementation until separately authorized. If a source proves a proposed control unavailable, mark it unsupported with reason instead of promising a button. Preserve the same 46 findings and 43 grouped controls; §9 refines their contracts rather than counting every clarification as a new defect. No claim of 100% coverage, passing CI, actual publication or live platform operation.


## 10. V9 final remote-evidence increment and executable handoff (2026-12-04)

Main reverified at `43027339dce09ee95fa25a75882332219f82538c`. Retain the 46 findings, 43 grouped controls and 76 classified Admin API files. This increment closes the four remaining design/tasks *review* items from V8, corrects a real planning error, and narrows the remaining gates. It does not claim exhaustive source dependency closure or execute any tests. The exact repository and OpenSpec CLI are still absent from the local runtime; Node v22.16.0 is present. No repository writes, implementation, CI or live operation.

### 10.1 Remaining four OpenSpec dependencies reviewed

All paths in the table are under `openspec/changes/<slug>/`. Checkbox counts are documentary status only, not independent evidence of completion.

| Change | Relevant verified design/tasks contract | Consequence for Unified Admin |
|---|---|---|
| `iphone-pwa-learner-navigation-and-delivery` | design 9,13–19; tasks 6 items, all unchecked: same-origin checkout layer, authenticated owner, restore underlying page before refresh, bounded independent inbox feeds, existing Web Push consent/send-time checks, real device/provider gate | Admin platform controls must preserve checkout identity and same-origin rules, never create second inbox or notification consent; test restriction transition and installed Web Push via existing QA. The six open tasks belong to that change. |
| `telegram-miniapp-pwa-android-handoff` | design 34–41,62–73; tasks 13/13 checked in file, including signed Play URL, one promo object/revision, one-use handoff, issue/redeem gates and authentic attribution. Task 4.1b explicitly says install/activity not instrumented for handoff and dashboard card is separate UI follow-up | Reuse existing promo policy and signed editor; no second routing configuration or forced handoff. Hide/disable target only by supported current authority; preserve existing PWA sessions and account/Pro/progress on switch. Never count link issuance, redemption or Play link open as installation. |
| `value-first-learning-pro` | design 23–37: preserve existing first checkpoint experiment and historical cohort; one optional bounded result projection, no extra SQL/fetch, account-owned conversion and distinct platform denominators; tasks 7/7 checked in file | Do not create a global feature toggle that resets sales assignment, changes lesson/Pro eligibility, or relabels historical metrics. Use existing policy owners and read-only experiment projection; platform capabilities are explicit. |
| `unified-error-monitoring` | design 70–145: existing Inbox/triage/outbox/dispatch/registry, separate manual reports and diagnostics, catalog codes only, no duplicate service. Existing Lava Telegram alerts retained by owner decision; Admin self-monitoring and new Inbox filter controls excluded in that plan. tasks: 15 top-level checkbox items, 5 unchecked (document status) | Do not replace existing monitoring or silently retire Telegram alerts. Independent admin operations must remain usable during Telegram outage; distinguish optional alert channel from authoritative incident storage. A platform-filter requirement is a proposed narrowly scoped delta to the previous no-new-Inbox-filter rule, not permission to overwrite its plan: use existing API filters where supported, only one context control, protect privacy, and obtain owner approval for any independent extra control. |

Cross-plan review is now 10/10 for relevant design/tasks sections. Recheck exact source and current handoff status before implementation; the plans themselves have different historical baselines.

### 10.2 Correct C37 against actual release tests (supersedes V8 fallback assumption)

Evidence at pinned main:
- `app/services/android_release_service.py:288–320`: `serve()` tries manifest then returns legacy bot release when no manifest resolves. `:322–350` uses a Telegram file ID only if its version matches. This is a real compatibility contract, not a second publication ledger.
- `tests/test_android_release_manifest.py:170–203`: a failed subsequent fetch, downgrade or same-version changed artifact retains the last known good; never-valid manifest returns none. `:239–303`: manual source without manifest, manifest priority, cached file ID version isolation, broken manifest preserves bot fallback.
- `app/api/android_update.py:60–129`: update check serves 204 when no applicable URL/version, download redirect 404 when unavailable. `tests/test_android_update_api.py:128–164`: distinct Direct and Play *publication histories* share existing allowed-version policy; invalid channel rejected; no APK details in public policy.
- `tests/test_android_update_gate_contract.py:11–30`: both flavors refresh on resume; only Direct side-loads, Play uses Play update API/market destination.

Exact precedence: valid/current or retained last-known-good manifest > legacy release if manifest does not resolve > unavailable. Admin read projection must distinguish manifest freshness/unknown from legacy fallback and never present a stale/fallback artifact as current publication proof. If legacy artifact has no independent URL, report bot-dependent fallback and no independent Direct download; do not manufacture a URL or version. Existing shared allowed-version policy remains shared unless a specific later domain decision authorizes per-channel overrides; the two histories remain distinct. No unapproved fallback change, APK publishing, signing, force-updating, new storage service, or test modifications to weaken this contract. For safety, any new admin action selecting/changing source requires explicit signed scope, but preservation of current fallback does not itself require a new control. Actual release pipeline caller audit remains open. Tests were read, not executed.

### 10.3 Remote audit limit: stop counting prose as progress

GitHub repository search for `CourseAudioRepository`, `class DesktopDevice`, and `ANDROID_RELEASE_MANIFEST_URL` returned empty results despite known real references. This is **not** evidence that no consumers exist. Do not extrapolate from it. A real checkout with `rg`/AST inventory is necessary to resolve the remaining dependency claims. The V8 audio boundary and V7 Android provenance restrictions remain in force. Any unverified distribution channel must remain unknown; do not make a new provider/attestation subsystem just to satisfy the plan. A true course-ad view receipt policy must preserve old clients and daily shared caps; no bypass through a selected UI platform.

### 10.4 Remaining gates and single next handoff

The next planning work must run in the actual HSK AI repository (local Codex or another authorized environment with the real checkout). Further remote plan versions alone cannot resolve these items. Do not start W1 implementation merely because the draft exists.

1. Verify `git status`, `git rev-parse HEAD`, real project root, project rules, current handoffs and intended planning branch. If HEAD differs, re-audit changed paths. Use existing graph only if fresh and available; confirm edges with code. No automatic graph rebuild/install or graph upload.
2. Close the source ledger by action (not simply module): map actual UI/legacy callers → auth → routes including dynamic registrations → service → setting/model/migration → worker/readers → supported leaves/unknown → focused test. Include current 43 grouped controls, 46 historical findings, D23 source evidence and its endpoint-level messaging/profile/inbox delivery ledger, D24 operator journeys, D25 recovery/concurrency/claim evidence, D26 minimal-delta artifact justifications and §11 classification, and all owner-operable legacy actions. Record unsupported/no-need reasons. Check inventory against actual Android, PWA and Telegram capability paths. Inspect release workflow, storage/manifest writers and audio repository call sites. Use exact source references; do not duplicate handoffs or claim runtime proofs.
3. Resolve the remaining proposed owner policy defaults (independent owner provisioning/recovery, role/financial permission matrix) as explicit review-gated decisions. Determine trustworthy distribution/build provenance and legacy behavior. Measure authorized staging baselines and migration/media size before proposing resource increases; no secrets, production data copy or live provider writes. Preserve no extra paid service default. These are activation/implementation gates where evidence is not available, not a reason to fabricate a passing planning check.
4. Run the **actual** OpenSpec workflow, using the instructions returned by the CLI, not a fabricated directory:

```sh
node --version
openspec --version
openspec context --json
# Verify context is the HSK AI project and no existing same-slug change.
openspec new change "unified-admin-control-center"
openspec status --change "unified-admin-control-center" --json
# For each artifact ID actually reported by status, in dependency order:
# openspec instructions <artifact-id> --change "unified-admin-control-center" --json
# Populate the CLI-returned templates and paths from this consolidated draft and evidence.
openspec status --change "unified-admin-control-center" --json
openspec validate "unified-admin-control-center" --strict
```

If the change exists, inspect it instead of generating again. If the CLI is unavailable, use the official installation method only where permitted; do not initialize another project or claim strict validation. Keep the actual proposal/specs/design/tasks compact, with one traceable evidence ledger instead of copying this long historical draft into each artifact. Verify links, IDs, no contradictions, no unchecked omissions in the actual control ledger. Report real CLI output separately from application tests, staging/device QA and any future CI. No runtime code edits or main push authorized.

**Current gate summary:** relevant OpenSpec dependency review 10/10; release fallback contract corrected; exact whole-repo caller graph and action-level matrix still open; recovery/roles, provenance and resource evidence still review-gated; CLI context/generation/strict validation unavailable in this runtime. Stop declaring new versions solely for unchanged blockers. Use this V9.4 as the single next handoff input, then retire prior drafts for planning purposes. D21–D26 and S18–S40 are mandatory deltas incorporated above; this does not close the existing W0 evidence or CLI blockers.


## 11. Integrated anti-overengineering audit — binding minimality decisions

Baseline: V9.3 and remote main `43027339dce09ee95fa25a75882332219f82538c`, rechecked during the prior audit. The matrix is architecture-level evidence; it does not prove that all individual call sites, migrations or future artifacts have been verified. Where older optional proposals conflict with D26/§11 exclusions, the explicit minimal-delta limits apply.

### 11.1 Decision matrix

E = extend existing owning component/domain; R = reuse current authority, add only verified parity UI or read projection; N? = genuinely new persistent information may be necessary, exact storage choice gated on evidence; no new independent subsystem in any row.

| ID | Decision | Minimal route / authority and rejected duplication |
|---|---|---|
| C01 | N? | `pwa_sessions`, `admin_access`, existing User and WebAuthn models. Canonical persistent admin membership/revocation and recovery authority missing from Telegram-only guard. Add smallest typed authority, not a new identity service or learner account. Existing owner first; extra operator enrollment stays disabled until needed/approved. |
| C02 | E | Existing `pwa_step_up` and WebAuthn exact proof; bind new scope fields; no second signature or login system. |
| C03 | R | Existing MCP grants/read-only projections; enforce current authority, no mutation tools or parallel MCP. |
| C04 | E | `pwa_read`, `UserRepository`, device inventory and presence; typed server predicates, no copied directory/device registry. Presence model has non-null Telegram field: audit actual consumers before extending native presence. |
| C05 | R | `pwa_user_management`: canonical block/delete, no platform-specific duplicate accounts or account state. |
| C06 | R | `pwa_access_grants`: canonical access only, no device-level Pro. |
| C07 | N? | `pwa_outbound`, existing jobs/recipient/event records, existing learner notice and FCM/Web Push/TG adapters. Add only scope and durable destination claims where current records cannot represent them; no second queue/chat/message archive. |
| C08 | E | `pwa_marketing` campaign draft + `AdminPwaCampaignAsset`, add scope and independent asset reference; no media CMS. |
| C09 | E | `pwa_campaigns` and existing schedule/stop mechanism; retain bounded scheduling, no new campaign worker. |
| C10 | E | `CourseAdCreative`, `CourseAdService`, `pwa_marketing`; typed creative scope, reuse creative/media/history, no per-platform clones. |
| C11 | E | `AdPlacementService`, `BotSettingRepository`; scoped typed settings in existing domain, not general-purpose config engine. |
| C12 | E | `DesktopAppPromoSettings`, existing promo decision service; separate CTA target vs display where necessary, no additional promo engine. |
| C13 | E | `DiscountCampaign` and `DiscountService`; visibility and delivery fields only, redemption remains canonical unless separately approved. No new coupon engine. |
| C14 | E | Existing discount notices and channel-aware delivery, no separate discount notification queue. |
| C15 | E | Existing release feedback campaign/response/delivery; capability/surface attribution, no second survey/rewards engine. |
| C16 | R | Existing partners and canonical ownership; approved status and scoped notice adapters, no new partner table. |
| C17 | E | Existing partner settings and finance authority; extend signed domain operation for legacy parity, not new commission calculator. |
| C18 | R | Existing payout reservation and decision, no balance duplication. |
| C19 | E | Existing payout proof/session binding, add independent private asset reference if required; no unified public file browser. |
| C20 | E | Existing notification templates/media/editor; scoped optional rules, preserve category-specific delivery. |
| C21 | R | Existing Smart Reminder policy, scheduler, consent, rollout and template editor; no new reminder scheduler or consent store. |
| C22 | E | Existing Inbox, triage, attachments and verified support routing; source filters and native-only reply where supported; no chat/ticketing system. |
| C23 | R | Existing admin push subscriptions/outbox/dispatcher; current canonical authority; no second admin push. |
| C24 | E | Existing payment review/receipt endpoints, financial transaction and verified receipt; independent private storage reference only, no new payment ledger. |
| C25 | E | Existing payment QR model/setting and signed scope; independent media reference, no duplicate QR table unless actual schema prevents necessary ownership. |
| C26 | R | Existing payment delivery reconciliation; read/status correction only, no duplicate resend or finance reversal. |
| C27 | E | Existing price/FX settings; extend typed signed parity for legacy missing action; no platform-specific price engine. |
| C28 | E | Existing payment details/method policy; permitted checkout exposure only, no new provider settings service. |
| C29 | R | Existing Lava catalog/cache/webhook/invoice authority; no separate provider integration or copied invoices. |
| C30 | E | Existing portfolio manual correction path; preserve provider ledger, no second accounting system. |
| C31 | R | Existing course access policy; shared canonical rights, no separate platform entitlement. |
| C32 | R | Existing HSK 3.0 access/price/rollout; compatibility only, no duplicate course settings. |
| C33 | E | Existing limits/trial/risk service; add verified legacy parity, retain shared quota. |
| C34 | R | Existing experiment/rollout owners and analytics; no second assignment engine or reset of cohorts. |
| C35 | R | Existing AI model settings/budget; no generic provider console or additional API provider. |
| C36 | E | Existing Help/contact resolver and editor. Dedicated tutorial-video delivery and editors retired by owner on 2026-12-18; no new persisted fields, routes, support platform, or deletion of historical values. Independent support destination unchanged. |
| C37 | R | Existing release manifest, Play history, Direct fallback, current CI; expose truthful controls/metadata, no build/publish console or new signing authority. |
| C38 | R | Existing Telegram-only channel settings; no synthetic matching Android/PWA feature. |
| C39 | E | Existing statistics and export readers, metric-specific attribution/union; no new analytics DB/dashboard. |
| C40 | R | Existing aggregate refresh/R2/cache, no Redis/new polling. |
| C41 | E | Existing feedback analytics/readers, source truth and export; no second feedback dataset. |
| C42 | E | Existing course audio repository/catalog; only needed Telegram-independent asset access and verified legacy control parity; no new curriculum CMS or rewrite of TTS. |
| C43 | E | Existing seven routes, `app.js`, `styles.css`, `catalog.js`, existing legacy navigator pattern; one platform multiselect component and one search entry; no framework, second navigation, token system or duplicate screens. |

### 11.2 Genuine structural gaps, not a blank cheque

1. Independent authority: `pwa_sessions.py:36–41` checks Telegram allowlist; `admin_pwa.py` already has canonical user session and `admin_pwa_webauthn.py` credential has `user_id`. Reuse those. Durable trusted grants and revocation must be represented independently of Telegram. A small dedicated typed authority record is a candidate only after W0 checks existing suitable storage; do not store unvalidated role permissions in arbitrary `bot_settings`. Separate authentication from delegated authorization, preserve all guards and recovery. No grant-management UI beyond actual approved owner workflow.
2. Multi-destination claims: `app/db/models/admin_pwa_outbound.py:34–47` keys recipients by `(job_id,user_id)` and has a single status. Cannot truthfully encode partial channel outcomes by overwriting it. Reuse existing per-channel ledger if it provides exact scope, durable pre-IO claim, independent outcome and fence/expiry; otherwise one bounded child destination record (same job, same account, explicit target) is justified. Do not create another scheduler or use a JSON blob to bypass necessary transaction/uniqueness guarantees. Preserve existing one-hour job TTL and 1000 recipient cap; separate account and endpoint bounds, measure before rollout. Existing `account_notice_deliveries` and Inbox must enforce scope; one logical notice, not duplicate full body per platform.
3. Scoped state: `bot_settings` already stores keyed JSON/text, repository has `lock_key` and typed domain services; prefer extending the existing typed payload/creative row and atomic revision. A new table only if actual cardinality, indexing, transactional constraints or retention require it. No generic EAV config platform or universal rule engine; no duplicate capability registry. Shared rights, payments and scores stay global.
4. Private media: `AdminPwaCampaignAsset` and `AdminPwaPayoutProof` already have actor, session, content hash, status, provider reference and expiry. Extend those and actual receipt/QR references for independent private storage with exact binding. Verify existing storage privacy/availability and capacity; public creative bucket not suitable by default. No new storage service or wholesale legacy media migration unless justified. Preserve old references and verify checksums.

### 11.3 Explicit exclusions and deferred scope

- Favorites, saved audiences, permanent presets, separate profile message history store: use existing retained authorized job metadata (expires after one hour) or same-session state. If expired, unavailable; do not lengthen retention merely for convenience. Do not use private text in audit; no permanent message archive. Existing `read_messages` is actor-bound; do not broaden read rights just for convenience.
- New dark mode, dashboard, generic workflow designer, arbitrary settings editor, second CSS/JS framework, desktop learner upgrade and native iOS scaffolding: out of scope. Admin responsive browser remains required. No new media composer if only campaign asset reuse is supported; text first, preserve existing campaign features. No separate chat/live replies where unsupported.
- New role management suite and activation of Marketing/Support/Finance: keep permission boundary and owner independent auth mandatory, defer additional operator workflows until expressly approved; no weakening default-deny.
- No universal scheduler, retry-anything button, long-running campaign authorization, increased audience cap, queue infrastructure or global polling. Existing protected notice/Smart Reminder/reconciliation policies differ and must not be forced into marketing semantics.
- Avoid duplicate test frameworks and duplicate documentation. Keep all 40 acceptance scenarios (including the prior 38), map to existing tests/fixtures, parameterize where meaningful. 32 platform subsets can be verified at pure scope-contract layer rather than duplicating 32 full E2E journeys per screen. Use representative E2E plus policy/permission negative cases; do not waive full critical coverage.

### 11.4 W0/W1–W5 enforcement (D26)

Every proposed new component, route, service, persistent field/table, job, dependency and infra resource must have one row in the existing W0 ledger: user need → owning existing resource → why extension cannot meet it safely → minimum delta → alternatives rejected → tests and actual resource effect → owner approval if needed. Reuse first; no new artifact solely for architectural symmetry. If no existing endpoint can expose a verified legacy control safely, add a narrowly typed command to the existing read/prepare/save domain or minimal route with same proof; no generic mutate-all endpoint. Do not force shared abstractions across financially/security-distinct domains. Stop and narrow if a generic subsystem is proposed. W5 verify diff and migrations against approved inventory; zero unapproved recurring spend. Actual full local repo route/callsite inventory, private storage feasibility, trusted native channel evidence, CLI validation and tests remain gates. Counts: 43 architecture-level control groups, not every implementation artifact. This classification is integrated into V9.4; the source audit itself was read-only and no GitHub or runtime changes were made.

### 11.5 Fresh source anchors

- `app/db/models/admin_pwa_outbound.py:8–59` (existing jobs, recipients, cancellation events and bounds)
- `app/db/models/admin_pwa_command.py:10–23` (existing exact content-free command audit)
- `app/db/models/bot_setting.py:9–20`, `app/repositories/bot_setting_repo.py:14–71` (existing storage and lock)
- `app/db/models/user_client_presence.py:21–60` (presence, non-null Telegram field)
- `app/db/models/admin_pwa_campaign_asset.py:10–30`, `app/db/models/admin_pwa_payout_proof.py:10–27` (existing staged asset ownership)
- `app/db/models/account_notice_delivery.py:10–54`, `app/services/learner_inbox_service.py:15–34` (existing notices, ownership read)
- `app/services/admin_access.py:15–30` (Telegram allowlist authority)
- V9.3 sections 2, 3, 4, 8.1, 9, 10 (prior verified anchors, preserved constraints).


## 12. W0 execution evidence — D26 structural candidates (2026-12-04)

**Evidence only; not a new plan version or a closure claim.** Baseline re-read through the GitHub connector: `43027339dce09ee95fa25a75882332219f82538c`. Project planning skill and actual `openspec/config.yaml` reread. Local filesystem checked: consolidated plan and audit helper exist, no actual checkout or OpenSpec executable; Node v22.16.0. Official package registry probe (`npm view @fission-ai/openspec@2.0.0 version --fetch-retries=0 --fetch-timeout=4000`) returned `EAI_AGAIN registry.npmjs.org`. No scaffold, application test, CI run, runtime edits or remote changes. The additional remote route scan hit the connector call ceiling after 18 module responses; it is not a complete route inventory. Earlier 76-module classification and 43 control groups are unchanged, not equivalent to complete per-action coverage.

### 12.1 Minimal independent Owner authority (C01/C02)

| Verified source at pinned HEAD | Consequence | Minimal implementation decision / gate |
|---|---|---|
| `app/admin_api/pwa_sessions.py:26–74`: actor requires integer Telegram ID, `_authorized_admin` tests Telegram allowlist and blocked state, cookie/session read constructs integer Telegram ID. | An existing passkey by itself does not remove Telegram dependency. | Extend canonical actor and existing session/step-up checks; nullable genuine Telegram identity is transport metadata only. No synthetic ID. |
| `app/db/models/admin_pwa.py:21–34`, `admin_pwa_webauthn.py:31–46`: existing session and credential are keyed by canonical `user_id`, have expiry/revocation or revocation fields. | Authentication storage is reusable; neither record is a durable membership grant. | Reuse both tables and existing crypto/proof; do not mint a parallel admin identity/session system. |
| `app/db/models/admin_pwa_enrollment_grant.py:16–37`, `admin_pwa_approval.py:16–29`: bounded enrollment grants and Telegram-approved user mapping. `admin_pwa_authentication.py:19–32`: expiring auth challenge. | Expiring bootstrap/challenge rows are not ongoing authority. | Extend verified enrollment only; never use expired approval as permission. |
| `app/db/models/admin_pwa_mcp_authorization.py:14–36`, `admin_pwa_mcp_security.py:10–28`: session-bound OAuth grant and audit/quota, `app/admin_api/pwa_mcp_grants.py` user-scoped listing/revocation. `app/db/models/user.py` canonical ID and learner status. | No suitable durable independent Owner grant established in inspected models. MCP scope and learner status must not become admin roles. | Owner-only first release: evaluate the smallest server-controlled canonical membership representation; a single typed per-account authority record with grant/revoke provenance is the preferred candidate if mutable durable grants and revocation cannot be represented safely by an existing store. No extra role tables or UI for future delegated roles. Final choice needs full caller/schema audit and owner recovery approval; no production activation. |

Acceptance mapping: D08/D09/D10/D25/D26, existing auth/session/enrollment/step-up/MCP and PostgreSQL tests. Add cases for a real canonical Owner with null Telegram ID; no grant despite valid learner login; revoked authority denies all read/write/claim/export/asset operations and MCP; legacy Telegram admin cannot self-elevate; recovery and last-owner protection. No claim these tests were run. Keep existing legacy guard until scoped parity is proved. No blanket replacement of every Telegram ID argument.

### 12.2 Minimal channel outcomes (C07–C09/C14/C20/C22)

| Verified source at pinned HEAD | Consequence | Minimal implementation decision / gate |
|---|---|---|
| `app/db/models/admin_pwa_outbound.py:34–47`: `(job_id,user_id)` primary key, one status/attempt timestamp. | A single recipient status cannot express PWA accepted + Android uncertain simultaneously. | Keep job and recipient as canonical audience and aggregate status. Prefer one bounded child destination claim keyed by existing job/account and explicit verified destination if existing records cannot support the required independent outcome. No second queue or duplicated bodies. Do not increase 1000-account or one-hour bounds. |
| `app/db/models/learner_pwa_push.py:39–72`: `(subscription_id,event_key)` unique key, leased state and attempt count; `app/services/learner_pwa_push.py:507–535,580–632`: timeout/unknown may enter existing retry path. | Existing Web Push outbox offers endpoint evidence but its retry contract differs from signed admin broadcast. Blind reuse would violate D25 and existing outbound uncertainty protection. | Reuse Web Push transport/endpoint ownership, preserve ordinary notice retry policy. For signed discretionary admin delivery, explicit event-specific uncertainty/fencing rule and verified destination claim; no retry after ambiguous IO, no fallback outside selected scope. Prove safe integration before choosing the final schema. |
| `app/db/models/account_notice_delivery.py:19–54`: single status and Android aggregate, Telegram timestamps; `app/services/notification_delivery_service.py:255–343`: Android and PWA fanout plus Telegram fallback. | Current protected account notice semantics do not implement a chosen marketing scope. | Preserve protected account/payment notices unchanged. New discretionary delivery must not blindly call fanout; use existing transport adapters with exact allowed destination and separate outcomes. |
| `app/services/learner_inbox_service.py:15–36`: owner-scoped notice list, no surface argument/filter; `app/api/android_push.py:158–197`: canonical account notice claim and device ack. | Push-only filter does not enforce display scope; a shared Inbox could expose notice on an excluded platform. | Enforce optional discretionary message scope at every read/claim/ack entry, preserve unscoped historical/required notices. Do not promise unsupported Mini App or native paths until actual readers are traced. |
| `app/db/models/desktop.py:85–110`: platform and app version only, `app/db/models/android_push.py:9–39`: device token, consent, no distribution column. | These records alone do not prove Play vs Direct. | Reuse trusted existing attribution when available; otherwise mark unknown and refuse specific-leaf delivery/marketing claims. Do not infer channel from OS, version or query parameter. No speculative attestation service. |

Acceptance mapping: D06/D07/D22/D23/D25/D26; existing outbound, campaigns, PWA push, Android notice, device inventory tests. Mandatory added coverage: same account two selected channels with independent outcomes; timeout before/after provider acceptance and restart without replay; revoked/expired authority; channel scope on actual Inbox/claim and preview; excluded channel never called; legacy protected notices and Smart Reminder unchanged; deleted recipient/endpoint and consent drift. All are planned tests, not execution results.

### 12.3 Remaining decision boundary

The two candidate information gaps have stronger direct source evidence; this does not preapprove tables or establish complete absence of reusable storage. The smallest safe choice must still be confirmed against whole-repo call sites and actual migrations. No new service, queue, framework, cache provider or recurring expense is approved. W0 remains OPEN: full action/writer/reader ledger, verified distribution provenance, private media resource/retention baseline, owner recovery policy and real CLI context/new/status/instructions/strict validation. Do not label W1–W5 started or complete. Continue in authorized actual checkout using §10.4 and existing audit script; do not generate another plan solely because these gates remain blocked.


## 13. Actual repository W0 source dependency audit — 2026-12-04

This is the latest W0 evidence checkpoint, not a new plan/version or implementation authorization. It supersedes the earlier inability to scan the repository's tracked source. The existing D01–D26, A01–A46, C01–C43 and S01–S40 remain binding.

### 13.1 Verified execution and declaration coverage

- Source baseline: `43027339dce09ee95fa25a75882332219f82538c`. Read-only one-off GitHub Actions audit on isolated `audit/unified-admin-w0-20261204`; no workflow change on the planning PR or main; no production provider calls or app execution.
- [Actual repository inventory run 47350911251](https://github.com/akbarholturaev11-lang/HSK-AI-Bot/actions/runs/47350911251): success. 11,590 tracked files, 582 route declarations across scan scope, 361 Telegram handler declarations, 373 registration candidates, 1,430 service-call candidates, 1,463 tracked symbol references, 2,351 API reference candidates, 138 UI call candidates, 243 callback references, 6,307 test function declarations, 76 model modules, 170 migration files, 25 active proposal files; zero parse errors or skipped files within the scanner's selection.
- [Pinned-source run 47351396928](https://github.com/akbarholturaev11-lang/HSK-AI-Bot/actions/runs/47351396928): source-inventory job successful; 2,381 UTF-8 source files (39,214,080 bytes) exported without environment files, private keys, live records or binary assets. All 2,381 file hashes and exact pinned HEAD verified locally. Independent AST re-scan matches the first inventory's route, handler, registration, service-call, test-function and parse-error sets exactly.
- [W0 source dependency ledger](UNIFIED_ADMIN_W0_SOURCE_LEDGER.md): 171 admin HTTP/shell/OAuth/legacy route declarations + 215 admin-related and release-feedback handler declarations = 386 entries mapped to the 43 existing control groups; no unassigned entry in this explicitly selected set. The 146 other Telegram declarations are learner/supporting compatibility scope, not 146 newly authorized admin functions. 46 literal command discriminator values inventoried. All named group test-file anchors located. Migration graph single parsed head `0164_course_exercise_receipts`, no missing parent revisions; this is not a migration execution result.
- The detailed offline JSON companion is analysis evidence, not a second handoff or a new runtime catalog. Direct and bounded transitive AST references are candidates; imported methods, dynamic dispatch, injected factories, actual data flow and authorization conditions must not be inferred solely from syntactic matching. The ledger records 385 entries with at least one resolved direct local call and one feedback test callback without such a call; it does not prove complete semantic linkage or test success.

### 13.2 Exact additional source decisions

1. C42 — existing audio storage: `alembic/versions/0015_add_course_audio.py`, `app/repositories/course_audio_repo.py:14–74`; actual Telegram learner playback `app/bot/handlers/course.py:2182–2187`; both upload writers `admin_audio.py:435–467`, `admin.py:2638–2687`; admin list/overview `app/main.py:1325,5475` and `admin.py:2625`. Keep legacy file IDs and references readable, use existing storage for new independently supported media only; no rewrite of offline vocabulary/TTS/voice. Add focused legacy-read, upload/replace, ownership and missing-media regression. No direct CourseAudioRepository test reference found in pinned test source.
2. C06 — manual access duration differs: `pwa_access_grants.py:27,119` allows 365 days; bot legacy `admin.py:2595,2724,2728` allows 36500 days, while legacy Mini App also uses the shared grant service (`main.py:4577`). Retain current PWA cap and legacy path, never silently widen to 36500 or shorten existing grants. Longer grants require explicit owner policy review; existing canonical paid entitlement and transaction remain one authority.
3. C07/C14/C20/C22 — both learner Inbox readers confirmed at `app/api/pwa_auth.py:2689`, `app/api/android_features.py:1854`, sharing `learner_inbox_service.py:15–34`; native claim/ack `app/api/android_push.py:158–192`. Scope must be enforced at read, claim/ack and push before enabling scoped messages. PWA ordinary-notice retry `learner_pwa_push.py:507–535` is not proof of safe retry for signed admin broadcasts; preserve ordinary-notice behavior while preventing automatic resend of unknown admin delivery.
4. C04/C10/C11/C37 — Android build flavors set `BuildConfig.DISTRIBUTION_CHANNEL` (`android/app/build.gradle.kts:186–198`), ad request supplies it (`FeatureRepository.kt:544`), but auth request `android_auth.py:43–48` and persisted `DesktopDevice` do not establish authoritative distribution per device. Unknown remains unknown; do not activate distinct protected Play/Direct targeting based only on the client query. No invented provider/attestation infrastructure.
5. C40 — the nonliteral route decorator in `pwa_manual_aggregate_refresh.py:19,96` resolves to `/api/internal/admin-pwa/analytics/refresh`; separate server-secret/origin/feature-gate contract, not browser-session or MCP write permission. Preserve.
6. C01/C02/C03 — indexed authority references include non-authorization roles (notification fanout, analytics/admin exclusion, legacy Bot); never bulk replace `admin_id_list` or Telegram identifiers. Migrate only the verified administrative authority consumers; preserve signed proof, immediate revocation, actual owner recovery review and read-only MCP.

### 13.3 Gate status

Repository source access and **mechanical declaration inventory/classification** are complete for the scanned scope. This is substantial closure of the previous W0 source-access blocker. The narrower semantic dependency signoff is still open: inspect indirect factory/callback edges and shared-command branches, exact writer/key/model → consumer and migration semantics, especially receipt/QR/proof, authorization and notification scopes; review all 46 command discriminator values in context, rather than equating a group assignment with complete action parity. Owner recovery/grant policy, runtime resource/capability evidence and real device/provider verification remain separate gates. The actual OpenSpec CLI artifacts and strict validation have not been performed. No W1–W5 runtime implementation, merge, or deploy is authorized by this source audit. Keep this PR draft until required gates close; no additional prose-only plan versions.


## 14. Official OpenSpec artifact generation and semantic review

The prior CLI-access blocker is superseded by actual GitHub Actions execution in the pinned repository. Official `@fission-ai/openspec@2.0.0` installed, correct repo context resolved and `openspec new change unified-admin-control-center` succeeded in [run 47353735544](https://github.com/akbarholturaev11-lang/HSK-AI-Bot/actions/runs/47353735544). [Run 47354177789](https://github.com/akbarholturaev11-lang/HSK-AI-Bot/actions/runs/47354177789) inspected actual existing capability specs, populated proposal and obtained official dependent specs/design instructions. The generated change metadata, proposal, seven capability deltas (four existing capabilities extended, three new behavior contracts) and design are in commit `50ceed8303a07a0128bff4b0d49e854d8a98d276`. [Run 47354949178](https://github.com/akbarholturaev11-lang/HSK-AI-Bot/actions/runs/47354949178) confirmed both design and specs dependencies ready and obtained actual tasks instructions; populated tasks follow these returned paths and format.

The [source ledger](UNIFIED_ADMIN_W0_SOURCE_LEDGER.md) now records exact effects of all 46 enumerated typed discriminator values, additional triage/reconciliation/payout/QR/template paths, concrete setting families, injected delivery/media callbacks, existing migration/authority and destination-record boundaries. This closes those semantic dispatch review items without claiming every indirect runtime behavior or live provider outcome. Keep current 43 groups, 46 findings, D01–D26 and S01–S40 intact.

The canonical proposed change is [unified-admin-control-center](../../openspec/changes/unified-admin-control-center/proposal.md). Its [tasks.md](../../openspec/changes/unified-admin-control-center/tasks.md) is the single execution checklist; this document and source ledger are supporting evidence. Do not start a parallel checklist or new plan version. W0 remaining: exact unresolved dynamic linkage/action parity, owner recovery/authority and monetary approval, actual staging resource/private storage/capability evidence, D26 final minimum-artifact review. A passing CLI verifies spec structure and scenario syntax only. No application tests, runtime implementation, main merge, new infrastructure or production activation by this planning change.

## 15. Current main reconciliation and NXT-018 extension (2026-12-05)
Original W0 source evidence remains pinned at 43027339; current main checked at fb31766caa730e6e1c279e9fd12471c4af880e0b. The latest NXT-018 mandatory admin compatibility clause is preserved and expanded by D27. S41–S44 and the official tasks/specs are the additional acceptance authority. Existing D01–D26, S01–S40 and source ledger are retained. Current main synchronization does not constitute a fresh whole-repo semantic audit or runtime QA. All implementation gates remain open. Earlier strict validation applies only to its recorded old SHA; revalidate the updated change before promoting. Shop is not activated; exact actual business values are not stored in this public repository.

## 16.5 Admin entry inventory (2026-12-17, main `f5966e9df`)

W0 task 1.2.1, pinned to `f5966e9df6f1103a4fe34590f1ec7e2f2e356c22`.
Numbering follows the 2026-12-17 execution plan. This is a source snapshot,
not a new checklist or evidence of deployed access, feature parity or removal readiness.
The [original source ledger](UNIFIED_ADMIN_W0_SOURCE_LEDGER.md) stays pinned to its own revision.

**393 declarations: 173 HTTP + 220 Telegram.** Count one decorator, not one button,
payload variant or stored setting. HTTP includes the legacy shell, 52 Mini App API
routes and 120 Admin PWA family routes (including 10 MCP and one internal refresh
route). Telegram includes the 183 handlers in `admin*.py`, the separate
`/admin_stats` command, four operator reply handlers and the 32 release-feedback
handlers. The latter include three learner-side exclusions and a test acknowledgement;
do not retire those learner paths as admin controls. Line numbers point to decorators.
FastAPI registration: `app/main.py:823–960,1068–1077` and the nested analytics
router at `app/admin_api/pwa_read.py:458`. Telegram: `app/bot/create_bot.py:62–85`.

**Owner** is the review slice, not permission to add or delete a control:
A legacy parity, B authority, C private media and finance, D delivery,
E platform policy, F directories and reporting, G shell and navigation.
Where two slices meet, the first owns the row. No current route activates
the separately gated economics, checkout follow-up or Shop work (H–J).
PWA labels the implementation family, not browser reachability: the refresh
route is machine-only; MCP statistics are read-only. Keep the Telegram
receipt decisions (O2) and PWA approval bridge (O3). Course audio management
is excluded (O10); learner playback is not. Android release actions and
entitlement rollout require parity review, not an inferred replacement.

**Read the rows together:**

- Ad placement v2 and seven-day counters use `app/services/ad_placement_service.py:62,479`.
  Trial risk and revoke are distinct from quota settings.
- Partner rates and commission share one prompt (`app/bot/handlers/admin_partner.py:709`)
  but use six value handlers. Subscription FX has its own auto/manual controls.
- The Mini App and PWA can add manual ledger entries. The bot also edits
  manual items (`app/bot/handlers/admin.py:1792,1834,2009`).
- ALR-06 streak is a field on search and detail, not a standalone endpoint:
  `app/main.py:1833,1914,1940,2032,4565,4575`.
- Bot predicates below use normalized Python. `PANEL_CALLBACK` is expanded from
  `app/bot/handlers/admin_android.py:34`. In `admin_pwa.py:29–33` the start pattern
  matches `/start admin_pwa_<UUID>` and the callback matches
  `admin_pwa:approve:<UUID>` or `admin_pwa:deny:<UUID>`.

**W0 1.2.2 ledger cross-check (2026-12-17).** Each C-group is anchored to the
[exact declaration ledger](UNIFIED_ADMIN_W0_SOURCE_LEDGER.md#exact-entry-inventory):
`Lnnn` is the line in the V9.4 ledger, whose indexed source revision was
`43027339dce09ee95fa25a75882332219f82538c`.
Match by module + method/path or normalized handler predicate, not by an old
line number. All 386 ledger declarations join one-to-one. Six existing entries
missed by the old ledger and one newer export are mapped from current source
below. Their current decorator lines remain in the table. All 43 groups are
represented; multiple groups on one row are not multiple entries.

- **W0-R1 — C43:** `app/main.py:2216–2218` serves `app/static/admin.html`;
  compare the separate PWA shell (ledger L63–67). This is the O2 cutover,
  not a legacy API mutation.
- **W0-R2 — C39:** `app/admin_api/pwa_analytics_transport.py:29–57,67–69`
  authenticates the active owner session and renders the bounded Learning Loop
  report, not feedback analytics (C41).
- **W0-R3 — C39:** `app/bot/handlers/commands.py:656–721` reads admin-only account,
  payment and course-funnel totals. Verify metric definitions at cutover;
  its usage counts are not current active-user attribution.
- **W0-R4 — C22, with C07 on send only:** `app/bot/handlers/feedback.py:417–532`
  opens/cancels/validates a completed feedback reply, and the text handler
  sends it to its linked learner then records it on that feedback. Existing
  PWA Inbox detail/triage and a generic direct message do not prove this parity.

**How to read §2 landing.** These are task or freeze/removal checkpoints, not
claims that the row is already replaced. Narrow gaps go to 2.2–2.7. O10
excludes the 13 C42 course-audio management declarations below: no PWA
list/upload editor and no post-O2 admin editor. The existing learner voice
playback reads the same saved course-audio references and remains in place.
This only records the exclusion; it removes no app route, writer or data.
All other legacy declarations go to 2.9.1–3: require evidence of the exact
replacement or an explicit preserve/exclusion decision before any removal.
References to later sections are dependencies, not authorization to start
them or to add features to §2. Payment-receipt decisions (O2), the O3 approval
bridge and learner release-feedback consumers must survive cutover. Android
artifact/update-URL writes (C37), entitlement rollout (C34), and feedback-linked
replies (C22/C07) remain open there: the allowed-version editor, Learning Loop
settings and Inbox triage respectively are not their replacements. Do not
implement a new release console, broaden rollout, or remove these paths here.

### Legacy Mini App · HTTP (53)

|entry | file:line | legacy or PWA | owner slice (A–J) or exclusion | C-group · evidence | §2 landing |
|---|---|---|---|---|---|
| `GET /admin.html` | `app/main.py:2216` | legacy · Mini App | A · legacy shell | C43 · source W0-R1 | 2.9.2–3 · redirect only after signoff |
| `POST /api/admin-miniapp/overview` | `app/main.py:4056` | legacy · Mini App | F · overview | C39 · L187 | 2.9.1 · verify statistics; §7.2 |
| `POST /api/admin-miniapp/finance-stats` | `app/main.py:4075` | legacy · Mini App | F · finance | C30, C39 · L188 | 2.6.1–3 · manual ledger parity |
| `POST /api/admin-miniapp/sub-entry-stats` | `app/main.py:4086` | legacy · Mini App | F · subscription funnel | C39 · L189 | 2.9.1 · verify statistics; §7.2 |
| `POST /api/admin-miniapp/public-site-traffic` | `app/main.py:4112` | legacy · Mini App | F · traffic | C39 · L190 | 2.9.1 · verify statistics; §7.2 |
| `POST /api/admin-miniapp/desktop-stats` | `app/main.py:4123` | legacy · Mini App | F · historical desktop data | C39 · L191 | 2.9.1 · verify statistics; §7.2 |
| `POST /api/admin-miniapp/android-stats` | `app/main.py:4160` | legacy · Mini App | F · Android | C39 · L192 | 2.9.1 · verify statistics; §7.2 |
| `POST /api/admin-miniapp/management` | `app/main.py:4197` | legacy · Mini App | A · management overview | C43 · L193 | 2.9.1 · verify navigation; §8 |
| `POST /api/admin-miniapp/course-access/save` | `app/main.py:4209` | legacy · Mini App | A · course access | C31 · L194 | 2.9.1 · verify existing shared curriculum access |
| `POST /api/admin-miniapp/course-sales-experiment/save` | `app/main.py:4313` | legacy · Mini App | E · sales experiment | C34 · L195 | 2.9.1 · verify keep experiment assignment |
| `POST /api/admin-miniapp/desktop-promo/save` | `app/main.py:4352` | legacy · Mini App | E · existing promo | C12 · L196 | 2.9.1 · verify existing Desktop compatibility only |
| `POST /api/admin-miniapp/desktop-promo/media` | `app/main.py:4374` | legacy · Mini App | E · promo media | C12 · L197 | 2.9.1 · verify existing Desktop compatibility only |
| `POST /api/admin-miniapp/desktop-promo/media/clear` | `app/main.py:4436` | legacy · Mini App | E · promo media | C12 · L198 | 2.9.1 · verify existing Desktop compatibility only |
| `POST /api/admin-miniapp/users/search` | `app/main.py:4479` | legacy · Mini App | F · directory; A · ALR-06 streak on cards | C04 · L199 | 2.7.2–4 / 2.9.1 · card streak |
| `POST /api/admin-miniapp/users/detail` | `app/main.py:4581` | legacy · Mini App | A · ALR-06 streak in profile | C04 · L200 | 2.7.2–4 · streak |
| `POST /api/admin-miniapp/payments/review` | `app/main.py:4603` | legacy · Mini App | C · payment review | C24 · L201 | 2.9.1 · verify shared review; §4.2 |
| `POST /api/admin-miniapp/users/give-access` | `app/main.py:4628` | legacy · Mini App | C · manual grants | C06 · L202 | 2.9.1 · verify shared grants; O5 / 4.2 |
| `POST /api/admin-miniapp/users/delete` | `app/main.py:4696` | legacy · Mini App | A · user management | C05 · L203 | 2.9.1 · verify existing account controls |
| `POST /api/admin-miniapp/users/block` | `app/main.py:4752` | legacy · Mini App | A · user management | C05 · L204 | 2.9.1 · verify existing account controls |
| `POST /api/admin-miniapp/users/message` | `app/main.py:4802` | legacy · Mini App | D · direct message | C07 · L205 | 2.7.4 / 2.9.1 · profile action; §5 |
| `POST /api/admin-miniapp/prices/save` | `app/main.py:4857` | legacy · Mini App | A · shared prices | C27 · L206 | 2.9.1 · verify existing shared prices |
| `POST /api/admin-miniapp/prices/qr-upload` | `app/main.py:4892` | legacy · Mini App | C · QR media | C25 · L207 | 2.9.1 · verify QR media; §4.1.3 |
| `POST /api/admin-miniapp/hsk30/settings` | `app/main.py:4962` | legacy · Mini App | E · course settings | C32 · L208 | 2.9.1 · verify existing shared HSK 3.0 settings/results |
| `POST /api/admin-miniapp/hsk30/stats` | `app/main.py:5059` | legacy · Mini App | F · HSK 3.0 | C32 · L209 | 2.9.1 · verify existing shared HSK 3.0 settings/results |
| `POST /api/admin-miniapp/payment-details/save` | `app/main.py:5083` | legacy · Mini App | C · payment details | C28 · L210 | 2.9.1 · verify existing checkout bank details |
| `POST /api/admin-miniapp/ai-model/save` | `app/main.py:5104` | legacy · Mini App | E · shared setting | C35 · L211 | 2.9.1 · verify existing AI model limits |
| `POST /api/admin-miniapp/channels/save` | `app/main.py:5124` | legacy · Mini App | E · required Telegram channels | C38 · L212 | 2.9.1 · verify Telegram-only membership policy |
| `POST /api/admin-miniapp/help/save` | `app/main.py:5177` | legacy · Mini App | E · help settings | C36 · L213 | 2.9.1 · verify existing help/contact |
| `POST /api/admin-miniapp/portfolio/transaction` | `app/main.py:5209` | legacy · Mini App | A · manual ledger add only | C30 · L214 | 2.6.1–3 · manual ledger parity |
| `POST /api/admin-miniapp/broadcast/upload-media` | `app/main.py:5257` | legacy · Mini App | D · broadcast media | C07, C08 · L215 | 2.9.1 · verify delivery/media; §5 / campaign assets/buttons; §5–6 |
| `POST /api/admin-miniapp/broadcast/count` | `app/main.py:5293` | legacy · Mini App | D · audience | C07 · L216 | 2.9.1 · verify delivery/media; §5 |
| `POST /api/admin-miniapp/broadcast/test` | `app/main.py:5312` | legacy · Mini App | D · test delivery | C07 · L217 | 2.9.1 · verify delivery/media; §5 |
| `POST /api/admin-miniapp/broadcast/send` | `app/main.py:5346` | legacy · Mini App | D · delivery | C07 · L218 | 2.9.1 · verify delivery/media; §5 |
| `POST /api/admin-miniapp/campaigns/create` | `app/main.py:5379` | legacy · Mini App | D · campaign delivery; E · creative / discount | C08, C09, C13, C15 · L219 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 / discount; §6.3 / release; §5.5 |
| `POST /api/admin-miniapp/partners/action` | `app/main.py:5503` | legacy · Mini App | A · partner status, not rates | C16, C18 · L220 | 2.9.1 · verify existing partner decisions / existing payout lifecycle |
| `POST /api/admin-miniapp/audio/list` | `app/main.py:5536` | legacy · Mini App | Exclusion O10 · course audio management | C42 · L221 | 2.8 · exclude admin control; preserve learner playback |
| `POST /api/admin-miniapp/open-section` | `app/main.py:5561` | legacy · Mini App | A · deprecated navigation response | C43 · L222 | 2.9.1–3 · navigation cutover |
| `POST /api/admin-miniapp/notifications` | `app/main.py:5584` | legacy · Mini App | D · notice settings | C20, C21 · L223 | 2.9.1 · verify notice policy; §5.5 / keep Smart Reminder policy |
| `POST /api/admin-miniapp/notifications/save` | `app/main.py:5596` | legacy · Mini App | D · notice settings | C20, C21 · L224 | 2.9.1 · verify notice policy; §5.5 / keep Smart Reminder policy |
| `POST /api/admin-miniapp/notifications/media` | `app/main.py:5623` | legacy · Mini App | D · notice media | C20 · L225 | 2.9.1 · verify notice policy; §5.5 |
| `POST /api/admin-miniapp/notifications/media/clear` | `app/main.py:5666` | legacy · Mini App | D · notice media | C20 · L226 | 2.9.1 · verify notice policy; §5.5 |
| `POST /api/admin-miniapp/course-ads` | `app/main.py:5701` | legacy · Mini App | E · course creatives | C10 · L227 | 2.9.1 · verify course creative; §6 |
| `POST /api/admin-miniapp/course-ads/upload` | `app/main.py:5716` | legacy · Mini App | E · course creatives | C10 · L228 | 2.9.1 · verify course creative; §6 |
| `POST /api/admin-miniapp/course-ads/toggle` | `app/main.py:5819` | legacy · Mini App | E · course creatives | C10 · L229 | 2.9.1 · verify course creative; §6 |
| `POST /api/admin-miniapp/course-ads/delete` | `app/main.py:5843` | legacy · Mini App | E · course creatives | C10 · L230 | 2.9.1 · verify course creative; §6 |
| `POST /api/admin-miniapp/limits` | `app/api/admin_entitlements.py:55` | legacy · Mini App | A · shared quotas | C33 · L179 | 2.9.1 · verify existing shared quota settings |
| `POST /api/admin-miniapp/limits/save` | `app/api/admin_entitlements.py:64` | legacy · Mini App | A · shared quotas | C33 · L180 | 2.9.1 · verify existing shared quota settings |
| `POST /api/admin-miniapp/ad-placements` | `app/api/admin_entitlements.py:89` | legacy · Mini App | A · ad placements v2 + 7-day views | C11 · L181 | 2.2.1–3 · placements v2 |
| `POST /api/admin-miniapp/ad-placements/save` | `app/api/admin_entitlements.py:101` | legacy · Mini App | A · ad placements v2 | C11 · L182 | 2.2.1–3 · placements v2 |
| `POST /api/admin-miniapp/trial-risk` | `app/api/admin_entitlements.py:121` | legacy · Mini App | A · trial risk report | C33 · L183 | 2.3.1–2 · risk/revoke |
| `POST /api/admin-miniapp/trial/revoke` | `app/api/admin_entitlements.py:140` | legacy · Mini App | A · trial revocation | C33 · L184 | 2.3.1–2 · risk/revoke |
| `POST /api/admin-miniapp/entitlement-shadow` | `app/api/admin_entitlements.py:178` | legacy · Mini App | A · entitlement rollout parity review | C34 · L185 | 2.9.1 · open: rollout authority |
| `POST /api/admin-miniapp/entitlement-shadow/rollout` | `app/api/admin_entitlements.py:215` | legacy · Mini App | A · entitlement rollout parity review | C34 · L186 | 2.9.1 · open: rollout authority |

### Admin PWA and related transports · HTTP (120)

|entry | file:line | legacy or PWA | owner slice (A–J) or exclusion | C-group · evidence | §2 landing |
|---|---|---|---|---|---|
| `POST /api/admin/v1/users/prepare-access` | `app/admin_api/pwa_access_grants.py:157` | PWA | C · manual grants | C06 · L60 | existing PWA baseline |
| `POST /api/admin/v1/users/grant-access` | `app/admin_api/pwa_access_grants.py:161` | PWA | C · manual grants | C06 · L61 | existing PWA baseline |
| `POST /api/admin/v1/analytics` | `app/admin_api/pwa_analytics_transport.py:63` | PWA | F · analytics | C39 · L62 | existing PWA baseline |
| `POST /api/admin/v1/analytics/export` | `app/admin_api/pwa_analytics_transport.py:67` | PWA | F · analytics | C39 · source W0-R2 | existing PWA baseline |
| `GET /admin` | `app/admin_api/pwa_bootstrap.py:75` | PWA | G · shell | C43 · L63 | existing PWA baseline |
| `GET /admin/` | `app/admin_api/pwa_bootstrap.py:81` | PWA | G · shell | C43 · L64 | existing PWA baseline |
| `GET /admin/assets/{filename}` | `app/admin_api/pwa_bootstrap.py:93` | PWA | G · shell | C43 · L65 | existing PWA baseline |
| `GET /admin/manifest.webmanifest` | `app/admin_api/pwa_bootstrap.py:104` | PWA | G · shell | C43 · L66 | existing PWA baseline |
| `GET /admin/sw.js` | `app/admin_api/pwa_bootstrap.py:118` | PWA | G · shell | C43 · L67 | existing PWA baseline |
| `GET /api/admin/v1/me` | `app/admin_api/pwa_bootstrap.py:131` | PWA | B · session | C01 · L68 | existing PWA baseline |
| `POST /api/admin/v1/campaign-assets` | `app/admin_api/pwa_campaign_assets.py:183` | PWA | D · campaign media | C08, C09, C13, C15 · L69 | existing PWA baseline |
| `GET /api/admin/v1/campaign-assets/{asset_id}` | `app/admin_api/pwa_campaign_assets.py:258` | PWA | D · campaign media | C08, C09, C13, C15 · L70 | existing PWA baseline |
| `POST /api/admin/v1/campaigns/read` | `app/admin_api/pwa_campaigns.py:647` | PWA | D · campaign delivery; E · creative / discount | C09, C13, C15 · L71 | existing PWA baseline |
| `POST /api/admin/v1/campaigns/prepare` | `app/admin_api/pwa_campaigns.py:651` | PWA | D · campaign delivery; E · creative / discount | C09, C13, C15 · L72 | existing PWA baseline |
| `POST /api/admin/v1/campaigns/save` | `app/admin_api/pwa_campaigns.py:655` | PWA | D · campaign delivery; E · creative / discount | C09, C13, C15 · L73 | existing PWA baseline |
| `POST /api/admin/v1/channels/read` | `app/admin_api/pwa_channels.py:249` | PWA | E · required Telegram channels | C38 · L74 | existing PWA baseline |
| `POST /api/admin/v1/channels/prepare` | `app/admin_api/pwa_channels.py:252` | PWA | E · required Telegram channels | C38 · L75 | existing PWA baseline |
| `POST /api/admin/v1/channels/save` | `app/admin_api/pwa_channels.py:255` | PWA | E · required Telegram channels | C38 · L76 | existing PWA baseline |
| `POST /api/admin/v1/course-access/read` | `app/admin_api/pwa_course_access.py:193` | PWA | A · course access | C31 · L77 | existing PWA baseline |
| `POST /api/admin/v1/course-access/prepare` | `app/admin_api/pwa_course_access.py:197` | PWA | A · course access | C31 · L78 | existing PWA baseline |
| `POST /api/admin/v1/course-access/save` | `app/admin_api/pwa_course_access.py:201` | PWA | A · course access | C31 · L79 | existing PWA baseline |
| `POST /api/admin/v1/auth/telegram/complete` | `app/admin_api/pwa_enrollment_transport.py:44` | PWA | B · enrollment | C01 · L80 | existing PWA baseline |
| `POST /api/admin/v1/feedback/categories` | `app/admin_api/pwa_feedback_analytics.py:253` | PWA | F · feedback analytics | C41 · L81 | existing PWA baseline |
| `POST /api/admin/v1/feedback/categories/export` | `app/admin_api/pwa_feedback_analytics.py:257` | PWA | F · feedback analytics | C41 · L82 | existing PWA baseline |
| `POST /api/admin/v1/auth/google/start` | `app/admin_api/pwa_google_transport.py:92` | PWA | B · enrollment | C01 · L83 | existing PWA baseline |
| `GET /api/admin/v1/auth/google/callback` | `app/admin_api/pwa_google_transport.py:132` | PWA | B · enrollment | C01 · L84 | existing PWA baseline |
| `GET /api/admin/v1/auth/telegram/status` | `app/admin_api/pwa_google_transport.py:190` | PWA | B · enrollment | C01 · L85 | existing PWA baseline |
| `POST /api/admin/v1/hsk30/read` | `app/admin_api/pwa_hsk30_settings.py:231` | PWA | E · course settings | C32 · L86 | existing PWA baseline |
| `POST /api/admin/v1/hsk30/analytics` | `app/admin_api/pwa_hsk30_settings.py:235` | PWA | F · HSK 3.0 | C32 · L87 | existing PWA baseline |
| `POST /api/admin/v1/hsk30/prepare` | `app/admin_api/pwa_hsk30_settings.py:239` | PWA | E · course settings | C32 · L88 | existing PWA baseline |
| `POST /api/admin/v1/hsk30/save` | `app/admin_api/pwa_hsk30_settings.py:243` | PWA | E · course settings | C32 · L89 | existing PWA baseline |
| `GET /api/admin/v1/inbox/android/{report_id}/attachment` | `app/admin_api/pwa_inbox_attachments.py:69` | PWA | G · inbox attachment | C22 · L90 | existing PWA baseline |
| `GET /api/admin/v1/inbox/{source}/{item_id}/attachment` | `app/admin_api/pwa_inbox_attachments.py:113` | PWA | G · inbox attachment | C22 · L91 | existing PWA baseline |
| `POST /api/admin/v1/inbox/mark-all-read` | `app/admin_api/pwa_inbox_triage.py:313` | PWA | G · inbox triage | C22 · L92 | existing PWA baseline |
| `POST /api/admin/v1/inbox/triage` | `app/admin_api/pwa_inbox_triage.py:338` | PWA | G · inbox triage | C22 · L93 | existing PWA baseline |
| `POST /api/admin/v1/lava/read` | `app/admin_api/pwa_lava.py:498` | PWA | C · regional provider | C29 · L94 | existing PWA baseline |
| `POST /api/admin/v1/lava/catalog` | `app/admin_api/pwa_lava.py:502` | PWA | C · regional provider | C29 · L95 | existing PWA baseline |
| `POST /api/admin/v1/lava/prepare` | `app/admin_api/pwa_lava.py:506` | PWA | C · regional provider | C29 · L96 | existing PWA baseline |
| `POST /api/admin/v1/lava/save` | `app/admin_api/pwa_lava.py:510` | PWA | C · regional provider | C29 · L97 | existing PWA baseline |
| `POST /api/admin/v1/lava/prepare-action` | `app/admin_api/pwa_lava.py:514` | PWA | C · regional provider | C29 · L98 | existing PWA baseline |
| `POST /api/admin/v1/lava/action` | `app/admin_api/pwa_lava.py:518` | PWA | C · regional provider | C29 · L99 | existing PWA baseline |
| `POST /api/admin/v1/limits/read` | `app/admin_api/pwa_limits.py:196` | PWA | A · shared quotas | C33 · L100 | existing PWA baseline |
| `POST /api/admin/v1/limits/prepare` | `app/admin_api/pwa_limits.py:200` | PWA | A · shared quotas | C33 · L101 | existing PWA baseline |
| `POST /api/admin/v1/limits/save` | `app/admin_api/pwa_limits.py:204` | PWA | A · shared quotas | C33 · L102 | existing PWA baseline |
| `POST /api/internal/admin-pwa/analytics/refresh` | `app/admin_api/pwa_manual_aggregate_refresh.py:96` | PWA · internal | F · internal only, not cookie / MCP | C40 · L103 | existing PWA baseline |
| `POST /api/admin/v1/marketing/read` | `app/admin_api/pwa_marketing.py:976` | PWA | E · marketing settings | C08, C10, C12, C34 · L104 | existing PWA baseline |
| `POST /api/admin/v1/marketing/prepare` | `app/admin_api/pwa_marketing.py:980` | PWA | E · marketing settings | C08, C10, C12, C34 · L105 | existing PWA baseline |
| `POST /api/admin/v1/marketing/media/save` | `app/admin_api/pwa_marketing.py:984` | PWA | E · marketing settings | C08, C10, C12, C34 · L106 | existing PWA baseline |
| `POST /api/admin/v1/marketing/save` | `app/admin_api/pwa_marketing.py:1079` | PWA | E · marketing settings | C08, C10, C12, C34 · L107 | existing PWA baseline |
| `GET /oauth/authorize` | `app/admin_api/pwa_mcp_consent_transport.py:96` | PWA · MCP | B · MCP consent | C03 · L108 | existing PWA baseline |
| `POST /oauth/authorize` | `app/admin_api/pwa_mcp_consent_transport.py:141` | PWA · MCP | B · MCP consent | C03 · L109 | existing PWA baseline |
| `GET /.well-known/oauth-protected-resource` | `app/admin_api/pwa_mcp_http.py:187` | PWA · MCP | B · read-only MCP transport | C03 · L110 | existing PWA baseline |
| `GET /.well-known/oauth-authorization-server` | `app/admin_api/pwa_mcp_http.py:199` | PWA · MCP | B · read-only MCP transport | C03 · L111 | existing PWA baseline |
| `POST /oauth/token` | `app/admin_api/pwa_mcp_http.py:220` | PWA · MCP | B · read-only MCP transport | C03 · L112 | existing PWA baseline |
| `GET /mcp` | `app/admin_api/pwa_mcp_http.py:260` | PWA · MCP | B · unsupported method (405 when active) | C03 · L113 | existing PWA baseline |
| `DELETE /mcp` | `app/admin_api/pwa_mcp_http.py:267` | PWA · MCP | B · unsupported method (405 when active) | C03 · L114 | existing PWA baseline |
| `POST /mcp` | `app/admin_api/pwa_mcp_http.py:274` | PWA · MCP | B · read-only MCP transport | C03 · L115 | existing PWA baseline |
| `GET /api/admin/v1/mcp/authorizations` | `app/admin_api/pwa_mcp_management.py:131` | PWA · MCP | B · MCP access | C03 · L116 | existing PWA baseline |
| `POST /api/admin/v1/mcp/authorizations/revoke` | `app/admin_api/pwa_mcp_management.py:157` | PWA · MCP | B · MCP access | C03 · L117 | existing PWA baseline |
| `POST /api/admin/v1/notifications/read` | `app/admin_api/pwa_notifications.py:262` | PWA | D · notice settings | C20, C21 · L118 | existing PWA baseline |
| `POST /api/admin/v1/notifications/prepare` | `app/admin_api/pwa_notifications.py:264` | PWA | D · notice settings | C20, C21 · L119 | existing PWA baseline |
| `POST /api/admin/v1/notifications/save` | `app/admin_api/pwa_notifications.py:266` | PWA | D · notice settings | C20, C21 · L120 | existing PWA baseline |
| `POST /api/admin/v1/messages/read` | `app/admin_api/pwa_outbound.py:546` | PWA | D · outbound | C07 · L121 | existing PWA baseline |
| `POST /api/admin/v1/messages/prepare` | `app/admin_api/pwa_outbound.py:548` | PWA | D · outbound | C07 · L122 | existing PWA baseline |
| `POST /api/admin/v1/messages/save` | `app/admin_api/pwa_outbound.py:550` | PWA | D · outbound | C07 · L123 | existing PWA baseline |
| `POST /api/admin/v1/messages/run` | `app/admin_api/pwa_outbound.py:556` | PWA | D · outbound | C07 · L124 | existing PWA baseline |
| `POST /api/admin/v1/messages/stop` | `app/admin_api/pwa_outbound.py:562` | PWA | D · outbound | C07 · L125 | existing PWA baseline |
| `POST /api/admin/v1/messages/prepare-control` | `app/admin_api/pwa_outbound.py:564` | PWA | D · outbound | C07 · L126 | existing PWA baseline |
| `POST /api/admin/v1/messages/control` | `app/admin_api/pwa_outbound.py:566` | PWA | D · outbound | C07 · L127 | existing PWA baseline |
| `POST /api/admin/v1/partner-payouts/read` | `app/admin_api/pwa_partner_payouts.py:195` | PWA | C · partner payouts | C18 · L128 | existing PWA baseline |
| `POST /api/admin/v1/partner-payouts/prepare` | `app/admin_api/pwa_partner_payouts.py:197` | PWA | C · partner payouts | C18 · L129 | existing PWA baseline |
| `POST /api/admin/v1/partner-payouts/save` | `app/admin_api/pwa_partner_payouts.py:199` | PWA | C · partner payouts | C18 · L130 | existing PWA baseline |
| `POST /api/admin/v1/partners/read` | `app/admin_api/pwa_partners.py:255` | PWA | A · partner management, not rates | C16 · L131 | existing PWA baseline |
| `POST /api/admin/v1/partners/prepare` | `app/admin_api/pwa_partners.py:258` | PWA | A · partner management, not rates | C16 · L132 | existing PWA baseline |
| `POST /api/admin/v1/partners/save` | `app/admin_api/pwa_partners.py:261` | PWA | A · partner management, not rates | C16 · L133 | existing PWA baseline |
| `POST /api/admin/v1/payment-qr/read` | `app/admin_api/pwa_payment_qr.py:411` | PWA | C · payment QR | C25 · L134 | existing PWA baseline |
| `POST /api/admin/v1/payment-qr/prepare` | `app/admin_api/pwa_payment_qr.py:415` | PWA | C · payment QR | C25 · L135 | existing PWA baseline |
| `POST /api/admin/v1/payment-qr/media/save` | `app/admin_api/pwa_payment_qr.py:419` | PWA | C · payment QR | C25 · L136 | existing PWA baseline |
| `GET /api/admin/v1/payments/{payment_id}/receipt` | `app/admin_api/pwa_payment_receipts.py:45` | PWA | C · receipt preview | C24 · L137 | existing PWA baseline |
| `POST /api/admin/v1/payment-deliveries/read` | `app/admin_api/pwa_payment_reconciliation.py:178` | PWA | C · delivery reconciliation | C26 · L138 | existing PWA baseline |
| `POST /api/admin/v1/payment-deliveries/prepare` | `app/admin_api/pwa_payment_reconciliation.py:180` | PWA | C · delivery reconciliation | C26 · L139 | existing PWA baseline |
| `POST /api/admin/v1/payment-deliveries/save` | `app/admin_api/pwa_payment_reconciliation.py:182` | PWA | C · delivery reconciliation | C26 · L140 | existing PWA baseline |
| `POST /api/admin/v1/payments/inspect-review` | `app/admin_api/pwa_payment_review_transport.py:66` | PWA | C · payment review | C24 · L141 | existing PWA baseline |
| `POST /api/admin/v1/payments/prepare-review` | `app/admin_api/pwa_payment_review_transport.py:70` | PWA | C · payment review | C24 · L142 | existing PWA baseline |
| `POST /api/admin/v1/payments/review` | `app/admin_api/pwa_payment_review_transport.py:74` | PWA | C · payment review | C24 · L143 | existing PWA baseline |
| `POST /api/admin/v1/partner-payouts/{payout_id}/proof` | `app/admin_api/pwa_payout_completion.py:221` | PWA | C · payout proof / completion | C19 · L144 | existing PWA baseline |
| `GET /api/admin/v1/payout-proofs/{proof_id}` | `app/admin_api/pwa_payout_completion.py:258` | PWA | C · payout proof / completion | C19 · L145 | existing PWA baseline |
| `POST /api/admin/v1/partner-payouts/prepare-completion` | `app/admin_api/pwa_payout_completion.py:307` | PWA | C · payout proof / completion | C19 · L146 | existing PWA baseline |
| `POST /api/admin/v1/partner-payouts/complete` | `app/admin_api/pwa_payout_completion.py:312` | PWA | C · payout proof / completion | C19 · L147 | existing PWA baseline |
| `POST /api/admin/v1/portfolio/read` | `app/admin_api/pwa_portfolio.py:165` | PWA | A · manual ledger, add only | C30 · L148 | existing PWA baseline |
| `POST /api/admin/v1/portfolio/prepare` | `app/admin_api/pwa_portfolio.py:168` | PWA | A · manual ledger, add only | C30 · L149 | existing PWA baseline |
| `POST /api/admin/v1/portfolio/save` | `app/admin_api/pwa_portfolio.py:171` | PWA | A · manual ledger, add only | C30 · L150 | existing PWA baseline |
| `POST /api/admin/v1/push/list` | `app/admin_api/pwa_push.py:235` | PWA | B · administrator devices | C23 · L151 | existing PWA baseline |
| `POST /api/admin/v1/push/subscribe` | `app/admin_api/pwa_push.py:239` | PWA | B · administrator devices | C23 · L152 | existing PWA baseline |
| `POST /api/admin/v1/push/revoke` | `app/admin_api/pwa_push.py:243` | PWA | B · administrator devices | C23 · L153 | existing PWA baseline |
| `POST /api/admin/v1/statistics` | `app/admin_api/pwa_read.py:506` | PWA | F · statistics | C39 · L154 | existing PWA baseline |
| `POST /api/admin/v1/statistics/export` | `app/admin_api/pwa_read.py:510` | PWA | F · export | C39 · L155 | existing PWA baseline |
| `POST /api/admin/v1/users/search` | `app/admin_api/pwa_read.py:514` | PWA | F · directory | C04 · L156 | existing PWA baseline |
| `POST /api/admin/v1/users/detail` | `app/admin_api/pwa_read.py:518` | PWA | A · profile | C04 · L157 | existing PWA baseline |
| `POST /api/admin/v1/users/payments` | `app/admin_api/pwa_read.py:522` | PWA | C · payment history | C04, C24 · L158 | existing PWA baseline |
| `POST /api/admin/v1/feedback/list` | `app/admin_api/pwa_read.py:526` | PWA | F · feedback | C22, C41 · L159 | existing PWA baseline |
| `POST /api/admin/v1/inbox/list` | `app/admin_api/pwa_read.py:530` | PWA | G · inbox | C22 · L160 | existing PWA baseline |
| `POST /api/admin/v1/inbox/feedback-detail` | `app/admin_api/pwa_read.py:534` | PWA | G · inbox | C22 · L161 | existing PWA baseline |
| `POST /api/admin/v1/inbox/unread-count` | `app/admin_api/pwa_read.py:538` | PWA | G · inbox | C22 · L162 | existing PWA baseline |
| `POST /api/admin/v1/payments/list` | `app/admin_api/pwa_read.py:542` | PWA | C · payment review | C24 · L163 | existing PWA baseline |
| `POST /api/admin/v1/settings/read` | `app/admin_api/pwa_settings.py:363` | PWA | E · settings incl. Learning Loop; C · payment details | C28, C34, C35, C36, C37 · L164 | existing PWA baseline |
| `POST /api/admin/v1/settings/prepare` | `app/admin_api/pwa_settings.py:367` | PWA | E · settings incl. Learning Loop; C · payment details | C28, C34, C35, C36, C37 · L165 | existing PWA baseline |
| `POST /api/admin/v1/settings/save` | `app/admin_api/pwa_settings.py:371` | PWA | E · settings incl. Learning Loop; C · payment details | C28, C34, C35, C36, C37 · L166 | existing PWA baseline |
| `POST /api/admin/v1/auth/step-up/options` | `app/admin_api/pwa_step_up_transport.py:29` | PWA | B · step-up | C02 · L167 | existing PWA baseline |
| `POST /api/admin/v1/auth/step-up/verify` | `app/admin_api/pwa_step_up_transport.py:61` | PWA | B · step-up | C02 · L168 | existing PWA baseline |
| `POST /api/admin/v1/subscription-prices/read` | `app/admin_api/pwa_subscription_prices.py:234` | PWA | A · shared prices, not FX controls | C27 · L169 | existing PWA baseline |
| `POST /api/admin/v1/subscription-prices/prepare` | `app/admin_api/pwa_subscription_prices.py:238` | PWA | A · shared prices, not FX controls | C27 · L170 | existing PWA baseline |
| `POST /api/admin/v1/subscription-prices/save` | `app/admin_api/pwa_subscription_prices.py:242` | PWA | A · shared prices, not FX controls | C27 · L171 | existing PWA baseline |
| `POST /api/admin/v1/users/prepare-management` | `app/admin_api/pwa_user_management.py:195` | PWA | A · user management | C05 · L172 | existing PWA baseline |
| `POST /api/admin/v1/users/manage` | `app/admin_api/pwa_user_management.py:199` | PWA | A · user management | C05 · L173 | existing PWA baseline |
| `POST /api/admin/v1/auth/passkey/login/options` | `app/admin_api/pwa_webauthn_login_transport.py:37` | PWA | B · passkey session | C01, C02 · L174 | existing PWA baseline |
| `POST /api/admin/v1/auth/passkey/login/verify` | `app/admin_api/pwa_webauthn_login_transport.py:64` | PWA | B · passkey session | C01, C02 · L175 | existing PWA baseline |
| `POST /api/admin/v1/auth/logout` | `app/admin_api/pwa_webauthn_login_transport.py:100` | PWA | B · passkey session | C01, C02 · L176 | existing PWA baseline |
| `POST /api/admin/v1/auth/passkey/register/options` | `app/admin_api/pwa_webauthn_transport.py:60` | PWA | B · passkey enrollment | C01, C02 · L177 | existing PWA baseline |
| `POST /api/admin/v1/auth/passkey/register/verify` | `app/admin_api/pwa_webauthn_transport.py:91` | PWA | B · passkey enrollment | C01, C02 · L178 | existing PWA baseline |

### Telegram · admin.py (46)

|entry | file:line | legacy or PWA | owner slice (A–J) or exclusion | C-group · evidence | §2 landing |
|---|---|---|---|---|---|
| `message(Command('admin'))` | `app/bot/handlers/admin.py:1119` | legacy · Telegram | A · legacy menu | C43 · L231 | 2.9.1–3 · navigation cutover |
| `callback_query(F.data == 'adm:entry')` | `app/bot/handlers/admin.py:1130` | legacy · Telegram | A · legacy menu | C43 · L232 | 2.9.1–3 · navigation cutover |
| `callback_query(F.data == 'adm:menu')` | `app/bot/handlers/admin.py:1145` | legacy · Telegram | A · legacy menu | C43 · L233 | 2.9.1–3 · navigation cutover |
| `callback_query(F.data == 'adm:portfolio')` | `app/bot/handlers/admin.py:1160` | legacy · Telegram | A · manual ledger | C30 · L234 | 2.6.1–3 · manual ledger parity |
| `callback_query(F.data == 'adm:user_search_info')` | `app/bot/handlers/admin.py:1178` | legacy · Telegram | F · directory | C04 · L235 | 2.9.1 · verify directory; §7.1 |
| `message(Command('user'))` | `app/bot/handlers/admin.py:1194` | legacy · Telegram | F · directory | C04 · L236 | 2.9.1 · verify directory; §7.1 |
| `callback_query(F.data == 'adm:prices')` | `app/bot/handlers/admin.py:1223` | legacy · Telegram | A · shared prices | C27 · L237 | 2.9.1 · verify existing shared prices |
| `callback_query(F.data.startswith('adm:price_set:'))` | `app/bot/handlers/admin.py:1238` | legacy · Telegram | A · shared prices | C27 · L238 | 2.9.1 · verify existing shared prices |
| `message(StateFilter(AdminPriceStates.waiting_amount))` | `app/bot/handlers/admin.py:1268` | legacy · Telegram | A · shared prices | C27 · L239 | 2.9.1 · verify existing shared prices |
| `message(StateFilter(AdminPriceStates.waiting_qr_code), F.photo)` | `app/bot/handlers/admin.py:1335` | legacy · Telegram | C · QR media | C25 · L240 | 2.9.1 · verify QR media; §4.1.3 |
| `message(StateFilter(AdminPriceStates.waiting_qr_code))` | `app/bot/handlers/admin.py:1388` | legacy · Telegram | C · QR media | C25 · L241 | 2.9.1 · verify QR media; §4.1.3 |
| `callback_query(F.data.startswith('adm:visa_rate_auto:'))` | `app/bot/handlers/admin.py:1396` | legacy · Telegram | A · FX auto / manual | C27 · L242 | 2.5.1–2 · FX parity |
| `callback_query(F.data.startswith('adm:visa_rate_set:'))` | `app/bot/handlers/admin.py:1414` | legacy · Telegram | A · FX auto / manual | C27 · L243 | 2.5.1–2 · FX parity |
| `message(StateFilter(AdminPriceStates.waiting_rate))` | `app/bot/handlers/admin.py:1441` | legacy · Telegram | A · FX auto / manual | C27 · L244 | 2.5.1–2 · FX parity |
| `callback_query(F.data == 'adm:payment_details')` | `app/bot/handlers/admin.py:1481` | legacy · Telegram | C · payment details | C28 · L245 | 2.9.1 · verify existing checkout bank details |
| `message(StateFilter(AdminPriceStates.waiting_payment_details))` | `app/bot/handlers/admin.py:1502` | legacy · Telegram | C · payment details | C28 · L246 | 2.9.1 · verify existing checkout bank details |
| `callback_query(F.data.in_({'adm:help_settings', 'adm:support_contact'}))` | `app/bot/handlers/admin.py:1527` | legacy · Telegram | E · help settings | C36 · L247 | 2.9.1 · verify existing help/contact |
| `callback_query(F.data.startswith('adm:help_link:'))` | `app/bot/handlers/admin.py:1542` | legacy · Telegram | E · help settings | C36 · L248 | 2.9.1 · verify existing help/contact |
| `message(StateFilter(AdminHelpStates.waiting_link))` | `app/bot/handlers/admin.py:1582` | legacy · Telegram | E · help settings | C36 · L249 | 2.9.1 · verify existing help/contact |
| `callback_query(F.data == 'adm:channels')` | `app/bot/handlers/admin.py:1653` | legacy · Telegram | E · required Telegram channels | C38 · L250 | 2.9.1 · verify Telegram-only membership policy |
| `callback_query(F.data.startswith('adm:channels_mode:'))` | `app/bot/handlers/admin.py:1664` | legacy · Telegram | E · required Telegram channels | C38 · L251 | 2.9.1 · verify Telegram-only membership policy |
| `callback_query(F.data == 'adm:channel_add')` | `app/bot/handlers/admin.py:1678` | legacy · Telegram | E · required Telegram channels | C38 · L252 | 2.9.1 · verify Telegram-only membership policy |
| `message(StateFilter(AdminRequiredChannelStates.waiting_channel))` | `app/bot/handlers/admin.py:1698` | legacy · Telegram | E · required Telegram channels | C38 · L253 | 2.9.1 · verify Telegram-only membership policy |
| `callback_query(F.data.startswith('adm:channel_toggle:'))` | `app/bot/handlers/admin.py:1728` | legacy · Telegram | E · required Telegram channels | C38 · L254 | 2.9.1 · verify Telegram-only membership policy |
| `callback_query(F.data.startswith('adm:channel_delete:'))` | `app/bot/handlers/admin.py:1747` | legacy · Telegram | E · required Telegram channels | C38 · L255 | 2.9.1 · verify Telegram-only membership policy |
| `callback_query(F.data == 'adm:portfolio_history')` | `app/bot/handlers/admin.py:1763` | legacy · Telegram | A · manual ledger | C30 · L256 | 2.6.1–3 · manual ledger parity |
| `callback_query(F.data.startswith('adm:portfolio_edit:'))` | `app/bot/handlers/admin.py:1780` | legacy · Telegram | A · portfolio edit (manual) | C30 · L257 | 2.6.1–3 · manual ledger parity |
| `callback_query(F.data.startswith('adm:portfolio_edit_type:'))` | `app/bot/handlers/admin.py:1818` | legacy · Telegram | A · portfolio edit (manual) | C30 · L258 | 2.6.1–3 · manual ledger parity |
| `callback_query(F.data == 'adm:portfolio_expense_info')` | `app/bot/handlers/admin.py:1864` | legacy · Telegram | A · manual ledger | C30 · L259 | 2.6.1–3 · manual ledger parity |
| `callback_query(F.data == 'adm:portfolio_profit_info')` | `app/bot/handlers/admin.py:1877` | legacy · Telegram | A · manual ledger | C30 · L260 | 2.6.1–3 · manual ledger parity |
| `callback_query(F.data == 'adm:portfolio_cancel')` | `app/bot/handlers/admin.py:1890` | legacy · Telegram | A · manual ledger | C30 · L261 | 2.6.1–3 · manual ledger parity |
| `message(Command('portfolio_expense'))` | `app/bot/handlers/admin.py:1908` | legacy · Telegram | A · manual ledger | C30 · L262 | 2.6.1–3 · manual ledger parity |
| `message(Command('portfolio_profit'))` | `app/bot/handlers/admin.py:1920` | legacy · Telegram | A · manual ledger | C30 · L263 | 2.6.1–3 · manual ledger parity |
| `message(StateFilter(AdminPortfolioStates.waiting_amount))` | `app/bot/handlers/admin.py:1932` | legacy · Telegram | A · manual ledger | C30 · L264 | 2.6.1–3 · manual ledger parity |
| `message(StateFilter(AdminPortfolioStates.waiting_reason))` | `app/bot/handlers/admin.py:1974` | legacy · Telegram | A · manual ledger | C30 · L265 | 2.6.1–3 · manual ledger parity |
| `callback_query(F.data == 'adm:stats')` | `app/bot/handlers/admin.py:2060` | legacy · Telegram | F · statistics | C39 · L266 | 2.9.1 · verify statistics; §7.2 |
| `callback_query(F.data == 'adm:feedback_stats')` | `app/bot/handlers/admin.py:2300` | legacy · Telegram | F · statistics | C41 · L267 | 2.9.1 · verify existing feedback statistics |
| `callback_query(F.data == 'adm:deleteuser_info')` | `app/bot/handlers/admin.py:2431` | legacy · Telegram | A · user management | C05 · L268 | 2.9.1 · verify existing account controls |
| `message(StateFilter(AdminUserStates.waiting_delete_user_id))` | `app/bot/handlers/admin.py:2469` | legacy · Telegram | A · user management | C05 · L269 | 2.9.1 · verify existing account controls |
| `message(Command('deleteuser'))` | `app/bot/handlers/admin.py:2526` | legacy · Telegram | A · user management | C05 · L270 | 2.9.1 · verify existing account controls |
| `callback_query(F.data == 'adm:broadcast_info')` | `app/bot/handlers/admin.py:2551` | legacy · Telegram | D · broadcast | C07 · L271 | 2.9.1 · verify delivery/media; §5 |
| `message(Command('broadcast_all'))` | `app/bot/handlers/admin.py:2560` | legacy · Telegram | D · broadcast | C07 · L272 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data == 'adm:giveaccess_info')` | `app/bot/handlers/admin.py:2585` | legacy · Telegram | C · manual grants | C06 · L273 | 2.9.1 · verify shared grants; O5 / 4.2 |
| `message(Command('audio_list'))` | `app/bot/handlers/admin.py:2603` | legacy · Telegram | Exclusion O10 · course audio management | C42 · L274 | 2.8 · exclude admin control; preserve learner playback |
| `message(F.voice \| F.audio \| F.document)` | `app/bot/handlers/admin.py:2638` | legacy · Telegram | Exclusion O10 · course audio management | C42 · L275 | 2.8 · exclude admin control; preserve learner playback |
| `message(Command('giveaccess'))` | `app/bot/handlers/admin.py:2698` | legacy · Telegram | C · manual grants | C06 · L276 | 2.9.1 · verify shared grants; O5 / 4.2 |

### Telegram · admin_ads.py (26)

|entry | file:line | legacy or PWA | owner slice (A–J) or exclusion | C-group · evidence | §2 landing |
|---|---|---|---|---|---|
| `message(Command('ads'))` | `app/bot/handlers/admin_ads.py:365` | legacy · Telegram | E · ad campaign | C08, C09 · L277 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data == 'adm:ads_panel')` | `app/bot/handlers/admin_ads.py:378` | legacy · Telegram | E · ad campaign | C08, C09 · L278 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data == 'ads:new')` | `app/bot/handlers/admin_ads.py:394` | legacy · Telegram | E · ad campaign | C08, C09 · L279 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `message(StateFilter(AdCampaignStates.waiting_title))` | `app/bot/handlers/admin_ads.py:410` | legacy · Telegram | E · ad campaign | C08, C09 · L280 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `message(StateFilter(AdCampaignStates.waiting_content))` | `app/bot/handlers/admin_ads.py:438` | legacy · Telegram | E · ad campaign | C08, C09 · L281 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data == 'ads:button:none')` | `app/bot/handlers/admin_ads.py:493` | legacy · Telegram | E · ad campaign | C08, C09 · L282 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data.startswith('ads:button:'))` | `app/bot/handlers/admin_ads.py:515` | legacy · Telegram | E · ad campaign | C08, C09 · L283 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `message(StateFilter(AdCampaignStates.waiting_button_url))` | `app/bot/handlers/admin_ads.py:554` | legacy · Telegram | E · ad campaign | C08, C09 · L284 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data == 'ads:button_text_default')` | `app/bot/handlers/admin_ads.py:581` | legacy · Telegram | E · ad campaign | C08, C09 · L285 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `message(StateFilter(AdCampaignStates.waiting_button_text))` | `app/bot/handlers/admin_ads.py:612` | legacy · Telegram | E · ad campaign | C08, C09 · L286 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data.startswith('ads:duration:'))` | `app/bot/handlers/admin_ads.py:660` | legacy · Telegram | E · ad campaign | C08, C09 · L287 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `message(StateFilter(AdCampaignStates.waiting_custom_duration))` | `app/bot/handlers/admin_ads.py:688` | legacy · Telegram | E · ad campaign | C08, C09 · L288 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data.startswith('ads:count:'))` | `app/bot/handlers/admin_ads.py:717` | legacy · Telegram | E · ad campaign | C08, C09 · L289 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `message(StateFilter(AdCampaignStates.waiting_send_count))` | `app/bot/handlers/admin_ads.py:737` | legacy · Telegram | E · ad campaign | C08, C09 · L290 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data.startswith('ads:lang:'))` | `app/bot/handlers/admin_ads.py:752` | legacy · Telegram | E · ad campaign | C08, C09 · L291 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data == 'ads:lang_done')` | `app/bot/handlers/admin_ads.py:778` | legacy · Telegram | E · ad campaign | C08, C09 · L292 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data.startswith('ads:track:'))` | `app/bot/handlers/admin_ads.py:793` | legacy · Telegram | E · ad campaign | C08, C09 · L293 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data.startswith('ads:level:'))` | `app/bot/handlers/admin_ads.py:814` | legacy · Telegram | E · ad campaign | C08, C09 · L294 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data.startswith('ads:active:'))` | `app/bot/handlers/admin_ads.py:844` | legacy · Telegram | E · ad campaign | C08, C09 · L295 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data.startswith('ads:start:'))` | `app/bot/handlers/admin_ads.py:861` | legacy · Telegram | E · ad campaign | C08, C09 · L296 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `message(StateFilter(AdCampaignStates.waiting_start_at))` | `app/bot/handlers/admin_ads.py:883` | legacy · Telegram | E · ad campaign | C08, C09 · L297 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data == 'ads:test')` | `app/bot/handlers/admin_ads.py:918` | legacy · Telegram | E · ad campaign | C08, C09 · L298 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data == 'ads:confirm')` | `app/bot/handlers/admin_ads.py:955` | legacy · Telegram | E · ad campaign | C08, C09 · L299 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data == 'ads:list')` | `app/bot/handlers/admin_ads.py:1000` | legacy · Telegram | E · ad campaign | C08, C09 · L300 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data.startswith('ads:disable:'))` | `app/bot/handlers/admin_ads.py:1047` | legacy · Telegram | E · ad campaign | C08, C09 · L301 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |
| `callback_query(F.data == 'ads:cancel')` | `app/bot/handlers/admin_ads.py:1068` | legacy · Telegram | E · ad campaign | C08, C09 · L302 | 2.9.1 · verify campaign assets/buttons; §5–6 / campaign delivery; §5.4 |

### Telegram · admin_android.py (13)

|entry | file:line | legacy or PWA | owner slice (A–J) or exclusion | C-group · evidence | §2 landing |
|---|---|---|---|---|---|
| `message(Command('admin_android'))` | `app/bot/handlers/admin_android.py:176` | legacy · Telegram | A · Android release parity review, no new console | C37 · L303 | 2.9.1 · open: Android release controls |
| `callback_query(F.data == 'adm:android_panel')` | `app/bot/handlers/admin_android.py:189` | legacy · Telegram | A · Android release parity review, no new console | C37 · L304 | 2.9.1 · open: Android release controls |
| `callback_query(F.data == 'adm_android:upload')` | `app/bot/handlers/admin_android.py:198` | legacy · Telegram | A · Android release parity review, no new console | C37 · L305 | 2.9.1 · open: Android release controls |
| `message(StateFilter(AdminAndroidStates.waiting_for_apk), F.document)` | `app/bot/handlers/admin_android.py:215` | legacy · Telegram | A · Android release parity review, no new console | C37 · L306 | 2.9.1 · open: Android release controls |
| `message(StateFilter(AdminAndroidStates.waiting_for_apk), F.photo \| F.video \| F.audio \| F.voice \| F.animation)` | `app/bot/handlers/admin_android.py:277` | legacy · Telegram | A · Android release parity review, no new console | C37 · L307 | 2.9.1 · open: Android release controls |
| `message(StateFilter(AdminAndroidStates.waiting_for_version), F.text)` | `app/bot/handlers/admin_android.py:298` | legacy · Telegram | A · Android release parity review, no new console | C37 · L308 | 2.9.1 · open: Android release controls |
| `callback_query(F.data == 'adm_android:retype')` | `app/bot/handlers/admin_android.py:336` | legacy · Telegram | A · Android release parity review, no new console | C37 · L309 | 2.9.1 · open: Android release controls |
| `callback_query(F.data == 'adm_android:publish')` | `app/bot/handlers/admin_android.py:350` | legacy · Telegram | A · Android release parity review, no new console | C37 · L310 | 2.9.1 · open: Android release controls |
| `callback_query(F.data == 'adm_android:preview')` | `app/bot/handlers/admin_android.py:385` | legacy · Telegram | A · Android release parity review, no new console | C37 · L311 | 2.9.1 · open: Android release controls |
| `callback_query(F.data == 'adm_android:set_update_url')` | `app/bot/handlers/admin_android.py:403` | legacy · Telegram | E · Android update URL | C37 · L312 | 2.9.1 · open: Android release controls |
| `message(StateFilter(AdminAndroidStates.waiting_for_update_url), F.text)` | `app/bot/handlers/admin_android.py:421` | legacy · Telegram | E · Android update URL | C37 · L313 | 2.9.1 · open: Android release controls |
| `callback_query(F.data == 'adm_android:clear_update_url')` | `app/bot/handlers/admin_android.py:438` | legacy · Telegram | E · Android update URL | C37 · L314 | 2.9.1 · open: Android release controls |
| `callback_query(F.data == 'adm_android:withdraw')` | `app/bot/handlers/admin_android.py:453` | legacy · Telegram | A · Android release parity review, no new console | C37 · L315 | 2.9.1 · open: Android release controls |

### Telegram · admin_audio.py (10)

|entry | file:line | legacy or PWA | owner slice (A–J) or exclusion | C-group · evidence | §2 landing |
|---|---|---|---|---|---|
| `message(Command('admin_audio'))` | `app/bot/handlers/admin_audio.py:203` | legacy · Telegram | Exclusion O10 · course audio management | C42 · L316 | 2.8 · exclude admin control; preserve learner playback |
| `callback_query(F.data == 'adm:audio_panel')` | `app/bot/handlers/admin_audio.py:215` | legacy · Telegram | Exclusion O10 · course audio management | C42 · L317 | 2.8 · exclude admin control; preserve learner playback |
| `callback_query(F.data == 'adm_audio:back_levels')` | `app/bot/handlers/admin_audio.py:230` | legacy · Telegram | Exclusion O10 · course audio management | C42 · L318 | 2.8 · exclude admin control; preserve learner playback |
| `callback_query(F.data == 'adm_audio:stats')` | `app/bot/handlers/admin_audio.py:245` | legacy · Telegram | Exclusion O10 · course audio management | C42 · L319 | 2.8 · exclude admin control; preserve learner playback |
| `callback_query(F.data.startswith('adm_audio:level:'))` | `app/bot/handlers/admin_audio.py:322` | legacy · Telegram | Exclusion O10 · course audio management | C42 · L320 | 2.8 · exclude admin control; preserve learner playback |
| `callback_query(F.data.startswith('adm_audio:page:'))` | `app/bot/handlers/admin_audio.py:332` | legacy · Telegram | Exclusion O10 · course audio management | C42 · L321 | 2.8 · exclude admin control; preserve learner playback |
| `callback_query(F.data.startswith('adm_audio:lesson:'))` | `app/bot/handlers/admin_audio.py:346` | legacy · Telegram | Exclusion O10 · course audio management | C42 · L322 | 2.8 · exclude admin control; preserve learner playback |
| `callback_query(F.data.startswith('adm_audio:upload:'))` | `app/bot/handlers/admin_audio.py:389` | legacy · Telegram | Exclusion O10 · course audio management | C42 · L323 | 2.8 · exclude admin control; preserve learner playback |
| `message(StateFilter(AdminAudioStates.waiting_for_audio), F.voice \| F.audio \| F.document)` | `app/bot/handlers/admin_audio.py:435` | legacy · Telegram | Exclusion O10 · course audio management | C42 · L324 | 2.8 · exclude admin control; preserve learner playback |
| `message(StateFilter(AdminAudioStates.waiting_for_audio))` | `app/bot/handlers/admin_audio.py:508` | legacy · Telegram | Exclusion O10 · course audio management | C42 · L325 | 2.8 · exclude admin control; preserve learner playback |

### Telegram · admin_broadcast.py (25)

|entry | file:line | legacy or PWA | owner slice (A–J) or exclusion | C-group · evidence | §2 landing |
|---|---|---|---|---|---|
| `message(Command('broadcast'))` | `app/bot/handlers/admin_broadcast.py:358` | legacy · Telegram | D · broadcast | C07 · L326 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data.startswith('bc:section:'))` | `app/bot/handlers/admin_broadcast.py:368` | legacy · Telegram | D · broadcast | C07 · L327 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data.startswith('bc:lang:'))` | `app/bot/handlers/admin_broadcast.py:380` | legacy · Telegram | D · broadcast | C07 · L328 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data.startswith('bc:status:'))` | `app/bot/handlers/admin_broadcast.py:402` | legacy · Telegram | D · broadcast | C07 · L329 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data.startswith('bc:track:'))` | `app/bot/handlers/admin_broadcast.py:416` | legacy · Telegram | D · broadcast | C07 · L330 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data.startswith('bc:level:'))` | `app/bot/handlers/admin_broadcast.py:421` | legacy · Telegram | D · broadcast | C07 · L331 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data.startswith('bc:mode:'))` | `app/bot/handlers/admin_broadcast.py:448` | legacy · Telegram | D · broadcast | C07 · L332 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data.startswith('bc:paystatus:'))` | `app/bot/handlers/admin_broadcast.py:453` | legacy · Telegram | D · broadcast | C07 · L333 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data.startswith('bc:paymethod:'))` | `app/bot/handlers/admin_broadcast.py:458` | legacy · Telegram | D · broadcast | C07 · L334 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data.startswith('bc:plan:'))` | `app/bot/handlers/admin_broadcast.py:463` | legacy · Telegram | D · broadcast | C07 · L335 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data.startswith('bc:discount:'))` | `app/bot/handlers/admin_broadcast.py:468` | legacy · Telegram | D · broadcast | C07 · L336 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data.startswith('bc:promo:'))` | `app/bot/handlers/admin_broadcast.py:473` | legacy · Telegram | D · broadcast | C07 · L337 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data.startswith('bc:activity:'))` | `app/bot/handlers/admin_broadcast.py:478` | legacy · Telegram | D · broadcast | C07 · L338 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data == 'bc:enter_text')` | `app/bot/handlers/admin_broadcast.py:485` | legacy · Telegram | D · broadcast | C07 · L339 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data == 'bc:target_user')` | `app/bot/handlers/admin_broadcast.py:504` | legacy · Telegram | D · broadcast | C07 · L340 | 2.9.1 · verify delivery/media; §5 |
| `message(StateFilter(BroadcastStates.waiting_for_target))` | `app/bot/handlers/admin_broadcast.py:522` | legacy · Telegram | D · broadcast | C07 · L341 | 2.9.1 · verify delivery/media; §5 |
| `message(StateFilter(BroadcastStates.waiting_for_text))` | `app/bot/handlers/admin_broadcast.py:551` | legacy · Telegram | D · broadcast | C07 · L342 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data == 'bc:button:none')` | `app/bot/handlers/admin_broadcast.py:599` | legacy · Telegram | D · broadcast | C07 · L343 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data.startswith('bc:button:'))` | `app/bot/handlers/admin_broadcast.py:615` | legacy · Telegram | D · broadcast | C07 · L344 | 2.9.1 · verify delivery/media; §5 |
| `message(StateFilter(BroadcastStates.waiting_for_button_url))` | `app/bot/handlers/admin_broadcast.py:654` | legacy · Telegram | D · broadcast | C07 · L345 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data == 'bc:button_text_default')` | `app/bot/handlers/admin_broadcast.py:681` | legacy · Telegram | D · broadcast | C07 · L346 | 2.9.1 · verify delivery/media; §5 |
| `message(StateFilter(BroadcastStates.waiting_for_button_text))` | `app/bot/handlers/admin_broadcast.py:706` | legacy · Telegram | D · broadcast | C07 · L347 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data == 'bc:test')` | `app/bot/handlers/admin_broadcast.py:750` | legacy · Telegram | D · broadcast | C07 · L348 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data == 'bc:confirm')` | `app/bot/handlers/admin_broadcast.py:797` | legacy · Telegram | D · broadcast | C07 · L349 | 2.9.1 · verify delivery/media; §5 |
| `callback_query(F.data == 'bc:cancel')` | `app/bot/handlers/admin_broadcast.py:920` | legacy · Telegram | D · broadcast | C07 · L350 | 2.9.1 · verify delivery/media; §5 |

### Telegram · admin_discount.py (28)

|entry | file:line | legacy or PWA | owner slice (A–J) or exclusion | C-group · evidence | §2 landing |
|---|---|---|---|---|---|
| `callback_query(F.data == 'adm:discount_panel')` | `app/bot/handlers/admin_discount.py:418` | legacy · Telegram | E · discount | C13 · L351 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data == 'disc:new')` | `app/bot/handlers/admin_discount.py:445` | legacy · Telegram | E · discount | C13 · L352 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data == 'disc:target')` | `app/bot/handlers/admin_discount.py:461` | legacy · Telegram | E · discount | C13 · L353 | 2.9.1 · verify discount; §6.3 |
| `message(StateFilter(DiscountStates.waiting_target_identifier))` | `app/bot/handlers/admin_discount.py:479` | legacy · Telegram | E · discount | C13 · L354 | 2.9.1 · verify discount; §6.3 |
| `message(StateFilter(DiscountStates.waiting_title))` | `app/bot/handlers/admin_discount.py:521` | legacy · Telegram | E · discount | C13 · L355 | 2.9.1 · verify discount; §6.3 |
| `message(StateFilter(DiscountStates.waiting_percent))` | `app/bot/handlers/admin_discount.py:552` | legacy · Telegram | E · discount | C13 · L356 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data.startswith('disc:duration:'))` | `app/bot/handlers/admin_discount.py:595` | legacy · Telegram | E · discount | C13 · L357 | 2.9.1 · verify discount; §6.3 |
| `message(StateFilter(DiscountStates.waiting_custom_duration))` | `app/bot/handlers/admin_discount.py:634` | legacy · Telegram | E · discount | C13 · L358 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data.startswith('disc:status:'))` | `app/bot/handlers/admin_discount.py:684` | legacy · Telegram | E · discount | C13 · L359 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data.startswith('disc:lang:'))` | `app/bot/handlers/admin_discount.py:700` | legacy · Telegram | E · discount | C13 · L360 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data.startswith('disc:method:'))` | `app/bot/handlers/admin_discount.py:720` | legacy · Telegram | E · discount | C13 · L361 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data.startswith('disc:plan:'))` | `app/bot/handlers/admin_discount.py:737` | legacy · Telegram | E · discount | C13 · L362 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data.startswith('disc:start:'))` | `app/bot/handlers/admin_discount.py:758` | legacy · Telegram | E · discount | C13 · L363 | 2.9.1 · verify discount; §6.3 |
| `message(StateFilter(DiscountStates.waiting_start_at))` | `app/bot/handlers/admin_discount.py:789` | legacy · Telegram | E · discount | C13 · L364 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data.startswith('disc:usage:'))` | `app/bot/handlers/admin_discount.py:826` | legacy · Telegram | E · discount | C13 · L365 | 2.9.1 · verify discount; §6.3 |
| `message(StateFilter(DiscountStates.waiting_repeat_days))` | `app/bot/handlers/admin_discount.py:854` | legacy · Telegram | E · discount | C13 · L366 | 2.9.1 · verify discount; §6.3 |
| `message(StateFilter(DiscountStates.waiting_quota))` | `app/bot/handlers/admin_discount.py:892` | legacy · Telegram | E · discount | C13 · L367 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data.startswith('disc:notify:'))` | `app/bot/handlers/admin_discount.py:934` | legacy · Telegram | E · discount | C13, C14 · L368 | 2.9.1 · verify discount; §6.3 / discount delivery; §5.5 |
| `callback_query(F.data == 'disc:notify_media_skip')` | `app/bot/handlers/admin_discount.py:980` | legacy · Telegram | E · discount | C13, C14 · L369 | 2.9.1 · verify discount; §6.3 / discount delivery; §5.5 |
| `message(StateFilter(DiscountStates.waiting_notify_media))` | `app/bot/handlers/admin_discount.py:999` | legacy · Telegram | E · discount | C13, C14 · L370 | 2.9.1 · verify discount; §6.3 / discount delivery; §5.5 |
| `message(StateFilter(DiscountStates.waiting_payment_qr), F.photo)` | `app/bot/handlers/admin_discount.py:1042` | legacy · Telegram | C · QR media; E · discount | C13, C25 · L371 | 2.9.1 · verify discount; §6.3 / QR media; §4.1.3 |
| `message(StateFilter(DiscountStates.waiting_payment_qr))` | `app/bot/handlers/admin_discount.py:1070` | legacy · Telegram | C · QR media; E · discount | C13, C25 · L372 | 2.9.1 · verify discount; §6.3 / QR media; §4.1.3 |
| `callback_query(F.data == 'disc:review')` | `app/bot/handlers/admin_discount.py:1078` | legacy · Telegram | E · discount | C13 · L373 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data.startswith('disc:edit:'))` | `app/bot/handlers/admin_discount.py:1091` | legacy · Telegram | E · discount | C13 · L374 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data == 'disc:confirm')` | `app/bot/handlers/admin_discount.py:1208` | legacy · Telegram | E · discount | C13 · L375 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data == 'disc:list')` | `app/bot/handlers/admin_discount.py:1305` | legacy · Telegram | E · discount | C13 · L376 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data.startswith('disc:disable:'))` | `app/bot/handlers/admin_discount.py:1352` | legacy · Telegram | E · discount | C13 · L377 | 2.9.1 · verify discount; §6.3 |
| `callback_query(F.data == 'disc:cancel')` | `app/bot/handlers/admin_discount.py:1372` | legacy · Telegram | E · discount | C13 · L378 | 2.9.1 · verify discount; §6.3 |

### Telegram · admin_partner.py (29)

|entry | file:line | legacy or PWA | owner slice (A–J) or exclusion | C-group · evidence | §2 landing |
|---|---|---|---|---|---|
| `callback_query(F.data == 'adm:partners')` | `app/bot/handlers/admin_partner.py:279` | legacy · Telegram | A · partner management | C16 · L379 | 2.9.1 · verify existing partner decisions |
| `callback_query(F.data.in_({'adm:partners:pending', 'adm:partners:active'}))` | `app/bot/handlers/admin_partner.py:293` | legacy · Telegram | A · partner management | C16 · L380 | 2.9.1 · verify existing partner decisions |
| `callback_query(F.data.startswith('adm:partner:'))` | `app/bot/handlers/admin_partner.py:314` | legacy · Telegram | A · partner management | C16 · L381 | 2.9.1 · verify existing partner decisions |
| `callback_query(F.data.startswith('adm:partner_approve:'))` | `app/bot/handlers/admin_partner.py:352` | legacy · Telegram | A · partner management | C16 · L382 | 2.9.1 · verify existing partner decisions |
| `callback_query(F.data.startswith('adm:partner_block:'))` | `app/bot/handlers/admin_partner.py:357` | legacy · Telegram | A · partner management | C16 · L383 | 2.9.1 · verify existing partner decisions |
| `callback_query(F.data.startswith('adm:partner_unblock:'))` | `app/bot/handlers/admin_partner.py:362` | legacy · Telegram | A · partner management | C16 · L384 | 2.9.1 · verify existing partner decisions |
| `callback_query(F.data == 'adm:partners:payouts')` | `app/bot/handlers/admin_partner.py:367` | legacy · Telegram | C · partner payout | C18 · L385 | 2.9.1 · verify existing payout lifecycle |
| `callback_query(F.data.startswith('adm:payout:'))` | `app/bot/handlers/admin_partner.py:391` | legacy · Telegram | C · partner payout | C18 · L386 | 2.9.1 · verify existing payout lifecycle |
| `callback_query(F.data.startswith('adm:payout_qr:'))` | `app/bot/handlers/admin_partner.py:412` | legacy · Telegram | C · partner payout | C18, C19 · L387 | 2.9.1 · verify existing payout lifecycle / payout proof; §4.1.4 |
| `callback_query(F.data.startswith('adm:payout_pay:'))` | `app/bot/handlers/admin_partner.py:443` | legacy · Telegram | C · partner payout | C18, C19 · L388 | 2.9.1 · verify existing payout lifecycle / payout proof; §4.1.4 |
| `callback_query(F.data.startswith('adm:payout_payment_cancel:'))` | `app/bot/handlers/admin_partner.py:469` | legacy · Telegram | C · partner payout | C18, C19 · L389 | 2.9.1 · verify existing payout lifecycle / payout proof; §4.1.4 |
| `message(StateFilter(AdminPartnerStates.waiting_payout_screenshot), F.photo)` | `app/bot/handlers/admin_partner.py:495` | legacy · Telegram | C · partner payout | C18, C19 · L390 | 2.9.1 · verify existing payout lifecycle / payout proof; §4.1.4 |
| `message(StateFilter(AdminPartnerStates.waiting_payout_screenshot))` | `app/bot/handlers/admin_partner.py:537` | legacy · Telegram | C · partner payout | C18, C19 · L391 | 2.9.1 · verify existing payout lifecycle / payout proof; §4.1.4 |
| `callback_query(F.data.startswith('adm:payout_message:'))` | `app/bot/handlers/admin_partner.py:551` | legacy · Telegram | D · partner message | C18, C07 · L392 | 2.9.1 · verify existing payout lifecycle / delivery/media; §5 |
| `message(StateFilter(AdminPartnerStates.waiting_partner_message))` | `app/bot/handlers/admin_partner.py:571` | legacy · Telegram | D · partner message | C18, C07 · L393 | 2.9.1 · verify existing payout lifecycle / delivery/media; §5 |
| `callback_query(F.data.startswith('adm:payout_deadline:'))` | `app/bot/handlers/admin_partner.py:595` | legacy · Telegram | C · partner payout | C18 · L394 | 2.9.1 · verify existing payout lifecycle |
| `callback_query(F.data.startswith('adm:payout_due:'))` | `app/bot/handlers/admin_partner.py:611` | legacy · Telegram | C · partner payout | C18 · L395 | 2.9.1 · verify existing payout lifecycle |
| `callback_query(F.data.startswith('adm:payout_reject:'))` | `app/bot/handlers/admin_partner.py:643` | legacy · Telegram | C · partner payout | C18 · L396 | 2.9.1 · verify existing payout lifecycle |
| `callback_query(F.data == 'adm:partners:settings')` | `app/bot/handlers/admin_partner.py:663` | legacy · Telegram | A · partner rates / commission | C17 · L397 | 2.4.1–2 · partner rates |
| `callback_query(F.data == 'adm:partners:commission_mode')` | `app/bot/handlers/admin_partner.py:673` | legacy · Telegram | A · partner rates / commission | C17 · L398 | 2.4.1–2 · partner rates |
| `callback_query(F.data.startswith('adm:partners:mode:'))` | `app/bot/handlers/admin_partner.py:692` | legacy · Telegram | A · partner rates / commission | C17 · L399 | 2.4.1–2 · partner rates |
| `callback_query(F.data.in_({'adm:partners:set_rate', 'adm:partners:set_cny_rate', 'adm:partners:set_percent', 'adm:partners:set_fixed', 'adm:partners:set_bonus', 'adm:partners:set_minimum'}))` | `app/bot/handlers/admin_partner.py:709` | legacy · Telegram | A · partner rates / commission | C17 · L400 | 2.4.1–2 · partner rates |
| `message(StateFilter(AdminPartnerStates.waiting_usdt_tjs_rate))` | `app/bot/handlers/admin_partner.py:797` | legacy · Telegram | A · partner rates / commission | C17 · L401 | 2.4.1–2 · partner rates |
| `message(StateFilter(AdminPartnerStates.waiting_usd_cny_rate))` | `app/bot/handlers/admin_partner.py:802` | legacy · Telegram | A · partner rates / commission | C17 · L402 | 2.4.1–2 · partner rates |
| `message(StateFilter(AdminPartnerStates.waiting_commission_percent))` | `app/bot/handlers/admin_partner.py:807` | legacy · Telegram | A · partner rates / commission | C17 · L403 | 2.4.1–2 · partner rates |
| `message(StateFilter(AdminPartnerStates.waiting_commission_fixed))` | `app/bot/handlers/admin_partner.py:812` | legacy · Telegram | A · partner rates / commission | C17 · L404 | 2.4.1–2 · partner rates |
| `message(StateFilter(AdminPartnerStates.waiting_signup_bonus))` | `app/bot/handlers/admin_partner.py:817` | legacy · Telegram | A · partner rates / commission | C17 · L405 | 2.4.1–2 · partner rates |
| `message(StateFilter(AdminPartnerStates.waiting_min_payout))` | `app/bot/handlers/admin_partner.py:822` | legacy · Telegram | A · partner rates / commission | C17 · L406 | 2.4.1–2 · partner rates |
| `callback_query(F.data == 'adm:partners:stats')` | `app/bot/handlers/admin_partner.py:827` | legacy · Telegram | F · partner statistics | C16 · L407 | 2.9.1 · verify existing partner decisions |

### Telegram · admin_payments.py (4)

|entry | file:line | legacy or PWA | owner slice (A–J) or exclusion | C-group · evidence | §2 landing |
|---|---|---|---|---|---|
| `callback_query(F.data.startswith('admin_payment:approve:'))` | `app/bot/handlers/admin_payments.py:35` | legacy · Telegram | C · keep Telegram receipt controls (O2) | C24 · L408 | 2.9.3 · keep O2 receipt actions |
| `callback_query(F.data.startswith('admin_payment:reject:'))` | `app/bot/handlers/admin_payments.py:164` | legacy · Telegram | C · keep Telegram receipt controls (O2) | C24 · L409 | 2.9.3 · keep O2 receipt actions |
| `callback_query(F.data.startswith('admin_payment:reject_reason:'))` | `app/bot/handlers/admin_payments.py:224` | legacy · Telegram | C · keep Telegram receipt controls (O2) | C24 · L410 | 2.9.3 · keep O2 receipt actions |
| `callback_query(F.data.startswith('admin_payment:reject_with:'))` | `app/bot/handlers/admin_payments.py:237` | legacy · Telegram | C · keep Telegram receipt controls (O2) | C24 · L411 | 2.9.3 · keep O2 receipt actions |

### Telegram · admin_pwa.py (2)

|entry | file:line | legacy or PWA | owner slice (A–J) or exclusion | C-group · evidence | §2 landing |
|---|---|---|---|---|---|
| `message(F.text.regexp(_START_PATTERN.pattern))` | `app/bot/handlers/admin_pwa.py:70` | PWA · Telegram | B · keep Telegram approval (O3) | C01 · L412 | 2.9.1 · keep O3 approval; §3.1.4 |
| `callback_query(F.data.regexp(_CALLBACK_PATTERN.pattern))` | `app/bot/handlers/admin_pwa.py:101` | PWA · Telegram | B · keep Telegram approval (O3) | C01 · L413 | 2.9.1 · keep O3 approval; §3.1.4 |

### Telegram · commands.py (1)

|entry | file:line | legacy or PWA | owner slice (A–J) or exclusion | C-group · evidence | §2 landing |
|---|---|---|---|---|---|
| `message(Command('admin_stats'))` | `app/bot/handlers/commands.py:656` | legacy · Telegram | F · statistics | C39 · source W0-R3 | 2.9.1 · verify statistics; §7.2 |

### Telegram · feedback.py (4)

|entry | file:line | legacy or PWA | owner slice (A–J) or exclusion | C-group · evidence | §2 landing |
|---|---|---|---|---|---|
| `callback_query(F.data.startswith('admin_feedback:reply:'))` | `app/bot/handlers/feedback.py:417` | legacy · Telegram | D · operator reply | C22 · source W0-R4 | 2.9.1 · open: feedback-linked reply |
| `callback_query(F.data.startswith('admin_feedback:cancel:'))` | `app/bot/handlers/feedback.py:448` | legacy · Telegram | D · operator reply | C22 · source W0-R4 | 2.9.1 · open: feedback-linked reply |
| `message(StateFilter(FeedbackStates.waiting_admin_reply), F.text)` | `app/bot/handlers/feedback.py:460` | legacy · Telegram | D · operator reply | C07, C22 · source W0-R4 | 2.9.1 · open: feedback-linked reply |
| `message(StateFilter(FeedbackStates.waiting_admin_reply))` | `app/bot/handlers/feedback.py:526` | legacy · Telegram | D · operator reply | C22 · source W0-R4 | 2.9.1 · open: feedback-linked reply |

### Telegram · release_feedback.py (32)

|entry | file:line | legacy or PWA | owner slice (A–J) or exclusion | C-group · evidence | §2 landing |
|---|---|---|---|---|---|
| `message(Command('release_feedback'))` | `app/bot/handlers/release_feedback.py:578` | legacy · Telegram | D · release campaign | C15 · L414 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data == 'adm:release_feedback')` | `app/bot/handlers/release_feedback.py:585` | legacy · Telegram | D · release campaign | C15 · L415 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data == 'rf:panel')` | `app/bot/handlers/release_feedback.py:593` | legacy · Telegram | D · release campaign | C15 · L416 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data == 'rf:filters')` | `app/bot/handlers/release_feedback.py:601` | legacy · Telegram | D · release campaign | C15 · L417 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:section:'))` | `app/bot/handlers/release_feedback.py:614` | legacy · Telegram | D · release campaign | C15 · L418 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:lang:'))` | `app/bot/handlers/release_feedback.py:626` | legacy · Telegram | D · release campaign | C15 · L419 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:status:'))` | `app/bot/handlers/release_feedback.py:658` | legacy · Telegram | D · release campaign | C15 · L420 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:level:'))` | `app/bot/handlers/release_feedback.py:663` | legacy · Telegram | D · release campaign | C15 · L421 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:mode:'))` | `app/bot/handlers/release_feedback.py:668` | legacy · Telegram | D · release campaign | C15 · L422 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:paystatus:'))` | `app/bot/handlers/release_feedback.py:673` | legacy · Telegram | D · release campaign | C15 · L423 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:paymethod:'))` | `app/bot/handlers/release_feedback.py:678` | legacy · Telegram | D · release campaign | C15 · L424 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:plan:'))` | `app/bot/handlers/release_feedback.py:683` | legacy · Telegram | D · release campaign | C15 · L425 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:discount:'))` | `app/bot/handlers/release_feedback.py:688` | legacy · Telegram | D · release campaign | C15 · L426 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:promo:'))` | `app/bot/handlers/release_feedback.py:693` | legacy · Telegram | D · release campaign | C15 · L427 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:activity:'))` | `app/bot/handlers/release_feedback.py:698` | legacy · Telegram | D · release campaign | C15 · L428 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data == 'rf:new')` | `app/bot/handlers/release_feedback.py:703` | legacy · Telegram | D · release campaign | C15 · L429 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data == 'rf:template:course_miniapp_v2')` | `app/bot/handlers/release_feedback.py:721` | legacy · Telegram | D · release campaign | C15 · L430 | 2.9.1 · verify release; §5.5 |
| `message(StateFilter(ReleaseFeedbackAdminStates.waiting_title))` | `app/bot/handlers/release_feedback.py:741` | legacy · Telegram | D · release campaign | C15 · L431 | 2.9.1 · verify release; §5.5 |
| `message(StateFilter(ReleaseFeedbackAdminStates.waiting_content))` | `app/bot/handlers/release_feedback.py:764` | legacy · Telegram | D · release campaign | C15 · L432 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:feature:'))` | `app/bot/handlers/release_feedback.py:804` | legacy · Telegram | D · release campaign | C15 · L433 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:send_at:'))` | `app/bot/handlers/release_feedback.py:823` | legacy · Telegram | D · release campaign | C15 · L434 | 2.9.1 · verify release; §5.5 |
| `message(StateFilter(ReleaseFeedbackAdminStates.waiting_send_at))` | `app/bot/handlers/release_feedback.py:843` | legacy · Telegram | D · release campaign | C15 · L435 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data == 'rf:test')` | `app/bot/handlers/release_feedback.py:868` | legacy · Telegram | D · release campaign | C15 · L436 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data == 'rf:confirm')` | `app/bot/handlers/release_feedback.py:898` | legacy · Telegram | D · release campaign | C15 · L437 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data == 'rf:list')` | `app/bot/handlers/release_feedback.py:943` | legacy · Telegram | D · release campaign | C15 · L438 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:stats:'))` | `app/bot/handlers/release_feedback.py:974` | legacy · Telegram | F · release results | C15 · L439 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data.startswith('rf:stop:'))` | `app/bot/handlers/release_feedback.py:1016` | legacy · Telegram | D · release campaign | C15 · L440 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data == 'rf:cancel')` | `app/bot/handlers/release_feedback.py:1037` | legacy · Telegram | D · release campaign | C15 · L441 | 2.9.1 · verify release; §5.5 |
| `callback_query(F.data == 'relfb:test')` | `app/bot/handlers/release_feedback.py:1051` | legacy · Telegram | D · test acknowledgement, not an admin write | C15 · L442 | 2.9.1 · release test flow; §5.5 |
| `callback_query(F.data.startswith('relfb:'))` | `app/bot/handlers/release_feedback.py:1056` | legacy · Telegram | Exclusion · learner feedback, preserve | C15 · L443 | 2.9.1 · exclude learner flow from removal |
| `message(StateFilter(ReleaseFeedbackUserStates.waiting_required_comment))` | `app/bot/handlers/release_feedback.py:1184` | legacy · Telegram | Exclusion · learner feedback, preserve | C15 · L444 | 2.9.1 · exclude learner flow from removal |
| `message(StateFilter(ReleaseFeedbackUserStates.waiting_optional_comment))` | `app/bot/handlers/release_feedback.py:1253` | legacy · Telegram | Exclusion · learner feedback, preserve | C15 · L445 | 2.9.1 · exclude learner flow from removal |

## 16.6 Owner authority design

W0 1.3.1 · 2026-12-17 · O3/O4 in the execution plan `fe40518e1`.
Source verified on main `cb182ac12`. Owner approved the design; not implemented.

**Canonical owner account (read only).** Privately verify which existing
Telegram identity belongs to the owner and require it in server-parsed
`ADMIN_IDS`. Use `UserRepository.get_by_telegram_id`
(`app/repositories/user_repo.py:16–22`) to read the one matching `users.id`
from the unique, nullable `users.telegram_id` (`app/db/models/user.py:11–16`).
Stop for missing, blocked or ambiguous ownership. Neither the first list
entry, an email, a username nor a client-supplied ID proves ownership.
Do not create/link accounts, update learner access or publish identity values.

**Reuse existing auth records.** `admin_pwa_sessions`
(`app/db/models/admin_pwa.py:21–34`) binds session digest, expiry and revocation
to `users.id`. `admin_pwa_credentials` holds verified WebAuthn public
credentials and revocation, bound to `users.id`; `admin_pwa_registration_challenges`
holds the one-use enrollment challenge (`app/db/models/admin_pwa_webauthn.py:14–46`).
These records prove authentication, not durable owner authorization.
Today the session guard still checks Telegram allowlist membership
(`app/admin_api/pwa_sessions.py:36–72`); the scoped authority change stays in §3.1.

**O3 recovery when all passkeys are lost.** Reuse the verified private Bot
approval and browser-proof binding (`app/admin_api/pwa_bot_approval.py:56–76,101–164`).
Approve only for the same active canonical owner; reuse the browser-bound
single-use enrollment grant, not a login session
(`app/admin_api/pwa_enrollment_grants.py:51–120`). Preserve WebAuthn origin,
user verification and locked consumption; audit the recovery outcome.
Wrong owner, denied/expired/used grant or unavailable Telegram fails closed;
no bypass or weakening of the existing Google+Telegram enrollment.

**1.3.2 owner confirmation (2026-12-17, 17:36 Asia/Shanghai).** Backup
iPhone is the second passkey device; it has not been enrolled here. Recovery
grant: 15 minutes and one use. Ordinary enrollment remains 3 minutes.
O4: HSK AI owner-only; MCP read-only; future Shop-only roles grant no HSK AI
rights. This records the decision only; no runtime change or activation.

## 16.7 Baseline evidence — private media and supported surfaces

### 1.4.1 Media storage map (2026-12-17)

Source-only at main `cb182ac12`; no service, provider, account or production
storage queried. Provider media references and database records are not bytes.

| Media | Where bytes and references live now | Owner check and code path | Retention, replacement or deletion |
|---|---|---|---|
| Payment receipt screenshots | Telegram Bot media; `Payment.screenshot_file_id` stores the reference. The Admin PWA proxies decoded raster bytes through bounded memory, with no file or R2 write. | `app/main.py:957–960` injects Bot fetch into `app/admin_api/pwa_payment_receipts.py:19–39,45–86`. Current admin session, pending payment with resolved payer and exact **reference** digest, rechecked after provider IO. | Preview is only while pending; review does not itself delete the bytes. Account deletion clears receipt references on retained financial rows and removes non-retained payment rows (`app/repositories/user_repo.py:547–572`); no Telegram byte TTL/purge proven. |
| Payment QR images | Telegram photo in the submitting admin's Bot chat; `PaymentQrCode.file_id` is stored for the exact method, plan, scope, amount and currency. No QR blob in SQL, `/data` or R2. | `app/main.py:858–860`; `app/admin_api/pwa_payment_qr.py:135–217,220–247,277–375`: WebAuthn admin session, signed passkey command on the target revision/bytes and post-upload lock/recheck. Read projects QR availability, not raw provider ID. | Keep previous reference until atomic save. Failed upload/commit can clean up a new Telegram message; commit-error compensation requires a fresh unreferenced result, and preserves on uncertainty. No timed purge of old QR bytes shown (`pwa_payment_qr.py:250–274,303–316,376–383`). |
| Partner payout proof | Telegram photo in the staging admin's private Bot chat. `AdminPwaPayoutProof.provider_file_id` stores a staging reference, then a paid payout retains `PartnerPayout.proof_screenshot_file_id`. Preview proxies bounded bytes. | `app/main.py:924–937`; `app/admin_api/pwa_payout_completion.py:76–135,154–206,258–288`: same canonical actor/session/payout, valid owned proof, payout reservation at upload/commit and signed completion. Preview rechecks ownership/revision after IO. | 15-minute staging reference; bounded opt-in `scripts/admin_pwa_payout_proof_retention.py` removes expired metadata only (`pwa_payout_completion.py:209–214`). Paid proof reference, audit/notice and Telegram image remain; no upstream byte TTL proven. |
| Campaign attachment staging | Temporary local raster/video processing only; final photo/video in the uploading admin's private Bot chat. `AdminPwaCampaignAsset.provider_file_id` is metadata. Browser previews its local file and can read owned staging metadata, not provider bytes. | `app/main.py:913–922`; `app/admin_api/pwa_campaign_assets.py:76–131,183–240,258–277`: same current actor/session, ready, unexpired, exact digest when used. Signed ad/release commands lock and consume the asset (`pwa_marketing.py:889–897`, `pwa_campaigns.py:504–513`). | Temporary directory is scoped to upload; draft asset usable for 15 minutes. Opt-in `scripts/admin_pwa_campaign_asset_retention.py` deletes expired metadata only after age ≥ 1 hour for upload quota accounting (`pwa_campaign_assets.py:167–176`), not the provider file or linked campaign media. |

**Separate stores, not substitutes.** Learner-facing course creatives and app
promo media use `MEDIA_ROOT` or the mounted volume (historically `/data`), with
a local fallback (`app/services/course_ad_service.py:28–38`,
`app/services/desktop_app_promo_settings_service.py:14–22`; mount history in
[the handoff record](../TELEGRAM_PWA_ANDROID_HANDOFF_CONTEXT.md)).
The Admin R2 module stores bounded private statistics/feedback snapshots,
not these media bytes (`app/admin_api/pwa_r2_aggregate_store.py:68–109`).
Neither demonstrates a reusable private, independently reachable media store
for these four paths. Retain existing references and lifecycle semantics;
storage selection remains a separate §4.1.1 gate. No cleanup scheduled or run.

### 4.1.1 private media store — STOP (2026-12-18, Mac source review)

The W1 code snapshot at `7af15460252ff13e16db49b176d649a1e519c277`
confirms the §1.4.1 map. Campaign attachment uploads and payout proof
uploads/reads are wired to the private Telegram Bot in `app/main.py:915–938`;
the PWA stores references, not independent media bytes. Receipts and QR
also use Bot references. `PrivateR2AggregateStore` in
`app/admin_api/pwa_r2_aggregate_store.py` only stores aggregate/feedback
data; learner `MEDIA_ROOT` is not an evidenced private proof store.
No qualifying private, Telegram-independent store already used for these
assets is evidenced, so §4.1.1 and implementation §§4.1.2–4.1.4 are held.
No live provider, bucket setting, object, credential or permission was
accessed to reach this source conclusion.

**Owner decision (2026-12-20):** the STOP is resolved by keeping the
existing Telegram Bot store for receipts, QR, payout proof and message
photo/video (provider references only). PWA and Android receive such media
only through an owner/recipient-checked server proxy. No new bucket, key,
provisioning or recurring cost. The R2 option below is not pursued.

**Option, not approval.** First verify read-only whether an existing R2
bucket is private and can enforce a dedicated Admin-media capability:
isolated object prefix, backend-only least-privilege credentials, no public
route, canonical owner checks and verified hash/type. A prefix is
not an access control. Preserve existing Bot references, the 15-minute
draft staging windows and retained financial proof; verify separate
retention and compensation rules before proposing any cleanup. If privacy
or isolation cannot be verified, keep the block. No provisioning, live
upload, bucket/routing setting change or media implementation is authorized
by this checkpoint.

§§4.2–4.4 are separable in order. The owner approved just this
dependency-free sequence on 2026-12-18 at 01:00 Asia/Shanghai; see §16.8.7
for what remains local and what is included in the draft candidate.
Integrated §4.5 and §5.2.2 media are not covered.

### 1.4.2 Approved capability boundaries (O7/O8)

For messages and ads, **Android is one selectable leaf** covering Play and
Direct; a Play/Direct split is read-only reporting only where the server
verifies distribution, otherwise unknown. `app/services/ad_placement_service.py:49–62`
already defines one Android ad client. For message delivery **Telegram means
the Bot chat**, not the Mini App as another destination. This does not change
Mini App UI or its ad eligibility. Ordinary current admin outbound still
uses the Telegram Bot adapter (`app/admin_api/pwa_outbound.py:141–144`,
`app/main.py:871–885`); selected multi-platform delivery is a later §5 task,
not an operating capability proved here. Existing transactional delivery and
separate discount path stay unchanged.

**1.4.3 — open, deferred by the owner (2026-12-17, 17:49 Asia/Shanghai).**
No reachable isolated staging was verified. p95 and query counts remain
unmeasured. Resume with verified staging access; live-release performance
gates are not waived. No production substitute or provisioning.

## 16.8 D26 artifact ledger — Slice A

W0 1.5.1 · 2026-12-17 · task IDs/order from the execution plan
`fe40518e1`. Owners rechecked on main `7a54c604f`; the stacked changes
before this section are documentation only. Use this as the §12.3 diff
allowlist, not as proof that the changes exist or permission to deploy.

**Budget for the 37 planned units below:** zero new tables, columns, migrations,
routers/route families, services, queues, polling jobs, dependencies or paid
resources. Extend the existing typed readers/signed commands and UI owners.
Keep the same passkey proof, locked write and `AdminPwaCommandAudit` boundary;
do not introduce a generic settings patcher.
Rows say which additions are proposed inside those owners; tests and notes
are not runtime resources. If an existing owner cannot safely express a
required operation, stop and justify the minimum exception under D26 before
writing it. The later §3.1/§5.3 structural proposals are not authorized here.

| Task | New artifact or minimum change | Reused owner (current source) | Why needed / scope limit |
|---|---|---|---|
| 2.10.1 | Revised Uzbek Cyrillic admin values; temporary conversion helper and review pairs outside the repo | `localization/ui/uz/miniapp.json`, `scripts/i18n_build_all_catalogs.py` | O13; preserve learner copy, interpolation, links and allowed product names. |
| 2.10.2 | None committed; human review evidence and corrections in the same source | Admin Uzbek catalog and BROWSER_UI_CONTRACT one-line hints | Catch wrong loanwords or transliteration without a second catalog. |
| 2.10.3 | Admin keys for close, logout, retry and loading; regenerate single-locale `catalog.js`; remove old RU/TJ admin-only keys | `scripts/i18n_build_miniapp_catalogs.py:159–168`, locale source files | Stop depending on learner labels; preserve learner UZ/RU/TJ fields. No alternate loader. |
| 2.10.4 | Remove selector and saved admin locale; adjust existing shell/MCP markup and copy | `app/static/admin-pwa/app.js`, `index.html`, `mcp-consent.html`, `mcp-consent.js`, `mcp-status.html` | One locale across all existing browser surfaces; no learner setting changes. |
| 2.10.5 | Updated operator push, Inbox and manifest copy | `app/admin_api/pwa_push*.py`, `pwa_inbox*.py`, `pwa_bootstrap.py:104–116` | O13 includes operator notifications/install metadata; do not change dispatch or translated learner notices. |
| 2.10.6 | New `tests/test_admin_pwa_single_locale.py`; adapt existing browser/feedback/monitoring assertions | Existing generated catalog and admin test suites | Enforce one locale plus Latin allowlist without weakening semantic cases. |
| 2.11.1 | None committed; disposable color inventory in PR evidence | `app/static/admin-pwa/styles.css` | Find literal overrides before applying O14. No theme generator. |
| 2.11.2 | O14 `:root` variables and temporary compatibility aliases | Existing Admin PWA `styles.css` root | Single deep-navy palette; no theme toggle or page redesign. |
| 2.11.3 | Replace literals in existing shell/sidebar/mobile/loading/auth styles | Admin PWA shell CSS and `tests/e2e/admin_pwa_browser.py` | Preserve geometry and interaction while changing colors. |
| 2.11.4 | Replace literals in button, input, selector and focus styles | Existing control CSS and `tests/e2e/admin_pwa_ui_cleanup_browser.py` | Increase consistency/contrast, no new component system. |
| 2.11.5 | Replace literals in cards, panels, tables and charts | Existing content CSS/browser suite | Keep existing data/projections and layout. |
| 2.11.6 | Replace literals in editor/preview/state/Inbox/receipt/MCP styles | Existing Admin PWA `styles.css` and MCP consent styles; settings browser suite | Preserve confirmation, offline and uncertain-result behavior. |
| 2.11.7 | Recolor existing HTML metadata, served manifest and JS usages | `app/static/admin-pwa/index.html`, `app.js`, `app/admin_api/pwa_bootstrap.py:104–116` | Same system chrome and JS palette; no separate manifest. |
| 2.11.8 | Color-literal and WCAG contrast regression assertions; remove transition aliases | Existing shell/theme tests and O14 tokens | Prevent palette drift; no runtime contrast service. |
| 2.1.1 | Short legacy freeze section | `docs/admin-pwa/BROWSER_UI_CONTRACT.md`, §16.5 inventory | Keep new work in Admin PWA; preserve approved Telegram exceptions. |
| 2.1.2 | New `tests/test_admin_legacy_freeze.py` | Current legacy HTTP declarations and Bot callback prefixes from §16.5 | Reject a growing legacy mutation surface; no runtime scanner. |
| 2.2.1 | Typed `ad_placements` read/change in existing settings routes; v2 payload/revision | `app/admin_api/pwa_settings.py:363–371`, `AdPlacementService`, existing `AD_PLACEMENTS_KEY` in `bot_settings` | One placement authority, seven-day counters and exact signed save; empty clients must not widen scope. |
| 2.2.2 | Marketing row and placement editor/counters in existing drawer | Admin PWA `app.js` editor, existing admin localization, signed settings flow | Edit enabled state, clients and caps; show read-only counters. Desktop remains read-only. |
| 2.2.3 | Remove obsolete editable controls; keep legacy read-only view | `app/static/admin.html` and the freeze suite | Avoid two editors while cutover is pending. |
| 2.3.1 | Bounded risk report and typed `trial_revoke` command in existing limits routes | `app/admin_api/pwa_limits.py:196–204`, `TrialRiskService.report`, `ProTrialService.revoke` | Risk/revoke parity on canonical account; use the existing recorded trial, not a parallel access check. |
| 2.3.2 | Risk rows and reason action in existing Course/Trial editor | Admin PWA `app.js`, limits drawer and settings browser suite | Show and revoke the exact selected trial; no second screen/confirmation policy. |
| 2.4.1 | Typed `settings` read/change in existing partners routes | `app/admin_api/pwa_partners.py:255–261`, `PartnerService` and its seven existing `bot_settings` keys | Validate and lock existing commission/rate keys, not create a partner ledger or rewrite credits. |
| 2.4.2 | One partner rates editor | Existing Partners UI, admin catalog and signed drawer | Make the seven supported fields available; Save only when changed. |
| 2.4.3 | **Gated NXT-015: no artifact authorized in Slice A baseline** | Existing Partners UI/service; recheck NXT-015 only after its owner start | Creator review, one-time Pro and thresholds are not funded or implemented by this ledger. |
| 2.5.1 | Typed `fx_auto` and `fx_rate` operations/read projection in the existing price routes | `app/admin_api/pwa_subscription_prices.py:234–242`, `SubscriptionCurrencyService` and existing settings | Restore legacy FX parity without changing price/QR rows or buying a rate feed. The default price read is unchanged; FX is an explicit private request. Use the existing Telegram rate/mode keys, four-decimal positive rates up to the existing ceiling, and one exact Passkey operation. Raw five-key revision and sorted advisory locks retain legacy-writer precedence. No observed live-rate claim is made by the saved-rate projection. 2.5.2 adds explicit opt-in observation in the Prices drawer only, using one already-existing rate-feed request outside the DB transaction with a 5.5 s ceiling; no request when auto is off, no polling, and no per-currency fetch. Missing/failed auto or provider-default CNY is shown as fallback, not auto. The shared learner quote and checkout paths retain the same amounts, defaults and rate-provider behavior; no Android, learner Web, Telegram bot or Desktop UI changes. |
| 2.5.2 | Auto/manual/source group in existing Prices editor | Payments/Prices drawer and admin catalog | Distinguish selected mode from actual rate source; no additional screen. |
| 2.6.1 | None committed beyond research evidence | Legacy `app/bot/handlers/admin.py` edit and Mini App add; `pwa_portfolio.py`; `PortfolioService.get_manual_transaction` | Identify exact missing operation and provider boundary; stop on provider mutation. |
| 2.6.2 | Only the proven manual correction operation(s) in existing portfolio routes and revision check | `app/admin_api/pwa_portfolio.py:165–171`, `PortfolioService.update_manual_transaction`, existing `PortfolioTransaction` | No second ledger; provider-created entries remain immutable with 409. Depends on 2.6.1. |
| 2.6.3 | Manual edit controls and provider read-only label in existing Ledger drawer | Payments/Ledger editor and admin catalog | Expose only authorized corrections; no parallel history UI. |
| 2.7.1 | Bounded `learner_lifecycle_for` read helper and same-state tests | `app/admin_api/pwa_analytics_learning.py:191–212` and `test_learner_lifecycle.py` | Reuse aggregate lifecycle rules for one account; no stored duplicate metric. |
| 2.7.2 | Move streak calculation into the existing shared service | `app/main.py:1833`, `app/services/course_gamification_service.py:89`, legacy callers | Same visible streak across existing surfaces; no separate streak state. |
| 2.7.3 | Add lifecycle/streak values to existing user-detail response; retain verified platform fields | `app/admin_api/pwa_read.py:316,518–520` | Use bounded account read, not another profile endpoint. Keep unknown transport explicit. |
| 2.7.4 | Profile header fields and one primary direct-message action; remove overflow duplicate | Existing Admin PWA profile/editor and `pwa_outbound.py` direct action | Expose the same canonical-recipient flow once, without changing delivery authority. |
| 2.8 | Document existing audio management exclusion in browser contract and §16.5 | O10 and legacy learner audio playback paths | Do not add a replacement uploader or change playback. |
| 2.9.1 | None runtime; exact parity/exclusion evidence | §16.5 crosswalk and existing regression suites | No cutover with open rows. Android release, rollout and feedback-linked reply remain open. |
| 2.9.2 | Owner-confirmed removal date only | O2 and §2.9 cutover gate | Separate authorization after parity; this ledger does not schedule removal. |
| 2.9.3 | Reversible legacy removals, existing `/admin.html` redirects, updated freeze/receipt tests | Existing `app/main.py`, legacy Admin HTML/Bot and shared payment-review service | No new router. Keep Telegram notifications and `admin_payment:*`, the O3 approval bridge and learner consumers. Requires 2.9.1–2 signoff. |

**Verification boundary:** runtime parity, each task's specified tests,
mandatory CI and owner release checks stay required. This ledger does not
close any Slice A row or the deferred staging baseline.

### 16.8.1 W0 1.5.2 — structural proposals for owner decision

Design only, 2026-12-17. Canonical tasks §3.1 and §5.3 at `fe40518e1`;
source rechecked on main `7a54c604f`. These two candidates are **outside
Slice A**. No migration number, DDL, seed or runtime change is included here. The
owner decision below sets the limits; the deferred baseline remains open.

#### A. Owner authority (C01/C02, §3.1)

**Why a separate record.** `app/admin_api/pwa_sessions.py:36–72` still makes a valid
session depend on the Telegram allowlist; `AdminPwaSession` and
`AdminPwaCredential` already bind to `users.id`, but represent a session
and a credential, not durable owner permission. `AdminPwaEnrollmentGrant`
expires, and `AdminPwaMcpAuthorization` grants scoped read access only.
Using any of them as the grant conflates authentication, enrollment or read
scope with owner authorization. A generic `bot_settings` value would lack
typed ownership/provenance. Adding role flags to learner accounts entangles
their access and lifecycle. Prefer one typed authority row; reuse existing
users, sessions, passkeys, enrollment, command audit and signed checks.

| Proposed `admin_pwa_authorities` column | Type / constraint |
|---|---|
| `user_id` | Integer, primary key and FK to `users.id`, deletion restricted; exactly one authority row per canonical account. |
| `role` | varchar(16) with initial allowlist/check `owner` only. Future Shop-only roles need their own reviewed scope change; never imply HSK AI rights. |
| `granted_at` | Required UTC timestamp with time zone. |
| `granted_by_user_id` | Required Integer FK to canonical `users.id`, deletion restricted; initial owner-operated verified seed records its real actor, without printing identifiers publicly. |
| `revoked_at` | Nullable UTC timestamp with time zone; null means active, otherwise must not precede the grant. |
| `revoke_reason` | Nullable bounded varchar(200), present only on revocation; use a reviewed non-sensitive reason, not a learner note. |

**Lifecycle and rollback.** §3.1.1 up creates this empty table, its named
constraints and primary key only; no learner rewrite, automatic seed,
credential change or extra index at owner scale. §3.1.2 is a separate
owner-operated dry-run/readback then explicit seed for the verified owner in
§16.6. The existing fallback is transitional for that verified owner only;
it must not override revocation or grant a second owner. Keep O3's separately
approved recovery and MCP read-only. Bind signed operations to the current
authority state; recheck it under the existing locked mutation/worker
boundary. Last-owner and last-passkey protection remain required.

**Retention:** keep active grants and revoked deny records through their
approved authority/audit lifecycle, with no new expiry/purge job. Revocation
does not remove provenance or allow a legacy regrant. Account removal for a
referenced owner must first resolve last-owner protections and an explicitly
approved archive path; ordinary learner deletion is not changed. Preserve
existing signed audit records; do not synthesize an audit proof for seeding.
**Down:** use a compatible fail-closed runtime first; refuse a populated
authority table, following the existing nonempty downgrade guard pattern.
After separately authorized preservation/clearance, drop only the new table.
Do not delete an owner, credential, session or audit row as part of down.

**Local §3.1.1 implementation evidence (2026-12-17):**
`0172_admin_pwa_authority` adds exactly one empty six-column table above
`0171_course_streak_freeze`. Read-only schema comparison and SQLite fixtures
check canonical FKs, one row per account, owner-only values, revocation bounds
and preservation of the old sessions. A disposable Mac PostgreSQL cluster
validated the actual Alembic upgrade → empty downgrade → re-upgrade and kept
the data/revision on a populated downgrade refusal; the full PostgreSQL Admin
suite also proved the downgrade waits for a concurrent grant before refusing.
This is not a full cold-start migration or staging/production run.

**Release remains held.** Standalone QA still deliberately refuses an unknown
Alembic head. Its previous review/pin remains unchanged until this migration
and the exact fixture-only schema are independently reviewed. The separate
local Creator candidate is not part of this chain; revision order must be
reconciled before any future combined release. No seed, actual owner record,
credential, API access, learner client, event, KPI or monitoring route changed.

**Local §3.1.2 tool:** `python -m scripts.admin_authority_seed --user-id <id>`
checks only, using an explicitly configured database and a sole, verified
legacy Admin identity. It never guesses from the first of multiple entries.
A future owner-only application requires a real terminal, explicit apply,
independent identity confirmation and separate release permission; it cannot
replace a different or revoked grant. No identity values are printed. A
Mac disposable PostgreSQL dry run left zero authority rows; synthetic
concurrent applications wrote exactly one and kept preexisting credentials
and sessions unchanged. Neither an actual owner seed nor enrollment ran.

**Local §3.1.3 authority transition:** first-party session and passkey login
check the current canonical row. With an empty table the default OFF mode
preserves the existing Telegram allowlist; ON allows only an exact singleton
legacy fallback, and that fallback can be disabled separately. Once any
authority record exists, neither mode may bypass stored revocation or fall
back to a different identity. The active owner can pass local WebAuthn
without a Telegram ID in ON; the default mode grants no new access. Staged
writes still require the original, actual Telegram actor for methods that
cannot yet record canonical provenance; no synthetic actor or Bot upload
is substituted. Step-up, legacy command adapters, the MCP/worker inventory
and the recovery/last-passkey procedures still require §§3.1.4–3.3 and
independent release review. Local examples are synthetic; no flags, actual
sessions, access, legacy role or production behavior were activated.

**Local §3.1.4 O3 recovery:** an explicit choice in the existing private
Bot confirmation for an already-linked Google identity and the current
canonical owner only. It uses the same browser-bound approval and one-use
enrollment grant. The Bot decision and exchange are identifiable in the
existing approval row (canonical owner and approval/exchange times);
successful verified enrollment consumes its linked grant in the credential
transaction. Recovery extends only this pair of enrollment cookies to
15 minutes; ordinary enrollment remains 3 minutes. Neither branch bypasses
current authorization, verified WebAuthn or the existing browser proof,
and neither issues a login session. No new table, provider or endpoints.
No real Bot messages, owner recovery, iPhone enrollment or release occurred.

**Local §3.1.5 last-owner guard:** return 409 if a removal would leave no
active canonical owner or no active stored passkey on an active owner.
Blocked accounts, ungranted/revoked authority and revoked keys do not count.
An unrevoked key counts only when its stored ID, handle and counter are
usable and the existing WebAuthn COSE parser accepts a supported public key.
Malformed or unsupported stored keys are not evidence of a fallback.
[WebAuthn/COSE RS256, RFC 8812 §2](https://www.rfc-editor.org/rfc/rfc8812.html#section-2)
requires a modulus of at least 2048 bits; the pinned verifier's public-key
constructor can parse smaller moduli and does not itself enforce that floor.
Only this removal guard excludes such a key as a fallback: existing rows,
login behavior, and conforming credentials are unchanged. No live key inventory
or physical possession was checked. A mixed owner-versus-key race also
preserved one usable key on an active owner.
The shared PostgreSQL lock serializes overlapping removals in
the same transaction as the future signed command. The guard has no route,
does not mutate records and grants nobody access. SQLite tested denials and
legitimate alternatives; disposable PostgreSQL proved simultaneous removals
cannot exhaust both roles or both credentials. The signed writer, UI and
actual second-device verification still belong to §§3.2–3.4 and the
separate release gates. A stored credential is not evidence that the
backup iPhone is enrolled or physically independent.

**Local §3.2 core checkpoint, not full writer migration:** keep the
same random WebAuthn nonce and exact operation audit hash. When a stored
authority or enabled singleton fallback applies, the browser challenge and
receipt commit to that authorization version and linked actor provenance.
The ordinary empty-table/OFF path keeps its existing receipt format.
It checks current legacy membership but does not bind the receipt to an
exact Telegram-link version if both old and new IDs remain allowlisted;
the durable-owner binding does not apply to that deliberate pre-seed fallback.
Consumption rechecks under the existing credential/session/User/authority
locks in the same write transaction; loss of authority, version change,
or changed operation cannot consume the proof. The synthetic PostgreSQL
payment case uses a real signed assertion and denies a revocation before
save without changing payment, entitlement, audit, outbox, or proof.
Existing adapter contracts are unchanged at this core checkpoint. The
QR/Marketing preflights and individual writer rechecks still require
their own integration checkpoints; worker/MCP migration is §3.3. No
provider action, production activation or native-only writer rollout.

#### B. Scoped destination claims (C07/C09/C14/C20/C22, §5.3)

**Why a child, not another queue.** `admin_pwa_outbound.py:8–47` (model)
stores one private body per job and one status per `(job_id,user_id)`. A
receiver's Android and PWA outcomes can differ. A JSON map could encode that,
but replacing the single recipient state with per-channel JSON would add
new locking and validation to the original contract without row-level
destination keys. A job per platform would duplicate the audience/body and alter
caps, audit and consent. `LearnerPwaPushOutbox` uses per-subscription retry
(`learner_pwa_push.py:39–72` model); `AccountNoticeDelivery` can fall back
to Telegram. Neither is the authority for signed no-replay destination
choices. Prefer **one child claim table** under the existing recipient/job,
reusing their ownership, body, step-up, queue, adapters and retention.

| Proposed `admin_pwa_outbound_destination_claims` column | Type / constraint |
|---|---|
| `job_id`, `user_id`, `destination` | varchar(36), Integer, varchar(16) respectively. Composite primary key on all three; composite FK `(job_id,user_id)` to the existing recipient with ON DELETE CASCADE. Destination check: `pwa`, `android` (Play/Direct together), `telegram` (Bot chat). |
| `target_hash` | Required 64-char digest of the server-verified target and exact destination commitment. No address, credentials, provider token or message body in the child. |
| `status` | Required varchar(16), initial `pending`; existing vocabulary `pending`, `attempting`, `attempted`, `uncertain`, `skipped`. `attempted` is not proof of a view or user receipt. |
| `attempted_at`, `finished_at` | Nullable UTC timestamps with time zone for the one claim and terminal outcome. Initial nulls; only claimed work has `attempted_at`. |

Use one pending-selection index `(job_id,status,user_id,destination)`. Sign
the exact eligible recipient/destination set and mode using the existing
command and audience digest; create child rows atomically with that job,
recipient and audit. O6 `once` records the most recent **eligible selected**
destination, and `all_selected` records only selected eligible destinations.
A claim must be pending, current, scoped, session-authorized and still
eligible. Lock and commit the claim before provider IO, then record the
outcome without replaying unknown/attempting work or switching destinations.
Keep existing 1,000-account cap, one-hour job TTL, 30-minute scheduling
window and two worker slots; maximum three destination rows per account.
Counts of accounts and destination attempts stay distinct. A scoped notice
is not exposed to old clients; §5.3.2 must gate its actual Inbox/claim/ack
readers before activation. Do not retrofit Smart Reminder or transactional
fallback/retry behavior into this contract.

**Up:** add the empty child table, checks/FK and one index only. No backfill
from legacy provider outcomes or new worker. Later scoped jobs are marked in
the existing signed job data and may be admitted only after all dispatch
readers support scope; legacy jobs keep their established behavior. Mixed
old workers must not see active scoped jobs. **Retention:** child metadata
follows the owner-only parent read and one-hour job expiry. Do not dispatch
from a revoked/expired session; a fresh signed resume may bind only still-pending
claims under the same scope. Parent purge/user deletion cascades from recipients.
The bounded `purge_expired_message_jobs` path
(`app/admin_api/pwa_outbound.py:498–509`) removes expired private jobs; do not
start a new purge schedule or extend TTL. Keep content-free audit under the
existing policy. **Down:** stop new scoped jobs and keep legacy dispatch
from claiming them; stop/expire and reconcile existing scoped state without
retrying uncertain work, then verify it empty. Refuse nonempty downgrade;
drop only the new child table and its index. Do not change the legacy
recipient key or delete or replay a legacy job.

**Verification required later:** run up/down and refusal cases on disposable
PostgreSQL; last-owner/credential, revoked-before-save/claim and invalid
scope cases; separate PWA/Android outcomes under a claim race; late/unknown
provider outcomes, pending-only resume and no fallback to excluded clients;
child deletion with parent expiry, plus unchanged legacy auth/notices.
Existing source/test checks in this PR are not migration or real-delivery proof.

**Owner decision (2026-12-17, 18:04 Asia/Shanghai):** approved A and B as
separate code changes with Mac-local testing only, in canonical order at
§3.1.1 and §5.3.1 after their prerequisites. Each needs its own PR; this PR
records the design and approval only. No staging or production database
runs, deployment, activation or paid provisioning was authorized.

**Production release blocked for both migrations.** Keep both implementation
PRs unmerged; `main` can auto-deploy and apply migrations.
Separate explicit production authorization and verified release gates,
including independent review, mandatory CI and the required staging
evidence, are required first. The deferred baseline stays open.

### 16.8.3 C30 / 2.6.1 manual-ledger parity evidence

Scope: Mac source and disposable fixtures only, pinned against main `d9ad36149`.
No production ledger, reconciliation, provider mutation or authorizing
financial policy decision was exercised.

| Path | Observed behavior | Scope consequence |
|---|---|---|
| Telegram `admin.py` around 1781–1863 and 1975–2032 | Both selection and submit use `PortfolioService.get_manual_transaction/update_manual_transaction`. `MANUAL_SOURCES` is exactly `manual_profit/manual_expense`; the existing method substitutes type, amount, currency and note on the same row. | **Provider edits are not present.** Reuse canonical conversion and manual-authority boundary only, not the in-place write for the new A5 workflow. |
| Legacy Mini App `POST /api/admin-miniapp/portfolio/transaction` | Only `add_manual_transaction`; no row ID, update, delete or reversal branch. | No additional legacy behavior to port. |
| First-party Admin PWA `portfolio/read,prepare,save` | Bounded, non-syncing manual list and exact signed **add** (USD/TJS/CNY). No correction/reversal or provider edit. | The missing parity is safe manual correction. Do not make a private read invoke legacy `get_summary/list_history`, which synchronize approved provider payments. |
| Accounting consumers | Finance windows rows by `PortfolioTransaction.created_at`; manual income/expense preserves transaction category. Tagged marketing expense and its acquisition-cost numerator also match existing note text. | A new reversing entry must offset the same category and original booked USD, and preserve its marketing classification; opposite-category adjustments would inflate gross lines even if net looks right. Dating policy changes period metrics. |

Local evidence: in-memory SQLite against the real service returned no
provider row and made no change to its amount/payment ID; the existing manual
editor modified the same manual row in place. Existing bounded read/proof tests
passed. A5 requires correction to be a **new** entry. No physical removal is
required by legacy parity. A signed same-category reversal and (when
correcting) a replacement could retain the original, with the existing audit
linking records. Owner selected the original accounting date on 2026-12-17 (21:47 Asia/Shanghai):
correction time is retained separately in the immutable command audit. The
accepted manual-ledger deletion gesture means reversal only, never erasure.
This source audit does not implement either operation or authorize rollout.

**2.6.2 local behavior.** A signed manual correction consumes one proof and
appends two rows atomically (same-category negative original, then positive
replacement); cancellation of a manual entry adds just the negative original.
The original rows are never changed. Both entries use the original accounting
date, while command audit time records when the correction happened. The
same note and source are used for the negative row to offset its original
marketing classification and booked USD exactly; the new entry uses the
existing conversion and corrected note. Use the existing audit target as
the immutable original-row fence, with the original row locked against
another signed correction and the legacy editor. Provider-backed rows,
superseded originals and reversals are read-only. The opt-in bounded Admin
projection can show provider rows without invoking payment synchronization.
No new table, column, route family, worker or financial infrastructure.
Synthetic historical gross income/expense, net/CAC, UTC date, provider
immutability, stale confirmation, independent-proof contention and audit
rollback were checked on Mac, including disposable loopback PostgreSQL.

**2.6.3 Admin drawer.** Payments → Ledger presents a single compact list.
A row opens its detail; a provider row, reversal or superseded original is
read-only. A still-open manual row supports edit or cancel as an immutable
reversal. No new page or interim confirmation dialog: the exact changed
operation opens the existing native Passkey, then verified success closes
the drawer and refreshes only Ledger. Invalid input and unchanged values
don't start a proof. All learner clients, real payments and ledger data are
unchanged by local QA.

#### 16.8.4 A6 account profile header (2.7.1–2.7.4)

- Directory and profile still address canonical `users.id`. One ID-scoped
  lifecycle statement uses the same verified 30-day events and classification
  as the aggregate. The course service supplies the learner-visible local-day
  streak without creating profiles; the legacy reader reuses it.
- The header lists already known native account devices and actual Telegram
  Mini App presence. The system within Telegram is not a native app or
  an iPhone PWA visit; an empty list is unknown, not a registration source.
  Existing raw-detail projections and the message delivery rules are unchanged.
- The existing drawer now contains one primary Cyrillic message action,
  opening the same addressed editor without a send, preview job or passkey.
  Test data was synthetic. The signed-in local browser checks 390/1280 and
  narrow 320 layout; the A6 artboards are indexed in §17.4. Fresh native
  visual readback was unavailable during this check (no pixel-parity claim).

#### 16.8.5 Legacy removal gate (2.9.1) — blocked

Rechecked the §16.5 map on GitHub main `d9ad36149942ed744b2e42c01ad8a9899980f351`
and the Mac-local A6/O10 candidate ending `6c19f1c9d` (2026-12-17).
The inventory contains 271 legacy rows. Thirteen C42 rows are excluded by O10;
three learner feedback rows and four Telegram receipt-action rows are explicitly
preserved, not evidence of an admin replacement. At least 19 declarations are
still open in three currently verifiable chains. The remaining 232 rows'
task mappings are not a completed exact-equivalence signoff.

| Blocking chain | Legacy rows | Current first-party evidence and missing parity |
|---|---:|---|
| C37 Android artifact / update URL | 13 | `app/bot/handlers/admin_android.py` still previews, publishes/withdraws the APK and sets/clears its update URL via `AndroidReleaseService`. `app/admin_api/pwa_settings.py` handles allowed old versions, not artifact availability or update URL writes. |
| C22/C07 feedback-linked reply | 4 | `app/bot/handlers/feedback.py` targets the selected feedback, resolves its linked recipient and records that reply on the feedback after send. The PWA Inbox/triage and existing direct-message editor (`pwa_inbox*.py`, `pwa_outbound.py`) are not source-level proof of that linkage/audit. |
| C34 entitlement rollout | 2 | `app/api/admin_entitlements.py` has the disagreement report and `EntitlementShadowService.save_rollout`. The PWA Learning Loop setting and Smart Reminder status have different domain owners; they do not replace these controls. |

Keep the current legacy surfaces, O2 receipt actions, O3 approval bridge and
learner consumers in place. No row was newly excluded here. Closure requires
verified PWA parity or an explicit preserve/exclude decision for each gap; later
delivery/auth, finance and analytics tasks still require their own verification.
Do not request a removal date (2.9.2), delete a route, migrate schema or switch
traffic. No live DB, providers, users or deploys were used to make this finding.

**Owner continuation decision (2026-12-17, 22:49 Asia/Shanghai):** keep the
legacy Admin fully in place and continue canonical §§3–8 in order on Mac. This
defers the 2.9.1 parity closure; the 19 known declarations in its three open
chains are not waived. No retirement date, removal, redirect or shutdown
(2.9.2/2.9.3) until parity and a separate owner decision. Continue existing
features only inside their approved implementation scopes. Keep A and B as
separate local schema units, with no live seed, deployment or migration run;
draft integration and all release approvals remain separate.

#### 16.8.6 W1 (§§3.1–3.4) — local implementation and QA only

Code reviewed at `7af15460252ff13e16db49b176d649a1e519c277` on Mac,
2026-12-18; this documentation checkpoint does not carry that code.

- §§3.1–3.2: migration A, canonical owner/recovery and last usable key
  protection are tested with disposable fixtures, not seeded or activated.
  Exact command proof rechecks current authority and deadlines under the
  target locks. The existing empty-table/OFF legacy-link limitation still
  applies; it is not proof of exact fallback link-remap tracking.
- §3.3: MCP, campaign polls/claims and enrolled Apple push use the current
  owner guard. Browser logout denies new MCP exchange; an already issued,
  independent statistics-only token keeps its own expiry unless revoked.
  Local database tests covered late claim expiry and lock order, revocation
  and duplicate claims. Provider I/O is outside locks, and an already
  committed valid delivery claim cannot be recalled.
- §3.4: ordinary Passkey sign-in has no Telegram pairing wait; the banner
  indicates missing Bot-link configuration, not a measured outage.
  Owner-only key management requires another Passkey and blocks revoking
  the last usable key. A revoked key cannot authenticate again; the UI
  explicitly says existing sessions stay open. Recovery resumes an unused
  grant without the shorter pairing cookie, preserves single challenge and
  single use, and gives sign-in/restart instead of resubmitting an uncertain
  registration. No real enrollment, provider, or credential was used.
- Local evidence at the code head: 893 Admin/checkout tests and 572
  subtests passed (150 opt-in skips), all 9 canonical browser scenario
  groups passed with virtual WebAuthn, and shell 14/14, strict OpenSpec,
  analytics/backend and 100 localization artifacts checked. The identical
  backend passed 106 tests and 71 subtests on disposable PostgreSQL.

**Still open:** the independent physical backup iPhone/recovery and staging
gates, CI and release on the held lineage. Draft #462 and this draft
candidate do not include that implementation or its migrations. Hosted
checks at `f5a4b7354` do not verify W1 or new candidate code. No activation,
live seed, production, staging provisioning or preview deployment was
performed for W1. §4.1.1 remains a separate STOP.

#### 16.8.7 W2 evidence and draft scope — §§4.2–4.4 only

The owner deferred the private-media decision and explicitly chose the
media-independent sequence §§4.2–4.4 (2026-12-18, 01:00 Asia/Shanghai).
The §4.1.1 stop stands. This decision authorizes no media changes,
receipt/QR/proof migration, §4.5 implementation or §5 work.

| Task | Status and evidence |
|---|---|
| 4.2 / S29, S36, O5 | **Held locally, not in the draft candidate.** The W1-dependent branch at `f029026ee` was checked on Mac: 68 focused tests and 43 subtests (2 opt-in skipped), 12 disposable PostgreSQL finance/race cases and 10 Chromium scenario groups. It keeps manual review atomic with audit and outbox, asks for a reason only on reject, retains the per-command 365-day Pro limit, and tests bounded fresh return to the account-scoped Inbox at 390/1440. Delivery is separate. Receipt viewing is a UI guard; the server checks the stored reference, not proof-of-view. |
| 4.3 / C29 | **Only runtime change in the draft candidate based on `f5a4b7354`.** Independently reviewed read-only Lava projection from `d1d311cbd`. The existing catalog shows configured offer/term prices in enabled USD/RUB. It distinguishes disabled, missing, unavailable and zero (not sellable), and never uses a saved snapshot as a current price. The unchanged invoice read shows whether an amount is expected or paid, separately from recorded renewal state. The existing active-or-unrecorded compatibility count is labeled as such; a missing metric is not zero and currency does not infer buyer region. Existing endpoints, signed settings and provider/financial actions are unchanged. No additional catalog query or provider request. |
| 4.4 / C42, O10 | **Evidence only in the draft candidate.** Existing `CourseAudioRepository.get` reads the stored `course_audio.file_id` by level/order/type; `_send_audio_file` passes it to the existing Telegram learner transport. Four synthetic Mac cases covered vocabulary, legacy dialogue, indexed dialogue and missing audio. Do not add an Admin editor or change playback, references, or legacy upload paths. O2 cutover remains gated; this is not live audio verification. |

**Affected clients:** owner Admin PWA only for the read-only projection;
learner PWA, Telegram Mini App, Android Play/Direct, Desktop and the
existing Bot/payment provider keep their previous contracts. §4.4
observes existing Bot behavior only. **Analytics/monitoring impact:** no
new events, metrics, writes, pricing or entitlement rules, platform
counting, or data collection; retain existing read/error and outbox
signals. Earlier and held-lineage evidence is not candidate CI, actual
provider/device QA or release approval.

#### 16.8.8 §4.5 partial evidence — receipt, not a private-store cutover

The dependency-free current C1 review drawer at `63a9e2c41` on Mac
distinguishes a loading receipt, no stored reference and an unavailable
image. Both decisions remain blocked until its existing protected preview
loads. Neither the proof nor the financial/notification path changes.
Synthetic transport and 390/1440 browser fixtures covered missing/503/success
without another window, a real provider call or write retry. The existing payout
browser ran with a fake uploader and fake notice transport. Integrated
receipts/QR/payout progress, replacement and private-store parity still need
the storage decision under §4.1. No media rule, live proof or deployment changed;
this is not full §4.5 completion and is not in #462.

A separate Mac-local projection based on #462 head `8edd22cf` covers only
this receipt drawer's presentation: loading, no stored reference,
unavailable preview, or displayed image. It uses the current protected
receipt endpoint unchanged; both decision gates, the existing reject
editor, Passkey, finance, and delivery policy stay as they are. No private
storage, QR/payout changes, migration, new query, telemetry, provider test,
or staging/release is part of this projection. The integrated §4.5 work
remains held; only the narrow visual projection is ready for independent
review after exact 390/1440 synthetic acceptance.

#### 16.8.9 §5.1.1 — current outbound Telegram dependency inventory

Mac source at `63a9e2c41`; report only, not a new delivery route or a scope
decision. The existing schedule/outbound synthetic suite passed 19 cases;
seven optional cases were not run in that suite.

| Stage | Observed dependency and boundary |
|---|---|
| Manual direct/self-test | `pwa_outbound.py:134–165`: canonical `users.id` selects the target. `_deliverable` then requires positive Telegram ID, unblocked account and Bot reachability; excludes allowlisted administrators except self-test. `recipient_hash` binds the Telegram ID and existing status/language/name/Bot-block evidence. |
| Broadcast | `pwa_outbound.py:146–153` calls `UserRepository.get_filtered_users` with all 11 segment filters and a 1,001-result guard. `user_repo.py:356–361` applies Telegram reachability/exclusion in SQL before the cap, not just on the loaded page. |
| Preview/sign/save | `pwa_outbound.py:162–175,221–269` signs and rechecks canonical recipient count/hash and copy. The model has one recipient per `(job_id,user_id)`, one body per job and no destination list. Scope must be frozen/signed and recorded per destination before any non-Telegram admission. |
| Claim/send | `pwa_outbound.py:275–285,288–311,357–426` rechecks current principal/expiry and the stored recipient fingerprint; the generic message still carries the Telegram ID. Legacy campaign attempt rows use campaign target provenance or that existing Telegram mapping. `app/main.py:873–902` hands generic messages to the Bot and checks the same canonical ID/Telegram mapping for delivery bookkeeping. Actor references in proof/stop/resume are authority, not a recipient filter. |
| Protected siblings | `pwa_payout_completion.py:138–150,201`, `pwa_partners.py:203,378–379` and `pwa_campaigns.py:354–388,525` reuse these legacy helpers/queues. Discount notices have their own predicate/hash/emitter. Preserve their payment/notice rules and Smart Reminder; the existing notification service can fan out or fall back and ordinary Web Push can retry, so neither is safe implicit selected-scope delivery. |

Existing signals, not proven new routes: PWA's bounded `active_subscriptions`
uses canonical device ownership, consent/revocation and a current authenticated
session. Android token registration plus a live canonical-owned Android device
and affirmative `notifications_allowed` distinguishes some reachable installs;
absent consent and unverified Play/Direct stay unknown, not recipients. Telegram
Bot block is not the same as an account restriction. Desktop is not a new target.

**Sequencing boundary:** §§5.1.2/5.2.1 cannot expose native admission/preview
ahead of exact signed destination persistence, current destination validation
and scope-safe claims/Inbox reads (§5.3). D19 also requires a measured budget
before adding preview/scope SQL; §1.4.3 is deferred, not measured. Leave
§5.2.2 media blocked by §4.1. The approved B migration remains local-only
at its own prerequisites, no real sends or query benchmark substitution.
Review/no-schema or pure independent work may continue without calling an
unproved destination operational.


#### 16.8.10 §5 — independent work and outstanding authority

| Task | Verified now / remains open |
|---|---|
| 5.1.1 | Source inventory above. No runtime authority change. |
| 5.1.2 | **Open:** candidate destination evidence is identified, but admission and retention require exact signed scope, §5.3.1 claims, §5.3.2 readers and D19 preview/query budget. Do not replace the old Bot restriction with an OR that the sender cannot honor. |
| 5.2.1 | The existing locale and 11 segment filters remain usable and bounded. Destination selection and `once` versus `all_selected` remain open; no new input accepted unless the signed worker/reader can enforce it. |
| 5.2.2 | **Held by §4.1:** no independent private media store confirmed. Keep any ordinary text-first flow and legacy attachments unchanged. |
| 5.3.1 | Approved B remains a separate local-only change after prerequisites; no empty schema, data backfill, worker or runtime switch was created. |
| 5.3.2 | Existing account-scoped PWA notice/Inbox reads passed two synthetic cases. Android current registration/payment paths ran in existing guards. Fresh scope-aware read/claim/ack and old-client isolation still require a signed, precisely stored destination marker; no unproven broadcast notice enabled. |
| 5.4 | Existing scheduler and outbound fixtures prove unchanged 30-minute session-limited scheduling, one-hour payload TTL, two workers and pending-only resume; 20 passed, 7 opt-in skipped in the combined suite including the new list regression. New destination claims must inherit these limits; that integration is open. |
| 5.5 | Existing protected discount/release/notice, Android and Smart Reminder regression set: 80 passed and 15 subtests (30 opt-in skipped) with synthetic provider adapters. New scope-aware adapters remain open. Do not route transactional or Smart Reminder notices through discretionary broadcast. |
| 5.6.1 | Candidate projection of Mac `8e280762b`: the existing Messages list shows the authoritative job state as a status pill and the reviewed recipient count, not reach/views. No extra request, private text or dispatch. Synthetic ASGI + virtual WebAuthn tests verified ready/completed list rows at 390/1440 and signed resume; no actual message sent. |
| 5.6.2 | Shared single editor, copy and existing filters tested. New destination, mode, media and exact per-destination preview remain open, blocked on the corresponding backend work above. |
| 5.6.3 | Existing zero/cap validation, exact proof, blocked/changed/uncertain checks have synthetic coverage. Additional Mac-local preview-only acceptance on draft `cf116122`: Chromium 390/1440 exercises actual missing-language and above-cap 400s and zero-target 409 with existing inline validation. The real 1,000-recipient preview returned after its editor closed and did not replace the new draft, request Passkey, create a job, or attempt delivery. No provider, signature, destination, policy or runtime change. New destination and mixed-language failure states remain open. Generic same-session failures belong to §8.2. |
| 5.6.4 | The current single direct-message editor uses a locked canonical ID. The draft keeps its existing profile More entry; the held code's relocated entry is not transferred. Per-destination job detail still needs §5.3 claims. |

**§5.6.3 stale audience, existing Telegram path only.** The standard
Chromium outbound test at 390/1440 now exercises real authenticated Prepare
and signed Save instead of injecting the final 409. Two synthetic eligible
accounts exchanged language membership after Prepare, keeping the count
and copy unchanged; Save refused the changed digest. No job, recipient or
command audit committed, the verified proof remained unconsumed, and no
delivery was attempted. Read current loaded the empty history. A new
explicit review obtained the changed audience digest; cancelling its passkey
did not submit. This verifies rejection and no automatic replay, not
draft retention or per-destination previews under D23/D25.2. No runtime
or authority changed.

**D25.4 / §5 local Messages detail only.** During a disposable worker test,
an interrupted outcome write left a claimed recipient in attempting. Signed
resume tried only the pending recipient, then left the job complete with the
old claim still attempting; signed Close instead recorded it as uncertain.
The existing Messages detail now presents terminal (complete/closed)
attempting counts under the existing Unknown row, added to recorded uncertain
counts. Active jobs still show actual attempting. Read current reflects a
later recorded outcome; attempted never means delivered or read.

The renderer uses a copy for display only. API counts, control availability,
dedicated Campaigns and legacy counters, workers, timers, polls, sending and
retry rules are unchanged. The shared Messages detail represents generic
recipient states even when the job originated elsewhere. D25.4 remains open
for signed-close availability, durable normalization, and late ACK policy.
This local visual projection is not a provider, cross-platform or release
acceptance result.

#### 16.8.11 §6 and §7 — current independent evidence and limits

- §6.1: the read-only vocabulary projection of Mac `951e65aa3` resolves explicit PWA, Android and Telegram
  (Mini App ad surface) to the existing client keys. Explicit legacy
  Desktop reporting is separate. Empty and unsupported leaves never imply
  new targets; existing saved/default settings are unchanged. Exact tests
  cover all subsets, order/parents, empty, Desktop and ambiguous platform.
  In the existing signed C11 placement editor, Desktop membership is a
  read-only historical indicator, not a selected target. Saving an edited
  placement requires Mini App, PWA or Android, except a standalone ON → OFF
  change that leaves every other field and client unchanged. This preserves
  the placement-wide stop even on a legacy Desktop-only row. No legacy
  normalization, ad serving/view, provider or per-creative rules change.
- §§6.2.1–6.2.2: PWA POST already checks `next_ad` against the authenticated
  PWA account; Mini App and Android pass fixed server-owned clients to
  `record_view` without the same in-method scope check. Persisting a view
  after disable must be refused, but adding a new placement-scope DB read
  to Android/other writes needs the D19 measured budget. One indexed
  snapshot or statement reuse must be verified before implementation;
  do not change paid audience policy, response contracts, or attribution.
- §6.3: `pwa_campaigns.DiscountCreate` and `DiscountCampaign` have
  audience, method, plan, validity and quota, not independent visibility,
  notification and redemption fields. Keep current pricing/redemption and
  Play policy. New notification scope depends on §5, and typed storage
  changes require the separately reviewed smallest authorized design.
  §6.4 must not show unsupported switches as working.
- §§7.1–7.2: current Users `_user_segment_clause`/search have no inclusive
  platform filter, and statistics have fixed single-client reads.
  `UserClientPresence` and canonical device metadata are evidence, not
  interchangeable active/signup/reachable claims. New aggregate/filter SQL
  needs a measured D19 budget and must be shared read-only across list,
  statistics and export. §7.3 must not offer non-working platform controls.

**C04/C39 / §§7.1–7.2 D26: local selector contract only; wiring held.**
The local projection based on `ef8374b8` carries only the pure normalizer
and focused tests from archived `9d0a89f91`. The current Users reader
has no platform input; Statistics and its export still use the existing
single legacy platform. Keep the selector in the existing read owner
(`pwa_read.py`), not a new service or registry. The §6.1 ad vocabulary
is a different serving capability policy: it collapses Android and Telegram
ad clients and cannot stand in for learner read membership.

The selector orders and deduplicates selected leaves, expands Android and
Telegram parents without counting them, and keeps explicit empty separate
from All. A requested unsupported leaf makes the explicit selection
unavailable as a whole; forbidden leaves are rejected before capability is
reported. All intersects supported and permitted leaves and includes Unknown
only when the metric and permission allow it. Reader-owned OR membership,
canonical account deduplication before pagination/aggregation, time grain,
metric-specific evidence and matching search/summary/export snapshots
remain requirements, not implemented reads.

The prior local provenance audit found linked Android devices and used
Play/Direct acquisition paths, not attested installed distribution. Do not
substitute versions, ad client values, APK requests or store links for that
evidence. Telegram identity does not prove a Bot visit or Mini App activity;
PWA sign-in/foreground is separate from the existing PWA handoff metric.
Do not infer payment or event attribution from presence. The 32 leaf subsets
in the pure tests are selector tests, not evidence that these leaves are
currently reportable. No route, reader, query, cache, role, UI, storage or
analytics event is added. D19 staging budget and per-reader provenance,
authorization and snapshot verification still gate any wiring. This does
not close §§7.1–7.3 or authorize a push or release. Local rollback: remove
the unreferenced helper and tests; no data changes.

**1.5 / C10 (§6.2.3 — implemented on draft PR #462, owner-approved sequential continuation):**
`CourseAdCreative.target_clients` (`VARCHAR(32) NULL`, Alembic `0174_course_ad_creative_target_clients`
with PostgreSQL CHECK constraint and zero backfill) stores an optional canonical
3-leaf mask (`miniapp`, `pwa`, `android`) without touching retired `platform_links`.
`NULL` retains historical effective placement behavior; `""` (explicit empty set)
never serves or accepts views; non-NULL masks exclude `desktop` and unknown/new
platforms. Enforced in the common `AdPlacementService` serve (`list_for_placement`
/ `next_ad`) and view (`record_view`) gate with zero extra DB queries, and bound
to the exact signed CAS revision hash in `pwa_marketing.py` (`set_target_clients`
and `course_ad_create`) plus the Admin PWA creative editor.

#### 16.8.12 §8 navigation and exact draft boundary

This local candidate is based on the existing draft head `11864c60`.
Only §5.6.1 message-list presentation, §6.1 pure platform vocabulary and
§8.1 permission-bounded section search are projected as code. Search
uses the same existing seven Uzbek Cyrillic owner routes, at 390/768/1280,
with no action execution, new query or persistence. It does not replace
an open editor. The held checks above and older draft CI do not establish
hosted CI, staging, a real device or release for this new candidate.

§8.2 is separate Mac-only work on the held lineage at `ca8af08f9`.
Its synthetic error/re-read tests do not authorize transferring the
shared management flow to this candidate. Retain W1, §§4.2 and 4.5,
§8.2, Creator and both migrations outside this candidate. No preview,
main merge, provider calls, private storage or user actions are
authorized by these notes.

#### 16.8.14 §5 — signed message destinations (draft PR #462, 2026-12-20)

Owner decisions 2026-12-20: media stays in the Telegram Bot store (above),
and a local PostgreSQL measurement replaces the unavailable staging budget
for this draft; staging measurement remains a release gate.

Implemented the approved structural proposal B (§16.8.1) as migration
`0175_admin_pwa_outbound_destination_claims`: one empty child table under
the existing recipient (composite PK/FK with cascade, destination and status
checks, one pending index). Downgrade refuses while claims exist. Verified on
disposable PostgreSQL 15: up, `desktop` refused by CHECK, nonempty downgrade
refused, cascade from recipient, down and re-up; the 0103→0175 QA rehearsal
passes.

The existing editor now sends `destinations` (telegram, pwa, android) and
`delivery` (`once` default per O6, or `all_selected`), both inside the signed
operation and audience digest. `/me` lists only destinations whose adapter is
switched on; with Telegram alone the editor and contract are unchanged and no
claim rows exist. Eligibility is server-side: Telegram = reachable Bot chat;
PWA = current consented push installation with a live session; Android =
live owned device that allows notifications. A broadcast applies the OR of
the selected destinations in SQL before the 1,001 cap. `once` keeps the most
recently seen eligible destination (Mini App presence, PWA/Android device
`last_seen_at`; ties: Android, PWA, Telegram).

Dispatch keeps the claim-before-IO rule: each pending claim is rechecked
against its signed target hash under the recipient lock; a changed or
vanished target is skipped and never replaced by another destination.
Adapters: Telegram uses the existing Bot emit; PWA writes a PWA-only inbox
notice (`admin_message_pwa`, status `pwa_only`) and its push outbox events in
one transaction; Android writes `admin_message_android` with no Telegram
payload or fallback time, then asks FCM outside the transaction (none
accepted ⇒ the notice is removed and the claim is skipped; provider error ⇒
uncertain, never retried). A refusing phone can no longer schedule a Bot
copy for a notice that has none. The learner inbox filters the other app's
scoped key on the server, so old PWA/Android clients never list it. Stop and
close settle claims like recipients; the job detail shows per-destination
counts. Media remains Telegram-only for these jobs until the proxy reader
lands.

Tests: `tests/test_admin_pwa_outbound_destinations.py` (9), existing outbound,
schedule, campaign, discount-notice, Android notice/inbox and PWA auth suites
(182 + 53), PostgreSQL outbound/schedule (24) and admin migration rehearsal
(20), Chromium `tests/e2e/admin_pwa_message_destinations_browser.py` at 390.
Analytics Impact: none new; existing outbound/account-notice and push
outbox facts are reused, no learner event. Monitoring Impact: existing Admin
outbound uncertainty logging and Android/PWA notice paths; no new learner
route. Open: media proxy for PWA/Android (§5.2.2), real device acceptance
(§6.2), staging budget before release.

#### 16.8.15 §7.1 — Users platform filter and the local D19 budget (2026-12-20)

The Users directory accepts `platforms` (`pwa`, `android`, `telegram`): OR
inside the selection, AND with the segment and search, one row per canonical
account, cursor reset on change, empty = every account. Evidence matches the
Statistics platform cards: PWA and Android = a current (not revoked) linked
device of that platform (Android covers Play and Direct, O7); Telegram = a
linked real Telegram identity. Membership is not proof of recent use or
reachability; accounts with no such evidence appear only under All. The
existing filter panel gains one Platform group (toggles keep the panel open;
the existing reset clears it). Requests go through the existing read-scope
resolver, so unknown or partial leaves are rejected.

Local D19 measurement (owner decision 2026-12-20) on disposable PostgreSQL 15
with 20,000 accounts, 5,000 devices, PWA subscriptions and Android tokens,
after ANALYZE: Users page (segment free, limit 30) executes in 0.09 ms (All),
0.47 ms (PWA), 0.71 ms (Android+Telegram), 1.18 ms (all three), ≈5 ms per
request including the existing page reads; the device EXISTS uses
`ix_desktop_devices_user_id` or a 132-cost seq scan. Scoped message audience
at the 1,001 cap: 27.5 ms (PWA) and 88.5 ms (all three) including the bulk
target reads. No new index is needed at this scale; staging p95 remains a
release gate. Tests: `tests/test_admin_pwa_users_platform_filter.py` (D22
fixtures A–F) and the Chromium Users filter steps in
`tests/e2e/admin_pwa_message_destinations_browser.py`. §7.2 (Statistics and
export on the same selection) and §7.3 chips remain open.

#### 16.8.16 §6.3/§6.4 discount scopes and Penpot alignment (2026-12-20)

Owner request: the interface must follow the existing Penpot file "Admin
PWA". Checked through the Penpot MCP and the 2026-12-20 export (same ten
pages and board counts as §17.4). Implemented to the mockups:

- **Маркетинг · "Хабар юбориш · битта ойна"**: kind in the header,
  "Кимга · аудитория" chips (Платформа / Тил / Обуна / Фаоллик), "Қўшимча
  фильтрлар", destination toggles (PWA, Android, Telegram бот) with the Mini
  App and once-per-account notes, UZ/RU/TJ tabs, and the "Юборишдан олдин"
  card fed by the read-only `messages/preview` (Мос, Етказиш мумкин,
  Четлатилган, Етказиш). Chips render 12px text over a transparent native
  select because the Admin iOS rule keeps controls at 16px. Delivery is once
  per account as the mockup states (`all_selected` stays API-only). The
  mockup's "Фото ёки видео қўшиш" is not offered for plain messages yet:
  §5.2.2 media proxy is open.
- **"Хабар натижаси"**: title, coloured state, one card per destination,
  one summary line, red Тўхтатиш; exact counts under "Батафсил".
- **"Чегирма · созламалар" (Чегирма яратиш)**: Тури, Қиймати, Амал қилиш
  муддати, UZ/RU/TJ text tabs (first line = title), and "Уч мустақил доира":
  Кўрсатиш → `display_clients` (promotional offer block), Хабар бериш →
  `notify_destinations` (signed notice, no fallback), Фойдаланиш →
  `checkout_clients` (price quoted and accepted; Play never opens external
  checkout). Migration `0176_discount_campaign_client_scopes`, NULL = old
  behaviour; display and notice must be inside checkout. Mini App, PWA,
  Android, Bot offer button and Lava pass their client; Desktop and unknown
  callers never receive a scoped price. Created paused; segment, method,
  plan, quota, repeat and status sit under "Қўшимча шартлар".
- **Фойдаланувчилар · "Танланган платформалар" / "Платформалар" /
  "Платформа мезони"**: chip under the search, sheet with criterion
  (Тасдиқланган мавжудлик, Хабар етказиш мумкин), all, PWA, Номаълум
  манба, Android (Play + Direct together: not attested separately) and
  Telegram Бот / Mini App. The mockup's other criteria (registration
  source, last active session, active in period) and the "Кириш
  платформаси" column need new evidence reads and are not shown as controls.
- No Penpot board exists for the HSK AI SHOP context (J1 missing); it reuses
  existing Admin components.

PostgreSQL 15: 0176 up, CHECK refuses `desktop`, valid subsets accepted,
down and re-up; 0103→0176 rehearsal passes. Analytics Impact: none new
(existing checkout, notice and push facts). Monitoring Impact: no new
learner route; reviewed exemptions for the scoped checkout adapters.

#### 16.8.13 §11.1 / S41 — HSK AI ⇄ HSK AI SHOP context (draft PR #462, 2026-12-20)

The fail-closed owner bridge (`pwa_shop_bridge.py`) now backs a visible
two-context switch: HSK AI keeps its seven routes; HSK AI Дўкон shows exactly
Products, Batches, Finance and Demand & Recommendations. The switch appears
only when the bridge flag, HTTPS Shop origin and Ed25519 key are valid and the
session is a Passkey session. Each section reads the Shop's own owner API with
the 15-minute bridge bearer: `/overview` (four section counts, owner queue,
pauses) plus `/products` or `/logistics/batches`. A `null` count is shown as
unknown, never zero; a section the Shop reports as unavailable says so; a
failed list stays inside its panel. Concurrent reads share one assertion
exchange. Switching remembers each context's last section, closes drawers,
clears the back stack and drops all Shop data, so the next visit reads again.
All Shop writes (offers, pauses, LakLak) stay in the Shop's own admin; the
parent shows no enabled Shop mutation control.

Evidence: `tests/test_admin_pwa_shop_bridge.py` (13) and Chromium
`tests/e2e/admin_pwa_shop_browser.py` at 1280/390 with the real parent
bridge/ASGI and a fixed fake Shop API. No new parent route, table, migration,
job or dependency. Analytics Impact: none (owner-only Admin reads, no learner
event). Monitoring Impact: not applicable (no learner route or shared source).
Open: §§11.2–11.6 (recommendation policy, Pro offer, achievement coupons,
aggregates, pilot) still need their own owner start and Shop contracts.

#### 16.8.17 §11.2 and §11.5 — Shop learner policy and demand aggregates (draft PR #462, 2026-12-21)

Owner start: 2026-12-21 ("Ruxsat bulargayam … boshla") for slice J
§§11.2–11.6. Contracts read from Shop `origin/main` (`e1167b8`):
parent-integration and marketing-recommendations specs, `PLAN.md`
S10.02a/S10.03a/S10.04a/S12.04a–f/S14, and the owner API.

§11.2 — parent-owned learner recommendation policy. One `bot_settings`
key (`shop_recommendation_policy`) edited through the existing signed
`marketing.update` command (prepare → Passkey step-up → CAS execute →
content-free audit). Defaults: master OFF, TJ only (fixed until the owner
extends it), LakLak ON, China preorder OFF, new account 48 h, account
interval 3 days, same product 7 days, catalog snapshot at most 24 h old;
all four limits adjustable within bounds. The Marketing row and the
command exist only while the Shop bridge is authorized (absent from reads,
404 on prepare/execute otherwise). `app/services/shop_recommendation_policy.py`
holds the single SHOW/NO_SHOW decision for every learner surface: OFF,
non-TJ/unknown country, no concrete learning evidence, missing, stale or
future snapshot, new account, account interval, product repeat, disabled
source, unavailable offer or non-HTTPS destination all mean NO_SHOW. It
calls nothing and grants nothing. No learner surface reads it yet: the
Shop does not publish a versioned verified catalog snapshot for the
parent, so every learner decision would be NO_SHOW (S12.04d payload/TTL
still open on the Shop side).

§11.5 — aggregate projection only. Demand & Recommendations reads the
Shop's own `GET /api/v1/owner/recommendations/demand` for the last 30 days
with the existing bridge bearer and shows the funnel (visits, product
views, QR scans, external clicks, requests, quotes, checkout started,
funds received, verified sales, fulfilled, refunded) plus unmet demand.
A missing value is unknown, never zero; clicks stay separate from sales.
Nothing is stored in the parent. The section also links to the parent
policy (Shop S11.05a). The Shop has no finance aggregate read yet, so
the slice H consolidated Shop finance line stays unavailable.

§§11.3, 11.4 and the parent half of 11.6 follow in §16.8.18.

Evidence: `tests/test_admin_pwa_shop_recommendation_policy.py` (pure
decisions, hidden-until-bridge, signed CAS save, replay, bridge withdrawn
before execute, strict input) and Chromium
`tests/e2e/admin_pwa_shop_browser.py` (30-day period, unknown vs zero,
Demand → policy link, out-of-range input never signs, signed save stored).
No new route family, table, migration, job or dependency. Analytics
Impact: none (owner-only Admin read/settings; no learner event). Monitoring
Impact: not applicable (no learner route).

#### 16.8.18 §11.3, §11.4, §11.6 — HSK AI side of the P7 learner bridge (draft PR #462, 2026-12-21)

Owner instruction 2026-12-21: finish the HSK AI side now; the Shop is the
owner's own business and will integrate safely later, without extra
paperwork. The parent therefore defines the P7 contract itself, OFF and
fail-closed until the Shop side exists.

P7 trust (`app/services/shop_p7.py`), separate from the P3 customer issuer
and the Admin owner bridge: `SHOP_P7_ENABLED`, `SHOP_P7_SHOP_ORIGIN`,
`SHOP_P7_PARENT_ORIGIN`, `SHOP_P7_SHOP_PUBLIC_KEY` (Shop → parent),
`SHOP_P7_SIGNING_KEY` (parent → Shop) and `SHOP_P7_COUNTRY_HEADER`. Every
token is compact EdDSA JWS with header `typ: hskai-p7+jwt` and claims
`iss`, `aud`, `purpose`, `jti`, `iat`, `exp`; purposes are
`premium_qr_claim` and `catalog_snapshot` (Shop-signed) and
`learner_milestone_proof` (parent-signed). Country comes only from the
configured trusted proxy header; none is configured today, so every TJ-only
feature stays hidden (no geo service, per the owner's region decision).

§11.3 Premium QR → Pro: `POST /api/v3[/pwa|/android]/shop/qr/claim`
(`{"token"}`) verifies the Shop token, applies the owner policy (Marketing
"Премиум QR → Pro": percent 1–90, offer hours 1–720, Free/Trial/Pro,
claim budget; OFF) and creates one personal `DiscountCampaign` through the
existing repository and checkout. Migration 0178 adds the unique
`discount_campaigns.external_claim_ref` (`shopqr:` + SHA-256 of the code
id). The window starts at the claim; a rescan on any device returns the
same offer; another account gets `code_used`; no stacking; budget counted
under one lock with the unique index as backstop. No region filter (a
printed code is not a TJ-only learner offer).

§11.4 Achievement → LakLak coupon: `POST …/shop/milestones` returns, for TJ
learners only, one parent-signed proof per reached configured milestone
(Marketing "Ютуқ купонлари": streak 3–365 days, XP totals, HSK level
completion; OFF). Facts are read from server rows (course profile
longest/current streak and XP total, per-level completed lessons). `sub`
is the P3 client-scoped subject; `jti` is deterministic per account and
milestone, so the Shop grants once across devices. The coupon pool,
benefit and redemption stay in the Shop/LakLak.

§11.6 parent half: `POST /api/shop/p7/catalog-snapshot` (`{"snapshot"}`)
stores only a newer verified revision (≤ 500 offers, HTTPS destinations,
LakLak/China source, RU/TJ titles and an optional UZ one, learning tags,
and an optional product `video`: `url` on the Shop's own origin,
`duration_seconds` 5–120, `languages`), and
`load_snapshot` feeds the §11.2 decision. Still open for the pilot: the
learner card UI (Penpot first), impression recording through the
analytics registry for the cross-device caps, the evidence → tag ranking,
device QA on PWA, Mini App and Android, and the owner's activation.

Shop side still to build against this contract: sign QR tokens and
snapshots, verify parent milestone proofs (parent public key from
`SHOP_P7_SIGNING_KEY`), dedupe by `jti`, and redeem LakLak codes.

Evidence: `tests/test_admin_pwa_shop_p7_bridge.py` (config fail-closed,
token purpose/type/issuer/audience/signature/expiry, claim window, replay,
other account, states, stacking, budget, concurrent claims and budget on
PostgreSQL, milestone proofs and determinism, snapshot monotonicity and
validation, learner router on all three surfaces, no token in logs) and
`tests/test_admin_pwa_shop_recommendation_policy.py` (both new Marketing
policies hidden until the bridge, signed save, strict input). PostgreSQL:
0178 up, unique refusal, legacy NULLs, down, idempotent re-up; Alembic
0178 → 0176 → 0178. Analytics Impact: none yet (no learner surface emits
events). Monitoring Impact: new learner routes answer
`shop_unavailable` until configured; no client change.

#### 16.8.19 §7.2 — Statistics platform table on the Penpot design (2026-12-21)

Owner decision 2026-12-21: follow Penpot, not the D22 multiselect, for
Statistics. The header keeps its single platform choice (Penpot
«Платформа танлаш»: All, Android, Telegram Mini App, macOS, Windows,
iPhone PWA). Under All, «Платформалар» becomes the Penpot table
«Платформалар бўйича фаоллик» (Платформа · Ҳисоблар · Давр): one row per
platform with the active accounts of the window actually measured (7 days
for the 7-day period, otherwise the rolling 30 days, labelled as such),
Telegram Mini App with its 30-day foreground presence only, and a separate
«Номаълум» row that is «Ҳали маълумот йўқ», never zero. Two notes say rows
are not additive and the overall scope counts an account once. A single
selected platform keeps its detailed inventory and activity card. The
versions table is unchanged.

Not changed, deliberately: the overall statistics payload stays as pinned
by the V10 regression fixture, so iPhone PWA shows «—» under All and its
count appears under its own filter; the export keeps its per-platform
metric sets and the `platform_counts_overlap: true` label instead of
gaining table rows. Evidence: the Chromium statistics step in
`tests/e2e/admin_pwa_browser.py` (six rows, unknown row, both notes). No
backend, route, table or analytics event change. §7.3 (chips, clear
optional filters) remains open.

#### 16.8.20 §7.3 — Users active filter chip, clear optional, other platforms (2026-12-21)

Penpot «Рўйхат · 2 платформа ва Pro», «Мос аккаунт йўқ» and the status
sheet, applied to the existing Users page (no new panel):

- The optional status filter is one removable chip under the search
  («Pro ×», accessible «Фильтрни олиб ташлаш: Pro»); removing it keeps the
  search text and the platform scope.
- The platform selection is the required read context (D22 §3): its chip
  and criterion line stay, and «Қўшимча фильтрларни тозалаш» (shown only
  while a status is applied) clears the status only. This replaces the old
  «Барчаси» reset that also cleared the platforms (§16.8.15).
- The status panel says «Танланган ҳолат дарҳол қўлланади.» (apply on
  change, no Apply button).
- A filtered empty result shows «Мос аккаунт топилмади», the searched text
  («Танланган доирада «…» топилмади.»), «Қидирув ва фильтрлар сақланади.»
  and, while platforms narrow the scope, «Бошқа рухсатли платформалар»,
  which widens only the platform scope and keeps search and status.
- A late answer from a superseded read never replaces the newer screen
  (existing read generation), now proven in the browser test.

Evidence: Chromium steps in `tests/e2e/admin_pwa_message_destinations_browser.py`
(chip text and label, no-match copy, widen request without `platforms`,
clear keeps `platforms: ["pwa"]`, chip removal, a 1.5 s late Users answer
after switching to Payments). No backend change.

#### 16.8.21 Section 8 — command search and draft recovery (2026-12-21)

8.1 was already in place and is recorded here: the section search
(Ctrl/Cmd+K and the header entry on iPhone) is built only from the routes
the current context permits (seven HSK AI routes, four Shop routes), never
runs an action and makes no search request. Evidence:
`tests/e2e/admin_pwa_ui_cleanup_browser.py` at 390/768/1280 and the scoped
search step in `tests/e2e/admin_pwa_shop_browser.py`.

8.2: shared editors (messages, campaigns, settings, marketing and the other
`managementForm` editors) already kept their unsent values on a transport
failure before submit («Амал юборилмади. Ўзгаришлар шу ойнада қолди.»),
showed «Натижа олинмади.» with a re-read after a lost save, and «Маълумот
ўзгарган.» with a re-read on 409 (`tests/e2e/admin_pwa_outbound_browser.py`).
The remaining loss is fixed: the course access, HSK 3.0 and Lava settings
editors replaced the whole drawer on any error, so a network failure before
submit (prepare, Passkey options or verify) lost the chosen values. They now
keep the editor, show the same notice and re-enable the save; after submit
an unknown result still shows «uncertain», and 409 still shows «changed».
Evidence: the offline steps in `tests/e2e/admin_pwa_settings_browser.py`
(course access prepare and HSK 3.0 Passkey options fail once; values,
notice and enabled save remain; no audit row; the retry saves) and
`tests/test_admin_pwa_shell.py`. No backend change.

#### 16.8.22 §9 NXT-020 economics and §10 status (2026-12-21)

Owner start 2026-12-21 («План буича давом эт, рухсатим кутилаётганларига
рухсат»); for screens without a Penpot board the owner said to derive them
from the existing screens.

**§9.1 research — which metric each recorded source can support (§16.9):**

| Metric | Recorded source today | Verdict |
|---|---|---|
| Cash flow | approved payments per original currency (Lava payments are Payment rows, so Lava invoices are not added again); owner manual expenses (portfolio `manual_expense`, original currency); paid partner payouts (`partner_payouts`, local currency, `reviewed_at`) | **Actual**, per currency, never summed across currencies. Refunds/chargebacks have no recorded date: shown as unknown, not subtracted from a period. AI usage cost is a stored estimate (label estimate). Server/API invoices, advertising and owner time are not recorded unless entered as expenses. |
| CAC | partner payouts paid ÷ partner referrals with `first_paid_at` | **Actual for the partner channel only**; other acquisition spend is not recorded, so blended/fully loaded CAC is unavailable. Zero first payers ⇒ unavailable, never zero. |
| LTV | approved revenue per registration-month cohort (canonical payment→account join) | **Revenue LTV actual**, observed horizon only, no prediction. Contribution LTV unknown (variable costs not attributed per account). |
| ROI | no investment/return classification on expenses | **Unavailable** until expenses carry a category (added in §9.3 below). |
| Break-even | no fixed vs variable split | **Unavailable** until expenses carry a category (added in §9.3 below). |
| Time cost | no owner-hours record | **Unavailable** until owner time is recorded (separate entry, §9.3 below). |

**§9.2:** `app/services/business_economics.py` — `cash_flow`,
`revenue_ltv_by_cohort`, `partner_cac`; read-only, every value labelled
actual / estimate / unknown, `None` for an unavailable ratio, bounded reads
(`detail_limited` above 50,000 rows). Tests:
`tests/test_admin_pwa_business_economics.py` (empty ≠ zero, mixed TJS/USD
kept apart, Lava counted once, dateless refunds unknown, cohort per-registered
and per-paying, partner CAC).

**§9.3 STOP (owner decision needed):** expenses are already entered in the
existing ledger. ROI, break-even and time cost need two inputs the ledger
does not hold: an expense category (fixed / variable / acquisition /
investment) and weekly owner hours with an optional hourly value. Both
change stored data, so they wait for the owner's choice.

**§9.3 done (owner 2026-12-21: «Ha, daftarga qo'sh», «Ha, daftarga alohida
yozuv»):**
- Migration `0179_portfolio_category_and_owner_time`: two nullable columns on
  `portfolio_transactions` — `expense_category` (fixed / variable / acquisition
  / investment, NULL = not categorized) and `hours` (NUMERIC(6,2)) — with
  checks `ck_portfolio_transactions_expense_category` and
  `ck_portfolio_transactions_hours` (0 < hours ≤ 168), also declared on the
  model so `create_all` databases match. No backfill. Downgrade drops the
  checks, deletes the non-cash `time` rows (meaningless without `hours`) and
  drops the columns. Rehearsed on local PostgreSQL 15: create_all → stamp →
  downgrade 0178 → upgrade → bad category / hours rejected → downgrade keeps
  cash rows → upgrade, single head.
- Expense category: the existing signed ledger command (`portfolio.add`,
  target `manual`) takes an optional `category`, allowed only for an expense;
  the editor requires it for expenses. A correction carries the new category;
  its reversal copies the original's. A category-only change counts as a
  change.
- Owner time: a separate signed command (`portfolio.add`, target
  `owner_time`; step-up, CAS on the hourly value in USD, audit row) writes
  `transaction_type = 'time'`, source `owner_time`, the week's Monday as its
  date, hours and an optional hourly value. Never cash: money totals filter
  `profit` / `expense`, and the cash history (`list_history`, Telegram bot and
  legacy admin) now lists only those two types. Time entries are not listed or
  corrected in the ledger in this pass.
- Metrics (`period_economics`): per currency — ROI % = (receipts − all costs)
  ÷ investment (period ROI, not attributed per investment); break-even = fixed
  costs ÷ contribution per paying account (receipts − variable costs), rounded
  up; fully loaded CAC = (acquisition expenses + paid partner payouts) ÷
  first-time paying accounts; cash profit and economic profit (cash profit −
  valued owner time). Each is `None` (shown «Ҳозирча маълумот йўқ») when its
  input is missing; uncategorized expenses count as costs but cannot be split.
- UI: «Вақт қўшиш» next to «Ёзув қўшиш»; category select in the ledger editor;
  «Даромадлилик» section in the economics panel. Evidence: the ledger step in
  `tests/e2e/admin_pwa_settings_browser.py` (category on correction and
  reversal, owner time through the signed command, panel figures) and
  `tests/test_admin_pwa_business_economics.py`.
- Also fixed: ledger rows rendered with the browser's grey button background;
  they now use the panel tokens.

**§9.4:** Payments → «Қўлда киритилган ёзувлар» shows the economics above
the ledger, built from the existing finance groups and tables (no Penpot H1
board): «Пул оқими · 30 кун» per currency with labels, the partner-channel
customer cost and revenue by registration month. Read through the owner
session (`POST /api/admin/v1/economics/read`, `days` 30 or 90, no step-up,
no write). Evidence: the ledger step in `tests/e2e/admin_pwa_settings_browser.py`.
Export: «Юклаб олиш» under the economics panel (the shared download menu) →
`POST /api/admin/v1/economics/export` (`days`, `format` json | csv), the same
owner-session read rendered as a file: JSON as read, CSV as flat
`metric,value` rows; a text cell that would start a spreadsheet formula
(`= + - @`, tab, CR) is prefixed with `'`, numbers stay numbers; 128 KiB cap,
`no-store`. Tests: `EconomicsExportTests` and the e2e ledger step (CSV and
JSON downloads).

**§10 blocked:** NXT-021 Phase C (the abandoned-checkout feedback sender) is
still PLANNED; §10.1 aggregates its records, which do not exist yet. No data
model is invented here; §10 starts when NXT-021 Phase C ships.

#### 16.8.23 §12.3 — D26 diff audit of draft PR #462 (2026-12-21)

Diff `origin/main` `bd52b837a` (2026-12-20) → branch head after §9.3/§9.4
(194 files). Every added persistent structure, route, job, dependency and
resource, with the ledger entry that justifies it:

| Kind | Artifact | Ledger / reason |
|---|---|---|
| Table | `admin_pwa_authorities` (0177) | D26 conditional candidate (1); row A above; W1 §16.8.6 |
| Table | `admin_pwa_outbound_destination_claims` (0175) | D26 conditional candidate (2); §16.8.14 |
| Column | `course_ad_creatives.target_clients` (0174) | §16.8.11 |
| Column | discount campaign client scopes (0176) | §16.8.16 |
| Column | discount campaign external claim ref (0178) | §16.8.18 |
| Columns + checks | `portfolio_transactions.expense_category`, `hours` (0179) | §16.8.22 (owner decision §9.3) |
| Routes | `/api/admin/v1/auth/passkeys/list`, `prepare-revoke`, `revoke` | W1 §3.4 owner-only key management (§16.8.6); narrow typed routes on the existing passkey model, listed here by name |
| Routes | `/api/admin/v1/shop/bridge/assertion`, `step-up` | §11.1 / S41 owner bridge (§16.8.13; added with the fail-closed bridge before its UI step) |
| Route | `/api/admin/v1/messages/preview` (read-only) | §16.8.14, §16.8.16 |
| Routes | `/api/admin/v1/economics/read`, `export` (read-only) | §16.8.22 |
| Routes | `/api/v3/shop/qr/claim`, `/api/v3/shop/milestones` (+ `pwa/`, `android/` client prefixes), `/api/shop/p7/catalog-snapshot` | §16.8.18 (P7, fail-closed OFF) |
| Settings | `ADMIN_PWA_CANONICAL_OWNER_ENABLED` (False), `ADMIN_PWA_LEGACY_OWNER_FALLBACK_ENABLED` (True: current behaviour, transitional), `ADMIN_PWA_SHOP_BRIDGE_*` (OFF), `SHOP_P7_*` (OFF) | W1, §11.1, §11.3–11.6; every new path is OFF until the owner enables it |
| CI | existing `admin-pwa-security.yml` only: path triggers for the new files, the Shop, swipe-back and message-destination browser suites, one PostgreSQL test id | no new CI framework (D26 enforcement) |

**None added:** scheduler job or worker, Python/JS dependency
(`requirements.txt` unchanged; `cryptography`, `PyJWT`, `webauthn`, `aiogram`
were already pinned), external service, storage/database/Redis provider,
recurring spend or infrastructure resource. No route was removed.

**Result:** no unexplained addition. Two route families (passkey management
and the Shop owner bridge) were justified only in prose; they are now named
in this table. CI path triggers now also cover `business_economics.py`,
`portfolio_service.py`, the portfolio model and migration 0179.

## 17. Screen inventory and Penpot mockup plan

### 17.4 Native Penpot frame → task inventory (W0 1.6)

Read-only evidence from the Mac-local **Admin PWA** Penpot file, saved native
revision **254**, 2026-12-17. The 10 pages below index all **387 top-level
design artboards**, including named overlays and archives. The zero-ID
page roots and nested layout/component frames are not separate screen designs.
Sizes reflect native canvas geometry (rounded to at most two decimal places),
not browser viewport assumptions; duplicate names have distinct object suffixes.
No shape, link, component or data was edited. The saved revision is newer than
the previously accepted rev253 reference; the index does **not** extend that
approval or equate the separate private Finance demo to native coverage.

The required cases below follow canonical §17.2 at `fe40518e1`. “Present”
means an actual design reference exists; it is not a claim that every state,
interaction, language string or platform is approved or implemented. Existing
reference screens do not open extra work. Archives are not acceptance sources.

| Required design | Linked implementation tasks | Native evidence or gap |
|---|---|---|
| P0 shared foundation | 2.10.4, 2.11.2–2.11.8 | **Partial.** Shell, bottom sheet, confirmation and success patterns appear across pages. **Missing** standalone foundation/state matrix; use the written P0 rules, not invented boards. |
| A1 placement policy | 2.2.2 | **Present:** six named Marketing A1 overview/placement boards, plus P0 save states. |
| A2 trial risk/revoke | 2.3.2 | **Present:** Course `Синов хавфлари` and `Синовни текшириш` pairs. **Missing** dedicated risk passkey state; retain the approved shared pattern. |
| A3 partner rates | 2.4.2 | **Present:** `Ҳамкор ставкалари` at both widths. |
| A3b Creator/rates extension | 2.4.3 | **Missing/gated.** Existing partner applications are not a Creator-tier design; NXT-015 stays separately authorized. |
| A4 FX editor | 2.5.2 | **Present:** Payments `Валюта курси` at both widths. |
| A5 manual ledger | 2.6.3 | **Present:** ledger/add/correction/reversal and provider-read-only pairs. Reversal is not provider deletion. |
| A6 profile header | 2.7.3–2.7.4 | **Present:** account-profile/context pairs; the profile message action maps to D4, not a new inbox. |
| B1 passkey login | 3.4.1 | **Present:** security re-entry/browser-key references at both widths with Telegram-status copy on the fallback boards. Not a live login check. |
| B2 security/passkeys | 3.4.2 | **Present:** one-key/two-key safety states at both widths. |
| B3 recovery | 3.4.3 | **Present:** no keys, approved and invalid-link boards at both widths. No recovery was run. |
| C1 finance review | 4.2, 4.5 | **Present:** receipt review/detail and unavailable states. Existing passkey rules, delivery status and finance authority stay separate. |
| C2 QR/payout proof | 4.5 | **Partial.** QR selection, preview, upload and failure states are present for Alipay/WeChat. One editor with states, not separate mandatory steps. **Missing** dedicated payout-proof progress/error/replace states; payout completion boards are context only. |
| D1 message jobs list | 5.6.1 | **Present:** Marketing `Хабарлар · рўйхат` pair. |
| D2 scoped outbound editor | 5.6.2 | **Present:** one-editor Marketing pair and audience/destination context pair. Does not prove any transport supports delivery. |
| D3 targeted editor failure states | 5.6.3 | **Missing** the dedicated full editor-state set (zero eligible, above cap, missing language, stale preview, offline and unknown submit). A generic settings failure or mixed delivery is not that state. |
| D4 direct from profile | 5.6.4 | **Present:** profile-message entry/editor and unreachable contact state; archive confirmation frames are reference only. |
| D5 per-destination job detail | 5.6.4 | **Present:** mixed and queued outcome pairs; do not infer real stop/resume. |
| D6 recent deliveries | 5.6.4 | **Present:** `Хабарлар тарихи` pair; expiry and retention stay as planned. |
| E1 creative scope | 6.4 | **Present:** new Course creative and selected-platform-off reference. |
| E2 default/override/effective | 6.4 | **Partial.** Help/contact and scope examples exist. **Missing** a dedicated default/override/effective settings comparison board. |
| E3 discount surfaces | 6.4 | **Present:** discount settings pair includes destination/platform references and Play policy cue; policy checks remain required. |
| F1 directory platform filtering | 7.1, 7.3 | **Present:** desktop filters and mobile sheets, platform/Pro selection, empty and selected states. |
| F2 statistics platform union | 7.2, 7.3 | **Present:** overview, platform breakdown and horizontal tab variation; platform boards have unknown and overlap cues. No live metrics or aggregate math verified here. |
| G1 command search | 8.1 | **Present:** Home search overlays and dedicated action-search boards at both widths. |
| G2 draft/error/conflict | 8.2 | **Present:** saved-draft/uncertain states and stale Help/contact edit pair; implementation must retain back and conflict rules. |
| H1 business economics | 9.4 | **Missing/gated** full native ROI/CAC/LTV/break-even/actual-versus-unknown screen. The native baseline Finance page and separate demo do not authorize §9. |
| I1 checkout-abandon aggregates | 10.2 | **Missing/gated.** Generic report/export boards are not checkout-abandon follow-up. |
| J1 Shop context switch | 11.1 | **Missing/gated.** Do not borrow a screen from the Shop file or add a placeholder. |
| J2 Shop recommendations | 11.2 | **Missing/gated.** No verified policy board here; separate bridge approval still required. |

Where a required dedicated frame is missing, do not draw or implement a
new screen merely from this index. Follow the canonical written constraints
and record/resolve the discrepancy before that UI slice. This inventory
does not waive any earlier approval, staging, mandatory CI or deployment gate.

#### Бош саҳифа (14)

| Native frame name | Size (px) | ID suffix | Task or reference |
|---|---|---|---|
| Бошқарув маркази · 1280 · 30 кун | 1280×800 | `723a76028` | P0 shell · 2.10.4, 2.11.3 |
| Бошқарув маркази · 1280 · Android | 1280×800 | `7289c0490` | P0 shell · 2.10.4, 2.11.3 |
| Бошқарув маркази · 1280 · Бошқа амаллар | 1280×800 | `709b2247a` | P0 shell · 2.10.4, 2.11.3 |
| Бошқарув маркази · 1280 · Давр танлаш | 1280×800 | `72cb120ff` | P0 shell · 2.10.4, 2.11.3 |
| Бошқарув маркази · 1280 · Платформа танлаш | 1280×800 | `72d5b6ba8` | P0 shell · 2.10.4, 2.11.3 |
| Бошқарув маркази · 1280 · Филтрлар | 1280×800 | `648c12871` | P0 shell · 2.10.4, 2.11.3 |
| Бошқарув маркази · 390 · 30 кун | 390×844 | `6e13f9053` | P0 shell · 2.10.4, 2.11.3 |
| Бошқарув маркази · 390 · Android | 390×844 | `6edc328b9` | P0 shell · 2.10.4, 2.11.3 |
| Бошқарув маркази · 390 · Бошқа амаллар | 390×844 | `6ce137e6f` | P0 shell · 2.10.4, 2.11.3 |
| Бошқарув маркази · 390 · Давр танлаш | 390×844 | `6f9f1ddca` | P0 shell · 2.10.4, 2.11.3 |
| Бошқарув маркази · 390 · Платформа танлаш | 390×844 | `6ff00b4b3` | P0 shell · 2.10.4, 2.11.3 |
| Бошқарув маркази · 390 · Филтрлар | 390×844 | `65c599e01` | P0 shell · 2.10.4, 2.11.3 |
| Бўлимни топиш · 1280 | 438×432 | `a9f4d86a9` | G1 · 8.1 |
| Бўлимни топиш · 390 | 358×432 | `a8ba5d440` | G1 · 8.1 |

#### Таҳлиллар (17)

| Native frame name | Size (px) | ID suffix | Task or reference |
|---|---|---|---|
| Воронка · 1280 | 1280×770 | `4968a5de9` | F2 · 7.2–7.3, statistics reference |
| Воронка · 390 | 390×844 | `4988704c4` | F2 · 7.2–7.3, statistics reference |
| Кенгайтирилган таҳлил · 1280 | 1280×770 | `4cc3f6196` | F2 · 7.2–7.3, statistics reference |
| Кенгайтирилган таҳлил · 390 | 390×844 | `4d0e97806` | F2 · 7.2–7.3, statistics reference |
| Курс ва фаоллик · 1280 | 1280×770 | `49300bf47` | F2 · 7.2–7.3, statistics reference |
| Курс ва фаоллик · 390 | 390×844 | `494fc6a45` | F2 · 7.2–7.3, statistics reference |
| Манбалар · 1280 | 1280×770 | `4ba462bcf` | F2 · 7.2–7.3, statistics reference |
| Манбалар · 390 | 390×844 | `4bda65941` | F2 · 7.2–7.3, statistics reference |
| Молия · 1280 | 1280×770 | `4b4e17947` | F2 base · 7.2; not gated H1 |
| Молия · 390 | 390×844 | `4b784d7f3` | F2 base · 7.2; not gated H1 |
| Таҳлиллар · Ёнлама тасма · 390 | 390×844 | `3124c89b4` | F2 · 7.2–7.3, statistics reference |
| Таҳлиллар · Платформалар · 1280 | 1280×770 | `c4da78526` | F2 · 7.2–7.3, statistics reference |
| Таҳлиллар · Платформалар · 390 | 390×844 | `c6ffca5ef` | F2 · 7.2–7.3, statistics reference |
| Таҳлиллар · Умумий · 1280 | 1280×770 | `bbb5f0795` | F2 · 7.2–7.3, statistics reference |
| Таҳлиллар · Умумий · 390 | 390×844 | `bf6342ee7` | F2 · 7.2–7.3, statistics reference |
| Ҳисобот ва экспорт · 1280 | 1280×770 | `4c1cb115f` | F2 base · 7.2; not gated I1 |
| Ҳисобот ва экспорт · 390 | 390×844 | `4c66a41eb` | F2 base · 7.2; not gated I1 |

#### Маркетинг (48)

| Native frame name | Size (px) | ID suffix | Task or reference |
|---|---|---|---|
| A1 · Дарс якуни · 1280 | 1280×888 | `7971cb445` | A1 · 2.2.2 |
| A1 · Дарс якуни · 390 | 390×844 | `76720b089` | A1 · 2.2.2 |
| A1 · Реклама жойлари · 1280 | 1280×888 | `78eed5ebf` | A1 · 2.2.2 |
| A1 · Реклама жойлари · 390 | 390×844 | `750181105` | A1 · 2.2.2 |
| A1 · Экран маркази · 1280 | 1280×888 | `799f80b18` | A1 · 2.2.2 |
| A1 · Экран маркази · 390 | 390×844 | `777a7217b` | A1 · 2.2.2 |
| Desktop тарғиботи · 1280 | 1280×888 | `66afb9b14` | Existing C12 only · 2.9.1 reference |
| Desktop тарғиботи · 390 | 390×844 | `66c9fc2c9` | Existing C12 only · 2.9.1 reference |
| P0 · Сақланди · Дарс якуни · 1280 | 1280×888 | `7bb8d01d6` | P0 confirmed-save reference · 2.11.6, 2.2.2 |
| P0 · Сақланди · Дарс якуни · 390 | 390×844 | `7bcc05b70` | P0 confirmed-save reference · 2.11.6, 2.2.2 |
| P0 · Сақланди · Экран маркази · 1280 | 1280×888 | `7bc2f5d05` | P0 confirmed-save reference · 2.11.6, 2.2.2 |
| P0 · Сақланди · Экран маркази · 390 | 390×844 | `7bd282233` | P0 confirmed-save reference · 2.11.6, 2.2.2 |
| Архив · P0 · Калит · Дарс якуни · 1280 | 1280×888 | `7bb6cbcc4` | Archive/reference only; not a task acceptance |
| Архив · P0 · Калит · Дарс якуни · 390 | 390×844 | `7bcb490cf` | Archive/reference only; not a task acceptance |
| Архив · P0 · Калит · Экран маркази · 1280 | 1280×888 | `7bc09a1cd` | Archive/reference only; not a task acceptance |
| Архив · P0 · Калит · Экран маркази · 390 | 390×844 | `7bd1fb1d1` | Archive/reference only; not a task acceptance |
| Архив · Сақланди · Юқори хабар · Дарс якуни · 1280 | 390×80 | `4bc2092e8` | Archive/reference only; not a task acceptance |
| Архив · Сақланди · Юқори хабар · Дарс якуни · 390 | 354×80 | `4e787f011` | Archive/reference only; not a task acceptance |
| Архив · Сақланди · Юқори хабар · Экран маркази · 1280 | 390×80 | `4a08169d0` | Archive/reference only; not a task acceptance |
| Архив · Сақланди · Юқори хабар · Экран маркази · 390 | 354×80 | `4cb42fdfe` | Archive/reference only; not a task acceptance |
| Кампания · бир марта юбориш · 1280 | 1280×888 | `661af9c6f` | Existing campaign baseline · 5.4 / 6.4 reference |
| Кампания · бир марта юбориш · 390 | 390×844 | `664b1ece8` | Existing campaign baseline · 5.4 / 6.4 reference |
| Курс рекламаси · янги · 1280 | 1280×888 | `670dee749` | E1 · 6.4 |
| Курс рекламаси · янги · 390 | 390×844 | `6732bda74` | E1 · 6.4 |
| Маркетинг · бошқарув · 1280 | 1280×888 | `62176923e` | P0 entry shell · 2.11.5 |
| Маркетинг · бошқарув · 390 | 390×844 | `623bae576` | P0 entry shell · 2.11.5 |
| Реклама · қоралама яратиш · 1280 | 1280×888 | `629d83f2a` | Existing campaign baseline · 5.4 / 6.4 reference |
| Реклама · қоралама яратиш · 390 | 390×844 | `62b85348d` | Existing campaign baseline · 5.4 / 6.4 reference |
| Хабар натижаси · аралаш · 1280 | 1280×888 | `593c1e2e0` | D5 · 5.6.4 |
| Хабар натижаси · аралаш · 390 | 390×844 | `552860123` | D5 · 5.6.4 |
| Хабар натижаси · навбатда · 1280 | 1280×888 | `591db440e` | D5 · 5.6.4 |
| Хабар натижаси · навбатда · 390 | 390×844 | `539a97ee0` | D5 · 5.6.4 |
| Хабар юбориш · битта ойна · 1280 | 1280×888 | `625a7b6b2` | D2 · 5.6.2 |
| Хабар юбориш · битта ойна · 390 | 390×844 | `6277e9e20` | D2 · 5.6.2 |
| Хабарлар · рўйхат · 1280 | 1280×888 | `37d67bafc` | D1 · 5.6.1 |
| Хабарлар · рўйхат · 390 | 390×844 | `349a15141` | D1 · 5.6.1 |
| Чегирма · созламалар · 1280 | 1280×888 | `667402322` | E3 · 6.4 |
| Чегирма · созламалар · 390 | 390×844 | `668ebd5bf` | E3 · 6.4 |
| Янгиланиш фикри · яратиш · 1280 | 1280×888 | `62d92b4ea` | Existing C15 · 5.5 reference |
| Янгиланиш фикри · яратиш · 390 | 390×844 | `62f94a286` | Existing C15 · 5.5 reference |
| Ҳамкор аризаси · 1280 | 1280×888 | `676103aa0` | Existing partner baseline · 2.4.2 / 2.9.1; not gated A3b |
| Ҳамкор аризаси · 390 | 390×844 | `682874a7e` | Existing partner baseline · 2.4.2 / 2.9.1; not gated A3b |
| Ҳамкор ставкалари · 1280 | 1280×888 | `58e6fbac9` | A3 · 2.4.2 |
| Ҳамкор ставкалари · 390 | 390×844 | `518967ddb` | A3 · 2.4.2 |
| Ҳамкорга тўлов · якунлаш · 1280 | 1280×888 | `689f5b256` | C2 payout context · 4.5 partial |
| Ҳамкорга тўлов · якунлаш · 390 | 390×844 | `68c17d238` | C2 payout context · 4.5 partial |
| Ҳамкорлар · 1280 | 1280×888 | `58c228beb` | Existing partner baseline · 2.4.2 / 2.9.1; not gated A3b |
| Ҳамкорлар · 390 | 390×844 | `5052bc58a` | Existing partner baseline · 2.4.2 / 2.9.1; not gated A3b |

#### Фойдаланувчилар (48)

| Native frame name | Size (px) | ID suffix | Task or reference |
|---|---|---|---|
| Pro бериш · умумий ҳуқуқ · 1280 | 1280×800 | `c1f0e1866` | Existing C06 · 4.2 reference |
| Pro бериш · умумий ҳуқуқ · 390 | 390×844 | `c31239af0` | Existing C06 · 4.2 reference |
| Аккаунт амаллари · 1280 | 1280×800 | `ee3ce776e` | Existing C05 · 2.9.1 reference |
| Аккаунт амаллари · 390 | 390×844 | `dc97da5fb` | Existing C05 · 2.9.1 reference |
| Аккаунт профили · 1280 | 1280×800 | `bdb1416da` | A6 · 2.7.3–2.7.4 |
| Аккаунт профили · 390 | 390×844 | `d4e13d1f0` | A6 · 2.7.3–2.7.4 |
| Аккаунт тафсилотлари · 1280 | 1280×800 | `ebfacae1d` | A6 · 2.7.3–2.7.4 |
| Аккаунт тафсилотлари · 390 | 390×844 | `dc1f64ccc` | A6 · 2.7.3–2.7.4 |
| Аккаунтни ўчириш · ID талаби · 1280 | 1280×800 | `c69611b25` | Existing C05 · 2.9.1 reference |
| Аккаунтни ўчириш · ID талаби · 390 | 390×844 | `c7a7e5ed2` | Existing C05 · 2.9.1 reference |
| Алоқа канали йўқ · 1280 | 1280×800 | `e97eec6e5` | D4 · 5.6.4 |
| Алоқа канали йўқ · 390 | 390×844 | `db38875ff` | D4 · 5.6.4 |
| Архив · Хабар · Passkey · 1280 | 1280×800 | `c4b340fbc` | Archive/reference only; not a task acceptance |
| Архив · Хабар · Passkey · 390 | 390×844 | `d6422ee8c` | Archive/reference only; not a task acceptance |
| Архив · Хабарни кўриб чиқиш · 1280 | 1280×800 | `c1cfde801` | Archive/reference only; not a task acceptance |
| Архив · Хабарни кўриб чиқиш · 390 | 390×844 | `d5e7a829b` | Archive/reference only; not a task acceptance |
| Мос аккаунт йўқ · 1280 | 1280×800 | `e4b7e992f` | F1 · 7.1, 7.3 |
| Мос аккаунт йўқ · 390 | 390×844 | `dac2607d1` | F1 · 7.1, 7.3 |
| Пастки варақ · 2 платформа · 390 | 390×514 | `1bfe91e31` | F1 · 7.1, 7.3 |
| Пастки варақ · 2 платформа ва Pro · 390 | 390×514 | `133a36014` | F1 · 7.1, 7.3 |
| Пастки варақ · Платформа мезони · 390 | 390×401 | `d88a01587` | F1 · 7.1, 7.3 |
| Пастки варақ · Платформалар · 390 | 390×514 | `d48eddb57` | F1 · 7.1, 7.3 |
| Пастки варақ · Платформалар · Pro · 390 | 390×514 | `1306a2a01` | F1 · 7.1, 7.3 |
| Пастки варақ · Фаол Pro · 390 | 390×472 | `29b36fb22` | F1 · 7.1, 7.3 |
| Пастки варақ · Фаол Pro ва платформалар · 390 | 390×472 | `2b7caaf66` | F1 · 7.1, 7.3 |
| Пастки варақ · Ҳолат · танланган доира · 390 | 390×472 | `25d11f928` | F1 · 7.1, 7.3 |
| Пастки варақ · Ҳолат фильтри · 390 | 390×472 | `da0c81089` | F1 · 7.1, 7.3 |
| Платформа мезони · 1280 | 1280×800 | `dcf92dd5d` | F1 · 7.1, 7.3 |
| Профиль · Азиза · рўйхат жойида · 1280 | 1280×800 | `a6be3274b` | A6 · 2.7.3–2.7.4 |
| Профиль · Азиза · рўйхат жойида · 390 | 390×844 | `a605d71d3` | A6 · 2.7.3–2.7.4 |
| Режа · профилдан хабар · 1280 | 1280×800 | `bdae30887` | D4 · 5.6.4 |
| Режа · профилдан хабар · 390 | 390×844 | `bf53d7867` | D4 · 5.6.4 |
| Режа · ягона аккаунт профили · 1280 | 1280×800 | `b80d18c4e` | A6 · 2.7.3–2.7.4 |
| Режа · ягона аккаунт профили · 390 | 390×844 | `ba82ce5b2` | A6 · 2.7.3–2.7.4 |
| Рўйхат · 1280 | 1280×800 | `bcdb9f8d2` | F1 · 7.1, 7.3 |
| Рўйхат · 2 платформа ва Pro · 390 | 390×844 | `27459a324` | F1 · 7.1, 7.3 |
| Рўйхат · 390 | 390×844 | `d3932df74` | F1 · 7.1, 7.3 |
| Рўйхат · Pro · 390 | 390×844 | `273a0cb57` | F1 · 7.1, 7.3 |
| Танланган платформалар · 1280 | 1280×800 | `de4a3cb28` | F1 · 7.1, 7.3 |
| Танланган платформалар · 390 | 390×844 | `d91718b01` | F1 · 7.1, 7.3 |
| Фильтрлар · 1280 | 1280×800 | `bd338909a` | F1 · 7.1, 7.3 |
| Хабар ёзиш · 1280 | 1280×800 | `c00001547` | D4 · 5.6.4 |
| Хабар ёзиш · 390 | 390×844 | `d5a745eb2` | D4 · 5.6.4 |
| Хабарлар тарихи · 1280 | 1280×800 | `bece3374b` | D6 · 5.6.4 |
| Хабарлар тарихи · 390 | 390×844 | `d56a71c97` | D6 · 5.6.4 |
| Қидирув натижаси · Азиза · 1280 | 1280×800 | `a684aed85` | F1 · 7.1, 7.3 |
| Қидирув натижаси · Азиза · 390 | 390×844 | `a5c18facc` | F1 · 7.1, 7.3 |
| Қўшимча ҳолат танланган · 1280 | 1280×800 | `e00cbed79` | F1 · 7.1, 7.3 |

#### Тўловлар (172)

| Native frame name | Size (px) | ID suffix | Task or reference |
|---|---|---|---|
| Alif · Alif · 1280 | 562×317 | `c702ce2ac` | Existing C28 · 2.9.1 reference |
| Alif · Alif · 390 | 390×317 | `c6024635c` | Existing C28 · 2.9.1 reference |
| Alipay · 1 ой · Alipay / 1 · 1280 | 562×349 | `2c1769e78` | Existing price context · 2.5.2 / 2.9.1 |
| Alipay · 1 ой · Alipay / 1 · 390 | 390×349 | `293bfc377` | Existing price context · 2.5.2 / 2.9.1 |
| Alipay · 10 кун · Alipay / 0 · 1280 | 562×349 | `2baf729aa` | Existing price context · 2.5.2 / 2.9.1 |
| Alipay · 10 кун · Alipay / 0 · 390 | 390×349 | `28cefdbb5` | Existing price context · 2.5.2 / 2.9.1 |
| Alipay · 3 ой · Alipay / 2 · 1280 | 562×349 | `2c91ea840` | Existing price context · 2.5.2 / 2.9.1 |
| Alipay · 3 ой · Alipay / 2 · 390 | 390×349 | `29ae7835d` | Existing price context · 2.5.2 / 2.9.1 |
| DC City · DC City · 1280 | 562×317 | `c7247ea02` | Existing C28 · 2.9.1 reference |
| DC City · DC City · 390 | 390×317 | `c62401264` | Existing C28 · 2.9.1 reference |
| Lava.top · 1280 | 562×331 | `c742ac69b` | 4.3 · existing provider read-only surface |
| Lava.top · 390 | 390×331 | `c64c9ce4e` | 4.3 · existing provider read-only surface |
| QR таҳрири · Alipay · 1 ой · 20% чегирма · 1280 · Кўриб чиқиш | 1280×800 | `9ba1aaddc` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · 20% чегирма · 1280 · Танлаш | 530×374 | `9b95b5c44` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · 20% чегирма · 1280 · Хато · синов намунаси | 1280×800 | `9ba979de9` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · 20% чегирма · 1280 · Юкланиш | 1280×800 | `9b9a3c852` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · 20% чегирма · 390 · Кўриб чиқиш | 390×844 | `7cac3a2d7` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · 20% чегирма · 390 · Танлаш | 390×374 | `798782dd4` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · 20% чегирма · 390 · Хато · синов намунаси | 390×844 | `7e68db95d` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · 20% чегирма · 390 · Юкланиш | 390×844 | `7aea8b7f5` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · Обуна QR · 1280 · Кўриб чиқиш | 1280×800 | `88a1b49c9` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · Обуна QR · 1280 · Танлаш | 530×374 | `875e6cfeb` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · Обуна QR · 1280 · Хато · синов намунаси | 1280×800 | `8a5ba603f` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · Обуна QR · 1280 · Юкланиш | 1280×800 | `87a1d49a6` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · Обуна QR · 390 · Кўриб чиқиш | 390×844 | `6fc7ac5a4` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · Обуна QR · 390 · Танлаш | 390×374 | `6f7ad341c` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · Обуна QR · 390 · Хато · синов намунаси | 390×844 | `705429bf0` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 1 ой · Обуна QR · 390 · Юкланиш | 390×844 | `6f9e5a5c9` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · 20% чегирма · 1280 · Кўриб чиқиш | 1280×800 | `9b85cdb92` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · 20% чегирма · 1280 · Танлаш | 530×374 | `9b774088c` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · 20% чегирма · 1280 · Хато · синов намунаси | 1280×800 | `9b8c87589` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · 20% чегирма · 1280 · Юкланиш | 1280×800 | `9b7de6155` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · 20% чегирма · 390 · Кўриб чиқиш | 390×844 | `75c3dce6a` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · 20% чегирма · 390 · Танлаш | 390×374 | `7369bfb5c` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · 20% чегирма · 390 · Хато · синов намунаси | 390×844 | `77d218d22` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · 20% чегирма · 390 · Юкланиш | 390×844 | `744ea7d05` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · Обуна QR · 1280 · Кўриб чиқиш | 1280×800 | `9b60fa7b8` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · Обуна QR · 1280 · Танлаш | 530×374 | `9b4c6bb64` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · Обуна QR · 1280 · Хато · синов намунаси | 1280×800 | `9b6ace493` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · Обуна QR · 1280 · Юкланиш | 1280×800 | `9b5768b6b` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · Обуна QR · 390 · Кўриб чиқиш | 390×844 | `7248c0f30` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · Обуна QR · 390 · Танлаш | 390×374 | `7206fdc71` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · Обуна QR · 390 · Хато · синов намунаси | 390×844 | `727f47412` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 10 кун · Обуна QR · 390 · Юкланиш | 390×844 | `7229a3be5` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · 20% чегирма · 1280 · Кўриб чиқиш | 1280×800 | `9be03b04d` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · 20% чегирма · 1280 · Танлаш | 530×374 | `9bd627e97` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · 20% чегирма · 1280 · Хато · синов намунаси | 1280×800 | `9be5e1801` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · 20% чегирма · 1280 · Юкланиш | 1280×800 | `9bdacb399` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · 20% чегирма · 390 · Кўриб чиқиш | 390×844 | `82cfad697` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · 20% чегирма · 390 · Танлаш | 390×374 | `82575aa6b` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · 20% чегирма · 390 · Хато · синов намунаси | 390×844 | `831038f97` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · 20% чегирма · 390 · Юкланиш | 390×844 | `828f439d6` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · Обуна QR · 1280 · Кўриб чиқиш | 1280×800 | `9bc67f9f3` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · Обуна QR · 1280 · Танлаш | 530×374 | `9bb49bf11` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · Обуна QR · 1280 · Хато · синов намунаси | 1280×800 | `9bcd83913` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · Обуна QR · 1280 · Юкланиш | 1280×800 | `9bbdbdcc8` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · Обуна QR · 390 · Кўриб чиқиш | 390×844 | `81e6fa80d` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · Обуна QR · 390 · Танлаш | 390×374 | `7f4a65342` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · Обуна QR · 390 · Хато · синов намунаси | 390×844 | `82281a406` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · Alipay · 3 ой · Обуна QR · 390 · Юкланиш | 390×844 | `81455cce0` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · 20% чегирма · 1280 · Кўриб чиқиш | 1280×800 | `9c5c8188c` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · 20% чегирма · 1280 · Танлаш | 530×374 | `9c5083999` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · 20% чегирма · 1280 · Хато · синов намунаси | 1280×800 | `9c62b468f` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · 20% чегирма · 1280 · Юкланиш | 1280×800 | `9c5649886` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · 20% чегирма · 390 · Кўриб чиқиш | 390×844 | `9568eb41d` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · 20% чегирма · 390 · Танлаш | 390×374 | `94d1f24cf` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · 20% чегирма · 390 · Хато · синов намунаси | 390×844 | `95b7c9844` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · 20% чегирма · 390 · Юкланиш | 390×844 | `951212376` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · Обуна QR · 1280 · Кўриб чиқиш | 1280×800 | `9c4350e41` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · Обуна QR · 1280 · Танлаш | 530×374 | `9c37a0e87` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · Обуна QR · 1280 · Хато · синов намунаси | 1280×800 | `9c4932db3` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · Обуна QR · 1280 · Юкланиш | 1280×800 | `9c3d13bdf` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · Обуна QR · 390 · Кўриб чиқиш | 390×844 | `940d84c3f` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · Обуна QR · 390 · Танлаш | 390×374 | `939ead98d` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · Обуна QR · 390 · Хато · синов намунаси | 390×844 | `945b54ed2` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 1 ой · Обуна QR · 390 · Юкланиш | 390×844 | `93c54e86a` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · 20% чегирма · 1280 · Кўриб чиқиш | 1280×800 | `9c23a6786` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · 20% чегирма · 1280 · Танлаш | 530×374 | `9c122ed06` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · 20% чегирма · 1280 · Хато · синов намунаси | 1280×800 | `9c2cdde90` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · 20% чегирма · 1280 · Юкланиш | 1280×800 | `9c1a202de` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · 20% чегирма · 390 · Кўриб чиқиш | 390×844 | `92e1716e1` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · 20% чегирма · 390 · Танлаш | 390×374 | `9246f90b2` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · 20% чегирма · 390 · Хато · синов намунаси | 390×844 | `9360c9cbf` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · 20% чегирма · 390 · Юкланиш | 390×844 | `92827b541` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · Обуна QR · 1280 · Кўриб чиқиш | 1280×800 | `9bff0cc6b` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · Обуна QR · 1280 · Танлаш | 530×374 | `9bee97b14` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · Обуна QR · 1280 · Хато · синов намунаси | 1280×800 | `9c08e128a` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · Обуна QR · 1280 · Юкланиш | 1280×800 | `9bf5298aa` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · Обуна QR · 390 · Кўриб чиқиш | 390×844 | `915b20bfc` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · Обуна QR · 390 · Танлаш | 390×374 | `9093de115` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · Обуна QR · 390 · Хато · синов намунаси | 390×844 | `91e0d84c7` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 10 кун · Обуна QR · 390 · Юкланиш | 390×844 | `90ef74b1c` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · 20% чегирма · 1280 · Кўриб чиқиш | 1280×800 | `9c8ecd1cf` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · 20% чегирма · 1280 · Танлаш | 530×374 | `9c82a1e29` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · 20% чегирма · 1280 · Хато · синов намунаси | 1280×800 | `9c9533b0d` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · 20% чегирма · 1280 · Юкланиш | 1280×800 | `9c888926b` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · 20% чегирма · 390 · Кўриб чиқиш | 390×844 | `97c45338f` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · 20% чегирма · 390 · Танлаш | 390×374 | `9745f5706` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · 20% чегирма · 390 · Хато · синов намунаси | 390×844 | `97d083271` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · 20% чегирма · 390 · Юкланиш | 390×844 | `9788ad151` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · Обуна QR · 1280 · Кўриб чиқиш | 1280×800 | `9c755a6e1` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · Обуна QR · 1280 · Танлаш | 530×374 | `9c6a1f902` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · Обуна QR · 1280 · Хато · синов намунаси | 1280×800 | `9c7b67542` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · Обуна QR · 1280 · Юкланиш | 1280×800 | `9c6f89511` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · Обуна QR · 390 · Кўриб чиқиш | 390×844 | `96a4c474d` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · Обуна QR · 390 · Танлаш | 390×374 | `960ee2293` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · Обуна QR · 390 · Хато · синов намунаси | 390×844 | `96ffa9d5b` | C2 QR variants · 4.5; one editor, not extra steps |
| QR таҳрири · WeChat · 3 ой · Обуна QR · 390 · Юкланиш | 390×844 | `964e59d59` | C2 QR variants · 4.5; one editor, not extra steps |
| QR юкланмади · Alipay / 1 / disc · 1280 | 562×294 | `e8b995770` | C2 QR variants · 4.5; one editor, not extra steps |
| QR юкланмади · Alipay / 1 / disc · 390 | 390×294 | `d8c641f63` | C2 QR variants · 4.5; one editor, not extra steps |
| QR юкланмади · Alipay / 1 / std · 1280 | 562×294 | `e8156346d` | C2 QR variants · 4.5; one editor, not extra steps |
| QR юкланмади · Alipay / 1 / std · 390 | 390×294 | `cfc09752f` | C2 QR variants · 4.5; one editor, not extra steps |
| Visa · 10 кун · Visa / 0 · 1280 | 562×349 | `2b02cc7e2` | Existing price context · 2.5.2 / 2.9.1 |
| Visa · 10 кун · Visa / 0 · 390 | 390×349 | `27fce8daf` | Existing price context · 2.5.2 / 2.9.1 |
| Visa · 3 ой · Visa / 2 · 1280 | 562×349 | `2b417bbe1` | Existing price context · 2.5.2 / 2.9.1 |
| Visa · 3 ой · Visa / 2 · 390 | 390×349 | `288b7373c` | Existing price context · 2.5.2 / 2.9.1 |
| WeChat · 1 ой · WeChat / 1 · 1280 | 562×349 | `2d74672b1` | Existing price context · 2.5.2 / 2.9.1 |
| WeChat · 1 ой · WeChat / 1 · 390 | 390×349 | `2a87f8a93` | Existing price context · 2.5.2 / 2.9.1 |
| WeChat · 10 кун · WeChat / 0 · 1280 | 562×349 | `2cf805229` | Existing price context · 2.5.2 / 2.9.1 |
| WeChat · 10 кун · WeChat / 0 · 390 | 390×349 | `2a0f14881` | Existing price context · 2.5.2 / 2.9.1 |
| WeChat · 3 ой · WeChat / 2 · 1280 | 562×349 | `2e43e24ae` | Existing price context · 2.5.2 / 2.9.1 |
| WeChat · 3 ой · WeChat / 2 · 390 | 390×349 | `2ac14c49d` | Existing price context · 2.5.2 / 2.9.1 |
| Ёзувни бекор қилиш · 1280 | 562×337 | `1cbd345cf` | A5 · 2.6.3; reversal reference, not provider edits |
| Ёзувни бекор қилиш · 390 | 390×337 | `16221dcef` | A5 · 2.6.3; reversal reference, not provider edits |
| Ёзувни бекор қилиш · Харажат · 1280 | 562×337 | `c3f10ebd3` | A5 · 2.6.3; reversal reference, not provider edits |
| Ёзувни бекор қилиш · Харажат · 390 | 390×337 | `c004a4421` | A5 · 2.6.3; reversal reference, not provider edits |
| Валюта курси · 1280 | 562×421 | `eaa7a69a7` | A4 · 2.5.2 |
| Валюта курси · 390 | 390×421 | `e558650eb` | A4 · 2.5.2 |
| Кутилмоқда · 1280 | 1280×800 | `461aa4acb` | C1 · 4.2 / 4.5 |
| Кутилмоқда · 390 | 390×844 | `430411d3c` | C1 · 4.2 / 4.5 |
| Нарх таҳрири · 1280 | 562×349 | `0be634e09` | Existing price context · 2.5.2 / 2.9.1 |
| Нарх таҳрири · 390 | 390×349 | `05f78063e` | Existing price context · 2.5.2 / 2.9.1 |
| Обуна нархлари · 1280 | 1280×800 | `dc7c57da5` | Existing price context · 2.5.2 / 2.9.1 |
| Обуна нархлари · 390 | 390×844 | `dc4b805df` | Existing price context · 2.5.2 / 2.9.1 |
| Провайдер ёзуви · 1280 | 562×255 | `1f27c00c5` | A5 · 2.6.3; reversal reference, not provider edits |
| Провайдер ёзуви · 390 | 390×255 | `16a55af53` | A5 · 2.6.3; reversal reference, not provider edits |
| Рад этилган · 1280 | 1280×800 | `da7535011` | C1 · 4.2 / 4.5 |
| Рад этилган · 390 | 390×844 | `d6baf4e5b` | C1 · 4.2 / 4.5 |
| Реквизитлар · 1280 | 1280×800 | `df26fd578` | Existing C28 · 2.9.1 reference |
| Реквизитлар · 390 | 390×844 | `dec7043f1` | Existing C28 · 2.9.1 reference |
| Тасдиқланган · 1280 | 1280×800 | `d880da3b5` | C1 · 4.2 / 4.5 |
| Тасдиқланган · 390 | 390×844 | `d5a83e89c` | C1 · 4.2 / 4.5 |
| Тузатиш ёзуви · 1280 | 562×386 | `1aa1a1489` | A5 · 2.6.3; reversal reference, not provider edits |
| Тузатиш ёзуви · 390 | 390×386 | `15fbbfb65` | A5 · 2.6.3; reversal reference, not provider edits |
| Тузатиш ёзуви · Харажат · 1280 | 562×386 | `c3ef4d319` | A5 · 2.6.3; reversal reference, not provider edits |
| Тузатиш ёзуви · Харажат · 390 | 390×386 | `c00199ba9` | A5 · 2.6.3; reversal reference, not provider edits |
| Тўлов QR коди · Alipay / 1 / disc · 1280 | 562×382 | `cbe26e612` | C2 QR variants · 4.5; one editor, not extra steps |
| Тўлов QR коди · Alipay / 1 / disc · 390 | 390×382 | `c6c6eb721` | C2 QR variants · 4.5; one editor, not extra steps |
| Тўлов QR коди · Alipay / 1 / std · 1280 | 562×382 | `cb2782527` | C2 QR variants · 4.5; one editor, not extra steps |
| Тўлов QR коди · Alipay / 1 / std · 390 | 390×382 | `c698685e4` | C2 QR variants · 4.5; one editor, not extra steps |
| Тўлов тафсилотлари · 1280 | 562×342 | `e82c7f679` | C1 · 4.2 / 4.5 |
| Тўлов тафсилотлари · 1280 | 562×340 | `ea586d9a6` | C1 · 4.2 / 4.5 |
| Тўлов тафсилотлари · 390 | 390×342 | `e4c18e1f2` | C1 · 4.2 / 4.5 |
| Тўлов тафсилотлари · 390 | 390×340 | `e503b4220` | C1 · 4.2 / 4.5 |
| Чек мавжуд эмас · 1280 | 562×448 | `7b4e03cfb` | C1 · 4.2 / 4.5 |
| Чек мавжуд эмас · 390 | 390×448 | `7ad2fcf5d` | C1 · 4.2 / 4.5 |
| Чекни текшириш · 1280 | 562×572 | `5f686cf51` | C1 · 4.2 / 4.5 |
| Чекни текшириш · 390 | 390×572 | `5f34fe16e` | C1 · 4.2 / 4.5 |
| Янги QR · кўриб чиқиш · Alipay / 1 / disc · 1280 | 562×373 | `e8eab28a5` | C2 QR variants · 4.5; one editor, not extra steps |
| Янги QR · кўриб чиқиш · Alipay / 1 / disc · 390 | 390×373 | `d9c0ce8e8` | C2 QR variants · 4.5; one editor, not extra steps |
| Янги QR · кўриб чиқиш · Alipay / 1 / std · 1280 | 562×373 | `e846defba` | C2 QR variants · 4.5; one editor, not extra steps |
| Янги QR · кўриб чиқиш · Alipay / 1 / std · 390 | 390×373 | `d2d742767` | C2 QR variants · 4.5; one editor, not extra steps |
| Янги QR юкланмоқда · Alipay / 1 / disc · 1280 | 562×294 | `e8931b346` | C2 QR variants · 4.5; one editor, not extra steps |
| Янги QR юкланмоқда · Alipay / 1 / disc · 390 | 390×294 | `d698bfb0b` | C2 QR variants · 4.5; one editor, not extra steps |
| Янги QR юкланмоқда · Alipay / 1 / std · 1280 | 562×294 | `e6fc19f18` | C2 QR variants · 4.5; one editor, not extra steps |
| Янги QR юкланмоқда · Alipay / 1 / std · 390 | 390×294 | `cdd1d60a5` | C2 QR variants · 4.5; one editor, not extra steps |
| Янги ёзув · 1280 | 562×386 | `1889319d1` | A5 · 2.6.3; reversal reference, not provider edits |
| Янги ёзув · 390 | 390×386 | `15bf38ea6` | A5 · 2.6.3; reversal reference, not provider edits |
| Янги ёзув · Харажат · 1280 | 562×386 | `c3ec18a3c` | A5 · 2.6.3; reversal reference, not provider edits |
| Янги ёзув · Харажат · 390 | 390×386 | `bfce1a576` | A5 · 2.6.3; reversal reference, not provider edits |
| Ҳисоб дафтари · 1280 | 1280×800 | `e238a3d69` | A5 · 2.6.3; reversal reference, not provider edits |
| Ҳисоб дафтари · 390 | 390×844 | `e21261bff` | A5 · 2.6.3; reversal reference, not provider edits |

#### Курс (18)

| Native frame name | Size (px) | ID suffix | Task or reference |
|---|---|---|---|
| HSK 2.0 / 3.0 · 1280 | 1280×800 | `f6b251585` | Existing Course scope · 2.9.1 reference |
| HSK 2.0 / 3.0 · 390 | 390×844 | `f68ed0c7b` | Existing Course scope · 2.9.1 reference |
| HSK 3.0 · Созламалар · 1280 | 562×408 | `fd493f61f` | Existing Course scope · 2.9.1 reference |
| HSK 3.0 · Созламалар · 390 | 390×408 | `fd4679c29` | Existing Course scope · 2.9.1 reference |
| Pro синови · 1280 | 1280×800 | `f9cc24093` | A2 · 2.3.2 |
| Pro синови · 390 | 390×844 | `f99b89fa2` | A2 · 2.3.2 |
| Кириш ва лимитлар · 1280 | 1280×800 | `f9aa4a570` | Existing Course scope · 2.9.1 reference |
| Кириш ва лимитлар · 390 | 390×844 | `f976270b0` | Existing Course scope · 2.9.1 reference |
| Курсга кириш режими · 1280 | 562×326 | `005b1bd71` | Existing Course scope · 2.9.1 reference |
| Курсга кириш режими · 390 | 390×326 | `00362d8d9` | Existing Course scope · 2.9.1 reference |
| Синов хавфлари · 1280 | 562×324 | `0067570dc` | A2 · 2.3.2 |
| Синов хавфлари · 390 | 390×324 | `00424db69` | A2 · 2.3.2 |
| Синовни текшириш · 1280 | 562×382 | `01ef13447` | A2 · 2.3.2 |
| Синовни текшириш · 390 | 390×382 | `01ca22dfd` | A2 · 2.3.2 |
| Сотув A / B · 1280 | 1280×800 | `fd473b47a` | Existing Course scope · 2.9.1 reference |
| Сотув A / B · 390 | 390×844 | `fd43a957c` | Existing Course scope · 2.9.1 reference |
| Сотув A / B · Созламалар · 1280 | 562×344 | `02052e7c9` | Existing Course scope · 2.9.1 reference |
| Сотув A / B · Созламалар · 390 | 390×344 | `01df819e4` | Existing Course scope · 2.9.1 reference |

#### Созламалар (30)

| Native frame name | Size (px) | ID suffix | Task or reference |
|---|---|---|---|
| AI модели · 1280 | 1280×800 | `5d2d72788` | Existing settings · 2.10.4 / 2.11.6 reference |
| AI модели · 390 | 390×844 | `5d3e6933b` | Existing settings · 2.10.4 / 2.11.6 reference |
| Ёрдам ва алоқа · алоқа йўқ · 1280 | 1280×800 | `2d6b0eb2a` | E2 pattern · 6.4 partial; 8.2 conflict reference |
| Ёрдам ва алоқа · алоқа йўқ · 390 | 390×844 | `2d59b2db3` | E2 pattern · 6.4 partial; 8.2 conflict reference |
| Ёрдам ва алоқа · янги қиймат бор · 1280 | 1280×800 | `2d6c15e74` | E2 pattern · 6.4 partial; 8.2 conflict reference |
| Ёрдам ва алоқа · янги қиймат бор · 390 | 390×844 | `2d5aca883` | E2 pattern · 6.4 partial; 8.2 conflict reference |
| Ёрдам ва алоқа · ўзгарган · 1280 | 1280×800 | `59057ab00` | E2 pattern · 6.4 partial; 8.2 conflict reference |
| Ёрдам ва алоқа · ўзгарган · 390 | 390×844 | `590ac92bb` | E2 pattern · 6.4 partial; 8.2 conflict reference |
| Ёрдам ва алоқа · ўзгаришсиз · 1280 | 1280×800 | `58f5ec771` | E2 pattern · 6.4 partial; 8.2 conflict reference |
| Ёрдам ва алоқа · ўзгаришсиз · 390 | 390×844 | `58fc2f760` | E2 pattern · 6.4 partial; 8.2 conflict reference |
| Ёрдам видеолари · 1280 | 1280×800 | `5d4a52173` | Existing settings · 2.10.4 / 2.11.6 reference |
| Ёрдам видеолари · 390 | 390×844 | `5d56fcba3` | Existing settings · 2.10.4 / 2.11.6 reference |
| Канал қўшиш · 1280 | 1280×800 | `591c010d4` | Existing settings · 2.10.4 / 2.11.6 reference |
| Канал қўшиш · 390 | 390×844 | `5922dc05d` | Existing settings · 2.10.4 / 2.11.6 reference |
| Мажбурий каналлар · 1280 | 1280×800 | `59130dfb8` | Existing settings · 2.10.4 / 2.11.6 reference |
| Мажбурий каналлар · 390 | 390×844 | `59168113f` | Existing settings · 2.10.4 / 2.11.6 reference |
| Натижа номаълум · 1280 | 1280×800 | `5d747e817` | G2 · 8.2 |
| Натижа номаълум · 390 | 390×844 | `5d7ac4d5a` | G2 · 8.2 |
| Сақланди · 2.5 сония · 1280 | 1280×800 | `5d667b914` | P0 confirmed-save pattern · 2.11.6 |
| Сақланди · 2.5 сония · 390 | 390×844 | `5d6aedbe0` | P0 confirmed-save pattern · 2.11.6 |
| Созламалар · 1280 | 1280×800 | `50d92792b` | Existing settings · 2.10.4 / 2.11.6 reference |
| Созламалар · 390 | 390×844 | `50ffee6e8` | Existing settings · 2.10.4 / 2.11.6 reference |
| Созламалар · қоралама сақланган · 1280 | 1280×800 | `2d686c460` | G2 · 8.2 |
| Созламалар · қоралама сақланган · 390 | 390×844 | `2d538b493` | G2 · 8.2 |
| Текширилди · натижа номаълум · 1280 | 1280×800 | `3a17033e3` | G2 · 8.2 |
| Текширилди · натижа номаълум · 390 | 390×844 | `39ffe3959` | G2 · 8.2 |
| Эслатма шаблонлари · 1280 | 1280×800 | `592c4c51b` | Existing notices · 5.5 reference, policy preserved |
| Эслатма шаблонлари · 390 | 390×844 | `5937e526b` | Existing notices · 5.5 reference, policy preserved |
| Эслатмани таҳрирлаш · 1280 | 1280×800 | `59497af83` | Existing notices · 5.5 reference, policy preserved |
| Эслатмани таҳрирлаш · 390 | 390×844 | `59535dc01` | Existing notices · 5.5 reference, policy preserved |

#### Кирувчи хабарлар (14)

| Native frame name | Size (px) | ID suffix | Task or reference |
|---|---|---|---|
| Bot фикри · икки жавоб · 1280 | 1280×800 | `61feeede5` | Existing Inbox · 2.11.6 reference; no new reply/diagnostic scope |
| Bot фикри · икки жавоб · 390 | 390×844 | `6207a0950` | Existing Inbox · 2.11.6 reference; no new reply/diagnostic scope |
| Ўқилмаган хабарлар · 1280 | 1280×800 | `5d88bf61d` | Existing Inbox · 2.11.6 reference; no new reply/diagnostic scope |
| Ўқилмаган хабарлар · 390 | 390×844 | `5da010ca4` | Existing Inbox · 2.11.6 reference; no new reply/diagnostic scope |
| Расм · юкланмади · 1280 | 1280×800 | `7a81c8d61` | Existing Inbox · 2.11.6 reference; no new reply/diagnostic scope |
| Расм · юкланмади · 390 | 390×844 | `7adc3793e` | Existing Inbox · 2.11.6 reference; no new reply/diagnostic scope |
| Техник диагностика · 1280 | 1280×800 | `79a75fb15` | Existing Inbox · 2.11.6 reference; no new reply/diagnostic scope |
| Техник диагностика · 390 | 390×844 | `7a02f02e7` | Existing Inbox · 2.11.6 reference; no new reply/diagnostic scope |
| Хабар тафсилотлари · 1280 | 1280×800 | `5db6c482d` | Existing Inbox · 2.11.6 reference; no new reply/diagnostic scope |
| Хабар тафсилотлари · 390 | 390×844 | `5dbb0506a` | Existing Inbox · 2.11.6 reference; no new reply/diagnostic scope |
| Хабар фильтрлари · 1280 | 1280×800 | `61e6443ea` | Existing Inbox · 2.11.6 reference; no new reply/diagnostic scope |
| Хабар фильтрлари · 390 | 390×844 | `61f2a7ec0` | Existing Inbox · 2.11.6 reference; no new reply/diagnostic scope |
| Хатолик · тузатилган · 1280 | 1280×800 | `78a38a177` | Existing Inbox · 2.11.6 reference; no new reply/diagnostic scope |
| Хатолик · тузатилган · 390 | 390×844 | `7907bca71` | Existing Inbox · 2.11.6 reference; no new reply/diagnostic scope |

#### Кириш ва хавфсизлик (16)

| Native frame name | Size (px) | ID suffix | Task or reference |
|---|---|---|---|
| Киришни тиклаш · калитлар йўқ · 1280 | 1280×800 | `72910c130` | B3 · 3.4.3 |
| Киришни тиклаш · калитлар йўқ · 390 | 390×844 | `72ac3ecc6` | B3 · 3.4.3 |
| Рухсат йўқ · 1280 | 1280×800 | `72c8a8fe0` | B1 · 3.4.1 |
| Рухсат йўқ · 390 | 390×844 | `72dc0f068` | B1 · 3.4.1 |
| Тиклаш · тасдиқ берилган · 1280 | 1280×800 | `2af3bb265` | B3 · 3.4.3 |
| Тиклаш · тасдиқ берилган · 390 | 390×844 | `2ae35ba61` | B3 · 3.4.3 |
| Тиклаш · ҳавола яроқсиз · 1280 | 1280×800 | `2af37501c` | B3 · 3.4.3 |
| Тиклаш · ҳавола яроқсиз · 390 | 390×844 | `2ae2b2f21` | B3 · 3.4.3 |
| Хавфсизлик · бир калит · 1280 | 1280×800 | `71ffe09c7` | B2 · 3.4.2 |
| Хавфсизлик · бир калит · 390 | 390×844 | `721d0014d` | B2 · 3.4.2 |
| Хавфсизлик · икки калит · 1280 | 1280×800 | `7242b1b83` | B2 · 3.4.2 |
| Хавфсизлик · икки калит · 390 | 390×844 | `725d25e7c` | B2 · 3.4.2 |
| Қайта кириш · автоматик · 1280 | 1280×800 | `717412df9` | B1 · 3.4.1 |
| Қайта кириш · автоматик · 390 | 390×844 | `719954f28` | B1 · 3.4.1 |
| Қайта кириш · браузер тугмаси · 1280 | 1280×800 | `71bebd8f4` | B1 · 3.4.1 |
| Қайта кириш · браузер тугмаси · 390 | 390×844 | `71d7ebb37` | B1 · 3.4.1 |

#### Режа · Платформалар (10)

| Native frame name | Size (px) | ID suffix | Task or reference |
|---|---|---|---|
| Амаллар қидируви · 1280 | 1280×800 | `ae7503e93` | G1 · 8.1 |
| Амаллар қидируви · 390 | 390×844 | `af68aadea` | G1 · 8.1 |
| Кўриш · бир нечта платформа · 1280 | 1280×800 | `ab2d8617c` | F2 · 7.2–7.3 |
| Кўриш · бир нечта платформа · 390 | 390×844 | `ab4dae444` | F2 · 7.2–7.3 |
| Реклама · танланган платформада ўчирилган · 1280 | 1280×800 | `ab6cf34a4` | E1 · 6.4 |
| Реклама · танланган платформада ўчирилган · 390 | 390×844 | `ab95f8e7e` | E1 · 6.4 |
| Фильтрлар · қўшимча шартлар · 1280 | 1280×800 | `ac7fcaa3e` | F1 · 7.1, 7.3 |
| Фильтрлар · қўшимча шартлар · 390 | 390×844 | `acb92250e` | F1 · 7.1, 7.3 |
| Хабар · аудитория ва манзил · 1280 | 1280×800 | `accd00a74` | D2 · 5.6.2 |
| Хабар · аудитория ва манзил · 390 | 390×844 | `ad39ff1e7` | D2 · 5.6.2 |
