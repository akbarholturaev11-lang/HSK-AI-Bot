## ADDED Requirements

### Requirement: Onboarding opens the first lesson by itself

After a confirmed onboarding save every client SHALL open the lesson the server returned, on both HSK tracks, without another tap. When only the save itself was confirmed, the client SHALL open the current lesson of the authenticated course map and SHALL NOT guess a lesson number.

#### Scenario: HSK 3.0 on the Telegram Mini App

- **WHEN** the server saves an HSK 3.0 level and answers with lesson 4
- **THEN** the course opens with lesson 4 started

#### Scenario: The answer was lost

- **WHEN** the save is confirmed by the status read only
- **THEN** the course resumes the map's current lesson and the address carries no lesson number

#### Scenario: Placement or a refused level

- **WHEN** the learner chose the placement test, or the server refuses the level
- **THEN** no lesson starts and the existing screen for that case is shown

### Requirement: No slide announces a lesson that does not follow

The onboarding SHALL go from the focus question to the next step without an announcement slide, and SHALL keep the closing slide whose button opens the first lesson.

#### Scenario: Focus answered

- **WHEN** the learner answers the focus question and continues
- **THEN** the next step opens, and Back returns to the focus question
