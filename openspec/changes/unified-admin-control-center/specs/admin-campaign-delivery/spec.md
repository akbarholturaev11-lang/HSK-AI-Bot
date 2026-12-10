# Spec Delta

## ADDED Requirements

### Requirement: Separate audience and destination
The original message editor SHALL support direct, broadcast and self-test with explicit eligible audience and independent one/many/all destination selection. Once-per-account is the default; all-selected is an explicit mode. The authorized snapshot MUST preserve canonical recipient IDs, exact copy and destination scope.

#### Scenario: S24 and S28 bounded preview
- **WHEN** overlapping accounts match existing filters plus a platform selection, including zero and over-1000 cases
- **THEN** unique matched, eligible and excluded counts are exact; zero and oversized sends are refused; reused filters require fresh preview and proof

#### Scenario: S26 and S32 profile contact
- **WHEN** the operator opens contact from an authorized canonical profile including a native-only account
- **THEN** the same editor fixes the recipient, uses verified language and supported destinations, never expands to broadcast and restores the profile

#### Scenario: S23 localized content
- **WHEN** required recipient languages or supported media variants are missing or unsafe
- **THEN** the send is blocked with an explicit reason; no implicit translation or silently downgraded full notice

### Requirement: Bounded per-destination outcomes
A signed message SHALL use durable claims before external IO and distinguish logical account count, intended destination count, provider acceptance, in-app availability, actual acknowledgment and uncertain results. Excluded destinations MUST NOT receive a scoped message through push, Inbox, detail, deep link or fallback.

#### Scenario: S25 independent delivery
- **WHEN** once-per-account or all-selected sends target supported native, PWA and Telegram destinations including linked multi-device accounts
- **THEN** only selected eligible targets receive intended logical events; shared transport and Inbox do not duplicate or leak; a provider outage does not block independent eligible paths

#### Scenario: S27 old client or disabled push
- **WHEN** a destination is unverified, push is disabled, an account switches or an old client reads Inbox
- **THEN** no false reachability claim or cross-scope content exposure occurs; legacy transactional notices retain their protected contract

#### Scenario: S07 release feedback
- **WHEN** a version-scoped release campaign is sent and learners respond
- **THEN** only eligible destinations receive it; response provenance is verified or unknown and existing reward is once per canonical account

### Requirement: Frozen audience and failure recovery
Before each pending claim the worker SHALL recheck every relevant signed predicate, current actor, consent, capability, deletion and campaign state. No newly eligible recipient is added. Only pending work may resume under existing valid signed scope and expiry; unknown effects MUST NOT be retried or sent to an excluded destination.

#### Scenario: S06 drift
- **WHEN** the prepared audience changes before save, or eligibility changes before a scheduled claim
- **THEN** save drift rejects atomically; changed recipients skip without widening the frozen audience

#### Scenario: S37 partial send
- **WHEN** some destinations accept, others are pending or uncertain, and consent or membership changes
- **THEN** separate outcomes persist and only remaining eligible pending targets may continue

#### Scenario: S38 restart
- **WHEN** the process restarts at claim, provider IO or result persistence, or a stale worker resumes
- **THEN** durable claims fence new attempts; unknown effects stay uncertain, expiry/revocation stop new work and late acknowledgments cannot authorize further sends
