# Design

Audited on `main` `8a6f4458`, 2026-12-25, by reading the code; the dependency graph tool was not available. This is a plan: nothing here is built yet, and no number under "Expected result" is a measurement.

## Context

What the audit found and what it changes in the plan:

| Fact | Consequence |
|---|---|
| Practice and AI Voice are separate tabs, and AI Voice has one button on its page (`renderVoice`) | The merge adds no page; the empty space is already there |
| The whole Practice tab is closed for a learner without HSK 3.0 access; AI Voice is not (`App.show`) | The lock must move from the tab to the tools, or the merge would lock AI Voice |
| On Android, Practice works offline and AI Voice does not (`OfflineRequired`) | Only the call card is disabled offline, never the page |
| `tab=mashq` is written into push targets, the service worker, reminder links and the standalone practice pages; `practice` and `voice` into Android links | Both old names stay valid for good, as aliases |
| One row of `course_miniapp_events` costs about 2–3 KB with its twelve indexes (table statistics) | Taps and views in a video feed must not become event rows |
| The app has no WebView; it has Media3 for ad videos | The common format is a plain video file, not our web animation |
| The demo at 540×960 is about 1.1 MB for 31 s, with no visible loss next to 720×1280; 720×608 has 16 % fewer pixels | One file per part is light enough for mobile data |
| Words, sounds, meanings and the part in which a word is taught already exist (`hsk-words.js`, `/audio/words`, `course_v3_word_index.py`) | A tap and the selection need no AI and no new data source |

## Direction from the owner, 2026-12-25

Mock: `docs/learning-retention/story-series/prototype`, second round after the owner's notes. It waits for the owner's answer.

- **Trenirovka:** the voice call as one wide card, then two coloured cards, «Lug‘at» and «HSK Test», then recognition, pronunciation and mistakes as rows with the number waiting today.
- **Every card carries a picture sign that says what it is without its name:** speech bubbles at the Voice Orb, a book with a glass, a checked test sheet, a character with its picture, a microphone, a cross that becomes a tick. App characters are not required here.
- **The voice card has a natural title, not a product name:** «AI bilan jonli suhbat» / «Живой разговор с AI» / «Суҳбати зинда бо AI», button «Gaplashish» / «Поговорить» / «Гап задан».
- **Both sections scale with the phone.** One unit follows the width and the height of the screen, so all six cards fit without scrolling from 320×568 up; the text of the cards and the transcript never goes under 12 px and a target is at least 44 px high. The longest Russian and Tajik names were measured at 320 px.
- **Lenta** is the name of the series tab. The picture is on top, the text runs under it: all lines, the current one framed, words with pinyin, a short meaning under every word and one translation.
- **Lenta takes the whole screen: no tab bar and no words over the picture.** A tap on the picture brings Back, stop and three dots for about two seconds; they stay while the part is paused. Three dots hold pinyin, word meanings, translation, speed, the parts and another series. The learner leaves with Back or a sideways swipe, through the existing `NavBack` (Telegram's own button and Android Back included).
- **The word sheet is compact:** save is a sign in the top right corner, listening a sign beside the meaning, and below stands the field for the AI with two ready questions.
- **In the place of comments stands «AI’dan so‘rang».** It opens a compact sheet from below over the paused part.
- **A talk lifts the sheet.** With the first question, or when the field is touched, it rises almost to the top and leaves a strip of the picture (9 % of the height, at least 56 px). A tap on the strip or a pull on the top edge closes it. Inside, the text is 15 px, bubbles are narrow and the word above shrinks, so several answers fit at once. With the keyboard open the sheet follows the visible height.
- «Tayyor gaplar» is not in the owner's list of cards. The mock leaves it out; whether it moves into the dictionary or is removed is an open question.

## Goals / Non-Goals

**Goals:** the learner comes back tomorrow for the next part and remembers words from it; the course does not lose lessons; a view costs the application server nothing but two small requests; a new series needs no client release.

**Non-Goals:** the most watch time; a social feed; adaptive video quality; watching offline; a second player per platform.

## Decisions

### 1. One product, looked at from nine sides

| Side | What it needs | What the plan does |
|---|---|---|
| Learner | Understand at once, no dead end | Opens on the part where they stopped; one main button; old habits lead to Trenirovka, with a one-time note |
| Teaching | Active recall, not watching | One check per part; words the learner is about to forget come first; a lookup is interest, not a mistake |
| Performance | Course stays as fast as today | The module loads only on the first visit to the tab; budgets in decision 8 |
| Cost | No growth with views | Media outside the app server, at a host without egress fees; no AI per view |
| Data | A small database | One row per learner and part; no raw taps |
| Business | A reason for Pro without breaking the story | A daily number of new parts; the offer stands at the limit and at «practise this dialogue», never inside a part |
| Analytics | Know whether it teaches | Continuation, return and next recall; not views alone |
| Operations | Know that it broke before learners write | Content is checked before publishing; media, feed and save failures reach the Admin Inbox |
| Content | A steady supply | A fixed part format and one publish command; the player does not care how the picture was made |

### 2. Tabs and old names

Internal ids stay: `voice` is the Trenirovka page, `mashq` becomes an alias that opens the same page at the tools, `stories` is new. Links, pushes, widgets, reminders and `return_tab` keep working without being rewritten.

The switch arrives with the course map, after the first frame. The device keeps the last answer per account and draws the tabs from it, so the tabs change place once and not on every launch. When the switch is on for everybody, the new tabs become the static markup and the old branch is deleted.

*Rejected:* renaming the ids (dozens of places and every installed Android version); shipping Trenirovka first (the second tab would stand empty).

### 3. Ready phrases: move

The owner's rule: move if that takes fewer resources, otherwise remove from the root.

| | Move | Remove from the root |
|---|---|---|
| Work | One entry in the dictionary on the web and on Android | About 65 code, test and catalog files on the server and both clients, plus documents |
| Server | Static files, no database, no AI | None |
| Installed Android versions | Same as today | Keep the section anyway |
| Risk | None of its own | A 404 for cached pages unless the address keeps redirecting |

So it moves. The owner's layout of 2026-12-25 has no card for it, so its place would be the dictionary; if the owner does not want it there, task group 9 runs instead. To stop paying for a rarely opened page, it leaves the PWA background download list and loses its «NEW» badge code. If fewer than 5 % of Trenirovka visitors open it in the first 30 days, task group 9 removes it from the root. The owner can order that step at once; nothing else depends on it.

### 4. A part is a video file plus our own layer

- **File:** MP4, H.264, 720×608 (the picture fills the width and about 40 % of the height, the text needs the rest), 30 fps, AAC mono 64 kbit/s, fast start, no subtitles in the picture, at most 1.5 MB. The poster is WebP, at most 30 KB. Names contain the content hash and are cached for a year.
- **Layer:** lines with start and end times, words with pinyin, three translations, the check and the end question. It comes with the feed answer, so it needs no separate request.
- Hanzi, pinyin and words are drawn by each client, so they are sharp, can be tapped and follow the interface language.

*Rejected:* our web animation in the clients. It is about six times lighter than the first video file, but Android would need a WebView or a second drawing engine, and other video sources could never be shown. It stays the way a picture is *made*. *Rejected:* streaming with several qualities: parts are too short to gain from it.

**The text and the feed both move up and down.** So a swipe on the picture, or «Boshqa serial» under the three dots, goes to another series; a swipe on the text only scrolls the text. A line that is touched starts the part from that line. The text stops following the voice for a few seconds after the learner scrolls it.

**Under every word a line shows how the learner knows it:** new, due for review, or known. The data exists already (`course_word_mastery`), and it answers more than a colour per part of speech would.

### 4b. Questions to the AI

- **Prepared first.** Every line comes with one to three questions and answers, written and checked with the part, in three languages. They cost nothing per tap and are not limited.
- **A typed question** goes to the existing assistant (`AssistantService`, limit `ai.text`), which already accepts the screen as context: the series, the part and the line. Android has its route; the two web hosts need one on the same service. The answer is short, and the conversation is kept where the assistant keeps it today.
- **A word has two ready questions, answered by an algorithm, not by AI:** «Eslab qolishga yordam ber» and «Ieroglifni tushuntir». The parts of the character, its story and an example sentence already exist in three languages (`hanzi-parts.json`, `hsk-examples.json` in the Android assets: all 1055 characters of the HSK 1–4 word list, 643 of 664 of the HSK 3.0 list; the numbers from two to nine are among the missing). The layer of a part carries the rows of its own words, so a tap makes no request. A word without a row hides the question it cannot answer.
- The first answer ends with one check, «qaysi biri?»; its result goes to the learning loop like the check of a part.
- An AI failure closes nothing: the sheet says so, keeps the text of the question and still offers the prepared ones.
- Measured by existing assistant numbers with the entry `stories`, plus the number of prepared questions opened, in the row of the part.

*Rejected:* AI for every question. The likely questions of a line are known in advance, and a prepared answer is quicker, checked and free.

### 5. Media host

A public R2 bucket on a host of the existing zone. Egress is free there, and the free allowance holds about 6,500 parts at the size limit. MP4 is in Cloudflare's default cached types.

Cloudflare documents a case where Safari refuses cached MP4 answers because of weak ETags. So the first media task is one file playing on a real iPhone from that host, before any player is written. Fallback: serve the pilot from the application volume.

Android accepts media only from its own origin (`MediaUrl`). The new host is added there by name; the rule stays strict.

### 6. Server

One router factory for the three surfaces with their existing sign-in. Request bodies are strict and bounded.

| Request | When | Does |
|---|---|---|
| Feed | Opening the tab, then every few parts | Up to 6 series cards, the full layer for the next 2 parts, what is left today |
| Part started | Before a **new** part plays | Checks the limit, writes the row, returns the media address |
| Part finished | At its end or when the page is left | Check answer, looked-up words, seconds; one request, safe to repeat |
| Word saved | On ☆ | Sets or clears the word |

Selection is a plain sort over the published list, with no AI: first the series the learner is in; then series whose words are 85–95 % known; among them the one with more words due for review. Level and track come from the account.

**Storage (additive migration):**

- `story_part_progress`, key learner + series + part: platform and time of the first start, finish time, seconds, number of looked-up and saved words, first answer of the check. At most one row per learner and part.
- `user_words`, key learner + word: saved time and place, lookups, last lookup. At most 500 saved words per account. A row that is only a lookup is deleted after 90 days by the existing daily clean-up.
- `course_word_review_daily` accepts the source `story`.

Both tables cascade on account deletion and are listed in the account reset in `user_repo.py`.

**Learning rules:** the server grades the check. That answer goes to spaced repetition through `CourseWordMasteryService.apply_results(source="story")`, which already moves a word only when it is due. A lookup or a view never moves it and never enters Mistakes. After three lookups of a word, one of the next checks asks about it. No XP and no streak in the pilot: watching must not replace a lesson.

### 7. Limits and Pro

A new action `story.part`, counted per local day, in the existing limits configuration, so the number changes without a deploy. Proposal: free 3 new parts a day, trial 10, Pro without a limit. Watching again is free. The limit window goes through one new entry in `DOORS`, closed until the owner opens it; Google Play shows only when the next part opens.

### 8. Performance budgets

| What | Limit |
|---|---|
| Course first paint | No new request; at most 1 KB more HTML, compressed |
| Series module, first visit | 25 KB compressed, script and styles together |
| Feed answer | 40 KB compressed; at most 4 SQL statements, independent of the number of series |
| Requests per part | 2 to the application server |
| First picture | The poster within the first frame of the tab, in reserved space; no layout shift |
| Video start after a tap | p75 at most 1.5 s in the lab profile and 2.5 s in the field |
| Preloading | Only the next part, only after half of the current one, never with data saver on |
| Android | No media in the APK; disk cache at most 64 MB |

One `<video>` element is reused for the whole feed: iPhone allows sound only for an element the learner has started. The feed owns vertical movement: pull-to-refresh is off on this tab, and Telegram's own vertical swipe is off while it is open. Leaving the tab stops the sound.

### 9. Analytics Impact

One new flow, `story_series`, whose only source is `story_part_progress` (the approach of the `friends` flow). The one event row is the existing `practice_section_opened` with a new section `stories`.

| Metric | Meaning |
|---|---|
| Learners and parts started, by platform | Reach |
| Finished ÷ started | Is a part watched to its end |
| Part 2 ÷ finished part 1, same series | Does the story pull |
| Back for a new part on the next day and within 7 days | Habit |
| First answer right | Is the level right |
| Next due review right, words from series against other words | Does it teach; read from `course_word_review_daily` |
| Lessons per active learner, with and without the switch | Guard: the course must not lose |
| AI Voice calls per active learner, before and after | Guard: the merge must not hide AI Voice |
| Limit reached, offer opened, paid | Business; the existing Pro funnel |

**Existing numbers that change meaning, to be marked with the date:** `hub` starts to count Trenirovka visitors; `voice` is opened from a card and not from a tab, so it joins `HUB_CARDS`. Rows are not rewritten, and the Admin page names the date.

### 10. Monitoring Impact

- New `feature_code` `story_series`; one `ROUTE_MAP` line for every new route; `partial` cells for `telegram`, `iphone_pwa`, `android` and `server` until the failure-to-Inbox chain is proven for each.
- Existing failure codes are enough: `load_failed` for the feed and for media (media error, or no picture after 10 s while online), `save_unconfirmed` for a finished part, `api_5xx`, crashes. No new code.
- Android: a crash inside Trenirovka is reported by the open tool, not by the tab, so AI Voice does not collect Practice crashes.
- Reports carry the series and part number and nothing the learner said, answered or saved.
- **Before publishing**, a check refuses a part with a missing translation, a word absent from the dictionary, times that overlap or run past the file, a wrong hash, a file over budget, no sound track, or loudness outside −16 ±2 LUFS.
- One operating number: if media failures pass 2 % of started parts in a day, publishing stops and the switch is turned off.

### 11. Making and publishing content

A series is 5 parts of 30–45 seconds for one level: 6–9 lines a part, at most 3 new words, characters from the existing pack, an own script (public-domain stories as a base, never textbook dialogues). The pilot starts with 3 series, 15 parts: at 3 a day that is five days.

Pictures are rendered outside this repository; the source of the demo part is kept in `docs/learning-retention/story-series/demo`. Here live only the text layer, the check and one publish command that validates, uploads and writes the entry. A part that is wrong is hidden by one field.

## Risks / Trade-offs

- **Too little content** → the switch opens only with 3 finished series; the last part says when the next one comes.
- **Series take time from lessons** → no XP, a daily number, a guard metric with a stop.
- **Learners lose Practice** → aliases, a one-time note, tools visible without scrolling on a 390 px phone.
- **AI Voice gets less visible** → it stays the first and largest thing on the centre tab; a guard metric.
- **The name does not fit** («Тренировка» at 320 px) → the mock shows it at 320 px in the three languages before code.
- **Few learners, noisy numbers** → the pilot shows a direction, not proof; decisions also use the owner's own check on phones.
- **Media can be downloaded by address** → accepted: no personal data, and the limit protects the habit, not a secret.
- **Voices** → the narration needs a voice service or a recorded voice; without it only existing word recordings are possible, as in the demo.

## Expected result

Targets are proposals for the go/no-go talk after 4 weeks with at least 100 learners who opened the tab.

| | Continue | Stop and rethink |
|---|---|---|
| Finish part 1 | 60 % or more | under 40 % |
| Go on to part 2 | 50 % or more | under 30 % |
| New part on the next day | 25 % or more | under 12 % |
| First answer right | 60–85 % | outside 45–95 % |
| Lessons per active learner | not lower | 10 % lower |
| Media failures | under 1 % | over 2 % |

## Migration Plan

1. Migration and server with the switch off. 2. Trenirovka and Series on both web hosts, still off. 3. Android release, still off. 4. Owner's account, real iPhone and Android. 5. A list of testers. 6. 20 %, 50 %, everybody, with the targets read between steps. 7. The old tab branch is deleted.

Rollback at any step is the switch. No step needs a downgrade of the database.

## Open Questions

Closed with the mock, before code; none changes the architecture:

- Free parts per day (proposal 3) and whether the trial gets 10.
- «Trenirovka» in Russian and Tajik: «Тренировка» in both, or «Тамрин» in Tajik. Measured in the mock at 320 px: «Trenirovka» fits its cell (51 of 56 px), «Тренировка» is 4 px wider than the cell and needs a check beside «Рейтинг».
- «Lenta» in Russian and Tajik: «Лента» in both is the working name.
- «Tayyor gaplar»: into the dictionary, or removed from the root (task group 9).
