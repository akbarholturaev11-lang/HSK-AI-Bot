# Evidence and decision basis

Current reconciliation (2026-12-02): GitHub main `434c7af3b557dd147ff1977abf7c13d7d4e985cd`, merged into this planning branch without conflicts, and private aggregate archive `cd485bb` (2026-12-02 04:30 UTC). The earlier 2026-12-01 audit used main `62917566` and archive `bee4e6a`; its owner-local memo is absent here and its magnitudes below remain historical. Rechecked figures and provenance are in `.claude/private/learning-loop-experiment-audit-2026-12-02.md` (git-ignored).

Sections 2, 3, 8 and 9 retain the historical `d7e91f42` audit (2026-11-28), with line references at that revision unless stated otherwise. The private archive was read without refreshing or mutating it. No production SQL or raw learner rows were read: this environment has no production DB binding or populated local database, and the owner continued without DB access on 2026-12-01. Competition rates and account-level sequence measures therefore remain unavailable (§5, §10), rather than fabricated results.

## 1. Product evidence

| Claim | Evidence class | Permitted conclusion |
| --- | --- | --- |
| Repetitive lessons are tiring | Direct owner/learner report, reaffirmed 2026-11-28 | Accepted product problem; prevalence and effect size unknown. |
| Learners lack a verified knowledge/can-do view | Source: no such view except HSK1 part 3 in the sales arm (§4) | Existing records constrain what the proposed feedback may claim. |
| Short goal profiles lose retrieval | Reproducible planner execution (§3) | Keep one retrieval opportunity when a legal slot exists. |
| Social drives retention here | Stored participation/reward facts exist, but no effect analysis (§5) | Unknown; analyze existing records before selecting the follow-up. |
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

| Mechanism | Existing source and limitation | Planned use and evaluation |
| --- | --- | --- |
| Knowledge collection | Profile shows XP, streak, league, weekly XP, completed parts, mistakes and accuracy (`study_miniapp_service.py:172`). `course_word_mastery` is keyed by user/skill/word, with a 0/1/3/7/21-day ladder (`course_word_mastery.py:23,30`; `course_word_mastery_service.py:81`). Drills/adaptive and resolved-mistake handoff populate it; caller correctness lacks universal unaided-answer provenance (§10). | [D5](design.md#d5-personal-knowledge-collection-read-only-evidence-projection) separates exposure/scheduling from dated same-skill evidence. Collection use and deltas are treatment feedback; common recall probes supply comparative knowledge evidence. |
| Personal mission | Onboarding stores goals, daily minutes and focus (`course_miniapp_profile`); planner goal weights exist (`course_lesson_plan_service.py:57–72`). All 746 parts have UZ/RU/TJ subtitles and 743 have scene dialogues. Can-do/next-outcome currently exists only at HSK1 part 3 in `sales_value_v1` (`miniapp_entitlements.py:110`). Material coverage does not establish ability. | [D6](design.md#d6-personal-mission) maps a reviewed objective to the actual task and rubric. Common unaided application probes assess the loop; demonstrated can-dos remain scoped treatment feedback. |
| Curiosity | Existing next-part sheet, streak screen, deterministic 5/10/20 XP chest (`course_gamification_service.py:366–378`) and rank-up/result view (`course-v3.html:3097–3135`) lack a goal-framed question about the next lesson. | [D7](design.md#d7-curiosity-at-the-existing-hand-offs) ties the question to deliverable lesson content. Next-part start within 24 h, week-2 qualified days and D1 are secondary signals, not proof of learning or curiosity's isolated effect. |
| Social | Weekly XP ranking, lifetime-XP league labels, rivalry bar, referrals and async duels (§5). Dedicated participation/result-view projection is absent. | [D12](design.md#d12-healthy-competition--next-priority-equal-in-this-experiment) keeps social equal and uses an existing-data analysis to select the next priority. No causal effect is established. |

All 746 admitted parts: HSK 2.0 levels 1–4 have 63/72/109/181 parts and HSK 3.0 levels 1–3 have 103/73/145, with 4,694 active-word entries in total; 743 parts have scene dialogues.

## 5. Duels and social on current main

- Creation: Mini App `friendChallenge` (`course-v3.html:7545`) posts the opponent's Telegram ID from the visible rating/referral list. Android resolves an opaque ref only inside the caller's leaderboard or referrals (`android_features.py:1860`). The PWA hides the duel actions (`course-v3.html:7780`).
- Content: ten mock questions from the player's own level and completed plus current part (`completed_lessons_count + 1`, `course_challenge_service.py:104–134`). The winner is decided by percentage, with ties when equal. Wrong answers go to Mistakes (`:490`).
- Rewards and limits: 6 XP complete, 24 XP win, 12 XP tie, 15-minute cooldown per challenger (`:21–25`). The service attempts bot notification when a bot is provided (`:325–327,374–375`); delivery is not persisted as participation evidence. Pending and accepted challenges have no expiry.
- Available facts: `app/db/models/course_challenge.py:10–47` persists participants/status/winner and creation/acceptance/completion times. `app/services/course_gamification_service.py:112–138` emits XP/league events, and `course_challenge_service.py:496–516` records duel awards. Dedicated impression/invite-seen/result-seen metrics and a competition report are missing. Rankings sort weekly XP; league labels use lifetime XP thresholds (`course_gamification_service.py:29–63,297–331`), not recorded historical promotion outcomes.
- Archive coverage checked on 2026-12-02: keys and string values in all **364 canonical full-analytics JSON snapshots** at `cd485bb` contain no duel/challenge/league/ranking/leaderboard/rivalry metrics or `xp_earned`. This is absence from the archive, not zero participation or absence from production tables. Requested participation, repeat and post-win/loss rates remain **unavailable** pending [task 1.2](tasks.md). Full-table analysis must include all statuses rather than the 20-row UI list (`course_challenge_service.py:250–274`). Without result-view timestamps it can measure post-resolution associations, not reactions to seeing victory/defeat; D12 defines mature windows and the resolution anchor.

Low traffic alone cannot establish ineffectiveness or a simultaneous-matchmaking bottleneck for asynchronous duels. Research (§7) motivates evaluation, not a local effect claim; healthy competition remains the next priority.

## 6. Private aggregate archive — magnitudes only

- Daily active learning accounts are in the **tens** and fell from late October to November. Weekly engaged accounts number under one hundred. New registrations are in the tens per week, and new learners who start lessons fewer still.
- Registration-cohort D7 return is in the low single-digit percent; recent weekly D7 is often zero. This raises a missingness risk for delayed probes, but does not estimate response coverage among capability-enrolled learners. D10 requires missing-response bounds.
- Attributed lesson completions are highest on Android, then Telegram, then the iPhone PWA. Android installs are spread over many versions. Desktop has almost no active learners.
- `sales_value_v1` (can-do + next-outcome bridge) assigned only tens of learners in a month, and about one in ten treatment learners saw the bridge. A large first-checkpoint gap arose **before** exposure, so it cannot be attributed to that bridge. The snapshot does not isolate sampling variation from other imbalance; assignment and exposure need separate denominators.
- Bot feedback categories are price and limits. The taxonomy has no "repetitive" category, so this neither confirms nor refutes boredom.
- The archive lacks per-account qualified-day distributions, competition metrics and answer/help sequences. §10 states the power limits; task 1.2 records available reads and missing inputs before substantial implementation, with unresolved calibration checked before activation.

## 7. External research used

- Retrieval and spacing: Karpicke & Roediger, *Science* 2008 ([doi](https://doi.org/10.1126/science.1152408)); testing helps retention and also changes learning, so probes are interventions.
- Curiosity: Gruber, Gelman & Ranganath, *Neuron* 2014 ([PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC4252494)) reports memory benefits during high-curiosity states in its study task. This motivates testing question framing and prediction pauses; it does not establish their effect in HSK AI.
- Can-do evidence: [NCSSFL-ACTFL Can-Do Statements](https://www.actfl.org/educator-resources/ncssfl-actfl-can-do-statements) pair "I can" statements with performance evidence. The motivation link is mainly goal-setting research, not a controlled trial.
- Gamification: [Sailer & Homner 2020](https://link.springer.com/article/10.1007/s10648-019-09498-w) finds small positive effects, with competition/collaboration among the moderators. It does not evaluate these duels.
- Social benchmark: [Duolingo Friends Quests](https://blog.duolingo.com/friends-quests/) reports higher completion among learners following friends (5.6×); the association does not isolate a feature effect.
- Variance reduction: [CUPED, Deng et al. 2013](https://exp-platform.com/cuped/); the same metric before the experiment is usually the strongest covariate.
- Data quality: [SRM taxonomy](https://www.microsoft.com/en-us/research/publication/diagnosing-sample-ratio-mismatch-in-online-controlled-experiments-a-taxonomy-and-rules-of-thumb-for-practitioners/).

Octalysis supplied a mechanism checklist, not effectiveness evidence. The resulting scope and exclusions are recorded in the proposal and design.

## 8. Minimal storage and verification (at `d7e91f42`)

`CourseMiniAppEvent` canonical uniqueness can hold the authoritative assignment. Existing practice nonce/digest and adaptive first-answer snapshots are reusable patterns, but their stores do not fit: practice is HSK 2.0/Smart-gated, `CourseAttempt` needs a legacy lesson FK, and adaptive is review-only with short retention. One neutral receipt table is justified; no synchronized course cursor is needed.

Earlier verification: the planner/card/retention/adaptive suite ran 87 tests with two PostgreSQL concurrency skips (`tests/test_course_adaptive_lesson_service.py:590–603`). The adaptive JS module and seven Chromium learning-result tests also passed. Command: `python3 -m unittest tests.test_course_lesson_plan_service tests.test_course_card_contract tests.test_course_retention_review tests.test_course_adaptive_lesson_service -q`; `node tests/test_course_adaptive_pwa.js`. This revision is documentation-only and reran no runtime tests.

## 9. Performance branch compatibility snapshot (2026-11-28)

Read-only comparison: local `codex/perf-group2-20261123` HEAD `550343d2` against main `6bc754ea`. Committed: Dictionary/Phrases cover, slow-start skeletons, Rating warm reuse, Pro sheet, checkout/trial first paint, in-place refresh. Uncommitted at that time: active-session Back/exit confirmations. Planned: 2.11 opt-in formative local grading and 2.7 result latency. Queue/plan/picture/resume extraction blocks were byte-identical across that branch, its dirty snapshot and main (SHA-256 prefixes `7f1e76a1c8b5d3eb`, `adb73d9649cc79aa`, `5104677c38fe506b`). Re-run the §3 programs on the reconciled candidate before implementation acceptance. Performance status itself is owned by [its checklist](../perf-pwa-android-backend/tasks.md); this snapshot is not updated here.

## 10. Corrections checked on 2026-12-02

**Knowledge:** `app/db/models/course_word_mastery.py:26–30,53–60` distinguishes recognition and pronunciation; `tests/test_course_word_mastery_service.py:229–235` verifies independence. `course_word_mastery_service.py:81–95` schedules on local dates; crossing `due_on` changes no evidence, and consecutive local dates need not be ≥24 elapsed hours apart. Lines 314–325 trust caller correctness; the model lacks first-answer/help/source provenance. `course_mistake_service.py:1583–1605` feeds repaired words into mastery, without proving independent speech. These facts support D5's skill-specific evidence and separate due-review status; neither maximum box nor a high legacy box establishes verified recall.

**Promise delivery:** `course_lesson_plan_service.py:276–309` may omit optional work, so subtitle/dialogue availability alone cannot guarantee a promised task. D6–D7 bind the promise to actual admitted teaching, task, response mode and rubric, with title fallback when the mapping is unavailable. A tile response does not test unrestricted speaking; assisted repair is practice rather than first unaided demonstration.

**Stop proof:** the old ≤15 s config cache plus 60 s *after response arrival* allowed more than 75 s after OFF when delivery was delayed. D4 instead anchors <45 s at client request send and retains ≤15 s hard server cache age: worst-case start permission is <60 s after committed OFF. Receipt evidence retention (90 days) is separate. This is a logical correction; D4 and acceptance task 5.3 own delayed-response, restart, clock/suspend/offline and in-flight verification.

**Enrollment:** shadow "assigns" conflicted with first capable enrollment after T0. D9 separates disposable shadow previews (`shadow_seen_at`) from `ab` activation T0 and production enrollment (`ab_enrolled_at`). Production enrollment anchors pre-period/outcome windows; OFF/restart does not re-randomize existing membership.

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

Task 1.2 performs available baseline reads and sensitivity before substantial coding, with missing inputs and an initial feasibility decision. Task 4.4 prepares reproducible simulations and a draft protocol; 6.1 alone runs production shadow, resolves calibration/activation conditions and freezes the final horizon/protocol before T0. D11 owns precision and the inconclusive/harm-and-direction or defer decision. A non-significant small experiment cannot certify no harm.

**Verification boundary:** current work is planning and read-only arithmetic/source/archive audit only. Graphify is not installed; affected contracts were traced directly in the cited models, writers, planner and tests. Existing audit scripts/runtime tests above are historical; this revision does not rerun or claim them. Strict OpenSpec and relative-link/diff checks validate documents, not pedagogy, stopping behavior or product effectiveness.

### Business-goal clarification: learning value should increase paid Pro conversion

Owner clarification (2026-12-02): useful, visible learning should build interest, reduce the need to compel study and increase paid Pro conversion through perceived educational value. This is the proposed causal chain; learning-days MDE does not establish purchase-conversion power.

Existing source supports reuse rather than a new sales system: `app/admin_api/pwa_analytics_android_pro.py:1–7,44–82` defines canonical account/attempt funnel stages, verifies paid against ledger-approved payments, separates reversals and counts unlinked first payments. `app/admin_api/pwa_analytics_pwa_pro.py` provides the PWA attempt projection. [Value-first design](../value-first-learning-pro/design.md) distinguishes first paid Pro from trials, grants, renewals and course unlocks and preserves the historical sales cohort; that existing handoff is unchanged. Canonical payment ownership is joined in `app/services/admin_miniapp_service.py:1269–1274`; manual approval and grant are atomic in `app/services/admin_payment_review_service.py:72–111`, and verified Lava grant/linkage in `app/services/lava/ledger.py:152–252`. `app/repositories/payment_repo.py:271–295` records approval time; submission time is not a substitute (`admin_miniapp_service.py:575–582`). First-ever eligibility must retain prior refunded/charged-back purchases as prior-paid: the currently-approved-only finance history cannot be reused wholesale for this purpose. Current source does not establish that the experiment-level baseline-eligible payment join/report is already implemented or complete.

D10/D11 define purchase conversion within this experiment using a frozen baseline-eligible denominator and verified payment ownership/time; attempt funnels retain their diagnostic denominators. Baseline purchase frequency, prior-paid history and cross-surface joins remain to be verified. Until then commercial increment is unavailable/inconclusive, and more study or result views cannot establish sales uplift. Pricing, offers, access, Play policy, reminders and the existing sales bridge stay under their existing contracts.

## 11. Changes on screen while the experiment runs

- 2026-12-25 (owner's request, PR 505, web at deploy, Android with its next release): the result's second step left the dark stage for the light layout of the result before it. The mission, its status, its mode, the example and the receipts are the same. Two lines differ for treatment members: a sentence that only repeats the example's translation is not drawn, and the goal line shows the words of the level (`recognition_coverage`) for every goal, not only for the exam. The progress line of the lesson, the chest after a lesson and the first freeze reach both arms alike. An analysis that spans this date should be able to split on it.
- 2026-12-25 (owner's request, web at deploy, Android dictionary with its next release): the Uzbek of 不客气 and 不谢 said «iltimos» (please) and is now «arzimaydi». Four HSK 1 parts of the Uzbek content show the corrected words as an option or in the scene of `hsk1.respond_thanks.v1`, in both arms; answers, keys, item ids and versions are the same. The compiler rebuilt every artifact, because the review stamp covers the whole catalogue; an issued receipt keeps its own snapshot.
- 2026-12-25 (owner's request, web at deploy, Android dictionary with its next release): 77 wrong or misspelled translations of the old HSK 1 course were corrected (`localization/baselines/reviewed_hsk1_translations.json`). Learning Loop scenes, options and probes of HSK 1 show the corrected words in both arms; Chinese, pinyin, correct choices, item ids and versions are the same. Three reviewed display corrections (`state_workplace`, `describe_table` line 1, `state_arrival_transport`) are now in the lesson itself and left the catalogue. The compiler rebuilt every artifact; an issued receipt keeps its own snapshot.
- 2026-12-26 (owner's request, web at deploy, Android dictionary with its next release): wrong or misspelled translations of HSK 2-4, and a few left in HSK 1 and HSK 3.0, were corrected (`localization/baselines/reviewed_course_translations.json`). Scenes, options and probes show the corrected words in both arms; Chinese, pinyin, correct choices, item ids and versions are the same. Reviewed display corrections that are now in the lesson itself left the catalogue. The compiler rebuilt every artifact; an issued receipt keeps its own snapshot.
