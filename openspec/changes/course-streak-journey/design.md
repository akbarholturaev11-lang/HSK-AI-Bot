# Design

**One switch for all four parts.** They are one story to the learner, and a goal of 75 days that only one of the apps knows would be lost on the other. `is_open` is asked once per award and once per map; closed, no new code runs.

**The lost streak stays a fact, the counter is new.** `record_break` already kept the previous streak and its last day for the Pro repair. `open_earnback` adds `{lost, last, start, until, need, done, days}` next to it. Every day with an award belongs to the restored streak, but only a lesson counts towards the three, so Practice neither fills the counter nor breaks the run. When the third lesson comes, the streak is `lost + studied days`, the missed days become `earnback` days of the calendar, and `run_start` goes back to the old start. A Pro repair closes the counter, a second break of 3 days or more replaces it, and after the last day it disappears without a message.

**A goal passed on the way back is paid once.** The bonus keeps its ledger key (`goal:day`), and `goal_bonus` looks at the whole step from the lost streak to the restored one, so 12 → 15 pays the goal of 14.

**Ten minutes by the server's clock.** The first lesson after the pause stores `boost_until`. The second half of the XP is a ledger row of its own (`comeback_boost`, one for each lesson), never multiplied with tomorrow's 2× of Quests. Clients get `seconds_left` and `until_ms`: a page counts the seconds from the moment it got them, a map saved on the phone is checked against the end.

**The same day never opens two things.** On the day of a return the recap and the year in review wait behind their badge.

**The order at the end of a lesson.** Result, then the day's own moment (ignition, goal, freeze), then the way back. On a second lesson of the same day only the way back is left. "Later" goes to the course without the next part's sheet.

**What is taken from the reference and what is not.** Measured from the owner's reference app: the rise of 880 ms with a pulse that begins at 290 ms, the strike and the sparks at 840, 1,232 and 1,566 ms after it, the ticks of the returned days at 780, 942 and 1,034 ms, the pop of a day in 630 ms. The sounds are made from our own rows in the five tones of the Chinese scale; no sound, picture, animation file or line of the reference is in the repository.

**Rollback.** Turn the switch off: open counters are ignored, a goal above 50 stays in the profile and is simply not reached before its day, and both apps show the earlier screens. The migration need not be undone.
