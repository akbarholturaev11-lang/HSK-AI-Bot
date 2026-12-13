# Design

## Context

`smart_study_content()` chooses one variant per job from `situation(facts)` (D33, D36) and stores it in `smart_reminder_jobs.content_key`. `load_facts()` reads the profile streak, last activity day and due words. Smart counts as verified study the positive XP of `LEARNING_ACTIVITY_TYPES` (`course_xp_events`, `activity_date` is the learner's local day). Analysis keeps raw facts 90 days with `job_id` (`verified_study_after_attempt`) and monthly totals without a situation.

## Decisions

1. **Rhythm from study days.** Distinct `activity_date` of positive learning XP in `[today−27, today]`, at most 28 rows. Week 0 = `[today−6, today]`, week 1 = `[today−13, today−7]`, weeks 2–3 = the rest.
   - *slipping*: week 1 has ≥ 3 study days and week 0 has fewer;
   - *regular*: week 0 or week 1 has ≥ 4 study days (and not slipping);
   - *intermittent*: at least 2 study days in the 28, no week with ≥ 4;
   - *new*: fewer than 2 study days;
   - *lapsed*: the gap since the last study day (profile) is ≥ 8 days.
2. **Situation precedence.** `long_break` (gap ≥ 8) → `streak` (gap 1, streak ≥ 2) → `slipping` → for gap 2–7: `habit` if intermittent else `comeback` → `review` (D36) → `habit` if intermittent → `daily`. A streak at risk keeps its own copy; due words keep D36's Practice destination where they apply; slipping is detected before the learner is counted as a comeback.
3. **Copy.** `smart.msg.slipping.v1–v6` and `smart.msg.habit.v1–v8`, `{lesson}` only, no day counts (D33 rule), unique per language; agent draft, owner language review.
4. **Cadence unchanged.** A slipping learner by definition studied ≥ 3 days last week, so the personal gap that starts observed reminders is already one or two days; daily reminders then continue (D32). D37's "try hardest" beyond one per day is phase 2.
5. **Outcome readout.** In the Smart drawer: jobs of the last 30 local days with a started attempt, grouped by the situation of their `content_key` (`custom` when Admin text was used), with the count that has a `verified_study_after_attempt` fact and its share. One grouped statement over at most ~55 keys; shown only while analysis observation is on, otherwise marked off.

## Risks / Trade-offs

- [Thresholds are a first calibration] → they are named constants; the readout shows whether `slipping`/`habit` copy beats `comeback`/`daily` before phase 2 numbers are chosen.
- [Verified study is partial coverage] → same documented limits as the existing analysis; the readout says "after the reminder", not "because of it".
- [Older APKs] → render the server copy with the normal panda icon; no functional difference.

## Migration Plan

No schema change. Rollback is a code revert.

## Open Questions

- Phase 2 numbers (second contact time, back-off, stop on OFF/block) for the owner, after the readout has data.
