# Spec Delta

## Purpose

Short serial videos teach Chinese through a story a learner wants to continue: every word opens with a tap, and one check ends every part.

## ADDED Requirements

### Requirement: The feed opens where the learner stopped

The feed SHALL open on the next unfinished part of the series the learner watches. Without one it SHALL open on a series of the learner's level and track. A swipe SHALL turn the whole page and SHALL follow the finger; a text that can still scroll that way SHALL scroll instead. The next video SHALL be another series at its own next part, the one before SHALL be the part shown before. The main button at the end of a part SHALL lead to the next part of the same series.

#### Scenario: Return on the next day

- **WHEN** a learner finished part 2 yesterday and opens the tab
- **THEN** part 3 of that series is the first thing shown

#### Scenario: A swipe that was not meant

- **WHEN** the learner pulls the page a little and lets it go
- **THEN** it comes back and the part goes on

#### Scenario: Opening the tab

- **WHEN** the feed has not arrived yet
- **THEN** Back, settings, the AI line and the shape of the text are there at once, on the same background as the ready page

### Requirement: Every level has something to watch

A learner of HSK 1 SHALL also get the series of HSK 2, and a learner of HSK 4 those of HSK 3, in the same course and after the series of their own level.

#### Scenario: A level without series of its own

- **WHEN** a learner of HSK 1 opens Lenta and no series is made for HSK 1
- **THEN** the series of HSK 2 are there, with the words that are new to this learner marked

#### Scenario: No published series for the level

- **WHEN** no series fits the learner's level or the one beside it
- **THEN** the tab says so and leads to Trenirovka, without an error

### Requirement: Every word can be opened

While a part plays, the client SHALL show the line in hanzi with pinyin and a translation in the interface language. A tap on a word SHALL pause the part and show its meaning, its sound and the way to save it. Closing the word SHALL continue from the same moment.

#### Scenario: A word during playback

- **WHEN** the learner taps a word and closes it
- **THEN** the part goes on from the moment of the tap

### Requirement: The picture stays clean and the way out is always there

The series screen SHALL cover the tab bar and SHALL NOT put text over the picture. A tap on the picture SHALL show Back, settings, stop and, on both sides of stop, ten seconds back and ten seconds on; they SHALL leave on their own while the part plays, and SHALL stay while the learner goes on skipping. Every sign SHALL have at least 48 pixels for a finger, also where it is drawn smaller. Back and a sideways swipe SHALL both return to the screen the learner came from. Only Back and the settings SHALL have a card behind their signs. The settings SHALL show the current part, and the other parts only after their dots are touched.

#### Scenario: Leaving a part

- **WHEN** the learner swipes sideways over the text or the picture
- **THEN** the part stops, its place is kept, and the previous screen with its tab bar is shown

### Requirement: Speech can be made slower in two steps

The settings SHALL offer the speeds 0.5×, 0.75× and 1×, keep the choice on the device and use it for every next part. A choice kept before the slower step SHALL stay what it was. The settings SHALL open with the settings sign of the app, on every client in the same place.

#### Scenario: A learner who does not keep up

- **WHEN** the learner chooses 0.5×
- **THEN** the picture, the speech and the marked word go at half the speed in the same voice, in this part and in the next ones

### Requirement: Ten seconds back and on

The signs beside stop SHALL move the part by ten seconds, back and on, on every client the same. What plays SHALL go on playing and what stands SHALL stay. The marked line and the bar SHALL follow at once. Back SHALL stop at the beginning of the part, and on SHALL stop at its last moment, so the end of a part is always played. At the end, and under a message about trouble or the limit, they SHALL NOT be shown.

#### Scenario: A line that was not understood

- **WHEN** the learner touches «ten seconds back» twice while the part plays
- **THEN** it goes on from twenty seconds earlier, the line of that second is marked, and the signs are still there for the next touch

#### Scenario: The end is near

- **WHEN** the part stands five seconds before its end and the learner touches «ten seconds on»
- **THEN** it stands at its last moment, and the question comes only after the learner plays it

### Requirement: The sign on the picture says what it does

The sign in the middle SHALL be stop while the part plays, play while it stands, and «once more» when it has ended. «Once more» SHALL play the part from its beginning. No text SHALL be added to this sign; the two beside it carry only the number 10.

#### Scenario: The part has ended

- **WHEN** a part reaches its end and the learner touches the sign on the picture
- **THEN** the sign was «once more», and the same part plays from its beginning without costing another part

### Requirement: Help is ready before it is asked

A word and the current line SHALL open the same help sheet: compact at first, risen when a question is asked, always with a strip of the picture on top. Ready questions SHALL be answered from checked data in the learner's language, without an AI call and without a limit. A typed question SHALL use the learner's existing AI text limit. While a phone's keyboard is open, the head of the sheet and its field SHALL both be seen.

#### Scenario: A ready question

- **WHEN** the learner taps a ready question
- **THEN** its answer appears at once, also when the AI limit of the day is spent

#### Scenario: A word without data

- **WHEN** the dictionary has no parts for the characters of a word
- **THEN** the question it cannot answer is not offered, and the field stays

#### Scenario: The AI does not answer

- **WHEN** a typed question fails
- **THEN** the sheet says so and keeps the question, and the part can go on

### Requirement: A watched video does not come back by itself

The parts of a series SHALL come in their order. A part watched to its end SHALL count as watched, also when its question is left without an answer, and also before the server has heard of it. The feed and a swipe SHALL NOT bring a watched part. When nothing new is left, the place of the video SHALL say so, with a button under it that shows the watched parts again; that button SHALL stay there. A film SHALL be in the feed once, also when it was brought out in two editions.

#### Scenario: A swipe after three films

- **WHEN** the learner has finished part 1 of one series and turns the page twice in a feed of two series
- **THEN** the other series comes at its own next part, and after it part 2 of the first one

#### Scenario: Nothing new is left

- **WHEN** the learner turns the page behind the last unwatched video, or opens Lenta with everything watched
- **THEN** the place of the video says that there are no new videos for now, and «watch again» under it starts the first watched series from its beginning

#### Scenario: A series is not finished

- **WHEN** every series was shown in this visit and one of them still has parts
- **THEN** the same place also offers to go on watching it

#### Scenario: The learner goes back

- **WHEN** the learner turns the page down
- **THEN** the part that was there before comes back, and nothing moves before the first one

### Requirement: A video that was left does not come back by itself

A video that was started and swiped away SHALL NOT come by itself again, on this visit or a later one; only «go on watching» on the page without new videos SHALL bring it. A video in the middle of which Lenta was closed SHALL come first at the next opening and go on from the same second, once. A video that was on the screen for less than five seconds SHALL come after everything that was not shown yet, and after the second visit not by itself. A part with 90 % of its seconds played SHALL count as watched, and so SHALL a part whose scenes were watched in an older edition of the film.

#### Scenario: A film that did not please

- **WHEN** the learner swipes a video away after ten seconds and opens Lenta the next day
- **THEN** another video is there, and the first one does not come while the learner swipes

#### Scenario: The phone rang

- **WHEN** Lenta is closed in the middle of a video and opened again
- **THEN** the same video goes on from that second

### Requirement: A film that is over goes on with the next video by itself

When the question of a part is answered and its series has no next part, the page SHALL turn to the next video by itself, with the look of a swipe, after the answer could be read; with nothing new left it SHALL turn to the place that says so. It SHALL NOT turn when the series has a next part, when the next video would meet the daily limit, while the app is in the background, or while a sheet, a window or a finger is on the screen; then the way on SHALL stand there to be pressed. For a learner with reduced motion the next video SHALL come without the movement.

#### Scenario: The last part of a film

- **WHEN** the learner answers the question of a film's last part
- **THEN** the answer stays long enough to be read, and the next video comes from below and plays

#### Scenario: The day's parts are spent

- **WHEN** that answer was for the last new part of the day
- **THEN** the page stays, with «another video», and no limit window opens by itself

### Requirement: What people stay with comes first

Inside a level the feed SHALL put the series first of which learners watch a larger share, and the boring ones last; a learner SHALL be one voice for a series, and the accounts that check Lenta SHALL have none. A series with fewer than five voices SHALL NOT be judged and SHALL get every third place. The learner's own level SHALL stay before the level beside it. A level with more than 40 series SHALL lose its most boring ones from the feed, no more than are too many and only with ten voices or more; nothing SHALL be deleted, a learner who has begun such a series SHALL keep it, and it SHALL come back by itself when the reason is gone. Admin SHALL show the number and the state of every series.

#### Scenario: A new film

- **WHEN** one series has just been published and the others of its level are judged
- **THEN** it stands among the first three that are new to a learner of that level, until five learners have met it

#### Scenario: A boring film in a small library

- **WHEN** learners leave a series early and its level has 15 series
- **THEN** it stands last and stays in the feed

### Requirement: Every part ends with one check

A finished part SHALL show one question about its words before the way to the next part. The answers SHALL stand one under another with their text in the middle. The client SHALL say at once whether an answer is right, without waiting for the server, and SHALL send it behind, again until it has arrived; the start of the next part SHALL wait for it. The server SHALL grade the answer itself and SHALL count only the first one. Only that answer SHALL be able to change the review schedule of a word.

#### Scenario: A lookup is not a mistake

- **WHEN** a learner opens the same word five times and answers nothing
- **THEN** its review schedule and the Mistakes section do not change

#### Scenario: An answer without a connection

- **WHEN** the learner answers while the server cannot be reached
- **THEN** the right answer is shown at once, the learner goes on, and the answer is sent when the connection is back

#### Scenario: The finish is sent twice

- **WHEN** the client repeats a finish request after a lost answer
- **THEN** the part is counted once and the first answer stays

### Requirement: New parts are limited by the account's access

The server SHALL decide whether a new part may start, by the daily limit of the account's access. A part that was started SHALL stay free to watch again. A client SHALL NOT decide the limit, and a build from Google Play SHALL NOT show a purchase offer.

#### Scenario: The free limit is spent

- **WHEN** a free learner has used today's new parts and asks for one more
- **THEN** the limit window of the app opens over the part that waits, with the words of Lenta, and after it is left the learner sees when the next part opens, and earlier parts still play

#### Scenario: The window is ready before it is needed

- **WHEN** the last free part of the day starts
- **THEN** the server's answer carries the refusal of the next one with its offer, the client loads the window and its plans while the video plays, and the tap on the next part opens it without waiting for the network

#### Scenario: Access has changed on another device

- **WHEN** the window opened from the refusal that came ahead, and the server now lets the learner in
- **THEN** the part is open under the window

#### Scenario: Limit inside a part

- **WHEN** the limit is reached by the part that is playing
- **THEN** that part plays to its end, with its check

### Requirement: Viewing costs the application server no media and no AI

Media SHALL be delivered from a separate media host. Watching, tapping words and opening prepared answers SHALL NOT call an AI or speech provider and SHALL NOT transcode; only a question typed by the learner may. Tapping words SHALL NOT send a request per tap for measurement.

#### Scenario: Ten taps in a part

- **WHEN** a learner opens ten words in one part
- **THEN** they reach the server together, in the single request that finishes the part

### Requirement: The feed does not slow the course

Opening the course SHALL NOT download the code or the media of the feed for a learner who has not opened it and is not asked to try it. For the others its code, its feed and the beginning of its first video MAY come after the course is drawn and idle. Of the videos that can come next only the beginnings, and the rest of the next part of the series, SHALL be loaded ahead, only while the part on the screen has enough, and none when the learner's device asks to save data.

#### Scenario: A learner who never opens the tab

- **WHEN** the course opens and the learner stays on it
- **THEN** no request for the feed, its code or its media is made

#### Scenario: A learner who comes back to the tab

- **WHEN** the learner opened the feed on an earlier visit and the course page has been idle for a moment
- **THEN** the feed opens from what is already on the device

### Requirement: A slow connection still plays

A video SHALL start with what has arrived and load on while it plays. Every part SHALL have a light copy; a video that stands still SHALL go on with it from the same second, and the next parts SHALL begin with it until the connection is good again. A video that still receives data SHALL NOT be reported as failed.

#### Scenario: The connection gets weak in the middle of a part

- **WHEN** the video stands still for more than two and a half seconds, or for the second time in the part
- **THEN** its light copy goes on from that second without a question to the learner

### Requirement: The next video starts at once

The beginnings of the two videos that can come next, by a swipe and by «go on watching», SHALL wait on the device when the connection allows it, and the next part of the series whole. A device that cannot play a video in pieces SHALL get it as a file from the same second.

#### Scenario: The internet is gone between two parts

- **WHEN** the next part has been loaded ahead and the learner opens it without a connection to the media host
- **THEN** it plays

#### Scenario: A swipe

- **WHEN** the part on the screen has some seconds ready ahead and the learner swipes to another series
- **THEN** its video starts from the device and the rest of it comes while it plays

#### Scenario: A phone that takes no pieces

- **WHEN** the player refuses the pieces of a video or shows nothing of them
- **THEN** the same part goes on from its file without a question to the learner, and the failure is reported as recovered

### Requirement: Use and failures are visible to the owner

Admin SHALL show reach, finish, continuation, return and first-answer results by platform, from records the server wrote for a signed-in account. A media, feed or save failure SHALL reach the Admin Inbox without the learner's words or answers.

#### Scenario: The media host is down

- **WHEN** a part receives no data for 10 seconds while the device is online
- **THEN** the learner can retry or go to another series, and one grouped failure appears in the Inbox

### Requirement: Learners say what is good and bad about Lenta

The existing feedback SHALL ask about Lenta with its two questions, one good and one bad side, and with answers of Lenta's own: in the bot's chat for a Telegram learner, in the existing window on the PWA and Android. The last answer of both questions SHALL let the learner write. The window SHALL have one way out on each screen: close on the first one, back after it. The answers SHALL be kept with their topic, apart from the numbers of the ordinary feedback, and shown in Admin by client.

#### Scenario: Three parts are watched

- **WHEN** a learner on Android finishes the third part and leaves Lenta
- **THEN** the existing window asks what was good and what was bad about Lenta, and Admin counts the answer under Android

#### Scenario: An answer without a connection

- **WHEN** the learner answers and the server cannot be reached
- **THEN** the thanks are shown at once, and the answer is sent again behind the learner's back

### Requirement: Lenta is asked about rarely and in time

The question SHALL come to a learner who finished three parts, or who tried Lenta between one and fourteen days ago. It SHALL be asked at most twice and answered once for the account. A learner SHALL get at most one feedback question of any kind a day.

#### Scenario: The ordinary question of the same day

- **WHEN** the ordinary feedback was asked today
- **THEN** Lenta is not asked about until another day

### Requirement: Only a complete part can be published

Publishing SHALL refuse a part without all three translations, without its light copy, with a word that has neither a dictionary row nor its own pinyin and meanings, with wrong times, without sound, or over the size limit. A published part SHALL be hideable without a client release.

#### Scenario: A missing Tajik line

- **WHEN** one line has no Tajik translation
- **THEN** the part is not published and the reason names the line

#### Scenario: A film the owner gives

- **WHEN** the owner gives a video and names no maker
- **THEN** the part can be published, and the learner sees no name

#### Scenario: A maker who must be named

- **WHEN** the owner names a maker or a licence
- **THEN** the settings of the part show them to the learner

### Requirement: A part is long enough for a scene

A part cut from a film SHALL take about one to one and a half minutes and SHALL end between two lines. The last part of a film MAY take up to 100 seconds, so that no crumb is left behind it. A clip that is a whole story by itself SHALL stay one part of a series of its own, up to 180 seconds and 80 lines. When a published series gets longer parts, it SHALL come out under a new id with every line, translation and frame of the old one, and the old parts SHALL leave the feed while their records stay.

#### Scenario: A film of eleven and a half minutes

- **WHEN** the tool divides a film of 692 seconds
- **THEN** it makes nine parts, none of them shorter than a minute

#### Scenario: Three clips of two minutes

- **WHEN** the owner gives three clips and asks for each of them whole
- **THEN** each comes out as its own series of one part, from its first second to its last, and none of them is divided or joined

#### Scenario: A series gets longer parts

- **WHEN** neighbouring parts of a published series are joined
- **THEN** the sound goes on over the seam without a hole, and the learner meets the film once, from its first long part

### Requirement: A part is opened by its own command

A new part SHALL be hidden from learners until it is complete and opened by its own command. The accounts that check Lenta SHALL see hidden parts that have their media, of any level. A video given by the owner is the word to open its parts, unless the owner asks to see them first.

#### Scenario: A part that waits for the owner

- **WHEN** a part is published and not yet opened
- **THEN** a checking account can play it on a real phone, and no other account receives it

### Requirement: Lenta is shown once as a new section

A learner who can open Lenta and has not watched it SHALL get one window in the middle of the course home: a film's picture, the name on one line, at most two short lines under it and, last, one button that opens Lenta. It SHALL come once for the account on every device, never on the account's first day, never without a series the learner gets by level, and never beside another window. It SHALL be closable without opening Lenta.

#### Scenario: Lenta is opened for everybody

- **WHEN** a learner with a series for the level opens the course after the switch
- **THEN** the window is shown, its button opens Lenta, and the opening is counted as made from the course

#### Scenario: A second device

- **WHEN** the window was seen in the Mini App and the learner opens the Android app
- **THEN** it does not come again

#### Scenario: Lenta was found without it

- **WHEN** the learner started a part before the window came
- **THEN** no window is shown

### Requirement: Saved words belong to the account

A saved word SHALL appear in the dictionary under «Saved» on every device of the account and SHALL be deleted with it. Saving SHALL NOT change the review schedule, XP or Mistakes. Reaching the limit of saved words SHALL be said.

#### Scenario: Two devices

- **WHEN** a learner saves a word in Lenta on Android and opens the dictionary in the PWA
- **THEN** the word is under «Saved»

#### Scenario: Another account on the same phone

- **WHEN** a second account signs in
- **THEN** the first account's saved words are not shown
