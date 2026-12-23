## ADDED Requirements

### Requirement: The server decides when an ask or an offer may be shown

While the feature is open for a learner, the PWA and Android course maps and lesson completions SHALL carry an `optin` block. A client SHALL show a reminder ask only when the phone does not allow notifications, and a widget offer only when none of the app's widgets is installed. While the feature is closed the block SHALL be absent and every client SHALL behave as before.

#### Scenario: The flag is off

- **WHEN** `COURSE_REMINDER_OPTIN_ENABLED` is off and the account is not listed
- **THEN** no map, completion or preferences answer carries `optin`, and a report records nothing

#### Scenario: Telegram Mini App

- **WHEN** a learner opens the Mini App or finishes a lesson in it
- **THEN** nothing is asked or offered, and a report is refused

#### Scenario: The learner turned reminders off

- **WHEN** the account's reminders, or this Android phone's reminders, were turned off by the learner in our settings
- **THEN** no ask and no offer is sent

### Requirement: The system window opens only from our button

A client SHALL read the permission from the system at every opening. The system window SHALL open only from the learner's tap on an ask. Where it cannot open any more, the same button SHALL open the phone's notification settings on Android and show the two steps on the installed iPhone app. While the feature is open the older automatic windows SHALL stay closed.

#### Scenario: Refused once

- **WHEN** the learner refused the system window and taps «Yoqish» on the banner
- **THEN** Android opens the app's notification settings, and the iPhone app shows the way there

#### Scenario: Allowed in the settings

- **WHEN** the learner comes back from the settings with notifications allowed
- **THEN** reminders are on and every ask is gone

#### Scenario: Only the reminder channel is muted

- **WHEN** the app may post on Android but its reminder channel is off
- **THEN** the phone counts as not allowing reminders, and the button opens that channel

### Requirement: Two screens among the onboarding questions

While the feature is open, the onboarding SHALL ask for the reminder permission once, after the daily minutes and before the focus, and on Android then offer the home-screen widget. The other pages, their order and their texts SHALL NOT change. Each screen SHALL be shown only where the phone can open the system's own window, SHALL have one button, and SHALL let the questions go on after any answer. An answered screen SHALL NOT return in the same onboarding. What was answered before sign-in SHALL be told to the account that follows.

#### Scenario: The learner refuses the reminder

- **WHEN** the learner taps «Eslatib tur» and refuses in the system window
- **THEN** Android goes on to the widget and the iPhone app to the focus

#### Scenario: The launcher's sheet is closed

- **WHEN** the learner closes the launcher's sheet without adding the widget
- **THEN** the focus question follows, and the older widget window does not come that day

#### Scenario: Nothing to ask

- **WHEN** notifications are already allowed and one of the app's widgets is installed
- **THEN** the focus follows the daily minutes as before

#### Scenario: A phone that blocks the request

- **WHEN** a Xiaomi phone drops the widget request because of its own permission
- **THEN** the screen says so, opens that permission from the button, and also lets the learner go on

### Requirement: The course banner

The banner SHALL be allowed only for an account older than 48 hours, at most once a local day for the first seven viewings and once in seven days after them. A viewing SHALL last 60 minutes and count once. Closing it SHALL hide it for one hour.

#### Scenario: Two days old

- **WHEN** the account is exactly 48 hours old
- **THEN** the banner is not allowed, and one minute later it is

#### Scenario: Eighth viewing

- **WHEN** the banner was shown on seven days
- **THEN** it is allowed again on the seventh day after the last one, not on the sixth

### Requirement: One reason at a lesson's end

An ask at a lesson's end SHALL NOT come on the day the account was opened, nor after the learner's very first lesson. Reasons SHALL turn in the order friend, freeze, streak, league, skipping those that do not fit; each SHALL be shown at most twice and all together at most eight times, two days apart for the first four, then seven, and from the sixth fourteen days apart.

#### Scenario: Three reasons

- **WHEN** a learner with a freeze and a league place studies every day without the permission
- **THEN** the asks come on days 2, 4, 6, 8, 15 and 22 of the account and then stop

### Requirement: The sheet

The sheet SHALL come more than five days after the last one and at least three days after the onboarding and the last lesson-end ask. «Kerak emas» SHALL end it for good; closing it another way SHALL NOT.

#### Scenario: Tap outside

- **WHEN** the learner taps outside the sheet
- **THEN** it may come again after five days

### Requirement: The widget offer

At a lesson's end on Android the first fitting offer SHALL be sent: streak day one, two or three; the reward, once its mechanism exists; or, for a phone without reminders and on a day without an ask, the quiet offer. The very first lesson SHALL end without an offer.

#### Scenario: Second lesson of the first day

- **WHEN** a new learner finishes the second lesson of the day
- **THEN** the day-one offer is sent, and the same day's third lesson brings none

#### Scenario: No reward mechanism

- **WHEN** the streak is eight days or more
- **THEN** no reward is offered or promised

### Requirement: A screen counts once

Every decision SHALL carry its number, and only a report of the next number SHALL count. A repeated, late or second-phone report SHALL change neither the counts nor the events. The counts SHALL belong to the account and channel.

#### Scenario: Reinstall

- **WHEN** the learner reinstalls the app
- **THEN** the counts go on from where they were

### Requirement: A decision never costs a lesson

A failing decision SHALL leave the block out and report a bounded monitoring code. The map or the finished lesson SHALL be answered and saved as usual.

#### Scenario: Damaged state

- **WHEN** the decision fails while a lesson is being completed
- **THEN** the completion is saved and answered without `optin`
