# Spec Delta

## Purpose
Measure comparable independent application and recall, and show learners only the knowledge growth and real-life ability that their verified evidence supports.

## ADDED Requirements

### Requirement: Comparable bounded measurement
Both arms SHALL use the same assessment version, objective eligibility, equivalent tasks, assistance policy and timing. Existing comparable checks SHALL be reused first; new probes MUST carry equal bounded burden and be treated as retrieval interventions. Common assessment MUST NOT change official completion, grades, homework or rewards.

#### Scenario: A new probe is needed
- **WHEN** existing tasks cannot provide comparable evidence
- **THEN** both arms receive the same frozen probe policy in one legal optional slot and the analysis states the changed control
- **AND** recognition, listening, independent production and pronunciation remain separate, and a speech model is not the common grader

### Requirement: Purpose-bound first response and help authority
A neutral receipt SHALL bind owner, UUID, purpose, source/grading snapshot, start window and expiry, and preserve first-result/help order and retry idempotency. Common probes and receipts supporting verified collection/mission claims MUST withhold keys until an accepted response or recorded reveal. Local or queued verdicts MUST NOT prove knowledge, rewards or primary study.

#### Scenario: Assistance or retry
- **WHEN** the learner requests help, submits twice or sends a caller correctness flag
- **THEN** the server grades the owned frozen receipt, keeps help-before-answer order and returns the original result on exact retry
- **AND** an assisted result cannot overwrite the first unaided result, and cross-account or stale mismatches are rejected without blocking the base lesson

#### Scenario: A probe requests formative keys
- **WHEN** a client requests local-grading keys for a common probe or a receipt supporting verified collection/mission claims
- **THEN** no answer key appears in payload, DOM, bundle, prefetch, cache or outbox before an accepted first response or recorded reveal
- **AND** a formative item whose key was exposed cannot later count as an unseen probe

### Requirement: Honest delayed recall and missingness
Delayed assessment SHALL use frozen windows and unseen equivalent items. Reports MUST show assigned, eligible, offered, responded and missing counts, all-assigned demonstrated success, responder accuracy and missing-outcome bounds. Nonresponse MUST NOT become success, failure or silent exclusion.

#### Scenario: No delayed answer
- **WHEN** a recall window matures without a valid response
- **THEN** demonstrated success gets no credit while knowledge stays unobserved
- **AND** worst/best-case bounds are shown and no retention gain is claimed from responders alone

### Requirement: Evidence-bounded personal knowledge collection
Treatment SHALL separate exposure from verified retrieval by assessed skill. Recognition, listening, production and pronunciation MUST NOT establish one another; mastery skills MUST NOT be merged by maximum box. Verified recall requires owned, server-graded first unaided same-word/same-skill/mode successes at least 24 elapsed hours apart. Due dates SHALL remain scheduling markers, not failures, and boxes MUST NOT imply durable mastery.

#### Scenario: Recognition succeeds but pronunciation is unassessed
- **WHEN** a word has verified recognition evidence but only legacy or missing pronunciation records
- **THEN** only recognition receives the supported retrieval label and pronunciation remains unassessed
- **AND** existing recognition/pronunciation skill keys are retained, and one word is not presented as two learned words or as a general speaking ability

#### Scenario: Review becomes due
- **WHEN** the learner-local review date arrives without a new assessment
- **THEN** the projection adds an independent "due for review" marker and preserves the dated evidence already earned
- **AND** it does not mark the word fading, forgotten or failed; refresh opens the existing skill-specific drill under current access rules
- **AND** the latest assessed outcome/date is shown so an older success cannot hide a later assessed difficulty

#### Scenario: Sparse or incomplete history
- **WHEN** the learner has few verified responses or earlier-band completion history cannot be shown complete
- **THEN** result and Profile counts reflect only the supported exposure and skill-specific retrieval records, with scope and unassessed coverage labelled
- **AND** legacy high boxes, client correctness flags, corrected mistakes or completion alone establish at most observed practice, exposure or scheduling, never verified recall

#### Scenario: Assessing spaced unaided recall
- **WHEN** a collection label is derived from spaced responses
- **THEN** the later task uses an unseen equivalent item; the label uses accepted assessment times, retains the interval and last assessment date, and rejects responses with help, a model or formative keys exposed before acceptance
- **AND** a verified 7-day interval may be labelled "recalled after 7 days", without claiming durable mastery

### Requirement: Reuse durable evidence without creating a collection outcome
Verified collection evidence SHALL reuse deduplicated passive CourseMiniAppEvent facts from owned receipt verdicts, binding word, assessed skill/mode, source/rubric version, assistance status and accepted assessment time. Facts MUST survive receipt expiry, be purged with the account and exclude answers/audio. Collection counts SHALL remain treatment-only descriptive feedback, never the comparable knowledge outcome.

#### Scenario: Receipt expires or result is retried
- **WHEN** an accepted retrieval receipt is cleaned up or the same result is retried
- **THEN** its durable evidence remains attributable and counted once, while an unverified legacy row creates no new positive evidence
- **AND** receipt-graded retrieval may update word scheduling through apply_results without changing schedule_box or reward rules

#### Scenario: Analysis of knowledge
- **WHEN** the experiment report compares arms on knowledge
- **THEN** it uses common application and recall probes only
- **AND** collection views and counts, XP and streaks appear at most as treatment-only descriptive context

### Requirement: Goal-framed mission tied to performed evidence
Treatment SHALL show a reviewed practical objective and one Chinese/pinyin/translation example, with saved-goal emphasis. The compiler SHALL bind objective, source, response mode and rubric to admitted teaching and a legal application task. Results MUST distinguish practised material, demonstrated tasks in the assessed mode and unassessed ability; completion, repair or choice MUST NOT prove independent production or pronunciation.

#### Scenario: Goal changes the emphasis
- **WHEN** the learner's saved goal frames the result
- **THEN** an exam goal may show verified current-level recognition coverage with its denominator, and other goals may show scoped demonstrated tasks
- **AND** no new ability or unrestricted "situations you can handle" is inferred from goal selection

#### Scenario: Demonstrated mission
- **WHEN** the learner succeeds on the first unaided server-graded response to the mission
- **THEN** the result names the demonstrated task and mode, and stores its objective/source/rubric version, mode and assessment time once in the canonical event store
- **AND** no oral fluency or broader ability is inferred, and the record survives receipt expiry and is purged with the account

#### Scenario: Practised only or unavailable assessment
- **WHEN** the learner completes, uses help or repairs the mission, or the compiled task cannot be delivered legally
- **THEN** the result names only material actually practised and any valid earlier evidence; missing reviewed material uses the existing value-first topic
- **AND** it does not claim a new demonstrated capability or invent growth from completion alone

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
