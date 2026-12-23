# Spec Delta

## Purpose

One place that answers «what should I do today», with the month, the week and today side by side, on every client alike. Practice stays reachable.

## ADDED Requirements

### Requirement: The Quests tab shows month, week and today

The Quests tab SHALL show, from top to bottom: the monthly challenge, the weekly partner quest, then today's quests with their timer. It SHALL be the second bottom tab on the Telegram Mini App, the iPhone PWA and Android.

#### Scenario: New learner

- **WHEN** a learner on their first day opens Quests
- **THEN** they see the month at 0, one quest for today with its timer, and the weekly section collapsed to one line

### Requirement: Practice stays one tap away

The current Practice content (AI Voice, mistake review, tests, dictionary, ready phrases, recognition and pronunciation) SHALL remain reachable as a second-level page named «Amaliyot», opened from the Quests tab and from the more menu. No section SHALL be removed. During the first two weeks the old Practice entry SHALL still open it.

#### Scenario: Mistake review

- **WHEN** a learner who used mistake review last week opens Quests
- **THEN** mistake review is reachable in at most two taps

### Requirement: The partner quest works without a friend

The weekly quest SHALL have a partner. Until real friendships exist, the partner SHALL be the Panda, whose progress follows a fixed, disclosed pace, and a community goal MAY be shown beside it. The partner quest SHALL never ask a learner to invite anyone.

#### Scenario: No friends

- **WHEN** a learner has no friends in HSK AI
- **THEN** they still get a weekly quest with the Panda, and their progress and the Panda's are shown side by side

### Requirement: A friend quest needs consent from both people

A quest with another learner SHALL start only after both accepted. Each person SHALL see the other's first name and weekly XP only. Either person SHALL be able to leave, block or mute at any time, and a nudge or gift SHALL respect a cool-down.

#### Scenario: Declined

- **WHEN** an invited learner declines
- **THEN** the inviter sees only that no quest started, and the invited learner is not asked again for 7 days
