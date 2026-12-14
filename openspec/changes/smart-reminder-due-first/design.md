# Design

## Decisions

1. **Due-first query.** `state='pending'`, `scheduled_at <= now`, `expires_at > now`, study category, Telegram or PWA, ordered by `scheduled_at, id`, limit 64. It is covered by `ix_smart_job_due (state, scheduled_at, expires_at, id)`. Account IDs are deduplicated, and accounts of closed rollout cohorts are skipped, as on the page. `_account` keeps every existing guard: rollout gate, review, claim lease, provider outcome and no retry after an unknown outcome.
2. **Time budget, not a count.** A tick may start account work until `0.6 × timeout` (18 s of 30 s) has passed; work already started finishes. Due accounts go first. The page is fetched only if the budget is left; if the budget ends inside the page, the cursor is set back to the last served account, so no account loses its turn.
3. **Android stays on the FCM hint.** Android jobs are excluded here; the phone claims them after the per-tick wake.

## Risks / Trade-offs

- [A large 21:00 cluster] → about 60 sends fit in one tick's budget; a backlog of a few hundred clears in minutes instead of an hour, without tick timeouts.
- [Planning slows while due work fills the budget] → planning runs hours ahead of each personal time, so a few skipped page turns at peak do not delay a reminder.

## Migration Plan

None. Code-only; revert to roll back.
