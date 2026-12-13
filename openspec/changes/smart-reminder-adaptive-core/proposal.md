# Proposal

## Why

The owner's direction D38 (2026-12-14): Smart must be the one study reminder, cover every learner from the first day at the existing 21:00 default, and adapt to the learner quickly and continuously — not after a long wait, and not freezing once adapted. Two parts of today's rules work against that:

- **Slow, sticky habit time.** The approved preset (D17/D18) needs three study days inside one 60-minute window that hold two thirds of all study days of the last 30 calendar days. A learner with a few irregular days keeps 21:00 for weeks, and one who moves their study time keeps the old time until the new one outvotes a month of history.
- **Silent in-between days (NXT-016).** Ordinary reminders wait for the learner's median study gap after their last study, so someone who studies every two or three days gets nothing on the days between — against D32 ("every eligible day without study").

The legacy study senders and the 24-hour admission drain are removed in a separate change (Smart sole sender), because they change who receives messages, not how Smart adapts.

## What Changes

- Approved habit preset `smart-habit-adaptive-v2`: two study days in one 60-minute window (D16 interval kept), votes from the latest seven study days, a cluster needs at least half of them, the newest cluster wins a tie. Re-evaluated on every decision, as before.
- Ordinary (observed) cadence: no personal-gap wait; every local day without study is eligible; still one a day (D03) and seven a week (D31). The gap stays in the decision for diagnostics.
- Calibration fields are optional, so callers with explicit older calibrations keep their behaviour.

## Capabilities

### New Capabilities

- `smart-reminder-adaptive-core`: fast, continuous habit time and gap-free ordinary cadence.

### Modified Capabilities

None.

## Impact

- Backend: `smart_reminder_policy.py`, `smart_reminder_cadence.py`; every consumer of the approved preset (planner, shadow queue, Telegram, Android, PWA, widget, offline comparison) follows it.
- Clients: no change; reminders arrive at the learned time on more days.
- Rollback: revert; no stored state depends on the preset version (it is only reported in decisions and the offline comparison).
