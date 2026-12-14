# Design

## Decisions

1. **Sibling aggregate.** `smart_reminder_analysis_monthly` keeps its key. A new primary key would make the old instance's `ON CONFLICT (month, stage, channel)` fail during the about 75-second deploy overlap, losing those captures until reconciliation.
2. **Split only the stages the readout uses.** Delivered = provider accepted (Telegram, PWA) + posted on Android; study = `contact_study_24h` and `study_day_after_attempt`. `reserved` and `in_flight` are skipped: content may not be chosen yet, so their situation could be wrong.
3. **Situation at capture time.** It is read from the job row locked by the capture. A stored review key that an Android build rendered as default text still counts as `review`; this is rare, and the job's key is the only reviewed source.
4. **Backfill.** It groups the raw facts the migration finds (≤ 90 days) by UTC month in Python. Production holds about 26k raw rows. Months older than the raw retention keep only their totals.
5. **Readout.** It is read from the anonymous aggregate only, never from jobs or raw events. Rows come in the order daily, streak, review, habit, slipping, comeback, long break, other. A missing stage shows `—`.

## Risks / Trade-offs

- [Contact and delivery facts are bucketed by their own times] → near a month boundary a contact can land in the next month; the share is approximate, as the label says.
- [Small numbers] → shown as counts with the share; no significance claim.
