# Proposal

## Why

Owner brief 2026-12-15 (ALR-16b): the first day of a streak now has its own moment (ALR-16), but every later day still shows the old flame screen. Duolingo celebrates every streak day the same way: the number rolls up, the mascot says one short line, and the week fills in. Our old screen also carried two lines we cannot prove («Ko'pchilik shu yerda to'xtaydi», «har o'ninchi o'quvchi»).

## What Changes

- **Every streak day uses the moments layout.** After a lesson that extends the streak, `HSKMoments.daily(next, streak)` draws the ignition layout already lit (no swipe):
  - the count rolls from yesterday's number to today's (0 to 1 on day 1);
  - the label uses the course's own plural forms (Russian one/few/many);
  - the panda arrives, types one line, then smiles;
  - the week marks the server's real active days, and today pops last;
  - then share and the button.
- **Button:** day 1 «Ertagacha!» / «До завтра!» / «То фардо!»; day 2 onwards «Qaytaman!» / «Я вернусь!» / «Бармегардам!». It keeps the existing next step: the checkpoint's next part, or closing the result.
- **Lines:** day 2 has its own line; from day 3 four lines rotate by `n % 4`. Day 1 without a server moment uses «Kuniga bitta dars yetadi!». UZ/RU/TJ word for word from the plan.
- **Fallback copy:** the old screen stays only as the fallback when the module does not load. Its day-3 and day-14 lines become «Uch kun ketma-ket!» and «Ikki hafta ketma-ket!» (RU/TJ too).
- No server change, no new event and no acknowledgement: the server already counted the day.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `course-moments` (from `course-moments-streak-start`): adds the daily streak moment.

## Impact

- **Web:** `course_v3_data/course-moments.js` (`daily`), one hook line in `course-v3.html`, and the fallback copy in the inline map and the UZ/RU/TJ catalogs.
- **Tests:** `tests/e2e/test_lesson_streak_celebration.py` rewritten to the new layout, a PWA lesson-completion case, and `tests/test_course_moments_daily.py`.
- **Compatibility:** Telegram Mini App and iPhone PWA together. Android follows in ALR-16b's Android task (T2). Lessons, XP, streak rules, payments and access are unchanged.
