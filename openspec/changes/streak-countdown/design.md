# Design

## One condition, asked twice

The server opens the clock (`open_tonight`): the switch, the learner's id and no rest or quiet time tonight. It travels as `home_presence.countdown` on the course map and as `countdown` + `streak` on the reminder's message. The phone then asks `StreakCountdown.tonight` (Android) with the same facts the widgets read: streak, freezes, today's lesson and the clock. The Python reference (`ends_tonight`) and the Kotlin copy are held together by the shared golden cases.

The reminder being off closes the card but not the widget: the widget is silent and stands where the learner put it. A rest or quiet time closes both.

## Why the last hour does not use the personal context

The widget's personal context lives about fifteen minutes (it ends with the access token), so at 23:00 it has usually expired. The last hour therefore stands on the snapshot (two hours) and on the server's switch, and quiet time is already decided inside that switch.

A failed refresh normally clears the snapshot. Without a network, in the evening and only while the countdown runs, it is kept until the same two hours are over: midnight comes offline too. The ordinary offline card is unchanged.

## The clock

- The system runs it (`Chronometer`, counting down to a moment since boot), so the app does not wake for a second.
- The end is the local midnight of the learner's day. A redraw keeps the end it had when the difference is under 1.5 seconds, so the digits never jump.
- The snapshot remembers how far the phone's clock was from the server's and the time since boot at that answer. More than two minutes of either difference means no time is shown at all.

## The card's life

Its state lives inside the notification (day, start, light, end), so a dismissed reminder takes it along and nothing can bring it back. Every redraw reads the shade first.

| Moment | What happens |
|---|---|
| Reminder due at 20:00 or later | It is posted as the card at once |
| Reminder due earlier | The ordinary reminder; if it still stands at 20:00 it turns into the card without a sound |
| 10 and 20 minutes later | The picture's light changes, without a sound |
| Every half hour after that | One look at the day, for a lesson done on another device |
| A lesson done here or elsewhere, sign-out, reminders switched off | The card leaves |
| A freeze bought, or the switch closed | The ordinary reminder stands in its place |
| Local midnight | The system takes it away (`setTimeoutAfter`) |

It keeps the reminder's number (4201), channel, sound and tap. If the card cannot be drawn on the phone, the ordinary reminder is posted.

`FLAG_NO_CLEAR` protects the card of a streak of a week and more from «Clear all» on Android 13 and newer, where a single swipe still removes it: not on Samsung after Android 14 and never on Tecno, Infinix and Itel. It is never an ongoing notification.

## Midnight without an exact alarm

A clock in a widget does not stop at zero, and Android may run a delayed job late by up to three quarters of its delay. So the boundary job comes nearer in steps of four sevenths, and the last one waits inside the worker for at most three minutes. The steps before it draw nothing: the personal context may have expired by then, and a redraw would turn an urgent look into a neutral one. No exact alarm permission is asked. In deep sleep Android can still hold a job back; the screen is off then, and the job runs when the phone wakes. The card's own timeout redraws the widgets as well.

## Pictures

Blur and a rim of light cannot be a VectorDrawable, and neither a notification nor a launcher runs the Compose rig, so the worried Panda is painted once by `scripts/streak_countdown_art.mjs` on the canonical proportions. `--check` in CI proves the pictures and the source belong together. No text and no number is inside a picture.

## Older frames of the approved mock-up

The 2×1 and 4×2 layouts the owner approved before stay untouched: the last hour has layouts of its own.
