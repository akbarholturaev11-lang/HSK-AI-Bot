# Design

## Decisions

1. **What counts as a duplicate.** A message whose job is to bring the learner back to study: the daily course reminder, the evening goal/streak reminder, the unfinished-lesson reminder, D1 recovery, the Android study wake. Messages Smart does not provide stay: rating changes (D05 keeps them separate), the weekly progress report, trial/subscription/payment/discount notices.
2. **Day-one coverage.** The 24-hour drain protected against a legacy reminder already started for the day. With no server legacy study sender left, `LEGACY_DRAIN = 0`; the hold and the review happen on two consecutive admission passes. Rollout cohorts, consent, OFF, reachable channel and the old-APK fence are unchanged.
3. **Stored data.** No migration: `last_reminder_sent_at`, `last_study_push_day`, `motivation_*_date` columns and old inbox rows stay; the saved reminder time remains Smart's "saved time" fallback (manual → habit → saved → 21:00).
4. **D1 holdout.** `read_d1_scope` keeps reading assignments of the last 48 hours; nothing writes new ones, so the holdout disappears within two days of deploy.

## Risks / Trade-offs

- [An account outside Smart's admission (closed cohort, no reachable channel, explicit OFF) no longer gets the legacy nudge] → that is the intended single sender; OFF must stop all study reminders anyway.
- [Admin loses the four study template editors] → they no longer send; the Smart editor and library replace them.

## Migration Plan

No schema change. Rollback is a code revert.
