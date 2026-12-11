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
An account SHALL be enrolled only in `ab`, at its first authenticated capable course request at or after T0. The same rule applies in both arms; commit `ab_enrolled_at` with allocation. Cohort is new when canonical creation is at or after T0, otherwise existing. Outcome and pre-period windows MUST anchor on `ab_enrolled_at`; later OFF/restart cannot reset it.

#### Scenario: Learner only uses an old or unsupported client
- **WHEN** an account opens only Desktop, bot chat or an Android build without the capability
- **THEN** it is not enrolled and is not in any denominator until it uses a capable client
- **AND** the report states that results generalize to learners on capable clients

#### Scenario: Enrolled learner later uses an unsupported client
- **WHEN** an enrolled account opens a base-path client
- **THEN** it keeps its arm in the intention-to-treat analysis and the fallback is recorded
- **AND** assignment, delivered task and actual exposure stay separate

### Requirement: Shadow observations do not enroll
Shadow SHALL use only a disposable deterministic arm preview and separate `shadow_seen_at`, without production allocation, enrollment, treatment, rewards or SRS writes. Shadow observations MUST NOT enter A/B denominators or start outcome clocks. T0 is the committed `ab` activation time, fixed after preregistration.

#### Scenario: Shadow learner returns after activation
- **WHEN** a learner observed in shadow makes the first capable request in `ab` after T0
- **THEN** its production assignment and `ab_enrolled_at` are created then
- **AND** shadow timing never becomes enrollment, pre-period or outcome timing

### Requirement: Fixed owner-authorized harm-and-direction window
All eligible capable accounts SHALL join the immutable 50/50 allocation during
`[T0,T0+28 days)`. Effective OFF at the original boundary MUST stop new enrollment
and authorizations within the existing stop bound. Restart, cached settings and
mode toggles MUST NOT extend T0. Started work MUST retain its completion path.

#### Scenario: An existing account returns or a new account arrives
- **WHEN** its first authenticated capable course request arrives inside the fixed window
- **THEN** it joins the same canonical allocation regardless of device, access tier or prior shadow observation
- **AND** an incapable client retains the base course without enrollment

#### Scenario: The fixed window ends without an operator action
- **WHEN** server time reaches the original T0 plus 28 days
- **THEN** no new enrollment or positive item authorization survives the existing stop bound
- **AND** restart, cache reuse and OFF-to-AB toggling cannot extend participation
- **AND** explicit OFF/veto can stop sooner and official results remain unchanged

#### Scenario: The final report is requested
- **WHEN** the fixed T0 plus 45-day lock has not arrived
- **THEN** final learning and commercial contrasts remain withheld
- **WHEN** it has arrived
- **THEN** report the fixed all-assigned/cohort estimands with conservative uncertainty, maturity, coverage and loss limits
- **AND** zero/sparse purchases never receive zero uncertainty, missing evidence stays unknown, and an inconclusive result does not extend the experiment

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

### Requirement: Baseline feasibility before substantial implementation
Existing-source aggregate and read-only baseline checks SHALL precede substantial implementation. Estimate distinct capable arrivals, qualified-day variance, pre-period covariance and missingness; compute MDE at a fixed horizon with stated alpha/power and sensitivity when inputs are missing. Shadow MAY refine operational coverage before activation. Exact unmeasured inputs MUST remain UNCALIBRATED; overlapping snapshots are not new accounts.

#### Scenario: Only aggregate traffic is available
- **WHEN** the archive lacks account-level variance, capable arrivals or covariance
- **THEN** the plan reports reproducible sample-size sensitivity and the missing inputs before coding
- **AND** it does not claim exact power, assume CUPED gains or treat weekly recurring learners as new enrollments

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
No new treatment item SHALL start later than 60 seconds after committed OFF. Mode samples MUST expire after 15 seconds without stale reuse. Clients MUST start strictly before monotonic receipt-request-send time plus 45 seconds; response delay consumes that window. Only one unstarted receipt is allowed; cached replay or retry cannot renew it. Durable 90-day receipt retention is not start permission.

#### Scenario: Stale config and delayed response
- **WHEN** OFF commits at t and the last permitted mode sample is checked at most 15 seconds later
- **THEN** start is earlier than request-send + 45 seconds, no later than t + 60 seconds even if delivery is delayed
- **AND** expired responses fall back to base without renewing the deadline

#### Scenario: Offline, suspend or clock discontinuity
- **WHEN** the client is known offline, resumes from background, or loses the request's monotonic clock continuity
- **THEN** it discards unstarted receipts and revalidates before new treatment
- **AND** no instantaneous offline revocation is claimed; an already displayed item may finish, accepted results and resume survive OFF, no XP duplicates, and purge still removes owned evidence

### Requirement: Social features equal and evaluated separately
Duels, league, rivalry and referrals SHALL behave identically in both arms. Existing records SHALL be read descriptively before substantial implementation; unavailable statistics MUST stay unknown. Healthy competition remains the next priority for later interference-aware evaluation. Low traffic alone MUST NOT be treated as evidence of ineffectiveness.

#### Scenario: Duel between learners in different arms
- **WHEN** a treatment learner challenges a control learner or the reverse
- **THEN** duel questions, rewards and eligibility are the same as without the experiment

#### Scenario: Descriptive duel read
- **WHEN** the duel report is produced
- **THEN** it includes league/ranking participation, duel creation/acceptance/completion, unresolved age, participant share, repeat pairs and later study after wins/losses/ties with matched mature windows
- **AND** unavailable exposure or result-view timing is explicit, private output has no identifiers, and participant or win/loss comparisons remain correlational

### Requirement: Paid Pro conversion as a business outcome
The experiment SHALL assess confirmed first paid Pro conversion as a prespecified secondary business outcome using existing payment sources. Eligibility MUST be frozen at enrollment; the denominator MUST NOT depend on later exposure or clicks. The single learning primary stays unchanged. Learning and commercial conclusions MUST be reported separately; payment uplift cannot excuse learning harm.

#### Scenario: Eligible learner purchases Pro
- **WHEN** a baseline first-purchase-eligible account receives its first verified paid Pro grant within [0,168) elapsed hours after enrollment
- **THEN** it counts once by canonical owner and original approval time, including another supported purchase surface with verified ownership
- **AND** the report shows mature eligible denominators, conversion difference and uncertainty, baseline trial status, and refunds/chargebacks separately

#### Scenario: Clicks, grants or insufficient payment evidence
- **WHEN** an account only opens checkout, has a pending payment, free trial/grant, course unlock or renewal, or ownership/history coverage is incomplete
- **THEN** none is fabricated as a first paid Pro conversion, and unsupported evidence stays unknown
- **AND** prior refunded/charged-back purchases still exclude first-ever eligibility, submission time never substitutes for approval time, and conversion reversals stay visible
- **AND** purchase power is calibrated separately; sparse or immature payments remain inconclusive, and study gains alone do not prove commercial success

### Requirement: Orthogonal concurrent experiments
Assignment SHALL use a seed independent of the sales and Smart reminder experiments. Treatment MUST NOT change sales bridge content, offers, prices or reminders, and the existing result-then-bridge order SHALL hold.

#### Scenario: Learner is in both experiments
- **WHEN** an enrolled learner reaches the sales bridge at HSK1 part 3
- **THEN** the learning result appears first and the sales bridge follows unchanged
- **AND** the report shows HSK1 part 3 enrollees by sales arm as a balance check
