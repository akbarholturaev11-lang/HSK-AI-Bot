# Tasks

Future implementation and acceptance only. Planning does not check these boxes. Evidence is in [evidence.md](evidence.md) and contracts in [design.md](design.md). Accept the owner's reported monotony: no boredom-discovery gate, recruited pilot, translation homework or unrelated redesign.

**One owner per shared piece.** [Performance's checklist](../perf-pwa-android-backend/tasks.md) owns entry/loading, Back/resume, formative local grading (2.11), save/result latency (2.7) and timing acceptance. This change consumes what is on main and adds only learning cases to the same fixtures (design D15). It does not edit that plan or branch.

**Every package** preserves source, access and rewards, and lands its own tests plus analytics/monitoring mappings with the behavior. UZ/RU/TJ copy goes in canonical catalogs with the real consumer; run `python3 scripts/i18n_build_all_catalogs.py --write` then `--check` and re-anchor changed asset/review hashes. UI work loads the `hsk-ai-ui` skill first. Android packages are done by the agent the owner assigns, without colliding with active Android worktrees.

Order: **1 → 2 → 3 → 4 → 5 → 6**. Within a group, 2.x and the backend parts of 3.x can run in parallel once 1.2–1.3 land.

## 1. Baseline evidence and shared authority

- [ ] 1.1 Re-fetch main, consume performance behavior already landed and pin source/objective/capability plus equal A/B performance, recording, content, access and reward versions. Verify with old-payload fixtures that original refs, keys, order and completion are unchanged; record the pinned SHAs in design.md.
- [ ] 1.2 Implement the immutable assignment in `CourseMiniAppEvent`, modes `off|shadow|ab` with revision and veto through the existing signed Admin settings action, and capability-gated symmetric enrollment (design D4, D9). Test commit-before-treatment, race/conflict reread, strict payloads, server-only ingestion, device/identity/cohort cases, capable vs incapable clients, sticky arm after enrollment, OFF/restart, purge and invalid-state fallback.
- [ ] 1.3 Implement the neutral receipt table with migration, purge, retention, bootstrap and head guards, and authenticated Telegram/PWA/native adapters. The receipt is also the stop lease (design D4). Test PostgreSQL upgrade and populated-downgrade refusal, key withholding by purpose, reveal/answer races, exact retry, owner/stale/delayed windows, `start_by` on a monotonic clock, issuance refused after OFF, and Free/Trial/Pro/pending/expired/locked/foundation access.
- [ ] 1.4 With owner-provided read-only production access (`railway login`, then `railway connect Postgres` inside a `READ ONLY` transaction), run reviewed aggregate queries. Measure per-account qualified-day distribution for new/existing learners on capable clients, its correlation with the 28-day pre-period, word-mastery coverage, completion-history completeness by band and platform, and the descriptive duel report (design D12). Verify every output is aggregate, has no identifiers and goes only to the private memo; public docs get magnitudes only.

## 2. Content, composition and media

- [ ] 2.1 Extend the existing course data generator to compile scene and mission items plus the per-part `can_do` and `next_question` sidecar from source subtitle, scene and dialogue lines (design D1, D6, D7). Apply agent-owned semantic QA to Chinese and UZ/RU/TJ under the content QA policy. Test all 746 parts and seven level keys for coverage, coherent turns, source pinyin/identity, no answer leakage in `next_question`, missing-material fallback and digest pinning.
- [ ] 2.2 Extend `course_lesson_plan_service` with legal-slot retrieval priority, shown-family history, verified weakness and receipt-seeded ties (design D2). Verify with the existing planner tests and re-run the three audit programs: protected core/refs/exit objectives intact, one retrieval opportunity kept where a legal slot exists, base path when none exists.
- [ ] 2.3 Add two allowlisted speaker presets and speaker-aware cache keys to `tts_service`, plus bounded upcoming-line preparation (design D3). Test legacy word audio unchanged, codecs, gesture/lifecycle cancellation, quota/silence/network/mic failure to an unscored path, no DB connection across provider IO and no contention with first-card readiness.

## 3. Learner-facing loop

- [ ] 3.1 Build the read-only knowledge-collection projection over word mastery, confirmed completions and mistakes, with met/recalled/strong/fading tiers and scope labelling (design D5). Write server verdicts from receipt-graded retrieval through the existing `apply_results` rule. Test tier boundaries, local-day fading, sparse and incomplete history, earlier-band scope, purge, bounded SQL count per request, and that the projection is absent for control and from experiment outcomes.
- [ ] 3.2 Extend the shared confirmed-result projection for PWA/Mini App and Android with the mission card, goal emphasis, collection delta and next-part question. Record one deduped passive demonstrated-can-do event per account and can-do (design D6, D8). Test practised vs demonstrated, exam vs situation goals, missing sidecar fallback to the value-first topic, duplicate/reopened results, purge, and unchanged Telegram/Desktop legacy payloads and response size.
- [ ] 3.3 Render scenes and missions inside the existing `flow` of `course-v3.html` for Telegram Mini App and PWA, using `beginLessonEntry`, readiness, NavBack and exit cleanup. Add the result composition, the continue sub-label question and the Profile collection block with refresh to the existing drill. Remove the affected raw `heard` clientlog text. Verify with Chromium and WebKit e2e at 320/390/430 px in UZ/RU/TJ: one primary action, reduced motion, mute, large text, permission/network fallback, same-turn cancel/resume, no console errors and no duplicate history or rewards.
- [ ] 3.4 Adapt Android Direct/Play (Parser, Repository, ViewModel, Compose, audio) for scenes, missions, result composition and Profile collection, and declare the capability. Test with changed-Kotlin JVM tests for both flavors, process death, owner switch, old payloads, fallback, reward idempotency and unchanged Play payment behavior. Run installed lesson-celebration tests on the direct flavor; instrumentation runs only there.

## 4. Measurement and analysis

- [ ] 4.1 Add common objective sampling, rubric and immediate/delayed probes on receipts in both arms, with equal burden and timing in one legal optional slot (design D10). Test that no key reaches payload, DOM, bundle, prefetch, cache or outbox before an accepted response or recorded reveal, that exposed formative items are never reused as unseen, and that pending UI is neutral until the server verdict.
- [ ] 4.2 Deliver the authenticated observability chain: shown/help/answer/outcome/fallback/exit/audio facts to deduped storage, the reader, coverage registry and critical paths (design D14). Test server-accepted vs pending time, dedupe, process death, privacy of captured requests and a PostgreSQL→Admin runtime-chain proof. Observation failure never rolls back study.
- [ ] 4.3 Add the experiment report to the existing Admin experiment disclosure and export. Include the stratified, pre-period-adjusted primary, per-cohort guardrails, week-2 days, D1/D7/D14, application and recall with missing bounds, completion, satisfaction, assignment/delivery/exposure, SRM and sales-arm balance (design D10, D11, D13). Test full denominators beyond 5,000 rows and 30 days, immature/null states, pinned qualifying sources, no qualified day from probes or views, and no identities or answers.
- [ ] 4.4 Using the 1.4 baseline and shadow-mode data, freeze the private preregistration and run the feasibility gate: account-level simulation of the estimator, MDE over the maximum horizon, A/A and SRM checks, harm and missingness cases. Verify reproducibility from the pinned queries and that unmeasured values stay `UNCALIBRATED`. If the MDE exceeds the owner's meaningful effect, record the owner's pre-launch decision.

## 5. One reconciled-candidate acceptance

- [ ] 5.1 Pin runtime, content, sidecar and audit-program hashes and run one automated acceptance on that candidate: queue/source/locale/semantic/probe coverage; preserved score, progress, hearts, XP and access; synthetic A/A, allocation, writer and report; focused auth, i18n, analytics, monitoring and performance CI. Record genuine passes and skips once here.
- [ ] 5.2 Complete changed-path real-client acceptance: Safari and Telegram on iPhone, Telegram on Android, and Android Direct and Play installed builds, extending the existing entry, session-Back, refresh and result fixtures with scene and mission cases. Keep open device gates honest; a push is not device acceptance.
- [ ] 5.3 Rehearse stop and performance: ≤60 s online stop through receipts under worker restart, clock change, suspend/restore, offline and in-flight items, plus old-client cases. Show no lost official result, duplicate reward or destructive rollback. Record one joint before/after timing result for touched shared actions using the existing lab and budgets.

## 6. Evaluation — later authorized work

- [ ] 6.1 With all gates passed and released versions, migration and settings verified OFF, run shadow, then freeze T0, protocol and interference policy and switch to `ab` once. Verify assignment balance, capability enrollment and fallback in the first 48 hours.
- [ ] 6.2 Monitor prespecified safety, allocation, loss, burden and cost, and apply stop rules through the existing veto. Do not peek at efficacy; verify no qualified day comes from probes, receipts or views.
- [ ] 6.3 At the fixed horizon, report the primary with per-cohort effects and guardrails, application and recall with bounds, D1/D7/D14, week-2 days, completion, satisfaction, exposure, missingness and cost. Return benefit, harm or inconclusive; no automatic 100 % rollout.

## Workflow follow-up

- Social decision gate: after 1.4, the owner decides from the descriptive duel report whether to open a separate change. Candidates: duels from fading words, stale-challenge expiry, PWA duels, a cooperative goal. It is not part of `learning_loop_v1`.
- Keep numbers in the private memo; public artifacts contain magnitudes only, with no private counts, URLs or personal data.
- Archive only after implementation, evaluation and acceptance; valid OpenSpec, CI or a main push is not effectiveness evidence.
