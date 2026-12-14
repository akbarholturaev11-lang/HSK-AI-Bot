# Proposal

## Why

Owner decision D39 (2026-12-14), phase 2 of D37: a learner who is slipping should get a second Smart contact on the same day if the first one did not bring them back. The owner chose a conservative form: behind a flag, shadow first. The approved numbers are:

- only when the day's reminder used the `slipping` copy;
- 3 hours after the first delivered contact, if the learner has not studied since;
- never at or after 22:00 local;
- at most 2 contacts a day;
- stop after 3 ignored days in a row.

Sending a real second message changes the one-job-per-day ledger (`uq_smart_job_account_day_category`) and D03/D31. Before that, the volume and the context of these follow-ups must be measured.

## What Changes

- A shadow observer (`app/services/smart_reminder_followup.py`), run every 2 minutes with the analysis observer.
  - It considers slipping jobs whose first delivered contact (provider accepted or Android posted) is at least 3 hours old.
  - For each job it writes one immutable analysis fact at the due time: `followup_shadow_candidate`, or `followup_shadow_suppressed` with the reason (`studied_since_contact`, `ignored_three_days`, `contact_off`, `paused`, `too_late_local`, `quiet_hours`).
- Migration `0169` extends only the raw/monthly analysis stage constraints. The populated downgrade refuses.
- Kill switch `SMART_REMINDER_FOLLOWUP_SHADOW_ENABLED` (default on). It runs only when Smart analysis is on.
- **Nothing is sent**: no job, attempt, grant or provider call.

## Capabilities

### New Capabilities

- `smart-reminder-followup-shadow`: measured D39 follow-up decisions before delivery.

### Modified Capabilities

None.

## Impact

- Backend: the new observer, migration `0169`, model stage list, lifespan, config.
- Data: one fact per slipping job, kept 90 days, plus anonymous monthly totals.
- Next: the delivery change (second job per day, flag, D03/D31 update) after about two weeks of shadow data and the ALR-12b readout.
