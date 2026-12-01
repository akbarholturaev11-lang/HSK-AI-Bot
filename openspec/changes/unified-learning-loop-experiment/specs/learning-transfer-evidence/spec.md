# Spec Delta

## Purpose
Measure comparable independent application and recall, and show learners only the knowledge growth and real-life ability that their verified evidence supports.

## ADDED Requirements

### Requirement: Comparable bounded measurement
Both arms SHALL use the same assessment version, objective eligibility, equivalent tasks, assistance policy and timing. Existing comparable checks SHALL be reused first; new probes MUST carry equal bounded burden and be treated as retrieval interventions. Common assessment MUST NOT change official completion, grades, homework or rewards.

#### Scenario: A new probe is needed
- **WHEN** existing tasks cannot provide comparable evidence
- **THEN** both arms receive the same frozen probe policy in one legal optional slot and the analysis states the changed control
- **AND** recognition, independent production and optional speech remain separate, and a speech model is not the common grader

### Requirement: Purpose-bound first response and help authority
A neutral receipt SHALL bind owner, UUID, purpose, source/grading snapshot, start window and expiry, and preserve first-result/help order and retry idempotency. Common unaided probes MUST withhold keys until an accepted response or recorded reveal. Local or queued verdicts MUST NOT prove knowledge, rewards or primary study.

#### Scenario: Assistance or retry
- **WHEN** the learner requests help, submits twice or sends a caller correctness flag
- **THEN** the server grades the owned frozen receipt, keeps help-before-answer order and returns the original result on exact retry
- **AND** an assisted result cannot overwrite the first unaided result, and cross-account or stale mismatches are rejected without blocking the base lesson

#### Scenario: A probe requests formative keys
- **WHEN** a client requests local-grading keys for a common probe receipt
- **THEN** no answer key appears in payload, DOM, bundle, prefetch, cache or outbox before an accepted first response or recorded reveal
- **AND** a formative item whose key was exposed cannot later count as an unseen probe

### Requirement: Honest delayed recall and missingness
Delayed assessment SHALL use frozen windows and unseen equivalent items. Reports MUST show assigned, eligible, offered, responded and missing counts, all-assigned demonstrated success, responder accuracy and missing-outcome bounds. Nonresponse MUST NOT become success, failure or silent exclusion.

#### Scenario: No delayed answer
- **WHEN** a recall window matures without a valid response
- **THEN** demonstrated success gets no credit while knowledge stays unobserved
- **AND** worst/best-case bounds are shown and no retention gain is claimed from responders alone

### Requirement: Evidence-tiered personal knowledge collection
Treatment learners SHALL see their words as met, recalled, strong and fading, derived only from existing word-mastery, completion and mistake records. Met MUST be labelled as exposure, recalled needs a correct due answer at least a day after an earlier correct one, strong needs the 7-day interval, and fading means a due word already recalled once.

#### Scenario: Learner finishes a part
- **WHEN** a treatment learner's part completion is confirmed
- **THEN** the result shows how many words this part added as met and how many are now recalled, and Profile shows met/recalled/strong counts with the number of fading words
- **AND** "refresh fading words" opens the existing word drill under the learner's current access rules, without a new page, currency or reward

#### Scenario: Sparse or incomplete history
- **WHEN** the learner has few mastery rows or earlier-band completion history cannot be shown complete
- **THEN** counts reflect only verified records, and the scope is labelled (for example "this level")
- **AND** no history, recall or mastery is inferred

### Requirement: Collection is learner feedback, not an outcome
Collection counts SHALL NOT be used as experiment outcomes or as proof of knowledge, because they exist only in treatment and partly rely on client-reported drill results. Treatment retrieval items graded through receipts MAY update word mastery with server verdicts using the existing scheduling rule unchanged.

#### Scenario: Analysis of knowledge
- **WHEN** the experiment report compares arms on knowledge
- **THEN** it uses common application and recall probes only
- **AND** collection tiers, XP and streaks appear at most as treatment-only descriptive context

### Requirement: Goal-framed personal mission
Treatment SHALL show what the learner can now do with this part: a reviewed can-do statement with one example line (Chinese, pinyin, translation). The existing onboarding goal SHALL set the emphasis: exam goal shows current-level recalled-word coverage; other goals show situations demonstrated. A can-do is practised after completion and demonstrated only after a first unaided mission success.

#### Scenario: Demonstrated can-do
- **WHEN** a learner succeeds unaided on the first attempt at a part's mission
- **THEN** the can-do is marked demonstrated, stored once per account and can-do in the canonical event store, and counted in "situations you can handle"
- **AND** the record survives receipt expiry and is purged with the account

#### Scenario: Practised only or missing content
- **WHEN** the learner completed the part without an unaided mission success, or no reviewed can-do exists
- **THEN** the can-do shows as practised, or the existing value-first topic is shown instead
- **AND** no ability is claimed without evidence and no new goal question is asked

### Requirement: One result with one primary action
The confirmed result SHALL reuse existing slots: the mission card in the topic slot, the collection tile in place of the time tile, the existing verified correction, and the existing continue action carrying the next-part question. It MUST NOT add a modal, notification or second primary action, and Voice remains optional and quota-bound.

#### Scenario: Verified result available
- **WHEN** a treatment learner's completion is confirmed
- **THEN** one result shows mission, collection change and correction, with exactly one primary continue action
- **AND** without a comparable earlier result it shows present achievement, not invented growth

#### Scenario: Reopen or duplicate result
- **WHEN** a completed result reopens or the save is retried
- **THEN** no duplicate reward, streak, demonstrated record or collection change is created

### Requirement: Equal rewards and optional satisfaction
Both arms SHALL keep identical XP and streak economics, access and completion dedupe. Celebrations MUST use server-confirmed success and honor mute and reduced motion. Optional satisfaction SHALL use the same trigger, scale and frequency cap in both arms with prompt and response denominators.

#### Scenario: Unanswered prompt
- **WHEN** a learner ignores the satisfaction prompt
- **THEN** no rating is fabricated and the learner continues through the existing flow without a mandatory survey
