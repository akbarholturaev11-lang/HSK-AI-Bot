# Home presence v1 — contract, state table and platform mapping

Status: **implemented on Android, dynamic icon behind flags, not yet device-verified.** The server
fields, the neutral projection, both widgets, the nine launcher aliases and the return tap are in code
and pass the automated suites and the layoutlib gallery listed in [Evidence](#evidence). What is not
proven yet: the launcher pass on real devices and an upgrade with placed widgets. Nothing here
is "100% ready" until [the open items](#open-items) have evidence.

Plan: [`openspec/changes/panda-home-presence/`](../../../openspec/changes/panda-home-presence/proposal.md).
Source research: [`README.md`](README.md), [`IMPLEMENTATION_PROMPT.md`](IMPLEMENTATION_PROMPT.md),
[`references/duolingo-6.109.5/`](references/duolingo-6.109.5/). The research archive is for
analysis only and never enters an app package; its pictures and the illustrated report stay with the owner.

## 1. Design boundary

The reference is used for **measurements and behavior**: card sizes, where count, line, calendar
and character sit, the type scale, the state families and when they change. Everything drawn or
written is HSK AI's own:

- the HSK AI Panda, generated from the web character pack (`scripts/sync_panda_pose_drawables.mjs`,
  ALR-28 one Panda), never redrawn by hand;
- the existing `widget_bg_*` palette and streak flames, new calendar marks, snow badge and icon
  grounds;
- copy written for HSK AI in UZ/RU/TJ, or reused HSK AI lines (`widget_duo_*`, `moments_line_freeze`).
  No reference string is translated into a line.

The Panda Bible wins where the reference is harsher: the Panda never cries, scolds or threatens. On
2026-12-22 the owner found the first looks unlike the reference in pose and unclear in emotion, so worry,
hurry and pleading are now drawn plainly. A sweat drop is effort and is drawn beside the head, never under an eye; no brow or lid may scowl (the art script
refuses it).

## 2. Requirement matrix

| Requirement (prompt / reference) | HSK AI before | Decision | Files | Test | Acceptance evidence |
|---|---|---|---|---|---|
| One learner state for widgets + icon | Square Glance widget only, state from `WidgetVisualResolver` | **Adapt**: projection over the same engine | `app/services/home_presence.py`, `widget/HomePresence.kt` | `tests/test_home_presence.py`, `HomePresenceGoldenTest` | Same golden frames in Python and Kotlin |
| No second calculator / scheduler | One periodic WorkManager job | **Keep** + one unique boundary job, and one inexact alarm for the last hour and midnight | `WidgetRefreshWorker.kt` (`scheduleBoundary`) | unit suite | One `home_presence_boundary` job at a time |
| 2×1 widget | none | **Create** RemoteViews | `layout/presence_widget_small.xml`, `xml/presence_widget_small_info.xml` | lint, assemble, `render_presence_gallery.py` | Gallery 0 text faults; launcher pass (open) |
| 4×2 widget with 5-day calendar | none | **Create** RemoteViews | `layout/presence_widget_medium.xml`, provider info | lint, assemble, `render_presence_gallery.py` | Gallery 0 text faults; launcher pass (open) |
| Calendar facts (studied / freeze / repair) | Week activity dates only | **Create** `recent_days` from XP events + freeze ledger | `course_streak_freeze.py`, `course_gamification_service.py`, `desktop_course_service.py` | `tests/test_course_streak_freeze.py` | Break never filled; week start crossing |
| Freeze, repair, break, comeback, record | Server freezes + Pro repair, server specials | **Keep** server rules; project only | `home_presence.py` | goldens `freeze_*`, `pro_repair_*`, `comeback_day`, `milestone_thirty`, `record_thousand_days` | Frames in goldens |
| Personal time and the evening's hours | Engine steps 0.33/0.66/0.85, and 16/20/22/23:00 as a floor for a streak (owner, 2026-12-24) | **Keep** the steps, **add** the hours | `WidgetVisualState.kt` (`URGENCY_STEPS`, `EVENING_STAGES`) | `test_engine_and_reference_share_the_urgency_steps`, `WidgetDayTest` | §9 table |
| No false risk / praise on unknown state | Epoch/binding/revision fences | **Keep**, countless states | `home_presence.py` | `test_access_outranks_everything_and_hides_the_count`, `test_quiet_unknown_days_never_invent_risk` + goldens | `signed_out_*`, `stale_*` |
| Dynamic icon, adaptive/round/themed, fallback | One knot icon, MAIN on `MainActivity` | **Create** nine aliases; the default one keeps the name `.MainActivity` | `AndroidManifest.xml`, `LauncherIcons.kt`, `mipmap-anydpi-v26/ic_launcher_presence_*` | `LauncherIconsTest`, `test_manifest_has_one_enabled_launcher_entry` | Device pass (open) |
| HSK AI stays recognizable | Brand: knot only | **Adapt**: knot default + monochrome; Panda icons gated | `branding/README.md`, `config.py` | `test_dynamic_icon_switch_needs_the_flag_and_the_allowlist` | Allowlist default off |
| Neutral model, no Android ids | — | **Create** keys-only frame | `home_presence.py`, goldens | `test_every_frame_uses_only_contract_values` | §4 schema |
| Smooth return, no duplicate lesson/XP/payment | Deep links via `WidgetIntents` | **Adapt**: `keepsOpenLesson` | `NavigationSession.kt`, `MainActivity.kt` | `NavigationSessionTest` | Device pass (open) |
| UZ/RU/TJ copy, no text in images | Localization pipeline | **Keep** | `localization/android/main/values*/home_presence.xml` | i18n build/guard, `check_strings_translated`, gallery text fit | 3 locales, 1878 texts and marks fit |
| Direct + Play | Flavor parity guard | **Keep** | shared `main` source set | `check_flavor_parity`, both unit suites | both APKs |
| iPhone contract | none | **Document** | this file §11 | — | Apple pages read 2026-12-21 |
| Upgrade keeps widgets, no research in packages | Release checklist | **Keep** | `ANDROID_RELEASE_CHECKLIST.md` | — | Bundle listing (open) |

## 3. Facts (input)

All fields come from the existing engine output and the server snapshot of the same fetch.

| Field | Type | Source |
|---|---|---|
| `access` | `active` \| `unlinked` \| `stale` \| `foundation` | `WidgetStateResolver` |
| `state` | `MORNING` `DAY` `WAITING` `EVENING` `LATE` `CRITICAL` `COMPLETED` | `WidgetVisualResolver` |
| `local_date`, `minute` | date, 0–1439 | the server's time carried on by the phone (`ServerClock`), in the snapshot zone |
| `key` | opaque install key | widget store (never an account id) |
| `streak`, `xp` | int | snapshot (active only) |
| `secured`, `at_risk`, `return_band`, `special`, `special_days` | engine | `WidgetVisualResolver` |
| `freezes`, `repair_until`, `repair_streak` | int, date?, int | snapshot (`course_streak_freeze`) |
| `recent_days` | up to 5 × `{date, kind}` | snapshot `recent_days` |
| `lesson_in_progress` | bool | lesson resume point index > 0 |
| `countdown` | bool | the server's `home_presence.countdown` (its switch, no rest or quiet time tonight), an answer of the last two hours and a time known exactly (`StreakCountdown`) |
| `quiet_minutes` | up to 2 × minute | both ends of the learner's quiet time (`home_presence.rest`): only moments of a redraw |
| `study_minute`, `phase` | int?, phase | shared smart widget context (personal phases only) |

## 4. Frame (output)

```json
{
  "version": 1,
  "state": "frozen",
  "small":  {"key": "small.frozen.0", "pose": "hug", "badge": "snow", "background": "sleep",
             "flame": "frozen", "count": 5, "line": {"key": "moments_line_freeze"}},
  "medium": {"key": "medium.frozen.0", "pose": "hug", "badge": "snow", "background": "sleep",
             "flame": "frozen", "count": 5,
             "headline": {"key": "presence_streak_days", "quantity": 5},
             "line": {"key": "moments_line_freeze"},
             "calendar": [{"date": "2026-12-17", "weekday": 4, "kind": "studied", "today": false}]},
  "icon": "frozen",
  "action": "open_lesson",
  "countdown": false,
  "recompute_minute": null
}
```

- `pose` ∈ `idle complete trophy gift fist surprise laugh worried wave point read write think cheer hug
  clock bored keep alarm protect hourglass plead iced mend sad sleep tea rain knock spyglass peek last_hour`.
- `badge` ∈ `snow` or null; `flame` ∈ `lit calm risk frozen none`; `count` is null when no number is shown.
- `icon` ∈ `default` `waiting` `evening` `at_risk` `frozen` `repair` `inactive_1` `inactive_2` `inactive_3`.
- `action` ∈ `sign_in start_foundation resume_lesson open_lesson open_course`.
- `countdown` is true only in `last_hour`: the client draws a clock that the system runs to local midnight in place
  of the line. The line's key follows the time ("2:02 / to save the streak") on a client without room for both.
- `recompute_minute` is the next local minute today at which the frame can change; null means "not
  before midnight".
- Stable pick: `fnv1a("{key}|{local_date}|{state}") % len(pool)`. Appending a look keeps other
  learners' picks; reordering moves them.
- One day never repeats a look: along the clock path `calm → waiting → evening → late → final`
  the pick starts at the hashed index and skips any look whose pose or line an earlier state of
  the same day showed (`pick()` in the reference). The earlier choices are the same pure function
  of key, date and state, so no client stores what it drew. The goldens carry a `day_path` table
  (64 installs × days) that every client must reproduce index for index.

Goldens: [`tests/fixtures/home_presence_v1.json`](../../../tests/fixtures/home_presence_v1.json) →
`python -m scripts.export_home_presence_goldens --write` →
`android/app/src/test/resources/home_presence_v1.json` (catalog, 61 cases with frames, 15
`rolls` over midnight and the `day_path` table).

## 5. State table

The rows group the states; the order the code asks them in is in `presence_state` and in the change's spec (access, secured,
last hour, repair, paused lesson, freeze, return band, urgency).

| # | State | Condition | Background | Count / flame | Icon | Tap | Clock |
|---|---|---|---|---|---|---|---|
| 1 | `signed_out` | no linked account | `ready` | — | `default` | `sign_in` | — |
| 2 | `offline` | no answer, one of another zone or binding, or older than 7 days | `ready` | — | `default` | `open_course` | — |
| 3 | `foundation` | foundation course not done | `early` | — | `default` | `start_foundation` | — |
| 4 | `first_lesson` | xp 0, streak 0, not secured | `ready` | — | `default` | `open_lesson` | — |
| 5 | `start` | streak 0, no return band | `early` | — (streak is 0) | `default` | `open_lesson` | — |
| 6 | `streak_broken` | streak 0, server special streak_broken | `away` | — (streak is 0) | `default` | `open_lesson` | — |
| 7 | `inactive_1` | streak 0, return band 1 | `sleep` | — (streak is 0) | `inactive_1` | `open_lesson` | — |
| 8 | `inactive_2` | streak 0, return band 2 | `away` | — (streak is 0) | `inactive_2` | `open_lesson` | — |
| 9 | `inactive_3` | streak 0, return band ≥3 | `desert` | — (streak is 0) | `inactive_3` | `open_lesson` | — |
| 10 | `repairable` | Pro repair offer open until today or later | `away` | — (streak is 0) | `repair` | `open_course` | — |
| 11 | `lesson_paused` | lesson resume point > 0, no return band, day not secured | `waiting` | streak if > 0 · risk/calm | `engine urgency icon if streak > 0` | `resume_lesson` | yes |
| 12 | `frozen` | streak > 0, yesterday covered by a freeze, before 20:00 | `sleep` | streak · frozen | `frozen` | `open_lesson` | yes |
| 13 | `calm` | engine MORNING/DAY/COMPLETED | `early` | streak if > 0 · risk/calm | `default` | `open_lesson` | yes |
| 14 | `waiting` | engine WAITING, or 16:00 with a streak | `waiting` | streak if > 0 · risk/calm | `waiting` | `open_lesson` | yes |
| 15 | `evening` | engine EVENING (≥0.33), or 20:00 with a streak | `evening` | streak if > 0 · risk/calm | `evening` | `open_lesson` | yes |
| 16 | `late` | engine LATE (≥0.66), or 22:00 with a streak | `late` | streak if > 0 · risk/calm | `at_risk` | `open_lesson` | yes |
| 17 | `final` | engine CRITICAL (≥0.85), or 23:00 with a streak | `critical` | streak if > 0 · risk/calm | `at_risk` | `open_lesson` | yes |
| 18 | `last_hour` | from 23:00: streak > 0, day not secured, no freeze in reserve, `countdown` open; before `repairable`, `lesson_paused` and `frozen` | `last_hour` | streak · risk | `at_risk` | `open_lesson`, or `resume_lesson` with a lesson left open | midnight |
| 19 | `secured` | today secured | `complete` | streak · lit | `default` | `open_course` | — |
| 20 | `new_streak` | today secured, special new_user | `complete` | streak · lit | `default` | `open_course` | — |
| 21 | `comeback` | today secured, special comeback | `complete` | streak · lit | `default` | `open_course` | — |
| 22 | `milestone` | today secured, special milestone | `complete` | streak · lit | `default` | `open_course` | — |

`calendar` is drawn only when a count is shown. Today counts as studied only once the engine says
the day is secured; a freeze or repair day is never drawn as studied.

## 6. Variant registry

Every card variant has a stable key `<size>.<state>.<index>`. "Reference group" names the state
family in the research report it was measured against; "→ personal" means the fixed-hour band was
replaced by the personal study-time step. No variant is enabled for everyone without a live check:
the widgets show only these keys, and the dynamic icon stays behind the allowlist.

| Variant key | Reference group | State | Size | Layers | Copy key | Condition | Valid until | Tap | Test frame |
|---|---|---|---|---|---|---|---|---|---|
| `small.signed_out.0` | `LOGGED_OUT` | `signed_out` | 2×1 | bg `ready` · panda `point` · line | `widget_unlinked` | no linked account | next snapshot or midnight | `sign_in` | `signed_out_never_shows_an_old_account` |
| `medium.signed_out.0` | `LOGGED_OUT` | `signed_out` | 4×2 | bg `ready` · panda `point` · line · 5 days | `widget_unlinked` | no linked account | next snapshot or midnight | `sign_in` | `signed_out_never_shows_an_old_account` |
| `small.offline.0` | `DISCONNECTED` | `offline` | 2×1 | bg `ready` · panda `read` · line | `widget_stale` | no answer, another zone or binding, or older than 7 days | next snapshot or midnight | `open_course` | `stale_cache_shows_no_count_and_no_risk` |
| `medium.offline.0` | `DISCONNECTED` | `offline` | 4×2 | bg `ready` · panda `read` · line · 5 days | `widget_stale` | no answer, another zone or binding, or older than 7 days | next snapshot or midnight | `open_course` | `stale_cache_shows_no_count_and_no_risk` |
| `small.foundation.0` | `— (HSK only)` | `foundation` | 2×1 | bg `early` · panda `write` · line | `widget_foundation` | foundation course not done | next snapshot or midnight | `start_foundation` | `foundation_first` |
| `medium.foundation.0` | `— (HSK only)` | `foundation` | 4×2 | bg `early` · panda `write` · line · 5 days | `widget_foundation` | foundation course not done | next snapshot or midnight | `start_foundation` | `foundation_first` |
| `small.first_lesson.0` | `PRE_FIRST_LESSON` | `first_lesson` | 2×1 | bg `ready` · panda `wave` · line | `widget_duo_ready` | xp 0, streak 0, not secured | next snapshot or midnight | `open_lesson` | `new_user_before_the_first_lesson` |
| `medium.first_lesson.0` | `PRE_FIRST_LESSON` | `first_lesson` | 4×2 | bg `ready` · panda `wave` · line · 5 days | `widget_duo_ready` | xp 0, streak 0, not secured | next snapshot or midnight | `open_lesson` | `new_user_before_the_first_lesson` |
| `small.start.0` | `INACTIVE (streak 0)` | `start` | 2×1 | bg `early` · panda `point` · flame/count · line | `widget_duo_lets_practice` | streak 0, no return band | next snapshot or midnight | `open_lesson` | `streak_zero_after_a_short_gap`, `pro_repair_expired_is_not_offered` |
| `medium.start.0` | `INACTIVE (streak 0)` | `start` | 4×2 | bg `early` · panda `point` · flame/count · line · 5 days | `widget_duo_lets_practice` | streak 0, no return band | next snapshot or midnight | `open_lesson` | `streak_zero_after_a_short_gap`, `pro_repair_expired_is_not_offered` |
| `small.start.1` | `INACTIVE (streak 0)` | `start` | 2×1 | bg `early` · panda `wave` · flame/count · line | `widget_duo_three_minutes` | streak 0, no return band | next snapshot or midnight | `open_lesson` | `streak_zero_after_a_short_gap`, `pro_repair_expired_is_not_offered` |
| `medium.start.1` | `INACTIVE (streak 0)` | `start` | 4×2 | bg `early` · panda `wave` · flame/count · line · 5 days | `widget_duo_three_minutes` | streak 0, no return band | next snapshot or midnight | `open_lesson` | `streak_zero_after_a_short_gap`, `pro_repair_expired_is_not_offered` |
| `small.streak_broken.0` | `INACTIVE (streak 0)` | `streak_broken` | 2×1 | bg `away` · panda `sad` · flame/count · line | `widget_duo_streak_broken` | streak 0, server special streak_broken | next snapshot or midnight | `open_lesson` | `streak_lost_yesterday_no_blame`, `lost_streak_days_are_not_drawn_as_kept` |
| `medium.streak_broken.0` | `INACTIVE (streak 0)` | `streak_broken` | 4×2 | bg `away` · panda `sad` · flame/count · line · 5 days | `widget_duo_streak_broken` | streak 0, server special streak_broken | next snapshot or midnight | `open_lesson` | `streak_lost_yesterday_no_blame`, `lost_streak_days_are_not_drawn_as_kept` |
| `small.inactive_1.0` | `INACTIVE (long break)` | `inactive_1` | 2×1 | bg `sleep` · panda `wave` · flame/count · line | `presence_line_hanzi_waiting` | streak 0, return band 1 | next snapshot or midnight | `open_lesson` | `away_a_week` |
| `medium.inactive_1.0` | `INACTIVE (long break)` | `inactive_1` | 4×2 | bg `sleep` · panda `wave` · flame/count · line · 5 days | `presence_line_hanzi_waiting` | streak 0, return band 1 | next snapshot or midnight | `open_lesson` | `away_a_week` |
| `small.inactive_1.1` | `INACTIVE (long break)` | `inactive_1` | 2×1 | bg `sleep` · panda `sleep` · flame/count · line | `presence_line_wake_panda` | streak 0, return band 1 | next snapshot or midnight | `open_lesson` | `away_a_week` |
| `medium.inactive_1.1` | `INACTIVE (long break)` | `inactive_1` | 4×2 | bg `sleep` · panda `sleep` · flame/count · line · 5 days | `presence_line_wake_panda` | streak 0, return band 1 | next snapshot or midnight | `open_lesson` | `away_a_week` |
| `small.inactive_1.2` | `INACTIVE (long break)` | `inactive_1` | 2×1 | bg `sleep` · panda `tea` · flame/count · line | `presence_line_tea_ready` | streak 0, return band 1 | next snapshot or midnight | `open_lesson` | `away_a_week` |
| `medium.inactive_1.2` | `INACTIVE (long break)` | `inactive_1` | 4×2 | bg `sleep` · panda `tea` · flame/count · line · 5 days | `presence_line_tea_ready` | streak 0, return band 1 | next snapshot or midnight | `open_lesson` | `away_a_week` |
| `small.inactive_2.0` | `INACTIVE (long break)` | `inactive_2` | 2×1 | bg `away` · panda `read` · flame/count · line | `presence_line_one_word` | streak 0, return band 2 | next snapshot or midnight | `open_lesson` | `away_a_month` |
| `medium.inactive_2.0` | `INACTIVE (long break)` | `inactive_2` | 4×2 | bg `away` · panda `read` · flame/count · line · 5 days | `presence_line_one_word` | streak 0, return band 2 | next snapshot or midnight | `open_lesson` | `away_a_month` |
| `small.inactive_2.1` | `INACTIVE (long break)` | `inactive_2` | 2×1 | bg `away` · panda `rain` · flame/count · line | `presence_line_waiting_in_rain` | streak 0, return band 2 | next snapshot or midnight | `open_lesson` | `away_a_month` |
| `medium.inactive_2.1` | `INACTIVE (long break)` | `inactive_2` | 4×2 | bg `away` · panda `rain` · flame/count · line · 5 days | `presence_line_waiting_in_rain` | streak 0, return band 2 | next snapshot or midnight | `open_lesson` | `away_a_month` |
| `small.inactive_2.2` | `INACTIVE (long break)` | `inactive_2` | 2×1 | bg `away` · panda `knock` · flame/count · line | `presence_line_knock` | streak 0, return band 2 | next snapshot or midnight | `open_lesson` | `away_a_month` |
| `medium.inactive_2.2` | `INACTIVE (long break)` | `inactive_2` | 4×2 | bg `away` · panda `knock` · flame/count · line · 5 days | `presence_line_knock` | streak 0, return band 2 | next snapshot or midnight | `open_lesson` | `away_a_month` |
| `small.inactive_3.0` | `INACTIVE (long break)` | `inactive_3` | 2×1 | bg `desert` · panda `wave` · flame/count · line | `presence_line_fresh_start` | streak 0, return band ≥3 | next snapshot or midnight | `open_lesson` | `away_a_season` |
| `medium.inactive_3.0` | `INACTIVE (long break)` | `inactive_3` | 4×2 | bg `desert` · panda `wave` · flame/count · line · 5 days | `presence_line_fresh_start` | streak 0, return band ≥3 | next snapshot or midnight | `open_lesson` | `away_a_season` |
| `small.inactive_3.1` | `INACTIVE (long break)` | `inactive_3` | 2×1 | bg `desert` · panda `spyglass` · flame/count · line | `presence_line_looking_for_you` | streak 0, return band ≥3 | next snapshot or midnight | `open_lesson` | `away_a_season` |
| `medium.inactive_3.1` | `INACTIVE (long break)` | `inactive_3` | 4×2 | bg `desert` · panda `spyglass` · flame/count · line · 5 days | `presence_line_looking_for_you` | streak 0, return band ≥3 | next snapshot or midnight | `open_lesson` | `away_a_season` |
| `small.inactive_3.2` | `INACTIVE (long break)` | `inactive_3` | 2×1 | bg `desert` · panda `peek` · flame/count · line | `presence_line_still_here` | streak 0, return band ≥3 | next snapshot or midnight | `open_lesson` | `away_a_season` |
| `medium.inactive_3.2` | `INACTIVE (long break)` | `inactive_3` | 4×2 | bg `desert` · panda `peek` · flame/count · line · 5 days | `presence_line_still_here` | streak 0, return band ≥3 | next snapshot or midnight | `open_lesson` | `away_a_season` |
| `small.repairable.0` | `STREAK_REPAIRABLE` | `repairable` | 2×1 | bg `away` · panda `mend` · flame/count · line | `presence_line_repair` | Pro repair offer open until today or later | next snapshot or midnight | `open_course` | `pro_repair_open` |
| `medium.repairable.0` | `STREAK_REPAIRABLE` | `repairable` | 4×2 | bg `away` · panda `mend` · flame/count · line · 5 days | `presence_line_repair` | Pro repair offer open until today or later | next snapshot or midnight | `open_course` | `pro_repair_open` |
| `small.frozen.0` | `STREAK_FROZEN` | `frozen` | 2×1 | bg `sleep` · panda `iced` + snow · flame/count · line | `presence_line_frozen_short` | streak > 0, yesterday covered by a freeze, before 20:00 | next recompute minute or midnight | `open_lesson` | `freeze_kept_yesterday` |
| `medium.frozen.0` | `STREAK_FROZEN` | `frozen` | 4×2 | bg `sleep` · panda `iced` + snow · flame/count · line · 5 days | `moments_line_freeze` | streak > 0, yesterday covered by a freeze, before 20:00 | next recompute minute or midnight | `open_lesson` | `freeze_kept_yesterday` |
| `small.lesson_paused.0` | `— (§16 lesson left open)` | `lesson_paused` | 2×1 | bg `waiting` · panda `read` · flame/count · line | `presence_line_resume` | lesson resume point > 0, no return band, day not secured | next recompute minute or midnight | `resume_lesson` | `lesson_left_open_resumes` |
| `medium.lesson_paused.0` | `— (§16 lesson left open)` | `lesson_paused` | 4×2 | bg `waiting` · panda `read` · flame/count · line · 5 days | `presence_line_resume` | lesson resume point > 0, no return band, day not secured | next recompute minute or midnight | `resume_lesson` | `lesson_left_open_resumes` |
| `small.calm.0` | `ACTIVE_MIDNIGHT_TO_4PM → personal` | `calm` | 2×1 | bg `early` · panda `idle` · flame/count · line | `widget_duo_practice_time` | engine MORNING/DAY/COMPLETED | next recompute minute or midnight | `open_lesson` | `before_personal_study_time_is_calm`, `neutral_phase_has_no_clock` |
| `medium.calm.0` | `ACTIVE_MIDNIGHT_TO_4PM → personal` | `calm` | 4×2 | bg `early` · panda `idle` · flame/count · line · 5 days | `widget_duo_practice_time` | engine MORNING/DAY/COMPLETED | next recompute minute or midnight | `open_lesson` | `before_personal_study_time_is_calm`, `neutral_phase_has_no_clock` |
| `small.calm.1` | `ACTIVE_MIDNIGHT_TO_4PM → personal` | `calm` | 2×1 | bg `early` · panda `read` · flame/count · line | `widget_duo_ready` | engine MORNING/DAY/COMPLETED | next recompute minute or midnight | `open_lesson` | `before_personal_study_time_is_calm`, `neutral_phase_has_no_clock` |
| `medium.calm.1` | `ACTIVE_MIDNIGHT_TO_4PM → personal` | `calm` | 4×2 | bg `early` · panda `read` · flame/count · line · 5 days | `widget_duo_ready` | engine MORNING/DAY/COMPLETED | next recompute minute or midnight | `open_lesson` | `before_personal_study_time_is_calm`, `neutral_phase_has_no_clock` |
| `small.calm.2` | `ACTIVE_MIDNIGHT_TO_4PM → personal` | `calm` | 2×1 | bg `early` · panda `think` · flame/count · line | `widget_duo_three_minutes` | engine MORNING/DAY/COMPLETED | next recompute minute or midnight | `open_lesson` | `before_personal_study_time_is_calm`, `neutral_phase_has_no_clock` |
| `medium.calm.2` | `ACTIVE_MIDNIGHT_TO_4PM → personal` | `calm` | 4×2 | bg `early` · panda `think` · flame/count · line · 5 days | `widget_duo_three_minutes` | engine MORNING/DAY/COMPLETED | next recompute minute or midnight | `open_lesson` | `before_personal_study_time_is_calm`, `neutral_phase_has_no_clock` |
| `small.waiting.0` | `ACTIVE_4PM_TO_8PM → personal` | `waiting` | 2×1 | bg `waiting` · panda `clock` · flame/count · line | `widget_duo_time_practice` | engine WAITING, or 16:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_reached` |
| `medium.waiting.0` | `ACTIVE_4PM_TO_8PM → personal` | `waiting` | 4×2 | bg `waiting` · panda `clock` · flame/count · line · 5 days | `widget_duo_time_practice` | engine WAITING, or 16:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_reached` |
| `small.waiting.1` | `ACTIVE_4PM_TO_8PM → personal` | `waiting` | 2×1 | bg `waiting` · panda `wave` · flame/count · line | `widget_duo_lets_practice` | engine WAITING, or 16:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_reached` |
| `medium.waiting.1` | `ACTIVE_4PM_TO_8PM → personal` | `waiting` | 4×2 | bg `waiting` · panda `wave` · flame/count · line · 5 days | `widget_duo_lets_practice` | engine WAITING, or 16:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_reached` |
| `small.evening.0` | `ACTIVE_8PM_TO_10PM → personal` | `evening` | 2×1 | bg `evening` · panda `bored` · flame/count · line | `widget_duo_practice_now` | engine EVENING (≥0.33), or 20:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_evening_step` |
| `medium.evening.0` | `ACTIVE_8PM_TO_10PM → personal` | `evening` | 4×2 | bg `evening` · panda `bored` · flame/count · line · 5 days | `widget_duo_practice_now` | engine EVENING (≥0.33), or 20:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_evening_step` |
| `small.evening.1` | `ACTIVE_8PM_TO_10PM → personal` | `evening` | 2×1 | bg `evening` · panda `keep` · flame/count · line | `widget_duo_save_streak` | engine EVENING (≥0.33), or 20:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_evening_step` |
| `medium.evening.1` | `ACTIVE_8PM_TO_10PM → personal` | `evening` | 4×2 | bg `evening` · panda `keep` · flame/count · line · 5 days | `widget_duo_save_streak` | engine EVENING (≥0.33), or 20:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_evening_step` |
| `small.late.0` | `ACTIVE_10PM_TO_MIDNIGHT → personal` | `late` | 2×1 | bg `late` · panda `alarm` · flame/count · line | `widget_duo_getting_late` | engine LATE (≥0.66), or 22:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_late_step` |
| `medium.late.0` | `ACTIVE_10PM_TO_MIDNIGHT → personal` | `late` | 4×2 | bg `late` · panda `alarm` · flame/count · line · 5 days | `widget_duo_getting_late` | engine LATE (≥0.66), or 22:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_late_step` |
| `small.late.1` | `ACTIVE_10PM_TO_MIDNIGHT → personal` | `late` | 2×1 | bg `late` · panda `protect` · flame/count · line | `widget_duo_dont_break` | engine LATE (≥0.66), or 22:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_late_step` |
| `medium.late.1` | `ACTIVE_10PM_TO_MIDNIGHT → personal` | `late` | 4×2 | bg `late` · panda `protect` · flame/count · line · 5 days | `widget_duo_dont_break` | engine LATE (≥0.66), or 22:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_late_step` |
| `small.final.0` | `ACTIVE_10PM_TO_MIDNIGHT → personal` | `final` | 2×1 | bg `critical` · panda `hourglass` · flame/count · line | `widget_duo_last_chance` | engine CRITICAL (≥0.85), or 23:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_final_step`, `one_minute_before_midnight` |
| `medium.final.0` | `ACTIVE_10PM_TO_MIDNIGHT → personal` | `final` | 4×2 | bg `critical` · panda `hourglass` · flame/count · line · 5 days | `widget_duo_last_chance` | engine CRITICAL (≥0.85), or 23:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_final_step`, `one_minute_before_midnight` |
| `small.final.1` | `ACTIVE_10PM_TO_MIDNIGHT → personal` | `final` | 2×1 | bg `critical` · panda `plead` · flame/count · line | `widget_duo_please_practice` | engine CRITICAL (≥0.85), or 23:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_final_step`, `one_minute_before_midnight` |
| `medium.final.1` | `ACTIVE_10PM_TO_MIDNIGHT → personal` | `final` | 4×2 | bg `critical` · panda `plead` · flame/count · line · 5 days | `widget_duo_please_practice` | engine CRITICAL (≥0.85), or 23:00 with a streak | next recompute minute or midnight | `open_lesson` | `study_time_final_step`, `one_minute_before_midnight` |
| `small.last_hour.0` | `ACTIVE (last hour, running time)` | `last_hour` | 2×1 | bg `last_hour` · panda `last_hour` · flame/count · running time | `streak_countdown_line` (spoken: `streak_countdown_spoken`) | streak ends tonight, from 23:00 | midnight | `open_lesson` / `resume_lesson` | `last_hour_starts_at_23` |
| `medium.last_hour.0` | `ACTIVE (last hour, running time)` | `last_hour` | 4×2 | bg `last_hour` · panda `last_hour` · flame/count · running time · 5 days | `streak_countdown_line` (spoken: `streak_countdown_spoken`) | streak ends tonight, from 23:00 | midnight | `open_lesson` / `resume_lesson` | `last_hour_starts_at_23` |
| `small.secured.0` | `EXTENDED_BASE` | `secured` | 2×1 | bg `complete` · panda `complete` · flame/count · line | `widget_duo_great_job` | today secured | next snapshot or midnight | `open_course` | `freeze_then_lesson_today_is_secured`, `repaired_days_stay_repairs` |
| `medium.secured.0` | `EXTENDED_BASE` | `secured` | 4×2 | bg `complete` · panda `complete` · flame/count · line · 5 days | `widget_duo_great_job` | today secured | next snapshot or midnight | `open_course` | `freeze_then_lesson_today_is_secured`, `repaired_days_stay_repairs` |
| `small.secured.1` | `EXTENDED_BASE` | `secured` | 2×1 | bg `complete` · panda `laugh` · flame/count · line | `widget_duo_done_today` | today secured | next snapshot or midnight | `open_course` | `freeze_then_lesson_today_is_secured`, `repaired_days_stay_repairs` |
| `medium.secured.1` | `EXTENDED_BASE` | `secured` | 4×2 | bg `complete` · panda `laugh` · flame/count · line · 5 days | `widget_duo_done_today` | today secured | next snapshot or midnight | `open_course` | `freeze_then_lesson_today_is_secured`, `repaired_days_stay_repairs` |
| `small.secured.2` | `EXTENDED_BASE` | `secured` | 2×1 | bg `complete` · panda `cheer` · flame/count · line | `widget_duo_streak_safe` | today secured | next snapshot or midnight | `open_course` | `freeze_then_lesson_today_is_secured`, `repaired_days_stay_repairs` |
| `medium.secured.2` | `EXTENDED_BASE` | `secured` | 4×2 | bg `complete` · panda `cheer` · flame/count · line · 5 days | `widget_duo_streak_safe` | today secured | next snapshot or midnight | `open_course` | `freeze_then_lesson_today_is_secured`, `repaired_days_stay_repairs` |
| `small.secured.3` | `EXTENDED_BASE` | `secured` | 2×1 | bg `complete` · panda `hug` · flame/count · line | `widget_duo_see_tomorrow` | today secured | next snapshot or midnight | `open_course` | `freeze_then_lesson_today_is_secured`, `repaired_days_stay_repairs` |
| `medium.secured.3` | `EXTENDED_BASE` | `secured` | 4×2 | bg `complete` · panda `hug` · flame/count · line · 5 days | `widget_duo_see_tomorrow` | today secured | next snapshot or midnight | `open_course` | `freeze_then_lesson_today_is_secured`, `repaired_days_stay_repairs` |
| `small.new_streak.0` | `EXTENDED_NEW_STREAK` | `new_streak` | 2×1 | bg `complete` · panda `cheer` · flame/count · line | `presence_line_first_day_short` | today secured, special new_user | next snapshot or midnight | `open_course` | `first_streak_day` |
| `medium.new_streak.0` | `EXTENDED_NEW_STREAK` | `new_streak` | 4×2 | bg `complete` · panda `cheer` · flame/count · line · 5 days | `widget_duo_new_user` | today secured, special new_user | next snapshot or midnight | `open_course` | `first_streak_day` |
| `small.comeback.0` | `EXTENDED_BASE (+ HSK comeback)` | `comeback` | 2×1 | bg `complete` · panda `cheer` · flame/count · line | `widget_duo_comeback` | today secured, special comeback | next snapshot or midnight | `open_course` | `comeback_day` |
| `medium.comeback.0` | `EXTENDED_BASE (+ HSK comeback)` | `comeback` | 4×2 | bg `complete` · panda `cheer` · flame/count · line · 5 days | `widget_duo_comeback` | today secured, special comeback | next snapshot or midnight | `open_course` | `comeback_day` |
| `small.milestone.0` | `MILESTONE` | `milestone` | 2×1 | bg `complete` · panda `trophy` · flame/count · line | `widget_duo_milestone` | today secured, special milestone | next snapshot or midnight | `open_course` | `milestone_thirty` |
| `medium.milestone.0` | `MILESTONE` | `milestone` | 4×2 | bg `complete` · panda `trophy` · flame/count · line · 5 days | `widget_duo_milestone` | today secured, special milestone | next snapshot or midnight | `open_course` | `milestone_thirty` |

## 7. Geometry

Measured on the reference screenshots (Pixel 8, 2.625 px/dp) and carried into the HSK AI layouts.

| | Reference (measured) | HSK AI layout |
|---|---|---|
| 4×2 card | 359×169 dp, radius ≈ 19 dp | `minWidth 250dp`, `minHeight 100dp`, `targetCell 4×2`, background clipped to outline (API 31+) |
| 4×2 flame | x 19 dp, y 22–46 dp | 22×26 dp at start 19 dp in a 44 dp head row from 12 dp |
| 4×2 headline | x 52 dp, ≈ 32 sp heavy, baseline ≈ 46 dp | `widget_round_black`, autosize 14 dp–32 sp, one line, full width (it sits above the character) |
| 4×2 line | x 17 dp, y 62–78 dp, ≈ 18 sp | y 60–96 dp, `widget_round_medium`, autosize 8 dp–18 sp, max 2 lines, ends where the character begins |
| 4×2 card without a count | — | no head row and no calendar; the message is the headline: y 20–132 dp, `widget_round_black`, autosize up to 22 dp (19 dp on screens under 400 dp), max 3 lines; that size keeps the longest UZ word whole |
| 4×2 calendar | label centres 35/71/107/144/180 dp at y 104–115; 27.4 dp circles at y 139 | five 36 dp columns from 17 dp; labels up to 15 sp; 27 dp dots, 9 dp gap |
| 4×2 character | x 222–336 dp from y 61 dp, cut by the bottom | 150 dp wide share, 165 dp high, bottom, −46 dp bottom margin |
| 2×1 card | 172×104 dp | `minWidth 110dp`, `minHeight 45dp`, `targetCell 2×1` |
| 2×1 count | flame + count centred, y 10–27 dp, ≈ 22 sp | 15×18 dp flame + 22 dp count, centred from 6 dp |
| 2×1 line | centred, y 33–45 dp, ≈ 16 sp | y 33–53 dp, autosize 7 dp–15 sp, one line; a look may carry a `short` key for this card |
| 2×1 card without a count | — | the message takes the count's place: y 9–47 dp, `widget_round_extrabold`, autosize 8–15 dp, max 2 lines |
| 2×1 character | 44–128 dp wide from y 51 dp, cut by the bottom | from 51 dp down, 92 dp high, centred and cut by the bottom, so the mouth stays inside the card |
| Text colour | light tint of the card colour | `PresenceInk` per background family |
| Icon | — | adaptive 108 dp: a ground per state, the Panda's head about 60 dp wide on the visible 72 dp, no badge; monochrome is always the knot |

**The last hour** has layouts of its own (`presence_last_hour_small`, `_medium`, `_square`), so the approved cards above
are untouched. Shares of the same reference cards; the square widget joins in this one hour (reference 172×222 dp).

| | 2×1 | square | 4×2 |
|---|---|---|---|
| Count | row y 7–27 dp, 20 dp, flame 15×18 | y 14–40 dp, 26 dp, flame 20×24 | headline as in the usual 4×2 card |
| Time | 23 dp, centred, y 22–57 dp | 36 dp, centred, y 35–89 dp | 34 dp, start 17 dp, y 47–97 dp |
| Head | centred from y 42 dp, cut by the bottom | from y 81 dp, cut by the bottom | x 199–359 dp from y 41 dp, cut by the bottom |
| Days | — | — | the usual five columns from 17 dp |

The digits have one width (`tnum`), so the time never moves sideways. They run in the phone's own font on most launchers.

Calendar marks: studied (white check on a translucent dot, or a warm dot on the light `complete`
card), today secured (orange), freeze (ice blue), repair (gold), none (translucent dark).

The numbers are the reference card's. Launcher cells differ (a 360 dp phone gives about 320×194 dp, a 5×5 grid
292×222 dp, the API 28 launcher 291×252 dp), and the first emulator pass found today's circle behind the panda there.
So the 4×2 widths and the 2×1 heights are shares of the card (`layout_weight` with a `weightSum` of 342 and of 104):
the day columns end where the character begins on every card, and a short 2×1 card gets a smaller character, not text
on its face. Smallest text sizes are in dp, so a large system font shrinks into the box instead of being cut. The
three font files carry one weight each, because API 28 ignored the variable font's setting inside a widget. See
[§ Gallery](#gallery) for the rendered proof and its limits.

Seen on the emulator (API 36, Pixel launcher, 2026-12-22):

- The 4×2 card is about 359×223 dp there, 54 dp taller than the reference. Every part stays in place, but the
  middle is empty, most of all on the cards without a count. The owner saw a fuller look drawn for this
  height and kept the current one (2026-12-22).
- A launcher does not load an app's own font, so the cards use the phone's font. The gallery sheets show
  `widget_round`; the size check below renders every text with the phone's font too, and all fit.

## Gallery

`python3 android/tools/render_presence_gallery.py` renders every golden case and every other look of the catalog through the real
RemoteViews layouts with layoutlib (Paparazzi, in a temporary copy; the app build is unchanged), in
UZ, RU and TJ, at the measured sizes, and fails when any text is ellipsized, cut, split inside a word,
taller than its box or outside the card, and when a text or a day mark is under the panda or on another text.
It repeats the check on seven cell sizes, at font scales 1.0, 1.3 and 2.0, with the app's font and with the
phone's own. Output in [`gallery/`](gallery/):

| Sheet | Content |
|---|---|
| [`home_presence_uz.png`](gallery/home_presence_uz.png) · [`_ru`](gallery/home_presence_ru.png) · [`_tg`](gallery/home_presence_tg.png) | 49 golden cases, then the looks no case picks, each as 4×2 above 2×1 |
| [`home_presence_icons.png`](gallery/home_presence_icons.png) | default, waiting, evening, at risk, frozen, repair, inactive 1–3 and the themed (monochrome) knot, in a round and a rounded-square mask, at 66 and 30 dp |
| [`home_presence_text_fit.tsv`](gallery/home_presence_text_fit.tsv) | every rendered text with its size in sp and the fit result (1878 texts and marks, all `ok`) |
| [`streak_countdown.png`](gallery/streak_countdown.png) | the countdown reminder card in its three lights, small and open, with the system header and the whole card of Android 11 and older, and the square widget's last hour, in UZ, RU and TJ |
| [`home_presence_sizes.png`](gallery/home_presence_sizes.png) | seven looks in Russian, the last hour among them, on seven cell sizes: the reference, a 5×5 grid, the API 28 launcher, a large screen; then 360 and 320 dp screens and the smallest cells; the square widget's last hour and the reminder card on the same screens |

**Reference | HSK AI | difference.** The reference column is the research catalog itself
(`Duolingo-Android-Widget-6.109.5.html`, kept by the owner outside this repository,
§20, by state family in the variant registry above); no reference image is copied here.

| Reference family | HSK AI state | Difference, on purpose |
|---|---|---|
| `ACTIVE_*` fixed-hour bands | `calm` → `waiting` → `evening` → `late` → `final` | personal study-time steps instead of 16/20/22 h |
| `STREAK_FROZEN` | `frozen` | snow badge and frozen flame; the line thanks the freeze instead of asking to unfreeze |
| `STREAK_REPAIRABLE` | `repairable` | only while the server's Pro repair window is open; the line names the restorable days |
| `INACTIVE` (long break) | `inactive_1..3` | three return bands with three looks each: asleep, tea, umbrella, knock, spyglass, peek; no crying or cracked art |
| `EXTENDED_*`, `MILESTONE` | secured family | the HSK AI 5-day calendar shows freeze and repair days apart from studied ones |
| `LOGGED_OUT`, `DISCONNECTED` | `signed_out`, `offline` | never a count or a risk from an old cache |
| — | `foundation`, `lesson_paused` | HSK AI only: the foundation course and the resume of an open lesson |

A layoutlib render proves layout, text fit and art. It does not prove a launcher's cell size,
corner mask, icon change or shortcut migration; those stay in the device pass.

## 8. Situations

| Situation | Frame | Why it is safe |
|---|---|---|
| New user | `first_lesson`, no count, `open_lesson` | xp 0 and streak 0 and not secured |
| Streak 0 | `start`, or `inactive_N` by return band | no count; no risk flame |
| Freeze used yesterday | `frozen`, snow badge, frozen flame, `moments_line_freeze` | from the server freeze ledger, or counted over midnight; ends when today is secured, or at 20:00, because the streak can break again tonight |
| Repair offer | `repairable`, line with the restorable streak, `open_course` | only while `repair_until ≥ today`; it outranks a lesson left open, which is still there after the window closes; the purchase stays in the app's existing Pro flow |
| Lesson left open before a long break | `inactive_N`, not `lesson_paused` | the invitation back wins; the tap still opens the same lesson |
| Streak broken | `streak_broken`, `think` pose | server special; no blame |
| Comeback / first day / milestone / record | secured family; `comeback`, `new_streak`, `milestone`, or `secured` with any count (1000 tested) | only after the day is secured |
| The last hour of a streak that ends tonight | `last_hour`: the running time in place of the line, the number and the days stay | from 23:00, only with the server's switch; also while reminders are off, because the card is silent; never in a rest or quiet time |
| The last hour without a network | the time keeps running on facts up to two hours old; the number and the look stay longer | no failed request clears the snapshot; `StreakCountdown.tonight` asks for a fresh answer |
| A wrong or moved phone clock | the same frame and the same running time as with the right clock | `ServerClock`: the server's time plus the phone's time since boot. After a restart the phone's clock without its last known error; if it was moved meanwhile, only the running time is hidden |
| Midnight | at once the new day, counted from the last answer: studied → the same number, `calm`; covered by a freeze → `frozen`; not covered → `start` without a number | the server's own rule (`home_presence.roll` = `WidgetSession.on`, shared `rolls` cases). Only the server says `streak_broken`, because a lesson on another device is not known here. The boundary job redraws at local midnight + 30 s, and right at midnight while the running time is shown; `recoverWhenOnline` asks for one refresh, spread over 45 minutes, once there is a network |
| Account switch | `signed_out` / `offline`, no count, default icon | epoch and binding fences |
| No network by day | the number and the look stay until midnight, also after the access proof ended | a tap still asks the server for access; one refresh runs as soon as a network is back, not at the next hourly job |
| Reboot | WorkManager restores the periodic and the boundary job | no own boot receiver |
| App update | `MY_PACKAGE_REPLACED` → render + schedule | the existing `WidgetClockReceiver` |
| Time / zone change | `TIME_SET`, `TIMEZONE_CHANGED` → render + schedule | the existing `WidgetClockReceiver` |
| Device language change | `LOCALE_CHANGED` → render only | words follow at once; the account language from `AppLocale` still wins, so this matters before the first sync |
| One day from `calm` to `final` | a new pose and a new line at every step | the day-path pick; `test_one_day_never_shows_the_same_panda_or_line_twice` |
| Push reminder | the cards and the icon are refreshed right after the reminder is handled | Smart push: `StudyReminderCoordinator.receive` → `afterSmartHint` → `WidgetCoordinator.refresh`; older local reminder: its fresh course map goes to `publish` |
| The learner picks a study time (ALR-31) | the cards and the icon move to the new time at once | `StudyTimeGate.telling` → `WidgetCoordinator.refresh`, only after the server confirmed it and only while something follows the learner; `StudyTimeTest` |
| Today's lesson is done, here or elsewhere | a study reminder still in the shade is removed at the next redraw | `ReminderDecision.answeredToday` in `WidgetCoordinator.render`; the server's streak calendar of the current local day is enough |
| The reminder is swiped away | the widget goes on with the evening, never calmer | no widget fact remembers a dismissal; `WidgetDayTest` |
| Reminder on a day a freeze covers | the reminder speaks about the same living streak the card shows, never about a break | `smart_reminder_messages.load_facts` uses `visible_streak`; copy that says "yesterday" is left out |
| Install offer | shown while no widget is placed; a following icon does not count | `hasWidgets` (placed widgets) vs `followsLearner` (refresh jobs) |
| Icon switch, or any other change to the app's components | for a moment the card's first look: Panda and "HSK AI — Panda", no count, line or calendar; then the redraw | Android drops the drawn views of every placed widget on `PACKAGE_CHANGED` and shows `initialLayout`; the app cannot prevent it. `test_the_first_look_is_a_calm_card_without_empty_parts` |
| Two widgets of one size | identical frames | stable pick by install key, date and state |
| Cold tap | opens the action's destination; `resume_lesson` returns to the saved step | lesson resume point kept by `AppSettings` |
| Warm tap on a widget or a study reminder with a lesson open | the lesson stays; a review reminder still opens Practice | `DestinationRequest.keepsOpenLesson` |
| Second lesson the same day | nothing changes | secured stays secured; no re-award |

The evening reminder of the same learner is the countdown card; its contract is
[`openspec/changes/streak-countdown`](../../../openspec/changes/streak-countdown/design.md). One rule decides both.

No widget or icon path writes lesson results, XP, freezes, Trial or payment state.

## 9. Time boundaries

| | Reference (research report §5, §11) | HSK AI |
|---|---|---|
| Widget copy | fixed local bands 00–16, 16–20, 20–22, 22–24 | the stronger of two: from the personal study minute `waiting`, then `evening`, `late`, `final` at 0.33, 0.66 and 0.85 of the span to midnight; and for a streak without a lesson today `waiting` at 16:00, `evening` at 20:00, `late` at 22:00, `final` at 23:00 |
| Icon | fixed 12:00, 18:00, 21:00 | the same steps as the widget: `waiting`, `evening`, `at_risk` from `late` |
| Last hour | the evening bands | 23:00: the running time for a streak that ends tonight with the server's switch, `final` for every other open streak |
| Midnight | 0–59 min random after midnight | redraw at local midnight + 30 s (at midnight itself after the running time); the refresh is spread over 0–45 min |
| No study time | same fixed bands | with a streak the evening's hours alone; without one a neutral day |
| Quiet / paused | same fixed bands | calm, default icon |

The running time needs both its minutes exactly, and a delayed job may run late by three quarters of its delay. So
the boundary job comes nearer in steps of four sevenths of the time left and the last step waits inside the worker for at
most three minutes (`WidgetScheduler.approach`); the steps before it draw nothing. There is no exact alarm and no permission for one. In deep sleep
Android can hold the job for hours, so 23:00 and midnight also have one inexact `setAndAllowWhileIdle` alarm, which works in that sleep and may come minutes late.

The steps of a day never go back. Checked for every minute of a day and 28 study times:

| Study time | `waiting` | `evening` | `late` | `final` or the running time |
|---|---|---|---|---|
| 09:00 | 09:00 | 13:57 | 18:54 | 21:45 |
| 14:00 | 14:00 | 17:18 | 20:36 | 22:30 |
| 18:00 | 16:00 | 19:59 | 21:58 | 23:00 |
| 21:00, or unknown | 16:00 | 20:00 | 22:00 | 23:00 |

The hours belong to the look alone. The time of a reminder stays personal (Smart D04, D15).

## 10. Launcher icon

- Nine aliases of `AppActivity`: `.MainActivity` (the knot), `.LauncherWaiting`, `.LauncherEvening`,
  `.LauncherAtRisk`, `.LauncherFrozen`, `.LauncherRepair` and `.LauncherInactive1..3`. Only
  `.MainActivity` is enabled in the manifest, and `AppActivity` has no launcher filter.
- **The default entry keeps the shipped component name.** Every released version put
  `com.pomp.hskai.MainActivity` on the home screen. A launcher drops an icon whose component is gone,
  so the alias took over that name and the real activity is `AppActivity` (`class AppActivity :
  MainActivity()`). An update changes nothing on the home screen while the icon stays the knot.
- Inside the app every explicit intent names `AppActivity`: the `.MainActivity` entry is disabled while
  a state icon is shown. `test_nothing_starts_the_switchable_launcher_entry` enforces it.
- Alias names resolve against the namespace, not the application id, so the switch also works in
  `.debug` and `.qa` builds.
- Never remove or rename an alias in a later release without a step that enables `.MainActivity` first:
  a learner whose icon is that alias would have no launcher entry.
- `LauncherIcons.plan()` enables the target first and then disables the rest, so there is never a
  moment with zero entries. It uses the API 33+ batch call and always `DONT_KILL_APP`.
- The switch waits while any activity is started, and runs when the app goes to the background.
- Any `RuntimeException` restores `.MainActivity`.
- The server switch `home_presence.dynamic_icon` must be true. It needs
  `ANDROID_DYNAMIC_APP_ICON_ENABLED=true` and the learner's internal id in
  `ANDROID_DYNAMIC_APP_ICON_ALLOWED_USERS` (`*` = everyone, owner decision only). When it is false,
  the target is `default`.
- Labels stay "HSK AI". The research report's emoji labels are not used.
- Each state icon is adaptive: its own ground (`presence_icon_*_ground`) and a Panda face that fills the
  icon (`panda_pose_icon*`). Its monochrome layer is the knot, so themed icons stay HSK AI everywhere.
- **One face, one meaning.** The first set drew a small, nearly identical Panda with a 20 dp badge, and
  the state could not be read. Now gaze, brows, lids, mouth and ground carry it:

| Icon | Face | Reads as | Reference group measured |
|---|---|---|---|
| `waiting` | side glance, one brow up, half smile, cinnabar | "Shall we?" | `SUBTLE_PRE_STREAK_SAVER` |
| `evening` | heavy lids, straight mouth, dusk orange | "The day is running out" | `PRE_STREAK_SAVER` |
| `at_risk` | wide eyes, small pupils, clenched teeth, a drop of effort, red glow | "It is about to end" | `STREAK_SAVER` |
| `frozen` | ice-blue face, icicles, chattering teeth | "Frozen, safe" | `STREAK_FROZEN` |
| `repair` | large hopeful eyes, a plaster on the forehead, amber | "It can be mended" | `STREAK_REPAIR` |
| `inactive_1` | asleep, "zZ", night blue | "Wake me" | `INACTIVE` |
| `inactive_2` | the colour is gone, eyes look up | "I miss our lessons" | `INACTIVE` |
| `inactive_3` | lights out, only the eyes are bright, a small smile | "I am still here" | `INACTIVE` |

## 11. iPhone contract (no client yet)

Facts below are from Apple's developer documentation pages, read on 2026-12-21. The quotes are
short; anything a page did not state is marked.

| Concern | iPhone mapping | Apple page and wording |
|---|---|---|
| Frames over time | `TimelineProvider.getTimeline` returns one entry now, one at each `recompute_minute`, and one at local midnight. Reload policy `.after(nextBoundary)` | *Keeping a widget up to date*: "A timeline is an array of TimelineEntry objects"; `.after(_:)` "specifies a future date for WidgetKit to request a new timeline"; entries "at least about 5 minutes apart" |
| Budget | Reload only on snapshot change or learner action (`WidgetCenter.shared.reloadTimelines(ofKind:)`). The clock boundaries are timeline entries, not reloads | Same page: a frequently viewed widget's "daily budget typically includes from 40 to 70 refreshes"; reloads while "the widget's containing app is in the foreground" do not count |
| Gallery / placeholder | `placeholder(in:)` = neutral `signed_out`-like card without a count; `getSnapshot` = a fixed sample frame | *TimelineProvider*: snapshot is requested "in transient situations, such as when the user is adding a widget" |
| Shared snapshot | App and widget extension share the fenced snapshot through an App Group (`UserDefaults(suiteName:)` for the small JSON; `containerURL(forSecurityApplicationGroupIdentifier:)` for files) | *Configuring app groups*: an app group "can be used to share data between an app extension … and its host app"; IDs "must begin with group." |
| Tap | `widgetURL(_:)` for the 2×1 (one target); `Link` per region only if the 4×2 needs it. The URL encodes `action`, never an account id | *widgetURL(_:)*: "Widgets support one widgetURL modifier in their view hierarchy"; family support for `Link` vs `widgetURL`: not on page |
| Return from web | Universal Links on the existing HSK AI domain; validate every parameter | *Supporting universal links*: the system "sends it an NSUserActivity object"; "validate all URL parameters and discard any malformed URLs". The AASA format is on the associated-domains page, not read here |
| Alternate icon | `setAlternateIconName` with the same nine keys (`nil` = default), only if `supportsAlternateIcons`; icons declared through the "Alternate App Icon Sets" build setting | *setAlternateIconName*: "You can change the icon only if the value of the supportsAlternateIcons property is true". Foreground-only requirement and the system alert to the user: **not on page**; must be verified on device before relying on a background switch |
| Neutral model | Swift `Codable` structs for the facts and frame in §3–4; the client maps keys to its own assets and strings | Pass the same goldens before release |

## 12. Risks and limits

- **Launcher entry.** An update keeps the component name `.MainActivity`, so it is not a migration for
  the launcher. An icon **switch** is one: the launcher sees another component, and some launchers may
  move the icon to the end, drop it from a folder or close the recent task. The switch happens only in
  the background and only for allowlisted learners. Pass needed on Pixel, Samsung and Xiaomi.
- **Brand rule exception.** `branding/README.md` bans the mascot in the launcher icon. The Panda state
  icons are a scoped exception: off by default, allowlisted, and the knot stays the default and the
  themed icon.
- **Grid sizes.** Measured on one Pixel. Other launchers give other cell sizes.
- **Pose parity.** HSK AI's poses follow the reference's composition and strength of emotion, except
  that the Panda never cries, rages or blames. This is a deliberate difference.
- **API 26–27.** `fontVariationSettings` and `clipToOutline` are ignored there (lint `UnusedAttribute`).
  Heavy text falls back to `textStyle="bold"`, and the corners are the drawable's own.
- **Small text on the 2×1 card.** The longest lines autosize down to 10–11 sp there. Where a line
  did not fit at all, the look carries a shorter HSK AI line (`short`).

## Analytics and monitoring

- **Analytics Impact:** reuses the verified `android_widget_pinned` (placement of any presence
  widget, through the existing pin worker) and `android_widget_opened` (tap, `source=widget`). No
  event carries the widget size or the icon variant, so per-size or per-icon funnels are **unavailable**,
  not zero. No new event.
- **Monitoring Impact:** no new route or request. An icon switch failure falls back to the default
  alias locally and is not reported. A widget render failure leaves the last frame, as for the square
  widget. Both are not instrumented, and the registry records why.
- **Contrast.** The square widget's light gradients gave the cards' white text as little as 1.5:1. The cards now use deeper
  copies (`presence_bg_*`), and `test_text_is_readable_on_every_card` holds every text colour at
  4.5:1 or more. The square widget is unchanged and still uses its own palette.

## 13. Evidence

Automated, on branch `claude/exciting-newton-4mi1dx` (2026-12-22, after the self-review fixes and the redrawn poses and icons):

- `tests/test_home_presence.py`, `tests/test_course_streak_freeze.py`, `tests/test_android_course_api.py -k home_presence`,
  i18n suites, `tests/test_one_panda.py`;
- `scripts/export_home_presence_goldens --check`, `scripts/i18n_build_all_catalogs.py --check`,
  `scripts/i18n_baseline_guard.py`, `node scripts/sync_panda_pose_drawables.mjs --check`;
- `./gradlew testPlayDebugUnitTest testDirectDebugUnitTest lintPlayDebug lintDirectDebug assemblePlayDebug
  assembleDirectDebug bundlePlayRelease bundleDirectRelease`: 886 Play and 967 Direct unit tests, 0
  failures; lint 0 errors;
- both release bundles and debug APKs listed: no research file (reference, ZIP, Markdown, TSV,
  gallery, golden JSON) inside;
- the Android `tools/check_*.py` guards;
- the whole Python suite (`tests/`, without the `tests/e2e` copies): the only failures are three that
  fail the same way on the base commit `a0c671b8` (`test_admin_legacy_freeze`,
  `test_native_account_migration` revision count, `test_smart_reminder_destination`);
- `python3 android/tools/render_presence_gallery.py`: 154 renders (every look of the
  catalog in three languages), 1350 texts and day marks, and 56448 more on other cell and font sizes, 0 not fitting;
- the built debug APKs: nine aliases in the class namespace, all targeting `AppActivity`, only
  `com.pomp.hskai.MainActivity` enabled. No device or emulator was available, so the update from a
  released build is still unproven on a launcher.

## Later reference findings (W1–W9)

A second research pass (2026-12-21) listed nine reference mechanics the first report did not
name. Each was checked against HSK AI's code and rules. They are facts about the reference; none
of its code, art or copy is used.

| # | Reference mechanic | HSK AI today | Decision |
|---|---|---|---|
| W1 | A look is not repeated within a day (used-today lists for art and copy) | before: one look per state and day, but `late → final` could show `worried` twice | **Adopted** as the pure day-path pick (§4); `final.1` now uses the `write` pose |
| W2 | Cracked-card stages after a lost streak | `inactive_1..3` with an inviting line | **Not adopted**: a breaking card reads as blame (Panda Bible) |
| W3 | "N days since the streak was lost" | return band only, no count of the loss | **Not adopted** for the same reason |
| W4 | Streak repair in exchange for placing a widget | repair is the existing Pro offer (`streak_repair`) | **Owner decision**: changes the repair and reward policy; not built |
| W5 | Energy for a placed widget | HSK AI has no energy | **Not applicable** |
| W6 | One-time XP boost for placing a widget | XP comes only from lessons; no widget path writes XP | **Owner decision**; not built |
| W7 | Widget offers at session end on streak days 1–3 and for returning learners | the existing install prompt (`WidgetInstallPromptPolicy`), once per day while no widget is placed | **No new screen here.** A session-end offer belongs to the one-moment arbiter (ALR-15, not merged yet) |
| W8 | Unlockable milestone and special-moment looks | the existing widget looks ladder and the `milestone` state | **Already covered** |
| W9 | Redraw origins: push, boot, package replaced, periodic, zone change, startup | all present (§8); the Smart push path was missing and is now added | **Covered**; device language change added |

The Smart reminder and the cards share one study time, zone, pause, quiet hours and OFF switch
(`widget_context`), and both stay calm once today's lesson is done. Shared facts with the smart-reminder work: the freeze ledger (`recent_days`), `streak_repair` and,
once it exists, a streak earn-back offer feed the same `frozen` and `repairable` states. A future
"tomorrow's reward" would be a new fact in a new contract version, never a client-side guess.

## Open items

- Device pass: placement, cold and warm tap, midnight, reboot, update with placed widgets, account
  switch, offline, icon switch (task 5.3).
- Release bundle listing proving no research material is packaged (task 6.2).

## Change points

| Need | File |
|---|---|
| A state, its looks or background | `app/services/home_presence.py` and `widget/HomePresence.kt` (same order), then the fixture and goldens |
| Pose / line / flame / badge resource | `widget/HomePresenceResources.kt` |
| Layout | `res/layout/presence_widget_{small,medium}.xml` and the previews |
| Copy | `localization/android/main/values*/home_presence.xml`, then `scripts/i18n_build_all_catalogs.py --write` |
| Icon art | `res/drawable/presence_icon_*`, `res/mipmap-anydpi-v26/ic_launcher_presence_*` |
| Icon rollout | `ANDROID_DYNAMIC_APP_ICON_ENABLED`, `ANDROID_DYNAMIC_APP_ICON_ALLOWED_USERS` |
