# Design

## Context

`_personal_time` in `smart_reminder_policy.py` already ranks four sources: fixed (`manual_locked`), habit (two study days in one 60-minute window), saved (`legacy_time_local`) and the 21:00 default. The app only lacked a way to fill the first and the third.

## Where the question lives

| Place | Verdict |
| --- | --- |
| Onboarding | Rejected: longer, and the learner has no experience to answer from. |
| Before a lesson | Rejected: never before a lesson (moments rule). |
| A separate screen or card after the lesson | Rejected: one more step, and at most one moment per lesson end. |
| The reminder permission dialog | Rejected: Android only, and it mixes consent with a plan. |
| **The first-day streak screen's own button** | Chosen: the learner already presses it, it already says «see you tomorrow», and the answer is known from the lesson just finished. |
| Settings, «O'qish» | Chosen as the permanent place to change it. |

One ready answer on the main button, the choice one tap away. Four times cover a day (08:00, 13:00, 19:00, 22:00); an own time covers the rest.

## Decisions

- **Offer only when the time is unknown.** The offer is sent with a pending `ignite` moment when the account's time source is `default`, reminders are not turned off by the learner and the Smart runtime is on. A fixed, learned or saved time is never asked about again.
- **The time is the award's local time, rounded down to ten minutes**, stored in the pending moment, so the screen shows the same time on every device and later the same day. Between 00:00 and 04:00 «tomorrow at 00:30» would mislead, so the offer has no time: the button stays «Ertagacha!», saves nothing, and «Boshqa vaqt» is still there.
- **Soft save writes `legacy_time_local`.** It is the existing "saved" level: used from tomorrow, replaced by the habit. It never overwrites a fixed or an already saved time, so a late or repeated request changes nothing.
- **A pick is `manual_locked`.** The learner said it in so many words; the habit does not move it. «Panda o'zi topsin» is `auto`.
- **The device's zone goes with the time.** An explicit time is a clock on this phone, so its IANA zone is saved with it. «Panda o'zi topsin» changes no zone.
- **One field on the existing preferences calls**, not a new route: `study_time: {mode, time, timezone}` with mode `keep` (soft), `fixed`, `auto` or `show` (read only). Those calls already verify the owner on all three transports. The write goes through `SmartReminderPreferencesService`: the user lock, account checks, revision, receipt and backfill are the same as for any other time change. It changes no consent.
- **No client revision.** The learner's last explicit choice wins; the server reads the revision under the same lock.
- **A Telegram write needs fresh signed data** (24 hours), as the Smart preferences endpoint requires.
- **Settings read the time in use on opening the sheet** (`show`), because the habit is computed from study days and does not belong in every map load. The row keeps its height and shows the value when it arrives.
- **The soft save is its own request**, apart from the moment's report. The server refuses a request as a whole, so an unknown phone zone would otherwise also lose the report.
- **The home cards hear about it at once.** The Android widgets count the day from the same time, so a change the server confirmed asks for one widget refresh, and only when a widget or a following icon exists. The web needs nothing: it draws no card.
- **Android has no «O'qish» sheet.** Its Settings show the study group on the first page, so the row stands there, before the daily goal.
- **The goal question keeps its place.** When the streak goal is still to be chosen, the button saves the time and then opens the goal step, as «Ertagacha!» does today.

## Alternatives

- *Lock the offered time.* Rejected: one evening is not a routine; a wrong lock would silence the habit rule.
- *Ask for a time only in Settings.* Rejected: few learners open it, and never on day one.
- *A new endpoint per transport.* Rejected: three more routes for the same owner checks.

## Risks

- **The first study time may be unusual.** The habit replaces it after two similar days, and a fixed time is one tap away.
- **Late evening times.** The learner sees and accepts the time; quiet hours still apply when set.
- **Small phones.** The extra line pushed the button off a 320×568 screen in the drawing; the lit screen is made compact there and a browser test measures it.
