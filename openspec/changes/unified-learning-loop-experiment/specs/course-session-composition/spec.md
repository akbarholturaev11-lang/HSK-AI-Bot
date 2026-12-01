# Spec Delta

## Purpose
Compose a coherent teach, apply, evidence and next-step cycle inside existing lessons while preserving required objectives and each client's established continuation behavior.

## ADDED Requirements

### Requirement: Coherent bounded learning cycle
Treatment SHALL connect teaching, application, verified evidence and one existing next action. Contextual and review work MUST use only legal optional slots within the session budget; a part without eligible material or budget keeps the base core path.

#### Scenario: Short session lacks optional capacity
- **WHEN** protected teaching consumes the planned budget
- **THEN** the lesson keeps teaching and required retention/exit objectives instead of appending tasks
- **AND** the selected daily minutes are not presented as a guaranteed duration

### Requirement: Protect curriculum and retention objectives
Composition MUST preserve required vocabulary, grammar, source teaching, foundations, retention objectives, official pass/homework rules and lesson order. Where a legal optional slot exists, one retrieval opportunity SHALL be kept before novelty is added. Material references and completion/XP dedupe SHALL stay unchanged.

#### Scenario: Candidate conflicts with required content
- **WHEN** a new task would displace a protected objective or use an unadmitted source
- **THEN** it is omitted or replaced with an eligible bounded task
- **AND** the original required content and access decision stay available

### Requirement: Personalization from verified context and shown history
Optional selection SHALL use the saved goal and time, verified weakness and recent shown-format history. Where several safe formats fit, short sessions MUST NOT always keep the same first-ranked one. Missing history SHALL use a bounded cold-start mix without invented mastery.

#### Scenario: Repeated short sessions
- **WHEN** several eligible formats address the same objective within budget
- **THEN** selection rotates them under the frozen policy while needed objective repetition stays allowed
- **AND** planned, hidden or failed-to-load items do not count as shown

### Requirement: Next-part curiosity question
At the existing hand-off after a confirmed part, treatment SHALL show the next part as a short real-life question in the learner's language, built from that part's reviewed can-do and framed by the learner's goal. It MUST NOT contain the answer, add a second primary action or change reminders, rewards or scarcity.

#### Scenario: Next part has a reviewed question
- **WHEN** a treatment learner completes a part and the next part's question is available
- **THEN** the existing continue action and next-part sheet show that question as context
- **AND** the question does not reveal the next part's answer and no extra CTA, modal or notification appears

#### Scenario: No reviewed question
- **WHEN** the next part lacks a reviewed question or the learner is on a base-path client
- **THEN** the existing next-part title and actions appear unchanged

### Requirement: Existing resume and shared performance delivery
The change SHALL preserve each client's local resume and use the shared performance owners for entry, readiness, Back and cleanup, without synchronized cross-device course attempts. Optional plan or media failure MUST NOT block first teaching. Per-turn loaders and competing history handlers MUST NOT be added.

#### Scenario: Reload or device switch
- **WHEN** an account resumes on the same or another client
- **THEN** its arm stays stable while each client's course position behavior stays intact
- **AND** accepted supplemental results replay idempotently or expire to base continuation without skipped teaching or duplicate rewards

#### Scenario: Back during a scene or mission
- **WHEN** a learner swipes Back during an active PWA scene or mission
- **THEN** the existing exit owner asks once; cancel keeps the turn state and confirmed exit keeps the established resume promise
- **AND** cleanup stops obsolete audio without duplicate navigation

### Requirement: Explicit control and treatment configuration
Control SHALL keep the pinned existing composition. Treatment requires committed server allocation, a capable client and a valid item receipt. Common measurement added to both arms MUST be stated as such.

#### Scenario: Measurement is added to both arms
- **WHEN** both arms receive the same probe
- **THEN** the comparison is labelled existing-plus-probes versus loop-plus-probes
- **AND** a client-supplied arm field cannot enable treatment, and reminder, paywall and reward policies stay equal
