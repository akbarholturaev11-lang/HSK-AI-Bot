# Spec Delta

## ADDED Requirements

### Requirement: Independent scoped asset access
Supported private campaign staging SHALL use existing authorized independent storage when feasible, with the original session, owner, hash, byte/type, expiry and retention guarantees. Existing referenced legacy assets MUST remain readable where available. Public creative assets MUST NOT expose private proofs.

#### Scenario: S11 and S16 failed staging
- **WHEN** Telegram or storage fails during a new upload or replacement
- **THEN** no unverified asset authorizes delivery, existing referenced files survive and only unreferenced new staging is cleaned

#### Scenario: S23 mixed media capabilities
- **WHEN** selected destinations differ in supported media or buttons
- **THEN** the exact supported variant is reviewed or the unsupported target is rejected; no silent downgrade or substitution

#### Scenario: S38 resource and retention failure
- **WHEN** a worker restarts during staging or a cleanup page fails
- **THEN** existing quotas, referenced-asset protection, content-free audit and bounded cleanup remain intact; no automatic ambiguous upload replay
