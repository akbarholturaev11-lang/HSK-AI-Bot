## ADDED Requirements

### Requirement: Only a streak that ends tonight runs a clock

A countdown SHALL be shown only when the learner's streak is above zero, no lesson is recorded today, no freeze is left after the days already missed and the server's switch is open for the learner. It SHALL count to the learner's own local midnight and SHALL never show a negative time. It SHALL never start from an answer of another day or of more than two hours ago.

#### Scenario: A freeze in reserve

- **WHEN** the learner has a streak of 12, one freeze and no lesson today
- **THEN** the ordinary reminder and the ordinary widget are shown

#### Scenario: Yesterday took the last freeze

- **WHEN** yesterday had no lesson, its freeze was the last one and no lesson is done today
- **THEN** the card and the widgets' last hour appear, because tonight nothing covers the streak

#### Scenario: One freeze is still left

- **WHEN** yesterday had no lesson and one of two freezes is left
- **THEN** the ordinary reminder and the ordinary widget are shown

#### Scenario: A streak of one day

- **WHEN** the learner's streak is 1 and the reminder's text speaks of the daily goal
- **THEN** the reminder keeps that text and is drawn as the card

#### Scenario: A wrong phone clock

- **WHEN** the phone's clock is ten minutes ahead of or behind the server's
- **THEN** the card and the widgets show the same time as a phone with the right clock

#### Scenario: The switch is closed

- **WHEN** the server's switch is off
- **THEN** every reminder and widget looks exactly as before this change

### Requirement: The evening reminder becomes a card

On Android the study reminder of such a learner SHALL be drawn as a card from 20:00: the running time as its title, one line under it in the learner's language, and the worried Panda on the right. A reminder due earlier SHALL be the ordinary one, and SHALL turn into the card at 20:00 without a sound if it still stands. It SHALL be the same single notification with the same channel, sound and tap. When the card cannot be drawn, the ordinary reminder SHALL be posted.

#### Scenario: A reminder at 21:30

- **WHEN** the reminder is due at 21:30 and the streak ends tonight
- **THEN** one notification appears with `2:30:00` running down

#### Scenario: A reminder at 18:00

- **WHEN** the ordinary reminder of 18:00 still stands at 20:00
- **THEN** it becomes the card without a sound

#### Scenario: Dismissed

- **WHEN** the learner swipes the reminder or the card away
- **THEN** it does not come back that day

#### Scenario: The widget after a dismissal

- **WHEN** the widget is `evening` at 21:50 and the learner swipes the card away at 22:10
- **THEN** the widget goes on with the evening (`late`) and is never calmer than before

### Requirement: The card follows the evening in silence

The Panda's light SHALL change 10 and 20 minutes after the card appeared, without a sound, a vibration or a jump of the digits, and only while the card stands. The card SHALL leave after a lesson on any device, at sign-out, when reminders are switched off and at local midnight. No exact alarm permission SHALL be asked.

#### Scenario: A lesson in the PWA

- **WHEN** the card stands and today's lesson is finished in the PWA
- **THEN** the card leaves at the phone's next look at the day

#### Scenario: Midnight

- **WHEN** the time reaches zero
- **THEN** the system removes the card

### Requirement: Protection from «Clear all» keeps the swipe

For a streak of seven days and more the card SHALL survive «Clear all» only on Android 13 and newer, where one swipe still removes it, and never on Samsung phones after Android 14 nor on Tecno, Infinix and Itel phones. It SHALL never be an ongoing notification.

#### Scenario: A week's streak

- **WHEN** a learner with a streak of 7 on a Google phone with Android 14 taps «Clear all»
- **THEN** the card stays, and one swipe removes it

### Requirement: The card is measured apart

The app SHALL report once per reminder that the card was drawn, and beside the notification's own open report that the card was the one tapped. Both SHALL be passive: no activity number changes. No account, lesson or proof SHALL be kept inside the notification's state.

#### Scenario: A tap

- **WHEN** the learner taps the card
- **THEN** `android_notification_opened` and `android_streak_countdown_opened` are each recorded once, and the next lesson opens as before
