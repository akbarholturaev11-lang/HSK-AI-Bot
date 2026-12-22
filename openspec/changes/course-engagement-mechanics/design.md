# Design

## Context

### What already exists (`origin/main` `0d083b604`)

**Award** (`course_gamification_service.award`):

- streak, longest streak, first-of-day +5 XP;
- daily goal (`daily_goal_reached`), goal XP 35/140/210/350;
- freezes (`course_streak_freeze.py`: reserve 0–2, earned at 7, break record `{streak, last, start}`);
- Pro repair (monthly, 48 h, restore = broken + current run).

**Moments** (`course_moments.py`). Pending moments live in `moment_state` JSON and are shown one at a time after the lesson result or on the course home (ALR-15).

**Web lesson** (`course-v3.html`):

- `Flow.streak` counts the run inside one lesson only;
- `edgeGlow` reacts at 3/5/10;
- `comboPop` covers the screen at every 5th, with monkey/dragon and a `beep`;
- hearts never block;
- lesson resume is stored locally (`saveLessonResume`, `saveLessonMastery`);
- speaking can be skipped (`Foundation.skipSpeak`), listening cannot;
- the adaptive repair queue exists (UIUX-007, flag off).

**Android lesson.** `LessonViewModel` mirrors the run count. The result is `LessonCompletionCelebration`.

### Reference facts used here

Full evidence is in `docs/learning-retention/duolingo-research/`, in the repository.

**Run moments**

- Beats at 5/10/15/20/25, then every 5th, plus "perfect" (`ComboMoment`).
- Count text over the answer area.
- The run continues across sessions (`startingCombo`; a run of 50 observed).
- Best run stored with date.

**Heat.** Progress bar thresholds 3 / 4 / 5 (`ProgressBarStreakColorState`); observed green → gold → blue gradient.

**Sound.** 15-step ascending correct tone (`AscendingCorrectSFX`).

**Mid-lesson coach.** About 50 %, no energy cost.

**Mistakes**

- Retried at the end at no cost.
- Choice cards eliminate a wrong option (`GradingVariant.TRY_AGAIN`).

**Quit prompt.** It states the minutes left, with the stay action first.

**Result.** A short end beat, then three cards (XP, accuracy, time), each label chosen by value, and a randomised character animation (`SessionCompleteCharacterAnimation`, 40+).

**Daily quests.** Three small quests with chests. The second chest is a reward locked until tomorrow (observed «23 ч»).

**Earnback.** Server-set sessions within 3 days (4 or 5 in experiments). The window starts at the break end + 2 days. Progress after every lesson.

**Goals.** `StreakGoalsToPick` 7/14/30/50 with per-day tiers 5/10/7/7; day one capped at the third option. Milestones 3 … 365.

**Reminders.** Resend after 1 h; late saver at 23:50 local (experiment).

**Lesson-end order.** The server arranges it (`mustShow` / `canWait`). Observed queue: result → streak → offers → daily quests → legendary.

## Goals / Non-Goals

**Goals:**

- Adopt the mechanics and numbers that make a lesson feel fast and rewarding and give a reason to return tomorrow.
- Ship on all three clients at once, reusing the award, moments arbiter, freeze state and catalogs.

**Non-Goals:**

- Energy, gems and purchases. Energy was removed by owner decision ALR-10. The reference "a good run refills your resource" idea is not adopted here.
- Duolingo's long lesson-end chain. The owner's one-moment rule stays.
- Widgets and icons (widget agent). Daily quests and soft errors need their own OpenSpec.
- Any Duolingo asset or copy.

## Decisions

### 1. Run beat over the answer area

**Choice.** A count label (for example «10 ketma-ket!») shown over the answer area at the reference thresholds:

- for at most 1.2 s;
- `pointer-events: none` on the web;
- a non-blocking overlay on Android.

**Why.** The reference never covers the screen for a run, and a blocking overlay slows the flow.

**Rejected alternative.** A cap of two overlays per lesson.

### 2. Run continuity through the day

**Choice.**

- `moment_state["run"]` = `{n, day}`.
- The lesson completion sends `max_run` (longest in the lesson) and `end_run` (the run at the end).
- The award stores `end_run` when `day` is the learner's local today, and bounds both values by the graded count.
- The client starts `Flow.streak` from `run.n` when `run.day` is today.
- `moment_state["best_run"]` = `{n, day}` is kept from `max_run`.

**Why.** The reference carries `startingCombo` across sessions. The bound blocks inflated values, and the run grants no reward.

### 3. Heat and tone

**Choice.**

- The bar colour follows the run thresholds 3 / 5 / 10 with brand tokens. A sparkle runs on the bar when the lesson ends with zero mistakes.
- The tone uses 3 to 5 new HSK AI sounds, chosen by the run, and respects the sound setting.

### 4. Quit prompt minutes

**Choice.**

- `ceil(remaining_cards × median_seconds_per_card / 60)`, at least 1.
- The median comes from the current lesson's answered cards, or 20 s by default.
- No server change.

### 5. Result cards

**Choice.**

- XP comes from the award.
- Accuracy and time come from the client's graded counts, as today.
- Labels come from bands. Accuracy: 100 / ≥90 / ≥70 / else. Time: ≤3 / ≤6 / ≤10 / else minutes.
- The Panda pose comes from the outcome band, with 2–3 variants picked at random.
- The moment chain is unchanged and still follows.

### 6. Earnback reuses the repair restore path

**Open.** `streak_freeze_state["earnback"]` = `{lost, break_day, until, need, done}` is opened by the break record.

**Count.** Lessons only (`activity_type` lesson) before `until`.

**Complete.**

- Restore through the same code as the Pro repair: broken streak + current run; the missed days are marked `"earnback"` in the week row.
- Plan `earnback-done:<break day>`.
- A Pro repair closes the earnback.

**Defaults and switch.** D1 defaults are 3 / 3 / 3, behind `COURSE_STREAK_EARNBACK_ENABLED` (default false).

### 7. Tomorrow's reward

**Storage.** `moment_state["tomorrow"]` = `{kind, opens_on, state}`.

**Create.** The first lesson of the day creates it when no reward is active.

**Use.** The first lesson of `opens_on` doubles that lesson's base XP once:

- an `activity_type` `tomorrow_reward` XP event with a dedupe key;
- `state` becomes `used`;
- it is visible in leagues like any XP.

**Expire.** A reward is `expired` when `opens_on` has passed unused.

**Switch.** `COURSE_TOMORROW_REWARD_ENABLED` (default false).

**Alternatives considered.**

- A freeze as tomorrow's reward: too valuable, and it overlaps the chest.
- No reward, only a promise: rejected, it is fake.

### 8. Ladder and comeback

Unchanged from the first plan:

- `GOAL_LADDER` and 7 XP per day above 50 (D3);
- day-one choices 7 / 14 / 30;
- milestone style on ladder days;
- `moment_state["comeback_day"]` blocks the recap and the Trial that day.

### 9. Late saver

The D39 options are recorded; only the owner's pick is built, in the existing follow-up worker.

## Risks / Trade-offs

**Lesson UI conflicts.** The change touches the same feedback bar and result screen as earlier lesson work.

*Mitigation:* start from latest `main`, and approve a Penpot mockup first.

**Streak correctness (earnback).**

*Mitigation:*

- server tests on SQLite and PostgreSQL;
- cases for break, partial, expiry, completion, a Pro repair during an earnback, freezes and timezones;
- the switch defaults to off.

**XP inflation (tomorrow reward, ladder).**

*Mitigation:* at most one doubled lesson per day, ladder rewards are rare, and both are switchable.

**Manipulative feel (quit prompt).**

*Mitigation:* real minutes, a calm Panda, one line, and leaving is always one tap.

**Small sample.** At 13–30 learners a day, effects are read as direction only. Success is judged by lesson completion, next-lesson starts the same day, and D1/D7 return over several weeks.
