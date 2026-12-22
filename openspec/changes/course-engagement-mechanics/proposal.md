# Proposal

## Why

Owner brief 2026-12-21/22: keep the learner interested in every lesson and coming back every day. Compare everything HSK AI built with Duolingo in depth, then adapt it. The streak, the goal, the freeze, the widget and the recaps (ALR-15 – ALR-30) were tuned from screenshots and recordings. This plan replaces those guesses with the reference app's real mechanics.

**Evidence.**

- Static analysis of the Duolingo Android APK 6.109.5, signed by Duolingo: code, enums, resources and analytics events.
- A live walk-through of the same app on the emulator (2026-12-22): two lessons, the out-of-energy path, the quit prompt and the full lesson-end queue from logcat.
- The material is kept in `docs/learning-retention/duolingo-research/`. The repository is private (owner, 2026-12-22); the material is Duolingo's property and must stay private. Main files: `MASTER_RESEARCH.md`, `DUOLINGO_MECHANISMS.md`, `HSK_AI_GAP_ANALYSIS.md`, `IMPLEMENTATION_REQUIREMENTS.md`, and the searchable `report.html` with screenshots.
- No Duolingo code, art, animation, sound or text enters HSK AI. Mechanics, numbers and rhythm are adapted. The Panda, the colours, the sounds and the UZ / RU / TJ copy are new.

**Canonical context.** [docs/learning-retention/ADAPTIVE_LEARNING_RETENTION_CONTEXT.md](../../../docs/learning-retention/ADAPTIVE_LEARNING_RETENTION_CONTEXT.md): catalog rows ALR-31 – ALR-41 and the section "Reference mechanics".

**Boundary.** Widgets and dynamic app icons belong to the widget agent: branch `codex/panda-widgets-icons-research-20261221`, `docs/smart-reminders/panda-widgets-icons/`. This plan only supplies server fields the widget may read. New widget findings are handed over in `docs/learning-retention/duolingo-research/WIDGET_ICON_NEW_FINDINGS.md`.

## What Changes

**Stage 0 — undelivered moments (ALR-31, P0).** In the first week, 26 planned moments never reached a learner. Count them by path and platform, record expiries, and fix the paths that are bugs. No new screen.

**Stage 1 — in-lesson rhythm (ALR-32, implements ALR-25).**

- *Run beat.* Shown at 5, 10, 15, 20 and 25 correct answers in a row, then every 5th in lessons longer than 25 graded cards.
  - It is a large count over the answer area, at most 1.2 s, with no input lock and the Panda only.
  - It replaces the full-screen `comboPop`.
- *Run continuity.* The run continues into the learner's next lesson on the same local day, and resets on a mistake or a new day. The server keeps the best run.
- *Heat.* The lesson progress bar warms from 3, 5 and 10. The edge glow is removed.
- *Ascending tone.* The correct-answer tone rises in 3 – 5 steps.
- *Mid-lesson Panda.* One short line at about halfway, only while the learner is doing well.
- *Perfect lesson.* Its own reaction.
- *First mistake.* A calm line on the first mistake in the first three lessons and after a comeback.
- *Quit prompt.* A sad Panda and the real minutes left, with «Davom etish» first.
- *Can't listen.* Listening cards can be skipped for the current lesson; the speaking skip already exists.

**Stage 2 — lesson result (ALR-38).**

- A short «Dars tugadi!» beat.
- Then the Panda with a one-word headline and three stat cards: XP, accuracy, time. Each card's label is one word chosen by its value.
- Two or three Panda variants per outcome.

**Stage 3 — streak earnback for everyone (ALR-33).** A broken streak can be won back by completing `EARNBACK_LESSONS` lessons within `EARNBACK_DAYS` local days. Progress shows after every lesson. The Pro instant repair is unchanged. It sits behind `COURSE_STREAK_EARNBACK_ENABLED`. There is no migration.

**Stage 4 — tomorrow's reward (ALR-39, decision D7).**

- After the first lesson of a day, the server creates one locked reward that opens only on the learner's next local day, for example double XP on tomorrow's first lesson.
- Today it shows locked on the result; tomorrow it shows as ready on the course home.
- It sits behind `COURSE_TOMORROW_REWARD_ENABLED`.

**Stage 5 — streak ladder after 50 days (ALR-34).**

- Rungs 75, 100, 150, 200, 250, 300 and 365.
- Milestone style on 3, 7, 14, 30, 50, 75, 100, 125, 150, 200, 250, 300 and 365.
- Day-one goal choices are 7, 14 and 30 only.

**Stage 6 — comeback (ALR-35).** On a comeback day the lesson end stays short (no recap or Trial that day). The first-mistake line from Stage 1 applies.

**Stage 7 — late streak saver (ALR-37, decision D6 on 2026-12-28).** The reference resends an unanswered reminder after 1 hour, and sends one last saver at 23:50 local time. Only the variant the owner picks is implemented.

**Follow-ups that need their own OpenSpec** (listed here, not built here):

- daily quests (ALR-40, D5), merged with the Learning Loop missions;
- soft errors on choice cards and switching on the in-lesson repair of UIUX-007 (ALR-41).

## Capabilities

### New Capabilities

- `course-lesson-rhythm`: run beats and continuity, heat, tone, mid-lesson Panda, perfect lesson, first mistake, quit prompt, listening skip and the lesson result cards.
- `course-streak-earnback`: the free earnback of a broken streak.
- `course-tomorrow-reward`: the next-day locked reward.
- `course-moments`: added requirements for moment delivery, the streak ladder and day-one choices, and the comeback chain. The capability is still defined by the unarchived `course-moments-*` changes, which add to it the same way.

### Modified Capabilities

None under `openspec/specs/`. Stage 7 adds its delta only after decision D6.

## Impact

- **Server:**
  - `app/services/course_moments.py`;
  - `course_gamification_service.py`;
  - `course_streak_freeze.py`;
  - the lesson-completion route (`max_run`);
  - the Smart follow-up only after D6.
- **Database:** no migration. New keys go into the `moment_state` and `streak_freeze_state` JSON.
- **Web (Telegram Mini App and iPhone PWA together):**
  - `app/static/course-v3.html`: lesson flow, feedback, progress bar, result, quit;
  - `app/static/course_v3_data/course-moments.js`.
- **Android (Direct and Play):**
  - `feature/lesson`;
  - `feature/moments`;
  - lesson result;
  - Play keeps only Play-allowed code.
- **Future iPhone app.** Every decision is in the server response, so an iOS client only draws.
- **Panda.** New poses come from the canonical #434 model (ALR-28). The pose brief is in the research `CHARACTER_EMOTIONS.md`.
- **Copy.** New UZ / RU / TJ lines, each one short line (ALR-23), in the canonical catalogs.
- **Analytics.**
  - Existing `moment_shown` / `moment_completed` with new kinds.
  - A lesson-level `combo_moment`.
  - `lesson_quit_prompt` (`shown` / `stay` / `quit`).
  - `perfect_lesson`.
- **Excluded:**
  - energy and gems;
  - purchases;
  - league changes;
  - social streaks and quests;
  - the perfect-week jackpot;
  - device alarms;
  - widgets and icons (widget agent);
  - any Duolingo asset or copy.
- **Rollback.**
  - Stages 3 and 4 sit behind server settings, default off.
  - Client stages are reverted by their PR.
  - Older clients ignore new JSON keys.
