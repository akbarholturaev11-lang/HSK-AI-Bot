# Proposal

## Why

D32 and D38 say that in ordinary (observed) mode Smart reminds a learner on every local day without study, and that Smart covers every account. A read-only production check on 2026-12-14 found 709 study jobs in three days, for 151 accounts, cancelled with `cadence_source_coverage_limited` and no channel. 131 of those learners had not studied for a week or more. They are exactly the learners D37 wants to win back.

Cause: the strict lesson/practice verifier (`verified_studies`) corroborates only current-level lessons and test/training sessions. A `voice`, `mistake_review` or `challenge` XP row, or a lesson of another level (after an HSK level or version change), adds `unsupported_study_type` / `uncorroborated_study` to the policy coverage limits. The cadence then refused the reminder whenever any limit was present, on every day until that row left the 30–90-day history window. The same limits also stopped habit-time learning, so those learners stayed at the 21:00 default.

The observed mode does not need the strict verifier to decide about today. Its own reader (`read_observed_learning`) already sees every positive learning source, voice included, and suppresses a reminder when the learner studied today.

## What Changes

- Cadence: in observed mode with the observed reader's positive evidence (`observed_sources`), policy coverage limits no longer refuse the reminder. Strict (non-observed) calibrations keep the refusal.
- Habit time: `uncorroborated_study` and `unsupported_study_type` no longer stop adaptation; the habit is voted from the corroborated lesson/practice days, as before. Truncated (`*_over_limit`) or unknown (`habit_calendar_window_unknown`) windows still fall back to the saved/default time.
- Limits stay explicit in the decision and in diagnostics; nothing infers inactivity from absence.

## Capabilities

### New Capabilities

- `smart-reminder-partial-evidence`: partial study evidence does not silence or freeze Smart reminders.

### Modified Capabilities

None.

## Impact

- Backend only: `app/services/smart_reminder_cadence.py`, `app/services/smart_reminder_policy.py`.
- No schema, client, catalog, flag or provider change. One reminder per local day (D03), seven per week (D31), same-day study suppression, OFF/pause/quiet/goal guards are unchanged.
- Rollback: revert; the affected learners go back to being refused.
