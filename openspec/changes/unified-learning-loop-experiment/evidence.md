# Evidence and decision basis

Current reconciliation (2026-12-02): GitHub main `434c7af3b557dd147ff1977abf7c13d7d4e985cd`, merged into this planning branch without conflicts, and private aggregate archive revision `cd485bb` (2026-12-02 04:30 UTC). The earlier 2026-12-01 audit used main `62917566` and archive `bee4e6a`. Sections 2, 3, 8 and 9 come from the earlier `d7e91f42` audit (2026-11-28) and are kept as historical evidence; line numbers there refer to that commit. The earlier owner-local memo is not present in this checkout; its magnitudes below are historical. Rechecked exact figures and archive provenance are in `.claude/private/learning-loop-experiment-audit-2026-12-02.md` (git-ignored), not here. No production SQL or raw learner rows were read: on 2026-12-01 the owner chose to continue without database access, so duel and per-account sequence measures remain tasks. This environment has no production DB binding or populated local database. The connected private archive was read, not refreshed or mutated. No production query or metric result is fabricated.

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
| Knowledge collection | Profile stats: XP, streak, league, weekly XP, completed parts, mistakes, accuracy (`study_miniapp_service.py:172`). `course_word_mastery` per user/skill/word with box 0–4 on 0/1/3/7/21 days (`course_word_mastery.py:23,30`; `course_word_mastery_service.py:81`). Written by drills/adaptive and resolved-mistake handoff; correctness is client-reported (`course_word_mastery_service.py:324`). | Any learner-facing view of known words; skill-specific verified evidence and due-review prompt. | Effort (XP) is visible; knowledge is not. No felt competence and no reason to come back for due words. | Separate historical exposure/scheduling from receipt-verified same-skill recall, with dated evidence and a due-review label; result/Profile reuse the existing drill (D5). | Not an outcome by itself. Indirect: qualified days and recall probes; descriptive: due-review use and newly verified same-skill recall in treatment. |
| Personal mission | Onboarding goal, goals, daily minutes, focus (`course_miniapp_profile`); planner goal weights (`course_lesson_plan_service.py:57–72`). All 746 parts have UZ/RU/TJ `subtitle` and 743 have scene dialogues (`course_v3_data/*/lesson_*.json`). Can-do + next outcome only in `sales_value_v1` at HSK1 part 3 (`miniapp_entitlements.py:110`). | Per-part can-do for every part; goal-specific framing; evidence of performing it. | Learners do not see what the lesson lets them do in real life, so the work feels abstract. | Compile a reviewed `can_do` sidecar from subtitle + scene + one line; goal selects emphasis; *demonstrated* only after first unaided mission success (D6). | First unaided application rate on common probes; demonstrated can-dos per enrolled learner (treatment descriptive). |
| Curiosity | Next-part sheet, streak screen, reward chest (deterministic 5/10/20 XP, `course_gamification_service.py:366–378`), rank-up; result screen at `course-v3.html:3097–3135`. | A reason to want the next part: an open question tied to the learner's goal. | Continuing feels like more of the same. | Next-part question in the existing continue sub-label and sheet; prediction pause in scenes (D7). | Next-part start within 24 h after a result (secondary), week-2 qualified days, D1. |
| Social | Weekly XP league and rivalry bar; referrals; async duels (§5). | Dedicated participation/result-view projection; PWA access; expiry. | Unknown whether duels help or are ignored. | Keep equal; descriptive read; decision gate (D12). | Descriptive only until a separate interference-aware design. |

All 746 admitted parts: HSK 2.0 levels 1–4 have 63/72/109/181 parts and HSK 3.0 levels 1–3 have 103/73/145, with 4,694 active-word entries in total; 743 parts have scene dialogues.

## 5. Duels and social on current main

- Creation: Mini App `friendChallenge` (`course-v3.html:7545`) posts the opponent's Telegram ID from the visible rating/referral list. Android resolves an opaque ref only inside the caller's leaderboard or referrals (`android_features.py:1860`). The PWA hides the duel actions (`course-v3.html:7780`).
- Content: ten mock questions from the player's own level and completed plus current part (`completed_lessons_count + 1`, lines 104–134) (`course_challenge_service.py:104`). The winner is decided by percentage, with ties when equal. Wrong answers go to Mistakes (`:490`).
- Rewards and limits: 6 XP complete, 24 XP win, 12 XP tie, 15-minute cooldown per challenger (`:21–25`). A bot notification is sent. There is no expiry for pending or accepted challenges.
- Measurement: `app/db/models/course_challenge.py:10–47` persists participants/status/winner and creation/acceptance/completion times. `app/services/course_gamification_service.py:112–138` emits XP/league events, and `course_challenge_service.py:496–516` records duel awards. Thus "no analytics" was too broad; dedicated invitation/view/result-seen metrics and a competition report are missing. Their effect on return or knowledge is **unknown**. Rankings sort weekly XP; league labels use lifetime XP thresholds (`course_gamification_service.py:29–63,297–331`), not proved historical promotion outcomes.
- Research context: a gamification meta-analysis (Sailer & Homner, 2020) finds small positive effects, strongest when competition is combined with collaboration. Duolingo reports learners who follow friends are 5.6× more likely to finish, a correlation that does not isolate the feature. Low traffic alone cannot establish failure or a matchmaking bottleneck: these duels are asynchronous. Research is rationale for evaluation, not product effect evidence.

## 6. Private aggregate archive — magnitudes only

- Daily active learning accounts are in the **tens** and fell from late October to November. Weekly engaged accounts number under one hundred. New registrations are in the tens per week, and new learners who start lessons fewer still.
- Registration-cohort D7 return is in the low single-digit percent. Recent weekly D7 is often zero. Delayed recall probes for new learners will therefore be mostly missing; bounds are mandatory.
- Attributed lesson completions are highest on Android, then Telegram, then the iPhone PWA. Android installs are spread over many versions. Desktop has almost no active learners.
- `sales_value_v1` (can-do + next-outcome bridge) assigned only tens of learners in a month, and about one in ten treatment learners actually saw the bridge. A large first-checkpoint gap arose **before** exposure, which shows the noise scale at this sample size. Exposure must be measured, and small-n differences must not be read as effects.
- Bot feedback categories are price and limits. The taxonomy has no "repetitive" category, so this neither confirms nor refutes boredom.
- The archive has no per-account qualified-day distribution, no duel data and no answer/help sequences. These gaps drive the pre-implementation task 1.2; later shadow refinement in 4.4 cannot replace it.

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

## 10. Corrections checked on 2026-12-02

**Knowledge:** `app/db/models/course_word_mastery.py:26–30,53–60` explicitly distinguishes recognition and pronunciation; `tests/test_course_word_mastery_service.py:229–235` verifies independence. `course_word_mastery_service.py:81–95` schedules on local dates; merely crossing `due_on` changes no evidence, and even consecutive local dates need not be ≥24 elapsed hours. Lines 314–325 trust caller correctness; the model has no first-answer/help/source provenance. `course_mistake_service.py:1583–1605` can feed repaired words into mastery, not prove independent speech. Consequently neither maximum box nor a high legacy box justifies a verified learner-facing claim. D5 uses the already planned receipt/event evidence and leaves SRS scheduling alone.

**Promise delivery:** source subtitle/scene coverage is material availability, not capability evidence. `course_lesson_plan_service.py:276–309` may omit optional work. D6–D7 therefore require a checked mapping from the actual admitted next-part version/objective/mode through teaching, legal application task and rubric. No task/capacity means title fallback, not an unfulfilled teaser. First unaided tile success is evidence for that task mode, not unrestricted speaking ability. Assisted repair is still useful practice.

**Competition coverage actually checked:** recursively inspected keys and string values in all **364 canonical full-analytics JSON snapshots** at archive `cd485bb`; none contains duel/challenge/league/ranking/leaderboard/rivalry metrics (or `xp_earned`). Overlapping snapshots are not summed. This is a verified absence in this archive, not zero participation or absence from the production tables. The requested real rates remain **unavailable** pending the bounded aggregate read in D12/task 1.2. That read uses existing challenge and XP rows, all statuses (the UI list is capped at 20), mature repeat and post-resolution windows. Without result-view timestamps it cannot measure reactions to *seeing* victory/defeat. No new social subsystem or premature efficacy conclusion is justified. Healthy competition remains next priority.

**Stop proof:** the old ≤15 s config cache plus 60 s *after response arrival* allowed more than 75 s after OFF, including delayed response delivery. D4 now anchors <45 s at client request send and retains ≤15 s hard server cache age. Worst case is <60 s after committed OFF. Receipt evidence retention (90 days) is unrelated to permission to start. Validate delayed response, cache-boundary, worker-restart, suspend/resume and known-offline cases before release; this is a logical correction, not an implemented stop test.

**Enrollment:** old shadow "assigns" conflicted with first capable enrollment after T0. D9 now separates disposable shadow previews (`shadow_seen_at`) from `ab` activation T0 and first capable production enrollment (`ab_enrolled_at`). Shadow days do not consume the outcome or pre-period windows. No existing A/B membership is re-randomized after OFF/restart.

### Power sensitivity calculated before implementation

The latest archive was re-read: weekly engaged accounts remain in the **tens**, and recent weekly registrations in the **tens**. These are historical aggregate counts, not unique capable experiment arrivals. Do not multiply DAU/WAU by days/weeks: many accounts repeat, capable versions are unknown, and the same user enrolls only once. The archive cannot yield per-account primary variance, the pre-period covariance, capable arrivals or exposure fraction. Exact calibrated power remains **UNCALIBRATED**; traffic does not prove that *no* useful effect can be detected.

For a balanced account-randomized comparison, two-sided α=.05 and 80% target power, the normal approximation is `MDE ≈ (z(.975)+z(.8)) × 2 × residual_SD / sqrt(N) = 5.6032 × residual_SD / sqrt(N)`, where **N is total distinct enrolled mature accounts**, not per arm. CUPED gains are zero in this calculation unless measured. Since the primary is bounded in [0,7], unadjusted SD ≤3.5. The following **synthetic sample sizes are sensitivity scenarios, not observed/forecast enrollment**:

| Total N | Detectable difference in residual SD | Conservative detectable days at SD=3.5 |
| ---: | ---: | ---: |
| 80 | 0.626 | 2.193 |
| 160 | 0.443 | 1.550 |
| 400 | 0.280 | 0.981 |

A 0.5-SD gain needs about 126 total accounts; 0.25 SD about 503 (round up to an even balanced total, 504). Under the conservative SD bound, detecting +0.5 qualified day needs approximately 1,540 balanced accounts. These numbers show why a small improvement cannot be promised at the available traffic magnitude; a large effect may be detectable. They are planning approximations, not exact small-sample guarantees, non-inferiority proof, or a claim that those accounts can arrive in the chosen horizon. CUPED/stratification can help but never create independent learners.

Reproduce without a DB or package dependency:

```sh
python3 - <<'PYPOWER'
from math import ceil, sqrt
from statistics import NormalDist
c = 2 * (NormalDist().inv_cdf(.975) + NormalDist().inv_cdf(.8))
for n in (80, 160, 400):
    print(n, round(c/sqrt(n), 3), round(3.5*c/sqrt(n), 3))
for d in (.5, .25):
    print('balanced N for standardized effect', d, 2*ceil((c/d)**2/2))
print('balanced N for +0.5 days at SD=3.5', 2*ceil((3.5*c/.5)**2/2))
PYPOWER
```

Task 1.2 obtains the missing baseline distribution/coverage under read-only access and freezes a meaningful absolute effect and maximum affordable horizon before substantial coding. Account-level simulation then checks the stratified estimator, sparse new cohort and harm margins; pre-period adjustment must be fit without using post-treatment outcomes. If inputs stay unavailable or the sample cannot resolve the meaningful effect, record an explicitly inconclusive/harm-and-direction scope or defer the test. A non-significant small experiment cannot certify no harm. Shadow later checks delivery and operational integrity; it is not permission to postpone every cheap analytic check until after implementation.

**Verification boundary:** current work is planning and read-only arithmetic/source/archive audit only. Graphify is not installed; affected contracts were traced directly in the cited models, writers, planner and tests. Existing audit scripts/runtime tests above are historical; this revision does not rerun or claim them. Strict OpenSpec and relative-link/diff checks validate documents, not pedagogy, stopping behavior or product effectiveness.

### Business-goal clarification: learning value should increase paid Pro conversion

Owner clarification (2026-12-02): the goal is genuine interest in useful, visible learning, reducing the need to compel study, and increasing paid Pro conversion through perceived educational value. This is the intended causal chain, not evidence that it already works. The current learning-days MDE says nothing about power for rare purchases.

Existing source supports reuse rather than a new sales system: `app/admin_api/pwa_analytics_android_pro.py:1–7,44–82` defines canonical account/attempt funnel stages, verifies paid against ledger-approved payments, separates reversals and counts unlinked first payments. `app/admin_api/pwa_analytics_pwa_pro.py` provides the PWA attempt projection. [Value-first design](../value-first-learning-pro/design.md) distinguishes first paid Pro from trials, grants, renewals and course unlocks and preserves the historical sales cohort; that existing handoff is unchanged. Canonical payment ownership is joined in `app/services/admin_miniapp_service.py:1269–1274`; manual approval and grant are atomic in `app/services/admin_payment_review_service.py:72–111`, and verified Lava grant/linkage in `app/services/lava/ledger.py:152–252`. `app/repositories/payment_repo.py:271–295` records approval time; submission time is not a substitute (`admin_miniapp_service.py:575–582`). First-ever eligibility must retain prior refunded/charged-back purchases as prior-paid: the currently-approved-only finance history cannot be reused wholesale for this purpose. Current source does not establish that the experiment-level baseline-eligible payment join/report is already implemented or complete.

D10/D11 specify a new **reporting contract within this same planned experiment**, not a second sales experiment: seven-day enrollment-anchored first-purchase conversion, frozen eligible account denominator, verified canonical payment ownership/time, uncertainty and reversal guardrails. Existing exposure/attempt funnels remain diagnostics under their own denominators. Do not select only checkout viewers or infer sales uplift from curiosity, result views or more study. If baseline purchase frequency, eligibility/history or cross-surface joins cannot be verified, commercial increment remains unavailable/inconclusive; no claim that learning improvement automatically raises sales. No change to prices, offers, access, Play policy, reminders or the existing sales bridge is required.
