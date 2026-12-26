# Tasks

The only checklist of this change. A box means verified evidence. Stage 5 runs beside the others from the start.

## 1. Trenirovka on the web, both hosts together

- [x] 1.1 The switch and the `training` field of the course map. Verify: closed, listed, open and blocked accounts; two indexed counts, none for a closed account. Done 2026-12-26: `tests/test_course_training_hub.py`, `tests/test_v3_hsk30_map_access.py`; on PostgreSQL 16 the word count reads one learner’s 600 of 240,000 rows through an index.
- [x] 1.2 The page of the approved mock; tabs from the last known answer; `mashq` as an alias; the lock on the tools and not on the tab; the «Yangi» label; the tour. Verify: browser tests on both hosts, 320–430 px, UZ/RU/TJ, light and dark; every old link opens the right place. Done 2026-12-26: `tests/e2e/test_training_hub_web.py`, Chromium only: a real iPhone and Telegram come with 6.1. Second review the same day: the numbers follow a practice at once, the page has its own look from 900 px, a spent limit of each tool opens Pro with the source it always had and comes back to Trenirovka.
- [x] 1.3 Closed looks as today. Verify: the existing tests of the old tabs pass unchanged. Done 2026-12-26: the closed case of the same file and the browser suites of the old tabs. One source-text test follows the HSK 3.0 check into its own function.
- [x] 1.4 `hub` and `voice` counts with the date of the change in Admin. Verify: route-to-Admin test; `analytics-integrity` CI. Done 2026-12-26: `tests/test_practice_section_opens.py`; the share of the voice card starts with its first opening from a card. `tests/test_course_training_hub.py` runs in `analytics-integrity`, the browser tests in `backend-ci` with Chromium and WebKit.

## 2. Lenta on the server (closed)

- [ ] 2.1 Migration with two tables and the review source `story`; account deletion and reset. Verify: PostgreSQL upgrade and downgrade; a deleted account leaves no row.
- [ ] 2.2 The part format, its check and the publish command. Verify: one test per refusal; the demo part passes.
- [ ] 2.3 Feed, start, finish, save word; the order of the feed; the check through `apply_results`. Verify: ownership, replay, two finishes at once, bad input, closed switch; a lookup moves nothing.
- [ ] 2.4 `story.part` and its door. Verify: free, trial, Pro, expired and Play; `tests/test_pro_offer_doors.py`.
- [ ] 2.5 The assistant route for the two web hosts. Verify: ownership, limit, failure, replay.
- [ ] 2.6 The Admin panel and failure reports. Verify: route-to-Admin and failure-to-Inbox tests; CI registry.

## 3. Lenta on the web, both hosts together

- [ ] 3.1 The screen of the approved mock: feed, text, help sheet, settings, check, end, limit. Verify: browser tests on both hosts and engines, with Back, tab change and return from the background.
- [ ] 3.2 Skeleton, empty, failed and offline states; reduced motion; names for a screen reader. Verify: geometry test, accessibility pass.
- [ ] 3.3 «Saved» in the dictionary. Verify: two devices, account change, the limit.
- [ ] 3.4 Budgets of `design.md` 6. Verify: `measure_pwa_lab.py` before and after; a CI check for sizes.

## 4. Android, Direct and Play

- [ ] 4.1 Tabs from the switch, Trenirovka, links and widgets, offline tools. Verify: JVM and Compose tests.
- [ ] 4.2 Lenta on Media3, cache at most 64 MB, no offer in Play. Verify: tests for both flavours, a real phone on a weak network.

## 5. Content and media (needs the owner)

- [ ] 5.1 The voice of the narration. Verify: a sample per character approved by ear.
- [ ] 5.2 The media bucket and its host. Verify: one part with sound on a real iPhone (Safari, Home Screen, Telegram) and Android; seeking works.
- [ ] 5.3 Three series of five parts, HSK 1 and 2, with ready questions in three languages and the 21 missing character notes. Verify: the check passes; a person who knows Chinese reads every line.

## 6. Opening

- [ ] 6.1 The owner's account on real phones, then testers. Verify: the device report.
- [ ] 6.2 Everybody. Verify: the table of `design.md` 7 with real numbers after four weeks.
- [ ] 6.3 The old tabs, the ready phrases and the switch are removed, each after the owner's word. Verify: a repository search and all client tests.

After the pilot, each as its own decision: practising a dialogue in the voice call, a "next part" reminder, more exercises from a series.
