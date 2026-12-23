# Tasks

Owner decision and approval of the drawn screens: 2026-12-23. A checkbox records verified local evidence only.

- [x] 1. Server rules, dates, legacy counts, report key, offer. Evidence: `tests/test_course_widget_looks.py` (every hour and day at its edge, the award path on SQLite and PostgreSQL 16), `tests/test_course_optin.py`.
- [x] 2. All 20 scenes as Android drawables from the approved art. Evidence: `scripts/sync_panda_pose_drawables.mjs --check`.
- [x] 3. The square widget draws the day's scene; the other drawings are open. Evidence: `WidgetLooksTest.kt`, layoutlib pictures of the real widget layout at seven sizes.
- [x] 4. E14 at a lesson's end and on the course home, E15 in Settings. Evidence: `ReminderOptinTest.kt`, layoutlib pictures in UZ/RU/TJ at 320, 390 and 430 dp, dark theme and 1.6 font beside the approved drawing (`docs/learning-retention/opt-in-screens/widget-scenes-uz.jpg`).
- [ ] 5. A real phone and launcher (`WidgetSceneScreenTest.kt` is written and compiles, it has not been run).
