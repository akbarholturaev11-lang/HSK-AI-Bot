# Design

## Context

### What exists (`origin/main` `0d083b604`)

- **XP award.** `course_gamification_service.award` writes `course_xp_events` rows typed `lesson`, `voice`, `test`, `mistake_review`, `challenge`, `streak_goal`, `reward_chest`.
- **Moments.** `course_moments.py` keeps per-learner once-only state in profile JSON.
- **Rewards.** The freeze reserve and the XP chest are already real (`course_streak_freeze.py`).
- **Navigation.**
  - Web: a section bar with course, practice (`renderMashq`), voice (`renderVoice`), rating and profile.
  - Android: `MainTab { COURSE, PRACTICE, VOICE, RATING, PROFILE }`.
- **Friends.** There is no friendship. `referrals` records who invited whom, with `pending` and `active` states.
- **Learning Loop.** The `unified-learning-loop-experiment` plan has missions and a collection but no daily quests.

### Reference facts used

The full notes are in `docs/learning-retention/duolingo-research/QUESTS_RESEARCH.md` (in the repository).

- Quest count by learner type is 1 / 2 / 3 / 1 (new, new day two, regular, returning).
- Quests are chosen by weight from three slots, and overlapping quests never meet.
- A set holds for the local day and resets at local midnight.
- The reward set is XP boosts, gems and a freeze. Chests are tiered.
- Completed quests add points to a monthly challenge with two midway beats.
- A friend quest is weekly, has a shared goal and per-person shares, a nudge and a gift with a cool-down, and a consented partner.

### HSK AI data used

Read-only, 30 days.

- 191 active learners.
- 51 % studied on one day only.
- 61 % of active learner-days had two or more lessons.
- AI Voice, tests and mistake review: 42, 16 and 12 learners.
- One referral pair was active in the same week.

## Goals / Non-Goals

**Goals:**

- Give every learner a small, finishable goal each day, and a longer one each month.
- Make Practice reachable from Quests without losing any section.
- Work the same on Mini App, PWA and Android, from server state only, so a later iPhone app only draws.

**Non-Goals:**

- Gems, a shop, leagues, or any new currency.
- Rendering widgets and icons (widget workstream).
- Inviting people to a social feature that has no partners yet.

## Decisions

### 1. State lives in the profile JSON for Stages 2–4

**Choice.**

- `moment_state`-style key `quests` = `{day, tz, set: [{id, type, slot, target, progress, done, chest}], month: {ym, points, badge}}`.
- No migration.

**Why.**

- One small set per learner per day.
- Bounded and per learner, like the other moment state.
- An account purge already clears the profile.

**Alternative.** A `course_quests` table. It is rejected for Stages 2–4 because nothing needs cross-learner queries yet. Stage 5b is where a table first becomes necessary.

### 2. The server assigns, the client only draws

**Choice.** Unlike the reference (client picks), the server picks the set and returns it with progress.

**Why.** It makes web, Android and a future iPhone client identical, and the weights can change without a release.

**How the set is picked.**

- Slots easy / core / hard.
- A weighted draw from the quest types the learner can finish today.
- Overlap groups are excluded together.
- A seed of `(user, local day)` makes the draw stable and testable.

### 3. Progress is derived from confirmed events

**Choice.**

- Quest progress is incremented inside the same transaction as the award (lesson, XP, voice, mistake review).
- The increment uses the activity's dedupe key, so a replay never counts twice.
- «No-mistake lesson» and «run of N» use the confirmed `max_run` and mistakes of the lesson completion (see `course-engagement-mechanics`, Stage 1).

**Why.** It reuses the award's idempotency and adds no second source of truth.

### 4. Rewards reuse existing mechanisms

**Choice.**

- XP: an `activity_type` `quest_chest` XP event with a dedupe key.
- Freeze: the existing freeze grant, only while the reserve is below its maximum.
- Tomorrow's reward: the `tomorrow` slot from `course-engagement-mechanics`, Stage 4.

**Why.** There is no new economy to balance.

### 5. Navigation: Quests second, Practice behind it

**Choice.**

- The second bottom tab becomes Quests.
- `renderMashq` / `PRACTICE` becomes the «Amaliyot» page, opened from a card at the bottom of Quests and from the more menu.
- The old entry stays for two weeks.
- A server flag `COURSE_QUESTS_TAB_ENABLED` switches the order.

**Why.** 8 of the Practice sections have unmeasured use. Moving them one level down is reversible; deleting them is not.

**Prerequisite.** Stage 1 adds the section-open event, and the order inside Amaliyot follows the data.

### 6. The partner quest starts without friends

**5a.**

- The weekly goal is shared with the Panda.
- The Panda's pace is a fixed fraction of the goal (for example 60 % by day 5), shown as such.
- A community goal is an optional second bar.

**5b.**

- Real friends need a friendship model: two-sided consent, first-name and weekly XP only, leave, block and mute.
- It also needs new tables and a migration plan.
- It is its own decision (D3) and its own PR set.
- The `referrals` table is not reused as friendship, because an invite is not consent to share progress.

### 7. Connections

**Smart.** One extra line in the existing streak reminder («2 quests left»). The sole sender and its suppression rules stay.

**Widget and icon.** The snapshot adds `quests_left` and `month_badge_progress`. Rendering is the widget workstream's.

**Lesson end.** The quest line sits inside the daily streak moment, shown on the first lesson of the day and when a quest completes. It never adds a second moment.

**Learning Loop.** A Loop mission can be one of the quest types, so there is a single system.

## Risks / Trade-offs

**Navigation change.** It affects every learner.

*Mitigation:* a server flag, Practice still reachable, a two-week parallel entry and a 14-day section-open readout first.

**Quests that cannot be finished.**

*Mitigation:* assignment only from what the learner can do today, and an easy first quest.

**XP inflation.**

*Mitigation:* a chest gives at most one XP reward per quest, with a cap per day.

**Panda partner can feel fake.**

*Mitigation:* the pace is stated plainly, and 5b follows when friendships exist.

**Small sample.** At about 190 active learners a month, effects are read as direction only. Success is judged by quest completion, next-day return and Practice use, over several weeks.
