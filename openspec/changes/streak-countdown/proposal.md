# Proposal

## Why

A learner whose streak ends at midnight sees an ordinary line of text in the evening reminder and on the widget. The owner asked (2026-12-23) for what Duolingo's evening reminder does: a clock that really runs to midnight, with our own Panda and colours. The mock-up of the card and of the widgets was approved the same day («Maketni tasdiqlayman»), with the anxious face, the red inner panel, the card from 20:00 and the widgets' time in the last hour.

## What Changes

- **The reminder card (Android).** The evening study reminder of a learner whose streak ends tonight is drawn as a card: the time left to local midnight as its title, one line under it, the Panda on the right. The picture's light changes at 0, 10 and 20 minutes without a sound. It is the same reminder in the same place, never a second message.
- **The widgets' last hour (Android).** From 23:00 the running time stands in place of the line in the 2×1, the 4×2 and the square widget; the streak number and the five day marks stay.
- **One condition for both**, decided by the server and checked again on the phone: a streak above zero, no lesson today, no freeze in reserve, and a phone clock that agrees with the server.
- **A server switch**, off by default, first for the owner's id.
- **Two passive events** for the card: drawn, and tapped.

## Capabilities

### New Capabilities

- `streak-countdown`: the condition, the reminder card, its life in the shade, the switch and the measurement.

### Modified Capabilities

- `home-presence`: a new state `last_hour`, the frame key `countdown`, and one fixed minute (23:00) for a streak that ends tonight.

## Impact

- **Server:** `streak_countdown.py` (new), `home_presence.py`, `android_course_service.py`, `smart_reminder_messages.py`, `smart_reminder_android.py`, `android_events.py`, two settings. No migration, no new route.
- **Android:** `core/notify/StreakCountdown.kt`, `StreakCardViews.kt`, `StreakCardWorker.kt`, `StudyNotifications.kt`, `widget/LastHourViews.kt`, `HomePresence*.kt`, `HskAiSmartWidget.kt`, the refresh worker and coordinator; seven pictures drawn by `scripts/streak_countdown_art.mjs`.
- **An older Android app** ignores the new fields and shows what it shows today. A newer app with an older server never sees the switch open.
- **Web parity exception:** a system notification that runs a clock and a home screen widget are operating system capabilities. The PWA push and the Telegram message keep their text; nothing on the web shows the countdown.
- **Desktop** is frozen and untouched.

## Not Now

Its own sound, Xiaomi's island, the other faces, «repeat after an hour» and «last one at 23:00». None of them is made harder.
