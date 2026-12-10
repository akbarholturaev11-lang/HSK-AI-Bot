# Spec Delta

## Purpose

Provide independently recoverable, canonical administrator grants while preserving the existing protected authentication, authorization and session contracts.

## ADDED Requirements

### Requirement: Independent owner authorization
The existing Admin PWA SHALL authenticate a verified canonical owner without requiring Telegram availability. A passkey, email, learner identity or Telegram link alone MUST NOT create an administrator grant. Owner provisioning SHALL require independently verified ownership.

#### Scenario: S01 independent operation
- **WHEN** the enrolled owner authenticates with Telegram unavailable
- **THEN** authorized non-Telegram-dependent operations remain available; Telegram-only transport or historical asset failures are explicit and fail closed

#### Scenario: S02 protected recovery
- **WHEN** the owner loses a credential or a session or role is revoked
- **THEN** revoked authority is denied across reads, writes, assets, workers and MCP; recovery uses an approved audited bounded enrollment path and cannot remove the last trusted owner recovery path

### Requirement: Current scoped permission
Every operation SHALL validate current resource, action and authorized surface scope at its authoritative boundary. Initial deployment SHALL enable only the verified existing Owner; delegated roles remain inactive until separately approved. MCP SHALL remain statistics-only and cannot acquire write access.

#### Scenario: S12 denied scoped operator
- **WHEN** a role attempts an unauthorized UI, direct API, export, asset or worker operation
- **THEN** the operation and protected data are denied regardless of the visibility of the control

#### Scenario: S35 revoked proof under lock
- **WHEN** an actor's session, grant or proof expires or is revoked while waiting for a write or claim
- **THEN** no new mutation or external claim is authorized

### Requirement: Exact independent operation proof
Existing native Passkey authorization SHALL remain single-use and bound to the exact command, actor, current revision, canonical target and explicit scope. A changed intent MUST require new preparation and proof, and audit evidence MUST retain canonical actor and historical provenance.

#### Scenario: S22 tampered scope
- **WHEN** a prepared target, resource, audience or payload differs from the submitted operation
- **THEN** the entire write is rejected without consuming a usable proof or expanding authority

#### Scenario: S02 no self escalation
- **WHEN** an ungranted identity attempts enrollment or changes its own grant
- **THEN** the server denies the request without exposing an enrollment bypass
