# Proposal

## Why

D34 and D38 say Smart reminds learners on Android too, and that Smart is the only study reminder. A read-only production check on 2026-12-14 found that **no Android Smart job has ever been issued**: 0 Android jobs in three days, 0 Android attempts in seven days, 0 Android analysis facts in November–December. 43 Android-only accounts active in the last 30 days are held for Smart. Once held, the APK (1.7.29+) switches to server-only study mode for good and never posts its own reminder again. Those learners have had no study reminder since they were held (first holds 2026-11-22).

Cause: Android posting authority needs a fresh capability report from the phone. That report expired with the device's 15-minute access token. The phone's worker runs about once an hour: it reports, then calls due/claim in the same run. The automatic review is capped by the report's expiry, and so is the planned job. So the review, the plan and the claim could never be valid at the same time. The server also never sent the `smart_study_reminder` FCM hint that the APK already handles.

## What Changes

- A capability report needs a valid bearer, but its facts now live 36 hours, never past the device session. The API reports `fresh=false` once a report is 20 hours old, so an active phone re-reports before the facts expire. Claims still check the session, consent, OS permission, capability, review, job, quiet hours and day.
- The Smart runtime sends one data-only FCM hint (`kind=smart_study_reminder`, `version=1`, `job_id`, `local_day`) to the selected phone when its Android job is due and unclaimed. The hint grants nothing; the claim decides. A repeat after a restart finds the job claimed. Kill switch: `SMART_REMINDER_ANDROID_WAKE_ENABLED` (default on).
- Ownership stays where delivery already works: admission keeps a working Telegram path as the owner and uses the native path for Android-only accounts (or an explicit Android lock). The planner offers a phone as a destination only when the native path owns the account. Without these two rules, long-lived phone reports would silently move 31 Telegram-served accounts to Android, or leave their day unplanned.
- No APK change is needed: 1.7.29+ already handles the hint, re-reports on `fresh=false` and claims through the same bridge.

## Capabilities

### New Capabilities

- `smart-reminder-android-delivery`: Android Smart reminders reach held Android learners on time.

### Modified Capabilities

None.

## Impact

- Backend: `smart_reminder_capabilities.py`, `smart_reminder_runtime.py`, `smart_reminder_rollout.py`, `smart_reminder_planner.py`, `smart_reminder_destination.py`, `config.py`, `.env.example`.
- No schema, client, catalog or Admin change. One reminder per local day and seven per week (D03/D31), one owner per account-day and every claim guard are unchanged.
- Rollback: `SMART_REMINDER_ANDROID_WAKE_ENABLED=false` stops the hints; a revert restores the 15-minute capability window. Existing grants and receipts are unaffected.
