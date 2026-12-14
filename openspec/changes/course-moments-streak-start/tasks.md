# Tasks

ALR-15 (first slice), ALR-16, ALR-17. Owner brief 2026-12-15. A checkbox records verified local evidence only.

## 1. Server

- [x] 1.1 `0170` `moment_state`; `course_moments.py` decision and acknowledgement; award/snapshot and map payload; preferences `moment`; passive `moment_shown` / `moment_completed`.
- [x] 1.2 Tests: triggers (first, restart, comeback at 8 days), `ask_goal`, once-only, local-day expiry, stale key, goal saved with the acknowledgement, SQLite and PostgreSQL.
  Evidence (2026-12-15): `tests/test_course_moments.py` passes on SQLite and on PostgreSQL 15 (disposable schema). `0170` was checked on PostgreSQL: at head, after `downgrade -1` and after `upgrade head` again. The analytics coverage checker is valid (events declared in `learning_rewards`; the passive-list exemption has been reworded).

## 2. Telegram Mini App + iPhone PWA

- [x] 2.1 `course-moments.js`: ignition (swipe, tap, reduced motion), goal step (growing flame, real end dates), panda bubble; UZ/RU/TJ.
- [x] 2.2 Hooks: lesson end in place of that day's flame screen, keeping the `next` path; course home only when idle.
- [x] 2.3 Browser checks in both hosts (Chromium, WebKit), screenshots for the owner.
  Evidence: `tests/e2e/test_course_moments_ignition.py` covers the Telegram host in Chromium: swipe ignition, goal with real end dates, failed save, tap fallback, checkpoint next path, and the course home in UZ/RU/TJ shown once. `tests/e2e/test_pwa_course_moments.py` covers the PWA host in Chromium and WebKit, with reduced motion, the PWA transport and CSRF in UZ/RU/TJ. `test_lesson_streak_celebration.py` is unchanged and passes. The i18n, triage and asset guards have been re-anchored (56 of 60 lines moved, all byte-identical).

## 3. Android (next APK)

- [ ] 3.1 Render the same server moment after the lesson result and on the course screen; the goal through the Android preferences call.

## 4. Acceptance

- [ ] 4.1 Required CI; owner review of the screens and copy; deploy.
- [ ] 4.2 After about 2 weeks (read-only): moments shown, goals picked, next-day return after ignition compared with before.
