# Proposal

## Why

The owner's direction D37 (2026-12-13): the system must notice a learner who is slowly drifting away and try hardest to bring them back before they fully lapse; once lapsed, contact drops back to the ordinary one per day or what the algorithm decides; learners are grouped by rhythm, and those who study every other day or now and then get motivational messages that help them build a habit — without annoying anyone. Today the reminder copy (D33/D36) reacts only to the gap since the last study day and the live streak. A learner who studied five days last week and two this week gets the same "daily" or "comeback" text as anyone else, and an irregular learner never hears anything about building a habit. The outcome of each kind of message is not visible either: Admin shows monthly totals only. This is ALR-12 in the [adaptive learning and retention catalog](../../../docs/learning-retention/ADAPTIVE_LEARNING_RETENTION_CONTEXT.md).

## What Changes

Phase 1 (this change; no ledger, cadence or schema change):

- A rhythm read from verified study days of the last 28 local days (the same positive XP sources Smart already trusts): regular, intermittent, slipping, lapsed, new.
- Two situations: `slipping` (a learner with a habit last week who studies less this week) and `habit` (an intermittent learner), each with UZ/RU/TJ variants that open the next lesson.
- Measurement stays possible without new capture: every job keeps its `content_key` and Smart analysis keeps raw `verified_study_after_attempt` facts for 90 days (D21). The Admin readout by situation is a follow-up change (ALR-12b): the readout reads only anonymous monthly aggregates by design, so it needs a situation dimension there (migration), which can be backfilled from the 90-day raw facts.
- Cadence stays as it is: up to one reminder per local day (D03) and seven per week (D31); lapsed learners keep the daily reminder (D32), which D37 allows ("1 ta bo'ladi").

Phase 2 (later change, needs its own approval of numbers): a second same-day contact for slipping learners only, behind a flag, shadow-measured first, with back-off on OFF, bot block and ignored contacts. It changes the one-job-per-day ledger.

## Capabilities

### New Capabilities

- `smart-reminder-adaptive-winback`: rhythm-aware reminder situations.

### Modified Capabilities

None.

## Impact

- Backend: `smart_reminder_messages.py` (rhythm and situations), notification catalogs.
- Learner clients: no code change; Telegram, iPhone PWA and Android already render any server situation (older APKs show the copy with the normal panda).
- Rollback: revert; stored `slipping`/`habit` keys then fall back to the default text.
