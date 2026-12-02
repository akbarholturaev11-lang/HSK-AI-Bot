# Proposal

## Why

Learners and the owner report that lessons feel repetitive. Repetition alone is not the whole problem: a learner also cannot see how much they actually know, what they can now do with it, or why the next lesson is worth opening. The product needs a loop of **learn → apply in a real situation → see verified knowledge and ability grow → want the next step**. The owner's goal is an intrinsically interesting, visible learning process that reduces the need to push people to study and makes the value of continuing with Pro clear. A 50/50 test must assess both learning benefit and increased confirmed paid Pro conversion; more clicks or game-like activity alone meets neither goal. Conversion uplift is a hypothesis to verify, not a consequence assumed from engagement.

This revision (2026-12-02) keeps the change and PR from 2026-11-27/28 and reviews it against GitHub main `434c7af3b557dd147ff1977abf7c13d7d4e985cd`, the private aggregate archive and four product mechanisms the owner asked to evaluate: a personal knowledge collection, a personal mission, curiosity and social connection. [Evidence](evidence.md) separates source facts, aggregate observations, research and gaps. Private figures stay in the owner-local memo, not in this public repository. No runtime, migration, flag or release changes here.

## What Changes

- Keep the **two experiential families** from the previous revision: a two-character scene with a pause where the learner takes a role, and a practical mission with find/repair/reapply. The mission also becomes the evidence behind the personal mission (one exercise, two uses).
- Add a **personal knowledge collection** as a read-only projection over existing word-mastery, completion and mistake records. It separates word recognition from pronunciation and other response modes. Historical exposure and review scheduling are not verified ability; positive recall labels require server-graded, unaided, dated evidence in that skill. Due means review scheduled, never forgotten, with one existing refresh action. No new table, currency or page.
- Add a **personal mission** to the existing result: what the learner can now do with this part (can-do + one example line), marked *demonstrated in this task and response mode* only after a first unaided mission success. The next-part promise is published only when that actual admitted lesson teaches and offers the promised objective; otherwise use its title. The existing onboarding goal selects the emphasis (exam coverage or real-life situations). No new mission system or map.
- Add **curiosity** at existing hand-offs: the existing next-part sheet shows the next part as a real-life question, and the scene pause asks the learner to predict the reply. No random rewards, fake scarcity or new reminder copy in v1.
- **Social stays equal in both arms and is evaluated separately.** Healthy competition remains the next priority. Existing ranking, leagues and async duels have stored results and XP facts, but their effects are unmeasured. Analyze participation, repeat duels and learning after win/loss/tie resolution before selecting that follow-up; low traffic does not establish ineffectiveness. The current archive lacks those metrics (§5 evidence), so the production aggregate read remains an explicit prerequisite. Nothing social is added to `learning_loop_v1`.
- **Simplify the experiment to fit real traffic.** Treatment ships on the shared course page (Telegram Mini App + learner PWA) and Android. Desktop and bot chat stay on the base path. Enrollment is capability-gated and symmetric. Existing-data checks and power sensitivity precede substantial implementation. One preregistered primary (qualified learning days) is stratified by new/existing cohort with pre-period covariate adjustment, with per-cohort harm guardrails. The server receipt doubles as the stop lease: ≤15 s mode-cache age plus <45 s from client request-send to item start bounds stopping at 60 s without a second lease system. Shadow previews do not enroll accounts into A/B.
- Add **paid Pro conversion as the business outcome** of this same learning experiment, reusing existing canonical payment/funnel sources and Admin reporting. Keep qualified learning days as the single statistical primary; report first-purchase conversion among baseline-eligible accounts as a prespecified secondary with its own denominator, uncertainty and refund guardrail. No extra paywall, sales experiment, discount or checkout redesign.
- Keep immutable 50/50 account assignment in the existing event store, one neutral exercise receipt table, common unaided probes in both arms, default-OFF delivery and the existing Admin experiment disclosure.

## Capabilities

### New Capabilities

- `contextual-course-exercises`: scene and mission families, source-safe reuse and media/client fallback.
- `course-session-composition`: objective-preserving optional practice, preserved resume and the curiosity hand-off to the next part.
- `learning-transfer-evidence`: comparable application/recall evidence, the personal knowledge collection, the personal mission and one truthful next action.
- `account-learning-experiment`: capability-gated immutable assignment, calibrated analysis, bounded stop and the separate social evaluation.

### Modified Capabilities

None. Existing `admin-real-analytics` privacy, ownership and bounded-read requirements apply unchanged.

## Impact

Extends the existing lesson planner and card factories, the confirmed result projection and its PWA/Mini App and Android renderers, the authenticated course adapters, the canonical event store, existing diagnostics/coverage and the Admin experiment disclosure. Adds one migration for the neutral receipt table and a reviewed can-do/objective sidecar generated by the existing course data generator. No second curriculum, SRS, Daily Plan, XP economy, mission system, social feature, media provider or dashboard.

Platforms: Telegram Mini App and learner PWA (shared `course-v3.html`) and Android Direct/Play receive the treatment. macOS/Windows Desktop (frozen, near-zero active learners) and bot chat lessons keep the base path; this **replaces** the previous revision's Desktop freeze exception. Public site is unchanged.

Authority: [AGENTS.md](../../../AGENTS.md), [AI_RULES.md](../../../AI_RULES.md), [PROJECT_MEMORY.md](../../../PROJECT_MEMORY.md), [localization](../../../localization/README.md), [content QA](../../../localization/AI_CONTENT_QA_POLICY.md), [UI skill](../../../.agents/skills/hsk-ai-ui/SKILL.md), [adaptive](../course-adaptive-lesson-engine/), [pictures](../course-interactive-flashcards/), [value-first](../value-first-learning-pro/), [analytics](../../../docs/analytics/ANALYTICS_INTEGRITY_IMPLEMENTATION_PLAN.md), [monitoring](../../../docs/monitoring/MONITORING_CONTEXT.md) and [performance](../perf-pwa-android-backend/tasks.md). Preserve source/order/answers/progress, ownership, SDK/auth, billing/referral and reward dedupe. Rollback returns everyone to the base path without erasing accepted evidence or populated schema.
