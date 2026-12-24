## RENAMED Requirements

- FROM: `### Requirement: Personal time, no fixed hours`
- TO: `### Requirement: Personal time and the evening's hours`

## MODIFIED Requirements

### Requirement: Neutral frame contract
The frame SHALL carry only stable keys: state, small and medium card, icon variant, action, whether a clock runs
to local midnight (`countdown`), and the recompute minute. It SHALL carry no platform resource id, intent, activity or account identifier. Every
client maps the keys to its own resources and SHALL pass the shared golden cases.

#### Scenario: Shared golden cases
- **WHEN** a client adapter projects the facts of each case in `home_presence_v1.json`
- **THEN** its frame equals the frozen frame, key for key

#### Scenario: Unknown key from a newer catalog
- **WHEN** a client meets a pose, line or icon key it does not know
- **THEN** it falls back to its default resource for that slot and never crashes

### Requirement: Presence state priority
The state SHALL be picked in this fixed order:
1. access: signed out, stale, foundation;
2. first lesson;
3. secured today: milestone, comeback, new streak, secured;
4. last hour: from 23:00 local time, for a streak that ends tonight while the countdown is open;
5. repair offer;
6. lesson paused, unless the learner is in a return band;
7. frozen yesterday, until 20:00 local time;
8. no streak, by return band;
9. otherwise the urgency: the stronger of the engine's step and the evening's hour.

#### Scenario: Secured today wins over the clock
- **WHEN** today is secured and the engine is in its late band
- **THEN** the state is in the secured family and no risk is shown

#### Scenario: Repair offer with a lost streak
- **WHEN** the streak is 0 and a Pro repair offer is open until today or later
- **THEN** the state is `repairable` and the line carries the streak that can be restored, also when a
  lesson was left open

#### Scenario: Freeze yesterday, risk tonight
- **WHEN** yesterday was kept by a freeze, today is not secured and it is 20:00 or later
- **THEN** the state is the urgency of that hour, and the calendar still marks yesterday as a freeze

#### Scenario: Open lesson after a long break
- **WHEN** a lesson was left open and the learner is in a return band
- **THEN** the state is `inactive_N`, and the tap opens the same lesson

#### Scenario: The last hour
- **WHEN** it is 23:00, the streak is 7, today is not secured, no freeze is in reserve and the countdown is
  open
- **THEN** the state is `last_hour`: the running time stands in place of the line, the number and the five
  days stay, and a lesson left open is what the tap returns to

#### Scenario: The last hour never breaks a rest
- **WHEN** the same learner has a rest or a quiet time tonight, or reminders are only switched off
- **THEN** a rest or a quiet time shows the ordinary state, and switched off reminders still show the last hour

### Requirement: Personal time and the evening's hours
Inside study time the engine's steps are 0.33, 0.66 and 0.85 of the span from the learner's own study
minute to midnight. For a streak above zero without a lesson today the look SHALL also have the evening's
own hours: `waiting` from 16:00, `evening` from 20:00, `late` from 22:00 and `final` (or the running clock)
from 23:00. The stronger of the two SHALL be drawn, so a personal time can start a step earlier and never
later, and a day SHALL never step back. In a rest or a quiet time no hour SHALL raise the look, and without
a streak nothing changes. The hours belong to the look of the widgets and the icon alone: when a reminder
is sent stays the personal rule (D04, D15). The recompute minute SHALL include 960, 1200, 1320 and 1380 and
both ends of the quiet time while they can change the look.

#### Scenario: The starts of the four steps
- **WHEN** a learner with a streak has no lesson today
- **THEN** waiting, evening, late and the last hour start at these times

| Study time | Waiting | Evening | Late | Last hour |
|---|---|---|---|---|
| 09:00 | 09:00 | 13:57 | 18:54 | 21:45 |
| 14:00 | 14:00 | 17:18 | 20:36 | 22:30 |
| 18:00 | 16:00 | 19:59 | 21:58 | 23:00 |
| 21:00, or unknown | 16:00 | 20:00 | 22:00 | 23:00 |

#### Scenario: A quiet evening
- **WHEN** the learner's quiet time is 22:00–07:00 and it is 22:00
- **THEN** the look is calm until the quiet time ends

#### Scenario: No streak
- **WHEN** the streak is 0 at 21:00
- **THEN** no hour changes the look, and the recompute minute is empty

### Requirement: No false risk or praise on unknown state
A signed-out or foundation learner, or one whose snapshot belongs to another account, another time zone or
a day more than seven days ago, SHALL get no streak count, no flame, no risk icon and no praise. Such a
snapshot SHALL show the offline card. A failed request, a busy server or an answer that is merely hours old
SHALL NOT clear the count: only the account's own refusal, a revoked key, an unreadable answer or a changed
time zone does.

#### Scenario: Account switch
- **WHEN** the stored snapshot's binding does not match the signed-in account
- **THEN** the frame is `signed_out` or `offline` with no count, and the icon is `default`

#### Scenario: Day not yet secured
- **WHEN** nothing the server told says that today's lesson is done
- **THEN** today's calendar day is shown as not studied

#### Scenario: Three hours without the internet
- **WHEN** the hourly refresh fails from 12:00 to 15:00
- **THEN** the number and the look of the card stay

#### Scenario: A finished day after the access proof ended
- **WHEN** today's lesson is done and the server's access proof of fifteen minutes has ended
- **THEN** the card stays in the secured family until local midnight, and the streak calendar alone is enough
  for it

### Requirement: Five-day calendar
The 4×2 card SHALL show today and the four previous local days, oldest first. Each day SHALL be
studied, freeze, repair or none, from the server ledger, or counted by the rule of the day without a
network. A freeze or repair day SHALL never be drawn as studied. A break SHALL never be filled.

#### Scenario: Freeze day
- **WHEN** yesterday was covered by a streak freeze
- **THEN** yesterday shows the freeze mark, and the state is `frozen` until today is secured or until 20:00

#### Scenario: Week start crossing
- **WHEN** the five days cross Monday
- **THEN** each weekday label follows the day's own date and the order stays oldest first

### Requirement: Event-driven refresh
Clients SHALL redraw on a snapshot change, a learner action, the next recompute minute, the local
midnight, boot, app update, time change, a device language change and widget placement. They SHALL
NOT poll every minute. On Android 23:00 and midnight SHALL also have an inexact alarm that works in deep
sleep; no permission for exact alarms SHALL be asked. A running clock SHALL leave the widgets before it
counts below zero: the last redraw starts just before midnight, and a phone in deep sleep runs no clock.

#### Scenario: Midnight
- **WHEN** the local date changes
- **THEN** the cards are redrawn at once by the rule of the day without a network, without yesterday's praise
  or risk
- **AND** one refresh, spread over the first 45 minutes, brings the server's own frame when there is a
  network

#### Scenario: Midnight on a sleeping phone
- **WHEN** the screen goes dark at 23:37 with the clock running and is lit at 00:02
- **THEN** no widget shows a time below zero, and between those hours the evening's last look with the streak
  number stands in place of the clock

#### Scenario: Back online
- **WHEN** the cards of a linked account are drawn from an answer of another day or older than two hours, and
  a network returns
- **THEN** one refresh runs without waiting for the hourly job, and a failing server is not asked in a loop

#### Scenario: Device language change
- **WHEN** the device language changes while the cards are placed
- **THEN** the cards are redrawn at once, without a network call and without moving any schedule

## ADDED Requirements

### Requirement: A new day without a network
After local midnight the client SHALL carry the last answer over by the server's own rule
(`home_presence.roll`): the missed days are the ones after the last lesson. When the freezes in reserve cover
all of them the streak SHALL stay, with a smaller reserve and those days marked as freezes; otherwise the
number SHALL go. An answer older than seven days SHALL show the offline card.

#### Scenario: Studied yesterday
- **WHEN** the lesson of the 22nd was done and it is 00:00 of the 23rd without a network
- **THEN** the same number is shown with a calm look

#### Scenario: A freeze covers the night
- **WHEN** no lesson was done on the 22nd, one freeze is in reserve and it is 00:01 of the 23rd
- **THEN** the same number is shown with the frozen look

### Requirement: A counted day is only a view
A day carried over without a network SHALL never be stored or sent, and the next answer SHALL replace it. The
client SHALL never say by itself that a streak was lost, because a lesson on another device is not known to
it. The running clock SHALL never start from a counted day.

#### Scenario: Nothing covers the night
- **WHEN** no lesson was done on the 22nd and no freeze is in reserve
- **THEN** the card is `start` without a number, and `streak_broken` appears only with the server's answer

### Requirement: The learner's time is the server's
The day, the hours, midnight and the running clock SHALL be counted from the server's time, heard with every
answer (`home_presence.server_time_ms`) and carried on by the phone's time since boot. The phone's own clock
SHALL play no part while the phone stays on. The time zone is the phone's, unless the server names another (`learner-zone`).

#### Scenario: A phone clock twenty minutes wrong
- **WHEN** the phone's clock is 5 or 20 minutes ahead or behind
- **THEN** the number, the steps, midnight and the running clock are the same as on a phone with the right clock

### Requirement: A restart keeps the hour
After a restart, until the next answer, the client SHALL use the phone's clock without its last known error.
When that clock was moved meanwhile, only the running clock SHALL be hidden.

#### Scenario: A clock moved after a restart
- **WHEN** the phone was restarted without a network and its clock was then moved by hand
- **THEN** the number and the look stay and no running time is shown until the server answers
