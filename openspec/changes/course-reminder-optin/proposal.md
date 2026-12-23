# Proposal

## Why

Owner task 2026-12-23: the app should ask for the reminder permission and offer the home-screen widget at the moments, in the order and with the pauses that were observed in Duolingo, with our own Panda, words and colours. The owner approved the drawn screens E1–E15 the same day (`docs/learning-retention/opt-in-mockups` on the mock-up branch).

Today Android opens the system window by itself right after sign-in, and the iPhone app at the first tap. A learner who refuses there is never asked again, and hears no reason. The widget is offered every day until it is installed, which is too often and says nothing about why.

## What Changes

- **The server decides** when a screen may be shown, counts it once, and turns the reasons. The phone adds what only it knows: the permission, and whether a widget is installed.
- **Reminder permission:** a banner on the course home (E7), a reason at a lesson's end (E8 streak, E9 freeze, E10 league, E11 friend later), and a sheet on the course home (E12). One question in the onboarding (E1).
- **Widget offer, Android only:** the onboarding (E2), the first three streak days (E3–E5), learners without reminders (E6), a permanent place in Settings (E13).
- **No system window opens without a tap on our button.** The automatic windows and the daily widget offer stop where the feature is open.
- **A learner who turned reminders off in our settings is asked nothing** (Smart D14).
- **Flag `COURSE_REMINDER_OPTIN_ENABLED`, off.** `COURSE_REMINDER_OPTIN_ALLOWLIST` opens it for listed accounts.

## Capabilities

### New Capabilities

- `course-reminder-optin`: when the app may ask for the reminder permission and offer the widget, how it counts, and what it records.

### Modified Capabilities

None. Smart Reminder decides, schedules and sends exactly as before. The rule "the permission is asked once" (Smart D01) is replaced by D40 only for the ask itself, never for consent.

## Impact

- **Server:** new `app/services/course_optin.py`; one `optin` block on the PWA and Android course maps and lesson-completion answers; one `optin` field on the existing PWA and Android preferences calls. No migration, no new route.
- **Clients:** iPhone PWA and Android, in stages. The Telegram Mini App has no system permission and no widget: nothing is shown there and its preferences call refuses the field.
- **Analytics:** `optin_shown`, `optin_answered`, `optin_system_result`, `reminder_state_changed`, `widget_offer_shown`, `widget_offer_answered` (server-recorded) and `android_widget_removed`.
- **Compatibility:** the block is absent while the flag is off and for older clients; both keep today's behaviour.
- **Not touched:** reminder consent, channels, quiet hours and cadence, payments, access, lessons, XP and streak.
- **Waiting on other work:** the 2× XP reward (E4, E13) and the friend's reason (E11). Until they exist, no reward is promised and no friend is named.
