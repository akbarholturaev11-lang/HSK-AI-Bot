# Smart platform choice (D43)

Owner decision D43, 2026-12-24. The decision and its status live in the
[Master Plan](SMART_REMINDER_MASTER_PLAN.md); this page is the component
contract and the opening guide. Change: `openspec/changes/smart-reminder-platform-choice`.

**Status: closed.** No account is listed and the percent is 0, so nothing in
production changes until the owner opens a stage.

## Which app gets the day

One reminder a day (D03) in one place (D06). The first line that applies wins:

1. The platform the learner locked themself. Only there; no other is tried.
2. An Android app in use.
3. An iPhone PWA with push on, opened within seven days.
4. A working Telegram.
5. Nothing else is left: an app unopened for long will do.

An Android app is **in use** when all four hold:

- notifications and the reminder channel are allowed;
- the phone reported it to the server within 36 hours;
- a person opened the app, or finished a lesson in it, within seven days;
- the build contains the X8 clock fix (`SMART_REMINDER_PLATFORM_MIN_ANDROID`).

Of several phones in use the existing D06 order decides: more finished lessons,
then the latest one.

`desktop_devices.last_seen_at` is never the evidence: the hourly background
request moves it while the app stays closed.

## When Telegram takes the day over

| What the server knows | What happens |
| --- | --- |
| The phone did not ask for its grant in 15 minutes | Telegram |
| The same, with less than 30 minutes to midnight | Telegram after 5 minutes |
| The phone took the grant and reported it could not show the reminder | Telegram at the next tick |
| The phone reported it posted the reminder | Nothing, the day is done |
| The phone took the grant and never answered | Nothing: it may be on the screen |
| A lesson was finished meanwhile | Nothing |

A phone that wakes after the hand-over is refused. Only an account whose
reviewed owner is Telegram has a reserve.

## Settings

| Setting | Default | Meaning |
| --- | --- | --- |
| `SMART_REMINDER_PLATFORM_CHOICE_USER_IDS` | empty | Account IDs opened first, comma-separated |
| `SMART_REMINDER_PLATFORM_CHOICE_PERCENT` | `0` | Share of all accounts; a larger one keeps the earlier accounts |
| `SMART_REMINDER_PLATFORM_MIN_ANDROID` | `1.7.38` | First version with the X8 fix; older phones stay on Telegram |

The percent is taken over all accounts. Learners with one platform see no
difference, so in effect it is that share of the learners with several.

## Opening, only on the owner's separate word

0. X8 is merged and its Android release is out. Check that
   `SMART_REMINDER_PLATFORM_MIN_ANDROID` is the real version of that release:
   the default is a guess made before it existed.
1. The owner's own account ID. Check on real phones: app in use, phone off,
   notifications off, a wrong clock.
2. Percent `10`. After a week compare with the others:
   `scripts/smart_platform_choice_report.sql` (read-only) gives the share
   shown, the share who studied after it that day, and how often the reserve
   worked.
3. Percent `100`.

To go back, set the percent to `0` and empty the list. A job already given to
a phone is not lost: the phone is refused and Telegram takes the day.

## In the ledger

- Reserve after silence: a `cancelled` Android attempt with the reason
  `android_silent_reserve`, never started, and the Telegram attempt beside it.
- Reserve after a refusal: the phone's `confirmed_not_displayed` attempt and the
  Telegram attempt beside it. In Smart analytics such a day has both a
  `cancelled` fact (`client_declined_before_post`) and a `provider_accepted` one.

## Not known yet

- How many accounts have both a working Telegram and an Android app in use.
- How reliably real Android phones wake in 15 minutes. Xiaomi, Samsung and Tecno
  are known to limit closed apps; none was seen on a phone for this change.
