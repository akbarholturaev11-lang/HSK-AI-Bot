# Tasks

The only checklist of this change. A box means verified evidence. Nothing is built yet.

## 0. Owner decisions and the mock

- [ ] 0.1 The plan is accepted. Verify: the owner's answer, with its date, is written into this line.
- [ ] 0.2 Clickable mock: the five tabs, Trenirovka, the feed, the word sheet, the check, the end of a part, the limit, empty, loading, offline and failed. Verify: 320 and 390 px, UZ/RU/TJ, light and dark, no overflow; the owner approves it.
  First round (2026-12-25): both pages, word, AI, check, limit and another series, Uzbek only, light and dark, 320, 375 and 390 px. Still to draw after the look is approved: RU and TJ, loading, empty, offline, failed.
  Second round (2026-12-25): picture signs, sizes from 320×568 to 430×932, Lenta without the tab bar, buttons on tap, three dots, the short word sheet with two ready questions, the sheet that rises for a talk.
- [ ] 0.3 The open questions of `design.md` are answered. Verify: the answers replace the section.

## 1. Media proof

- [ ] 1.1 Public media bucket and host, with the owner's permission. Verify: one part plays with sound on a real iPhone (Safari, Home Screen, Telegram) and on Android; a second play is served from the cache; seeking works.
- [ ] 1.2 Part format, publish command and the content check. Verify: a unit test for every refusal named in the spec; the demo part passes.

## 2. Server, analytics and monitoring together (switch off)

- [ ] 2.1 Switch, tester list and percentage; the answer in the course map. Verify: tests for off, listed, percentage stable per account.
- [ ] 2.2 Migration: two tables and the `story` review source; account deletion and reset. Verify: PostgreSQL upgrade and downgrade test; a deleted account leaves no row.
- [ ] 2.3 Feed, start, finish and saved-word routes for the three surfaces. Verify: ownership, replay, two finishes at once, bad input and closed-switch tests on PostgreSQL; the statement count does not grow with the number of series.
- [ ] 2.4 Selection and the check, through `apply_results(source="story")`. Verify: a lookup changes nothing; a word moves only when due.
- [ ] 2.5 `story.part` in the limits, and one closed door in `DOORS`. Verify: free, trial, Pro, expired and Play tests; `tests/test_pro_offer_doors.py`.
- [ ] 2.6 Flow `story_series`, section `stories`, `voice` in `HUB_CARDS`, the Admin panel with the date of the change. Verify: route-to-Admin chain test per platform; `analytics-integrity` CI.
- [ ] 2.7 `feature_code`, `ROUTE_MAP`, registry cells, clean-up of old lookups. Verify: failure-to-Inbox chain test; monitoring checker CI.
- [ ] 2.8 The assistant on the two web hosts, with the line as context, on the existing service and limit. Verify: ownership, limit, failure and replay tests; the Android route is unchanged.

## 3. Trenirovka on the web, both hosts together

- [ ] 3.1 The page: AI Voice first, then the tools; the lock moves from the tab to the tools. Verify: browser tests on both hosts in Chromium and WebKit; HSK 3.0 without access still opens AI Voice.
- [ ] 3.2 `mashq` as an alias; tabs drawn from the last known answer; the one-time note; the tour and hints. Verify: every old link of the audit opens the right place; no second tab jump on reload.
- [ ] 3.3 Ready phrases last in the list, out of the background download, without the badge code. Verify: `tests/e2e/test_ready_phrases.py`; the worker's page list.
- [ ] 3.4 Texts in the canonical catalogs, UZ/RU/TJ. Verify: `i18n_build_all_catalogs.py --check` and the i18n tests.
- [ ] 3.5 Switch off looks as today. Verify: element comparison on both hosts at 320 and 390 px.

## 4. Series on the web, both hosts together

- [ ] 4.1 The lazily loaded module: feed, one video element, layer, word sheet, check, end of a part, limit. Verify: e2e on both hosts and engines, with pause, swipe, Back, tab change and return from the background.
- [ ] 4.2 Skeleton, empty, failed and offline states; reduced motion; screen-reader names. Verify: geometry test and an accessibility pass.
- [ ] 4.3 Gestures: pull-to-refresh off, Telegram vertical swipe off on this tab, Back and the sideways swipe through `NavBack`. Verify: `test_pwa_swipe_back.py` and a real phone.
- [ ] 4.4 Budgets of `design.md` 8. Verify: before and after with `measure_pwa_lab.py`; a CI check for module size, Course requests and part size.

## 5. Saved words

- [ ] 5.1 ☆ in the feed and the dictionary, and the «Saved» filter, on the web and Android. Verify: two devices, account change and the limit; NXT-007 is updated with what is left of it.

## 6. Android, Direct and Play

- [ ] 6.1 Tabs from the switch, Trenirovka, `stories` link, crash feature by the open tool, offline tools. Verify: JVM and Compose tests; old links and widgets.
- [ ] 6.2 The feed on Media3 with the named media host and a bounded cache. Verify: tests, both flavours in CI, a real phone with weak network.
- [ ] 6.3 Play without an offer; switch off as today. Verify: tests for both flavours.

## 7. Content for the pilot

- [ ] 7.1 Voices: the source is chosen with the owner. Verify: a sample line per character is approved by ear.
- [ ] 7.2 Three series of five parts, HSK 1 and 2, with prepared questions for every line in three languages. Verify: the content check passes, and a person who knows Chinese reads every line and translation.
- [ ] 7.3 Parts, story and example rows of the words of every part in its layer, from the dictionary assets; the 21 characters without a row are written or left out. Verify: a test names every missing row.

## 8. Pilot and rollout

- [ ] 8.1 Owner's account on a real iPhone, in Telegram and on Android. Verify: the device report.
- [ ] 8.2 Testers, then 20 %, 50 % and everybody; each step with the owner's permission. Verify: the table "Expected result" is filled with real numbers at each step.
- [ ] 8.3 Clean-up: the old tab branch, unused texts and the switch. Verify: tests and `PROJECT_MEMORY.md`.

## 9. Ready phrases from the root (only by decision 3 or the owner's order)

- [ ] 9.1 Remove the page, data, Android screen, catalog keys, scripts and tests; the old addresses lead to Trenirovka; old opening rows stay readable in Admin. Verify: a repository search finds the name only in history and Admin labels; i18n, web parity and both Android flavours pass.

## 10. After the pilot, each as its own decision

- [ ] 10.1 «Practise this dialogue» in AI Voice, with its Pro door.
- [ ] 10.2 «The next part is ready» through the existing Smart Reminder.
- [ ] 10.3 More exercises from words of a series; the Learning Loop only when its own experiment ends.
