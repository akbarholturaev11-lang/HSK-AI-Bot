# Spec Delta

## Purpose
Compose a coherent teach, apply, evidence and next-step cycle inside existing lessons while preserving required objectives and each client's established continuation behavior.

## ADDED Requirements

### Requirement: Bounded learning cycle preserving curriculum
Treatment SHALL connect teaching, application, verified evidence and one next action. Contextual/review work MUST fit legal optional slots; required vocabulary, grammar, source teaching, foundations, retention/exit objectives, official pass/homework rules, order, refs and completion/XP dedupe MUST remain intact. Where a legal slot exists, retrieval SHALL precede novelty; otherwise use the base core path.

#### Scenario: Short session lacks optional capacity
- **WHEN** protected teaching consumes the planned budget
- **THEN** the lesson keeps teaching and required retention/exit objectives instead of appending tasks
- **AND** the selected daily minutes are not presented as a guaranteed duration

#### Scenario: One optional slot is used by common measurement
- **WHEN** a common probe uses the only legal optional slot
- **THEN** it supplies the retrieval opportunity and the scene/mission is omitted rather than appended
- **AND** treatment non-delivery is recorded and no task or ability is claimed for work not offered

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
At the existing confirmed-part hand-off, treatment SHALL frame the next admitted part's reviewed objective as a short goal-relevant question in the learner's language. Its pinned source revision, objective and mode MUST have teaching and a legal application task that fulfill the practice promise. The question MUST NOT reveal the answer, add another primary action or change reminders, rewards or scarcity.

#### Scenario: Next part has a reviewed question
- **WHEN** a treatment learner completes a part and the next admitted part has a reviewed question with fulfillable teaching and application under the selected plan
- **THEN** the existing continue action and next-part sheet show that question as context, using the mapped teaching and application task rather than subtitle/dialogue presence alone
- **AND** the next lesson teaches and offers the promised objective in the stated mode, the question reveals no answer, and no extra CTA, modal or notification appears

#### Scenario: No reviewed question
- **WHEN** the next part lacks a reviewed question, its pinned source/plan cannot fulfill the promise within budget, or the learner is on a base-path client
- **THEN** the existing next-part title and actions appear unchanged; entry revalidates the promise against the actual source and plan without appending extra work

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

### Requirement: Complete practice and variable study segments
The existing planner SHALL pace the full protected sequence for treatment using the learner's goal and daily minutes. All seven levels MUST have an admitted exercise per canonical part in the reviewed release. Exercise availability SHALL NOT force delivery without capacity.

#### Scenario: An approved dialogue cannot be used
- **WHEN** a part lacks an admitted scene and contains a reviewed taught word
- **THEN** the compiler supplies a source-bound recognition mission in UZ, RU and TJ without adding a common probe
- **AND** an unreviewed, changed or ambiguous item cannot be offered

#### Scenario: The learner changes minutes
- **WHEN** a learner changes the daily target or goal during a course
- **THEN** the remaining cards are grouped at the new pace with stable source references, required order and final checks
- **AND** crossing a segment boundary never completes a canonical part, awards XP or changes access

#### Scenario: Paused or control
- **WHEN** the experiment is off, the capability is absent or the account belongs to control
- **THEN** no treatment segmentation or new mission is delivered and assignment and activation time are preserved within the run

#### Scenario: First activation after the closed pilot
- **WHEN** the owner first enables A/B for paced_words_v1
- **THEN** the server starts a fresh window with unchanged account buckets and excludes pilot facts
- **AND** later pauses and resumes preserve that window
