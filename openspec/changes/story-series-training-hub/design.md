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

**Goals:** the learner comes back for the next part and remembers its words; the course loses no lessons; a view costs the application server two small requests; a new series needs no client release.

**Non-Goals:** the most watch time, a social feed, a choice of quality for the learner, watching offline.

## Decisions

### 1. Switch and tabs

`COURSE_STORIES_ENABLED` and `COURSE_STORIES_ALLOWLIST`, as Friends has. An open account gets the field `training` in the course map: the words due for recognition and pronunciation, and the open mistakes. The field is both the switch and the numbers.

`voice` is the id of Trenirovka, `mashq` opens the same page, `stories` is new. The map comes after the first frame, so the device remembers the last answer and draws the tabs from it; they change place once, not on every launch.

The path is owner's account → testers → everybody. *Rejected:* shares of 20 % and 50 %: with today's number of learners they would prove nothing and need a second mechanism.

### 2. Ready phrases

They are not in the owner's layout, so Trenirovka has no card for them. Their files stay until the switch is open for everybody, because older Android versions and the closed state still use them. Then they are removed with the old tabs, after the owner's word (task 6.3).

### 3. A part

- **File:** MP4, H.264, 720 wide and 404–608 high, 30 fps, AAC mono 64 kbit/s, fast start, 10–75 seconds, at most 95 KB a second (3 MB for half a minute, usually half of that). Poster: WebP, at most 40 KB. The name contains the content hash. A second, light copy has the same picture 480 wide at about 150 kbit/s (section 3a). The height is that of the clip: a wide film gets a lower picture and more text under it, and nothing is cut off without need.
- **Layer:** lines with times; words with pinyin, meaning and their dictionary rows; the translation in the asked language; one to three ready questions with answers per line; the end question. It comes with the feed, about 5 KB compressed a part, so nothing on the screen needs another request. The check comes with Start: its word depends on what the learner looks up, and the right answer never travels before the learner has answered.
- **Whose film it is:** what the owner gives counts as the owner's own (decision of 2026-12-26), so nothing is asked and nothing is shown. A maker or a licence that must be named has fields in the series; the learner sees them in the settings of the part.
- **Text:** one file per series in `app/course_content/stories`, checked and completed by `scripts/story_part.py`. `levels` names one level of a course, or the same level of both courses (HSK 1 and HSK 3.0 1). A series without a media host in the settings (`COURSE_STORIES_MEDIA_URL`) is not shown.
- **Host:** a public R2 bucket on the existing zone, without egress fees. Cloudflare documents that Safari can refuse cached MP4 answers with weak ETags, so every upload is read back and refused with a weak ETag, and one file plays on a real iPhone from there before Lenta opens. Bucket `hsk-ai-lenta-media` in Eastern Europe, address `https://media.hskai.app`, opened 2026-12-26. Fallback: the application volume. Android's `MediaUrl` gets the host by name.

*Rejected:* our web animation in the clients (Android would need a second drawing engine); an embedded YouTube player (its rules, no clean picture, blocked in Russia, a video can disappear).

### 3a. A slow connection

A plain MP4 with its index in front already starts with what has arrived. Three things keep it going:

- **The light copy.** The client takes it when the phone reports a slow line or data saver, or when the video stood still here before, for 2.5 seconds or twice in a part; in the middle of a part it goes on from the same second. The full copy comes back when a part loaded ahead arrived at 150 KB a second or more. An iPhone reports nothing about its connection, so what the player sees itself decides.
- **The next part whole on the device.** When the part on the screen has arrived (or 12 seconds are ready ahead), the next one is fetched as one piece and plays from memory. The hidden second player of the first version did not load on an iPhone. The fetch stops when the part on the screen needs the line, and when the learner leaves. It needs the bucket's CORS answer.
- **Patience.** «The video did not open» comes after 10 seconds without data, not without a picture.

*Rejected:* HLS or DASH with short pieces: parts of half a minute do not need it, Android WebViews need 100 KB of code for it, and it brings many small files; a quality menu: the learner should not have to think about it.

### 4. One help sheet

The word and the line open the same sheet with the same parts: ready questions, answers, a field. Ready answers are data. A typed question goes to `AssistantService` with the lines up to the current one as context, under the existing limit `ai.text`. All three surfaces use one Lenta route, so the context is written by the server and not by a client; the client repeats the same request until the answer is there, and one id is one question.

The small question inside a word's answer is graded on the device and sent nowhere. Only the check at the end of a part counts, so there is one way for an answer to reach spaced repetition.

### 5. Server

One router factory for the three surfaces (the `course_friends.py` pattern):

| Request | Does |
|---|---|
| Feed | Up to 40 series by name, the full layer of the next 2 parts, what is left today; a series and a part can be asked for by name |
| Start | Checks the order and the limit of a new part, writes the row, gives the check |
| Finish | First answer of the check and the looked-up words, once; safe to repeat |
| Words | The saved words, with a description of those the dictionary does not have; sets or clears one |
| Ask | A typed question (section 4) |

**Order of the feed,** a plain sort: the series in progress; then those of the learner's level with 85–95 % known words; among them more words due for review. A swipe takes the next one.

**Tables:** `story_part_progress` (learner + series + part: platform, started, finished, first answer) and `user_words` (learner + word: saved time, number of lookups, last lookup). Both are bounded by the content and by 500 saved words, so no clean-up job is needed. Both go with the account on deletion and reset.

**Learning:** the first answer goes to `CourseWordMasteryService.apply_results(source="story")`, which moves a word only when it is due. Three lookups of a word make it the word of a later check that has it among its answers; a right answer sets the count back. Looking, tapping and saving move nothing. No XP and no streak: watching must not replace a lesson.

**Limit:** action `story.part` in the existing configuration, free 3 new parts a day, trial 10, Pro without a limit; watching again is free. One entry in `DOORS`, closed until the owner opens it.

### 6. Budgets

| What | Limit |
|---|---|
| Course first paint | No new request; two indexed counts in the map, only for an open account |
| Lenta module | Loaded on the first visit; 25 KB compressed |
| Feed | 40 KB compressed; at most 10 reads, the same number for any number of series |
| First picture | The poster in reserved space, no layout shift |
| Video start after a tap | p75 1.5 s in the lab, 2.5 s in the field |
| Preloading | The next part only, after the current one has arrived, never with data saver |

The first plan said 4 SQL statements for the feed. The rules it follows (who the learner is, the free policy, the limit, progress, level, due words, saved words) are each one short read of rows of one learner, and they stay in the services that own them. `tests/test_story_series.py` holds the number.

One `<video>` element serves the whole feed: iPhone allows sound only for an element the learner has started.

### 7. Analytics Impact

Flow `story_series`, read from `story_part_progress`; sections `stories` and `voice` in the existing `practice_section_opened`. Decision after four weeks with at least 100 learners who opened Lenta:

| Number | Continue | Stop and rethink |
|---|---|---|
| Finished ÷ started, part 1 | 60 % or more | under 40 % |
| Part 2 ÷ finished part 1 | 50 % or more | under 30 % |
| A new part on the next day | 25 % or more | under 12 % |
| First answer right | 60–85 % | outside 45–95 % |
| Lessons and voice calls per active learner | not lower | 10 % lower |
| Media failures | under 1 % | over 2 % |

`hub` starts to count Trenirovka and `voice` becomes a card of it; Admin names the date of the change, old rows are not rewritten.

### 8. Monitoring Impact

Feature `story_series`, one `ROUTE_MAP` line per route, existing codes only: `load_failed` (feed; media after 10 s without data while online), `save_unconfirmed` (finish), `api_5xx`, crashes. A report carries the series and part, never words or answers. Trenirovka itself adds no failure of its own: every tool keeps its feature.

### 9. Content

The owner gives a film, an agent brings it out by `.agents/skills/hsk-ai-lenta-clip/SKILL.md`. One tool does what a machine can: finds the parts of a long film (talk, feelings, laughter, questions, changes of the picture; whole sentences; an open end), cuts and converts them, hears its lines (a free model on the machine itself, no key, nothing is sent), splits them into words with pinyin, adds what the dictionary knows, and names every gap. The agent reads the plan as a viewer and corrects it, then writes the translations, the ready questions and the check.

A found clip is not written for our dictionary, so a word outside it is allowed with its own pinyin and meanings; its sound comes once from the app's voice and is kept. A part passes when at least half of its words belong to the level. The check asks only words of the course, because its answer moves a review.

A published part is hidden until it is opened by its own command; giving the film is the word to do that. Until then only the accounts of `COURSE_STORIES_ALLOWLIST` get it, of any level. One field hides a part or a series again. Lenta opens for testers with 3 finished series.

## Risks / Trade-offs

- **Too little content** → the switch stays closed below 3 finished series.
- **Somebody else claims a film** → the owner answers for what is given; the agent names a foreign mark in the picture; one field hides a part at once.
- **A machine mishears a line** → the agent reads every line against the frames and names what it was not sure about; one edit corrects it.
- **Lenta takes time from lessons** → no XP, a daily number, a guard number with a stop.
- **AI Voice gets less visible** → it is the first and largest card of the centre tab; a guard number.
- **Few learners** → the numbers show a direction; the owner's own check on phones counts too.

## Migration Plan

Each stage of `tasks.md` can be released with the switch closed. No step needs a database downgrade.

## Open Questions

- Which film comes first (task 5.1).
- The name of the centre tab in Tajik: «Тренировка» or «Тамрин». «Тренировка» is used until the owner says otherwise.
