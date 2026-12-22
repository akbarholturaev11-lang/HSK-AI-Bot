# Spec Delta

## Purpose

Lets two learners connect by mutual consent and see a small, fixed set of each other's study facts, with limits, silent removal, blocking and full deletion.

Verified today: HSK AI has no friendship. A screen named "Friends" exists on all three clients and lists people the learner *invited* (referrals). Everything below is requested behavior, not current behavior.

## ADDED Requirements

### Requirement: Friendship needs both people

A friendship SHALL exist only after one learner asked and the other agreed. It SHALL be symmetric: when it exists, each is the other's friend. When both learners asked each other, that SHALL count as agreement. Opening a link, scanning a QR or joining through a referral SHALL NOT create a friendship by itself.

#### Scenario: Accepted

- **WHEN** a learner taps "add friend" and the other learner accepts
- **THEN** both see each other in their friend list

#### Scenario: Both asked

- **WHEN** a learner taps "add friend" on someone whose request to them is still open, even one they declined before
- **THEN** exactly one friendship exists at once and neither sees an error

#### Scenario: Accepted twice

- **WHEN** the same learner accepts the same request again
- **THEN** exactly one friendship exists and they see the friend, not an error

### Requirement: Adding from the rating

A learner SHALL be able to add a person directly from that person's sheet in the rating, on the Telegram Mini App, the learner PWA and Android. The sheet SHALL show one state: add, request sent, accept, or friend. A person SHALL be named only by the opaque reference in the row, and the server SHALL accept it only for people in the learner's own rating or friend relations. The product SHALL NOT offer search by name or username, or contact upload.

#### Scenario: From the rating

- **WHEN** a learner opens a person in the rating and taps "add friend"
- **THEN** the sheet shows that the request was sent, and the other person finds it on their Friends screen

#### Scenario: Unknown reference

- **WHEN** a request carries a reference that belongs to nobody in the learner's rating or friend relations
- **THEN** it is refused as not found and nothing about any learner is returned

### Requirement: Answering a request

The recipient SHALL see the sender's name and avatar and SHALL be able to accept or decline. A request SHALL expire after 14 days, and the sender SHALL be able to cancel it. The sender SHALL NOT be told about a decline and SHALL NOT be able to ask the same person again until those 14 days have passed.

#### Scenario: Declined

- **WHEN** the recipient declines
- **THEN** the sender still sees the request as sent until it expires, and cannot send a new one before that, also not by cancelling it first

### Requirement: Inbox notices

New requests SHALL give the recipient at most one inbox notice per local day, and accepted requests SHALL give the sender at most one. Neither SHALL be sent as a push, and neither SHALL name the other learner. A request the recipient cannot see SHALL give no notice.

#### Scenario: Many requests in a day

- **WHEN** five learners ask the same person on one day
- **THEN** that person gets one notice and sees all five on the Friends screen

#### Scenario: Accepted

- **WHEN** the other learner accepts
- **THEN** the sender gets a notice that a request was accepted, without a name

### Requirement: One invite menu

There SHALL be one invite menu, the existing one, with one permanent code per learner. It SHALL show the link, a QR of the same link and the code. A learner with an account who opens the link, scans the QR or types the code SHALL see the inviter's name and avatar and one "add friend" button, which sends a request. A wrong code SHALL get a plain "not found".

#### Scenario: A learner scans the QR

- **WHEN** a learner with an account scans a friend's QR and taps "add friend"
- **THEN** the friend gets a request to accept

#### Scenario: Typed code

- **WHEN** a learner types a code on the Friends screen of any client
- **THEN** it works the same as the link

#### Scenario: Own link

- **WHEN** a learner opens their own link
- **THEN** no request is created and they are told it is their own

#### Scenario: Each person once

- **WHEN** an invited person is also a friend
- **THEN** the Friends screen shows them once, among friends, with their invite status

### Requirement: The link opens the app the person uses

The link and the QR SHALL be a web address of HSK AI, not a Telegram link. When the phone can open the person's HSK AI directly, it SHALL open at "add friend". Otherwise the page SHALL offer the ways that work on that phone and SHALL show the code. The page SHALL NOT show the inviter's name and SHALL NOT create an account by itself.

#### Scenario: Android app installed

- **WHEN** a learner with an app version that supports friends scans the QR with the phone's camera
- **THEN** the app opens at "add friend", without Telegram and without the download page

#### Scenario: Signed in on the web

- **WHEN** a learner signed in to HSK AI in Safari opens the link there
- **THEN** HSK AI opens at "add friend"

#### Scenario: The phone cannot open it

- **WHEN** a learner uses the iPhone Home Screen app and scans the QR
- **THEN** the page offers Safari and Telegram and shows the code they can type in the app

### Requirement: Referrals are counted as before

A new account that joins through the invite link SHALL be counted as a referral exactly as today. A learner who already has an account SHALL NOT become a referral by adding a friend, even when nobody invited them before. Sending, accepting or declining a request and removing a friend SHALL NOT change a referral, a trial, a discount or any reward.

#### Scenario: New person

- **WHEN** someone without an account joins through the link
- **THEN** the referral is recorded as today, and they see who invited them with an "add friend" button

#### Scenario: Existing learner without an inviter

- **WHEN** a learner whom nobody invited adds a friend through the link, also through the Telegram bot
- **THEN** no referral is created and the inviter's counters stay the same

### Requirement: What a friend sees

A friend list item SHALL contain only: display name, avatar, this week's XP, current streak, whether they studied today, and an opaque reference. No friend response SHALL contain another learner's user id, Telegram id, username, email, plan, payment state, level, phone, device or language. The name SHALL be the name the learner chose in the app, otherwise the first word of their account name, otherwise a neutral word. It SHALL never fall back to a username.

#### Scenario: Learner without a chosen name

- **WHEN** a friend never set a display name and has only a username
- **THEN** the list shows the neutral word, not the username

#### Scenario: Same number as the rating

- **WHEN** a learner looks at a friend's weekly XP in the friend list and in the rating
- **THEN** both show the same number

#### Scenario: Chest only

- **WHEN** a friend opened a reward chest today but did no study activity
- **THEN** "studied today" is not shown for them

### Requirement: Limits

The server SHALL enforce at most 50 friends per learner, 20 open requests per sender, and 20 new requests per sender in 24 hours. The limits SHALL hold when requests arrive at the same moment. Reaching a limit SHALL be an ordinary answer, not an error report.

#### Scenario: Friend list is full

- **WHEN** either learner already has 50 friends and a request is accepted
- **THEN** no friendship is created, the request stays open, and the learner is told the list is full without being told whose list it is

#### Scenario: Two accepts at once

- **WHEN** a learner with 49 friends accepts two requests at the same moment
- **THEN** they end with 50 friends and one accept is refused

### Requirement: Removing a friend is silent

Either learner SHALL be able to remove a friend at any time. Both lists SHALL lose the other person. The other learner SHALL NOT be notified and SHALL NOT be given a reason. Becoming friends again SHALL need a new request.

#### Scenario: Removed

- **WHEN** a learner removes a friend
- **THEN** neither sees the other in their list and no message is sent

### Requirement: Blocking is silent

A learner SHALL be able to block a friend or the sender of a request. Blocking SHALL end the friendship and any open request between the two. While a block exists, no request, nudge or challenge SHALL work between them in either direction, and a challenge that waits for an answer SHALL end. The blocked learner SHALL NOT be able to tell: a new request or challenge looks sent and stays unanswered.

#### Scenario: Blocked learner tries again

- **WHEN** a blocked learner taps "add friend" on the person who blocked them, in the rating or through the link
- **THEN** they see the request as sent, and the other person sees nothing

#### Scenario: Blocked learner challenges

- **WHEN** a blocked learner challenges the person who blocked them
- **THEN** they see the challenge as sent, and the other person gets no message and sees nothing, also after unblocking

#### Scenario: The blocker challenges

- **WHEN** a learner looks at someone they blocked
- **THEN** there is no challenge or chat button, and the server refuses a challenge to that person

#### Scenario: Blocked from a request

- **WHEN** a learner blocks the sender of a request
- **THEN** the request disappears for the learner, and the sender is not told

### Requirement: Unblocking and the reach of a block

The blocker SHALL see their own block list and SHALL be able to unblock. Unblocking SHALL NOT restore the friendship. A request that was open when the block was set SHALL NOT come back. A block SHALL NOT change the rating, and the screen SHALL say so. A challenge that was played before the block SHALL keep its result.

#### Scenario: Unblocked

- **WHEN** a learner unblocks someone
- **THEN** they are not friends, and the blocker can send a new request at once; the other person can when a request they sent meanwhile has expired

### Requirement: The age is found first

While Friends is open, the server SHALL read the age from the birth date a Telegram profile shows the bot, and the country from the time zone of the learner's device. It SHALL keep only that the age is known and until when a learner is protected, never the birth date, the year or the country. A changed profile SHALL NOT lift the rule.

#### Scenario: A birth date with a year

- **WHEN** a learner of 11 lets the bot see their birth date
- **THEN** within the hourly passes they are protected, and the birth date is stored nowhere

#### Scenario: Friends is closed

- **WHEN** Friends is off for everyone
- **THEN** no profile is read

### Requirement: An unknown age is asked once, where it matters

When the age is unknown, the learner SHALL be asked for the birth year only when they add somebody from the rating, or open the Friends screen while a request from the rating waits. Until they answer, they SHALL NOT add from the rating, and requests from it SHALL wait. Everything else SHALL work without an answer. The first answer SHALL count.

#### Scenario: Nothing is known

- **WHEN** a learner signs in with Google, or their Telegram profile has no birth year
- **THEN** nothing is asked while they study, look at the rating or add a friend by a code

#### Scenario: The right moment

- **WHEN** that learner taps "add friend" on a person in the rating
- **THEN** they are asked for the birth year once, and an adult's request is then sent without a second tap

#### Scenario: Somebody asked first

- **WHEN** a person from the rating asks a learner whose age is unknown
- **THEN** the Friends screen asks for the year at once, and shows who it is after a year that is not a child's

#### Scenario: A child answers

- **WHEN** the year is a protected learner's
- **THEN** they are led to the invite code, the waiting requests never appear, and no other learner is told

#### Scenario: A second answer

- **WHEN** a learner whose age is known sends another year
- **THEN** nothing changes

### Requirement: The birth year window

The question SHALL be one small window with a wheel of years and one button, without a step before it. The year the wheel starts with SHALL NOT count until the learner chooses it. The window SHALL NOT say which age leads where. On the Friends screen it SHALL open by itself once, and after that only by a tap.

#### Scenario: Continue without choosing

- **WHEN** the window has just opened
- **THEN** the button cannot be used until the wheel was turned or a year was tapped

#### Scenario: The question is closed

- **WHEN** the learner closes the window
- **THEN** nothing is sent or stored, and the Friends screen keeps one row that says somebody waits, without a name

### Requirement: Younger learners are protected

A learner under 13, or under the age of digital consent in their country, SHALL be reachable only by their exact code or invite link, or by people connected with them by an invitation. A request from the rating SHALL look sent and SHALL NOT reach them. They SHALL NOT add anybody from the rating. No surface SHALL offer a chat with them. The protection SHALL end by itself.

#### Scenario: From the rating

- **WHEN** someone adds a child from the rating
- **THEN** it looks like any request without an answer, and the child gets nothing

#### Scenario: With the code

- **WHEN** the same person then uses the child's code
- **THEN** the request reaches the child

#### Scenario: A child in the rating

- **WHEN** a child opens someone's rating profile
- **THEN** there is a way to enter a code instead of "add friend"

### Requirement: Younger learners have another name in public

In the rating, in challenges and in messages about them, other learners SHALL see an ordinary first name that is not theirs and is always the same. The learner SHALL see their own name. Friends, and people connected by a code or an invitation, SHALL see the own name on the Friends screen and in the profile opened from it or from the rating.

#### Scenario: The rating

- **WHEN** another learner opens the rating on any client
- **THEN** a child's row has the other name and no username

#### Scenario: A friend opens the profile

- **WHEN** a friend opens a child's profile from the Friends screen or from the rating
- **THEN** both show the name the friend knows

### Requirement: A learner can switch Friends off

A learner SHALL be able to switch Friends off and on. While it is off, no friend SHALL see them, no request SHALL reach them, and they SHALL see no friend data. To others a request to them SHALL look sent and unanswered. Friendships SHALL be kept and SHALL return when it is on again. Friends SHALL NOT be told. The switch SHALL be on by default and SHALL NOT change the rating, the invite menu for new people, or study reminders.

#### Scenario: Switched off

- **WHEN** a learner with friends switches Friends off
- **THEN** they disappear from their friends' lists without a message

#### Scenario: Switched on again

- **WHEN** the learner switches Friends on again
- **THEN** the same friendships are back without a new request, except those the learner had removed before

### Requirement: Account deletion removes every trace

Deleting an account SHALL delete the learner's friendships, sent and received requests, and blocks in both directions, in the same step as the rest of the account. No name of the deleted learner SHALL remain in a notice stored for another learner by this feature.

#### Scenario: Deleted while a request is open

- **WHEN** a learner with one friend, one open request and one block deletes the account
- **THEN** the friend's list no longer contains them, their link adds nobody, and no friend, request or block row for them remains

### Requirement: Same feature on every client and every plan

The feature SHALL behave the same on the Telegram Mini App, the learner PWA and Android, in Uzbek, Russian and Tajik, for free, trial and Pro learners, and for accounts without Telegram. The learner's identity SHALL come only from the verified session, never from a field the client sends.

#### Scenario: No Telegram account

- **WHEN** a learner who signed in with Google on Android and a Telegram learner find each other in the rating
- **THEN** they become friends in the same way

#### Scenario: Client sends an id

- **WHEN** a request body contains a user id or a Telegram id
- **THEN** the request is refused as invalid

### Requirement: Off by default

With the server flag off, no friend data SHALL be created or returned and every client SHALL look and work as it does today. A failure in the friend feature SHALL NOT break the rating, the invited-people list, the profile or a lesson.

#### Scenario: Flag off

- **WHEN** the flag is off and a learner opens the existing Friends tab
- **THEN** they see today's invited-people list and invite link, and nothing new, also in the rating

#### Scenario: Friend service fails

- **WHEN** the friend list cannot be loaded
- **THEN** the invited-people list and the invite menu still show, the friend section offers a retry, and the failure is reported to monitoring without personal data
