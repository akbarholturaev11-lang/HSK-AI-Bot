# Design

## Decisions

1. **One decision per job, at the due time.** The fact time is the first contact plus 3 h. "Studied since contact" uses the observed reader (every learning source, voice included) over [contact, due]. A late tick therefore cannot change the outcome. An existing follow-up fact for the job stops any second decision (checked under the owner lock); the event key also makes replays idempotent.
2. **Order of reasons**: studied → ignored three days → OFF → paused → too late (≥ 22:00 local or past the local day) → quiet hours → candidate.
3. **Ignored days.** Consecutive earlier local days with a delivered contact and no `contact_study_24h` fact, up to three. A day without a delivered contact ends the run.
4. **Reuse.** The facts go into the existing analysis tables through the existing insert-once writer, so they get 90-day raw retention, 12-month totals and the account purge with no new store.

## Risks / Trade-offs

- [A study source the observed reader does not see] → the decision is candidate; this is the same trade-off D25 accepted for ordinary mode.
- [Extra load] → at most 64 jobs per 2-minute tick, each in a short owner-locked transaction with the analysis timeouts (1.5 s statement, 0.75 s lock).

## Migration Plan

`0169` extends CHECK constraints only. Rollback: turn the flag off, or revert the code (the facts stay valid; the downgrade refuses while they exist).
