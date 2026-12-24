# Design

## The owner row stays, the job moves

`smart_reminder_routing.state` says who reviewed the account and fences the phones against posting on their own. Moving it (`hold` → review) cancels the day's ready job, so an ownership that followed the platform would lose days and jump back and forth.

The row therefore stays with Telegram (or with the PWA for an account without Telegram). The planner chooses the platform once, when the day is planned, and binds only that day's job. A one-day reserve changes nothing for tomorrow. An app unopened for seven days, or notifications switched off, sends the next planned day to Telegram.

## Who may claim

Before D43 a phone could claim only under a native (`held`) owner. For an opened account a phone may also claim a job that names it under a reviewed Telegram or PWA owner. That review already fences every active phone against posting by itself, and the claiming phone still needs its own fresh report. So a second phone in a drawer does not silence the one in use. Every other claim check is unchanged.

## "Opened by a person"

`desktop_devices.last_seen_at` is not used: the hourly background request moves it while the app stays closed. The evidence is `android_app_opened` (written once per device and UTC day by the foreground app) or a lesson finished in the Android app. For the PWA it is the course map event `pwa-course-v3:miniapp-opened:`. Whole UTC days are counted, so someone who came back later on the seventh day is kept and the eighth day is always out.

## The reserve

The server knows that a phone showed nothing in exactly two cases, because a phone shows a reminder only with a grant:

1. no grant was ever issued and the wait is over;
2. the phone took the grant and reported `client_declined_before_post`.

`SmartReminderReserveService` moves the job under the same account and job locks a claim takes, and re-checks everything a planned Telegram send checks (lesson done, OFF, quiet hours, admin switch). It keeps the job row and its day. In the silent case it also spends the phone's single attempt key with a `cancelled` attempt, so no later grant is possible and the count of reserves stays in the ledger. The Telegram send that follows is the existing claim and send.

Two server processes meet on the job lock; the second finds a Telegram job and does nothing. A phone that asks at the same moment meets the same lock: either it gets the grant, or the reserve does.

## An app update during the day

The review names the installed builds. An update makes it stale until the rotation reaches the account, hours later, and then both the phone and the reserve would be refused. For an opened account the runtime renews the review for due work out of turn.

## Zones

A phone shows a reminder only in its own zone. An account whose zone the server guessed from an offset (`Etc/GMT-5`) could never use its phone. For opened accounts without a planned job admission takes the phone's own zone when exactly one is reported and the clock reads the same now. The reminder's time does not change.

## Known limits

- A reminder due after 23:55 has no time left for a reserve.
- Quiet hours that begin during the wait win: nothing is sent.
- Notifications switched off during the day cancel that day's job as before; Telegram starts the next day (the owner's case 6).
- An Android-only account has no reserve and works as before.
- Whether Xiaomi, Samsung and Tecno wake a closed app in 15 minutes has not been seen on a phone. The reserve covers it; its count shows how often it is needed.
