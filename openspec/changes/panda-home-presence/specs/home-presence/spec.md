## Purpose

Home presence projects one learner state onto the home-screen streak widgets, the launcher icon and the
tap that returns the learner to the lesson, through one platform-neutral contract shared by every client.

## ADDED Requirements

### Requirement: One learner state for every home surface
Both widget sizes, the launcher icon and the tap SHALL be derived from one frame, computed from the
same widget engine state and the same server snapshot. No client SHALL compute a second streak, risk or
study-time state for these surfaces.

#### Scenario: Two widgets and the icon agree
- **WHEN** a 2×1 widget, a 4×2 widget and a dynamic icon are present and the snapshot changes
- **THEN** all three show the same presence state, and the icon variant is the frame's icon

#### Scenario: Two widgets of one size
- **WHEN** two 4×2 widgets are placed
- **THEN** both render the same frame, including the same pick from the state's look pool

### Requirement: One day never repeats a look
Along the clock path of an unfinished day (`calm`, `waiting`, `evening`, `late`, `final`) the pick
SHALL skip a look whose pose or line an earlier state of the same day already showed. The rule SHALL
be a pure function of install key, local date and state, so it needs no stored history of earlier
draws and every client reaches the same index.

#### Scenario: Evening closes in
- **WHEN** one learner's day moves from `waiting` to `evening`, `late` and `final`
- **THEN** each step shows a panda pose and a line that no earlier step of that day showed

#### Scenario: Shared day-path table
- **WHEN** a client picks the looks for each install and day in the golden `day_path` table
- **THEN** every index equals the frozen one

### Requirement: Neutral frame contract
The frame SHALL carry only stable keys: state, small and medium card, icon variant, action and
recompute minute. It SHALL carry no platform resource id, intent, activity or account identifier. Every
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
4. repair offer;
5. lesson paused, unless the learner is in a return band;
6. frozen yesterday, until the engine's evening step;
7. no streak, by return band;
8. otherwise the engine urgency.

#### Scenario: Secured today wins over the clock
- **WHEN** today is secured and the engine is in its late band
- **THEN** the state is in the secured family and no risk is shown

#### Scenario: Repair offer with a lost streak
- **WHEN** the streak is 0 and a Pro repair offer is open until today or later
- **THEN** the state is `repairable` and the line carries the streak that can be restored, also when a
  lesson was left open

#### Scenario: Freeze yesterday, risk tonight
- **WHEN** yesterday was kept by a freeze, today is not secured and the engine is in its evening band or
  later
- **THEN** the state is the engine urgency, and the calendar still marks yesterday as a freeze

#### Scenario: Open lesson after a long break
- **WHEN** a lesson was left open and the learner is in a return band
- **THEN** the state is `inactive_N`, and the tap opens the same lesson

### Requirement: No false risk or praise on unknown state
A signed-out, stale or foundation learner, or one whose snapshot belongs to another account, SHALL get
no streak count, no flame, no risk icon and no praise. A stale snapshot SHALL show the offline card.

#### Scenario: Account switch
- **WHEN** the stored snapshot's binding does not match the signed-in account
- **THEN** the frame is `signed_out` or `offline` with no count, and the icon is `default`

#### Scenario: Day not yet secured
- **WHEN** the server marks today studied but the engine says today is not secured
- **THEN** today's calendar day is shown as not studied

### Requirement: Five-day calendar
The 4×2 card SHALL show today and the four previous local days, oldest first. Each day SHALL be
studied, freeze, repair or none, from the server ledger. A freeze or repair day SHALL never be drawn as
studied. A break SHALL never be filled.

#### Scenario: Freeze day
- **WHEN** yesterday was covered by a streak freeze
- **THEN** yesterday shows the freeze mark, and the state is `frozen` until today is secured

#### Scenario: Week start crossing
- **WHEN** the five days cross Monday
- **THEN** each weekday label follows the day's own date and the order stays oldest first

### Requirement: Personal time, no fixed hours
Urgency SHALL come only from the engine's states and the learner's personal study minute. Inside study
time, the steps are 0.33, 0.66 and 0.85 of the span to midnight. No fixed clock hour SHALL raise the
urgency.

#### Scenario: No study time known
- **WHEN** the engine is in its neutral phase
- **THEN** the frame's recompute minute is empty, and the state changes only with a new snapshot, the
  local midnight or a learner action

#### Scenario: Study time reached
- **WHEN** the study minute is 1200 (20:00) and the local time is 19:59
- **THEN** the recompute minutes are 1200, 1280, 1359 and 1404, then midnight

### Requirement: Event-driven refresh
Clients SHALL redraw on a snapshot change, a learner action, the next recompute minute, the local
midnight, boot, app update, time change, a device language change and widget placement. They SHALL
NOT poll every minute.

#### Scenario: Midnight
- **WHEN** the local date changes
- **THEN** the cards are redrawn at once without yesterday's count, praise or risk
- **AND** one refresh, spread over the first 45 minutes, brings the new day's frame when there is a
  network

#### Scenario: Back online
- **WHEN** the cards show the offline frame of a linked account and a network returns
- **THEN** one refresh runs without waiting for the hourly job, and a failing server is not asked in a loop

#### Scenario: Device language change
- **WHEN** the device language changes while the cards are placed
- **THEN** the cards are redrawn at once, without a network call and without moving any schedule

### Requirement: Recognizable launcher icon
The default launcher icon SHALL be the HSK AI mark. A Panda state icon SHALL be shown only when the
server allows it for the learner. Exactly one launcher entry SHALL be enabled at any time. Any failure
SHALL fall back to the default icon.

#### Scenario: Update from an earlier release
- **WHEN** a learner updates from a version whose launcher entry was `com.pomp.hskai.MainActivity`
- **THEN** the default launcher entry has the same component name, and the icon stays the HSK AI mark

#### Scenario: Not on the allowlist
- **WHEN** `dynamic_icon` is false
- **THEN** the default HSK AI icon is shown, whatever the state

#### Scenario: The state is read from the face
- **WHEN** a state icon other than the default is shown
- **THEN** the Panda's face fills the icon, no small badge carries the meaning, and no other state uses
  the same face

#### Scenario: Switch while in use
- **WHEN** the frame's icon changes while the app is in the foreground
- **THEN** the switch waits until the app is in the background

### Requirement: Calm return from home
A widget or icon tap SHALL open the frame's action: sign in, foundation, resume lesson, open lesson or
open course. A tap on a lesson that is already open SHALL keep it open. It SHALL never repeat a lesson
result, XP, freeze or payment.

#### Scenario: Warm tap during a lesson
- **WHEN** a lesson is open and the learner taps the widget
- **THEN** the same lesson stays on screen at the same step

#### Scenario: Cold tap
- **WHEN** the app is not running and the learner taps a widget showing `lesson_paused`
- **THEN** the app opens at the saved step of that lesson

### Requirement: One story with the study reminder

The study reminder and the home surfaces SHALL tell the same day. The cards MUST NOT change who gets a
reminder, when, or on which channel.

#### Scenario: A push refreshes the cards

- **WHEN** a Smart study push has been handled on a phone with a widget or a following icon
- **THEN** the cards are refreshed after the reminder, and a failed refresh never fails or repeats it

#### Scenario: The lesson is already done

- **WHEN** a fresh snapshot says today's lesson is done, on this phone or elsewhere
- **THEN** a study reminder still in the notification shade is removed

#### Scenario: A reminder is tapped during a lesson

- **WHEN** a study reminder for the current lesson is tapped while a lesson is open
- **THEN** the open lesson stays, and a review reminder still opens Practice

#### Scenario: A freeze keeps the streak

- **WHEN** the freeze reserve covers the missed days
- **THEN** the reminder speaks about the living streak, and never says the learner studied yesterday

### Requirement: HSK AI's own design
Every drawn and written element SHALL be HSK AI's own: the character is the HSK AI Panda from the web
character pack, and the palette, flame, calendar marks and copy are HSK AI's. The Panda SHALL never cry,
scold or threaten; worry, hurry and pleading SHALL be readable from the face and pose. Text SHALL never be baked into an image, and copy SHALL ship in UZ, RU and TJ.

#### Scenario: Three languages
- **WHEN** the device locale is Uzbek, Russian or Tajik
- **THEN** every line, label, weekday and calendar description comes from that locale's catalog
