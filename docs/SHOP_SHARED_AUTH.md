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
