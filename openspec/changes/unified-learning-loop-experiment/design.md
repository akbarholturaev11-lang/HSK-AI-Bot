# Design

## Context

[Proposal](proposal.md) states scope; [evidence](evidence.md) holds source paths, aggregate magnitudes, research and gaps. Runtime baseline is main `434c7af3b557dd147ff1977abf7c13d7d4e985cd` (2026-12-02). Decisions from the 2026-11-28 revision stay in force unless the table below changes them.

What exists today (details in [evidence §4](evidence.md#4-four-mechanisms-on-current-main)):

- **Knowledge.** Learners see XP, streak, league, completed parts, mistake count and accuracy. `course_word_mastery` already schedules words on a 0/1/3/7/21-day ladder, but learners never see it and it is filled by drills, the adaptive path and resolved-mistake handoff.
- **Mission.** Onboarding stores a goal and daily minutes, and the planner weights skills by goal. Every admitted part has a UZ/RU/TJ subtitle, and 743 of 746 have scene dialogues. A real can-do card (`outcome.can_do`, `next_outcome_preview`) exists only for HSK1 part 3 inside the sales experiment.
- **Curiosity.** After a part the learner gets the next-part sheet, streak screen, reward chest (5/10/20 XP) and rank-up. Nothing frames the next part as a question worth answering.
- **Social.** There is a weekly XP league, a rivalry bar, referrals and async ten-question duels from rating/referral lists. Duels exist only in the Mini App and Android and never expire. Their results and XP are stored; dedicated invitation/view/result-seen metrics are absent.
- **Traffic.** Daily active learners number in the tens and new learners in the tens per month. Android is the largest learning client, with fragmented versions; Desktop has almost no learners.

## Goals / Non-Goals

**Goals:** a coherent learn → apply → see growth → next loop, built from existing systems. A truthful collection and mission that reflect evidence, not effort. A test whose primary and knowledge outcomes are valid at the real traffic level, with confirmed paid Pro conversion as the business outcome. The intended chain is useful learning → credible visible progress → desire to continue → purchase of Pro's existing value; engagement and commercial uplift must each be measured, not assumed.

**Non-goals:** a new XP or currency economy, mission map, social feature, reminder rewrite or SRS; proving boredom before acting; isolating each component's effect; Desktop or bot-chat treatment; a list or inventory page for the collection in v1.

## Changes from the 2026-11-28 revision

| Area | Before | Now | Reason |
| --- | --- | --- | --- |
| Platforms | All clients incl. paired Desktop under a freeze exception and bot | Mini App + PWA (shared page) and Android; Desktop and bot chat keep base | Desktop has almost no learners and is frozen. Both desktops stay unchanged, so their parity holds. |
| Enrollment | First eligible foreground on any client; old clients diluted ITT | First authenticated course request from a client declaring `learning_loop_v1`, in both arms | Many Android installs are on old versions. A symmetric rule decided before assignment keeps randomization valid and stops dilution. |
| Primary analysis | Separate new/existing superiority tests (Holm) | One stratified primary with pre-period adjustment; per-cohort harm guardrails | Splitting sparse cohorts and multiplicity reduce precision; exact power awaits calibration. Guardrails prevent a pooled gain hiding cohort harm. |
| Stop | Separate monotonic lease (15/30/60 s) | The per-item receipt is the lease | One authority; ≤15 s cache age + <45 s request-to-start = ≤60 s, including response delay. |
| Result | Objective evidence + one next action | + mission can-do, collection delta, next-part question, all in existing slots | Owner-requested mechanisms, built without a new screen. |
| Social | Not addressed | Equal in both arms; evaluated separately | Unmeasured, absent on PWA, interference risk. |

## Decisions

### D1. Two experiential families (retained)

| Family | Experience | Reuse / new work |
| --- | --- | --- |
| Scene with role takeover | Two characters exchange short voiced turns from a real part dialogue. At one pause the learner predicts or supplies the next reply, or takes a role, then the scene continues. | Existing dialogues, listening, cloze, builders, pronunciation. New: turn orchestration, pause/reveal, role state. |
| Practical mission | A real-life goal from the part (order, ask, introduce). The learner builds the needed utterance before seeing a model; find/repair/reapply can finish the same goal. | Existing grammar/mistake validators and response controls. New: goal framing and application feedback. Its first unaided result is the evidence for D6. |

Choice, translation and tile builders are response modes, not new formats. Reuse curated pictures. Open speech stays optional formative work under current quotas.

One compiler builds both families and the D6/D7 sidecar from source words, grammar, dialogues and P3-resolved meanings. It pins track/level/part/source-ref/objective/version/digest. Original Chinese, JSON, graded keys and material refs stay immutable. Turns must be contiguous or agent-verified coherent. Missing or ambiguous material falls back to an existing objective task and records the reason. Agent QA owns Chinese and UZ/RU/TJ under the content QA policy; no live generation becomes a key.

### D2. One budgeted planner (retained)

Extend `course_lesson_plan_service`. Mandatory teaching, grammar, dialogue, objectives, repair, exit checks and order stay. Treatment uses only legal optional slots: one in short sessions, two in longer ones, counting picture/adaptive/audio cost. When a legal slot exists, one retrieval opportunity is kept before novelty, because short travel/communication profiles currently drop most `retention_review` cards ([evidence §3](evidence.md#3-reproducible-queue-findings)). Choice uses goal/focus weights, verified weakness and recent **shown** family history (six sessions/30 days, at most 24 facts), with receipt-seeded ties. No legal slot means the base core path, reported as coverage.

### D3. Bounded media (retained)

Extend `tts_service` with two allowlisted speaker presets on the current provider, and speaker-aware cache keys that leave existing word-audio lookups unchanged. Prepare only upcoming unique lines, outside first-card readiness, with existing concurrency, circuit and fallback. Playback needs a gesture and stops on navigation, background or account switch. Mic, network, provider or quota failure gives an unscored text path. No Live Voice session, new provider or DB connection held across provider IO.

### D4. Assignment, one neutral receipt, receipt as the lease

**Assignment:** one immutable row in `CourseMiniAppEvent`, unique `(user_id, event_name, dedupe_key)`, server-only experiment/version key and nonnull canonical owner. It is written in the owning transaction and committed before any treatment. The first creation is locked; on conflict the winner is reread. Arm, cohort, seed and version never change; invalid or conflicting evidence disables treatment and is reported, never re-rolled. Account purge deletes it (tested explicitly, since the FK is SET NULL).

**One neutral receipt table:** owner, opaque UUID, purpose, immutable source/question/rubric snapshot, locale/capability, first-response and help state, `start_by`, timestamps and expiry. Existing stores cannot take this role: `CourseAttempt` needs a legacy lesson FK, practice is HSK 2.0/Smart-gated, adaptive is review-only with 14-day cleanup. The receipt is not progress, an allowance reservation or a synchronized course cursor; existing resume stays.

**Receipt as lease.** Keep receipt evidence for 90 days, but give each *unstarted treatment item* a separate short start window. The client captures monotonic `request_sent_at` immediately before its just-in-time receipt request (at most one item ahead); receipt delivery never resets this clock. Issuance checks committed arm and `ab` mode using a config sample whose age is ≤15 s at the authorization decision, plus auth/access/sequence. No stale-while-revalidate or cache-age reset on worker restart. The client checks `now - request_sent_at < 45 s` immediately before first display; reject delayed responses and any receipt not bound to that exact outstanding request. Server `start_by` is at most authorization time +45 s as an additional bound, not a 90-day start permission. Neither prefetch nor replay renews it.

Stop is measured from the authoritative OFF/veto commit `t_stop`. A stale positive authorization can occur only before `t_stop +15 s`; its request was sent no later than authorization. Thus `t_start < t_request +45 s ≤ t_stop +60 s`. Starting a timer at response arrival would break this proof (the old rule allowed 15+60 s plus network delay). Known offline, background/suspend/restore, process or monotonic-clock reset invalidates unstarted permission and requires a fresh authenticated request. A link loss not yet detected cannot be instantly revoked; the original short deadline still applies. An item already on screen may finish and its accepted result remains valid. No polling loop, new lease store or per-card config SQL.
Grading is purpose-bound. Formative items may use performance 2.11's local feedback with server regrade. Common unaided probes and any receipt used for verified collection/mission claims withhold keys and answer-bearing text from payload, DOM, bundles, prefetch, cache and outbox until an accepted first response or a recorded reveal. Reveal is recorded before content returns; only a first accepted answer before reveal counts as unaided. Key-exposed formative local feedback remains practice and never proves a positive verified claim. Receipts expire after 90 days through existing bounded cleanup; delayed probes get their own receipt.

### D5. Personal knowledge collection (read-only evidence projection)

Existing mastery is keyed by `(user, skill, zh)`, with **recognition and pronunciation independent**. Never take a maximum box across skills. Listening, tiles and independent text production retain their own task modes in receipt evidence; do not extend the SRS schema or claim one mode proves another.

| State | Required evidence | Meaning shown |
| --- | --- | --- |
| Met | Word in an admitted, server-confirmed completed part, or a historical practice row | Exposure/practice recorded, not learned or recalled |
| Verified task success | Owned server-graded first unaided receipt answer, with source, skill/mode and accepted time | What was demonstrated in this task/mode, with date |
| Verified delayed recall | Two eligible same-word, same-skill/mode successes, the second on an unseen equivalent item ≥24 elapsed hours later, no help/model before either first answer | Recalled in that skill/mode at the shown time, not permanent mastery |
| Due for review (orthogonal) | Existing same-skill `due_on` ≤ learner-local today | Review scheduled; never forgotten, fading or a loss of earned evidence |

Legacy `box`, counters and last timestamp cannot establish unaided or elapsed-time evidence: drills trust client correctness and local calendar days are not 24 elapsed hours. Do not backfill verified recall/strong labels from them. No generic "strong" tier in v1. A verified failure is limited to that dated task/skill; no clock-driven loss or cross-skill demotion. Show the latest assessed outcome/date; an old success must not hide a later assessed difficulty. Unassessed pronunciation is unknown, even when recognition succeeds; optional unscored speech produces no positive proficiency claim.

Reuse the D6 deduped passive `CourseMiniAppEvent` evidence pattern for minimal server-confirmed word/skill/mode/time/verdict provenance needed after receipt expiry (owner purge, no answers or transcripts). This is not a new mastery store or scheduler. Existing `apply_results` may receive server verdicts for the supported recognition/pronunciation skill only, with scheduling unchanged. Mistakes are negative practice evidence, not proof of positive mastery. No new table beyond the already planned neutral receipt.

Existing result tile shows this part's new exposure and verified same-skill recall, separately labelled; Profile shows the same bounded scope and an existing drill action "Review due words". Missing positive evidence means "not assessed", not zero knowledge. A unique exposure total may dedupe words, but verified skill totals must not be added as a number of words learned. Earlier-band counts require complete confirmed history, otherwise label current-band scope. No historical growth delta without a comparable earlier snapshot. Counts remain treatment-only feedback, never A/B knowledge outcomes.

*Owner idea, checked:* recognising a word and saying it are different abilities, as the existing schema already states. Due dates prompt useful practice, but do not measure forgetting. Historical results cannot support a verified claim merely because that claim is excluded from the experiment report.

### D6. Personal mission (new, from existing content)

The D1 compiler emits a per-part `can_do` sidecar: a short communicative statement drawn from the part subtitle without grammar jargon, the part's scene label and one dialogue line (zh, pinyin, translation) in UZ/RU/TJ. Missing or unclear source gives no mission line, and the existing value-first topic shows instead.

Each sidecar binds the actual source refs, objective, response mode, rubric and content version to the mission task. If the task is omitted by budget/access/fallback, the result must not claim the promised ability. The existing onboarding goal sets the emphasis; no new goal step:

- `hsk_exam`: current-level coverage, i.e. verified same-skill recalled words of this level against its existing word list, with assessed coverage, plus this part's can-do.
- `daily_communication`, `travel`, `work_china`, `study_china`: "tasks demonstrated", with their response mode and date, i.e. evidence-backed can-dos, plus this part's can-do.

A can-do reads *practised* only if its mapped task was actually practised, and *demonstrated in this task/mode* only after a first unaided mission success on its receipt. Choice/tiles never prove spontaneous speaking; assisted repair is practice, not first unaided demonstration. Completion alone shows the topic studied, not a performed ability. One successful task does not establish general real-world competence. Demonstration is stored durably as one deduped passive `CourseMiniAppEvent` per account, can-do, response mode and version (purged with the account), because receipts expire.

*Owner idea, checked:* a performed can-do is a plausible relevance signal, not a proven strongest motivator for these learners; self-declared ability can overstate evidence. Can-do statements are tied to performed evidence, as in the NCSSFL-ACTFL practice of attaching evidence to "I can" statements.

### D7. Curiosity (new, at existing hand-offs)

- **Next-part question.** The compiler also emits `next_question`: the next part's can-do phrased as a question in the learner's language ("Next: how do you ask the price?"), never containing the answer. Publish it only if the actual next admitted part/version teaches the mapped objective and includes its matching application opportunity under the real budget/access rules. A semantic QA check must follow promise → teaching → task → rubric; a token keyword match is insufficient. Revalidate on open after level/content/plan changes; if that chain fails, use the next part title. It appears as the sub-label of the existing continue action and on the existing next-part sheet. Missing data falls back to the next part's title.
- **Prediction pause.** The D1 scene pause asks the learner to predict the reply before reveal. This is an information gap inside the lesson, not a separate feature.
- **Not in v1:** new reminder copy (Smart reminders own their own experiment and ledger, and equal reminders keep the contrast clean), more random rewards (the reward chest already exists; more extrinsic randomness adds no knowledge), streak-loss pressure or fake scarcity.

*Owner idea, checked:* a teaser cannot rescue a lesson that feels the same as the last one. Relevance and fulfilled promises are product requirements and hypotheses to test, with question → teaching → task checks (D1/D7).

### D8. One result, existing slots, one primary action

Treatment reuses the confirmed-result layout (`course-v3.html` result view; Android lesson celebration):

1. Existing headline and character.
2. Mission card in the value-first topic slot: can-do, example line, status (D6), and the goal emphasis line.
3. Reward tiles: XP and accuracy unchanged. The time tile becomes the collection tile (D5).
4. Existing verified correction (value-first), unchanged.
5. One primary action, the existing continue, with the next-part question as its sub-label (D7).

There is no new modal, notification or second CTA. Due-word review lives on Profile. The optional satisfaction question (same trigger, scale and cap in both arms) uses existing feedback surfaces. Celebration uses only server-confirmed success and honors mute, reduced motion and accessibility. Copy is authored in canonical UZ/RU/TJ catalogs. Implementation uses the `hsk-ai-ui` skill.

### D9. Platforms and capability-gated enrollment

- **Treatment renderers:** `course-v3.html` (Telegram Mini App and learner PWA share it) and Android Direct/Play (Parser/Repository/ViewModel/Compose/audio; Play payment differences preserved).
- **Base path:** macOS/Windows Desktop, bot chat lessons, Android builds without the capability, and any surface lacking a renderer.
- **Enrollment:** a capable client sends `learning_loop_v1` in its existing authenticated course requests. T0 is the committed `ab` activation time. Only the first such request at/after T0 while mode is `ab` writes `ab_enrolled_at` and the production assignment atomically, regardless of arm. All outcome windows and the 28-day pre-period anchor to that timestamp. Shadow observations are never enrollment. Afterwards the arm sticks (ITT). A later request from an incapable client gets base and records fallback.
- **Shadow boundary:** use disposable deterministic arm previews tagged `shadow_seen_at`, never the production assignment key, cohort, enrollment timestamp or ITT denominator. Previously shadow-seen accounts enroll afresh under the same post-T0 rule; late first delivery never resets enrollment. OFF/restart retain existing A/B membership, and do not enroll new members.
- **Validity:** capability is known before assignment and applies identically to both arms, so it selects the population and does not bias the contrast. The estimate generalizes to learners on capable clients; this limit is reported.

### D10. Outcomes

| Measure | Definition |
| --- | --- |
| **Primary: qualified learning days** | Distinct elapsed 24 h buckets with a qualifying outcome in `[24,192)` h after enrollment, 0–7. Qualifying sources are pinned at T0 and identical in both arms: server-recorded `course_xp_events` activity types for real study (currently `lesson`, `section`, `chapter`, `book_lesson`, `mistake_review`, `training`, `test`, `voice`, `challenge`). Bonus-only types (`reward_chest`, `challenge_win`, `challenge_tie`) are excluded. Server acceptance time only. |
| Not qualifying | App opens, passive events, common probes, treatment-only receipts, collection or mission views. |
| Week-2 days | Same rule in `[192,360)` h, secondary, to see whether any effect fades after novelty. |
| D1/D7/D14 | Same sources, windows `[24,48)`, `[168,192)`, `[336,360)`; app-open return reported separately. |
| Application | First unaided common objective on equal probes in both arms: eligible/offered/shown/responded/helped/unscored, by response mode. Recognition, tiles, text and speech are not pooled as production. |
| Recall | Unseen equivalent probes at 24–48 h and 6–8 d after the objective: all-assigned demonstrated success, responder accuracy, worst/best missing bounds. Nonreturn is not forgetting. |
| Paid Pro conversion (prespecified secondary business outcome) | Among accounts eligible for a first Pro purchase under existing policy at `ab_enrolled_at`, count a first real approved paid Pro subscription in `[0,168)` elapsed hours after enrollment, once per canonical account. Freeze eligibility and prior-payment/trial status before treatment, including refunded/charged-back prior purchases as prior-paid; never condition the denominator on later result, paywall or checkout exposure. Use original verified approval/grant time (never submission time) and canonical payment ownership; exclude prior-paid renewals, pending/failed payments, free trials/grants and one-time course unlocks. Show refunds/chargebacks separately, immature windows and unsupported ownership/history as unknown. |
| Completion, satisfaction, guardrails | As in the previous revision: original confirmed progression; optional equal satisfaction with prompt denominators; protected source/score/access/reward equivalence, save/error/latency/fallback/cost. |

Common probes replace one legal optional opportunity with the **same** reviewed assessment in both arms. The contrast is therefore "existing + probes" versus "loop + probes", stated as such. Collection counts, XP and streak are never knowledge outcomes. Existing PWA/Android checkout attempt funnels diagnose opened → selected → invoice → verified paid drop-off; their attempt denominators are not this experiment's account-level purchase denominator. Purchases via another supported surface count when canonical ownership and timing are verified; missing attempt links do not erase a verified payment. Do not silently drop unsupported records or equate unknown coverage with no purchase. Existing paid/trial accounts remain in the learning ITT; trial status is a frozen business subgroup, while renewals are not first-purchase conversion. Play remains consumption-only under current policy.

### D11. Calibration and analysis

- **Estimator.** ITT difference in mean qualified learning days, stratified by cohort (new = canonical `created_at` ≥ T0, else existing). Adjusted with the same metric over the 28 days before enrollment (CUPED; 0 when absent). Two-sided α = .05, one primary.
- **Per-cohort harm.** Report each cohort's effect and CI. Preregistered non-inferiority margins on qualified days, completion and application per cohort; a breach blocks shipping to that cohort.
- **Feasibility gate.** Before substantial implementation, run existing-data checks and the sensitivity calculation in evidence §10; missing variance/capability data blocks a claim of calibrated power, not these cheap checks. Before activation, measure baseline mean/variance (with the covariate), eligible capable arrivals per week and delivery fraction under the pinned definitions. Compute the MDE over the maximum horizon (≥ two weekly cycles of enrollment plus D14 maturation and 48 h reconciliation). Use 80% target power and no assumed CUPED gain until measured; DAU is not independent enrollment and repeated weekly accounts are deduped. If the MDE exceeds the owner's meaningful effect, the owner decides **before** launch between running a labelled harm-and-direction test (decision weighted on knowledge evidence and guardrails) or not running it. No extension until significance, no efficacy peeking; safety monitoring is continuous.
- **Integrity.** SRM p < .001 → investigate, no win. Report assignment, delivery and exposure by arm. Values stay `UNCALIBRATED` until measured. Aggregate snapshots never substitute for the per-account baseline.
- **Commercial inference.** Before launch, measure first-purchase baseline/coverage and conversion MDE separately in task 1.2; the learning-days power calculation does not establish payment power. Report absolute conversion difference with CI, mature eligible account denominators and pre-existing trial/sales-arm balance. The commercial outcome is prespecified secondary, not another primary or a new experiment. Sparse purchases mean inconclusive, never a lift claim from more Pro clicks or study days.
- **Decision.** Benefit needs a meaningful primary gain with its CI, application/recall non-inferior with adequate coverage, and no guardrail breach. Missing, biased or underpowered data means inconclusive. Report learning success and commercial success separately; the combined owner goal requires evidence for both. Conversion uplift cannot compensate for worse learning/access or a refund/chargeback breach, and learning benefit alone does not establish a Pro conversion win.

### D12. Healthy competition — next priority, equal in this experiment

Facts: rankings use weekly XP; league labels use lifetime XP thresholds, not a proved historical promotion ladder. Async ten-question duels use each player's completed plus current part, have 6/24/12 XP for complete/win/tie, 15-minute challenger cooldown and bot notifications; wrong answers enter Mistakes. Mini App and Android support them, PWA hides actions. Challenge rows persist status, participants, winner and timestamps; XP writers provide completion/reward facts. Dedicated impression/invite-seen/result-seen metrics and a competition report are missing. Low traffic alone proves neither failure nor a simultaneous-matchmaking bottleneck for asynchronous play.

Keep these features **identical in both arms**, including questions, rewards and eligibility; invites can cross arms. Healthy competition remains the next product priority, selected by a bounded existing-data read in task 1.2, not a new social system here:

- In a fixed mature 28-day window, ranking/league active-account and XP distributions, available rank/league movement and subsequent learning; current snapshots cannot recover historical rank views or movements.
- Duel invitations, unique inviters/invitees, acceptance, rejection, each-player and both-player completion, response delay and pending age. Query full tables, not the 20-row UI list. Participant share uses observed active accounts on duel-capable surfaces; impression-based participation is unavailable.
- Repeat participation and repeat same-pair duels within seven days, deduped by canonical account/unordered pair with mature windows.
- Win/loss/tie cohorts indexed at `max(challenger_completed_at, opponent_completed_at)` when both finish. Subsequent lesson/practice activity at 24 h/seven days excludes automatic duel awards and compares with the pre-period; handle repeated accounts/pairs and incomplete follow-up. Result-seen time is absent, so these are post-resolution associations, not reactions to seeing a win/loss or causal effects.

The private archive coverage audit found none of these competition metrics; their values stay **unavailable**, not zero. Self-selection and baseline engagement prevent causal ranking/duel conclusions. The later competition decision uses this evidence and an interference-aware design; no feature wish list or mandatory competition addition to `learning_loop_v1`.

### D13. Concurrent experiments

`sales_value_v1` (HSK1 part 3 bridge) and Smart recovery use independent seeds, so they are orthogonal. Learning treatment never changes the sales bridge, offers, prices or reminders. When the sales bridge triggers, the existing order holds: learning result, then bridge. HSK1 part 3 enrollees are reported by sales arm as a balance check; use that pre-existing assignment when interpreting the commercial outcome without selecting only learners who saw the bridge. Preserve the historical `sales_value_v1` cohort and assignment-based metrics, and the value-first plan's separately defined exposure-based metric; do not relabel either as this enrollment-based ITT secondary. Any conversion increase estimates the loop's total effect under the unchanged sales policy, not proof that perceived progress specifically mediated purchase. No new sales pressure, prices, limits, CTA or reminder policy is part of this clarification.

### D14. Reporting, privacy and stop

Complete the authenticated chain: fact → canonical receipt/event → deduped storage → typed full aggregate → existing Admin experiment disclosure/export → coverage registry and runtime-chain test. Use bounded indexed SQL or daily sufficient aggregates for full denominators, not 5,000-row detail. No answers, audio, transcripts, tokens or URLs in telemetry or docs. Remove the affected recorder's raw `heard` text from `clog`/clientlog. Anonymous `pwa_launch` and the QA profiler stay unchanged and unjoined.

Modes `off | shadow | ab`, immutable revision and an emergency veto use the existing signed Admin settings action with one contextual action. Shadow records disposable arm previews only (D9), without production assignment/enrollment, learner exposure, rewards or SRS writes. `shadow_seen_at`, T0, `ab_enrolled_at`, delivery and exposure are distinct fields; no promotion/backdating of shadow observations. Stop behavior is D4. OFF preserves accepted results, resume, assignment and schema without duplicate XP or destructive downgrade.

### D15. Shared performance work (retained)

Performance's [checklist](../perf-pwa-android-backend/tasks.md) owns entry/loading, Back/resume/cleanup, formative local grading (2.11), save/result latency (2.7) and timing acceptance. This change consumes whatever is on main at implementation start, adds scene/mission cases to the same fixtures and does not edit that plan or branch. Both arms share the same pinned performance and recording versions; a material common release mid-test is versioned explicitly. [Evidence §9](evidence.md#9-performance-branch-compatibility-snapshot-2026-11-28) keeps the historical branch snapshot.

## Risks / Trade-offs

- [Traffic too low for a small effect] → CUPED, stratification, one primary, capability-gated enrollment, and the feasibility gate decided before launch; no invented MDE.
- [Collection overclaims or is sparse] → exposure labelled "met", positive labels require dated server-confirmed same-skill evidence, sparse coverage shown as such, never used as an outcome.
- [Mission copy mistranslates or overpromises] → compiled from reviewed source, agent QA, *practised* vs *demonstrated* status, fallback to existing topic.
- [Teaser without substance] → promise bound to actual next-part teaching/task/rubric and eligible composition, otherwise title fallback.
- [Interference with sales/Smart experiments or duels] → orthogonal seeds, unchanged policies, stratified balance checks.
- [Capability gating narrows generalization] → stated limit; Desktop/bot remain base by design.
- [Probes change learning in both arms] → equal burden, explicit contrast label, excluded from the primary.
- [Android adoption is slow] → enrollment waits for capable builds; delivery fraction is reported; release timing is part of the protocol.

## Migration Plan

1. Complete existing-data baseline, competition coverage and power checks first (tasks 1.1–1.2); record unavailable inputs and the feasible decision. Only after separately authorized implementation, re-fetch main, consume landed performance contracts, then add the neutral-receipt migration (with purge/retention/bootstrap/head guards; populated downgrade refuses data loss) and the assignment/mode/veto code, all OFF.
2. Generate and QA the content/can-do sidecar; land planner, media, renderers, result composition and collection projection behind the flag; release Android with the capability.
3. Run operational shadow without production enrollment. Refine capability/receipt-loss estimates, reconfirm the earlier feasibility decision and freeze the private preregistration before committing T0 and enabling A/B.
4. Enable `ab` once; evaluate at the fixed horizon. No automatic 100 % rollout.

Rollback: set mode `off` → all accounts get the base path within the D4 bound. Assignment, receipts and evidence stay; schema is not downgraded while populated.
