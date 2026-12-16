# Design

## Context

T4 (ALR-18) reuses the T1 ignition layout and the T2 Android scenes. The server already credits the streak goal XP in `CourseGamificationService`; the moment is planned in the same award, so the XP on screen is the XP that was written.

## Decisions

- **The goal_reached key uses the streak start date.** `goal-reached:<start>:<n>` names one streak run and one goal, so the same goal reached in a later run is a new moment.
- **Record once per streak run.** The record is planned on the first day the streak is 7 or more and above the previous longest. The run is kept in the moment state, so days 9, 10 and so on of the same run plan nothing.
- **The goal day is not also a record.** When the goal is reached the same day, only `goal_reached` is planned. The record can then appear the next day, when the streak beats the new longest.
- **A record that expires unshown is not offered again.** It belongs to its day.
- **No «n times» headline on the next-goal screen.** The ignition's «{n} marta» headline is only true on day one; after a goal is reached the next-goal screen keeps the plain pick headline.
- **«Keyinroq» is always on the next-goal screen.** The learner opened it from the CTA, so it can wait. The ignition still hides it until a failed save.
- **Milestones replace the daily line on their day** and show on the course home when earned on another client, matching the ignition.
- **The largest goal.** At 50 days there are no larger choices, so the CTA reads «Qaytaman!» and closes the moment.

## Risks

- Browser and Android runs could not be done in the executor's environment; they are listed in `tasks.md` for the local run.
