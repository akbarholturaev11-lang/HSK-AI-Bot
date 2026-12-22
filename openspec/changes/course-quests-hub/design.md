# Design

Mock: `docs/learning-retention/course-quests/prototype/quests.html` (every state, UZ/RU/TJ, 320 and 390 px, light and dark). It waits for the owner's approval.

## Decisions by the owner (2026-12-22)

1. **One daily list.** `DailyPlanService` decides how many tasks there are and which. Quests never builds, picks or counts tasks.
2. **Two chests.** `first` = 5 XP. `all` = a freeze, or 10 XP when the reserve is full.
3. **A task that is locked or asks for an ad does not hold `all` back.** With one task in the plan both rewards come in one opening.
4. **One main button.** While a chest is ready it is «Sandiqni ochish»; after opening it leads to the next task. It also shows when the plan is finished.
5. **The month counts opened chests**, at most two a day; the badge comes at 20.
6. **The week is a shared XP goal with the Panda**, whose pace is told to the learner.
7. **A chest is given once** through a `course_xp_events` row, and `grant_bonus` never touches the streak.

## Proposals that wait for approval

| Topic | Proposal |
|---|---|
| Panda's pace | 20 XP a day |
| Week goal | 7 × 20 + 5 × the learner's daily goal (daily goal 50 → 390 XP) |
| Weekly chest | 20 XP; not counted for the month, so the month keeps at most two points a day |
| Two chests at once | one opening gives both |
| Tile number | «1» only while the weekly chest waits |
| Free column on Course | with the tile shown, the path stands 80 px to the right, so the tile and the 2026 badge cover nothing |
| Weekly picture | the learner is a silhouette until people have avatars |

### A finished chest that was not opened before midnight

`CourseTodayService` keeps the last frozen plan in the profile (`daily_plan_key`, `daily_plan_json`) until the first map request of the next day, and done-ness is read from `course_xp_events` by the local day. So just before the new plan is written, the server checks the old one once more. If a chest was earned and not opened, it leaves one mark in the profile JSON. The next day the card first shows «Kechagi sandiq» until it is opened. The row carries the day it was earned, so it counts for that day and month and cannot be given twice. No table, no cron.

Alternative: give the reward silently at midnight. Rejected, because the learner never sees it and it needs a scheduled job.

## State from the server

`quests` in the course map: `chest` (`first`, `all`, `both` or none, its step, its day), `week` (goal, learner's XP, Panda's XP and pace, chest state, end time), `month` (opened chests, threshold, badge, end time). Clients only draw it. A client that does not know the field ignores it.

## Edge cases

- **Replay or two requests at once:** the unique event row answers; the second request gets the same result and no second reward.
- **Plan rebuilt during the day:** a chest that was opened stays opened; the state is computed from the current plan and the events of the day.
- **Time zone change:** the day is the learner's local day of the plan key.
- **Reserve full:** decided at the moment of opening, inside the same transaction.

## Risks

- **XP inflation:** at most 15 XP a day from chests, plus 20 XP a week.
- **The Panda can feel fake:** its pace is written on the page.
- **Course is a shared screen:** the flag-off look is proved by a test on both web hosts and on Android.
