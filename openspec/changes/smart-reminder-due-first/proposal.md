# Proposal

## Why

D38 asks that Smart send the right message at the right time. A read-only production check on 2026-12-14 measured the gap between each job's scheduled personal time and its send over three days:

- Telegram: 1,235 sends, median 40.6 minutes late, p90 68.6 minutes, max 179 minutes.
- iPhone PWA: 17 sends, median 19.1 minutes, p90 70.2 minutes.

Cause: the runtime serves reviewed accounts round-robin, 16 per one-minute tick. With about 1,100 reviewed accounts, a full cycle takes about 68 minutes. A planned Telegram or PWA job that became due waited for its account's turn. Android jobs are claimed by the phone and woken by the FCM hint, so they do not wait.

## What Changes

- Each runtime tick first serves accounts whose planned Telegram/PWA job is due now: up to 64, oldest scheduled first, using the existing `ix_smart_job_due` index. The round-robin page that plans each account's next job follows.
- Account work stops starting once 60% of the tick timeout is spent. If the budget runs out on due work, the page cursor does not move, so no account loses its turn. Three consecutive tick timeouts pause the rollout, so a backlog must never time a tick out.
- Unchanged: one reminder per local day, consent, review, claim/lease, provider no-retry and every policy guard. This change only decides when an already planned job is visited.

## Capabilities

### New Capabilities

- `smart-reminder-due-first`: due reminders are sent at their personal time.

### Modified Capabilities

None.

## Impact

- Backend: `app/services/smart_reminder_runtime.py`.
- No schema, client, flag or copy change. Rollback: revert.
