# Tasks

Nothing here starts before the owner's «ha». Each stage is its own draft PR, closed by its switch. A checkbox records verified local evidence only.

## 0. Before the first code

- [x] 0.1 Check the task's claims against the code; the table is in `design.md`.
- [x] 0.2 Draw every new or changed screen in UZ, RU and TJ at 390 and 320 px: `mockups/`.
- [x] 0.3 The owner's answers to the open questions and approval of the drawings.
- [ ] 0.4 The owner's own reading of the starting numbers; no number goes into the repository.
- [x] 0.5 PR 489 is in `main`; compare the lesson end and `moment_state` once more.

## 1. The centre with one door, and the limit window (questions 1, 2, 3)

- [x] 1.1 `pro_offer.py`: `Door`, `DOORS` with `lesson_limit`, `decide()`, the switch and the test list. Evidence: rule tests for every step of the order, reset today, tomorrow and never. `tests/test_pro_offer_doors.py`.
- [x] 1.2 `offer` in the course map's `lesson_limit` and in the refused lesson start; the report field on the preferences calls of Telegram, PWA and Android.
- [x] 1.3 The door as the Trial source on every start route, checked against `DOORS`.
- [x] 1.4 Web limit sheet: three cards, free second button, return to the lesson. The three tests that forbid the Trial change here. `tests/e2e/test_pro_offer_sheet.py`.
- [x] 1.5 The same sheet in Android Direct. In Play today's screen, with the browser button in the four countries. The 20% offer only on leaving a limit, on every client, with the owner's words and today's 24-hour rule. JVM tests, and the real Compose screens drawn on the JVM at 390 and 320 dp.
- [x] 1.6 The hand-written «7 kun» goes from the existing web, bot and Android texts; a test stops a new one.
- [x] 1.7 Speed evidence: the same number of SQL statements for the map and the refused lesson with the door closed and open; the window opens with the network cut; the module's compressed size. A closed door adds no statement; an open one at most three, and only for a learner whose Trial is unused. The module is 3.9 KB and its styles 1.6 KB compressed.
- [x] 1.8 `tests/test_pro_offer_doors.py`, the `AGENTS.md` text, analytics and monitoring registry.
- [x] 1.9 The crown in the course header (owner, 2026-12-23): the daily goal ring and the two cards beside it go; the `lesson_icon` door, web and Android.
- [x] 1.11 The Telegram message for Google Play (owner, 2026-12-26): `play_limit_note.py`, `tests/test_play_limit_note.py`.
- [ ] 1.10 Evidence: both web hosts in Chromium and WebKit, UZ/RU/TJ, 390 and 320 px; switch off = today's window; Android JVM tests and lint for Direct and Play.

## 2. Last Trial days

- [ ] 2.1 New text of the two notices and of the expiry sheet's Trial kind, with real counts and the «no study» text.
- [ ] 2.2 The result screen the notice opens, web and Android.
- [ ] 2.3 Evidence: Russian number forms, a learner without study, one message per day as before.

## 3. The plans screen

- [ ] 3.1 The new layout with the country choice above the button, web and Android Direct. No renewal text; the tests of the 2026-11-29 decision stay.
- [ ] 3.2 Evidence: every country, its list open at the bottom, plans and button visible at 320 × 568.

## 4. Shared caps, and the old places move in (question 5)

- [ ] 4.1 Quiet time, the daily cap and growing pauses in `decide()`, counted for the account.
- [ ] 4.2 The other seven limit places, one record each; the `WAITING` list shrinks with each. Done 2026-12-27: the Pro screen says the words of the section that opened it, on the web and in Android Direct, and `learning_pro_eligible` left both routes.
- [ ] 4.3 Evidence: two devices, two time zones, a refusal at the limit, a day that goes back.

## 5. Quiet Trial offer after a good result (question 4)

- [ ] 5.1 The owner's result of `sales_value_v1`.
- [ ] 5.2 The `lesson_success` door with the finished lesson; the screen on web and Android.
- [ ] 5.3 Evidence: never together with a reminder ask or a widget offer, after every other screen.

## 6. Pro ending notice

- [ ] 6.1 3 days and 1 day before, once per end date; repeating payments left out.
- [ ] 6.2 Evidence: 10-day plan, extension between the two notices, a learner without study.

## 7. Only with the owner's yes (question 6)

- [ ] 7.1 Gift days: 5 study days in a week, Trial ended over 30 days ago, once in 60 days.

## 8. Acceptance

- [ ] 8.1 Real devices for each opened stage: Telegram, iPhone PWA, Android Direct and Play.
- [ ] 8.2 Per door and client after 14 days: seen, Trial, payment; and that next-day return and finished lessons did not fall.

### Web handoff from a limit (2027-01-02)

- Implement the approved Stage 3 layout for the limit offer’s web CTA: the first painted loading
  frame and the populated frame use the same opaque dark layout. Show available
  terms longest first, existing regional prices and the existing CTA. Preserve
  the default selected term, all-plans access and Back. Other entries keep their section copy.
- Reuse an in-flight preview only for its verified owner, request shape and
  source; record one real open, keep previews silent. Bound slow reads, keep
  Retry local, never start a payment on failure or from a stale response.
- On manual receipt entry keep the same authenticated document and actual
  overview/quote. Hide that document's provisional markup until it settles.
- Verify cold/warm, failure/retry, owner switch, country and manual/provider
  routes on mobile Chromium/WebKit. PWA and Telegram share the plans sheet;
  Android and Desktop, flags, entitlements, prices and deployments are unchanged.
  Real-device and production acceptance remains separate from this draft.
