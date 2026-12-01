# Evidence and decision basis

Current audit: GitHub main `6291756653b4eae4c30c600453c399173d266568` (2026-12-01) and the private aggregate archive at revision `bee4e6a` (2026-12-01 03:53 UTC). Sections 2, 3, 8 and 9 come from the earlier `d7e91f42` audit (2026-11-28) and are kept as historical evidence; line numbers there refer to that commit. Exact private figures are in the owner-local memo (`.claude/private/learning-loop-evidence-2026-12-01.md`, git-ignored), not here. No production SQL or raw learner rows were read: on 2026-12-01 the owner chose to continue without database access, so duel and per-account sequence measures remain tasks.

## 1. Product evidence

| Claim | Evidence class | Permitted conclusion |
| --- | --- | --- |
| Repetitive lessons are tiring | Direct owner/learner report, reaffirmed 2026-11-28 | Accepted product problem; prevalence and effect size unknown. |
| Learners cannot see what they know or can do | Source: no learner-facing knowledge or can-do view except HSK1 part 3 in the sales arm (§4) | Build truthful, evidence-tiered views from existing records. |
| Short goal profiles lose retrieval | Reproducible planner execution (§3) | Keep one retrieval opportunity when a legal slot exists. |
| Social drives retention here | No measurement exists (§5) | Unknown; evaluate before adding anything. |
| Aggregate changes prove boredom causes churn | Unsupported (§6) | Price, limits, acquisition and technical factors compete. |

## 2. Reconstructed current learning path (at `d7e91f42`)

| Stage | Source and constraint |
| --- | --- |
| Enter | `course-v3.html:4969–5015`: access/reserve → content → up to 1.8 s first-audio wait. `entitlements/lesson_access.py:119–132` dedupes allowance reservation. |
| Teach/check | Parts already interleave teaching, choices, pronunciation, listening and builders; `gen_course_v3_from_seed.py:1230–1291,1362–1419,1593–1595` rotates types, retention questions and dialogue tasks. A scene needs real turn orchestration, not renamed cloze. |
| Answer/help | `course-v3.html:4828–4856,6042–6072` grades locally and adds repair where tags exist; no universal server-owned first unaided answer. |
| Abandon/resume | Browser sessions and Android's material-bound resume keep no common answer/help trace (`LessonViewModel.kt:445–447,829–833,990–1007`; `LessonResumeStore.kt:14,23–25`). |
| Complete | `main.py:3639–3677` validates reported mistakes and confirms progression/reward; it does not verify positive answers or transfer. |
| See result | `learning_result` only for part order 1 (still `main.py:3670` on `62917566`); value-first adds topic and one verified correction. |
| Continue | `course_today_service.py:111–120` freezes daily task identities; Voice reads shared SRS/goal/weakness. |

## 3. Reproducible queue findings

Programs: [queue_audit.py](audit/queue_audit.py), [queue_sensitivity.py](audit/queue_sensitivity.py), [queue_parity.js](audit/queue_parity.js), [summary.json](audit/summary.json). They import the real planner and curated pictures and execute the extracted `buildQueue`, with no network or database:

```sh
PYTHONPATH=. python3 openspec/changes/unified-learning-loop-experiment/audit/queue_audit.py /tmp/hsk-learning-queue-audit
PYTHONPATH=. python3 openspec/changes/unified-learning-loop-experiment/audit/queue_sensitivity.py /tmp/hsk-learning-queue-audit
node openspec/changes/unified-learning-loop-experiment/audit/queue_parity.js /tmp/hsk-learning-queue-audit
```

746 parts × five minute options × five goals plus focus/multi-goal/OFF profiles over UZ/RU/TJ: **35,808 planner calls, 109,662 queue checks**. No protected card was omitted. These are constructed initial queues, not visited paths or real sessions.

Five-minute, primary-only, no-focus profiles:

| Goal | Optional type diversity before → after | Parts with no optional task | Protected core already over budget |
| --- | ---: | ---: | ---: |
| HSK exam | 4.941 → 3.997 | 0 | 0 |
| Daily communication | 4.941 → 1.673 | 257 | 123 |
| Travel | 4.941 → 1.193 | 344 | 257 |
| Work | 4.941 → 2.168 | 123 | 0 |
| Study | 4.941 → 3.375 | 0 | 0 |

Of 1,255 `retention_review` cards, travel/communication/work keep 82/84/106; whole retention sections disappear in 546/544/523 parts. This follows current trimming policy (`course_lesson_plan_service.py:89,262–305`). Counterevidence to "identical lessons": 0/739 adjacent pairs share a complete type sequence. Neither fact disproves an experienced sameness. Agent project notes record the lesson-plan flag as ON in production since UIUX-008; source defaults are OFF (`config.py:150`). Verify the live value at implementation before attributing this trimming to production.

## 4. Four mechanisms on current main

| Mechanism | What exists (source) | What is actually missing | Learner problem | Minimal solution via existing systems | What proves it works |
| --- | --- | --- | --- | --- | --- |
| Knowledge collection | Profile stats: XP, streak, league, weekly XP, completed parts, mistakes, accuracy (`study_miniapp_service.py:172`). `course_word_mastery` per user/skill/word with box 0–4 on 0/1/3/7/21 days (`course_word_mastery.py:23,30`; `course_word_mastery_service.py:81`). Written only by drills/adaptive; correctness is client-reported (`course_word_mastery_service.py:324`). | Any learner-facing view of known words; recall-based tiers; fading prompt. | Effort (XP) is visible; knowledge is not. No felt competence and no reason to come back for due words. | Read-only tiers met/recalled/strong/fading over existing rows; result tile and Profile counts; refresh opens existing drill (design D5). | Not an outcome by itself. Indirect: qualified days and recall probes; descriptive: refresh use and fading-to-recalled transitions in treatment. |
| Personal mission | Onboarding goal, goals, daily minutes, focus (`course_miniapp_profile`); planner goal weights (`course_lesson_plan_service.py:57–72`). All 746 parts have UZ/RU/TJ `subtitle` and 743 have scene dialogues (`course_v3_data/*/lesson_*.json`). Can-do + next outcome only in `sales_value_v1` at HSK1 part 3 (`miniapp_entitlements.py:110`). | Per-part can-do for every part; goal-specific framing; evidence of performing it. | Learners do not see what the lesson lets them do in real life, so the work feels abstract. | Compile a reviewed `can_do` sidecar from subtitle + scene + one line; goal selects emphasis; *demonstrated* only after first unaided mission success (D6). | First unaided application rate on common probes; demonstrated can-dos per enrolled learner (treatment descriptive). |
| Curiosity | Next-part sheet, streak screen, reward chest (deterministic 5/10/20 XP, `course_gamification_service.py:366–378`), rank-up; result screen at `course-v3.html:3097–3135`. | A reason to want the next part: an open question tied to the learner's goal. | Continuing feels like more of the same. | Next-part question in the existing continue sub-label and sheet; prediction pause in scenes (D7). | Next-part start within 24 h after a result (secondary), week-2 qualified days, D1. |
| Social | Weekly XP league and rivalry bar; referrals; async duels (§5). | Any measurement; PWA access; expiry. | Unknown whether duels help or are ignored. | Keep equal; descriptive read; decision gate (D12). | Descriptive only until a separate interference-aware design. |

All 746 admitted parts: HSK 2.0 levels 1–4 have 63/72/109/181 parts and HSK 3.0 levels 1–3 have 103/73/145, with 4,694 active-word entries in total; 743 parts have scene dialogues.

## 5. Duels and social on current main

- Creation: Mini App `friendChallenge` (`course-v3.html:7545`) posts the opponent's Telegram ID from the visible rating/referral list. Android resolves an opaque ref only inside the caller's leaderboard or referrals (`android_features.py:1860`). The PWA hides the duel actions (`course-v3.html:7780`).
- Content: ten mock questions from the player's own level and completed parts (`course_challenge_service.py:104`). The winner is decided by percentage, with ties when equal. Wrong answers go to Mistakes (`:490`).
- Rewards and limits: 6 XP complete, 24 XP win, 12 XP tie, 15-minute cooldown per challenger (`:21–25`). A bot notification is sent. There is no expiry for pending or accepted challenges.
- Measurement: no Admin projection, archive section or experiment covers duels. Their effect on return or knowledge is **unknown**.
- Research context: a gamification meta-analysis (Sailer & Homner, 2020) finds small positive effects, strongest when competition is combined with collaboration. Duolingo reports learners who follow friends are 5.6× more likely to finish, a correlation that does not isolate the feature. With learners in the tens per day, matchmaking density is the binding constraint.

## 6. Private aggregate archive — magnitudes only

- Daily active learning accounts are in the **tens** and fell from late October to November. Weekly engaged accounts number under one hundred. New registrations are in the tens per week, and new learners who start lessons fewer still.
- Registration-cohort D7 return is in the low single-digit percent. Recent weekly D7 is often zero. Delayed recall probes for new learners will therefore be mostly missing; bounds are mandatory.
- Attributed lesson completions are highest on Android, then Telegram, then the iPhone PWA. Android installs are spread over many versions. Desktop has almost no active learners.
- `sales_value_v1` (can-do + next-outcome bridge) assigned only tens of learners in a month, and about one in ten treatment learners actually saw the bridge. A large first-checkpoint gap arose **before** exposure, which shows the noise scale at this sample size. Exposure must be measured, and small-n differences must not be read as effects.
- Bot feedback categories are price and limits. The taxonomy has no "repetitive" category, so this neither confirms nor refutes boredom.
- The archive has no per-account qualified-day distribution, no duel data and no answer/help sequences. These gaps drive tasks 1.4 and 4.4.

## 7. External research used

- Retrieval and spacing: Karpicke & Roediger, *Science* 2008 ([doi](https://doi.org/10.1126/science.1152408)); testing helps retention and also changes learning, so probes are interventions.
- Curiosity: Gruber, Gelman & Ranganath, *Neuron* 2014 ([PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC4252494)). Curiosity states improve memory for the target and incidental material, which supports question framing and the prediction pause.
- Can-do evidence: [NCSSFL-ACTFL Can-Do Statements](https://www.actfl.org/educator-resources/ncssfl-actfl-can-do-statements) pair "I can" statements with performance evidence. The motivation link is mainly goal-setting research, not a controlled trial.
- Gamification: [Sailer & Homner 2020](https://link.springer.com/article/10.1007/s10648-019-09498-w).
- Social benchmark: [Duolingo Friends Quests](https://blog.duolingo.com/friends-quests/) (correlational).
- Variance reduction: [CUPED, Deng et al. 2013](https://exp-platform.com/cuped/); the same metric before the experiment is usually the strongest covariate.
- Data quality: [SRM taxonomy](https://www.microsoft.com/en-us/research/publication/diagnosing-sample-ratio-mismatch-in-online-controlled-experiments-a-taxonomy-and-rules-of-thumb-for-practitioners/).

Octalysis is used as a checklist, not a recipe. The loop targets Development & Accomplishment (collection tiers, demonstrated can-dos), Epic Meaning (goal-framed mission) and Unpredictability & Curiosity (next question, prediction pause). It deliberately avoids adding Scarcity, Loss & Avoidance or Social Influence pressure in v1.

## 8. Minimal storage and verification (at `d7e91f42`)

`CourseMiniAppEvent` canonical uniqueness can hold the authoritative assignment. Existing practice nonce/digest and adaptive first-answer snapshots are reusable patterns, but their stores do not fit: practice is HSK 2.0/Smart-gated, `CourseAttempt` needs a legacy lesson FK, and adaptive is review-only with short retention. One neutral receipt table is justified; no synchronized course cursor is needed.

Earlier verification: the planner/card/retention/adaptive suite ran 87 tests with two PostgreSQL concurrency skips (`tests/test_course_adaptive_lesson_service.py:590–603`). The adaptive JS module and seven Chromium learning-result tests also passed. Command: `python3 -m unittest tests.test_course_lesson_plan_service tests.test_course_card_contract tests.test_course_retention_review tests.test_course_adaptive_lesson_service -q`; `node tests/test_course_adaptive_pwa.js`. This revision is documentation-only and reran no runtime tests.

## 9. Performance branch compatibility snapshot (2026-11-28)

Read-only comparison: local `codex/perf-group2-20261123` HEAD `550343d2` against main `6bc754ea`. Committed: Dictionary/Phrases cover, slow-start skeletons, Rating warm reuse, Pro sheet, checkout/trial first paint, in-place refresh. Uncommitted at that time: active-session Back/exit confirmations. Planned: 2.11 opt-in formative local grading and 2.7 result latency. Queue/plan/picture/resume extraction blocks were byte-identical across that branch, its dirty snapshot and main (SHA-256 prefixes `7f1e76a1c8b5d3eb`, `adb73d9649cc79aa`, `5104677c38fe506b`). Re-run the §3 programs on the reconciled candidate before implementation acceptance. Performance status itself is owned by [its checklist](../perf-pwa-android-backend/tasks.md); this snapshot is not updated here.
