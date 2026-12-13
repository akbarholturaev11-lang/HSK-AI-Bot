# Proposal

## Why

The Admin PWA can tell how many accounts registered, whether a cohort came back on day 1 or day 7, and how many devices of each platform were used in the last day, week or month. It cannot tell where the learner base stands today: how many learners are new, keep studying week after week, came back after a break, are slipping away, or have gone quiet. Nor can it say how many of last week's learners stayed, how many lapsed learners returned, or whether a cohort is still there after two weeks or a month. Retention work (reminders, streak recovery, easy return) has no baseline without these numbers. This is ALR-02 (P0) in the [adaptive learning and retention catalog](../../../docs/learning-retention/ADAPTIVE_LEARNING_RETENTION_CONTEXT.md); the owner's 2026-12-13 brief asks for lifecycle states, DAU/WAU/MAU, DAU/MAU, D1/D7/D14/D30, current-user retention and the reactivation rate.

No existing plan covers it. The [analytics integrity plan](../../../docs/analytics/ANALYTICS_INTEGRITY_IMPLEMENTATION_PLAN.md) defines the verified return evidence (D5) and D1/D7 return retention, and it removed D30 from its own scope on 2026-11-09. The owner's newer brief asks for D14 and D30 again; this change adds them to the existing cross-app return series only. Smart Reminder measures study after a reminder, not the learner base. The checklist for this direction lives in OpenSpec (`docs/learning-retention` keeps the shared context).

## What Changes

- A read-only **learner lifecycle** projection in Admin › Course (Overall), computed in one SQL statement from the existing verified return evidence of the last 30 days: every registered account is in exactly one state — new, current (with a declining subset), reactivated, at risk or dormant — with DAU, WAU, MAU and DAU/MAU, weekly current-user retention and the weekly reactivation rate.
- The existing Overall cross-app return series (`return_retention`) gains D14 and D30 beside D1 and D7, with the same matured-cohort rule. The legacy course-open series and the platform return series keep D1 and D7.
- No new event, writer, table or migration; no learner-visible change.

## Capabilities

### New Capabilities

- `learner-lifecycle`: lifecycle states and weekly transition rates from verified use, and D14/D30 cross-app return.

### Modified Capabilities

None.

## Impact

- Backend: `app/admin_api/pwa_analytics_learning.py` (one new reader, `return_retention` windows), the analytics registry and the V10 regression pin.
- Admin PWA: one Course panel and two cohort rows (Overall), UZ/RU/TJ copy in canonical `localization/ui/*/miniapp.json`.
- Learner clients (Telegram Mini App, iPhone PWA, Android Direct/Play, Desktop): no change.
- Cost: one bounded statement over 30 days of evidence and two more cohort statements, inside the existing 5 s statement and 8 s section limits; checked on a synthetic production-sized dataset.
- Rollback: revert the code; nothing is stored.
