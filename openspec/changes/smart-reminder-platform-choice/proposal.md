# Proposal

## Why

Since ALR-14 (b) an account with a working Telegram is always served there, even when the learner studies only in the Android app. That was right while phones could not be trusted with a reminder: production had never issued an Android grant, and a phone with a wrong clock refused every one (X8, fixed separately).

The owner decided on 2026-12-24 (D43) that the reminder belongs in the app the learner uses, with Telegram as the reserve. D03 (one a day), D06 (one place) and D07 (a second place only when the first certainly did not show it) stay as they are.

## What Changes

- The day's reminder goes to the first platform that applies: the one the learner locked; an Android app in use; an iPhone PWA with push opened within seven days; a working Telegram; and only when nothing else is left, an app unopened for long.
- An Android app is in use when notifications are allowed, the phone reported to the server within 36 hours, a person opened the app within seven days, and the build contains the X8 clock fix.
- When a phone never asks for its grant within 15 minutes (5 when less than 30 minutes are left before midnight), or reports that it could not show the reminder, the same day's job passes to Telegram. A phone that showed it, or took the grant and never answered, ends the day.
- The reviewed owner of an account does not move with the platform. Only the day's job does.
- A switch, closed by default: listed account IDs, then a percent. The owner opens every stage.

## Capabilities

### New Capabilities

- `smart-reminder-platform-choice`: which app gets the day's Smart study reminder, and when Telegram takes the day over.

### Modified Capabilities

None in a synced spec. For accounts the switch opens this replaces the "Telegram keeps a working path" rule of `smart-reminder-android-delivery`.

## Impact

- Backend: two new modules (`smart_reminder_platform.py`, `smart_reminder_reserve.py`) and guarded branches in the planner, destination, Android claim, admission, runtime, Telegram and open services. Three settings. No migration, no client change, no new text.
- Clients: Telegram Mini App and PWA pages are unchanged. Installed Android apps need no update for the server part, but only a build with the X8 fix can be chosen.
- Rollback: set the percent to 0 and empty the list. Jobs already given to a phone finish: the phone is refused and Telegram takes the day.
