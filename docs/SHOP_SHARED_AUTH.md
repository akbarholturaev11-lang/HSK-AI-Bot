# Shared Shop customer identity

Scope: Shop discovery tasks 7.2–7.5 and 7.10, canonical contract
`HSK-AI-SHOP/shared/src/auth/{contract.ts,fixtures.v1.json}` at
`2cb8c5f86e9a66144379a038fa75a8508226d4fc`. Release and P7 remain off.

Migration 0172 is additive. `shared_principals` owns the account, optionally
references a learner in `users`, and retains immutable migration provenance.
`principal_providers` uniquely reserves a verified provider hash, including
quarantined conflicts; email/phone/name never resolve an account.

Before activating issuance, back up and dry-run `backfill_shared_principals`
in a transaction using the existing identity HMAC key for Telegram. Replay
it twice, inspect `principal_conflicts`, then roll back the dry run. Run a
reviewed backfill with the same key before enabling new traffic. No migration
reads secrets and no backfill creates learners, trial, referral or reminders.
Old `users.id`, entitlements and progress remain authoritative for learners.

Rollback: stop new issuance/exchanges and invalidate affected auth transactions.
Keep provider reservations, tombstones and revocation history. Old learner
reads continue. A populated schema downgrade is refused; empty downgrade is
supported. Never restore stale auth sessions or erase a conflict to pick an owner.

`SHOP_CUSTOMER_AUTH_ENABLED` defaults to false. A separate explicit local-only
harness may set `SHOP_CUSTOMER_AUTH_LOCAL_DEV`; HTTP URLs additionally require
an exact entry in `SHOP_CUSTOMER_LOCAL_URLS` and a loopback host. Configure the
issuer, audience, client ID, exact callback list, dedicated confidential client
credential and Ed25519 signing key/kid via the `SHOP_CUSTOMER_*` settings.
No dynamic discovery, query-selected issuer/key or admin/P7 credential is used.
`/oauth/authorize`, `/oauth/token`, `/oauth/google/callback` and
`/.well-known/jwks.json` are customer endpoints. Account-only cookies cannot
access learner PWA APIs. Code redemption requires client authentication, the
original redirect/state and S256 verifier, and atomically consumes one code.
Migration 0173 adds only isolated customer auth records.

The existing learner method-removal transaction also revokes the corresponding
provider reservation and advances the principal epoch. It preserves the other
sign-in methods and the caller's existing session rules. A removed method does
not return on ordinary sign-in, even before Shop is active or backfill has run.
An explicit link verified against the same learner may restore that method,
but not sessions invalidated by the previous epoch.

The checked-in v1 fixture is a byte-exact test artifact, with paired checkout
verification via `SHOP_AUTH_CONTRACT_ROOT`. Its fourteen cases include the
eight required identity scenarios. Runtime signature and concurrency tests
are separate from the deterministic contract evaluator.
