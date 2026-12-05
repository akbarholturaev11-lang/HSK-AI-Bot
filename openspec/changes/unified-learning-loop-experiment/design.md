# Design

## Context

[Proposal](proposal.md) states scope; [evidence](evidence.md) holds source paths, aggregate magnitudes, research and gaps. Runtime baseline is main `434c7af3b557dd147ff1977abf7c13d7d4e985cd` (2026-12-02). This document defines the current decisions; evidence.md retains historical audit provenance.

What exists today (details in [evidence §4](evidence.md#4-four-mechanisms-on-current-main)):

- **Knowledge.** Learners see XP, streak, league, completed parts, mistake count and accuracy. `course_word_mastery` already schedules words on a 0/1/3/7/21-day ladder, but learners never see it and it is filled by drills, the adaptive path and resolved-mistake handoff.
- **Mission.** Onboarding stores a goal and daily minutes, and the planner weights skills by goal. Every admitted part has a UZ/RU/TJ subtitle, and 743 of 746 have scene dialogues. A real can-do card (`outcome.can_do`, `next_outcome_preview`) exists only for HSK1 part 3 inside the sales experiment.
- **Curiosity.** After a part the learner gets the next-part sheet, streak screen, reward chest (5/10/20 XP) and rank-up. The proposed goal-relevant next-part question is not present in the audited flow.
- **Social.** There is a weekly XP ranking, lifetime-XP league labels, a rivalry bar, referrals and async ten-question duels from rating/referral lists. Duels exist only in the Mini App and Android and never expire. Their results and XP are stored; dedicated invitation/view/result-seen metrics are absent.
- **Traffic.** Historical daily active learners and recent weekly registrations number in the tens; unique capable arrivals are unknown. Android is the largest learning client, with fragmented versions; Desktop has almost no learners.

### Implementation baseline (package 1, 2026-12-02)

Re-fetched main `434c7af3b557dd147ff1977abf7c13d7d4e985cd`, already included in planning `b032e6ea61e36cfbb52c357051928f1ba4eaf3de`. Both arms inherit the same common code. Git objects pinned for the initial foundation:

| Contract | Git object / version |
| --- | --- |
| Source content and existing objective/card references | `app/static/course_v3_data` tree `6d3b0a86a640a27791c0920c63f0bc807531811b` |
| Common course/performance client | `course-v3.html` blob `67f722d867b79e4e6c7f2ea9d1db574825c26cf5` |
| Common composition | `course_lesson_plan_service.py` blob `bc1fdbbb09b2056cbee9bb318c3632e32eb55339` |
| Common recording baseline | `course_miniapp_analytics_service.py` blob `4a2c93e389b267b84efb5fa3e79d0d50748d1887` |
| Common access | `entitlements/lesson_access.py` blob `d4c42629e508d2f71b2c5a7eca0e366c16ef5b29` |
| Common rewards | `course_gamification_service.py` blob `f7415112a823c36f03c6a711f71ce687cf4c923a` |
| New capability / allocation schema | exact `X-HSK-Course-Capabilities: learning_loop_v1` / version 1 |

This pins the base path, not a released treatment or finished objective sidecar. Task 2.1 produces the sidecar; 5.1 must pin the final reconciled runtime/content/recording versions again before activation. Package 1 keeps every shipped client on base and every map's `treatment_available` false. Only later receipt authorization can permit an item. Map adapters commit before returning optional membership metadata; no current client declares the capability.

Available preflight is recorded privately in `.claude/private/learning-loop-implementation-preflight-2026-12-02.md` (ignored). It reuses the historical owner-local aggregate memo, states the unavailable newer private archive and all source/denominator gaps, and reproduces separate learning and payment sensitivity without assumed CUPED gains. Initial decision: default-OFF foundations can proceed; qualified-day variance/covariance, capable arrivals, competition rates and first-purchase coverage remain `UNCALIBRATED`. No production SQL or shadow was run. Baseline purchase eligibility is explicitly unknown in foundation fixtures; the complete enrollment-time eligibility join and final calibration are required before production A/B, not reconstructed from later checkout exposure.

The foundation's three passive event names live in the existing store and purge. The existing Admin experiment API exposes complete bounded **allocation storage diagnostics** within its selected detail window, with outcomes/delivery null; they are not validated ITT or an effectiveness report. Its private cache namespace is bumped. Unexpected allocation/storage errors return the base map and queue content-free `lessons/server_exception` diagnostics through the existing reporter and route site into Admin Inbox. No lesson data, score, quota, reward, source key, payment policy, UI copy or schema is changed.

## Goals / Non-Goals

**Goals:** deliver the learning loop in the proposal through truthful skill evidence, a performed mission and a fulfilled next-part promise; measure learning benefit and confirmed paid Pro conversion at the available traffic level.

**Non-goals:** a new curriculum, SRS, Daily Plan, XP/currency economy, mission map, social feature, media provider or dashboard; reminder/checkout redesign; Desktop or bot-chat treatment; isolating each component's effect. No boredom-discovery gate or new collection inventory page is needed.

## Decisions

### D1. Two experiential families

| Family | Experience | Reuse / new work |
| --- | --- | --- |
| Scene with role takeover | Two characters exchange short voiced turns from a real part dialogue. At one pause the learner predicts or supplies the next reply, or takes a role, then the scene continues. | Existing dialogues, listening, cloze, builders, pronunciation. New: turn orchestration, pause/reveal, role state. |
| Practical mission | A real-life goal from the part (order, ask, introduce). The learner builds the needed utterance before seeing a model; find/repair/reapply can finish the same goal. | Existing grammar/mistake validators and response controls. New: goal framing and application feedback. Its first unaided result is the evidence for D6. |

Choice, translation and tile builders are response modes, not new formats. Reuse curated pictures. Open speech stays optional formative work under current quotas.

One compiler builds both families and the D6/D7 sidecar from source words, grammar, dialogues and P3-resolved meanings. Its shared content contract pins track/level/part/source refs, objective, response mode, task/rubric, version and digest for exercises, mission results and next-part questions. QA follows promise → admitted teaching → legal application task → rubric; source subtitle/dialogue availability alone is insufficient. Revalidate against actual budget, access and content/level changes; an unavailable task gives topic/title fallback rather than an ability claim or extra work. Original Chinese, JSON, graded keys and material refs stay immutable. Turns must be contiguous or agent-verified coherent. Missing or ambiguous material falls back to an existing objective task and records the reason. Agent QA owns Chinese and UZ/RU/TJ under the content QA policy; no live generation becomes a key.

**Compiler content coverage (task 2.1):** `scripts/course_learning_loop_content.py --audit|--write|--check` reuses the frozen generator’s source/segmentation helpers through a companion CLI; the P0-pinned legacy entrypoint stays byte-identical. The canonical schema-v2 ledger (`localization/lessons/learning_loop_objectives.json`) reviews one selected contiguous window for every one of the 118 textbook lessons across seven levels, including Chinese context, original pinyin, UZ/RU/TJ copy and response rubric. This is scoped window QA, not certification or migration of all legacy translations. All 746 parts have source-bound sidecars: 215 admit tasks, while 132 lack an exact contiguous scene, 304 fail the conservative teaching gate and 95 have unsupported tile units. No part has an unreviewed source context. Fallback remains an accepted base path, never a fabricated ability or permission to weaken admission. The current manifest owns counts. Original part bytes, Chinese/pinyin/actor identity, original three-locale meanings, scene identity, learned-word gating and the P3 source/mirror audit pass before writes. Named actors map to A/B only for presentation. Full normalized model echoes in visible prefixes are refused; public compiler failures suppress private content. Planner admission, renderers, demonstrated results and activation remain their separate tasks.

Private V2 exercise packs and sidecar envelopes bind the original source, canonical review catalog, P3 catalog and their content digests. Scene and mission have distinct task IDs, while their stable exposure ID spans parts/families/locales. Scene local-grading keys cannot prove unaided ability; mission keys, the model's pinyin/meaning and later turns remain private until the committed answer/reveal. The existing deterministic grader is reused. Mission/can-do and next-question projections require their exact actual admitted task, required teaching refs and current source/level; a scene alone or a zero-slot plan cannot make the promise. No planner, renderer or capability is activated by compiling data.

**UI authority:** use the project `.agents/skills/hsk-ai-ui/SKILL.md` and its approved decisions for the PWA/Android integration in 3.3/3.4. This is the owner's unique HSK AI design system. Preserve canonical characters and Voice Orb, purposeful reactions, Hanzi/pinyin/meaning at the pedagogically correct step, concise nonredundant instructions, one primary action and applicable loading/safe-area/accessibility rules. Source-bound content fields are not a competing visual design system; no styles or new controls are introduced by this compiler package.

**Reviewed display corrections:** canonical review schema v2 may correct only UZ/RU/TJ meanings in a selected source window. Each correction identifies an exact source line, pins the original three-locale map digest, supplies all three reviewed NFC values and explains the issue. Original seed context, admitted part translations, Chinese, pinyin, ordering and rubric still pass their unchanged identity checks first. Corrections enter only the new private scene presentation and can-do model; they never rewrite frozen lessons or alter answer keys. Duplicate/out-of-window/no-op/foreign-field corrections fail compilation before any artifact write. This is scoped Learning Loop display QA, not a claim that legacy course translations have been migrated or repaired.

### D2. One budgeted planner

Extend `course_lesson_plan_service`. Mandatory teaching, grammar, dialogue, objectives, repair, exit checks and order stay. Treatment uses only legal optional slots: one in short sessions, two in longer ones, counting picture/adaptive/audio cost. When a legal slot exists, one retrieval opportunity is kept before novelty, because short travel/communication profiles currently drop most `retention_review` cards ([evidence §3](evidence.md#3-reproducible-queue-findings)). Choice uses goal/focus weights, verified weakness and recent **shown** family history (six sessions/30 days, at most 24 facts), with receipt-seeded ties. D10 probes and treatment families share this same optional-slot budget. A common probe can supply the retrieval opportunity; if it uses the only slot, omit the scene/mission and report non-delivery. Never add a separate probe or novelty slot. No legal slot means the base core path, reported as coverage.

**Planner implementation (task 2.2):** the existing `build_lesson_plan` and `lesson_plan_for` accept an internal `LearningLoopPlanContext`. Current shipped callers supply none and retain the exact base composition; client declarations/renderers remain 3.3/3.4. The context is supplied only by the authorized receipt owner, with current source hash, admissible task IDs, language and a server-allocated receipt UUID. `issue(preallocated_id=UUID)` can persist that exact seed; it is forbidden in the public request model and exact retries retain the original winner. Planning never grants access, spends allowance, issues a lease or changes results/rewards.

The shared budget first preserves every protected ref/exit check and an actual retention opportunity (or an explicitly reserved common retrieval). It allows one inserted opportunity at 5/10 minutes and two at 15/20/30; a picture deck uses one slot and its existing per-word cost. Actual probe/adaptive/audio reservations consume the same budget, and a common probe occupying the only slot omits novelty. One scene or mission is selected for the reviewed objective, rather than exposing its model in one family and pretending it is unseen in the other. Goal/focus weights, recent shown-family penalties and current unaided server-negative evidence weight a deterministic receipt-seeded choice. Missing history produces a bounded cold-start mix. No retrieval, source/teaching mismatch, capacity or eligible task means explicit fallback. Can-do promises are projected only for the admitted mission; scene-only plans retain topic/title fallback. Public plan metadata contains no model, pinyin, answer key or raw history.

A separate owned, post-start `shown` acknowledgement on all three existing transports records the actual client's display report, not a plan or successful start. Source/family/mode come from the frozen receipt; one deduped event retains the first opaque local session ID even if retried with another. It is passive and does not prove learning, actual study or stop latency. One history SELECT returns at most 24 owned canonical shown/answer facts from 30 days, retaining at most six shown sessions. Weakness requires a first unaided negative server verdict with the exact current objective/source/rubric/mode and no exposed key. OFF/control reads no history. Existing Admin receipt storage diagnostics add shown counts while delivery and outcomes remain unavailable. The new routes reuse the existing private/no-store auth, User-first locks, commit boundary and lessons/server failure-to-Inbox path; no new table, scheduler, polling or synchronized attempt is introduced. History is loaded in the optional authorized planning path, not per turn or on the base first-teaching path; the caller owns transaction failure/base fallback and actual reservation/receipt admission.

### D3. Bounded media

Extend `tts_service` with two allowlisted speaker presets on the current provider, and speaker-aware cache keys that leave existing word-audio lookups unchanged. Prepare only upcoming unique lines, outside first-card readiness, with existing concurrency, circuit and fallback. Playback needs a gesture and stops on navigation, background or account switch. Mic, network, provider or quota failure gives an unscored text path. No Live Voice session, new provider or DB connection held across provider IO.

Server media foundation: explicit internal roles `A`/`B` select fixed Edge/Gemini voice pairs. Their versioned cache is separate from legacy word audio and outside public static assets; arbitrary provider names are refused. Existing callers omit the role and retain their bundled/hashed MP3 and WAV behavior. Explicit roles never borrow an unlabelled human recording. Preset PCM silence, malformed/truncated WAV, invalid MP3 headers and oversized audio fail without publishing a cache entry. Provider logs contain only exception type/status.

`prepare_upcoming_lines` accepts only caller-approved already-disclosed scene/revealed lines, never an unseen mission model. The default readiness flag performs no work. One process-wide child inspects at most eight inputs and prepares at most three unique role/text pairs, sequentially under existing provider limits. A cold foreground request cancels that child before provider IO; a warm word stays immediate, and caller cancellation propagates with temporary-file cleanup. This helper has no DB argument, authorization grant, polling, detached job or grading writer. Existing native auth closes its session before TTS; the public legacy route has no DB dependency. Renderer/receipt binding, authenticated preset file delivery, actual gesture/mute/lifecycle/microphone behavior and real provider/device acceptance remain 3.3/3.4 and 5.2/5.3 gates; no current route accepts a speaker parameter or declares capability.

### D4. Assignment, one neutral receipt, receipt as the lease

**Assignment:** one immutable row in `CourseMiniAppEvent`, unique `(user_id, event_name, dedupe_key)`, server-only experiment/version key and nonnull canonical owner. It is written in the owning transaction and committed before any treatment. The first creation is locked; on conflict the winner is reread. Arm, cohort, seed and version never change; invalid or conflicting evidence disables treatment and is reported, never re-rolled. Account purge deletes it (tested explicitly, since the FK is SET NULL).

**One neutral receipt table:** owner, opaque UUID, purpose, immutable source/question/rubric snapshot, locale/capability, first-response and help state, `start_by`, timestamps and expiry. Existing stores cannot take this role: `CourseAttempt` needs a legacy lesson FK, practice is HSK 2.0/Smart-gated, adaptive is review-only with 14-day cleanup. The receipt is not progress, an allowance reservation or a synchronized course cursor; existing resume stays.

**Receipt as lease.** Keep receipt evidence for 90 days, but give each *unstarted treatment item* a separate short start window. The client captures monotonic `request_sent_at` immediately before its just-in-time receipt request (at most one item ahead); receipt delivery never resets this clock. Issuance checks committed arm and `ab` mode using a config sample whose age is ≤15 s at the authorization decision, plus auth/access/sequence. No stale-while-revalidate or cache-age reset on worker restart. The client checks `now - request_sent_at < 45 s` immediately before first display; reject delayed responses and any receipt not bound to that exact outstanding request. Server `start_by` is at most authorization time +45 s as an additional bound, not a 90-day start permission. Neither prefetch nor replay renews it.

Stop is measured from the authoritative OFF/veto commit `t_stop`. A stale positive authorization can occur only before `t_stop +15 s`; its request was sent no later than authorization. Thus `t_start < t_request +45 s ≤ t_stop +60 s`. Starting a timer at response arrival would break this proof (the old rule allowed 15+60 s plus network delay). Known offline, background/suspend/restore, process or monotonic-clock reset invalidates unstarted permission and requires a fresh authenticated request. A link loss not yet detected cannot be instantly revoked; the original short deadline still applies. An item already on screen may finish and its accepted result remains valid. No polling loop, new lease store or per-card config SQL.

Grading is purpose-bound. Formative items may use performance 2.11's local feedback with server regrade. Common unaided probes and any receipt used for verified collection/mission claims withhold keys and answer-bearing text from payload, DOM, bundles, prefetch, cache and outbox until an accepted first response or a recorded reveal. Reveal is recorded before content returns; only a first accepted answer before reveal counts as unaided. Key-exposed formative local feedback remains practice and never proves a positive verified claim. Delayed probes get their own receipt; bounded cleanup enforces the 90-day retention. Before cleanup, reuse deduped passive `CourseMiniAppEvent` facts for the minimal durable word/skill/mode/time/verdict and can-do/mode/version evidence in D5–D6. Keep source/rubric provenance, no answers/transcripts, and account purge. This adds no second evidence table or scheduler.

**Receipt foundation (task 1.4):** `CourseExerciseReceipt`/migration 0164 and `course_exercise_receipt_service.py` own the private snapshot, request digest, purpose, original deadlines and first response. The partial unique open-slot index and canonical User-first lock serialize issue/start/reveal/answer and purge; exact retries never renew or regrade. Populated downgrade refuses. The existing hourly retention loop deletes at most 1,000 expired rows per pass, independently of OFF, and reports cleanup failures through existing monitoring without skipping unrelated cleanup.

The private compiler input lives outside `app/static`: `app/course_content/learning_loop/<level>/lesson_<n>_<locale>.json`, schema version 1, exact original `lesson_<n:02d>.json` SHA-256, at most 24 strict snapshots/64 KiB. No production sidecars ship in this foundation. Only explicit question display fields leave the server before response/reveal; the deterministic existing grader handles choice/tiles. Durable content-free key-exposure facts use a stable part/task identity independent of request UUID, locale, purpose, mode labels and source/rubric repinning. They prevent known-key reuse, including preissued receipts and after private expiry. These receipts cannot grade speech or establish general competence.

Authenticated no-store receipt adapters reuse the existing signed Telegram, cookie+CSRF PWA and native bearer actor. They commit before disclosing question, help or verdict. The process-local mode sample is dated before SQL; slow reads, age/reset/restart or invalid settings fail closed. The browser lease helper creates fresh request IDs, retains the original send ticket through retries, and invalidates on owner/session/lifecycle/offline/clock changes; it is not loaded by a renderer yet. Tasks 3.3/3.4 own client integration/capability declaration, and 5.2/5.3 retain installed-client/performance/operational stop acceptance. Lifecycle counts in the existing Admin experiment API are diagnostics only; delivery and outcomes remain unavailable.

### D5. Personal knowledge collection (read-only evidence projection)

Existing mastery is keyed by `(user, skill, zh)`, with **recognition and pronunciation independent**. Never take a maximum box across skills. Listening, tiles and independent text production retain their own task modes in receipt evidence; do not extend the SRS schema or claim one mode proves another.

| State | Required evidence | Meaning shown |
| --- | --- | --- |
| Met | Word in an admitted, server-confirmed completed part, or a historical practice row | Exposure/practice recorded, not learned or recalled |
| Verified task success | Owned server-graded first unaided receipt answer, with source, skill/mode and accepted time | What was demonstrated in this task/mode, with date |
| Verified delayed recall | Two eligible same-word, same-skill/mode successes, the second on an unseen equivalent item ≥24 elapsed hours later, no help/model before either first answer | Recalled in that skill/mode at the shown time, not permanent mastery |
| Due for review (orthogonal) | Existing same-skill `due_on` ≤ learner-local today | Review scheduled; never forgotten, fading or a loss of earned evidence |

Legacy `box`, counters and last timestamp cannot establish unaided or elapsed-time evidence: drills trust client correctness and local calendar days are not 24 elapsed hours. Do not backfill verified recall/strong labels from them. No generic "strong" tier in v1. A verified failure is limited to that dated task/skill; no clock-driven loss or cross-skill demotion. Show the latest assessed outcome/date; an old success must not hide a later assessed difficulty. Unassessed pronunciation is unknown, even when recognition succeeds; optional unscored speech produces no positive proficiency claim.

Durable evidence uses the shared D4 event pattern. Existing `apply_results` may receive server verdicts for the supported recognition/pronunciation skill only, with scheduling unchanged. Mistakes are negative practice evidence, not proof of positive mastery.

Existing result tile shows this part's new exposure and verified same-skill recall, separately labelled; Profile shows the same bounded scope and an existing drill action "Review due words". Missing positive evidence means "not assessed", not zero knowledge. A unique exposure total may dedupe words, but verified skill totals must not be added as a number of words learned. Earlier-band counts require complete confirmed history, otherwise label current-band scope. No historical growth delta without a comparable earlier snapshot. Counts remain treatment-only feedback, never A/B knowledge outcomes.

**Server projection (3.1):** the existing authenticated receipt router exposes private/no-store collection POST reads for Telegram, learner PWA and Android. A read requires the exact capability, a fresh `ab` configuration and the existing valid treatment assignment; it never creates assignment or activity. It reads only canonical ownership and server completion sources, not a cursor/skip-test prefix or a legacy Telegram alias. Exact per-part word membership reuses the public vocabulary cache without changing existing seven-level outputs. Earlier bands require complete confirmed part history; missing current content is unavailable rather than a lower-band fallback or zero knowledge. Pages cap at 50, vocabulary at 2,000, confirmed parts at 1,000 and word-provenance facts at 2,000; payload peeks cap at 4,097 characters (including the truncation sentinel). Coverage and counts are explicit observed lower bounds, never complete lifetime totals or knowledge outcomes.

Word evidence is nested in the existing passive answered fact, with canonical word/sense, skill/mode, original source/rubric, item/form and accepted server time. Only one exact `active_words.N` source ref and its matching private word rubric can enter; dialogue/whole-sentence packs do not imply word mastery. Current compiled scene/mission packs remain unchanged and produce no word certification; reviewed word-task admission/client binding belongs to the later renderer integration. Known canonical word forms use the existing key-exposure event/index across IDs, languages, option ordering, purposes and rubric renames. Source/sense or assessed modes never prove one another. Only first unaided treatment recognition answers call the existing `apply_results` (with the original track); scheduling and rewards are unchanged. Existing User-first locking serializes answers, and a real failed SRS savepoint cannot roll back the committed first verdict. Common probes never write collection provenance or SRS. Retention deletes private receipts, while minimal word/form facts persist until canonical account purge. Legacy practice and dated mistakes remain distinct from unaided assessment; text-only word rubrics do not certify listening or pronunciation; those need reviewed audio-bound admission in the later media/client integration.

**Confirmed-result comparison (3.2):** the first accepted owned `shown` acknowledgement captures a content-free collection summary in the existing passive event store, once per client/level/part/session. Replaying a receipt under a different session does not renew that baseline. A result compares only identical vocabulary/sense versions and retained, valid, uncapped scopes; otherwise change is unavailable. The explicitly dated window is `since_first_shown`, not an invented lesson-start snapshot or a causal learning gain. Current-band exam coverage has its own existing-list denominator even when the collection includes earlier bands. A verified completion may retain its original band after normal level advancement; no request body may select that override.

### D6. Personal mission

The D1 compiler emits a per-part `can_do` sidecar: a short communicative statement drawn from the part subtitle without grammar jargon, the part's scene label and one dialogue line (zh, pinyin, translation) in UZ/RU/TJ. Missing or unclear source gives no mission line, and the existing value-first topic shows instead.

The D1 content contract binds this statement to delivered teaching and the mission task. The existing onboarding goal sets the emphasis; no new goal step:

- `hsk_exam`: current-level coverage, i.e. verified same-skill recalled words of this level against its existing word list, with assessed coverage, plus this part's can-do.
- `daily_communication`, `travel`, `work_china`, `study_china`: "tasks demonstrated", with their response mode and date, i.e. evidence-backed can-dos, plus this part's can-do.

A can-do reads *practised* only if its mapped task was actually practised, and *demonstrated in this task/mode* only after a first unaided mission success on its receipt. Choice/tiles never prove spontaneous speaking; assisted repair is practice, not first unaided demonstration. Completion alone shows the topic studied, not a performed ability. One successful task does not establish general real-world competence. D4 retains one deduped demonstration per account, can-do, response mode and version after receipt expiry.

**Server projection (3.2):** the existing confirmed completion paths attach optional private/no-store result data only after the official result commits, for the exact capability, fresh `ab` settings and immutable treatment membership. The original completion session UUID must match the receipt's first shown session. Only owned, unexpired, first-answered mission receipts with the current reviewed source/model/mode/rubric mapping support a mission card. A durable, deduped, answer-free demonstration fact supports positive status; failures preserve grading/progress/XP and degrade to practice or the original result. Material version includes the reviewed statement and scene, so a changed promise cannot inherit success. Goal history caps at 2,001 facts including the sentinel and reports dated mode-specific lower bounds; listening/speaking remain unassessed. The optional block caps at 16 KiB, excludes raw responses and never enters the stored official completion/replay payload. The post-commit projection has a two-second deadline, including its owner-lock wait; timeout retains the official result and reports a sanitized failure. Duplicate/reopened results keep their existing payload. Legacy clients perform no optional reads. There is no new table, scheduler, route or reward.

### D7. Curiosity at the existing hand-offs

The same D1 compiler emits `next_question`: the next admitted part's can-do phrased as a short question in the learner's language ("Next: how do you ask the price?"), without the answer. Show it as the existing continue sub-label and next-part-sheet context only when the D1 mapping and actual plan can fulfill the practice promise; otherwise use the next part's title. The scene's prediction pause is the in-lesson use of the same approach, not another feature.

The 3.2 projection accepts only internally supplied actual next-plan task IDs and teaching refs for this mapping. Current completion adapters supply no admitted next plan and therefore return the title fallback. Tasks 3.3/3.4 own renderer admission, the shared existing UUID binding, canonical fixed labels and capability declaration; no client or production experiment is enabled by the backend projection.

Relevance and curiosity are hypotheses for this audience. No new reminder copy, random rewards, streak-loss pressure or fake scarcity is included.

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
- **Modes:** `off | shadow | ab`, revision and emergency veto use the existing signed Admin settings action. OFF preserves accepted results, assignment, resume and schema; item stop behavior is D4.
- **Validity:** capability must be truthfully declared before assignment and eligibility must remain arm-independent. This selects the capable-client population, not all learners; report delivery/fallback by arm and investigate deviations rather than assume balance.

### D10. Outcomes

| Measure | Definition |
| --- | --- |
| **Primary: qualified learning days** | Distinct elapsed 24 h buckets with a qualifying outcome in `[24,192)` h after enrollment, 0–7. Qualifying sources are pinned at T0 and identical in both arms: server-recorded `course_xp_events` activity types for real study (currently `lesson`, `section`, `chapter`, `book_lesson`, `mistake_review`, `training`, `test`, `voice`, `challenge`). Bonus-only types (`reward_chest`, `challenge_win`, `challenge_tie`) are excluded. Server acceptance time only. |
| Not qualifying | App opens, passive events, common probes, treatment-only receipts, collection or mission views. |
| Week-2 days | Same rule in `[192,360)` h, secondary, to see whether any effect fades after novelty. |
| D1/D7/D14 | Same sources, windows `[24,48)`, `[168,192)`, `[336,360)`; app-open return reported separately. |
| Application | First unaided common objective on equal probes in both arms: eligible/offered/shown/responded/helped/unscored, by response mode. Recognition, tiles, text and speech are not pooled as production. |
| Recall | Unseen equivalent probes at 24–48 h and 6–8 d after the objective: all-assigned demonstrated success, responder accuracy, worst/best missing bounds. Nonreturn is not forgetting. |
| Paid Pro conversion (prespecified secondary) | First verified paid Pro subscription in `[0,168)` h after enrollment, once per canonical account among baseline first-purchase-eligible accounts. Eligibility and payment rules are below; this is the business outcome. |
| Completion, satisfaction, guardrails | Original confirmed progression; optional equal satisfaction with prompt denominators; protected source/score/access/reward equivalence, save/error/latency/fallback/cost. |

**Common measurement:** probes replace a legal optional opportunity under D2 with the same reviewed assessment/burden in both arms. Label the contrast "existing + probes" versus "loop + probes". Collection counts, XP and streak never establish knowledge.

**Paid conversion rules:** freeze eligibility under existing policy and prior-payment/trial status at enrollment, never after result/paywall/checkout exposure. Prior refunded/charged-back purchases still make an account prior-paid. Use verified approval plus Pro grant at the original approval time, never submission time; exclude renewals, pending/failed payments, free trials/grants and one-time unlocks. Count a purchase on another supported surface when ownership/time are verified. Preserve reversals, immature windows and unknown ownership/history coverage; do not silently exclude them or make them zero. Existing paid/trial accounts remain in the learning ITT; trial status is a frozen business subgroup. Play remains consumption-only.

Existing PWA/Android attempt funnels diagnose opened → selected → invoice → verified paid drop-off under their own denominators. A missing attempt link does not erase a verified account payment, and attempt totals are not the experiment's conversion denominator.

### D11. Calibration and analysis

- **Estimator.** ITT difference in mean qualified learning days, stratified by cohort (new = canonical `created_at` ≥ T0, else existing). Adjusted with the same metric over the 28 days before enrollment (CUPED; 0 when absent). Two-sided α = .05, one primary.
- **Per-cohort harm.** Report each cohort's effect and CI. Preregistered non-inferiority margins on qualified days, completion and application per cohort; a breach blocks shipping to that cohort.
- **Feasibility gate.** Before substantial implementation, complete available existing-data checks and sensitivity calculations (evidence §10), with explicit missing inputs and an initial feasibility decision. Missing production statistics do not require new infrastructure or perfect data before any coding; they remain unresolved calibration/activation conditions. Before activation, measure baseline mean/variance (with the covariate), eligible capable arrivals per week and delivery fraction under the pinned definitions. Compute the MDE over the maximum horizon (≥ two weekly cycles of enrollment plus D14 maturation and 48 h reconciliation). Use 80% target power and no assumed CUPED gain until measured; DAU is not independent enrollment and repeated weekly accounts are deduped. If the MDE exceeds the owner's meaningful effect, the owner decides **before** launch between running a labelled harm-and-direction test (decision weighted on knowledge evidence and guardrails) or not running it. No extension until significance, no efficacy peeking; safety monitoring is continuous.
- **Integrity.** SRM p < .001 → investigate, no win. Report assignment, delivery and exposure by arm. Values stay `UNCALIBRATED` until measured. Aggregate snapshots never substitute for the per-account baseline.
- **Commercial inference.** Include first-purchase baseline/coverage and a separate conversion MDE in the preflight; the learning-days power calculation does not establish payment power. Report absolute conversion difference with CI, mature eligible account denominators and pre-existing trial/sales-arm balance. The commercial outcome is prespecified secondary, not another primary or a new experiment. Sparse purchases mean inconclusive, never a lift claim from more Pro clicks or study days.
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

Use allocation seeds independent of `sales_value_v1` (HSK1 part 3 bridge) and Smart recovery. Independent allocation does not guarantee finite-sample balance or absence of interaction; check observed overlap/balance and report limitations. Learning treatment never changes the sales bridge, offers, prices or reminders. When the sales bridge triggers, the existing order holds: learning result, then bridge. HSK1 part 3 enrollees are reported by sales arm as a balance check; use that pre-existing assignment when interpreting the commercial outcome without selecting only learners who saw the bridge. Preserve the historical `sales_value_v1` cohort and assignment-based metrics, and the value-first plan's separately defined exposure-based metric; do not relabel either as this enrollment-based ITT secondary. Any conversion increase estimates the loop's total effect under the unchanged sales policy, not proof that perceived progress specifically mediated purchase.

### D14. Reporting, privacy and stop

Complete the authenticated chain: fact → canonical receipt/event → deduped storage → typed full aggregate → existing Admin experiment disclosure/export → coverage registry and runtime-chain test. Use bounded indexed SQL or daily sufficient aggregates for full denominators, not 5,000-row detail. No answers, audio, transcripts, tokens or URLs in telemetry or docs. Remove the affected recorder's raw `heard` text from `clog`/clientlog. Anonymous `pwa_launch` and the QA profiler stay unchanged and unjoined.

Enrollment/mode authority is D9; receipt stop authority is D4. This reporting path observes those decisions and cannot assign, enroll or enable treatment.

### D15. Shared performance work

Performance's [checklist](../perf-pwa-android-backend/tasks.md) owns entry/loading, Back/resume/cleanup, formative local grading (2.11), save/result latency (2.7) and timing acceptance. This change consumes whatever is on main at implementation start, adds scene/mission cases to the same fixtures and does not edit that plan or branch. Both arms share the same pinned performance and recording versions; a material common release mid-test is versioned explicitly. [Evidence §9](evidence.md#9-performance-branch-compatibility-snapshot-2026-11-28) keeps the historical branch snapshot.

## Risks / Trade-offs

- [Limited sample precision] → one primary, measured variance/covariate calibration and a fixed horizon; capability gating defines the population but creates no additional learners.
- [Collection overclaims or is sparse] → exposure labelled "met", positive labels require dated server-confirmed same-skill evidence, sparse coverage shown as such, never used as an outcome.
- [Mission copy mistranslates or overpromises] → compiled from reviewed source, agent QA, *practised* vs *demonstrated* status, fallback to existing topic.
- [Teaser without substance] → promise bound to actual next-part teaching/task/rubric and eligible composition, otherwise title fallback.
- [Concurrent experiments and cross-arm duels] → independent allocation, unchanged policies and overlap/balance checks; interactions remain possible.
- [Capability gating narrows generalization] → stated limit; Desktop/bot remain base by design.
- [Probes change learning in both arms] → equal burden, explicit contrast label, excluded from the primary.
- [Android adoption is slow] → enrollment waits for capable builds; delivery fraction is reported; release timing is part of the protocol.

## Migration Plan

1. Complete existing-data baseline, competition coverage and power checks first (tasks 1.1–1.2); record unavailable inputs and the feasible decision. Only after separately authorized implementation, re-fetch main, consume landed performance contracts, then add the neutral-receipt migration (with purge/retention/bootstrap/head guards; populated downgrade refuses data loss) and the assignment/mode/veto code, all OFF.
2. Generate and QA the content/can-do sidecar; land planner, media, renderers, result composition and collection projection behind the flag; release Android with the capability.
3. Run operational shadow without production enrollment. Refine capability/receipt-loss estimates, reconfirm the earlier feasibility decision and freeze the private preregistration before committing T0 and enabling A/B.
4. Enable `ab` once; evaluate at the fixed horizon. No automatic 100 % rollout.

Rollback: set mode `off` → all accounts get the base path within the D4 bound. Assignment, receipts and evidence stay; schema is not downgraded while populated.
