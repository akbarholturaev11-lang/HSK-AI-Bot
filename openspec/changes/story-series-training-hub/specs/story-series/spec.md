# Spec Delta

## Purpose

Short serial videos teach Chinese through a story that a learner wants to continue, with every word open to a tap and one check in every part.

## ADDED Requirements

### Requirement: The feed opens where the learner stopped

The feed SHALL open on the next unfinished part of the series the learner watches. Without one it SHALL open on a series of the learner's level and track. A swipe on the picture SHALL lead to another series, a swipe on the text SHALL only scroll the text, and the main button at the end of a part SHALL lead to the next part of the same series.

#### Scenario: Return on the next day

- **WHEN** a learner finished part 2 yesterday and opens the tab
- **THEN** part 3 of that series is the first thing shown

#### Scenario: No published series for the level

- **WHEN** no series fits the learner's level and track
- **THEN** the tab says so and leads to Trenirovka, without an error

### Requirement: Every word can be opened

While a part plays, the client SHALL show the line in hanzi with pinyin and a translation in the interface language. A tap on a word SHALL pause the part and show its meaning, its sound and the way to save it. Closing the word SHALL continue from the same moment.

#### Scenario: A word during playback

- **WHEN** the learner taps a word and closes it
- **THEN** the part goes on from the moment of the tap

### Requirement: The picture stays clean and the way out is always there

The series screen SHALL cover the tab bar and SHALL NOT put text over the picture. A tap on the picture SHALL show Back, stop and settings, and they SHALL leave on their own while the part plays. Back and a sideways swipe SHALL both return to the screen the learner came from.

#### Scenario: Leaving a part

- **WHEN** the learner swipes sideways over the text or the picture
- **THEN** the part stops, its place is kept, and the previous screen with its tab bar is shown

### Requirement: Help with a word needs no AI

The word sheet SHALL offer to help remember the word and to explain its characters. Both answers SHALL be put together from checked dictionary data in the learner's language, without an AI call and without a limit.

#### Scenario: A word without data

- **WHEN** the dictionary has no parts for the characters of a word
- **THEN** the question it cannot answer is not offered, and the field for the AI stays

### Requirement: A learner can ask about the line

While a part is open, the client SHALL offer to ask the AI about the current line in a sheet that opens compact, rises when a question is asked and always leaves a strip of the picture on top. Prepared questions with checked answers SHALL come first and SHALL NOT be limited or call an AI provider. A typed question SHALL use the learner's existing AI text limit.

#### Scenario: A prepared question

- **WHEN** the learner taps a prepared question
- **THEN** its answer appears at once, also when the AI limit of the day is spent

#### Scenario: The AI does not answer

- **WHEN** a typed question fails
- **THEN** the sheet says so, keeps the question, and the part can go on

### Requirement: Every part ends with one check

A finished part SHALL show one question about its words before the way to the next part. The server SHALL grade the answer and SHALL count only the first answer. Only that answer SHALL be able to change the review schedule of a word.

#### Scenario: A lookup is not a mistake

- **WHEN** a learner opens the same word five times and answers nothing
- **THEN** its review schedule and the Mistakes section do not change

#### Scenario: The finish is sent twice

- **WHEN** the client repeats a finish request after a lost answer
- **THEN** the part is counted once and the first answer stays

### Requirement: New parts are limited by the account's access

The server SHALL decide whether a new part may start, by the daily limit of the account's access. A part that was started SHALL stay free to watch again. A client SHALL NOT decide the limit, and a build from Google Play SHALL NOT show a purchase offer.

#### Scenario: The free limit is spent

- **WHEN** a free learner has used today's new parts and asks for one more
- **THEN** the server refuses it, the learner sees when the next part opens, and earlier parts still play

#### Scenario: Limit inside a part

- **WHEN** the limit is reached by the part that is playing
- **THEN** that part plays to its end, with its check

### Requirement: Viewing costs the application server no media and no AI

Media SHALL be delivered from a separate media host. Watching, tapping words and opening prepared answers SHALL NOT call an AI or speech provider and SHALL NOT transcode; only a question typed by the learner may. Tapping words SHALL NOT send a request per tap for measurement.

#### Scenario: Ten taps in a part

- **WHEN** a learner opens ten words in one part
- **THEN** they reach the server together, in the single request that finishes the part

### Requirement: The feed does not slow the course

Opening the course SHALL NOT download the code or the media of the feed. Only the next part SHALL be loaded ahead, and nothing SHALL be loaded ahead when the learner's device asks to save data.

#### Scenario: A learner who never opens the tab

- **WHEN** the course opens and the learner stays on it
- **THEN** no request for the feed, its code or its media is made

### Requirement: Use and failures are visible to the owner

Admin SHALL show reach, finish, continuation, return and first-answer results by platform, from records the server wrote for a signed-in account. A media, feed or save failure SHALL reach the Admin Inbox without the learner's words or answers.

#### Scenario: The media host is down

- **WHEN** a part shows no picture for 10 seconds while the device is online
- **THEN** the learner can retry or go to another series, and one grouped failure appears in the Inbox

### Requirement: Only a complete part can be published

Publishing SHALL refuse a part without all three translations, with a word unknown to the dictionary, with wrong times, without sound, or over the size limit. A published part SHALL be hideable without a client release.

#### Scenario: A missing Tajik line

- **WHEN** one line has no Tajik translation
- **THEN** the part is not published and the reason names the line

### Requirement: Closed means unchanged

While the feature is closed for an account, every client SHALL show today's tabs and pages, and the feed routes SHALL answer as closed.

#### Scenario: The switch is turned off again

- **WHEN** the switch is turned off after a learner used the feed
- **THEN** the next course opening shows the old tabs, and progress is kept
