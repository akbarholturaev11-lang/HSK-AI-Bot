# Tasks

The only checklist for this work. A checkbox records verified evidence, not intent. Each stage stops for the owner's review. Device, production and Play Console checks are the owner's.

## 0. Plan

- [x] 0.1 Evidence re-checked against the code at `origin/main` `0d083b604`, and against the owner's corrected pack; differences in design.md.
- [x] 0.2 D-F1…D-F13 answered; reworked after the owner's review (rating, one invite menu, QR to the person's own app), then simplified.
  Evidence (2026-12-22): `openspec validate course-friends --strict` passes. The owner said to simplify and start.

## 1. Server (closed to learners)

- [x] 1.1 Model `course_friendships`, `friends_enabled`, migration, QA bootstrap list. Verify: up, down, up on a scratch PostgreSQL with rows before and after compared.
  Evidence (2026-12-22, scratch PostgreSQL 16): the real Alembic chain 0179 → 0180 → 0179 → 0180 with 500 learners, `users` rows identical before and after, no difference between model and migration; downgrade refuses while a row exists. `tests/test_course_friends_postgres.py::FriendsMigrationTests`.
- [x] 1.2 `CourseFriendsService`: people, one person, add, remove, block, unblock, switch, limits, cleanup. Verify: SQLite and PostgreSQL tests for every scenario of course-friendship that the server decides, and for both people acting at once.
  Evidence (2026-12-22): `tests/test_course_friends_service.py` (29 rules, SQLite, and again on PostgreSQL) and the concurrency tests in `tests/test_course_friends_postgres.py`. With the account lock removed on purpose, all five concurrency tests fail.
- [x] 1.3 Four commands on three surfaces, and the two settings. Verify: real sign-in of each surface; exact key lists, no id, username, plan or email; closed for people outside the list; a body with an account id refused.
  Evidence (2026-12-22): `FriendsTransportTests` with a signed Telegram request, a PWA cookie with CSRF and an Android bearer token.
- [x] 1.4 Account deletion. Verify: both sides, other learners' rows stay.
  Evidence (2026-12-22): `test_account_deletion_removes_every_row_of_that_learner_only`, `test_an_answer_never_revives_a_deleted_account`.
- [x] 1.5 Referral rows and counters unchanged by every action, also for a learner without an inviter. Verify: test.
  Evidence (2026-12-22): `test_no_action_touches_referrals_or_xp`.
- [x] 1.6 Monitoring feature `friends`, analytics registry entry. Verify: the coverage checker, and a server failure reaching the Admin Inbox on PostgreSQL.
  Evidence (2026-12-22): `check_analytics_coverage.py` valid; `test_course_friends_failures_reach_inbox_without_private_content` for a failed list and a failed cleanup.
- [x] 1.7 Full local test run compared with `main`; draft PR; stop.
  Evidence (2026-12-22): all test modules, 6875 passed, 875 skipped, 15 failed. The same 15 fail on `main` `0d083b604` (`test_native_account_rehearsal.py`, `test_admin_legacy_freeze.py`). The owner then said to start the stage 2 prototype.

## 2. Clients, then opening

- [x] 2.1 HTML prototype of the rating sheet, the Friends screen and the invite menu with the QR, in UZ, RU and TJ. Done when the owner approves it.
  Evidence (2026-12-22): `docs/learning-retention/course-friends/prototype/friends-stage2.html`; the owner answered it with "start the screens". Tajik text still needs a native reader.
- [x] 2.2 Mini App and PWA: rating sheet, Friends screen, invite menu, block, switch; `challenge_ref` on rating rows. Verify: parity guard, asset and i18n checks, both hosts in a browser with the feature on, off and failing.
  Evidence (2026-12-22): `tests/e2e/test_course_friends_web.py` on both hosts in Chromium: on, off, failing, loading, empty, module not loaded, three languages at 320, 390 and 430 px. Parity guard and i18n checks pass. No real iPhone.
- [x] 2.3 Android: the same, plus the HTTPS app link. Verify: unit tests, lint, both flavours.
  Built (2026-12-22): compiles for both flavours; unit tests and lint pass in CI. The whole Direct emulator list ran on `7fbc70d7`: 199 tests, the Friends ones passed, one failed outside Friends (`LiOnboardingChoicesTest.systemBackFromRestoredTask…`, "Pressed back and killed the app"). On `71fbbf6a` two failed outside Friends: that one and `SubscriptionCheckoutHostTest.supportSheetReturnsToTheSameManualDraft`. Both are old: in 98 finished Direct lists of this repository they failed 30 and 12 times, also on `main`. Their set-up now waits for the real stop and the resumed state (`knowledge/bugs/android-course-and-checkout-lifecycle.md`). On PR 481 (`266477f5`, run 51088109433) both lists finished without a failure: Direct 205, Play 161. **Not proven:** the screens of 2.9 and 2.10 with a live server (`docs/learning-retention/course-quests/DEVICE_QA_TASK.md`).
- [ ] 2.4 `/i/<code>`, `assetlinks.json`, the QR matrix, the bot's `fr_` payload. Verify: a test for each row of the table in design.md; a decoder test for the QR; an existing learner without an inviter gets no referral; the owner scans it with an Android phone, an iPhone and Telegram, and each result is written here.
  Built (2026-12-22): `tests/test_course_friends_link.py`; the QR drawn by the page was decoded back to its link. The page goes on by what opened it (2026-12-23): `test_friend_link_goes_on_by_what_opened_it` with seven user agents in Chromium; the certificate default is compared with the release workflow. **Waits for the owner:** the scans, and the look at Play App Signing (question 7).
- [x] 2.5 Notices for a request (one a day) and an acceptance. Verify: no name in stored rows; how installed Android versions draw them is written down.
  Evidence (2026-12-22): four notice rules in `tests/test_course_friends_service.py`, on SQLite and PostgreSQL; `InboxViewModelTest`; the PWA inbox in a browser. Installed versions: design.md, "Stage 2: clients".
- [x] 2.6 Admin numbers and client failure reports. Verify: a chain test from a request to the Admin number, and the coverage checker.
  Evidence (2026-12-22): `test_admin_counts_*` and `test_the_admin_course_view_shows_friends_for_all_platforms_together_only`, from the action to the Admin view, on SQLite and PostgreSQL; `check_analytics_coverage.py --base origin/main` valid.
- [x] 2.7 The owner's age rule (question 4), found without asking the learner, and `/privacy`. Verify: every scenario of "Younger learners are protected" on SQLite and PostgreSQL, both web hosts, Android unit tests.
  Evidence (2026-12-22): the age rule tests in `tests/test_course_friends_service.py`, on SQLite and PostgreSQL; the migration up and down on PostgreSQL; `test_a_protected_learner_adds_by_code_instead_of_the_rating` on both hosts in Chromium; `/privacy` in `tests/test_public_site.py`. Telegram's real answer was not read here. **Waits for the owner:** questions 7 and 14.
- [ ] 2.8 Draft PR with screenshots; stop. Opening is the owner's step.
- [x] 2.9 A block also stops challenges (question 5, answered on 2026-12-22). Verify: silence for the blocked learner, a race of block and challenge on PostgreSQL, no button in a blocked profile.
  Evidence (2026-12-22): the block and challenge tests in `tests/test_course_friends_service.py` on SQLite and PostgreSQL, the race in `tests/test_course_friends_postgres.py`, `test_a_blocked_person_cannot_be_challenged` in Chromium. Android: `aBlockedPersonHasNoChallengeButton` waits for CI, as in 2.3.
- [x] 2.10 Unknown age: safe between strangers, asked once at the right moment (question 13, answered on 2026-12-22). Verify: nothing is asked elsewhere, the first answer counts, two answers at once, no birth year stored.
  Evidence (2026-12-22): the unknown age tests in the same two files; `test_an_unknown_age_is_asked_once_where_it_is_needed`, `test_somebody_who_waits_opens_the_question_once`, `test_a_child_who_tells_the_year_is_led_to_the_code` and `test_a_code_or_an_invitation_needs_no_age` on both hosts in Chromium, and the window in three languages at 320, 390 and 430 px; `/privacy` updated. The window follows the owner's review of the first screenshots. Android: unit and screen tests wait for CI, as in 2.3. The new Tajik texts need a native reader too.

## 3. Friend quest and its reminder

Quests and Friends are on `main` (2026-12-23). The owner lifted the stop the same day: finish Quests, the friend quest included, in one plan. It stays closed until both switches are on.

- [x] 3.0 HTML prototype of the quest card, offer, reminder sheet, start, finish and switches, in UZ, RU and TJ. Done when the owner approves it.
  Drawn (2026-12-22): `docs/learning-retention/course-friends/prototype/friends-stage3.html`, 17 screens at 320 and 390 px, light and dark, redrawn closer to the owner's frames, with the Course map tile that opens Quests. No product code. The owner approved it the same day and asked that the day's plan and Quests never disagree; the daily part now draws the same plan as the Course map.
- [x] 3.1 Settle against the hub's real code: one plan for the day and every row of "Connected places" (`design.md`), the calls, the week window, an idle partner, the goal numbers, the preset lines, reachability.
  Settled (2026-12-23) in design.md, "Stage 3 as built". The goal numbers are the proposal, not a read of production; they are three constants. **Waits for the owner:** question 10, and the numbers after the first weeks.
- [x] 3.2 Server: `course_friend_quests`, the two switches, offer, accept, decline, progress, reminder. Verify: every scenario of course-friend-quest.
  Evidence (2026-12-23): `tests/test_course_friend_quests.py` on SQLite and PostgreSQL; `tests/test_course_friend_quests_postgres.py` with the migration up and down, both people acting at once and the three signed-in surfaces.
- [x] 3.3 Mini App and PWA inside the hub's card. Verify: as in stage 2.
  Evidence (2026-12-23): `tests/e2e/test_course_friend_quests_web.py` and the two switches in `tests/e2e/test_course_friends_web.py`, on both hosts in Chromium: every state of the approved prototype in three languages at 320 and 390 px, light and dark, a failed and a slow answer. WebKit in CI. No real iPhone.
- [x] 3.4 Android: the same. Verify: unit and screen tests, lint, both flavours in CI.
  Evidence (2026-12-23): Android CI, https://github.com/akbarholturaev11-lang/HSK-AI-Bot/actions/runs/51302042768, commit 07902c8d0: unit tests and lint of Play and Direct, and `CourseQuestsScreenTest` and `FriendsScreenTest` on the emulator in both flavours. No real phone.
- [ ] 3.5 Draft PR with screenshots; stop. Opening is the owner's step.
- [ ] 3.6 Two real phones: ask, accept, remind, open the shared chest (`docs/learning-retention/course-quests/DEVICE_QA_TASK.md`, 3b). The Tajik texts need a native reader.

## Workflow

- Each merge is a production deploy and needs the owner's approval.
- Archive this change only after the owner has accepted the stages that ship.
