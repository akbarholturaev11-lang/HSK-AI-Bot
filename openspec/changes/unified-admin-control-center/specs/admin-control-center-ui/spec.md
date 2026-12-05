# Spec Delta

## ADDED Requirements

### Requirement: Minimal universal operator journeys
Existing V10 navigation, responsive editors, canonical localization and Admin browser contract SHALL remain the single UI. Common actions SHALL be discoverable via existing navigation and permission-aware search; one editor and one native Passkey ceremony per protected operation. No redundant modal, generic settings engine or second admin.

#### Scenario: S14 S18 and S33 operator audit
- **WHEN** ten representative flows are tested in supported narrow, medium and desktop layouts in UZ/RU/TJ using touch and keyboard
- **THEN** existing route and focus/back contracts hold; common discovery is within three navigation taps or search entry and selection within two interactions, excluding required input and proof

#### Scenario: S32 visible contact
- **WHEN** an authorized profile is opened
- **THEN** one visible contact entry opens the existing editor and the old duplicate action is absent

#### Scenario: S29 payment editor
- **WHEN** a manual decision is prepared
- **THEN** receipt and exact details are visible, rejection reason appears only as required, and no extra confirmation page is added

### Requirement: Preserved filters and draft
The UI SHALL show permitted read context, relevant primary filters and progressive disclosure. Reset SHALL affect optional filters only, not required scope, text, search or sort. Returning from a detail or cancelled action SHALL restore safe same-session state. Protected data MUST be cleared on session or role change.

#### Scenario: S21 and S30 search and return
- **WHEN** a scoped search returns no match or an operator opens a profile then goes back
- **THEN** explicit authorized scope broadening is available, not automatic; query, filter and list anchor persist and stale responses cannot overwrite current state

#### Scenario: S28 prior filters
- **WHEN** an operator reuses filters from an available existing message history entry
- **THEN** only safe permitted filter values are reused; current audience and proof are recalculated

#### Scenario: S10 and S34 interruption
- **WHEN** Passkey is cancelled or connection fails before submission, or the response is lost after submission
- **THEN** safe draft remains in bounded session memory before submission; unknown submitted intent is frozen for exact authorized readback, not automatic retry

### Requirement: Honest configuration status
The existing editor SHALL preview affected and unaffected surfaces and show saved, effective and observed state separately. Pending, unavailable, stale and uncertain states MUST NOT appear as confirmed success. Only confirmed commits use existing short success feedback.

#### Scenario: S31 and S35 effective edit
- **WHEN** a scoped setting succeeds or conflicts with another writer
- **THEN** the actual confirmed state or explicit conflict is displayed without hidden retargeting

#### Scenario: S38 interrupted operation
- **WHEN** a provider, cache or DB failure prevents verified outcome
- **THEN** the UI reports the specific unavailable or uncertain state and does not invent success

### Requirement: Two business contexts in one admin
The Admin PWA SHALL expose HSK AI and HSK AI SHOP as distinct business contexts once the Shop feature is authorized and available. HSK AI retains its routes; SHOP has Products, Batches, Finance and Demand & Recommendations. One authenticated shell, proof and Marketing/Ads editor SHALL be reused.

#### Scenario: S41 safe context switch
- **WHEN** an authorized operator switches contexts with an open or pending edit
- **THEN** context-specific permitted state is restored without retargeting the signed intent, leaking data or creating duplicate controls; unimplemented features do not appear ready
