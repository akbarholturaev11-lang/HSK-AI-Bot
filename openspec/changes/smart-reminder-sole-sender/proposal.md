# Proposal

## Why

The owner's decision D38 (2026-12-14, Master Plan; recorded with `smart-reminder-adaptive-core`): Smart is the only study reminder and covers every learner from the first day. Three older senders still send study nudges outside Smart, and Smart waits behind them:

- `CourseReminderService.send_due_reminders` — the old daily "continue the course" Telegram reminder at the learner's saved time;
- `MotivationReminderService` — evening daily-goal and streak reminders, the unfinished-lesson reminder and the D1 recovery experiment. D1 recovery even ignores Smart ownership, and its assignment holds Smart back for 48 hours (`d1_holdout_active`);
- `AndroidRealtimePushService.send_due_study` — a fixed 20:00 server wake for the Android local reminder (behind a default-off flag).

Because these exist, Smart's admission holds a new account and then waits 24 hours ("drain") before it can remind, so a new learner is not covered on day one.

## What Changes

- Remove the three study senders and their dead helpers. The rating message ("you were overtaken"), the weekly progress report and every transactional message (trial, subscription, payments, discounts) stay — Smart does not send them.
- Admission drain becomes zero: an account is held and reviewed on the next admission pass, so Smart covers it from its first day. The Android inventory fence for old APKs that post locally stays.
- Admin edits only templates that still send (rating, Smart study). Old study templates stay known so stored inbox rows keep rendering.
- Smart's coordination still reads earlier D1 assignments; with no new assignments their 48-hour holdout simply runs out.

## Capabilities

### New Capabilities

- `smart-reminder-sole-sender`: Smart as the only study reminder, with day-one admission.

### Modified Capabilities

None.

## Impact

- Backend: `app/main.py` scheduler, `course_reminder_service.py`, `motivation_reminder_service.py`, `android_realtime_push_service.py`, `smart_reminder_rollout.py`, `notification_template_service.py`, `app/config.py` (`ANDROID_PUSH_STUDY_ENABLED` removed).
- Admin PWA: the notices list shows two templates.
- Learners: no duplicate study nudges; Smart reaches new learners on day one. Older Android APKs keep their own local reminder.
- Rollback: revert; the removed senders come back with their own vetoes.
