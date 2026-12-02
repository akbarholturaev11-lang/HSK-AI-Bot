## Purpose

Let learners find their existing course, account and payment notices from Profile while retaining challenge access and platform policy.

## ADDED Requirements

### Requirement: Profile notification entry
Android SHALL show its notification bell beside Profile settings and SHALL keep challenges reachable through the inbox instead of the Rating bell.

#### Scenario: Open and return
- **WHEN** a learner opens Profile notifications and visits challenges
- **THEN** Back returns to the inbox and then Profile with their list positions retained.

### Requirement: Owned read-only feed
The inbox MUST require a verified native bearer, return bounded existing course/account/payment records belonging to that account, and MUST NOT acknowledge delivery or change account, payment or reminder state.

#### Scenario: Isolation
- **WHEN** two accounts have notices and one requests the inbox
- **THEN** only that account's records are returned with no-store caching and unchanged delivery state.

#### Scenario: Unauthenticated read
- **WHEN** a request has no valid bearer
- **THEN** no inbox data is returned.

### Requirement: Safe loading and channel policy
The inbox SHALL load on demand, deduplicate concurrent refreshes, retain prior rows on retryable failure and expose localized loading/empty/error/retry states. Play SHALL suppress external-purchase promotions and checkout actions.

#### Scenario: Failed refresh
- **WHEN** a loaded inbox refresh fails
- **THEN** prior verified rows remain visible with a retry action.

#### Scenario: Play read
- **WHEN** a Play learner reads the inbox
- **THEN** promotional subscription notices and external checkout actions are unavailable.
