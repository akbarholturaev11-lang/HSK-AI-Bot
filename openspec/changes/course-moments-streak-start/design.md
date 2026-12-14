# Design

## Decisions

1. **Decide at award, deliver anywhere.** `award()` knows the transition: previous streak, previous day, first activity today. Later reads do not, so the decision is taken there and stored as `moment_state.pending`:

   ```
   {kind: "ignite", key: "ignite:<local date>", trigger, previous_streak, ask_goal}
   ```

   `snapshot()` returns it as `moment` only while `key` is today's local date and has not been shown. The course map carries it too, so a streak started by voice practice, mistake review or the bot is still shown once on the course home.
2. **Trigger and goal rule.**
   - `first`: no earlier activity day.
   - `comeback`: gap ≥ `LONG_BREAK_AFTER_DAYS` (8).
   - `restart`: any other new streak.
   - `ask_goal`: no goal, or `restart` / `comeback`. The previous goal is preselected. A goal chosen in onboarding is not asked again on the first day.
3. **Once only.** Acknowledging (`moment: {key, action}`) with `action = shown` moves the pending key to `moment_state.shown` and records `moment_shown`. `goal` and `close` record `moment_completed`; the goal itself is the existing `streak_target_days` field, saved in the same request. A stale or foreign key is ignored, not an error.
4. **Placement.**
   - After a lesson: the moment replaces `showStreakScreen` on that day and keeps its `next` path (checkpoint sheet or close). Rank-up, ads, study setup and feedback run after it, unchanged.
   - On the course home: only when no lesson, sheet or overlay is open.
   - Never before a lesson starts.
5. **Motion.** Reduced motion: no flight or burst; everything appears at once. Tapping or pressing Enter on the flame does the same as the swipe.
   - Swipe is a pointer drag of 56 px or more upward; a visible button does the same for taps and keyboards.
6. **Goal XP (owner 2026-12-15: XP in place of Duolingo's gems).** 7/14/30/50 → 35/140/210/350 XP (`GOAL_XP`). `award()` credits it as its own `streak_goal` XP event (ref `streak-goal:<start>:<n>`, insert-once) on the first activity of the day the streak equals the goal. The choices show the amounts that come from the server.
7. **Look (owner 2026-12-15).**
   - Duolingo's ignition and goal screens, one to one; only the bottom button keeps the brand cinnabar.
   - Copy is very short and never repeats what the screen shows.
   - The goal screen uses Duolingo's headline: before a choice, «Давайте поставим цель для ударного режима, чтобы всё было серьёзно!»; after it, a red multiplier. Duolingo's «шансы пройти курс вырастут в N раз» is a statistic we cannot back, so the multiplier says what is true by construction: the streak, 1 day today, grows N times at the goal («Ваш ударный режим вырастет в N раз!»).
   - The panda's line is typed letter by letter while it talks, and the panda moves into place with a short arrival and a poof.
8. **Storage.** One nullable `Text` column on the existing profile row, holding JSON with at most two small entries. It is not a log, needs no retention, and is removed with the account.

## Risks / Trade-offs

- [The client never acknowledges (old Android)] → the moment expires with the local day; nothing repeats.
- [Two tabs or devices at once] → the first `shown` acknowledgement wins and later ones are ignored.
- [The goal question adds a step] → it is asked only on a first day without a goal, or on a restart or comeback.

## Migration Plan

`0170` adds one nullable column (instant in PostgreSQL). Rollback: hide it in the clients (they ignore `moment`), or revert; the downgrade drops the column.
