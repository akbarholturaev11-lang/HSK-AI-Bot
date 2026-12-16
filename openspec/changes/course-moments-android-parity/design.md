# Design

## Decisions

1. **One acknowledgement helper.** `course_moments.record_ack(session, profile, user_id, ack)` applies the acknowledgement and records `moment_shown` / `moment_completed` with the existing dedupe key `moment:<key>:<event>`. The Telegram/PWA preferences call and the Android study preferences call both use it, and only when a `moment` is sent, so a plain preferences save does no extra work.
2. **Goal and acknowledgement on the existing Android call.** `streak_target_days` and `moment` join the study preferences request instead of a new endpoint. The "at least one field" validator counts them, and the study answers are saved only when a study answer was sent, so a goal-only call never rewrites the learner's study setup. An empty call or an unknown goal returns 422.
3. **Only server numbers.** The count, the week, the goal choices and every «+XP» come from the server's snapshot (`moment.goal.xp`, `week_activity_dates`). When the server sends no moment, the ignition is not drawn.
4. **Decisions are pure Kotlin.** `StreakMomentPlan.kt` holds every decision (which moment, which line, the Russian plural, the share link, the red highlight) with no Compose, so JVM tests cover it. The screens in `StreakMoments.kt` only draw.
5. **A CompositionLocal environment.** `StreakMomentEnvironment` carries the report call and the bot name from `MainActivity` to every screen, so the lesson, practice and home screens need no new parameters. Reports are fire-and-forget; only the goal save waits, and it counts only when the server echoes the chosen goal.
6. **A process ledger.** `MomentLedger` remembers the keys drawn in this process, so a moment shown after a lesson is not shown again on the course home before the map refreshes. The server's acknowledgement is still the real record.
7. **Home moment in a full-screen dialog.** On the course home the pending moment opens in a full-screen `Dialog` only when nothing else is on screen (no loading, error, offline state, promo, sheet, expiry or feedback prompt), so it never fights another overlay.
8. **Back is held until the button is ready.** Matching the web, the learner leaves through the button, which sends the acknowledgement; system Back only works once the button shows.
9. **No plurals resource.** The day label reuses the existing `hsk_course_streak_display_one/few/many` strings with the Russian rule in code (as the web does), which avoids a lint `ImpliedQuantity` failure on Uzbek and Tajik.
10. **Share without a bot.** If the server sends no valid bot name, share sends the text only, never an invented link.
11. **No new event.** The goal is recorded by `moment_completed` with `action = goal`, as on the web, so no `goal_selected` event is added.
12. **Left out on purpose.** The web's falling embers are not drawn on Android; they add no information, and the dark heat gradient carries the same feeling. Reduced motion (animator scale 0) shows the final state at once.

## Risks / Trade-offs

- [Gradle and the emulator cannot run in the executor's environment] → the Kotlin is checked by the repository's static tools (named arguments, unresolved references, interface fakes, flavour parity, strings); the JVM and UI tests, the build and the screenshots wait for a local run.
- [A report fails offline] → the moment stays pending on the server and shows again next time, which is the same as the web.
- [The goal save fails] → the error line and «Keyinroq» appear; nothing is saved locally.
