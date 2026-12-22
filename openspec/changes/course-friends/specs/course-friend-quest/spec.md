# Spec Delta

## Purpose

Gives two friends one shared weekly study goal with both shares visible, and one gentle way to remind each other. It fills the partner slot of the owner's quests hub and never replaces the quest a learner without friends gets.

Nothing here exists today. It is built only after the quests hub is on `main` (stage 3). The numbers are proposals until the owner confirms them.

## ADDED Requirements

### Requirement: Both friends agree to a quest

A friend quest SHALL start only after one friend offered it and the other accepted. Both SHALL have studied in the current quest week, they SHALL be friends, and neither SHALL be in another friend quest. A learner SHALL be in at most one friend quest at a time. A decline SHALL NOT be shown to the person who offered, and the same person SHALL NOT be asked again by them for 7 days. A learner SHALL be able to switch friend quests off; while off, no friend can offer them one.

#### Scenario: Declined

- **WHEN** a friend declines an offer
- **THEN** the sender sees only that no quest started, and cannot offer one to that friend for 7 days

#### Scenario: Friend quests switched off

- **WHEN** a learner switched friend quests off
- **THEN** friends do not see them as a possible partner, and no reason is shown

#### Scenario: Partner already busy

- **WHEN** a learner looks for a partner and a friend is already in a quest or did not study this week
- **THEN** that friend is not offered, and no reason is shown

### Requirement: A quest ends by itself

A friend quest SHALL end with its week, and an unfinished one SHALL cost nothing. There SHALL be no separate "leave" action. It SHALL end early for both, without a reason shown, when either partner removes or blocks the other, switches Friends or friend quests off, or deletes the account.

#### Scenario: Not finished

- **WHEN** the week ends before the goal is reached
- **THEN** the quest closes and neither loses XP, streak or anything already given

### Requirement: The hub works without friends

A learner without a friend, without an accepted offer, or whose friend quest ended early SHALL still get the weekly quest the hub gives everyone. The friend feature SHALL NOT make a friend a condition for any reward.

#### Scenario: Quest ends midweek

- **WHEN** a friend quest ends early for any reason
- **THEN** the friend quest ends for both without a loss of XP, streak or reward already given, and the hub shows its ordinary weekly quest

### Requirement: One week, the same for both

A friend quest SHALL have one start and one end moment that are the same for both partners, whatever their time zones. Both SHALL see the same time left. XP earned outside that window SHALL NOT count.

#### Scenario: Different time zones

- **WHEN** one partner is in Dushanbe and the other in Beijing
- **THEN** both see the same end moment, and one XP event counts or does not count in the same way on both screens

### Requirement: The goal fits the two learners

The goal SHALL be set once, at the start, from both partners' own recent study XP, SHALL stay between a floor and a cap, and SHALL NOT change during the quest. The screen SHALL NOT show how it was calculated or a partner's past weeks.

#### Scenario: Two light learners

- **WHEN** both partners have almost no study history
- **THEN** the goal is the floor

#### Scenario: Two very active learners

- **WHEN** both partners study far more than usual
- **THEN** the goal is not above the cap

### Requirement: Progress counts study only

Progress SHALL be the sum of both partners' XP from study activities inside the window, with each share visible to both. Chests, challenge bonuses, quest rewards and gifts SHALL NOT count. The quest SHALL be complete when the goal is reached and each partner has contributed. The same activity SHALL never count twice.

#### Scenario: Replay

- **WHEN** a client sends the same finished lesson twice
- **THEN** the shared progress grows once

#### Scenario: One partner does everything

- **WHEN** one partner reaches the whole goal and the other has not studied
- **THEN** the quest is not complete, and it completes when the other makes a first contribution inside the window

### Requirement: The friend quest does not change the day's plan

The friend quest SHALL NOT add, remove or rename a task of the learner's daily plan and SHALL NOT have a daily goal of its own. Where today's tasks or today's XP are shown next to it, they SHALL be the same daily plan that the Course map shows.

#### Scenario: The same day in two places

- **WHEN** a learner finishes a task of today's plan and opens Quests
- **THEN** the Course map and Quests show the same tasks, the same done marks and the same XP for today

#### Scenario: A new friend quest

- **WHEN** a friend quest starts in the middle of the day
- **THEN** today's plan stays as it was

### Requirement: One nudge a day

A learner SHALL be able to send the quest partner at most one nudge per the partner's local day, chosen from preset lines with no free text. It SHALL be offered only when the partner can be reached, has not studied today, has not switched reminders from friends off and is not blocked. When it is not offered, the screen SHALL NOT say why.

#### Scenario: Second nudge

- **WHEN** a learner nudged the partner today and opens the quest again
- **THEN** the nudge is not offered until the partner's next local day

#### Scenario: Partner cannot be reached

- **WHEN** no existing channel can reach the partner
- **THEN** the nudge is not shown

### Requirement: A nudge respects the person who gets it

A nudge SHALL appear in the partner's in-app notices. It SHALL also be sent as a push or Telegram message only when that person's notifications are on, it is outside their quiet hours, and no study reminder was sent to them or is due within three hours of it. A nudge SHALL NOT be stored for a later push. A nudge SHALL NOT change the study reminder.

#### Scenario: Quiet hours

- **WHEN** a nudge is sent at the recipient's 23:30
- **THEN** it waits in the app, no push or Telegram message is sent, and none is sent in the morning

#### Scenario: Study reminder close by

- **WHEN** the recipient's study reminder went out an hour ago or is due in an hour
- **THEN** the nudge appears only in the app and the study reminder is unchanged

### Requirement: Reminders from friends have their own switch

A learner SHALL be able to switch all reminders from friends off separately from study reminders. The friend SHALL NOT be told. The switch SHALL be on by default.

#### Scenario: Friends' reminders off, study reminder on

- **WHEN** a learner switches reminders from friends off
- **THEN** no friend can nudge them, and their study reminder still comes
