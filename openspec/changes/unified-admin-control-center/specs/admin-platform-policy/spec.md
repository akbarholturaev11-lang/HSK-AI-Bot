# Spec Delta

## Purpose

Provide safe explicit platform-aware operator controls without splitting canonical account, access, learning or monetary authority across clients.

## ADDED Requirements

### Requirement: Independent selection semantics
Read context, audience membership, delivery destination, display scope and shared mutations SHALL be distinct. Selected supported leaves form a union, with optional dimensions intersected. Parent choices expand to supported children. Empty mutation scope MUST be rejected; a read context change MUST NOT change an open mutation.

#### Scenario: S19 selection combinations
- **WHEN** any of the 32 combinations of the five supported leaf selections is evaluated with parent shortcuts or overlapping accounts
- **THEN** the union has no duplicate or unauthorized target; empty read returns none and unsupported or unknown attribution is explicit

#### Scenario: S22 separate write
- **WHEN** the operator changes read filters while preparing a scoped edit
- **THEN** the exact frozen write target is unchanged; changing that target requires a new preview and proof

### Requirement: Typed domain effective policy
Platform-capable domain settings SHALL resolve hard policy and emergency disable before explicit local override and shared default, with independent domain gates applied together. Shared account or financial invariants MUST NOT become per-platform balances. New surfaces MUST NOT silently inherit historic campaigns.

#### Scenario: S03 creative display
- **WHEN** an owner disables a creative on a supported selected surface
- **THEN** its ID, media and historical counters remain; fresh serve and eligible-view checks reject excluded surfaces while others retain their effective policy

#### Scenario: S04 mixed overrides
- **WHEN** the owner changes a default, resets a subset or uses emergency disable
- **THEN** unselected overrides remain unchanged, reset restores inheritance only for selected leaves and hard policy takes precedence

#### Scenario: S31 single creative
- **WHEN** Direct-only disable is requested with supported verified attribution
- **THEN** the changed and unchanged surfaces are explicit and excluded clients cannot receive new eligible impressions

### Requirement: Atomic and compatible mutation
Scoped writes SHALL be typed, revision-bound and atomic, preserve unselected values and retain historical facts. Existing legacy writers SHALL participate in compatible conflict protection. Unsupported or unverifiable capability MUST remain unavailable rather than grant a permissive policy.

#### Scenario: S09 and S35 concurrent writers
- **WHEN** two editors or a legacy writer use a stale revision
- **THEN** the stale operation fails with current state available for reread; no partial or sibling overwrite occurs

#### Scenario: S13 old or offline client
- **WHEN** a client lacks verified capability or has stale cached state
- **THEN** paid rights and progress remain; the next supported authoritative fetch applies the current rule and unknown device application is not claimed

#### Scenario: S15 legacy parity
- **WHEN** a verified legacy control is exposed in the Admin PWA
- **THEN** the existing domain arithmetic, quotas and access remain unchanged and unsafe or unsupported actions have a documented exclusion

### Requirement: Minimality and resource boundaries
New management capability SHALL reuse existing authority, queues, domain storage and components whenever safe. New artifacts MUST have a justified minimum delta and regression evidence. Existing bounded work, no unapproved recurring cost, and no unrelated product changes SHALL be preserved.

#### Scenario: S17 and S39 reviewed inventory
- **WHEN** a proposed artifact or final change has no mapped action, capability, necessity or safety evidence
- **THEN** it is excluded from implementation until justified; required existing behavior is not removed

#### Scenario: S40 conditional structure
- **WHEN** a current record cannot safely express canonical authority or distinct destination claims
- **THEN** only the smallest proven typed addition is allowed after migration, rollback, retention, uniqueness and resource review; no parallel subsystem

### Requirement: Bounded Shop recommendation compatibility
NXT-018 Shop SHALL reuse existing Marketing/Ads, media, authorization, analytics and policy gates. The pilot MUST remain default OFF until authorized; a voluntary post-successful-lesson card requires verified region, level, fresh available product and valid link. Existing caps and Pro/access behavior MUST remain unchanged.

#### Scenario: S44 pilot eligibility and failure
- **WHEN** a learner completes a lesson with unknown region, unavailable product, timeout, new account under 48 hours, an account recommendation within 3 days, or same product within 7 days
- **THEN** no card is served; cross-device dedupe and shared ad cap hold, the lesson succeeds independently and no payment, video, timer or entitlement gate is added

#### Scenario: S42 product authority
- **WHEN** an authorized operator edits or stops a Shop product in either business view
- **THEN** the same revision-bound canonical product and existing Marketing/Ads path apply; unknown or stale availability suppresses the recommendation and no parallel advertising subsystem is created
