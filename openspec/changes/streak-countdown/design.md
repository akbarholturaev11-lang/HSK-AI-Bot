# Design

## One condition, asked twice

The server opens the clock (`open_tonight`): the switch, the learner's id and no rest or quiet time tonight. It travels as `home_presence.countdown` on the course map and as `countdown` + `streak` on the reminder's message. The phone then asks `StreakCountdown.tonight` (Android) with the same facts the widgets read: streak, freezes, today's lesson and the clock. The Python reference (`ends_tonight`) and the Kotlin copy are held together by the shared golden cases.

The reminder being off closes the card but not the widget: the widget is silent and stands where the learner put it. A rest or quiet time closes both.

The card's facts come with the reminder: `streak_to_save` takes the days already missed off the reserve, as the widgets' own answer does. What the text speaks of plays no part, so a one-day streak keeps its text (D33) and still gets the card.

## The day's facts outlive the access proof

The widget's personal context ends with the access token, about fifteen minutes after the answer. That moment is the end of the proof, not of the facts: the study time, the rest and today's result stay true until local midnight. So the phone keeps them for the day and answers after the proof by the server's own rule (`WidgetPersonalContext.phaseAt`). Nothing is opened by that: every tap asks the server again.

The rest and the quiet hours travel beside the context as `home_presence.rest`, because a context that has ended cannot tell a quiet hour from an unknown one.

A failed refresh leaves the answer where it is. Only the account's own refusal (`smart_account_*`), a revoked key, an unreadable answer or a changed time zone clears it. The running clock alone still asks for an answer of the last two hours: a lesson on another device must not leave a clock running.

## A new day without a network

`home_presence.roll` (Python) and `WidgetSession.on` (Kotlin) carry an answer over midnight by the rule the server itself uses for the streak (`course_streak_freeze`). A test compares the reference with the server's own functions for 648 nights; the shared `rolls` cases tie the Kotlin copy to it.

It is only a view. What it cannot know is a lesson on another device, so an uncovered streak loses its number without a word about a loss, and only the server says «uzildi».

## The evening's hours

The owner chose Duolingo's hours for a learner with a streak: 16:00, 20:00, 22:00 and 23:00 (2026-12-24). They are a floor under the personal steps, never a ceiling, so nobody's look gets calmer and a day never steps back. They belong to the look alone: the reminder keeps its personal time.

## The clock

- The system runs it (`Chronometer`, counting down to a moment since boot), so the app does not wake for a second.
- The end is the local midnight of the learner's day. A redraw keeps the end it had when the difference is under 1.5 seconds, so the digits never jump.
- The time is the server's. Every answer brings its moment; the phone keeps it with its own time since boot, which nobody can move (`ServerClock`). Half of the request's wait is added, so the error is half a wait at most.
- A restart ends that count. Until the next answer the phone's clock is used without its last known error. If the phone then says that its clock was changed, or the two counts part by a minute, the hour is a guess: the widgets keep their number and look, and only the running time is hidden.
- A phone that wakes with a dead clock stays at the last moment the server is known to have reached.
- The time zone is the phone's own, unless the server finds it wrong by whole hours (`learner-zone`).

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

A clock in a widget does not stop at zero, and Android may run a delayed job late by up to three quarters of its delay. So the boundary job comes nearer in steps of four sevenths, and the last one waits inside the worker for at most three minutes. The steps before it draw nothing, because nothing changes at them. No exact alarm permission is asked. The last redraw starts two seconds before midnight and already draws the new day: a home screen shows it a second or so later, and the clock says 00:00 until a full second after midnight.

In deep sleep Android holds every job back, so 23:00 and midnight also have one `setAndAllowWhileIdle` alarm: it works in that sleep and needs no permission, but it may come late by three quarters of its wait, an hour at most, and since Android 12 it comes to a sleeping phone at that very last moment. For a look that is harmless. For a running clock it is not, so while one runs the alarm comes nearer in steps, and even its latest ring leaves ten minutes, or a quarter of what is left. A ring that finds the phone in deep sleep puts the clock away: nobody looks at it, and the evening's last look with the number stays. The job it leaves behind waits for the phone to wake and brings the clock back.

The square widget is drawn by Glance, and Glance's own update is a job too. With a dark screen the widget is therefore drawn directly. The card's own timeout redraws the widgets as well.

What is left: an Android before 12 wakes a sleeping phone for one app at most every nine minutes, so a phone that falls into deep sleep in the evening's last minutes can still be lit with a clock below zero for the moment until the waiting jobs run.

## Pictures

Blur and a rim of light cannot be a VectorDrawable, and neither a notification nor a launcher runs the Compose rig, so the worried Panda is painted once by `scripts/streak_countdown_art.mjs` on the canonical proportions. `--check` in CI proves the pictures and the source belong together. No text and no number is inside a picture.

## Older frames of the approved mock-up

The 2×1 and 4×2 layouts the owner approved before stay untouched: the last hour has layouts of its own.
