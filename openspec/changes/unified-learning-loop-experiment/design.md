# Design

## Context

[Proposal](proposal.md) states scope; [evidence](evidence.md) holds source paths, aggregate magnitudes, research and gaps. Runtime baseline is main `62917566` (2026-12-01). Decisions from the 2026-11-28 revision stay in force unless the table below changes them.

What exists today (details in [evidence §4](evidence.md#4-four-mechanisms-on-current-main)):

- **Knowledge.** Learners see XP, streak, league, completed parts, mistake count and accuracy. `course_word_mastery` already schedules words on a 0/1/3/7/21-day ladder, but learners never see it and it is filled only by drills and the adaptive path.
- **Mission.** Onboarding stores a goal and daily minutes, and the planner weights skills by goal. Every admitted part has a UZ/RU/TJ subtitle, and 743 of 746 have scene dialogues. A real can-do card (`outcome.can_do`, `next_outcome_preview`) exists only for HSK1 part 3 inside the sales experiment.
- **Curiosity.** After a part the learner gets the next-part sheet, streak screen, reward chest (5/10/20 XP) and rank-up. Nothing frames the next part as a question worth answering.
- **Social.** There is a weekly XP league, a rivalry bar, referrals and async ten-question duels against learners from the league. Duels exist only in the Mini App and Android, never expire and have no analytics.
- **Traffic.** Daily active learners number in the tens and new learners in the tens per month. Android is the largest learning client, with fragmented versions; Desktop has almost no learners.

## Goals / Non-Goals

**Goals:** a coherent learn → apply → see growth → next loop, built from existing systems. A truthful collection and mission that reflect evidence, not effort. A test whose primary and knowledge outcomes are valid at the real traffic level.

**Non-goals:** a new XP or currency economy, mission map, social feature, reminder rewrite or SRS; proving boredom before acting; isolating each component's effect; Desktop or bot-chat treatment; a list or inventory page for the collection in v1.

## Changes from the 2026-11-28 revision

| Area | Before | Now | Reason |
| --- | --- | --- | --- |
| Platforms | All clients incl. paired Desktop under a freeze exception and bot | Mini App + PWA (shared page) and Android; Desktop and bot chat keep base | Desktop has almost no learners and is frozen. Both desktops stay unchanged, so their parity holds. |
| Enrollment | First eligible foreground on any client; old clients diluted ITT | First authenticated course request from a client declaring `learning_loop_v1`, in both arms | Many Android installs are on old versions. A symmetric rule decided before assignment keeps randomization valid and stops dilution. |
| Primary analysis | Separate new/existing superiority tests (Holm) | One stratified primary with pre-period adjustment; per-cohort harm guardrails | Traffic cannot power two primaries. Guardrails still stop one cohort hiding harm to the other. |
| Stop | Separate monotonic lease (15/30/60 s) | The per-item receipt is the lease | One authority, less code, same ≤60 s online bound. |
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

**Receipt as lease.** A treatment item renders only with a server receipt fetched just in time (one item ahead, like current prefetch). Issuance checks the committed arm, live mode (config cache ≤15 s) and existing auth/access/sequence. A client may start an item only within 60 s of receiving its receipt, measured on a monotonic clock. After a stop, no new treatment item starts online within 60 s, and offline clients cannot start one at all. An item already on screen may finish. There is no separate lease, polling loop or per-card config SQL.

Grading is purpose-bound. Formative items may use performance 2.11's local feedback with server regrade. Common unaided probes withhold keys and answer-bearing text from payload, DOM, bundles, prefetch, cache and outbox until an accepted first response or a recorded reveal. Reveal is recorded before content returns; only a first accepted answer before reveal counts as unaided. Receipts expire after 90 days through existing bounded cleanup; delayed probes get their own receipt.

### D5. Personal knowledge collection (new, read-only projection)

Per word (lexicon-valid `zh` from admitted parts), using the maximum box across existing skills:

| Tier | Rule | Meaning shown |
| --- | --- | --- |
| Met | Word is in `active_words` of a server-confirmed completed part, or has any mastery row | "met in lessons" — exposure, never "learned" |
| Recalled | box ≥ 2: answered correctly at a due review at least a day after an earlier correct answer | "remembered" |
| Strong | box = 4: survived the 7-day interval | "strong" |
| Fading | box ≥ 1 and `due_on` ≤ learner-local today | "fading — refresh" |

Sources are existing `course_word_mastery`, server-confirmed completion records and mistakes. No new table, counter column or currency. Existing drill writes rely on client-reported correctness, so the collection is learner-facing formative feedback, **never an experiment outcome**. In treatment, retrieval items graded through receipts write server verdicts through the existing `apply_results` rule (`schedule_box` unchanged). If completion history for earlier bands cannot be shown complete across clients, "met" counts only the current band's completed parts and says so; history is never inferred.

Learners see: one result tile "+N new · M remembered" for this part, and on the existing Profile stats, met/remembered/strong counts plus "Refresh N fading words". That action opens the existing word drill under its current access rules. First view includes words already met, so progress does not start from zero, but the label stays "met". Control sees none of this.

*Owner idea, checked:* a raw "words learned" counter would overclaim and teach learners to chase a number. Evidence tiers plus fading keep the count honest and give a real reason to return: spaced retrieval of words that are due.

### D6. Personal mission (new, from existing content)

The D1 compiler emits a per-part `can_do` sidecar: a short communicative statement drawn from the part subtitle without grammar jargon, the part's scene label and one dialogue line (zh, pinyin, translation) in UZ/RU/TJ. Missing or unclear source gives no mission line, and the existing value-first topic shows instead.

The existing onboarding goal sets the emphasis; no new goal step:

- `hsk_exam`: current-level coverage, i.e. remembered words of this level against the level's existing word list, plus this part's can-do.
- `daily_communication`, `travel`, `work_china`, `study_china`: "situations you can handle", i.e. demonstrated can-dos, plus this part's can-do.

A can-do reads *practised* after part completion and *demonstrated* only after a first unaided mission success on its receipt. Demonstration is stored durably as one deduped passive `CourseMiniAppEvent` per account and can-do (purged with the account), because receipts expire.

*Owner idea, checked:* showing what the learner can do is the strongest relevance signal for adults, but self-declared ability inflates. Can-do statements are tied to performed evidence, as in the NCSSFL-ACTFL practice of attaching evidence to "I can" statements.

### D7. Curiosity (new, at existing hand-offs)

- **Next-part question.** The compiler also emits `next_question`: the next part's can-do phrased as a question in the learner's language ("Next: how do you ask the price?"), never containing the answer. It appears as the sub-label of the existing continue action and on the existing next-part sheet. Missing data falls back to the next part's title.
- **Prediction pause.** The D1 scene pause asks the learner to predict the reply before reveal. This is an information gap inside the lesson, not a separate feature.
- **Not in v1:** new reminder copy (Smart reminders own their own experiment and ledger, and equal reminders keep the contrast clean), more random rewards (the reward chest already exists; more extrinsic randomness adds no knowledge), streak-loss pressure or fake scarcity.

*Owner idea, checked:* a teaser cannot rescue a lesson that feels the same as the last one. It works only when the next part is relevant to the learner's goal, which is why the question comes from the goal-aware can-do and the lesson itself changes (D1).

### D8. One result, existing slots, one primary action

Treatment reuses the confirmed-result layout (`course-v3.html` result view; Android lesson celebration):

1. Existing headline and character.
2. Mission card in the value-first topic slot: can-do, example line, status (D6), and the goal emphasis line.
3. Reward tiles: XP and accuracy unchanged. The time tile becomes the collection tile (D5).
4. Existing verified correction (value-first), unchanged.
5. One primary action, the existing continue, with the next-part question as its sub-label (D7).

There is no new modal, notification or second CTA. Fading refresh lives on Profile. The optional satisfaction question (same trigger, scale and cap in both arms) uses existing feedback surfaces. Celebration uses only server-confirmed success and honors mute, reduced motion and accessibility. Copy is authored in canonical UZ/RU/TJ catalogs. Implementation uses the `hsk-ai-ui` skill.

### D9. Platforms and capability-gated enrollment

- **Treatment renderers:** `course-v3.html` (Telegram Mini App and learner PWA share it) and Android Direct/Play (Parser/Repository/ViewModel/Compose/audio; Play payment differences preserved).
- **Base path:** macOS/Windows Desktop, bot chat lessons, Android builds without the capability, and any surface lacking a renderer.
- **Enrollment:** a capable client sends `learning_loop_v1` in its existing authenticated course requests. The first such request after T0 enrolls the canonical account, regardless of arm. Afterwards the arm sticks (ITT). A later request from an incapable client gets base and records fallback.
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
| Completion, satisfaction, guardrails | As in the previous revision: original confirmed progression; optional equal satisfaction with prompt denominators; protected source/score/access/reward equivalence, save/error/latency/fallback/cost. |

Common probes replace one legal optional opportunity with the **same** reviewed assessment in both arms. The contrast is therefore "existing + probes" versus "loop + probes", stated as such. Collection counts, XP and streak are never knowledge outcomes.

### D11. Calibration and analysis

- **Estimator.** ITT difference in mean qualified learning days, stratified by cohort (new = canonical `created_at` ≥ T0, else existing). Adjusted with the same metric over the 28 days before enrollment (CUPED; 0 when absent). Two-sided α = .05, one primary.
- **Per-cohort harm.** Report each cohort's effect and CI. Preregistered non-inferiority margins on qualified days, completion and application per cohort; a breach blocks shipping to that cohort.
- **Feasibility gate.** Before activation, measure baseline mean/variance (with the covariate), eligible capable arrivals per week and delivery fraction under the pinned definitions. Compute the MDE over the maximum horizon (≥ two weekly cycles of enrollment plus D14 maturation and 48 h reconciliation). If the MDE exceeds the owner's meaningful effect, the owner decides **before** launch between running a labelled harm-and-direction test (decision weighted on knowledge evidence and guardrails) or not running it. No extension until significance, no efficacy peeking; safety monitoring is continuous.
- **Integrity.** SRM p < .001 → investigate, no win. Report assignment, delivery and exposure by arm. Values stay `UNCALIBRATED` until measured. Aggregate snapshots never substitute for the per-account baseline.
- **Decision.** Benefit needs a meaningful primary gain with its CI, application/recall non-inferior with adequate coverage, and no guardrail breach. Missing, biased or underpowered data means inconclusive.

### D12. Social connection — evaluated separately, not in v1

Facts: league and rivalry bar are XP-based. Duels are asynchronous, ten mock questions from the player's own completed parts, 6/24/12 XP for complete/win/tie, 15-minute cooldown, a bot notification, wrong answers to Mistakes. They exist on Mini App and Android only (hidden on PWA), challenges never expire, and no report measures them.

Decision: social features stay **identical in both arms**. Treatment must not change duel content, rewards or eligibility, because invites cross arms (interference). The plan adds a privacy-safe descriptive read of existing rows (task 1.4). Based on it, a later separate change may consider:

- duels drawn from both players' fading words (social plus retrieval);
- expiry of stale challenges;
- PWA availability;
- a cooperative weekly goal, once enough mutually connected learners exist.

Any such change needs an interference-aware design. Duolingo reports friend effects as correlations, and gamification research favours competition combined with collaboration, so neither justifies adding social here.

### D13. Concurrent experiments

`sales_value_v1` (HSK1 part 3 bridge) and Smart recovery use independent seeds, so they are orthogonal. Learning treatment never changes the sales bridge, offers, prices or reminders. When the sales bridge triggers, the existing order holds: learning result, then bridge. HSK1 part 3 enrollees are reported by sales arm as a balance check.

### D14. Reporting, privacy and stop

Complete the authenticated chain: fact → canonical receipt/event → deduped storage → typed full aggregate → existing Admin experiment disclosure/export → coverage registry and runtime-chain test. Use bounded indexed SQL or daily sufficient aggregates for full denominators, not 5,000-row detail. No answers, audio, transcripts, tokens or URLs in telemetry or docs. Remove the affected recorder's raw `heard` text from `clog`/clientlog. Anonymous `pwa_launch` and the QA profiler stay unchanged and unjoined.

Modes `off | shadow | ab`, immutable revision and an emergency veto use the existing signed Admin settings action with one contextual action. Shadow assigns and logs without learner exposure, rewards or SRS writes. Stop behavior is D4. OFF preserves accepted results, resume, assignment and schema without duplicate XP or destructive downgrade.

### D15. Shared performance work (retained)

Performance's [checklist](../perf-pwa-android-backend/tasks.md) owns entry/loading, Back/resume/cleanup, formative local grading (2.11), save/result latency (2.7) and timing acceptance. This change consumes whatever is on main at implementation start, adds scene/mission cases to the same fixtures and does not edit that plan or branch. Both arms share the same pinned performance and recording versions; a material common release mid-test is versioned explicitly. [Evidence §9](evidence.md#9-performance-branch-compatibility-snapshot-2026-11-28) keeps the historical branch snapshot.

## Risks / Trade-offs

- [Traffic too low for a small effect] → CUPED, stratification, one primary, capability-gated enrollment, and the feasibility gate decided before launch; no invented MDE.
- [Collection overclaims or is sparse] → exposure labelled "met", recall tiers require spaced evidence, sparse coverage shown as such, never used as an outcome.
- [Mission copy mistranslates or overpromises] → compiled from reviewed source, agent QA, *practised* vs *demonstrated* status, fallback to existing topic.
- [Teaser without substance] → question drawn from the actual next part and the learner's goal; lesson experience itself changes.
- [Interference with sales/Smart experiments or duels] → orthogonal seeds, unchanged policies, stratified balance checks.
- [Capability gating narrows generalization] → stated limit; Desktop/bot remain base by design.
- [Probes change learning in both arms] → equal burden, explicit contrast label, excluded from the primary.
- [Android adoption is slow] → enrollment waits for capable builds; delivery fraction is reported; release timing is part of the protocol.

## Migration Plan

1. Re-fetch main, consume landed performance contracts, then add the neutral-receipt migration (with purge/retention/bootstrap/head guards; populated downgrade refuses data loss) and the assignment/mode/veto code, all OFF.
2. Generate and QA the content/can-do sidecar; land planner, media, renderers, result composition and collection projection behind the flag; release Android with the capability.
3. Run shadow mode, collect the passive baseline, freeze the private preregistration and pass the feasibility gate.
4. Enable `ab` once; evaluate at the fixed horizon. No automatic 100 % rollout.

Rollback: set mode `off` → all accounts get the base path within the D4 bound. Assignment, receipts and evidence stay; schema is not downgraded while populated.
