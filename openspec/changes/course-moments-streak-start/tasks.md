# Tasks

ALR-15 (first slice), ALR-16, ALR-17. Owner brief 2026-12-15. A checkbox records verified local evidence only.

## 1. Server

- [ ] 1.1 `0170` `moment_state`; `course_moments.py` decision and acknowledgement; award/snapshot and map payload; preferences `moment`; passive `moment_shown` / `moment_completed`.
- [ ] 1.2 Tests: triggers (first, restart, comeback at 8 days), `ask_goal`, once-only, local-day expiry, stale key, goal saved with the acknowledgement, SQLite and PostgreSQL.

## 2. Telegram Mini App + iPhone PWA

- [ ] 2.1 `course-moments.js`: ignition (swipe, tap, reduced motion), goal step (growing flame, real end dates), panda bubble; UZ/RU/TJ.
- [ ] 2.2 Hooks: lesson end in place of that day's flame screen, keeping the `next` path; course home only when idle.
- [ ] 2.3 Browser checks in both hosts (Chromium, WebKit), screenshots for the owner.

## 3. Android (next APK)

- [ ] 3.1 Render the same server moment after the lesson result and on the course screen; the goal through the Android preferences call.

## 4. Acceptance

- [ ] 4.1 Required CI; owner review of the screens and copy; deploy.
- [ ] 4.2 After about 2 weeks (read-only): moments shown, goals picked, next-day return after ignition compared with before.
