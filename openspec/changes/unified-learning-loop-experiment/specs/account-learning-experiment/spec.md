# Spec Delta

## Purpose
Evaluate one coherent learning treatment through stable account-level 50/50 randomization, analysis sized to real traffic, honest measurement and reversible delivery.

## ADDED Requirements

### Requirement: Durable server-only equal allocation
Each enrolled canonical account SHALL receive one immutable 50/50 assignment in the existing canonical event store, unique by owner and experiment version, committed before any treatment. It MUST survive device, locale, track, entitlement, OFF and restart changes, and invalid evidence MUST fail closed without re-randomization.

#### Scenario: Concurrent enrollment or device switch
- **WHEN** requests race or the account signs in on another device
- **THEN** one committed assignment is reused, and client arm claims or null-owner rows cannot set it
- **AND** failure continues the base path, and OFF/restart never renews assignment time, seed or cohort

### Requirement: Capability-gated symmetric enrollment
An account SHALL be enrolled at its first authenticated course request after T0 from a client declaring the experiment capability, by the same rule in both arms. Cohort is new when canonical creation is at or after T0, otherwise existing. After enrollment the arm sticks; anonymous previews stay unassigned.

#### Scenario: Learner only uses an old or unsupported client
- **WHEN** an account opens only Desktop, bot chat or an Android build without the capability
- **THEN** it is not enrolled and is not in any denominator until it uses a capable client
- **AND** the report states that results generalize to learners on capable clients

#### Scenario: Enrolled learner later uses an unsupported client
- **WHEN** an enrolled account opens a base-path client
- **THEN** it keeps its arm in the intention-to-treat analysis and the fallback is recorded
- **AND** assignment, delivered task and actual exposure stay separate

### Requirement: Qualified learning days primary
The single primary SHALL be mean qualified learning days, 0–7 distinct elapsed 24-hour buckets in [24,192) hours after enrollment with a pinned qualifying study outcome. It is estimated ITT, stratified by cohort and adjusted by the same metric over the 28 days before enrollment, two-sided alpha 0.05.

#### Scenario: Several actions or no return
- **WHEN** an account studies several times in one bucket, switches platforms or never returns
- **THEN** the bucket counts at most once across clients and mature nonreturn counts zero
- **AND** app-open return is reported separately

#### Scenario: Non-qualifying activity
- **WHEN** either arm records app opens, passive events, probes, treatment-only receipts, collection or mission views, or bonus-only XP
- **THEN** none of these creates a qualified day

### Requirement: Per-cohort harm guardrails
Each cohort's effect SHALL be reported with its interval. Preregistered non-inferiority margins on qualified days, completion and application MUST apply per cohort, and a breach MUST block shipping the treatment to that cohort regardless of the pooled result.

#### Scenario: Pooled gain hides cohort harm
- **WHEN** the stratified primary improves but one cohort breaches its harm margin
- **THEN** the report shows the breach and does not recommend treatment for that cohort

### Requirement: Secondary outcomes and honest maturity
D1/D7/D14 SHALL use [24,48), [168,192) and [336,360) elapsed-hour windows with the primary's sources, and week-2 qualified days SHALL use [192,360). Completion, application, recall, satisfaction, latency, failure and cost SHALL keep fixed grains and denominators. Legacy completion MUST NOT establish mastery.

#### Scenario: Outcome immature or partly observed
- **WHEN** a window is still open, an attempt has no matched outcome or instrumentation is missing
- **THEN** the report separates immature, unknown/technical, fallback and mature outcomes
- **AND** missing evidence is never silently zero

### Requirement: Calibration and feasibility gate before activation
Baseline mean and variance, capable eligible arrivals, delivery fraction, meaningful effect, harm margins, cost ceiling and maximum horizon SHALL stay UNCALIBRATED until measured under the pinned definitions and frozen in a private preregistration. Aggregate snapshots MUST NOT substitute for per-account evidence.

#### Scenario: Traffic cannot detect the meaningful effect
- **WHEN** the computed minimum detectable effect over the maximum horizon exceeds the owner's meaningful effect
- **THEN** the owner decides before launch between a labelled harm-and-direction test or no test
- **AND** the horizon is not extended until significance and efficacy is not checked early

### Requirement: Versioned complete aggregate analysis
The authorized Admin report SHALL expose complete canonical denominators, uncertainty, coverage, sample-ratio checks and safety without private content or identity. Both arms MUST share pinned performance and recording versions; material changes need explicit version handling. Overlapping snapshots MUST NOT be summed, and telemetry MUST stay nonblocking.

#### Scenario: Detail cap or integrity failure
- **WHEN** detail limits, attribution gaps, sample-ratio mismatch or guardrail breaches invalidate interpretation
- **THEN** the report uses a complete bounded aggregate or marks the metric unavailable and withholds a win

### Requirement: Bounded stop through receipts
An authorized stop SHALL prevent any new treatment item from starting online within 60 seconds. A treatment item MUST render only with a server receipt issued under the live mode and started within its window on a monotonic clock. OFF MUST preserve accepted results, resume, assignment and business invariants.

#### Scenario: Stop while connected or offline
- **WHEN** the operator stops treatment while a client is connected or disconnected
- **THEN** no new receipt is issued after the config cache expires, and an unstarted receipt older than its window falls back to base
- **AND** an item already on screen may finish, no instant remote-offline stop is claimed, no XP is duplicated, and account deletion still purges assignment and receipts

### Requirement: Social features equal and evaluated separately
Duels, league, rivalry and referrals SHALL behave identically in both arms. A privacy-safe descriptive duel report SHALL be produced from existing records, and any social addition MUST be a separate change with an interference-aware design.

#### Scenario: Duel between learners in different arms
- **WHEN** a treatment learner challenges a control learner or the reverse
- **THEN** duel questions, rewards and eligibility are the same as without the experiment

#### Scenario: Descriptive duel read
- **WHEN** the duel report is produced
- **THEN** it shows aggregate creation, acceptance, completion, response time, never-answered and participant-share figures without names or identifiers
- **AND** any comparison of participants with non-participants is labelled correlational

### Requirement: Orthogonal concurrent experiments
Assignment SHALL use a seed independent of the sales and Smart reminder experiments. Treatment MUST NOT change sales bridge content, offers, prices or reminders, and the existing result-then-bridge order SHALL hold.

#### Scenario: Learner is in both experiments
- **WHEN** an enrolled learner reaches the sales bridge at HSK1 part 3
- **THEN** the learning result appears first and the sales bridge follows unchanged
- **AND** the report shows HSK1 part 3 enrollees by sales arm as a balance check
