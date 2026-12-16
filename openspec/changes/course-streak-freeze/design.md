# Design

## Context

T5 (ALR-05 + ALR-10). The streak lives on `course_miniapp_profiles` and moves only in `CourseGamificationService.award`. Moments are planned there and drawn by the shared web module and the Android scenes (T1–T4).

## Decisions

Where the plan left a choice open, the option below was chosen as the closest fit to the owner's rules (server-decided numbers, no unproven rewards, one path for every host).

- **Freezes apply at award time.** The reserve is used when the learner next studies, not by a nightly job. Until then the snapshot already shows the streak alive and the pending days in ice when the reserve covers the gap, and `count` is the reserve minus those pending days, so the screen never promises a freeze that will not be used.
- **Run identity.** The first freeze or repair keeps the original start date in the existing freeze JSON. Covered days do not count as studied days, so using calendar date minus streak length would re-issue the same run's record and shift the goal XP key. A real break clears the anchor and keeps it only with the repair offer.
- **All or nothing.** A gap is covered only when the reserve covers every missed day. A longer gap breaks the streak and the reserve stays for the next run.
- **Earning.** +1 freeze on the day a run reaches exactly 7. The streak only grows inside a run, so this happens once per run without a marker. The reserve is capped at 2.
- **Repair window.** Pro may repair from the second to the third day after the last study day, which is the 48 hours after the missed day ends. Two cases are covered: no lesson since the break (the stored streak is restored) and a lesson already taken (the broken run and the new run join). One repair per local calendar month.
- **Pro means paid.** `CourseMiniAppAccessService.is_paid_user`, not a trial.
- **The repair rides on the preferences call** (`streak_repair: true`) on all three hosts, so no new route or monitoring entry is needed. Refusals are 409 `streak_repair_unavailable`.
- **One chest per hundred XP.** The chest index is remembered, which also stops reopening the same chest. While the reserve is below 2 the chest gives a freeze and no XP.
- **Moment order.** `goal_reached` and `record` override `freeze_used` on the same day; the week row still shows the ice.
- **Where the ice shows.** In the moment's week row (web and Android). The home streak calendar keeps its own look.
- **The preference replies do not carry the reserve.** The snapshot's `streak_freezes` object is the one source on every host, so the same name never has two shapes.
- **No new analytics events.** `moment_shown` and `moment_completed` carry `kind="freeze_used"`.
- **Repair copy.** Not in the plan; written in UZ/RU/TJ in the course's own words («seriya», «ударный режим», «силсила»).

## Risks

- Browser and Android runs could not be done in the executor's environment; they are listed in `tasks.md` for the local run.
- The migration was run on a scratch PostgreSQL only (upgrade, downgrade, upgrade).
