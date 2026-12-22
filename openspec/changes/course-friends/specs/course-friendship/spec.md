# Spec Delta

## Purpose

Lets two learners who know each other connect by mutual consent and see a small, fixed set of each other's study facts, with limits, silent removal, blocking and full deletion.

Verified today: HSK AI has no friendship. A screen named "Friends" exists on all three clients and lists people the learner *invited* (referrals). Everything below is requested behavior, not current behavior.

## ADDED Requirements

### Requirement: Friendship needs both people

A friendship SHALL exist only after one learner sent an invite and the other learner explicitly confirmed it. It SHALL be symmetric: when it exists, each is the other's friend. Opening a link, entering a code or joining through a referral SHALL NOT create one by itself.

#### Scenario: Confirmed

- **WHEN** a learner enters a valid friend code, sees who sent it and confirms
- **THEN** both learners see each other in their friend list

#### Scenario: Opened but not confirmed

- **WHEN** a learner opens a friend link and closes the confirmation without confirming
- **THEN** no friendship exists and the code can still be used

#### Scenario: Confirmed twice

- **WHEN** the same learner confirms the same code again, or both learners invited each other and both confirm
- **THEN** exactly one friendship exists and neither sees an error

### Requirement: Invites are one-time codes

A learner SHALL be able to create a friend code and share it as text, as a link or as a QR of that link. A code SHALL work for one person, SHALL expire 14 days after creation, and SHALL be cancellable by its creator. A code that is wrong, expired, used, cancelled or blocked SHALL give one and the same answer. The code SHALL work when typed on the Telegram Mini App, the learner PWA and Android. The product SHALL NOT offer search by name or username, or contact upload.

#### Scenario: Second person uses the code

- **WHEN** a code was already used by one learner and another learner enters it
- **THEN** no friendship is created and the answer is the same as for a wrong code

#### Scenario: Code from another surface

- **WHEN** a code is created in the Mini App and typed in the PWA or on Android
- **THEN** it works in the same way

#### Scenario: QR

- **WHEN** a sender shows the invite as a QR
- **THEN** the code itself is readable on the same screen, so a person whose app the link does not open can type it

#### Scenario: Own code

- **WHEN** a learner enters their own code
- **THEN** no friendship is created and they are told it is their own code

#### Scenario: Before confirming

- **WHEN** a learner enters a valid code
- **THEN** they see only the sender's name and avatar before they decide

### Requirement: A friend invite is not a referral

Creating, sharing, accepting or declining a friend invite SHALL NOT create, change or activate a referral, and SHALL NOT change a trial, a discount or any reward. A friend link opened in the Telegram bot SHALL never be read as a referral code, even when it is malformed.

#### Scenario: New person opens a friend link

- **WHEN** someone without an account opens a friend link in the Telegram bot
- **THEN** they go through the normal start with no referrer recorded, and can use the code after they have an account

#### Scenario: Counters stay

- **WHEN** two learners become friends
- **THEN** both learners' referral counts, trial progress and discount progress are the same as before

### Requirement: A request to someone the learner invited

A learner SHALL be able to send a friend request to a person who joined through their referral and is active, without a code. The person SHALL accept or decline it. The sender SHALL NOT be told about a decline and SHALL NOT be able to ask the same person again until the request's 14 days have passed. No request SHALL be possible to any other learner, including leaderboard rows.

#### Scenario: Declined

- **WHEN** the invited person declines
- **THEN** the sender still sees the request as waiting until it expires, and cannot send a new one before that

#### Scenario: Not an invited person

- **WHEN** a request names a learner who is not the sender's own active referral
- **THEN** it is refused and nothing about that learner is returned

### Requirement: What a friend sees

A friend list item SHALL contain only: display name, avatar, this week's XP, current streak, whether they studied today, and an opaque reference. No friend response SHALL contain another learner's user id, Telegram id, username, email, plan, payment state, level, phone, device or language. The name SHALL be the name the learner chose in the app, otherwise the first word of their account name, otherwise a neutral label. It SHALL never fall back to a username.

#### Scenario: Learner without a chosen name

- **WHEN** a friend never set a display name and has only a username
- **THEN** the list shows the neutral label, not the username

#### Scenario: Same number as the rating

- **WHEN** a learner looks at a friend's weekly XP in the friend list and in the rating
- **THEN** both show the same number

#### Scenario: Chest only

- **WHEN** a friend opened a reward chest today but did no study activity
- **THEN** "studied today" is not shown for them

#### Scenario: Reference used by someone else

- **WHEN** a learner sends a friend reference that belongs to another pair
- **THEN** the request is refused as not found

### Requirement: Limits

The server SHALL enforce at most 50 friends per learner, 20 open invites and requests per sender, and 20 new invites and requests per sender in 24 hours. The limits SHALL hold when requests arrive at the same moment. Reaching a limit SHALL be an ordinary answer, not an error report.

#### Scenario: Friend list is full

- **WHEN** either learner already has 50 friends and the other confirms
- **THEN** no friendship is created, the code stays unused, and the learner is told the list is full without being told whose list it is

#### Scenario: Two confirmations at once

- **WHEN** a learner with 49 friends confirms two different codes at the same moment
- **THEN** they end with 50 friends and one confirmation is refused

### Requirement: Removing a friend is silent

Either learner SHALL be able to remove a friend at any time. Both lists SHALL lose the other person. The other learner SHALL NOT be notified and SHALL NOT be given a reason. Becoming friends again SHALL need a new invite.

#### Scenario: Removed

- **WHEN** a learner removes a friend
- **THEN** neither sees the other in their list and no message is sent

### Requirement: Blocking is silent

A learner SHALL be able to block a friend or the sender of a request. Blocking SHALL end the friendship and any open request between the two. While a block exists, no invite, request or nudge SHALL work between them in either direction, and the blocked learner SHALL get only the answers that a wrong code or a missing person gives.

#### Scenario: Blocked learner tries again

- **WHEN** a blocked learner enters a code created by the person who blocked them
- **THEN** they get the same answer as for a wrong code

#### Scenario: Blocked from a request

- **WHEN** a learner blocks the sender of a request
- **THEN** the request disappears for the learner, and the sender is not told

### Requirement: Unblocking and the reach of a block

The blocker SHALL see their own block list and SHALL be able to unblock. Unblocking SHALL NOT restore the friendship. A block SHALL NOT change the rating or challenges, and the screen SHALL say so.

#### Scenario: Unblocked

- **WHEN** a learner unblocks someone
- **THEN** they are not friends, and a new invite can be used

### Requirement: A learner can switch Friends off

A learner SHALL be able to switch Friends off and on. While it is off, no friend SHALL see them, their codes SHALL answer like a wrong code, no request SHALL reach them, and they SHALL see no friend data. Friendships SHALL be kept and SHALL return when it is on again. Friends SHALL NOT be told. The switch SHALL be on by default and SHALL NOT change the rating, referrals or study reminders.

#### Scenario: Switched off

- **WHEN** a learner with friends switches Friends off
- **THEN** they disappear from their friends' lists without a message

#### Scenario: Switched on again

- **WHEN** the learner switches Friends on again
- **THEN** the same friendships are back without a new invite, except those the learner had removed before

### Requirement: Account deletion removes every trace

Deleting an account SHALL delete the learner's friendships, sent and received invites and requests, and blocks in both directions, in the same step as the rest of the account. No name of the deleted learner SHALL remain in a notice stored for another learner by this feature.

#### Scenario: Deleted while an invite is open

- **WHEN** a learner with one friend, one open code and one block deletes the account
- **THEN** the friend's list no longer contains them, the code stops working, and no friend, invite or block row for them remains

### Requirement: Same feature on every client and every plan

The feature SHALL behave the same on the Telegram Mini App, the learner PWA and Android, in Uzbek, Russian and Tajik, for free, trial and Pro learners, and for accounts without Telegram. The learner's identity SHALL come only from the verified session, never from a field the client sends.

#### Scenario: No Telegram account

- **WHEN** a learner who signed in with Google on Android and a Telegram learner exchange a code
- **THEN** they become friends in the same way

#### Scenario: Client sends an id

- **WHEN** a request body contains a user id or a Telegram id
- **THEN** the request is refused as invalid

### Requirement: Off by default

With the server flag off, no friend data SHALL be created or returned and every client SHALL look and work as it does today. A failure in the friend feature SHALL NOT break the rating, the invited-people list, the profile or a lesson.

#### Scenario: Flag off

- **WHEN** the flag is off and a learner opens the existing Friends tab
- **THEN** they see today's invited-people list and nothing new

#### Scenario: Friend service fails

- **WHEN** the friend list cannot be loaded
- **THEN** the invited-people list still shows, the friend section offers a retry, and the failure is reported to monitoring without personal data
