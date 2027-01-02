# Design

Audited on `main` `8a6f4458` by reading the code; the dependency graph tool was not available. The look is the approved mock in `docs/learning-retention/story-series/prototype` (owner, 2026-12-25). What the mock shows is not repeated here.

## Context

| Fact in the code | Consequence |
|---|---|
| Practice is closed as a whole tab without HSK 3.0 access, AI Voice is not (`App.show`) | The lock moves from the tab to the tools |
| `tab=mashq` and `tab=voice` live in pushes, the service worker, reminders, widgets and standalone pages | Both ids stay for good |
| Friends was opened with two settings and one field of the course map (`COURSE_FRIENDS_*`, `MAP.friends`) | The same pattern; no new switch system |
| New entries already announce themselves (`newTag`, `HskNewLabel`) | No separate note about the move |
| `course_word_mastery` and `course_mistake_targets` know what waits today | The numbers on the cards are two indexed counts |
| One row of `course_miniapp_events` costs 2–3 KB with its indexes | Taps and views never become event rows |
| `hanzi-parts.json` and `hsk-examples.json` explain all 1055 characters of HSK 1–4 in three languages, 643 of 664 of HSK 3.0 | Ready answers about a word need no AI |
| Android has no WebView, but has Media3 | A part is a plain video file |

Outside the code (read 2026-12-26, through a search): YouTube forbids charging for its embedded player and putting anything over it, and Russia has been blocking YouTube completely since February 2026. So a part is always our own file (section 3).

## Goals / Non-Goals

**Goals:** the learner comes back for the next part and remembers its words; the course loses no lessons; a view costs the application server two small requests, and a third when it is not watched to its end; a new series needs no client release.

**Non-Goals:** the most watch time, a social feed, a choice of quality for the learner, watching offline.

## Decisions

### 1. Switch and tabs

`COURSE_STORIES_ENABLED` and `COURSE_STORIES_ALLOWLIST`, as Friends has. An open account gets the field `training` in the course map: the words due for recognition and pronunciation, and the open mistakes. The field is both the switch and the numbers.

`voice` is the id of Trenirovka, `mashq` opens the same page, `stories` is new. The map comes after the first frame, so the device remembers the last answer and draws the tabs from it; they change place once, not on every launch.

The path is owner's account → testers → everybody. *Rejected:* shares of 20 % and 50 %: with today's number of learners they would prove nothing and need a second mechanism.

### 2. Ready phrases

They are not in the owner's layout, so Trenirovka has no card for them. Their files stay until the switch is open for everybody, because older Android versions and the closed state still use them. Then they are removed with the old tabs, after the owner's word (task 6.3).

### 3. A part

- **File:** MP4, H.264, 720 wide and 404–608 high, 30 fps, AAC mono 64 kbit/s, fast start, one to one and a half minutes (owner, 2026-12-27; the last part of a film and a short clip may differ, 10–100 seconds; a clip that is whole by itself stays one part of up to 180 seconds: owner, 2027-01-02), at most 95 KB a second (about 5 MB for a part, 1.5 MB for its light copy). Poster: WebP, at most 40 KB. The name contains the content hash. A second, light copy has the same picture 480 wide at about 150 kbit/s (section 3a). The height is that of the clip: a wide film gets a lower picture and more text under it, and nothing is cut off without need.
- **Layer:** lines with times; words with pinyin, meaning and their dictionary rows; the translation in the asked language; one to three ready questions with answers per line; the end question. It comes with the feed, about 5 KB compressed a part, so nothing on the screen needs another request. The check comes with Start: its word depends on what the learner looks up, and the right answer never travels before the learner has answered.
- **Whose film it is:** what the owner gives counts as the owner's own (decision of 2026-12-26), so nothing is asked and nothing is shown. A maker or a licence that must be named has fields in the series; the learner sees them in the settings of the part.
- **Text:** one file per series in `app/course_content/stories`, checked and completed by `scripts/story_part.py`. `levels` names one level of a course, or the same level of both courses (HSK 1 and HSK 3.0 1). A series without a media host in the settings (`COURSE_STORIES_MEDIA_URL`) is not shown.
- **Host:** a public R2 bucket on the existing zone, without egress fees. Cloudflare documents that Safari can refuse cached MP4 answers with weak ETags, so every upload is read back and refused with a weak ETag, and one file plays on a real iPhone from there before Lenta opens. Bucket `hsk-ai-lenta-media` in Eastern Europe, address `https://media.hskai.app`, opened 2026-12-26. Fallback: the application volume. Android's `MediaUrl` gets the host by name.

*Rejected:* our web animation in the clients (Android would need a second drawing engine); an embedded YouTube player (its rules, no clean picture, blocked in Russia, a video can disappear).

### 3a. A slow connection, and no waiting between two videos

A plain MP4 with its index in front already starts with what has arrived. Four things keep it going:

- **The light copy.** The client takes it when the phone reports a slow line or data saver, or when the video stood still here before, for 2.5 seconds or twice in a part; in the middle of a part it goes on from the same second. The full copy comes back when a part loaded ahead arrived at 150 KB a second or more. An iPhone reports nothing about its connection, so what the player sees itself decides.
- **What can come next starts from the device** (owner, 2026-12-27: the first opening and the next part felt slow). Two videos can come next: the one a swipe brings and the next part of the series. A video is published once more in pieces of half a second (`flow`, the same frames; the tool writes their times itself, because FFmpeg's own made a browser drop every twentieth), which a web page gives to its one player with MediaSource (ManagedMediaSource on an iPhone from iOS 17.1). One request at a time, in this order: the part on the screen until six seconds are ready ahead; the first 480 KB (170 KB of a light copy), some seven seconds, of the two that can come next; the part on the screen until forty seconds are ready; the rest of the next part of the series. What has arrived is never thrown away when a part is opened, and at most four videos are kept. The fetch stops when the part on the screen needs the line, and when the learner leaves. It needs the bucket's CORS answer.
- **A phone that takes no pieces** (iOS before 17.1, a refused request, a player that shows nothing for 2.5 seconds) gets the file from the same second, and the next part of the series is fetched whole as before. After the third time the phone is not asked again. Android has no pieces: its player reads any part of a file, so the first 600 KB of the video a swipe brings go into its cache, then the whole next part.
- **The first opening.** For a learner who has opened Lenta before, or who is shown the window about it, its code, its feed and the beginning of its first video come while the course page is idle; the answer is used for five minutes. Nobody else loads anything.
- **Patience.** «The video did not open» comes after 10 seconds without data, not without a picture.

What is asked for ahead crosses the count of the part on the screen, so its answer does not change how many parts are left today.

*Rejected:* a second hidden player (an iPhone does not load it, and allows sound only for the element a tap has started); whole files of both videos (three times the data of a learner who only swipes); HLS or DASH with short pieces: parts of a minute or so do not need it, Android WebViews need 100 KB of code for it, and it brings many small files; a quality menu: the learner should not have to think about it.

### 4. One help sheet

The word and the line open the same sheet with the same parts: ready questions, answers, a field. Ready answers are data. A typed question goes to `AssistantService` with the lines up to the current one as context, under the existing limit `ai.text`. All three surfaces use one Lenta route, so the context is written by the server and not by a client; the client repeats the same request until the answer is there, and one id is one question.

The small question inside a word's answer is graded on the device and sent nowhere. Only the check at the end of a part counts, so there is one way for an answer to reach spaced repetition.

### 4a. Under a finger (owner, 2026-12-26)

- **The page turns like a feed of short films.** The part on the screen moves with the finger, and the next series comes right behind it: its picture and the shape of its text. A pull of 16 % of the screen or a throw turns it, less brings it back. Up brings another series at its own next part, «go on watching» the next part of the same one; down brings back what was there before (owner, 2026-12-27). What a visit has shown does not come a second time; what was watched to its end or swiped away does not come by itself at all (section 5a). Behind the last one the place of the video says that nothing new is left, with the button to watch again. The client keeps this list itself: it knows of a finished part before the server does. There is no "Another video" button in the settings; it stays at the end of a part and beside a failure, for those who do not swipe.
- **An answer does not wait.** The start of a part brings the place of the right answer with the check, so the client colours it at once. The answer goes behind and is repeated until it has arrived; the start of the next part goes after it, because the server opens a part only behind a finished one. An answer that was still on its way when the page was closed is lost, and the part is simply asked again. A question left without an answer sends the end of the part alone, so the video does not come back; it can still be answered once later.
- **A film that is over goes on by itself** (owner, 2027-01-02). Its last question is answered, the answer stays to be read (0.8 s, after a mistake 2 s), and the page turns up as under a finger, only slower (0.42 s), to the video a swipe would bring, or to the place that says that nothing new is left. Three things stop it. A next part of the same film: «go on watching» stays the learner's own choice, as before. The limit: it turns only while a new part is left today or the next video was begun before, so the limit window is opened by a wish and never by a turn. And nobody watching: a page in the background, an open sheet or window, a finger on the screen. Then the way on stands there as before. At most one video starts unasked, because its own question waits for an answer. With reduced motion the next one is simply there.
- **The keyboard is measured on the page itself.** An iPhone moves the page up behind the keyboard; Telegram makes the page lower, and `innerHeight` hears of that later. So only the box of the screen and the seen part of the page count.
- **Nothing changes colour while it loads.** What needs no data is there from the first frame, and an empty place has the shape of what comes.

### 5. Server

One router factory for the three surfaces (the `course_friends.py` pattern):

| Request | Does |
|---|---|
| Feed | Up to 40 series by name, the full layer of the next 2 parts, what is left today; a series and a part can be asked for by name |
| Start | Checks the order and the limit of a new part, writes the row, gives the check with the place of its right answer |
| Finish | First answer of the check and the looked-up words, once; safe to repeat |
| Seen | What became of videos that are not over: the seconds that were played, and the second Lenta was closed at; without it the video was swiped away. Up to 20 at once, safe to repeat and to come late |
| Words | The saved words, with a description of those the dictionary does not have; sets or clears one |
| Ask | A typed question (section 4) |

**Order of the feed:** the series in progress; then those new to the learner, then those that were on the screen for a moment; in both those of the learner's level, then those of the level beside it (`BESIDE`: HSK 2 for HSK 1, HSK 3 for HSK 4; the owner, 2026-12-27, before Lenta opened for everybody), each arranged by what people stay with and by the words (section 5a). Behind them, and not by themselves, those that were swiped away and those watched to the end. The file of a series still names only the level it is made for, so the check of its words does not change. A swipe takes the next one that has a part for it.

**Tables:** `story_part_progress` (learner + series + part: platform, started, finished, first answer), `story_part_views` (the same key: the share that was played, the second to go on from, the visits it was swiped away on, the last time) and `user_words` (learner + word: saved time, number of lookups, last lookup). All are bounded by the content and by 500 saved words, so no clean-up job is needed: a row of views takes 120 bytes with its index, one for each video a learner has met, never one for each view. All go with the account on deletion and reset.

**Learning:** the first answer goes to `CourseWordMasteryService.apply_results(source="story")`, which moves a word only when it is due. Three lookups of a word make it the word of a later check that has it among its answers; a right answer sets the count back. Looking, tapping and saving move nothing. No XP and no streak: watching must not replace a lesson.

**Limit:** action `story.part` in the existing configuration, free 3 new parts a day, trial 10, Pro without a limit; watching again is free. One entry in `DOORS`, closed until the owner opens it.

**The limit window (owner, 2026-12-27):** Lenta has no limit screen of its own. A refused part opens the one limit screen of the app at once, with Lenta's words (`limitPro.story.*`); on Google Play its own screen. The offer window comes only when the owner opens the door `story_part`. So that nobody waits, `start` of the last free part and a feed without a part left carry the same refusal ahead (`limit`); it is good for five minutes, until its reset and until the access changes. The client loads the window's code and plans when the video on the screen has enough ahead. The start is asked all the same behind the window: it counts the reached limit, and it opens the part when Pro came on another device. Under the window stay the picture of the part, when the next one opens, and the way to the watched ones.

### 5a. Nothing comes back, and what people stay with comes first (owner, 2027-01-02)

The owner asked for four things: the next video by itself after the last question (section 4a); a watched video never again; the videos that hold people and those that do not, found by the feed itself; the good ones up, the boring ones down, and taken out little by little once there are very many. «Like Instagram's, but not as complex.» So these are plain counts that can be explained in a sentence, not a model.

**Why a watched video came back.** (1) A part that was started and swiped away counted as «in progress», so its series stood first at every opening. (2) A video passed by within five seconds left no trace, and the order is fixed, so the same one was first again the next time. (3) On 2026-12-27 the films came back with longer parts under new ids, and scenes watched in the old edition were new again.

| What happened | What the feed does |
|---|---|
| Played to its end, or 90 % of its seconds | Watched: never again by itself. «Watch again» stays for who wants it |
| Started (five seconds) and swiped away | Left: never again by itself. «Go on watching» on the page without new videos still brings it |
| Lenta was closed in the middle | First at the next opening, once, from the same second. Closed again within five seconds, it is left |
| On the screen for less than five seconds | After everything not shown yet; swiped away on a second visit, it is left. Ten minutes are one visit |
| 80 % of its lines are in old parts that were watched | Watched: the scenes are found by their lines, because the editions are cut in different places. Watching it again is free, as with any watched part |
| An app that does not tell how a part was left | Started and not finished is left |

**What people stay with** (`story_interest.py`) is the share of a video that was played, 100 % at its end. One learner is one voice for a series, the average of the parts they met; the accounts that check Lenta have none. Few voices prove little, so five average ones are always added to the real ones, and a series is judged only from five real voices on. 60 % and more is good, under 40 % boring: the lines of section 7. The share before this change is known only as finished or not; an unfinished part of an app that does not tell its seconds counts as nothing, for every series alike.

**The order** of the series that are new to a learner, inside one level: the better ones first, in steps of ten points, and within a step the words decide (85–95 % known, then more words due for review). Every third place belongs to a series nobody can judge yet, so a new film gets its voices. The boring ones stand last. A learner's own level always goes before the level beside it: a film people like does not help who cannot follow it.

**Taken out.** A level is full with more than 40 series of its own, as many as one feed names. Then, and only then, as many leave it as there are too many, the most boring first, and only with at least ten voices. Nothing is deleted: the file, the videos and the records stay, whoever has begun such a series keeps it, and it is back by itself when the level is no longer full or the number has changed. `"keep": true` in its file holds a series in the feed whatever the number says. On 2027-01-02 HSK 2 has 15 series and HSK 3 five, so nothing leaves yet.

**The cost.** The numbers of all learners are read once in ten minutes by each process and used for every feed meanwhile; a feed reads one short table more. Admin shows them in the panel «Қайси сериал ушлаб туряпти» (Overall, all time): learners, average share, state.

*Rejected:* likes or a button «not interesting» (a third thing to press in a place where nobody presses anything); a personal model (with this number of series and learners there is nothing to learn from yet); a score of finishes alone (a clip of two minutes loses to one of forty seconds, and a swipe after five seconds counts like one before the end); deleting files by itself (it cannot be undone, and the number may be wrong); an event for every view (2–3 KB each, and the disk is small).

### 6. Budgets

| What | Limit |
|---|---|
| Course first paint | No new request; two indexed counts in the map, only for an open account |
| Lenta module | Loaded on the first visit; 27 KB compressed (25 until 2027-01-02: what became of a video and the turn by itself take one) |
| Feed | 40 KB compressed; at most 12 reads, the same number for any number of series; one of them is made once in ten minutes for everybody |
| What became of a video | One small request behind the learner's back, 1.5 s after a swipe and together for quick ones; nobody waits for it |
| First picture | The poster in reserved space, no layout shift |
| Video start after a tap | p75 1.5 s in the lab, 2.5 s in the field |
| Preloading | Seven seconds of the two videos that can come next, then the rest of the next part of the series; the video on the screen comes first; never with data saver |

The first plan said 4 SQL statements for the feed. The rules it follows (who the learner is, the free policy, the limit, progress, level, due words, saved words) are each one short read of rows of one learner, and they stay in the services that own them. `tests/test_story_series.py` holds the number.

One `<video>` element serves the whole feed: iPhone allows sound only for an element the learner has started.

### 7. Analytics Impact

Flow `story_series`, read from `story_part_progress` and, for what people stay with, `story_part_views`; sections `stories` and `voice` in the existing `practice_section_opened`. Decision after four weeks with at least 100 learners who opened Lenta:

| Number | Continue | Stop and rethink |
|---|---|---|
| Finished ÷ started, part 1 | 60 % or more | under 40 % |
| Part 2 ÷ finished part 1 | 50 % or more | under 30 % |
| A new part on the next day | 25 % or more | under 12 % |
| First answer right | 60–85 % | outside 45–95 % |
| Lessons and voice calls per active learner | not lower | 10 % lower |
| Media failures | under 1 % | over 2 % |

`hub` starts to count Trenirovka and `voice` becomes a card of it; Admin names the date of the change, old rows are not rewritten.

What learners say: `bot_feedbacks.topic = 'stories'`, written by the existing feedback on every client and left out of its ordinary numbers; the panel «Лента» counts the good and bad sides by `submitted_platform`.

How the new look is received: the first round of the scheduler with `COURSE_STORIES_ENABLED` keeps the moment in `bot_settings.course_stories_opened_at`. The panel «Янги кўриниш: олдин ва кейин» then compares equal whole days (whole weeks from the first one on, four at most) from records that exist already. It is Overall only: one account may use several clients, and before the change the same tabs did not exist. It is a comparison in time, not a controlled test, so a first small difference proves nothing.

### 8. Monitoring Impact

Feature `story_series`, one `ROUTE_MAP` line per route, existing codes only: `load_failed` (feed; media after 10 s without data while online), `save_unconfirmed` (finish), `api_5xx`, crashes. What became of a video (`seen`) is not promised to the learner, so a client does not report its loss; an error of the route itself is reported by the server. A report carries the series and part, never words or answers. Trenirovka itself adds no failure of its own: every tool keeps its feature.

The existing feature `feedback` tells of an answer that never reached the server after the learner was thanked: `save_unconfirmed` from the client, once, after its last attempt and only with a network; `server_exception` from the route.

### 9. Content

The owner gives a film, an agent brings it out by `.agents/skills/hsk-ai-lenta-clip/SKILL.md`. One tool does what a machine can: partitions the entire narrative without gaps or reordered scenes (owner correction, 2026-12-27; post-story credits excluded after inspecting the precise story endpoint), converts it without cropping or replacing its sound, hears its lines (a free model on the machine itself, no key, nothing is sent), splits them into words with pinyin, adds what the dictionary knows, and names every gap. The agent reads the plan as a viewer and corrects it, then writes the translations, the ready questions and the check.

A found clip is not written for our dictionary, so a word outside it is allowed with its own pinyin and meanings; its sound comes once from the app's voice and is kept. The new-word share is descriptive. It never rejects material or removes part of the film. Narrative songs, titles, silence and original language remain. Closing credits, their names/roles and credit-only end animations are not study material. Preserve any final dialogue that overlaps credits, cover only its credit pixels, and cut after the last story line. Record the inspected story endpoint in split/make. Only the owner may request additional edits. The check asks only words of the course, because its answer moves a review.

A published part is hidden until it is opened by its own command; giving the film is the word to do that. Until then only the accounts of `COURSE_STORIES_ALLOWLIST` get it, of any level. One field hides a part or a series again. Another one, `replaced_by`, names the whole film that takes the place of a shorter copy: nobody gets the copy, not even the accounts that check, and its records keep their name in Admin. The same way a series gets longer parts: `join` puts its published neighbouring parts together under a new id, without the film. The frames are copied as they are, the texts stay, and the question of the last short part is the question of the long one. Lenta opens for testers with 3 finished series.

## Risks / Trade-offs

- **Too little content** → the switch stays closed below 3 finished series.
- **Somebody else claims a film** → the owner confirms the right to a film by giving it and answers for it, so agents neither ask nor warn; one field hides a part at once.
- **A machine mishears a line** → the agent reads every line against the frames and names what it was not sure about; one edit corrects it.
- **Lenta takes time from lessons** → no XP, a daily number, a guard number with a stop.
- **AI Voice gets less visible** → it is the first and largest card of the centre tab; a guard number.
- **A good film sinks by a few early swipes** → five average voices beside the real ones, no judgement under five, every third place for the new ones, and `keep`.
- **A new part starts unasked and is taken from the day's limit** → at most one, its question waits; never the limit window; only parts watched for five seconds count.
- **Few learners** → the numbers show a direction; the owner's own check on phones counts too.

## Migration Plan

Each stage of `tasks.md` can be released with the switch closed. No step needs a database downgrade.

## Open Questions

- Which film comes first (task 5.1).
- The name of the centre tab in Tajik: «Тренировка» or «Тамрин». «Тренировка» is used until the owner says otherwise.
