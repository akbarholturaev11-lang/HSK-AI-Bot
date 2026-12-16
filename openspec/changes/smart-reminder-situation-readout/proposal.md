# Proposal

## Why

D37 phase 1 added `slipping` and `habit` copy. Phase 2 (a second same-day contact for slipping learners, approved by the owner on 2026-12-14 in a conservative form) needs to know which copy is actually followed by study. Admin reads only the anonymous monthly aggregate by design (D21, D33). That aggregate is month × stage × channel and has no copy dimension, so no per-situation result was visible. Catalog ALR-12b.

## What Changes

- **New table `smart_reminder_analysis_situation_monthly`** (migration `0168`). Key: month × situation × stage × channel.
  - Only delivered attempts (`provider_accepted`, `client_posted_unverified`) and job study outcomes (`study_day_after_attempt`, `contact_study_24h`) are split.
  - The situation is the job's stored `content_key` prefix; Admin custom or default text counts as `none`.
  - It is a sibling table, not a new key on the existing aggregate: changing that primary key would break the upsert of the instance still serving during a rolling deploy.
- **Writer.** The existing capture transaction increments the situation bucket for newly inserted facts only, so replays add nothing.
- **Retention.** The existing 12-month retention removes old buckets.
- **Backfill.** The migration backfills from the raw facts kept for 90 days.
- **Admin › Smart study reminder › "By message type"** for the current month: delivered, studied within 24 h, and the share. It is labeled as an observation, not a cause. UZ/RU/TJ.

## Capabilities

### New Capabilities

- `smart-reminder-situation-readout`: per-situation Smart outcome in Admin.

### Modified Capabilities

None.

## Impact

- Backend: model, migration `0168`, `smart_reminder_analysis.py`, `smart_reminder_messages.situation_of`, `admin_api/pwa_notifications.py`.
- Admin PWA: `app.js`, `styles.css`, catalog (UZ/RU/TJ).
- Storage: at most 12 months × 8 situations × 4 stages × 3 channels rows.
- Rollback: revert the code; the table is ignored. The downgrade refuses a populated table, so readout history is not silently erased.
