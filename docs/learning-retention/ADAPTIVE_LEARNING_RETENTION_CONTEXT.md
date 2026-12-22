# HSK AI — Adaptive Learning & Retention: shared context

> One context file for this work direction (state, evidence matrix, task
> catalog, decisions, next step). Checklists live only in the OpenSpec
> `tasks.md` of each implemented change. Read at session start; update
> "Current state" and the catalog at session end.

## Goal

Make HSK AI learn from each learner's actions, take individual learning
decisions, and help regular study — by reusing, fixing or completing the
existing mechanisms, never by building a parallel system. The owner's brief
(2026-12-13) lists nine mechanisms (3.1–3.9) and the priority P0 → P3.

**Working rule for this direction (owner, 2026-12-13):** do not spread the
effort across every item at once. Keep one catalog, then finish one verified
task at a time with tests, before starting the next.

## Baseline

- Audited source: `origin/main` `03f4377e5` (2026-12-13).
- Authorities: `AGENTS.md`, `AI_RULES.md`, `PROJECT_MEMORY.md`,
  [Learning Loop](../../openspec/changes/unified-learning-loop-experiment/tasks.md),
  [adaptive lesson](../../openspec/changes/course-adaptive-lesson-engine/tasks.md),
  [analytics integrity](../analytics/ANALYTICS_INTEGRITY_IMPLEMENTATION_PLAN.md),
  Smart Reminder changes under `openspec/changes/smart-reminder-*`.
- Evidence levels used below: **code** = read in source on the baseline;
  **test** = an existing test asserts it; **runtime/prod** = observed in a
  deployed environment. Nothing below is marked runtime/prod unless stated.

## Evidence matrix (2026-12-13)

| # | Mechanism | Exists? | What is there (evidence) | Confirmed gap |
|---|---|---|---|---|
| 3.1 | Knowledge profile / adaptive engine | Partial, several parts | Word × skill SRS `course_word_mastery` (recognition, pronunciation; `app/db/models/course_word_mastery.py:23-30`). Mistake targets + in-lesson adaptive review ≤3 items (`app/services/course_adaptive_lesson_service.py`, flag `COURSE_ADAPTIVE_ENABLED` default false, `app/config.py:141`). Learning Loop knowledge collection, probes, planner (treatment arm only, experiment paused, tasks 7.4). | No single learner profile: SRS, adaptive targets and Loop evidence are separate stores by design. Difficulty fit ("too easy/too hard") is not measured anywhere outside the experiment. Production flag state of adaptive review not verified. |
| 3.2 | Spaced repetition / retention | Yes (Leitner) | Boxes 0→1→3→7→21 days, wrong → box 0, correct advances only when due (`course_word_mastery_service.py:81`). Practice mixes ≤4 due reviews per drill (`:45`). Callers: practice (Telegram/PWA/Android), voice, mistake-review closure, Learning Loop receipts. | **Every review overwrites the row (`_schedule`, `:283`); no per-review evidence is kept anywhere (no review-log model in `app/db/models/`).** Recall at a scheduled review, lapse rate per interval, recall after a break and over-review cannot be measured, so the 1/3/7/21 intervals were never calibrated and FSRS/HLR cannot be compared. Practice recognition is client-graded; provenance is not recorded. |
| 3.3 | Learning Loop | Yes, large | `unified-learning-loop-experiment`: scenes/missions, probes, receipts, planner, Admin report; 21 tasks done, 6.1–6.3 and 7.4 open; owner pause in force. | Not to be duplicated. Remaining work is owner-gated (shadow/T0). |
| 3.4 | Lifecycle states (new / regular / declining / at-risk / dormant / reactivated) | No | Only `users.last_active_at` (any bot interaction, `app/repositories/user_repo.py:137`) and Smart Reminder gap tones. Access state (Free/Trial/Pro) is separate (`app/services/entitlements/`) — correct separation. | No lifecycle classification, no reactivation definition, no at-risk segment. Can be derived from existing server XP days (`course_xp_events.activity_date`) without new capture. |
| 3.5 | Smart Reminder | Yes, large | Orchestrator, consent, cadence, shadow, analysis with verified study after attempt (`smart_reminder_analysis.py`). Content picks `daily / streak / comeback / long_break` by gap and streak (`smart_reminder_messages.py:64`). | Content does not use due review words or the unfinished lesson (brief 3.5). 18 orchestrator tasks open (`smart-reminder-account-orchestrator`). |
| 3.6 | Habit formation | Partial | Course streak (local day, display resets to 0 when broken, `course_gamification_service.py:61,203`), longest streak, weekly XP league, streak target (7/14/30/50). | No streak freeze or repair: one missed day resets to 1. Cosmetic "energy" (derived from weekly XP, never blocks study, `:205`) and an XP-for-XP "reward chest" (`:204`) are rewards without learning value. Second, legacy bot streak `users.daily_practice_streak` (UTC day, `daily_practice_service.py:32`) is what the admin user card shows as `streak` (`app/main.py:1891`) — two streak sources. |
| 3.7 | Onboarding / activation | Yes | Onboarding pages and goal selection; Starter 0 foundation funnel; PWA/handoff activation metrics (analytics R2). | Not re-audited end to end in this session; open tasks in `android-li-guest-onboarding`, `analytics-pwa-activation`. |
| 3.8 | Visible progress | Partial | Lessons/levels, XP, streak; Loop "My words" block (treatment arm only, paused). | Outside the experiment learners see no real knowledge progress (mastered/fading words, fixed mistakes, weekly change). |
| 3.9 | Analytics | Yes, large | DAU/WAU/MAU per platform, D1/D7 `retention` and `return_retention` (`app/admin_api/pwa_analytics_learning.py:109`), funnels, finance, activation, Smart Reminder outcome facts, Loop report. | D14/D30 absent (D30 removed by owner 2026-11-09, `ANALYTICS_INTEGRITY_IMPLEMENTATION_PLAN.md:591`), no DAU/MAU ratio, no reactivation rate / current-user retention, **no Knowledge Retention metric** outside the experiment. |

### Platform matrix for the mechanisms above

Shared backend owns SRS, adaptive plans, streak/XP, Loop and analytics; the
clients render. Telegram Mini App and iPhone PWA share `course-v3.html`;
Android Direct/Play share one implementation (checkout differs only).
macOS/Windows are frozen (base path). Bot chat lessons keep the base path.
Real-device acceptance for every row is the owner's and is not claimed here.

## Operational risk found during the audit

- `PROJECT_MEMORY.md:156`: the production `postgres-volume` is 500 MB, held
  ~340 MB on 2026-11-10 and grew ~130 MB/month — on that trend it fills around
  mid-December 2026. A full volume stops every write (lessons, payments).
  **Not verified now:** reading production database stats was refused in this
  session's permission mode. Owner action: check the volume and grow it or
  remove bulk data before it fills. Any new table in this direction must be
  storage-bounded by design until then.
- 2026-12-13: the owner grew the Postgres volume to 1 GB. At the recorded
  ~130 MB/month it would fill again around May 2027; new tables stay bounded.

## Task catalog (priority by evidence)

Status: **done** (merged and tested), **in progress**, **planned**,
**blocked** (needs an owner decision or access).

| ID | Pri | Task | Why now | Status |
|---|---|---|---|---|
| ALR-01 | P0 | SRS review evidence + Knowledge Retention metric (OpenSpec `course-srs-review-evidence`) | Measurement-first: evidence is lost every day it is not captured; every later SRS/adaptive decision (interval calibration, FSRS/HLR comparison, difficulty fit) depends on it. Storage-bounded daily per-learner aggregates. | done (merged `862d7f91f`; production observation open) |
| ALR-00 | P0 | Verify production Postgres volume headroom | Platform-wide write outage risk (see above). | done (owner grew the volume to 1 GB, 2026-12-13) |
| ALR-02 | P0 | Learner lifecycle read model (new, current, at-risk, dormant, reactivated) + reactivation rate and D14/D30 in Admin (OpenSpec `learner-lifecycle-states`) | Retention analysis and reminder strategy need it; derived from the existing D5 verified return evidence, so no new capture. | done (merged `e4f5b6e65`) |
| ALR-03 | P1 | Interval calibration of the Leitner schedule from ALR-01 data (target recall band per box; lapse to box−1 vs box 0) | Only after ≥4 weeks of ALR-01 evidence; FSRS/HLR only if it shows a measurable gain. | planned (data-gated) |
| ALR-04 | P1 | Smart Reminder content from real state: due review words open Practice (Master Plan D36, OpenSpec `smart-reminder-due-review`); unfinished lesson already named by `{lesson}` | Brief 3.5; reuses the D33 situation path and the existing verified-study outcome. | done (merged `b0e9be0f8`; Android needs an APK release; owner device check open) |
| ALR-05 | P1 | Streak freeze / easy return after a break | Brief 3.6. Owner decision 2026-12-14 ("gemless Duolingo"): up to 2 reserve freezes, used automatically on a missed day; earned from the path chest and +1 per 7-day streak; Pro gets 1 free repair a month within 48 h; Free has no repair. | planned (before ALR-18, so that a reached goal gives a real reward) |
| ALR-06 | P1 | One streak source for admin views (course streak, not legacy bot streak) | Single source of truth; admin card shows a different streak than the learner. | done (#445 merged `229f4687e`, deployed 2026-12-15): the old Admin Mini App user list and detail show `CourseGamificationService.visible_streak_now`, the learner's own rule. The bot's daily-practice block (`/user` "Daily streak", `/stats` "kunlik dars o'quvchilar") keeps its own labelled counter: it measures that bot feature. If ALR-05 (#441) merges later, its freeze check moves into `visible_streak`. |
| ALR-07 | P1 | Knowledge progress outside the experiment (mastered/fading words, weekly change) | Brief 3.8; reuse the Loop collection projection after the experiment decision, not a second page. | blocked (Loop evaluation) |
| ALR-08 | P2 | Difficulty fit: first-attempt accuracy and recall per learner feeding practice selection | Uses ALR-01 evidence. | planned (data-gated) |
| ALR-09 | P2 | Reminder message A/B or bandit | Only after enough reminder outcome volume; reuse existing analysis facts. | planned (data-gated) |
| ALR-10 | P3 | Fake-reward cleanup (energy, XP chest) | Owner decision 2026-12-14: remove the dead `energy` field; the path chest gives a streak freeze when the reserve is below 2, otherwise XP. | planned (with ALR-05) |
| ALR-11 | P3 | Social/competition follow-up | Already the Learning Loop's next priority; not duplicated here. | owned by Learning Loop |
| ALR-12 | P1 | Adaptive win-back (Master Plan D37): phase 1 rhythm-aware `slipping`/`habit` copy (OpenSpec `smart-reminder-adaptive-winback`); ALR-12b per-situation readout in the anonymous monthly aggregate; phase 2 second same-day contact for slipping learners | Owner direction 2026-12-13; phase 2 touches the one-job-per-day ledger and D03/D31, so it waits for ALR-12b data and owner numbers. | phase 1 done (merged `58922b987`); ALR-12b in progress (OpenSpec `smart-reminder-situation-readout`); ALR-12b done (#430, `43166516f`); phase 2 = Master Plan D39 (owner 2026-12-14, conservative): shadow live (#431, `7278defd1`, first decision 2026-12-14 16:00 UTC), delivery after ~2 weeks of data |
| ALR-13 | P0 | Smart as the only study reminder, day-one coverage and fast, continuous adaptation (Master Plan D38; OpenSpec `smart-reminder-adaptive-core`, `smart-reminder-sole-sender`; NXT-016) | Owner direction 2026-12-14; legacy senders duplicated Smart and D1 recovery blocked it for 48 hours. | done: adaptive core (merged `8642d144a`), sole sender (merged `fc080d1e7`) |
| ALR-14 | P0 | Smart coverage gaps found in production (read-only check 2026-12-14): (a) the observed cadence refused learners with any uncorroborated history row — voice, mistake review, challenge or another level's lesson (151 accounts in three days, 131 idle a week+) and froze their habit time (OpenSpec `smart-reminder-partial-evidence`); (b) Android-only learners held for Smart get no study reminder: 43 Android-only accounts active in 30 days are held since 2026-11-22, no Android Smart job was ever created, and the app stays server-only once held | D32/D38: Smart must cover every account; these learners were silent. | done: (a) #425 `c3cd669c1`; (b) #426 `40b04de9c` (first Android deliveries seen in production 2026-12-14) |
| ALR-14c | P0 | Smart reminders sent late: Telegram median 40.6 / p90 68.6 minutes after the personal time (read-only, 3 days to 2026-12-14) because due jobs waited for a ~68-minute round-robin cycle over ~1,100 reviewed accounts (OpenSpec `smart-reminder-due-first`) | D38 "right time"; NXT-016 worker latency. | done (#428 `c19852929`); re-measure delay after an evening peak |
| ALR-15 | P1 | Moments foundation: one server arbiter decides whether a fullscreen moment is due, from real state (streak, goal, level, history), with a per-learner once-only ledger, priority and frequency caps, and `moment_shown` / `moment_action` analytics; Telegram, iPhone PWA and Android render the same decision | Owner brief 2026-12-15 (emotional moments). Without one arbiter, screens would stack, repeat or block a lesson. | implemented on `codex/alr-moments-plan-20261215` (PR #436, not merged; Android in T2) |
| ALR-16 | P1 | Streak ignition: on the first lesson of a new streak (first ever, after a break, or a comeback), the learner swipes up to light the flame, the counter goes 0 → 1 and the week row marks today. This replaces the ordinary flame screen on that day | Brief: "a new streak must feel like a start". Reuses `streak_updated` / `streak_reset` / `previous_streak` from `course_gamification_service.award`. | implemented on `codex/alr-moments-plan-20261215` (PR #436, not merged; Android in T2) |
| ALR-16b | P1 | Every streak day in the same Duolingo layout: mascot in front of the flame, one short typed line, the big day count, the check-circle week, share and a "I'll be back" button. It replaces the old flame screen on days 2+ so day 1 and day 2 look alike | Owner reference recording 2026-12-15 (day 2: «Я знал, что вы вернётесь! Жду вас и завтра тоже.» → «Я вернусь»). Reuses `course-moments.js` with no swipe. | planned (next) |
| ALR-17 | P1 | Streak goal at the right time: 7/14/30/50 picked after ignition when there is no live goal, on a comeback (≥ 8 idle days, the Smart `long_break` threshold), after the previous goal was reached, or after a broken streak. The flame grows with the chosen goal; the progress page already shows it | Brief: Duolingo re-asked the goal on return. Reuses `course_miniapp_profile.streak_target_days` (today it is set only in onboarding and the PWA streak page). | implemented on `codex/alr-moments-plan-20261215` (PR #436, not merged; Android in T2) |
| ALR-18 | P1 | Goal reached / record: a celebration when the streak reaches the goal (with the ALR-05 freeze as the real reward) or beats the personal record; then offer the next, larger goal | Nothing marks a reached goal today. | planned (after ALR-05) |
| ALR-19 | P2 | Year in review as stories (2026): about seven full-screen cards with one real fact each (days studied, lessons, words learned, longest streak, HSK level reached, strongest month), a "reveal" step and a share card; shown once, at app open on the course home, from late December to early January | Brief: weekly, monthly and yearly stories. Time-boxed: its value drops after early January. Facts come only from existing server data. | planned (seasonal) |
| ALR-20 | P2 | Weekly and monthly recap, reusing the ALR-19 stories engine (Monday / first day of the month, only after ≥ 2 active days) | Same brief; after ALR-19 proves the format. | planned |
| ALR-22 | P2 | Living Android widget: the arbiter's state feeds the widget's named but never-emitted special states (`COMEBACK`, `STREAK_BROKEN`, `NEW_USER`, goal reached), and the install prompt promises only what is true (a panda that changes with the learner's day), offered once right after ignition/goal. Owner reference recording 2026-12-15: after each streak day Duolingo shows «Вы открыли Duo-оптимиста для виджета! Возвращайтесь и завтра» with a carousel of widget looks (unlocked in colour, locked in grey) and «Далее» — a daily unlock of a new panda look for the widget | Owner 2026-12-15: Duolingo shows a new widget every day and makes it feel serious; ours only says "add". The widget already has 7 day states with variants and a milestone special (`widget/WidgetVisualState.kt`). iPhone PWA and Telegram have no home-screen widget. | planned (after ALR-17) |
| ALR-21 | P3 | HSK level-up as its own moment (the lesson-end "level" variant exists) and a short daily-goal-reached beat (`daily_goal_xp` exists) | Lower gap: both exist in a plainer form. | planned |
| ALR-23 | P0 | Short UI copy as a permanent product rule: maximum meaning, minimum text (owner 2026-12-15) | Every later screen and string in this plan depends on it; it belongs in the canonical design and localization rules, not in one task. | done in the rules on `codex/alr-lesson-rhythm-plan-20261215`: `.agents/skills/hsk-ai-ui` Typography → Short UI Copy, linked from the skill entry and `localization/README.md` |
| ALR-24 | P1 | Lesson focus: re-audit every lesson screen (web and Android) so each shows one task, one visual focus and one primary action, without extra blocks, cards, borders or text | Owner brief 2026-12-15 (full Duolingo lesson reference). The lesson is the product's core screen. | planned (gates: the owner's lesson video; the open lesson PRs below) |
| ALR-25 | P1 | Lesson emotional rhythm: timely praise for correct runs, a short mid-lesson beat, a distinct perfect-lesson reaction, a stronger lesson end and a pull to the next lesson or tomorrow, from the existing characters, animations and results | Owner brief 2026-12-15: the lesson must not feel flat, but must not slow down either. Most pieces exist and only need timing, caps and copy. | planned (after ALR-24) |
| ALR-26 | P1 | Contextual Trial offer: the server offers the 7-day Trial at a fitting moment to an eligible learner who never used it, so nobody has to find it in Profile or the subscription page | Owner brief 2026-12-15. Today the Trial is offered only where the learner goes looking (limit paywall, subscription, profile, onboarding). | planned (after ALR-25; trigger numbers need the owner) |
| ALR-27 | P2 | Short-copy audit of every remaining UI surface in UZ/RU/TJ (course home and map, practice, progress, profile, onboarding, paywall/checkout, notifications) | ALR-23 rule applied to existing text; lesson copy is done inside ALR-24/25. | planned (after ALR-26) |
| ALR-28 | P0 | One Panda everywhere: the #434 front-view model is the only Panda; every other drawing (widget sheets and webp, Android moment `LiPanda`, web cinematic poses, raster exports) becomes an export of that model | Owner 2026-12-15: "use the #434 Panda everywhere, one centralised look". The 2026-12-15 audit found at least four different pandas. Rule written into the hsk-ai-ui Illustration guideline. | planned (gate: #434 lands) |
| ALR-29 | P1 | Owner revisions of the T1 – T8 moments: hanzi emblems 毕/胜/二 replaced by the centred Panda in a per-screen pose with motion; hybrid congratulation layout (colour and shine on top, white below); the widget unlock plays and closes by itself with no button; shorter copy | Owner review of the T1 – T8 screenshots, 2026-12-15. Mockups in Penpot "HSK AI", pages 01 – 04. | code in review (2026-12-17): web and Android congratulation screens and lesson result are hybrid; the widget unlock is deferred (owner 2026-12-17: widgets are reviewed from scratch) |
| ALR-30 | P1 | Month and year recap in the Duolingo story format: vertical swipe with no Next buttons, a ready share image per card and for the summary, auto-open once on the first app open, then a badge beside the course map until the next period | Owner 2026-12-15 with a full Duolingo Year in Review recording. Replaces the button-driven T3/T7 stories (#439, #443). Mockups in Penpot page 05. | designed (Penpot); code after the owner approves the mockups |
| ALR-31 | P0 | Undelivered moments: 26 moments planned in the first week (2026-12-14 – 12-20) never reached the learner (24 ignitions, 1 goal reached, 1 record). Count by path and platform, fix the buggy paths, record expiries (OpenSpec `course-engagement-mechanics` Stage 0) | Read-only week check 2026-12-20; a built moment that is not shown has no effect | planned |
| ALR-32 | P1 | In-lesson rhythm with the reference numbers: run beats at 5/10/15/20/25 inside the feedback bar (no overlay), progress-bar heat (3/5/10), run-broken line, server-kept best run, perfect-lesson reaction, first-mistake line (Stage 1; implements ALR-25) | Duolingo 6.109.5 mechanics (section below); today's `comboPop` blocks the screen and uses non-Panda characters | planned (Penpot first) |
| ALR-33 | P1 | Streak earnback for every learner: complete a few lessons within a few days to win a broken streak back; Pro instant repair unchanged; behind `COURSE_STREAK_EARNBACK_ENABLED` (Stage 2) | Reference app offers a free earnback; we offer recovery to Pro only | planned (needs D1) |
| ALR-34 | P2 | Streak ladder after 50 days (75 … 365), milestone style on ladder days, day-one goal choices 7/14/30 (Stage 3) | Goals end at 50 today; reference milestones 3 … 365 | planned (needs D3) |
| ALR-35 | P2 | Comeback day keeps the lesson end short (no recap or Trial that day) plus the first-mistake line (Stage 4) | Reference eases the first lesson after a return | planned |
| ALR-36 | P2 | Android widget `FROZEN` / `REPAIRABLE` states and no look repeated within a day | Handed to the widget agent (owner 2026-12-22: widgets and icons are a separate workstream, branch `codex/panda-widgets-icons-research-20261221`). This plan only supplies server fields; new findings handed over in `research-local/duolingo-engagement/WIDGET_ICON_NEW_FINDINGS.md` | handed over |
| ALR-37 | P1 | Late streak saver: evidence for the D39 decision (reference resends after 1 h and sends one last saver at 23:50 local) (Stage 6) | D39 shadow fires almost never with 21:00 contacts | owner decision 2026-12-28 |
| ALR-38 | P1 | Lesson result as «Dars tugadi!» beat, then Panda, a one-word headline and three real numbers (XP, accuracy, time) with value labels; 2–3 Panda variants per band (Stage 2) | Reference result screen observed live 2026-12-22 | planned (Penpot first) |
| ALR-39 | P1 | Tomorrow's reward: the first lesson of a day earns one locked reward that opens only on the next local day (proposed: double XP on that day's first lesson), behind `COURSE_TOMORROW_REWARD_ENABLED` (Stage 4) | Reference daily-quest chest locked for 23 h observed live; a real reason to open tomorrow | planned (needs D7) |
| ALR-40 | P1 | Daily quests (three small daily goals with real rewards), merged with the Learning Loop missions | Reference daily quests observed live; needs its own OpenSpec and possibly a table | owner decision D5 |
| ALR-41 | P2 | Soft errors on 2–4 option choice cards (wrong option fades, learner finds the right one, mistake still recorded) and switching on the UIUX-007 in-lesson repair | Reference `TRY_AGAIN` grading and end-of-lesson mistake retry observed live | planned (own OpenSpec) |
| ALR-42 | P1 | Richer lesson formats for hanzi (OpenSpec `course-lesson-formats`): guided tracing, missing strokes with a deferral, component assembly, typing shown hanzi, syllable-block listening. Screens follow the reference layout with HSK AI's own Panda and colours | Owner 2026-12-22: more formats mean less boredom and more value. HSK AI already has a stroke writer in the dictionary, `HanziWriter` bundled, and stroke data for 1,055 of the 1,114 hanzi in the course data (94.7 %; 99.4 % of occurrences), but no graded writing card. Prototypes and measurements in `research-local/duolingo-engagement/LESSON_FORMATS_DESIGN.md` | planned (Stage 0 checks first) |
| ALR-43 | P1 | Quests hub (OpenSpec `course-quests-hub`): daily quests, a monthly challenge, a weekly partner quest (the Panda first, friends later), and the Quests tab as the second tab with Practice kept as a second-level «Amaliyot» page | Owner 2026-12-22: a separate workstream modelled on the reference app. Data: 51 % of active learners studied one day only; 61 % of active days had 2+ lessons; one referral pair active in a week, so a friend quest has no partners yet. Evidence in `research-local/duolingo-engagement/QUESTS_RESEARCH.md` | planned (needs D1–D5) |

## Reference mechanics (Duolingo 6.109.5, ALR-31 – ALR-37, owner brief 2026-12-21)

**Owner brief:** the learner must stay interested in lessons and never get bored. The moments built in ALR-15 – ALR-30 should follow the mechanics of a mature app whose rules come from years of measurement.

**Source:**

- The Duolingo Android APK 6.109.5 (versionCode 2520), pulled from the owner's device.
- Statically decompiled on 2026-12-21. The decompiled files stay outside the repository.
- Only mechanics were read: enum names, numeric constants, data-class field names and scheduling rules.
- No code, art, animation, sound or text is copied; HSK AI copy is written new in UZ / RU / TJ.

**Plan:** OpenSpec `course-engagement-mechanics` (this file stays the context; its `tasks.md` is the checklist).

**Deep research (2026-12-22).** Live walk-through of the same app on the emulator plus code and resource catalogs. Kept outside git because the repository is public: `research-local/duolingo-engagement/` in the main checkout (`MASTER_RESEARCH.md`, `DUOLINGO_MECHANISMS.md`, `HSK_AI_GAP_ANALYSIS.md`, `IMPLEMENTATION_REQUIREMENTS.md`, searchable `report.html`).

New facts from the live run:

- the correct-answer run continues across lessons («50 in a row»);
- the progress bar turns gold and then blue with the run;
- a run moment can refill energy;
- a mid-lesson coach appears at about halfway;
- mistakes are retried at the end at no cost;
- choice cards fade a wrong option;
- the quit prompt states the minutes left;
- the result shows three numbers;
- the lesson-end queue is arranged by the server;
- daily quests give chests, one of them locked until tomorrow;
- the correct tone rises in 15 steps.

| Area | Reference mechanic | HSK AI today | Plan |
|---|---|---|---|
| Correct runs in a lesson | Beats at 5, 10, 15, 20, 25, then every 5th in long sessions; a perfect-lesson accolade; "combo lost"; "new best combo" with the longest combo persisted | Full-screen `comboPop` at every 5th (monkey/dragon, 1.35 s); `edgeGlow` at 3/5/10 | ALR-32 |
| Lesson heat | Progress-bar colour states that warm with the run | Screen-edge glow | ALR-32 |
| Struggle relief | "Easier lesson" nudge from wrong/skipped counts; for returning learners, delayed hearts and a first-mistake callout | Hearts never block on the web; no first-mistake line | ALR-32, ALR-35 |
| Streak goal | Options 7/14/30/50; the day-one choice is capped at the third option; per-day reward tiers 5/10/7/7 (our `GOAL_XP` ÷ days is the same); after 30, the next goals step by 10 below 100 and by 25 | 7/14/30/50 on every pick; nothing after 50 | ALR-34 |
| Milestones | 3, 7, 14, 30, 50, 75, 100, 125, 150, 200, 250, 300, 365 | Record (≥ 7, beats the longest) and goal reached | ALR-34 |
| Lost streak | Earnback: a server-set number of sessions within a short window restores the lost length, with progress shown after each session; paid repair is separate; post-freeze nudge | Pro repair only (monthly, 48 h); freeze moment | ALR-33 |
| Long-run club | Induction at 7 days; rewards at 30, 100 and 365 days | None | Not planned (gems/flair); revisit after ALR-34 |
| Widget | Fixed clock buckets 00–16 / 16–20 / 20–22 / 22–24; extended, frozen, repairable, milestone, pre-first-lesson and inactive states; looks used today are not repeated | Urgency from elapsed day; specials milestone, streak broken, comeback, new user, seasonal | ALR-36 |
| Reminders | Unanswered reminder resent after 1 h; if the streak saver arrived before 23:00, a late saver at 23:50 local; opt-in prompt capped by impression phases | D39 shadow: +3 h, cut off at 22:00 | ALR-37 (D6) |
| Session end | Many screens in a fixed order (result, quests, opt-ins, streak, goal picker, summary, achievements) | One moment per lesson end (ALR-15 rule 3) | Kept: our rule stays |
| Returning learners | Welcome-back rewards over a week, a comeback XP boost, a review node | Comeback ignition and goal | ALR-35; boost only if D4 |

**Owner decisions for this plan:**

- **D1 — earnback numbers.** Minimum streak 3, lessons 3, window 3 local days; restore = lost streak + days studied since the break.
- **D3 — ladder XP.** 7 XP per day above 50.
- **D4 — comeback XP boost.** Proposed no.
- **D5 — daily quests.** Proposed to stay with the Learning Loop.
- **D6 — late saver variant.** To be decided on 2026-12-28.

## Emotional moments plan (ALR-15 – ALR-21, owner brief 2026-12-15)

Goal: the learner should feel progress, not only see numbers, through the
right full-screen moment at the right time. This is not gamification for its
own sake. Each moment is earned by a real state change and shown once.

### References studied (owner's screenshot and three recordings)

- **Ignition.** Shown after the first lesson, never before it. "Swipe up to
  light the flame" → the flame shoots up → the counter rolls 0 → 1 → the
  mascot appears → one short line → the week row ticks today → "See you
  tomorrow".
- **Goal.** Four choices: 7/14/30/50. The flame grows and changes colour with
  the choice. The CTA is disabled until a choice is made.
- **Year in review.** Nine cards, each in its own colour, with one big
  illustration, one highlighted number, one honest line (even "you studied
  134 minutes, you must have been busy") and a share button. An "N / 9"
  pager. A "door" reveal step ("The moment has come. Ready?"), then a
  persona and a share card with four tiles.
- **Not copied:** gems; "your chances grow 9×" (an unsupported claim);
  ads for gems; cosmetic rewards. The widget pitch already exists on
  Android (`widget/WidgetInstallPromptScreen.kt`).

### What already exists (code, `origin/main` `b5199c295`)

| Piece | Where | Gap for this brief |
|---|---|---|
| Course streak, record, week dates | `course_gamification_service.award` returns `streak_updated`, `streak_reset`, `previous_streak`, `week_activity_dates`, `longest_streak` | No freeze (ALR-05); no "new streak" moment |
| Lesson-end result → flame screen → rank-up | `course-v3.html` `showLevelUp` (lesson / checkpoint / level / xp), `showStreakScreen` (only on the day the streak grows), `showRankUp`; Android `LessonCompletionCelebration`, `HskStreakCelebration` | Day 1 looks like any other day; the screens are chained ad hoc, with no shared priority or cap |
| Streak goal 7/14/30/50 | `course_miniapp_profile.streak_target_days`; onboarding (PWA `li-onboarding-runtime.js`, Android `LiOnboardingChoices`); PWA streak page `iphone-pwa-progress.js` (progress, change); Smart policy uses it | Asked only once; never re-asked on return; reaching it is not marked |
| HSK level complete | `showLevelUp("level")` with the dragon | Shares the lesson overlay; acceptable, lower priority |
| Daily XP goal | `daily_goal_xp`, the daily ring | No "done for today" beat |
| Share | `navigator.share` (PWA invite), Android share intents | No share card for progress |
| Analytics | `course_miniapp_events` allow-list (`goal_selected`, `streak_updated`, `level_completed`, …) | No event for a moment shown or acted on |

### Rules for every moment (ALR-15)

1. **Server decides, clients render.** The award or progress response carries
   at most one `moment` (`kind`, `key`, real numbers). Telegram, iPhone PWA and
   Android only draw it, so the logic is the same everywhere. **The Telegram
   Mini App is never left out (owner 2026-12-15):** every moment ships in
   `course-v3.html` for Telegram and the PWA together and is checked in both
   hosts; nothing goes into a PWA-only module.
2. **Never before a lesson.** After-lesson moments come after the lesson
   result. App-open moments (year or week recap) appear only on the course
   home and never during a lesson, practice or paywall.
3. **One at a time.** At most one moment per lesson end. The priority is:
   HSK level > goal reached / record > ignition (+ goal) > daily goal. On that
   day the ordinary flame screen is replaced by the moment, not stacked
   after it.
4. **Once only.** A per-learner ledger (bounded: one row per key, a few keys
   a year, account purge by FK) records shown keys such as
   `ignite:{date}`, `goal:{streak start}`, `goal-reached:{streak start}:{n}`
   and `year:2026`, so a reinstall or a second device does not replay them.
5. **Measured.** The client sends `moment_shown` and `moment_action`
   (`ignite`, `goal_selected`, `share`, `close`). `goal_selected` keeps its
   meaning and gains `source=moment`. The effect is read from existing facts:
   next-day `streak_updated`, goal completion within N days, D7 return. No
   A/B test (owner).

### Trigger table (draft for review)

| Moment | Shown when | Not shown when | Key |
|---|---|---|---|
| Ignition (ALR-16) | The first award of a local day starts a streak at 1: first ever, after a reset, or after ≥ 8 idle days | Duplicate award; already shown that day | `ignite:{date}` |
| Goal (ALR-17) | Straight after ignition, and only if there is no goal, the goal was already reached, the streak broke with a live goal, or it is a comeback (≥ 8 idle days) | A goal was chosen in the last 3 days | `goal:{streak start}` |
| Goal reached (ALR-18) | The streak reaches `streak_target_days` | Already shown for this streak | `goal-reached:{start}:{n}` |
| Record (ALR-18) | The streak beats `longest_streak` (≥ 7) and no goal was reached that day | Goal reached that day (the goal wins) | `record:{start}:{n}` |
| Year in review (ALR-19) | First course-home open from 2026-12-20 to 2027-01-10, with ≥ 3 active days in 2026 | Lesson, practice or paywall open | `year:2026` |
| Week / month (ALR-20) | First open on Monday / day 1, with ≥ 2 active days | The year review was shown the same day | `week:{monday}` / `month:{yyyy-mm}` |

### Design rules

- **Full screen, one idea per screen** (owner rule 2026-12-07). Big visual,
  one line, one CTA; a second idea goes on a second step.
- **Panda is the main character (owner 2026-12-15).** Like Duo, the panda is
  the face of every moment and speaks its line in a speech bubble; the
  moments introduce it. Other cast members appear only as guests.
  Effects belong to their moment only. No dark theme elsewhere.
- **Interaction.** Swipe or hold to ignite (with a tap fallback and
  reduced-motion support); pick a goal; swipe between story cards; a reveal
  step; share.
- **Copy (owner 2026-12-15).** Very short, understood at a glance. It never
  repeats what the screen already shows. When a longer line is needed, it is
  typed out letter by letter while the panda talks, and the panda moves
  smoothly into place. Examples: «Yuqoriga suring», «Kuniga bitta dars yetadi!»,
  «Ertagacha!», «Maqsad — 14 kun!» (RU «Смахните вверх», «До завтра!»,
  «Цель — 14 дней!»).
- **Look (owner 2026-12-15).** One to one with Duolingo's ignition and goal
  screens (dark #131F24, three flames, red heat, 3D cards, blue selection,
  speech bubble, check-circle week). Only the bottom button keeps the brand
  cinnabar.
- **Reward (owner 2026-12-15).** XP in place of gems, with the same amounts:
  7 → 35, 14 → 140, 30 → 210, 50 → 350. The server credits it once, on the
  first activity of the day the streak reaches the goal
  (`course_moments.GOAL_XP`).

### Order

ALR-15/16/17 are implemented on `codex/alr-moments-plan-20261215` (PR #436, not merged yet). The rest runs strictly in the order of the execution queue below. Each step is its own OpenSpec change and PR, ships UZ/RU/TJ, and covers Telegram and the PWA together; Android work is built and tested locally but not released.

## Lesson focus, rhythm and contextual Trial (ALR-23 – ALR-27, owner brief 2026-12-15)

**Principle (owner):** a calm interface, short copy, a clear focus, and emotion at the right moment.

These requirements extend ALR-15 – ALR-22; they do not start a parallel system. Every stage reuses the moments arbiter (`app/services/course_moments.py`), the shared `course-v3.html` (Telegram Mini App and iPhone PWA together), the existing characters and motion, the existing Trial service and analytics, and ships Android in the same stage. A/B tests are not required: existing analytics, functional tests and real-screen checks are used instead.

### Reference

The owner provided a full Duolingo lesson recording as the reference for ALR-24 – ALR-26 (focus, in-lesson praise such as «Супер!», «Идеально!», «Без ошибок! Это вообще законно?», «Вот это я молодец!», the Trial offer screen, its short copy and the reminder before the Trial ends). **Not yet studied:** the file was not found on this Mac (Desktop and the readable folders; Downloads is not readable to the agent). Study it before the ALR-24 design and record the findings here, in the same form as "References studied" above. Copy is adapted, never copied: no gems, no claims we cannot prove.

### What already exists (code, `origin/main` `229f4687e`)

| Piece | Where | Gap for this brief |
|---|---|---|
| Praise on correct runs | `course-v3.html` `comboPop` (:5506), fired every 5 correct answers in a row (:5498), plus `edgeGlow` (:5504) at 3/5/10 | Fires at 5, 10, 15 … with no per-lesson cap; full-screen overlay with sound; copy («Davom et!», «Olov kabi!») not yet tuned to the short-copy rule |
| Per-answer reaction | `feedbackReaction` (:5348), `renderFeedbackCharacter`, `reactLessonCoach` (:5420), `HSKCharacterMotion`; Android `LessonViewModel` consecutive count (:218) mirrors `Flow.streak` | Same reaction weight on every answer; Panda feedback rework is in open draft #433/#434 |
| Lesson-end headline by accuracy | `lessonHeadline` (:5592, perfect/high/mid/low bands), `lessonMotivation` (:5612); Android `LessonCompletionCelebration.kt` (`lesson_done_perfect_*`) | Perfect lesson has a line, not its own reaction; several motivation lines are two sentences long |
| Lesson-end chain | lesson result → streak moment (T1, #437) → goal / record (T4) → daily goal beat and level-up (T8, #444) → rank-up, one moment at a time through the arbiter | Next lesson / "see you tomorrow" pull exists in the streak moment CTA; no review of the whole chain's length |
| Trial | `ProTrialService.eligibility/start` (`app/services/pro_trial_service.py:67,154`), risk engine `trial_risk_service.py`; web `trialFetchStatus`/`trialStart` (`course-v3.html:4011,4028`), PWA `HskPwaTrialOffer`; offered in the limit paywall (:9432 …), subscription page, profile; Android `LiTrialIntroduction`, `LimitGate`, profile | Offered only where the learner looks for it; no contextual moment |
| Trial-end reminder | `trial_reminder_service.py`: two notices, 2 days before and on the last day (`REMINDER_DAYS = (2, 0)`), deduped in `course_user_notifications` | Delivery per channel (Telegram, PWA push, Android) to be checked in ALR-26 |

### Dependencies

- **Open lesson PRs.** ALR-24 and ALR-25 change the same lesson code as the open drafts #433 and #434 (Panda lesson feedback, web and Android) and the T1 – T8 chain #437 – #444 (`course-v3.html`, `course-moments.js`). Implementation starts from `main` after those land, or from an integration head the owner names; building beside them would fork the lesson UI.
- **ALR-23 first.** Every string written in ALR-24 – ALR-27 follows the short-copy rule.

### Stages (one at a time, each finished and verified before the next)

1. **ALR-23 — the rule.** Done in the canonical rules (see the catalog row). From now on it applies to every new design and string.
2. **ALR-24 — lesson focus.**
   - Inventory every lesson card family (word, choice, listening, pronunciation, builder, match, dialogue, grammar, picture review, adaptive review, exit check) on the web (Telegram host and PWA, 320/390/430 CSS px) and Android, in UZ, RU and TJ, with screenshots.
   - For each screen, list what is not the task, the visual focus or the primary action (frames, nested cards, borders, helper lines, duplicate labels) and remove or merge it. The header keeps progress, hearts and close; the feedback bar keeps the verdict, the correction and one button.
   - Unchanged: grading, card order, lesson data, hearts, answer reveal, progress saving and analytics.
   - Done when: before/after screenshots for every family, the existing lesson e2e (both web hosts, Chromium and WebKit) and Android lesson tests pass, the guards pass, and the full suite has no new failures.
3. **ALR-25 — emotional rhythm.**
   - Correct runs: praise at 5 and 10 in a row, at most twice per lesson, never blocking input (≤ 1.2 s, no lock, reduced-motion respected); short lines in the spirit of «Супер!», «Идеально!».
   - Mid-lesson: one short character beat at the halfway point when the learner is doing well, inside the feedback bar, not a new overlay.
   - Perfect lesson (0 mistakes): its own reaction at the lesson end («Без ошибок!» in spirit), from real results only.
   - Lesson end: one clear feeling of achievement with real numbers, then one pull — the next lesson or «Ertagacha!» — through the existing arbiter so nothing stacks.
   - Measured with existing facts: lesson completion, next-lesson start in the same session, D1 return. Android in the same stage.
4. **ALR-26 — contextual Trial.**
   - Server decides: a once-only `trial` moment in `course_moments`, planned only when `ProTrialService.eligibility` says eligible (the risk engine stays), at a lower priority than every streak, goal and level moment, never during a lesson, practice, paywall or checkout.
   - Draft triggers for the owner: after a lesson with ≥ 80 % accuracy once the learner has completed at least 2 lessons; on the 2nd – 3rd day of a streak; the existing limit-paywall offer stays.
   - Draft caps for the owner: at most one offer per 3 local days and 3 in total; two «Keyinroq» in a row stop it.
   - Screen (to be shaped by the video): the panda, «Pro — 7 kun bepul», at most three real Pro benefits, and an honest timeline matching the existing reminders: today Pro opens, on day 5 we remind, on day 7 it ends with no charge. CTA «Sinab ko'rish» / «Попробовать» / «Санҷидан»; dismiss «Keyinroq» / «Позже» / «Баъдтар». The accept path is the existing `trialStart` (Telegram), `HskPwaTrialOffer` (PWA) and the Android Trial start.
   - Analytics: `trial_started` with a new `source`, plus `moment_shown` / `moment_action`.
   - Unchanged: Trial, Pro, payment and entitlement rules.
5. **ALR-27 — copy audit of the remaining surfaces**, one surface per PR, UZ/RU/TJ together, canonical catalogs only.

## Owner review of T1 – T8, one Panda and the recap format (ALR-28 – ALR-30, 2026-12-15)

**Workflow (owner):** every visible change is drawn first in Penpot (local file "HSK AI"), following the project design, and coded only after the owner approves it. The Trial screens (ALR-26) are drawn next in the same way.

### Penpot pages

| Page | Content |
|---|---|
| 00 Panda pozalari | The #434 model in 12 poses, rendered from `hsk-character-pack.js` (no redrawing) |
| 01 Dars yakuni | Lesson end, perfect lesson, checkpoint (胜 removed), HSK level (二 removed), daily goal; UZ/RU/TJ; motion keyframes 0 / 430 / 800 / 1140 ms |
| 02 Yillik va haftalik | First pass of the story cards in the hybrid layout (superseded by page 05) |
| 03 Tabrik ekranlari | Streak day, goal reached, record, freeze used, chest freeze, streak repaired; UZ/RU/TJ |
| 04 Vidjet | Widget unlock as a self-running sequence (about 3.5 s, tap skips, no button); home-screen widget with the centred model; the widget audit |
| 05 Oylik va yillik xulosa | Auto-open and course-map badge; year story (10 cards) and month story (5 cards), UZ/RU/TJ; share images 1080 × 1920 with the real logo (`branding/hsk-ai-logo.svg`); rules |

### Design decisions in the mockups (to be approved by the owner)

- **Congratulation layout:** each moment has its own colour on top with rays, glow, sparkles and a pedestal; the bottom is white. The colours are jade (lesson), gold (perfect, goal), blue (checkpoint), flame (streak, daily goal), ice (freeze) and violet (level, record). Violet is a proposed new role, not an existing token.
- **The Panda stands in the centre on the pedestal.** It gathers, jumps with the rays at their peak, lands in its own pose and settles in about 1.1 s, once. The CTA is active from the first frame, and reduced motion shows the final frame.
- **Recap:**
  - X closes it.
  - Each card is the hybrid layout with one sentence (the number highlighted) and one short quip.
  - An outlined «Ulashish» button and "↓ n / N" sit at the bottom. There are no Next buttons.
  - The reveal card is dark.
  - The final card shows the summary share image and one share button.
  - Cards whose value is 0 stay hidden.
- **Share image:** the logo, the period tag, the Panda on the pedestal, the big figure, a first-person line («Men bu yil 42 kun xitoy tilini o'rgandim!») and up to four real tiles, with no reward promise.
- **Entry:**
  - The recap opens by itself once, on the first app open after it becomes available. The server moment key stays once-only.
  - After that a badge on the left of the course map reopens it.
  - The month badge stays until the next month's recap replaces it. The year badge stays for the current window (20 December – 10 January); the owner should confirm this.
  - When both exist they stack, and the year opens first.
- **Weekly recap:** the owner named the month and the year only. Retiring the weekly recap from #443 needs the owner's confirmation.

### Panda audit (ALR-28)

| Surface | Draws today | Target |
|---|---|---|
| Web lesson coach, course map, onboarding, Pro/Trial | The #434 model (draft, not on `main`) | Keep once #434 lands |
| Web moments and lesson end (`course-moments.js`, `pandaChar`) | `happy`/`celebrate`/`talk` route to the model in #434; cinematic `fly`/`land`/`roll` are the legacy drawing | Add these poses to the model |
| Android lesson, course, Li onboarding, Pro, Direct checkout | `PandaScene` in #434; `li_panda_*.png` and `checkout_panda_*.png` rasters on `main` | Exports of the model |
| Android moments (`StreakMoments`, `YearReviewScreen`) | `LiPanda` | `PandaScene` |
| Android widget | `widget_panda_duo_sheet.png` (36 stickers), 28 `widget_panda_*.webp`, `widget_panda_flat_sheet.png`, `widget_prompt_panda.webp`, `widget_panda_{cheer,streak,worried}.xml` | Static exports of the model (Glance cannot run the rig) |
| Android profile avatars | `profile_avatar_panda_*.xml` (`scripts/sync_profile_avatar_drawables.mjs`) | Verify against the model |
| Other Android call sites | `StudyNotifications`, `RatingScreen`, `AssistantHost`, `SkipTestScreen`, `NotificationPrimerScreen`, `SectionLimitOverlay`, `IdentitiesSheet`, `CourseScreen` | Audit each one |
| Desktop | `desktop/ui/assets/panda-real.webp` | After the Desktop freeze |

The sticker sheet contains crying, angry and skeleton pandas. The Panda Bible forbids crying and scolding.

**Order:**
1. #434 lands, after owner visual approval, device QA and CI.
2. A pose export script turns model poses into PNG/WebP for the widget, share and notification art.
3. Widget art.
4. Android moments and the web cinematic poses.
5. The remaining call sites.
6. A guard test fails on a panda raster that is not an export of the model.

## Execution queue (for the executor agent)

Owner direction 2026-12-15: an executor agent works through this queue one task at a time, without stopping. The lead reviews everything at the end. **Do the tasks in this order. Finish and verify each one, commit it, push its branch, open its PR, then start the next.** If a task is truly blocked, record why under "Blocked" in that task's OpenSpec `tasks.md` and in the session log below, and go on to the next task that does not depend on it.

### Ground rules (all tasks)

**Never:**
- merge a PR;
- push to `main` or force-push;
- touch production (DB writes, Railway variables, deploys);
- publish an APK or Android release;
- delete user data;
- `git stash` without the tagged-stash rule in `AGENTS.md`.

**Owner rules for every moment:**
- **Look:** Duolingo one to one (`docs/learning-retention` references: dark `#131F24`, flame, check-circle week, 3D cards, blue selection, speech bubble). Only the bottom CTA keeps the brand cinnabar (`#levelup.mo-mode .lu-cta`).
- **Character:** the panda is the main character and the speaker.
- **Copy:**
  - very short;
  - it never repeats what the screen already shows;
  - a longer line is typed letter by letter while the panda talks;
  - the panda moves smoothly into place.
- **Rewards:** no gems and no statistics we cannot prove. Every number and reward is real and comes from the server; XP replaces gems.
- **Languages:** every visible string in UZ (Latin), RU and TJ, using the copy in this file.
- **Platforms:** the Telegram Mini App is never left out. Web work goes into the shared `course-v3.html` and `course_v3_data/course-moments.js`, and is checked in the Telegram host and the PWA host.

**Branching.** Start T1 from `origin/codex/alr-moments-plan-20261215`. Start each later task from the previous task's branch, and name the dependency in the PR body ("Depends on #…").
- Branch names: `codex/alr-<id>-<slug>-<yyyymmdd>`.
- Commits end with the `Co-Authored-By` line from `AGENTS.md`.
- Never commit `graphify-out/`: run `git checkout -- graphify-out` before `git add`, and add files by path.

**Environment:**

```bash
export BOT_TOKEN="9123456:synthetic-test-only-unusable-token" REDIS_URL=redis://127.0.0.1:1/0 LC_ALL=en_US.UTF-8
P="/Users/kaijimima1234/Projects/HSK AI bot/.venv/bin/python"
```

- Unit tests: `$P -m pytest -q -p no:cacheprovider -W ignore <files>`. Async tests use `unittest.IsolatedAsyncioTestCase`; pytest-asyncio is not installed.
- Telegram e2e: run from `tests/e2e` (`cd tests/e2e && $P -m pytest ... test_course_moments_ignition.py`).
- PWA e2e: `PWA_E2E_ENGINE=chromium|webkit $P -m pytest tests/e2e/test_pwa_course_moments.py`. Run both engines.
- PostgreSQL scratch server: `127.0.0.1:55439`, user `postgres`, TCP only. It is started with `pg_ctl` from the scratch dir if it is down (see memory `migration-test-on-local-postgres`). PG test DBs must be named `smart_reminder_qa_*`, one fresh DB per module, passed as `SMART_REMINDER_TEST_DATABASE_URL`.
- **Alembic safety (incident 2026-12-15).**
  - Without `DATABASE_URL`, alembic hits the owner's local dev DB (`localhost:5432/telegram_chinese_bot`).
  - Export `DATABASE_URL` on its own line, assert `settings.DATABASE_URL` host/port/db, and only then run alembic.
  - Never chain `createdb ... && export ...`.
- **Full unit suite** (about 30 min): run it once per task, in a separate worktree under the scratch dir, never while switching branches in the working worktree: `$P -m pytest -q tests --ignore=tests/e2e`.
  - Known baseline failures: `test_pwa_course_runtime::test_changed_anchor_preserves_the_working_inline_fallback` and `test_miniapp_lesson_rank_up`.
  - Any other failure is yours.

**Guards that fire when `course-v3.html` or a shared script changes.** Fix all of them in the same commit:
1. `course-moments.js` reference token: `?v=<yyyymmdd>-<git hash-object first 12>`. Update it every time the file changes (`tests/test_iphone_pwa_asset_versions.py`).
2. `localization/baselines/reviewed_ui_changes.json`: set `reviewed_sha1` of `app/static/course-v3.html` to its new `git hash-object` and append a dated reason (`scripts/i18n_baseline_guard.py` must show 0 blockers).
3. If lines were added or removed in `course-v3.html`:
   - update the line count in `tests/test_i18n_miniapp_inline_adoption.py`, with a dated comment;
   - re-anchor `localization/review/miniapp_course_hotspot_triage.json` and `localization/review/miniapp_lesson_fetch_calls.json` with a difflib old→new line map against `origin/main`, asserting each anchored line is byte-identical;
   - update the expected lines in `tests/test_i18n_miniapp_lesson_fetch_audit.py`.
4. New analytics event names go in three places:
   - `app/db/models/course_miniapp_event.py`;
   - `PASSIVE_SERVER_EVENT_NAMES` if they are not learner activity;
   - a flow in `docs/analytics/FEATURE_ANALYTICS_COVERAGE.json`.

   A changed analytics-critical file (`course_miniapp_analytics_service.py`, `course_gamification_service.py`, `app/api/pwa_auth.py`) needs its flow updated or its existing exemption reason extended; exemptions are unique per path. Run `$P scripts/check_analytics_coverage.py --base origin/main --head HEAD --mode pull_request` after committing.
5. `app/services/ai_provider.py` is monitoring-critical: do not touch it.
6. New migration: the next number is `0171`. A migration that adds a column to an existing table must be idempotent (inspect, then add only if missing; drop only if present), because the isolated QA runner creates the latest metadata and then replays the migrations (CI `postgres-locks-and-migrations`, `tests/test_admin_pwa_postgres.py`; see `0167`/`0170`). Run that CI set locally with `ADMIN_PWA_TEST_DATABASE_URL` set to a scratch DB.
7. A new `course_v3_data/*.js` or `*.css` file must be added to the `public_assets` allowlist in `app/main.py` (`course_v3_data_file`), otherwise production returns 404. `python -m unittest tests.test_telegram_sdk_asset` catches it; the local e2e harness serves files directly and does not. Do not add it to `monitoring/catalog.py` `DEBUG_ASSETS` unless the `hsk-diagnostics.js` reporter allowlist changes too. Set `EXPECTED_HEAD` in `scripts/qa_standalone_bootstrap.py` and its test. Prove upgrade/downgrade on the scratch PG, using `create_all` + `stamp` + `downgrade -1` + `upgrade head`.

**CSS and JS traps found in T0:**
- `.levelup p` and `.levelup h2` restyle children, so use `div` for new text.
- Text plus `<em>` inside a flex container loses spaces, so wrap it in one `<span>`.
- `filter` / `transform` make an unsized wrapper the containing block of an absolute child, so give layers `position:absolute; inset:0`.
- Page globals (all `var`): `LANG MAP SCREEN App NavBack pandaChar flameSvg skDaysHtml weekCalendarMeta pl haptic beep fxOff savePreferences courseMessage`.

**Definition of done for every task:**
- OpenSpec change created (copy the shape of `openspec/changes/course-moments-streak-start`) and valid with `npx --yes @fission-ai/openspec@2.0.0 validate <name> --strict`.
- Unit tests and e2e tests (both hosts; Chromium and WebKit for the PWA) added and passing.
- Guards pass, and the full suite has no new failures.
- Screenshots of every new screen in UZ, plus RU and TJ for one screen each, saved to the scratch dir and listed in the PR body.
- `tasks.md` boxes ticked with evidence.
- Session log line added here.

### T1 — ALR-16b: every streak day in the new style (web)

**Goal:** the old flame screen (`showStreakScreen` body: `sk-flame`, panda flight, `streakCopy`, `skWeekGoalHtml`) is no longer shown on any day. Days 2+ use the same Duolingo layout as the day-1 ignition.

**Behaviour:**
1. In `course-v3.html` `showStreakScreen`, change the existing hook to
   `if(ps&&window.HSKMoments&&(HSKMoments.takeOver(next,ps)||HSKMoments.daily(next,ps)))return;`
   Day 1 with a server moment keeps the ignition. `daily` handles every other case with `ps.extended && ps.now>0`.
2. Add `daily(next, ps)` to `course-moments.js`, reusing the ignition DOM and CSS in the lit state, with no swipe and no server acknowledgement:
   - The flame is lit at once. The count rolls from `now-1` to `now` (from `0` when `now` is 1).
   - The label is plural: use `courseMessage("streakDisplay.one|few|many")` and the existing RU plural rule (copy the `lbl` logic from `showStreakScreen`).
   - The panda arrives (same `moArrive` + poof), talks while the line types, then turns happy.
   - The week circles: every real active day of the week is checked, and today's circle pops last.
   - Then share and the CTA appear.
3. CTA: day 1 «Ertagacha!» / «До завтра!» / «То фардо!»; days 2+ «Qaytaman!» / «Я вернусь!» / «Бармегардам!». The `next` path is unchanged: checkpoint/next → `App.openCheckpointNext()`, otherwise `App.closeLevelUp()`. Rank-up and everything after it still follow.
4. Panda line, typed:

   | Day | UZ | RU | TJ |
   |---|---|---|---|
   | 2 | Qaytishingizni bilardim! Ertaga ham kutaman. | Я знал, что вы вернётесь! Жду вас и завтра. | Медонистам, ки бармегардед! Фардо ҳам интизорам. |
   | 3+ (n % 4 = 3) | Zo'r ketyapsiz! Ertaga ham shunday. | Отличный темп! Завтра так же. | Олӣ меравед! Фардо ҳам ҳамин тавр. |
   | 3+ (n % 4 = 0) | Olov kuchayyapti! | Огонь разгорается! | Оташ қавитар мешавад! |
   | 3+ (n % 4 = 1) | Har kuni bir qadam — ana natija! | Шаг за шагом — вот результат! | Ҳар рӯз як қадам — ана натиҷа! |
   | 3+ (n % 4 = 2) | Sizdan faxrlanaman! | Горжусь вами! | Аз шумо фахр мекунам! |
   | 1 without a server moment | Kuniga bitta dars yetadi! | Хватит одного урока в день! | Рӯзе як дарс кифоя! |

5. Keep the old screen code only as a fallback for when the module failed to load. In that fallback `streakCopy`, replace the unsupported claims:
   - `d14` becomes «Ikki hafta ketma-ket!» / «Две недели подряд!» / «Ду ҳафта пайдарпай!»;
   - `d3` becomes «Uch kun ketma-ket!» / «Три дня подряд!» / «Се рӯз пайдарпай!».
6. Tests:
   - Rewrite `tests/e2e/test_lesson_streak_celebration.py` to the new selectors (`.mo-count`, `.mo-wd`, `.mo-bubble`, CTA text). It used to assert `.sk-num`, `.sk-day` and the `cine` flight.
   - Add day-2 and day-6 cases (line, plural label «6 дней в ударе!», CTA «Я вернусь!»).
   - Add the checkpoint path and the PWA host (extend `tests/e2e/test_pwa_course_moments.py` with a lesson-completion case built on `LearningPage`).

### T2 — Android parity for ALR-16, ALR-16b and ALR-17 (build and test only, no release)

1. **Server.**
   - `app/api/android_course.py` `AndroidStudyPreferencesRequest` accepts `streak_target_days: Literal[7,14,30,50] | None` and `moment: MomentAck | None`; import `MomentAck` from `app/api/miniapp_preferences.py`.
   - `set_study_preferences` (`app/services/android_course_service.py`) saves the goal and applies the acknowledgement through one shared helper, used by both the Telegram/PWA path and the Android path, so the logic is never duplicated: move the ack + analytics block out of `apply_course_preferences` into `course_moments.record_ack(session, profile, user_id, ack)`.
   - Its response returns `streak_target_days`.
   - Tests: extend `tests/test_android_course_api.py`.
2. **DTOs** in `android/.../data/api/CourseGamificationDto.kt`:
   - `moment: CourseMomentDto? = null` and `@SerialName("goal_xp") goalXp: Int = 0`;
   - `CourseMomentDto(kind, key, trigger, previousStreak, askGoal, goal: MomentGoalDto(current: Int?, choices: List<Int>, xp: Map<String, Int>))`;
   - keep every field defaulted (the client JSON ignores unknown keys).
3. **UI.** New `feature/moments/StreakMoments.kt` with Compose scenes matching the web one to one:
   - **Ignition:** dark `#131F24`; a dark flame; «swipe up» via `detectVerticalDragGestures`, with tap as a fallback; a spark; the lit flame; count roll; `LiPanda` arriving with spring and poof; a typed bubble; the check-circle week; share + CTA.
   - **Goal:** three flames whose colour, scale and red heat change with the choice; four 3D cards with «+XP» from `goal.xp`; disabled CTA until a choice; «Later» only after a failed save.
   - **Daily streak:** the T1 copy.
   - Wire them into `feature/lesson/LessonCompletionCelebration.kt` in place of `CelebrationScene.STREAK → HskStreakCelebration`, and into `PracticeCompletionHero` `PracticeStreakStep`. On the course screen, show the moment from the map's gamification when idle.
   - Copy: same strings, in `res/values`, `res/values-ru`, `res/values-tg`.
   - The `share` action uses an Android share intent with the same text and `https://t.me/<bot>`.
4. **Tests:**
   - JVM tests for DTO parsing and the acknowledgement call;
   - Compose UI tests in the direct flavour (memory: connected tests only for `direct`; Pixel_8 emulator works on this Mac).
   - `./gradlew :app:testDirectDebugUnitTest :app:assembleDirectDebug`.
   - Screenshots from the emulator.

### T3 — ALR-19: 2026 year in review (seasonal; finish before 2026-12-27)

1. **Server.**
   - New service `app/services/course_year_review.py`, computed on read from existing tables only:
     - active days: distinct `course_xp_events.activity_date` in the year;
     - lessons: `activity_type='lesson'` events;
     - total XP;
     - longest streak in the year: computed from the sorted active dates;
     - new words: `course_word_mastery.created_at` in the year, distinct `zh`;
     - current level: course progress `level`;
     - most active month;
     - persona: the dominant `activity_type` group (lessons / practice / voice), or «streak keeper» when the longest streak is 14 or more.
   - Endpoints for Telegram (`/api/v3/...`, initData), PWA (`/api/v3/pwa/...`) and Android (`/api/v3/android/...`), reusing the existing auth helpers.
   - Shown as a once-only moment `year:2026` through `moment_state` (extend `course_moments`: kinds `ignite|year`, the key regex, the acknowledgement Literal).
   - Offered on the course home from 2026-12-20 to 2027-01-10 only when there are 3 or more active days.
   - Tests: SQLite and PG.
2. **UI.**
   - Duolingo story format: full-screen coloured cards (one fact each, a big panda pose, the highlighted number), a «N / 7» pager, swipe or tap to the next card, a share button on each card.
   - Then a «reveal» card (swipe up), a persona card and a share card with four tiles.
   - A card with a zero value is skipped.
3. **Copy** (`{n}` is real; RU uses the plural helper):

   | Card | UZ | RU | TJ |
   |---|---|---|---|
   | intro | 2026-yil natijalaringizni ko'ring! | Оцените свой прогресс за год! | Натиҷаҳои соли 2026-ро бинед! |
   | intro CTA | Boshladik | Поехали | Оғоз |
   | days | Bu yil {n} kun o'qidingiz. | В этом году вы занимались {n} дней. | Имсол {n} рӯз хондед. |
   | lessons | {n} ta dars tugatdingiz. | Вы прошли {n} уроков. | {n} дарс анҷом додед. |
   | xp | {n} XP to'pladingiz. | Вы заработали {n} XP. | {n} XP ҷамъ кардед. |
   | words | {n} ta yangi so'z o'rgandingiz. | Вы выучили {n} новых слов. | {n} калимаи нав омӯхтед. |
   | streak | {n} kun — bu yilgi eng uzun seriyangiz. Bundan ham uzoqroq bora olasizmi? | {n} дней — ваш максимум ударного режима в этом году. Сможете продержаться ещё дольше? | {n} рӯз — дарозтарин силсилаи шумо имсол. Боз дуртар рафта метавонед? |
   | level | Hozir siz {level} darajasidasiz. | Сейчас ваш уровень — {level}. | Ҳоло сатҳи шумо — {level}. |
   | reveal | Moment keldi. Natijani ochamizmi? | Момент настал. Готовы к развязке? | Лаҳза расид. Натиҷаро мекушоем? |
   | share | Natijalaringizni ulashing va yangi yilda ham o'qishda davom eting! | Поделитесь своими успехами и продолжайте учёбу в новом году! | Бо натиҷаҳоятон мубодила кунед ва дар соли нав ҳам хонданро идома диҳед! |

   Personas: lessons «Dars ustasi» / «Мастер уроков» / «Устоди дарсҳо»; practice «Mashq chempioni» / «Чемпион практики» / «Қаҳрамони машқ»; voice «Nutq ustasi» / «Мастер речи» / «Устоди нутқ»; streak «Olov qo'riqchisi» / «Хранитель огня» / «Посбони оташ».
4. **Analytics:** reuse `moment_shown` / `moment_completed`, with payload `kind="year"`, `card` and `action` (`share`, `close`, `done`).
5. **Android:** the same cards in Compose (build and test only).

### T4 — ALR-18: goal reached and record

1. **Server.** `course_moments` plans a `goal_reached` moment in the award that credits the goal XP (`goal_xp > 0`):
   - key `goal-reached:<start>:<n>`;
   - payload: `xp`, `next_choices` (only goals larger than `n`).

   It plans a `record` moment when the streak beats `longest_streak` and is 7 or more, and the goal was not reached the same day.
2. **UI** (same layout as T1):
   - the panda line «Maqsadga yetdingiz!» / «Цель достигнута!» / «Ба мақсад расидед!» with a big «+{xp} XP»;
   - CTA «Keyingi maqsad» / «Следующая цель» / «Мақсади навбатӣ», which opens the goal screen with the larger choices only.
   - Record: «Yangi rekord: {n} kun!» / «Новый рекорд: {n} дн.!» / «Рекорди нав: {n} рӯз!».
3. Telegram, the PWA and Android; tests as in T1/T2.

### T5 — ALR-05 + ALR-10: streak freeze and chest (owner decision 2026-12-14)

1. **Server (migration `0171`).**
   - The profile holds a reserve of up to 2 freezes.
   - The `award` streak transition uses one freeze per missed day when the reserve covers the whole gap. The streak then continues (`next_streak` respects the reserve), and a `freeze_used` moment is planned.
   - +1 freeze per completed 7-day streak run (once per run).
   - Pro: 1 repair a month within 48 h after a break (an explicit action). Free: no repair.
   - ALR-10: remove the dead `energy` field from snapshots. The Android DTO default stays. The path chest gives a freeze when the reserve is below 2, otherwise XP.
   - Tests for every boundary.
2. **UI.**
   - The ice-blue freeze appears in the week row on used days.
   - Moment copy: «Muzlatish seriyangizni saqlab qoldi!» / «Заморозка спасла ваш ударный режим!» / «Яхкунӣ силсилаи шуморо наҷот дод!».
   - Earned: «+1 muzlatish» / «+1 заморозка» / «+1 яхкунӣ».
3. Telegram, the PWA and Android.

### T6 — ALR-22: living Android widget with a daily panda unlock (Android only)

1. The server state feeds the widget's named but never-emitted specials: `COMEBACK`, `STREAK_BROKEN` and `NEW_USER` (`widget/WidgetVisualState.kt`).
2. After each streak day, Android shows the owner's reference screen once:
   - «Vidjet uchun yangi panda ochdingiz! Ertaga ham qayting.» / «Вы открыли новую панду для виджета! Возвращайтесь и завтра.» / «Барои виҷет пандаи нав кушодед! Фардо ҳам баргардед.»;
   - a carousel of widget looks (unlocked ones in colour, locked ones in grey) and «Davom etish» / «Далее» / «Идома».
   - The unlocked look must really be used by the widget.
3. Rewrite the install prompt so it promises only that.

### T7 — ALR-20: weekly and monthly recap

Reuse the T3 stories engine with real facts:
- **Weekly:** shown once on the first course-home open on Monday when last week had 2 or more active days.
- **Monthly:** shown once on the 1st.
- Not shown on a day the year review was shown.
- Key `week:<monday>` / `month:<yyyy-mm>`.

### T8 — ALR-21: HSK level-up moment and daily goal beat

- Replace the lesson-end `level` variant with a Duolingo-style full-screen moment: the panda, «{level} ochildi!» / «Открыт {level}!» / «{level} кушода шуд!».
- A short beat when `daily_xp` first reaches `daily_goal_xp` that day: «Bugungi maqsad bajarildi!» / «Цель на сегодня выполнена!» / «Мақсади имрӯза иҷро шуд!».

### Final report (executor, after the last task)

Append a "Executor report" subsection here with a table: task, branch, PR, status, evidence, and what is not verified (devices, production). Every task must have its PR open.

#### Executor report (2026-12-15)

All eight tasks are done as draft PRs, each built on the previous branch. Nothing is merged or deployed. Production was not touched: no database writes, no Railway changes, no deploys and no APK releases. Server tests ran on SQLite and on a scratch PostgreSQL (127.0.0.1:55439). Playwright browsers and the Android SDK could not be downloaded in the executor's environment. So browser e2e, Android JVM tests, the Android build, the instrumentation tests and the screenshots are **pending the local run below**. GitHub CI runs the browser and Android jobs on each PR.

| Task | Branch | PR | Status | Evidence | Not verified |
|---|---|---|---|---|---|
| T1 ALR-16b daily streak moment (web) | `codex/alr-16b-daily-streak-20261215` | #437 (depends on #436) | Draft, open | Server + Node tests (SQLite, PG); guards; OpenSpec `course-moments-daily-streak` | Browser e2e (Telegram host, PWA Chromium/WebKit), screenshots |
| T2 ALR-16 Android parity | `codex/alr-16-android-parity-20261215` | #438 | Draft, open | Android tool checks; i18n catalogs; OpenSpec `course-moments-android-parity` | JVM tests, lint, build, instrumentation, emulator screenshots |
| T3 ALR-19 year in review | `codex/alr-19-year-review-20261215` | #439 | Draft, open | Server tests (SQLite, PG); Node card test; OpenSpec `course-moments-year-review` | Browser walk-through, Android build/tests, screenshots |
| T4 ALR-18 goal reached and record | `codex/alr-18-goal-reached-20261215` | #440 | Draft, open | Server + Node tests; OpenSpec `course-moments-goal-reached` | Browser check, Android build/tests, screenshots |
| T5 ALR-05 streak freeze and repair | `codex/alr-05-streak-freeze-20261215` | #441 | Draft, open | Server tests (SQLite, PG); migration up/down on scratch PG; OpenSpec `course-streak-freeze` | Browser check, Android build/tests, screenshots |
| T6 ALR-22 widget panda unlock | `codex/alr-22-widget-panda-20261215` | #442 | Draft, open | Server tests; Android tool checks; full suite T1–T6; OpenSpec `widget-panda-unlock` | Android JVM tests, build, widget on a device, screenshots |
| T7 ALR-20 weekly and monthly recap | `codex/alr-20-recap-20261215` | #443 | Draft, open | Server tests (SQLite, PG); Node test; targeted run 2378 passed; OpenSpec `course-moments-recap` | Browser e2e, Android build/tests, screenshots |
| T8 ALR-21 level-up and daily goal beat | `codex/alr-21-level-up-goal-beat-20261215` | #444 | Draft, open | Server tests (SQLite, PG); Node test; targeted run 2582 passed; full suite T1–T8; OpenSpec `course-moments-level-up-goal-beat` | Browser e2e, Android JVM test/build, Android level-up (out of scope), screenshots |

**Full unit suite (T1–T8, branch T8, Python 3.12, PostgreSQL scratch):** 6131 passed, 1140 skipped, 15 failed. The failures are the allowed baseline `test_pwa_course_runtime::test_changed_anchor_preserves_the_working_inline_fallback` and 14 tests in `tests/test_native_account_rehearsal.py`, which also fail on the merge base `b5199c29` without these changes.

**Fixes made after the PRs were opened (all merged forward through T8):**
- T1: the PWA learning e2e `test_completed_part_continues_to_one_line_next_part_sheet` asserted the old `onclick` of the streak button; it now waits for the moment's button.
- T1: migration `0170_course_moment_state` skips the column when it already exists, like 0154 and 0171, so the admin "real 0103 through head" DDL test passes on PostgreSQL. The owner's plan PR #436 still carries the old 0170.
- T2: the private colour `MomentLine` in `StreakMoments.kt` clashed with the `MomentLine` enum and broke the Kotlin build; renamed to `MomentStroke`.
- T3: Android lint rejected the four Russian year-tile plurals without `%d` (ImpliedQuantity); the number is drawn above the label, so the check is ignored for those four only.
- T6: the three `widget_strings.xml` files are recorded in `localization/baselines/reviewed_ui_changes.json` for the i18n baseline guard.
- `main` (`1d54e7ea`, #435) was merged into T1 and forward.

**Local run list (one pass on the Mac):**

1. Install browsers: `python -m playwright install chromium webkit`.
2. Server and Node tests: `python -m pytest tests/test_course_moments_daily.py tests/test_course_moments.py tests/test_course_year_review.py tests/test_course_year_review_cards.py tests/test_course_moments_milestones_web.py tests/test_miniapp_preferences_api.py tests/test_android_daily_goal_sync.py tests/test_android_course_api.py tests/test_pwa_browser_auth.py tests/test_course_streak_freeze.py tests/test_course_streak_freeze_web.py tests/test_course_daily_goal_beat.py tests/test_course_level_up_goal_beat_web.py -q`.
3. Migration on **disposable loopback PostgreSQL only**: on a scratch database prepared with the predecessor schema, verify the `0169_smart_followup_shadow → 0170 → 0171 → 0169 → head` round trip and that an existing profile row survives. Separately use `tests/test_admin_pwa_postgres.py::AdminPwaPostgresConcurrencyTests::test_empty_qa_table_selection_runs_real_0103_through_reviewed_head_ddl` for the reviewed standalone initializer. Do not run legacy Alembic on an entirely blank database as a feature gate: the unchanged 0011 migration expects the previous application schema's `course_progress` table. Never point these tests at deployment data.
4. Browser e2e: the `miniapp-ui` job covers the Telegram fixture in Chromium, and the PWA in Chromium and WebKit. Include `test_course_moments_ignition.py`, `test_lesson_streak_celebration.py`, `test_pwa_course_moments.py`, `test_pwa_emotional_moments.py`, `test_course_recap.py`, `test_course_level_up_goal_beat.py` and `test_pwa_learning_parity.py` locally. Browser fixtures do not replace the installed iPhone PWA or the real Telegram WebView.
5. Android, from `android/`:
   - `./gradlew :app:testDirectDebugUnitTest :app:testPlayDebugUnitTest --tests 'com.pomp.hskai.feature.moments.*' --tests 'com.pomp.hskai.widget.*' --tests 'com.pomp.hskai.feature.lesson.DailyGoalBeatTest'`
   - `./gradlew :app:lintDirectDebug :app:lintPlayDebug :app:assembleDirectDebug`
   - `./gradlew :app:connectedDirectDebugAndroidTest -Pandroid.testInstrumentationRunnerArguments.class=com.pomp.hskai.feature.moments.StreakMomentScreenTest` and the same for `YearReviewScreenTest`.
6. By hand in the Telegram Mini App, the iPhone PWA and an Android emulator, in UZ, RU and TJ:
   - T1 daily moment on day 2 and day 6.
   - T2 ignition swipe and goal step.
   - T3 year in review between Dec 20 and Jan 10 with 3+ active days, shown once.
   - T4 «Maqsadga yetdingiz!», «Keyingi maqsad», «Yangi rekord».
   - T5 freeze earned on day 7, freeze used after a missed day, freeze from a chest, Pro repair offer (Free sees none).
   - T6 widget unlock screen and the three widget specials.
   - T7 weekly recap on a Monday and monthly recap on the 1st, shown once.
   - T8 daily goal beat once a day with the real numbers; «HSK 2 ochildi!» after the last HSK 1 lesson.
7. Screenshots go to `/mnt/project-files/hsk-ai/emotional-moments/t1/` … `t8/`, as each task's `tasks.md` lists.

## Decisions

- 2026-12-13 — ALR-01 goes first: data that is not captured cannot be
  recovered later, while lifecycle (ALR-02) can be computed retroactively from
  existing events.
- 2026-12-13 — ALR-01 stores daily per-learner aggregates, not raw per-review
  rows: bounded by bucket cardinality, no cross-learner hot rows, account purge
  by FK cascade, 90-day retention. Per-item FSRS fitting is out of scope until
  storage headroom and volume are verified.

- 2026-12-13 — ALR-02 reads the existing D5 verified return evidence (the
  `return_retention` definition), not XP days or `users.last_active_at`, so
  Admin has one definition of verified use. States are a snapshot at report
  time over 30 rolling 24-hour days; D14/D30 are added to the cross-app
  return series only. D30 was removed from the analytics integrity plan's
  scope on 2026-11-09; the owner's 2026-12-13 brief asks for it again.

## Current state

- 2026-12-13: audit matrix and catalog written. ALR-01 merged into `main`
  (PR #415, `862d7f91f`) with required CI green; deployment and production
  observation (first evidence rows, Knowledge Retention values) not yet
  recorded.
- ALR-01 shape: `course_word_review_daily` (migration `0166`) holds per-learner
  daily counts by skill, grading source, box before the review and timing
  (new/early/due/late/break); 90-day retention in the hourly loop; failures
  report `lessons/server_exception` at `srs_review_evidence` and never change
  the schedule. Admin: Course › Overall › Knowledge Retention card and panel
  (on-time recall overall and per 1/3/7/21-day interval, learner mean ≥5
  reviews, late return, new words, early share, per source with client/server
  grading). Platform filters show it as not instrumented.
- Known limits: practice answers are client-graded (shown separately from
  server-graded voice, mistake review and Learning Loop); adaptive in-lesson
  review (UIUX-007, flag off) keeps its own state and is not in this
  evidence; Admin window uses UTC dates against learner-local days (±1 day).
- ALR-02 merged into `main` (PR #416, `e4f5b6e65`), deployed:
  Course › Overall › "Learner state (now)": new / current (declining subset)
  / reactivated / at risk / dormant, DAU/WAU/MAU, DAU/MAU, weekly
  current-user retention and reactivation rate; D14/D30 rows in the cohort
  table. One statement, no correlated subquery. Synthetic scale (20k
  accounts, 1M course events, 300k usage rows, 50k Voice sessions): lifecycle
  0.17–0.22 s; all-time Course section 2.7–3.8 s with ALR-02 vs 1.7–1.9 s
  without (limits 5 s per statement, 8 s per section).
- How to measure after deployment: first rows within a day of practice; the
  on-time recall per interval is the input for ALR-03 after ≥4 weeks. Watch
  Postgres volume (ALR-00) — the table is bounded but the volume itself is
  unverified.

## Session log (newest first)
- 2026-12-22 — Previously unverified items were checked on the emulator (audio playback, microphone and speech-recognition flow, friend-quest sheets without sending) and in code (monthly quest points). New OpenSpec `course-lesson-formats` (ALR-42) from measured reference screens and runnable prototypes. Results in `research-local/duolingo-engagement/VERIFICATION_LOG.md`.
- 2026-12-22 — Quests hub research and a separate OpenSpec `course-quests-hub` (ALR-43). Section-open measurement comes first; Practice moves one level down, not out.
- 2026-12-22 — Deep Duolingo research.
  - Live emulator walk-through: two lessons, out of energy, quit prompt, full lesson-end queue from logcat.
  - Catalogs: 1276 analytics events, 1462 enums, 7682 data classes, 15 604 resources.
  - Gap analysis against HSK AI.
  - OpenSpec `course-engagement-mechanics` revised: widget stage handed to the widget agent; added the result screen (ALR-38) and tomorrow's reward (ALR-39); daily quests (ALR-40) and soft errors (ALR-41) listed as follow-ups.
  - Material kept locally (public repo).
  - No app code changed. Decisions D1 and D3 – D8 are open.
- 2026-12-21 — Owner brief: make the moments work like Duolingo's.
  - The Duolingo 6.109.5 APK from the owner's device was statically decompiled (mechanics only, nothing copied).
  - Findings are in "Reference mechanics" above.
  - New catalog rows ALR-31 – ALR-37.
  - OpenSpec `course-engagement-mechanics` (7 stages, validated) on branch `planning/duolingo-mechanics-parity-20261221`.
  - No app code changed. Owner decisions D1 and D3 – D6 are open.
- 2026-12-17 — ALR-29 coded (branch `codex/alr-29-moment-revisions-20261217`). Web (`course-moments.js` `HY`/`hero`, `course-v3.html` result and chest) and Android (`HybridLooks`, `HybridLitScene`, `HybridResult`): the result, chest, daily streak, freeze, goal, record, repair and HSK level-up draw a hybrid hero with the canonical Panda on a pedestal; 毕/胜/二 and the checkpoint/level dragon are removed. The ignition and the goal step keep the dark Duolingo layout, and the result's second step keeps the stage on both platforms. The Android rolling streak count was invisible (second row measured to zero height); now fixed. Lesson-end wording is left to ALR-27. The widget unlock is deferred: the owner reviews widgets from scratch.

- 2026-12-15 — The owner reviewed the T1 – T8 screenshots and asked for these changes:
  - the centred #434 Panda in place of the hanzi emblems, with per-screen poses and motion;
  - hybrid congratulation screens;
  - a widget unlock without a button;
  - one Panda everywhere (ALR-28);
  - month and year recaps in the Duolingo story format, with share images and a course-map badge (ALR-30).

  Mockups were drawn in Penpot pages 00 – 05. The Panda rule was written into the hsk-ai-ui Illustration guideline. The widget audit found three non-canonical panda sets. No app code was changed.

- 2026-12-15 — Owner brief, part 2: lesson focus (ALR-24), lesson emotional rhythm (ALR-25), contextual Trial (ALR-26), and short UI copy as a permanent rule (ALR-23, written into the hsk-ai-ui Typography guideline, the skill entry and `localization/README.md`) with a copy audit of the remaining surfaces (ALR-27). Audit of the existing praise, reactions, lesson-end chain, Trial and Trial-end reminders recorded above. Gates: the owner's full Duolingo lesson recording (not found on this Mac) and the open lesson PRs #433/#434 and #437 – #444.
- 2026-12-15 — ALR-06: the old Admin Mini App (`admin.html` user list and detail) showed the legacy bot `daily_practice_streak` (UTC day, never reset on a missed day) as "Серия"; it now shows the course streak the learner sees through the shared `visible_streak` rule, read-only and in one query per search. Remaining catalog items are data-gated or blocked: ALR-03/08 need ≥ 4 weeks of ALR-01 evidence (from 2026-12-13), ALR-09 needs reminder outcome volume, ALR-12 phase 2 delivery needs ~2 weeks of D39 shadow data (from 2026-12-14), ALR-07 waits for the Loop evaluation.
- 2026-12-15 — Executor T8 (ALR-21 level-up moment and daily goal beat): the award reports `daily_goal_reached` `{goal, xp}` on the award that first takes today's XP to the daily goal (at most once a day, no new state); the web shows a short beat with the server's numbers after the lesson and a full-screen panda moment «{level} ochildi!» in place of the old lesson-end level card (the old card stays as the fallback and for a pending level); Android shows the same beat on the lesson result. The Android level-up is out of scope (no level-end flow there). Server tests pass on SQLite and PostgreSQL, the Node test passes; browser e2e (`tests/e2e/test_course_level_up_goal_beat.py`), Android JVM tests, the build and screenshots are pending a local run. OpenSpec `course-moments-level-up-goal-beat`.
- 2026-12-15 — Executor T7 (ALR-20 weekly and monthly recap): `course_recap` offers on a Monday the week before (`week:<monday of that week>`) and on the 1st the month before (`month:<yyyy-mm>`, the month wins on a Monday the 1st), with 2 or more active days, once, never on the day the year in review was shown (`year_day`); the facts come from `course_year_review.period_facts` and ride on the home moment (no new route, no migration); the web draws them with the year's story cards in `course-moments.js`, Android with the shared `StoryCardsScreen`; new UZ/RU/TJ copy. Server tests pass on SQLite and PostgreSQL, the Node card test passes; browser e2e (`tests/e2e/test_course_recap.py`), Android JVM tests, the build and screenshots are pending a local run. OpenSpec `course-moments-recap`.
- 2026-12-15 — Executor T6 (ALR-22 living widget): `course_widget_looks` unlocks one of 19 widget looks per streak day (seeded from `longest_streak`, kept in `moment_state`, no migration) and sends `widget_looks` and the `new_user` / `comeback` / `streak_broken` specials from the server; Android shows the reference unlock screen once (`widget-look:<day>`) after every other moment, the widget uses only unlocked looks and features the newest one, and the install prompt now promises only the panda and the streak. Fixes found by the full suites and carried forward by merges: T1 serves `course-moments.js` from the asset route (it answered 404), T2/T3 moment copy got a canonical Android localization source, the T3 RU year intro takes the year as a `{year}` token, and the map's moment helper tolerates a missing date. Server tests pass on SQLite and PostgreSQL; JVM tests, the build and screenshots are pending a local run. Change `widget-panda-unlock`.
- 2026-12-15 — Executor T5 (ALR-05 streak freeze, ALR-10 freeze chest): migration 0171 adds a reserve of 0–2 freezes; a missed gap is covered all-or-nothing in the award, one freeze is earned at 7 streak days and from a chest while the reserve is below 2; once-only `freeze_used` moment with ice days in the week row; Pro learners can repair a broken streak once a month within 48 hours through the preferences call (409 `streak_repair_unavailable`); drawn in `course-moments.js` and Compose with the UZ/RU/TJ copy; server tests pass on SQLite and PostgreSQL; browser e2e, Gradle build and screenshots pending local run. OpenSpec `course-streak-freeze`.
- 2026-12-15 — Executor T4 (ALR-18 goal reached and record): `course_moments.plan_milestone` runs in the award that credits the goal XP; `goal_reached` carries the credited XP and only the larger goals, `record` comes once per streak run from 7 days and never on the goal day; drawn in `course-moments.js` and the Android scenes with the plan's UZ/RU/TJ copy; server tests pass on SQLite and PostgreSQL; browser e2e, Gradle build and screenshots pending local run. Also added exact-source monitoring exemptions for the T2/T3 changes to `android_course_service.py`. OpenSpec `course-moments-goal-reached`.
- 2026-12-15 — Executor T3 (ALR-19 year in review): `course_year_review` computes the year on read from the learner's own rows; read-only review endpoints for Telegram, PWA and Android; once-only moment `year:YYYY` offered on the course home Dec 20–Jan 10 with 3+ active days; story cards in `course-moments.js` and Compose `YearReviewScreen`; server tests pass on SQLite and PostgreSQL; browser e2e, Gradle build and screenshots pending local run. OpenSpec `course-moments-year-review`.
- 2026-12-15 — Executor T2 (Android parity for ALR-16/16b/17): shared `course_moments.record_ack`; the Android study preferences call saves `streak_target_days` and the moment report; `feature/moments` screens (ignition, goal, daily) in the lesson result, practice and course home; server tests pass on SQLite and PostgreSQL; JVM and UI tests written, Gradle build and screenshots pending local run (Android SDK cannot be downloaded here). OpenSpec `course-moments-android-parity`.
- 2026-12-15 — Executor T1 (ALR-16b): every streak day uses the moments layout (`HSKMoments.daily`), fallback d3/d14 copy corrected; unit tests and guards pass; browser e2e written but not run (Playwright browsers cannot be downloaded in the executor's environment). OpenSpec `course-moments-daily-streak`.
- 2026-12-15 — Owner: keep the honest goal multiplier; no streak day may keep the old screen (T1); the work goes to an executor agent through the execution queue, the lead reviews at the end.
- 2026-12-15 — Owner review of the first screens: Duolingo one-to-one look except the brand button; very short copy, typed when longer, a moving panda; XP in place of gems (35/140/210/350, really credited). Day-2 reference recording → ALR-16b; daily widget unlock reference → ALR-22.
- 2026-12-15 — Owner replies: the panda is the main character; the Telegram Mini App must never be left out; the widget should be a living, daily-changing companion (ALR-22). Order left to us: ALR-15/16/17 first.
- 2026-12-15 — Owner brief: emotional moments (Duolingo references: ignition, goal, year in review). Audit of the existing streak, goal, celebration, share and analytics pieces; ALR-15 – ALR-21 added with trigger rules, design rules and order; awaiting the owner's go on the order and copy.
- 2026-12-14 — #430 (ALR-12b), #431 (D39 shadow), #432 (NXT-017 SDK preload) merged and deployed.
- 2026-12-14 — #425 and #426 merged and deployed (`c3cd669c1`, `40b04de9c`); first 36-hour phone report and native review seen in production at 06:33 UTC. Measured send delay → ALR-14c.
- 2026-12-14 — ALR-14 (b): Android Smart never delivered (capability tied to the 15-minute token); fixed server-side: 36-hour report, FCM wake, Telegram keeps a working path, phones are destinations only for a native owner. Also fixed a CI hang (rollout test fixture left open on skip).
- 2026-12-14 — #423 merged and deployed. Read-only production check found ALR-14 (a) and (b); ALR-12b parked, ALR-14 (a) fixed first (PR #425).
- 2026-12-14 — D38: #419 (ALR-12 phase 1) and #420 (adaptive habit, no gap wait) merged and deployed; Smart sole-sender PR next.
- 2026-12-13 — ALR-12 phase 1 implemented locally; D34/D35 renumbered to D36/D37 (numbers were taken).
- 2026-12-13 — ALR-04 merged (#418, `b0e9be0f8`), deployed. Next: ALR-12 phase 1.
- 2026-12-13 — ALR-04 implemented and verified locally (server, Telegram, PWA worker, Android); owner gave D37 (ALR-12).
- 2026-12-13 — ALR-02 merged (#416, `e4f5b6e65`); ALR-00 closed (volume 1 GB). Next: ALR-04.
- 2026-12-13 — ALR-01 merged (#415, `862d7f91f`).
- 2026-12-13 — ALR-02 implemented locally (readers, panel, D14/D30, tests, scale run); PR after ALR-01.
- 2026-12-13 — ALR-01 capture, retention, monitoring, Admin reader and panel implemented; SQLite, PostgreSQL 15, monitoring chain, coverage checker, V10 regression, i18n and Admin browser checks pass locally. Merged `origin/main` `da408a7f5` into the branch.
- 2026-12-13 — Audit of 3.1–3.9 on `03f4377e5`; catalog created; ALR-01 started.
