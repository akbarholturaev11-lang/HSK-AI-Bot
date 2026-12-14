# Design

## Context

`PolicyContext.coverage_limits` comes from `verified_studies` (`unsupported_study_type`, `uncorroborated_study`), a truncated XP/event window (`observation_window_over_limit`) or an unknown habit calendar (`habit_calendar_window_unknown`). Before this change the cadence returned `cadence_source_coverage_limited` for any of them, before it looked at the observed mode. `_personal_time` and `habit_history_needs_extension` returned the fallback for any of them.

## Decisions

1. **Observed mode ignores policy coverage limits for eligibility.** The gate becomes `coverage_limits and not observed`, where `observed` is the existing `calibration.observed_mode and context.observed_sources is True`. `observed_sources` is only set when `read_observed_learning` returned bounded, not over-limit evidence for the same account and window (`_with_learning`), so an over-limit observed reader still leads to `learning_coverage_unknown`. Same-day study from any source still yields `personal_cadence_cooldown`, and observed activity outside the window still yields `cadence_source_coverage_limited`.
2. **Partial evidence does not stop habit learning.** `PARTIAL_EVIDENCE_LIMITS = {uncorroborated_study, unsupported_study_type}`; any other limit still blocks. The vote already uses only corroborated lesson/test/training days, so an unverified voice or other-level row never casts a vote; it only no longer vetoes the corroborated ones.
3. **No calibration version change.** Calibration parameters and their digest are unchanged, so existing job policy versions, widget and offline contracts stay valid. The offline snapshot keeps its own stricter coverage check.

## Risks / Trade-offs

- [A learner studied today only through a source the observed reader does not see] → would get the day's reminder. The observed reader covers canonical learning XP (all learning types), graded practice without XP and completed voice; this is the same trade-off D25 approved for ordinary mode.
- [Habit from fewer days] → a learner who mostly uses voice has fewer corroborated days and may keep the default time longer; never a wrong channel or extra message.

## Migration Plan

No schema change. Deploy is a code change; rollback is a revert.
