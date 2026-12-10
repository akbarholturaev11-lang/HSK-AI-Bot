# Spec Delta

## Purpose

Preserve canonical payment, entitlement and partner financial facts while enabling safe independently authorized operational proofs and recovery.

## ADDED Requirements

### Requirement: Verified receipt and shared effects
A manual payment decision SHALL bind the canonical owner, current receipt, exact amount, currency, method, term and revision. Rejection MUST require a reason and approval MUST NOT be preselected. Payment, entitlement, commission and audit SHALL commit atomically once; delivery is a separate outcome.

#### Scenario: S29 approve or reject
- **WHEN** the operator opens a pending payment from an authorized queue or profile
- **THEN** only verified current proof enables a decision, the original context is restored and authoritative status is reread

#### Scenario: S36 concurrent financial decisions
- **WHEN** two operators or a legacy and PWA writer decide the same payment, or notification delivery fails after commit
- **THEN** only one financial effect is committed; reconciliation does not reapply money or access

#### Scenario: S16 uncertain delivery
- **WHEN** a provider response or write response is lost
- **THEN** the financial status is read back and unknown notification delivery is not blindly repeated

### Requirement: Independent operational proofs
Receipt, QR and payout proof SHALL remain private or public only according to their existing domain policy, bound to correct owner/operation/content hash and verified before use. Independent supported storage SHALL reuse existing resources. Historical Telegram references MUST remain readable where available.

#### Scenario: S11 provider or media outage
- **WHEN** a legacy proof is unavailable or staging fails while replacing a receipt/QR/payout proof
- **THEN** no unsupported approval or completion occurs; the existing reference and financial facts remain, new unreferenced staging is safely cleaned

#### Scenario: S15 protected payout
- **WHEN** the operator reserves, releases, sets a deadline, rejects or completes a payout
- **THEN** existing state and reservation rules govern the operation; only verified completion changes the existing ledger and proof cannot be reused

### Requirement: Visibility is not monetary eligibility
Discount display, notice and actual checkout redemption SHALL be independent controls. Existing price, currency, term, reservation, entitlement and partner balances SHALL remain canonical. Only explicitly authorized compatible offers can change redemption; store policy takes priority.

#### Scenario: S08 excluded surface and retained offer
- **WHEN** a display or notice is disabled on one surface while a valid existing payment or reservation exists
- **THEN** financial eligibility and recorded amounts remain unchanged unless an exact separately authorized monetary rule changes

#### Scenario: S15 provider reconciliation
- **WHEN** an unmatched invoice, cancellation or chargeback is reviewed
- **THEN** the existing verified provider and idempotent ledger contract decides effects; unknown provider results are reported without fabricating a payment

### Requirement: Minimal private Shop cost and realized margin
Shop SHALL record only necessary product, batch and dated verified seller-aggregate or owner-reconciled facts, with currency and evidence. Landed cost SHALL use attributable cost and sellable units; realized profit SHALL subtract matched sold-unit cost and only charges not already deducted from net proceeds. Shop and HSK AI accounts MUST remain separate.

#### Scenario: S42 and S43 verified cost and reconciliation
- **WHEN** a batch has unsold goods, fees or refunds included in net settlement, missing source or currency conversion, or unmatched sold-unit cost
- **THEN** unsold cost is not counted as sold COGS, charges are deducted once, unknown values stay unknown, estimates and realized values are labeled and no buyer/order/warehouse replica or public financial detail is created
