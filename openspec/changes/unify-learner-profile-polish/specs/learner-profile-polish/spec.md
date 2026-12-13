## ADDED Requirements
### Requirement: Ordered authenticated learner profile
The active learner clients SHALL use the existing canonical avatar preset and name, prioritize progress for paid Pro and the existing carousel for other users, then show weekly streak and friends.
#### Scenario: Verified paid Pro
- **WHEN** the server confirms paid Pro and reports eligible Learning Loop data
- **THEN** the progress block is immediately below the profile identity and above streak and friends
#### Scenario: Free or trial
- **WHEN** the learner is not paid Pro
- **THEN** the carousel is immediately below the identity, before streak and friends
### Requirement: Account-owned profile editing
Learner clients SHALL save the established preset keys through their own authenticated transport without downloading profile photos.
#### Scenario: Linked account opens another client
- **WHEN** a learner saves a valid preset and reloads the same linked account in another supported client
- **THEN** the client displays the saved preset and display name
