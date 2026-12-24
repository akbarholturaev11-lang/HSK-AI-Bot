# Tasks

Implements D43 (catalog ALR-14e). A checkbox records verified local evidence only.

## 1. Implementation

- [x] 1.1 The choice (`smart_reminder_platform.py`), its use in the planner and the destination service, and the closed switch.
- [x] 1.2 Android claims under a reviewed Telegram or PWA owner for opened accounts.
- [x] 1.3 The reserve (`smart_reminder_reserve.py`) in the runtime tick; a repeated phone receipt still gets its first answer; an open of the Telegram message is still counted.
- [x] 1.4 Out-of-turn review renewal for due work; the phone's own zone instead of a guessed one.
- [x] 1.5 `scripts/smart_platform_choice_report.sql` for comparing the stages.

## 2. Tests (`tests/test_smart_reminder_platform.py`, SQLite and PostgreSQL)

- [x] 2.1 The owner's ten cases, `test_01` to `test_10`.
- [x] 2.2 A phone with a wrong clock, `test_11`, `test_11b`: the server reads no phone time; a build without the fix stays on Telegram.
- [x] 2.3 The closed switch, two phones, an old build, PWA order, accounts without Telegram, zones, an update during the day, the weekly report.

## 3. Acceptance

- [ ] 3.1 Pull request with required CI green.
- [ ] 3.2 After the release with the X8 fix: `SMART_REMINDER_PLATFORM_MIN_ANDROID` equals its real version.
- [ ] 3.3 Stage 1, on the owner's word: the owner's account on real phones, Xiaomi, Samsung and Tecno among them if available.
- [ ] 3.4 Stage 2, on the owner's word: 10 percent for a week, compared with the report.
- [ ] 3.5 Stage 3, on the owner's word: everyone.
