# Proposal

## Why

The existing standalone Admin PWA already has protected V10 workflows but still depends on Telegram admin identities and media for several operations, and cannot reliably express a platform-specific operator intent. The cross-client auth, delivery, finance, settings and old-writer changes need a single reviewed OpenSpec delta rather than isolated UI changes; the goal is reduced owner workload without a second admin, new infrastructure, or weakening existing domain contracts.

## What Changes

- Establish canonical, explicitly granted independent admin authority, preserving existing WebAuthn, sessions, exact operation proof and read-only MCP. Owner provisioning/recovery and role activation require reviewed policy and denial/revocation evidence.
- Extend existing domain settings, directory queries, analytics and editors with evidence-backed one/many/all surface scope, independent delivery targets, effective policy and explicit unknown/unsupported states. Preserve canonical shared account, finance, access, reward and progress state.
- Extend existing message/campaign delivery and private asset mechanisms, including native-only contact from the profile, exact preview and per-destination outcomes, no unselected fallback or replay of ambiguous sends. Keep existing caps, TTL, consent and scheduler boundaries.
- Complete verified legacy admin parity using existing V10 navigation/editors, source-bound data, canonical UZ/RU/TJ, minimal interactions, reliable conflict/readback and failure handling. Keep existing learning, reminder, payment, ad, monitoring and release contracts.
- Enforce D26 minimality: reuse before extending; add only justified typed persistence/commands if existing mechanisms cannot meet a requirement safely. No new framework, cache, worker system, paid service, generic configuration engine, standalone chat, Desktop development or speculative native iOS scaffolding.

- Incorporate owner-approved NXT-018 compatibility (D27): one Admin PWA with HSK AI / HSK AI SHOP contexts and four lean Shop sections, shared Marketing/Ads controls, minimal batch/cost facts and evidence-backed demand. LakLak remains the order/sales-statistics authority. Shop implementation remains separately authorized and default OFF.

## Capabilities

### New Capabilities
- `admin-authority`: verified canonical admin grant, independent owner recovery, current per-action authorization and revocation without Telegram dependence.
- `admin-platform-policy`: separate read context, audience and mutation scope, typed domain policy precedence, compatibility, atomic changes and minimality.
- `admin-financial-review`: protected shared payment/entitlement/partner effects and independently authorized receipt, QR, payout proof and legacy media access without changing financial truth.

### Modified Capabilities
- `admin-campaign-delivery`: explicit audience/destinations and scope-bound messaging, profile contact, durable per-destination outcomes and pending-only recovery; existing exact buttons, schedule and discount contracts preserved.
- `admin-control-center-ui`: existing V10 extended to permitted management routes with design-system, minimal operator journeys, filter state and error recovery.
- `admin-real-analytics`: multi-select evidence-backed platform reads, canonical unions and source-bound comparable aggregates; existing metric definitions and pending analytics deltas preserved.
- `private-admin-campaign-media`: independent private campaign asset staging through existing authorized storage where verified, keeping all original ownership, hash, validation and retention guarantees.

## Impact

Affected source: `app/admin_api/pwa_*`, existing domain services/repositories/models and minimal migrations, `app/main.py`, `app/static/admin-pwa/`, relevant legacy Bot/Mini App writers, PWA/Android authoritative fetch, delivery and Inbox readers, existing analytics/cache/monitoring and canonical localization. Telegram legacy flows remain compatible; Desktop compatibility only; public acquisition only where actually recorded. No payment/provider bypass or unverified Android Play/Direct targeting.

Authorities: repository AGENTS/AI_RULES/PROJECT_MEMORY, Admin PWA `MCP_NEXT_CHAT_HANDOFF.md`, `BROWSER_UI_CONTRACT.md`, `MANAGEMENT_COMMANDS_CONTRACT.md`, `hsk-ai-ui`, active OpenSpec deltas and real code/tests. Detailed owner-reviewed input: [V9.4 decisions D01–D27, acceptance S01–S44 and W0–W5](../../../docs/admin-pwa/UNIFIED_ADMIN_CONTROL_CENTER_PLANNING.md), [pinned source dependency evidence](../../../docs/admin-pwa/UNIFIED_ADMIN_W0_SOURCE_LEDGER.md). These are evidence/reference, not competing execution trackers. Current baseline `43027339dce09ee95fa25a75882332219f82538c`. Do not infer completion from an inventory or CLI validation.

Rollback is additive, compatible and owner-approved: stop new scoped claims/writes, retain financial/audit/asset evidence and old readers; no destructive downgrade or replay. W0 semantic, policy, resource and provenance gates must be satisfied before the affected implementation. No activation, deployment or merge implied.

Current main reconciliation: fb31766c; source ledger retains its original pinned evidence. NXT-018 is authoritative for pilot scope; Shop compatibility is planning only, no new checkout, ERP, seller analytics replica or unverified integration.
