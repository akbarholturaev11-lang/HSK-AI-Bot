# Tasks

The only checklist of this change. A box means verified evidence. Stage 5 runs beside the others from the start.

## 1. Trenirovka on the web, both hosts together

- [x] 1.1 The switch and the `training` field of the course map. Verify: closed, listed, open and blocked accounts; two indexed counts, none for a closed account. Done 2026-12-26: `tests/test_course_training_hub.py`, `tests/test_v3_hsk30_map_access.py`; on PostgreSQL 16 the word count reads one learner’s 600 of 240,000 rows through an index.
- [x] 1.2 The page of the approved mock; tabs from the last known answer; `mashq` as an alias; the lock on the tools and not on the tab; the «Yangi» label; the tour. Verify: browser tests on both hosts, 320–430 px, UZ/RU/TJ, light and dark; every old link opens the right place. Done 2026-12-26: `tests/e2e/test_training_hub_web.py`, Chromium only: a real iPhone and Telegram come with 6.1. Second review the same day: the numbers follow a practice at once, the page has its own look from 900 px, a spent limit of each tool opens Pro with the source it always had and comes back to Trenirovka.
- [x] 1.3 Closed looks as today. Verify: the existing tests of the old tabs pass unchanged. Done 2026-12-26: the closed case of the same file and the browser suites of the old tabs. One source-text test follows the HSK 3.0 check into its own function.
- [x] 1.4 `hub` and `voice` counts with the date of the change in Admin. Verify: route-to-Admin test; `analytics-integrity` CI. Done 2026-12-26: `tests/test_practice_section_opens.py`; the share of the voice card starts with its first opening from a card. `tests/test_course_training_hub.py` runs in `analytics-integrity`, the browser tests in `backend-ci` with Chromium and WebKit.

## 2. Lenta on the server (closed)

- [x] 2.1 Migration with two tables and the review source `story`; account deletion. Verify: PostgreSQL upgrade and downgrade; a deleted account leaves no row. Done 2026-12-26: migration `0183_story_series`, `tests/test_story_series_postgres.py`. The app has no reset apart from deletion.
- [x] 2.2 The part format, its check and the publish command. Verify: one test per refusal; the demo part passes. Done 2026-12-26: `tests/test_story_content.py`. The demo scene was drawn as a real 31-second MP4 (720×608, 1.3 MB) and passed; too large, quiet, silent, stereo and slow-start copies were refused. The upload itself waits for the bucket of 5.2.
- [x] 2.3 Feed, start, finish, save word; the order of the feed; the check through `apply_results`. Verify: ownership, replay, two finishes at once, bad input, closed switch; a lookup moves nothing. Done 2026-12-26: `tests/test_story_series.py` on SQLite and PostgreSQL 16, through the sign-in of all three surfaces.
- [x] 2.4 `story.part` and its door. Verify: free, trial, Pro, expired and Play; `tests/test_pro_offer_doors.py`. Done 2026-12-26: the door `story_part` is closed; the sentence of the offer in three languages comes with the screen (3.1).
- [x] 2.5 The assistant route. Verify: ownership, limit, failure, replay. Done 2026-12-26: one route for the three surfaces; the AI itself is replaced in the tests.
- [x] 2.6 The Admin panel and failure reports. Verify: route-to-Admin and failure-to-Inbox tests; CI registry. Done 2026-12-26: the panel «Лента» for all clients and for each one, `tests/test_monitoring_server_chain.py`, `tests/e2e/admin_pwa_browser.py`. The client reports and the section `stories` of `practice_section_opened` come with the screens (3.1, 4.2).

## 3. Lenta on the web, both hosts together

- [x] 3.1 The screen of the approved mock: feed, text, help sheet, settings, check, end, limit with the sentence of its Pro offer; the client reports and the opening of the section. Verify: browser tests on both hosts and engines, with Back, tab change and return from the background. Done 2026-12-26: `tests/e2e/test_stories_web.py` plays a small real video on both hosts; Chromium here, WebKit in `backend-ci` (`stories-ui`). A real iPhone and Telegram come with 6.1.
- [x] 3.2 Skeleton, empty, failed and offline states; reduced motion; names for a screen reader. Verify: geometry test, accessibility pass. Done 2026-12-26: the same file: 320, 360 and 430 px, four wide windows, light and dark, every state; names, focus and the keyboard. A screen reader itself was not run.
- [x] 3.3 «Saved» in the dictionary. Verify: two devices, account change, the limit. Done 2026-12-26: the star in the header and on the word card of `hsk-lugat.html`; two surfaces of one account in `tests/test_story_series.py`, the rest in the browser.
- [x] 3.4 Budgets of `design.md` 6. Verify: `measure_pwa_lab.py` before and after; a CI check for sizes. Done 2026-12-26: 17 KB of 25 (`tests/test_stories_web_assets.py`). Course launch, Chromium, 390 px, slow link and processor, nine cold runs each: 4.40 s before, 4.47 s after, first paint 0.53 s both; the 3 KB more are texts and the hooks of the page. The start of a video is measured on the real media host (5.2).

## 4. Android, Direct and Play

- [ ] 4.1 Tabs from the switch, Trenirovka, links and widgets, offline tools. Verify: JVM and Compose tests.
- [ ] 4.2 Lenta on Media3, cache at most 64 MB, no offer in Play. Verify: tests for both flavours, a real phone on a weak network.

## 5. Content and media (needs the owner)

- [ ] 5.1 Films from the owner (decision of 2026-12-26: we do not draw them, and what the owner gives needs no papers). Verify: the first film is split, and its plan makes sense to a viewer.
- [ ] 5.2 The media bucket and its host. Verify: one part with sound on a real iPhone (Safari, Home Screen, Telegram) and Android; seeking works. Opened 2026-12-26: bucket `hsk-ai-lenta-media`, `https://media.hskai.app`; a test file came back in pieces (206), from the cache too, with a strong ETag, the immutable cache header and the right to be read by our pages. The key is a network secret of the environment, and the sample part `fire-mountain` 1 is there with its light copy and poster, read back byte for byte (hidden). Open: the phones.
- [x] 5.3 The way from a clip to a part: `scripts/story_part.py` and `.agents/skills/hsk-ai-lenta-clip`. Verify: a wide, a square and a tall clip become valid parts; the lines are heard. Done 2026-12-26: `tests/test_story_content.py`; seven of seven lines of the demo heard, times within 0.1 s. Same day, after the owner's order: `split` and `make` find and cut the parts of a long film (a 146-second test film with titles and silent stretches gave its three scenes and nothing else, in 7 seconds), and the demand for a source is gone.
- [x] 5.5 Slow connections (owner, 2026-12-26). Verify: a light copy of 150 kbit/s, the change to it in the middle of a part, the next part whole on the device. Done 2026-12-26: `tests/e2e/test_stories_web.py`. One series on a line of 250 kbit/s with 0.4 s delay, Chromium, the player before and after: the first part stood still for 28.8 s and 4.3 s, the second for 53.8 s and 0.3 s; at 400 kbit/s the second part opened from the device in 0.1 s. A phone's own start time is measured with 5.2.
- [ ] 5.4 Three series, HSK 1 and 2, with ready questions in three languages and the 21 missing character notes. Verify: the check passes; a person who knows Chinese reads every line.

## 6. Opening

- [ ] 6.1 The owner's account on real phones, then testers. Verify: the device report.
- [ ] 6.2 Everybody. Verify: the table of `design.md` 7 with real numbers after four weeks.
- [ ] 6.3 The old tabs, the ready phrases and the switch are removed, each after the owner's word. Verify: a repository search and all client tests.

After the pilot, each as its own decision: practising a dialogue in the voice call, a "next part" reminder, more exercises from a series.
