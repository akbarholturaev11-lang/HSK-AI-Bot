# Proposal

## Why

Smart study reminders choose their copy from four situations (D33) and always open the next lesson. A learner whose spaced-repetition words are due gets the same generic "your lesson is waiting" text, although the most useful thing to do that day is a short review, and Practice already serves due words first (`CourseWordMasteryService.select`, up to four due reviews per drill). The Master Plan lists `due_review` as reminder intent 5 (§4.1) but nothing implements it. The owner chose on 2026-12-13 (D34) to name the number of due words and open Practice on Telegram, iPhone PWA and Android. This is ALR-04 in the [adaptive learning and retention catalog](../../../docs/learning-retention/ADAPTIVE_LEARNING_RETENTION_CONTEXT.md).

The [motivational messages change](../smart-reminder-motivational-messages/tasks.md) owns the D33 situations and the copy library; this change adds one situation and its destination on top of it, without changing D31–D33 cadence, rotation or Admin custom text.

## What Changes

- A `review` situation: only where `daily` would apply, and only when at least three words are due on the learner's local day (any skill, distinct words, from `course_word_mastery`). `streak`, `comeback` and `long_break` are unchanged.
- Six UZ/RU/TJ variants `smart.msg.review.v<n>` with a `{words}` count, plural-safe, rotated like the others; a Telegram button "Review words".
- The reminder opens Practice: Telegram Mini App `tab=mashq` without a lesson; the iPhone PWA push carries an allowlisted URL that the service worker opens; Android opens `hskai://practice`. Admin custom text keeps the lesson destination.
- Android declares the Practice target in the claim (`practice_target`); without it the server never chooses `review` for that device, so older APKs never promise a review they cannot open.
- Outcome uses the existing verified study after attempt, which already counts practice completions.

## Capabilities

### New Capabilities

- `smart-reminder-due-review`: due-review situation, copy and Practice destination for Smart study reminders.

### Modified Capabilities

None.

## Impact

- Backend: `smart_reminder_messages.py`, `smart_reminder_telegram_content.py`, `smart_reminder_pwa.py`, `smart_reminder_android.py`, notification catalogs.
- iPhone PWA: `iphone-pwa-sw.js` opens an allowlisted payload URL (asset token rules apply).
- Android: claim field and notification destination (`AndroidSmartReminderApi.kt`, `StudyNotifications.kt`, `WidgetIntents`); release only on owner request (D28).
- Telegram Mini App: no code change (`tab=mashq` exists).
- Rollback: revert the server change; stored `review` keys then fall back to the default text, and the PWA/Android clients keep opening the lesson for any other situation.
