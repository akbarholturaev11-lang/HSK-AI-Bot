# Spec Delta

## Purpose

One lesson back for a free learner who chose to watch a suitable video at a spent daily limit.

## ADDED Requirements

### Requirement: The button exists only with a suitable video

The server SHALL name a video only in the spent-limit window, to a free learner, on a platform the owner chose, while today's number is not used up and a suitable playable video exists. Without a named video no client SHALL show the button.

#### Scenario: A suitable product

- **WHEN** the Shop has a product on sale with a video, and its level tag is the learner's level or a skill tag is among the learner's recent mistakes
- **THEN** the window shows the button under the Pro button

#### Scenario: Nothing suits

- **WHEN** there is no such product, its catalogue is old, or the country is unknown and the owner chose only Tajikistan
- **THEN** the window is shown without the button

#### Scenario: Where the learner is

- **WHEN** the owner chose only Tajikistan and the request carries no trusted country
- **THEN** a phone in the zone `Asia/Dushanbe` counts as Tajikistan, a phone in a bare UTC+5 zone only when the interface language is Tajik, and every other phone is unknown

#### Scenario: The video is in another language

- **WHEN** the product's video is not marked for the learner's interface language
- **THEN** it is not named

#### Scenario: Ordinary ads are allowed

- **WHEN** the owner chose «Shop first, then ordinary ads» and no Shop video suits
- **THEN** an active ordinary video marked for this place is named

#### Scenario: Google Play

- **WHEN** a learner meets the limit in the Play version
- **THEN** no video is named and the screen is unchanged

### Requirement: A lesson only for a watched video

The server SHALL give one lesson when its own clock shows that at least the video's length passed since the viewing began, in the same local day of the learner, and not more often than the owner's daily number. It SHALL NOT accept a watched time from the client.

#### Scenario: Watched to the end

- **WHEN** the ring is full and the server gave the lesson
- **THEN** the ring shows a cross; it closes the video, says for a moment that one lesson came back, and opens the lesson the learner stopped at

#### Scenario: Left early

- **WHEN** the learner leaves the video with the phone's Back before the end
- **THEN** no lesson is given and the limit window is shown again

#### Scenario: The answer is lost

- **WHEN** the end request is sent twice
- **THEN** both answers say the lesson is given, and only one lesson is given

### Requirement: Nothing covers the video

Over the video the page SHALL show only three things: a ring in the top left corner that fills as the video plays, a sound button in the top right corner, and one button at the bottom that opens the advertised product. The cross SHALL replace the empty ring when it is full.

#### Scenario: The product button

- **WHEN** the learner taps the bottom button
- **THEN** the video pauses and the product's own page opens; with no words from the ad the button says «Mahsulotni ko'rish» in the learner's language

#### Scenario: The file breaks after its end

- **WHEN** the video was seen to its end once, is shorter than its stated time and does not start again
- **THEN** the remaining seconds are still counted and the lesson comes back

#### Scenario: The video stands still

- **WHEN** the video has not moved for five seconds, because it is paused or the network is lost
- **THEN** the cross appears early, and leaving with it gives no lesson

### Requirement: The owner governs it

The switch, the daily number from 1 to 5, the platforms, the source and the region SHALL be set in the admin by a signed command. Missing or broken stored settings SHALL mean off.

#### Scenario: Switched off

- **WHEN** the owner turns it off
- **THEN** the next limit window has no button, on every platform
