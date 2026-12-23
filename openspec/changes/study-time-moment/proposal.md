# Proposal

## Why

Owner request 2026-12-22 (ALR-31): the learner should be able to say when they want to study, in the app itself, and the question must come where it helps the habit without making the onboarding longer. The owner approved the drawn place and look the same day.

Today a study time can be set only in the Telegram bot. An account with no fixed time, no learned habit and no saved time is reminded at 21:00 (D35), whatever its day looks like. The habit rule (D38) needs two study days, so the first and most fragile evening always uses 21:00.

The best moment is the end of the first lesson. The learner has just studied, so the time that fits them is already known: now. A concrete plan ("tomorrow at 19:40") is easier to keep than a general one, and one ready answer costs no thinking. The screen for it already exists: the first-day streak screen, whose button says «Ertagacha!».

## What Changes

- **First-day streak screen.** When the study time is not known yet, the button names tomorrow's time, taken from the lesson the learner has just finished: «Ertaga 19:40 da!» / «Завтра в 19:40!» / «Фардо соати 19:40!». Above it, a small «Boshqa vaqt» opens a sheet with four ready times, an own time and «Panda o'zi topsin». No new screen and no extra step.
- **Two strengths of answer.** The button saves the time softly: it is used from tomorrow and the learned habit replaces it. A time picked in the sheet or in Settings is fixed and nothing replaces it until the learner changes it. «Panda o'zi topsin» returns to automatic.
- **Settings.** «O'qish» gets one row, «Dars vaqti», with the time in use and the same choices.
- **Server.** The existing preferences calls of the Telegram Mini App, the PWA and Android accept one `study_time` field and answer with the time in use. The streak moment carries the offer.
- **Same on Telegram Mini App, iPhone PWA and Android**, in Uzbek, Russian and Tajik.

## Capabilities

### New Capabilities

- `study-time`: the learner's own study time in the app — when it is offered, how strongly it is kept and where it can be changed.

### Modified Capabilities

None. The Smart Reminder order (fixed, habit, saved, 21:00) and its schedule rules stay as they are.

## Impact

- **Server:** new `app/services/study_time.py`; `course_moments.py` (the lesson's local time in the pending moment); `course_gamification_service.py` (the offer in the snapshot); `smart_reminder_preferences.py` (one journaled writer); `smart_reminder_policy_context.py` (the study-day reader is shared); `miniapp_preferences.py`, `pwa_auth.py`, `android_course.py`, `android_course_service.py` (the field). No migration, no new route.
- **Web:** `course-moments.js`, `course-v3.html`, the course catalogs.
- **Android:** the streak moment, the profile's study settings, the preferences request, strings.
- **Analytics:** one server event, `study_time_saved`; `moment_shown` says whether a time was offered.
- **Compatibility:** older clients ignore the offer and keep «Ertagacha!». Older servers never send it.
- **Not touched:** reminder consent, channels, quiet hours, cadence, payments, access, lessons, XP and streak.
