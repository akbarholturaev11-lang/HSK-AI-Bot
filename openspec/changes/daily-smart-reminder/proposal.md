## Why

NXT-016 revises the first-reminder rule in Master Plan D32. At main 434c7af3, a regression fixture for a learner studying every 3.5 days expects a cooldown the day after studying. The existing motivational-messages spec explicitly requires this delay.

## What Changes

Ordinary reminders can reserve one eligible account/local day whenever the goal and plan remain unfinished. Previous activity can inform time and message selection. A partial study alone cannot suppress the reminder.

## Capabilities

### New Capabilities

- `smart-reminder-daily-eligibility` defines the revised D32 daily eligibility requirement for Telegram, Android Play/Direct and iPhone PWA.

## Impact

Shared server decision only. Revert the cadence change through the existing rollout and drain procedure if opt-outs, duplicates or latency rise. Keep frozen jobs and external-attempt history through rollback.
