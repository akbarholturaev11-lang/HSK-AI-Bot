# Spec Delta

## Purpose

One server decision about when a learner sees a Pro offer, which one, and what stays free, the same for every client.

## ADDED Requirements

### Requirement: Only a registered door can offer Pro

The server SHALL decide every Pro offer from a list of doors. A door SHALL state its moment, its benefit in Uzbek, Russian and Tajik, what stays free, where the learner returns and its clients. A place outside the list SHALL NOT produce an offer, and clients SHALL NOT hold a selling condition of their own.

#### Scenario: Unknown door

- **WHEN** a decision is asked for a door that is not in the list
- **THEN** no offer is returned and the learner still sees when or how to go on for free

#### Scenario: A closed feature without a door

- **WHEN** a change adds an action with a free limit and no door for it
- **THEN** the automated check fails and names the action

#### Scenario: The door is switched off

- **WHEN** the door is not in the server's open list and the account is not a test account
- **THEN** every client behaves exactly as before this change

### Requirement: One answer per moment

For one door the server SHALL return one of: free Pro, the price, or nothing. It SHALL check in this order: active Pro, quiet time, what the client may sell, the cap, an unused Trial. Quiet time and the cap SHALL apply only to offers the learner did not ask for.

#### Scenario: Unused Trial at a limit

- **WHEN** a free learner who never used the Trial starts a lesson after the daily limit
- **THEN** the sheet has free Pro selected, the free practice and the opening time beside it, says that no card is needed and that it ends by itself, and shows no price

#### Scenario: Trial already used

- **WHEN** a learner who used the Trial, or has it now, meets the same limit
- **THEN** the sheet offers Pro, its button opens the plans, and the Trial is never offered

#### Scenario: Active Pro

- **WHEN** a learner with active Pro opens the same place
- **THEN** no offer is shown

#### Scenario: Google Play in the four countries

- **WHEN** a learner without Pro meets a limit in the Play version and the phone's time zone is in Tajikistan, Uzbekistan, Russia or China
- **THEN** today's screen is shown, its button says «Get Pro» and opens the subscription window in the browser, signed in to the same account
- **AND** no price, plan or payment form is shown inside the app

#### Scenario: Google Play elsewhere

- **WHEN** the phone's time zone belongs to another country, or the switch is closed
- **THEN** today's Play screen is shown unchanged

### Requirement: Google Play learners get the offer in Telegram

When a learner in the Google Play version finishes the last free lesson of the day, the server SHALL send one Telegram message with the offer of the same decision: free Pro while the Trial is unused, else the price. It SHALL send at most one in 3 days, only with its own switch open, and SHALL NOT name it to the app. No other client's lesson limit SHALL be repeated in Telegram.

#### Scenario: The last free lesson

- **WHEN** a Play learner with a linked Telegram finishes the day's last free lesson
- **THEN** the message says that tomorrow is free again and carries one button to the Mini App

#### Scenario: Who is left alone

- **WHEN** the learner has Pro, has reminders off, blocked the bot, has no Telegram, was written to in the last 3 days, or the allowance does not return tomorrow
- **THEN** no message is sent

#### Scenario: Telegram does not answer

- **WHEN** the message cannot be delivered
- **THEN** the lesson is saved as usual, nothing is counted as shown, and the pause does not start

### Requirement: The discount appears only at a limit

The one-time 20% offer SHALL appear only when a learner without an unused Trial leaves a limit window, or the plans opened from it, on a client that may sell. The server SHALL refuse it for any other place.

#### Scenario: The learner puts the discount off

- **WHEN** the learner presses «Keyinroq» and meets a limit again within the offer's 24 hours
- **THEN** the same offer may be shown again with the same end time

#### Scenario: Plans opened from the profile

- **WHEN** the learner closes the plans opened from the profile
- **THEN** the screen closes at once and the discount is not spent

#### Scenario: Unused Trial

- **WHEN** a learner with an unused Trial leaves the limit window
- **THEN** no discount is shown and it stays available for later

### Requirement: No dead end

When a learner is stopped, the window SHALL say when the free access returns or name a free way on, whatever the offer is. «Tomorrow» SHALL be used only for a daily limit that opens on the learner's next local day.

#### Scenario: Daily limit

- **WHEN** the lesson limit opens at the next local midnight
- **THEN** the second button says «Ertaga bepul davom etaman» / «Продолжу бесплатно завтра» / «Фардо ройгон идома медиҳам» and closes the window

#### Scenario: Opens the same day

- **WHEN** the reset time is on the learner's current local day
- **THEN** the exact time is shown and the word «tomorrow» is not

#### Scenario: One-time allowance

- **WHEN** the used allowance never returns
- **THEN** no return time is promised and a free way on is named

### Requirement: Words do not repeat a setting

No offer text SHALL name the Trial length, the daily lesson count or the gift length. A real date or a real number of days left SHALL come only from the server.

#### Scenario: The owner changes the Trial length

- **WHEN** the length is changed in the admin PWA
- **THEN** every offer text stays true with no release, and the end date shown after the start follows the new length

### Requirement: An offer never makes the learner wait

The window SHALL open from an answer the client already has, with no request of its own. A closed door SHALL cost no database query, and a report SHALL NOT delay a screen.

#### Scenario: Slow connection

- **WHEN** the learner taps a stopped lesson after the course map has loaded and the connection is gone
- **THEN** the window opens at once with its texts, and only the start of the Trial needs the connection

### Requirement: The learner returns to where they stopped

After free Pro starts or a payment is confirmed, the client SHALL open the place the learner stopped at. The Trial SHALL be granted only by the server.

#### Scenario: Start from the limit window

- **WHEN** the learner presses «Bepul olish» on a stopped lesson and the server confirms
- **THEN** that lesson opens, not the course home, and the real end date is shown once

#### Scenario: The start fails

- **WHEN** the server refuses or cannot be reached
- **THEN** nothing is unlocked, the window stays and says so

### Requirement: The course header shows today's free lessons

The course header SHALL show a crown with the free lessons of the day in place of the daily goal ring, only when the server says so. The streak is the only figure beside it; the header SHALL NOT show the XP total. A tap SHALL open the same sheet as the limit. It SHALL NOT bring the 20% offer while lessons are left.

#### Scenario: Lessons are left

- **WHEN** a free learner with 2 of 2 lessons left taps the crown
- **THEN** the sheet says that 2 free lessons are left today, and closing it returns to the course without another offer

#### Scenario: No lesson is left

- **WHEN** the day's lessons are used and the learner taps the crown
- **THEN** the same sheet opens as after a refused lesson

#### Scenario: Pro, or a closed switch

- **WHEN** the learner has active Pro, or the crown's door is closed for the account
- **THEN** the header has no crown

### Requirement: Offers nobody asked for are limited

The server SHALL send at most one unasked offer a day across all devices and none inside a lesson. It SHALL stay silent for the first 2 lessons, 3 days after a payment and 3 days after a long break. After a refusal the pause SHALL grow 1, 3, 7, 30 days. The Trial offer SHALL also keep its stricter limits: once in 3 days, 3 in all, and none after two refusals in a row.

#### Scenario: Second device

- **WHEN** an offer was shown on the phone and the learner finishes a lesson on the web the same day
- **THEN** no second offer is sent

#### Scenario: Refused limit window

- **WHEN** the learner refuses the offer in the limit window
- **THEN** no unasked offer is sent that day, and the limit window itself still opens when asked for

### Requirement: A quiet Trial offer after a good result

An eligible learner SHALL be offered the Trial after a finished lesson with at least 2 lessons done and at least 80% accuracy, or on streak day 2 or 3. It SHALL come after the result, streak, goal and rating screens and only when that lesson end brings no other ask.

#### Scenario: Another ask is due

- **WHEN** the same lesson end already brings a reminder ask or a widget offer
- **THEN** no Trial offer is sent

#### Scenario: Honest timeline

- **WHEN** the offer is shown
- **THEN** it says that the app reminds before the end, that no card is needed and that it ends by itself

### Requirement: Each door is measured alone

The server SHALL record for each door and client that the offer was seen, that a Trial started and that a payment followed. Showing an offer SHALL NOT count as learner activity.

#### Scenario: Repeated report

- **WHEN** a client reports the same viewing twice
- **THEN** it is counted once
