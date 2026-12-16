# Design

## Decisions

1. **Votes from the latest study days.** `HabitCalibration.recent_study_days=7`: the habit is computed from the last seven distinct local study days found in the loaded history (30 days, extended to 90 when fewer than two days are found). A new routine wins once it holds most of the latest seven days (four days); a tie between equally strong clusters goes to the one containing the newest day (`prefer_recent`), instead of falling back to 21:00.
2. **Two days.** `minimum_learning_days=2`, `minimum_cluster_share=1/2`. Two study days within 60 minutes give a provisional habit; five give a stable one (labels only). Scattered days keep the saved or 21:00 time (`sparse_matching_days`, `habit_low_concentration`).
3. **No gap wait in ordinary mode.** In observed mode without a complete negative feed, `evaluate_cadence` returns `shadow_candidate` on any day without study today; study today returns `personal_cadence_cooldown`. Weekly budget, same-day ownership, quiet/pause, goal and every base-policy guard run before this point and are unchanged.
4. **Reminder clock unchanged.** The reminder still uses the habit's medoid completion minute; a lead before the habit time is not added here.

## Risks / Trade-offs

- [More reminders for every-few-days learners] → bounded by one a day and seven a week, as D32 already allowed; NXT-016 records these silent days as the defect.
- [Two days can be a coincidence] → the habit is re-evaluated after every study day and the newest cluster wins, so a wrong guess is corrected by the next days; manual time still wins.

## Migration Plan

No schema change. Rollback is a code revert.
