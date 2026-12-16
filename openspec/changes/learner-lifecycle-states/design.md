# Design

## Context

Verified use already has one definition in the Admin PWA: the D5 return evidence of `return_retention` (`app/admin_api/pwa_analytics_learning.py`) — an app open on any client, a server-written learning outcome, or a spoken Voice turn, owned by the account through `user_id` or the legacy Telegram id. `users.last_active_at` (any bot interaction) and the per-platform open counts are other, narrower series and stay as they are. Admin analytics sections are cached snapshots computed under a 5 s statement and 8 s section limit; audit B1 (2026-11-13) showed that per-account correlated subqueries break that limit on 1M events.

## Goals / Non-Goals

Goals: one lifecycle definition, computed from the existing evidence, cheap enough for the Course section; D14/D30 on the cross-app return series.

Non-goals: per-platform lifecycle (the evidence carries client tags only on some rows and only from their boundaries), learner-local calendar days, storing daily lifecycle history, changing reminders or any learner flow.

## Decisions

1. **Evidence = D5, no second definition.** The lifecycle reads exactly the `return_retention` evidence: course events in `RETURN_OPEN_EVENTS + RETURN_LEARNING_EVENTS`, Voice turn usage rows, Voice sessions with a turn that ended in the window; owned by `user_id`, or by the Telegram id when `user_id` is empty. Written as separate `UNION ALL` branches (no `OR` owner join), each a range scan on `created_at`/`ended_at`.
2. **Rolling 24-hour days from `now`, 30 days back.** Day `k` of a row is the `k` for which `now − (k+1)·24 h ≤ t < now − k·24 h` (`k = 0…29`), the same hour-based windows as D1/D7. Week 0 = days 0–6, week 1 = 7–13, week 2 = 14–20. A bounded `CASE` keeps it portable (SQLite tests, PostgreSQL).
3. **States partition every account registered by `now`.**
   - new: registered in the last 7 days;
   - current: older, used in week 0 and week 1; *declining* = current with fewer active days in week 0 than in week 1;
   - reactivated: older, used in week 0 but not week 1;
   - at risk: older, not used in week 0, used in days 7–29;
   - dormant: older, no verified use in the last 30 days (this includes accounts that never used the app after signing up).
   The five counts add up to all accounts; *declining* is a subset of current.
4. **Activity and weekly rates from the same per-account days.** DAU = used on day 0, WAU = week 0, MAU = days 0–29, stickiness = DAU/MAU. Current-user retention (weekly) = of accounts registered at least 14 days ago that used the app in weeks 1 and 2, the share that used it in week 0. Reactivation rate (weekly) = of accounts registered at least 14 days ago with no use in week 1, the share that used it in week 0.
5. **One statement.** Distinct `(account, day)` pairs → per-account flags and day counts → one aggregate over `users LEFT JOIN` those flags with `COUNT … FILTER`. No correlated subquery (checked with `EXPLAIN`, as for B1).
6. **D14/D30 on `return_retention` only.** `_cohort_returns` takes its days as a parameter; the cross-app series asks for 1, 7, 14 and 30 (windows 24–48 h, 168–192 h, 336–360 h, 720–744 h after registration, matured cohorts as today). The legacy course-open `retention` and the platform return series keep 1 and 7, so the V10 golden values and the platform contracts do not change.
7. **Overall only.** Registry entry `course.lifecycle`: Overall filter; every platform `not_instrumented` with the reason. The UI draws the panel and the D14/D30 rows only when the values exist.

## Risks / Trade-offs

- [Accounts, not people: one learner with two accounts counts twice] → stated in the panel note; canonical identity linking already merges most.
- [Snapshot at report time: the period selector does not change lifecycle] → the panel says "now"; D-series still follow the selected period.
- [A day bucket is UTC-hour based, not the learner's local day] → same convention as D1/D7; stated in the note.
- [Statement cost] → bounded to 30 days, measured on a synthetic 20k-account / 1M-event dataset before merge.

## Migration Plan

No schema change. Rollback is a code revert.

## Open Questions

- Should the owner want daily lifecycle history (trend lines), a bounded daily snapshot table is a separate decision.
