# Tasks

The only checklist for this work. A checkbox records verified evidence, not intent. Each stage is one draft PR from the latest `main`, names the decisions (D-F…) it used, and stops for the owner's review. Device, production and Play Console checks are the owner's.

## 1. F0: plan (this PR)

- [x] 1.1 Re-check the evidence pack against the code at `origin/main` `0d083b604` and record the differences in design.md.
  Evidence (2026-12-22): `main` is at the same commit; ten differences or gaps listed. Read only: no test, database or device run.
- [x] 1.2 Write proposal, specs, design and this list, with an answer to D-F1…D-F13.
  Evidence (2026-12-22): `openspec validate course-friends` (CLI 2.0.0, the version CI pins) passes.
- [x] 1.3 Compare the plan with the corrected pack: D-F2, D-F3, D-F5, D-F7 and D-F13, and the other changed rows of §7.
  Evidence (2026-12-22): kept and changed answers with reasons are in design.md and PR 470; `openspec validate course-friends` passes. Checked in code: no QR generator, learner export or XP boost on `main`; the referral threshold test read, not run.
- [x] 1.4 Rework D-F2 and D-F3 after the owner's review: add from the rating, one invite menu, a QR that opens the person's own app.
  Evidence (2026-12-22): read in code at `0d083b604`: the rating sheet and its reference on each client, the three invite menus, the `/apps` page, the bot's referral path, the Android manifest. `openspec validate course-friends --strict` passes. No link or QR was tried on a phone.
- [ ] 1.5 Owner review: confirm or change the proposed answers in D-F1…D-F13. Done when the answers are written in proposal.md as "Decided".

## 2. F1: server (flag off)

- [ ] 2.1 Re-check the migration head and the files named in design.md on the current `main`; note any change in the PR.
- [ ] 2.2 Models and one additive migration for `course_friendships`, `course_friend_requests`, `course_friend_blocks` and `course_miniapp_profiles.friends_enabled`. Verify: up, down and up again on a scratch PostgreSQL with `DATABASE_URL` asserted, and existing tables unchanged; `EXPECTED_HEAD`, the bootstrap table list and its test updated.
- [ ] 2.3 `CourseFriendsService`: person state, request (by reference or code), accept, decline, cancel, remove, list, with limits, crossed requests and the lock order. Verify: SQLite and PostgreSQL tests, including the three concurrency cases in design.md.
- [ ] 2.4 The Friends switch on the server. Verify: off hides the learner from friends, stops requests without telling the sender, keeps friendships, and on brings them back; tests from both sides.
- [ ] 2.5 Account deletion of all three tables on both sides, in `user_repo._delete_account`. Verify: a deletion test on SQLite and PostgreSQL; the other learner's rows and referrals stay.
- [ ] 2.6 Endpoints for the three surfaces from one factory, and the flag settings. Verify: exact key lists for every response, no id, username, plan or email; flag off gives `enabled: false` or 404; a body with a user id is refused; accounts without Telegram work.
- [ ] 2.7 Interface for the quests hub: `are_friends`, `list_friends`, `friend_card`. Verify: tests that an ended or hidden friendship returns `None` and the query count does not grow with the number of friends.
- [ ] 2.8 Request cleanup in the existing hourly retention loop. Verify: a test that only rows 30 days past expiry go, and that a failure does not stop the other cleanups.
- [ ] 2.9 Analytics: server events, the `friends` flow in the registry, the Admin reader. Verify: `scripts/check_analytics_coverage.py` and a chain test from route to Admin number.
- [ ] 2.10 Monitoring: the `friends` feature code, `ROUTE_MAP` lines, server failure reports. Verify: the coverage contract tests and one failure reaching the Admin Inbox in a test.
- [ ] 2.11 Referral safety. Verify: referral rows, trial and discount counts are the same before and after every friend action, also for a learner without an inviter.
- [ ] 2.12 Run the full suite locally, open the draft PR, stop.

## 3. F2: clients

- [ ] 3.1 HTML prototype of the person sheet in the rating, the one Friends screen, the invite menu with the QR, and "add friend", in UZ, RU and TJ, with our Panda and tokens. Done when the owner approves it.
- [ ] 3.2 Bot: `/start fr_…` handled before the referral path, failing closed. Verify: tests with a valid, malformed and plain referral payload; a new account counted as today; an existing learner without an inviter gets no referral.
- [ ] 3.3 The address `/i/<code>`: redirect to the signed-in web app or to today's `/apps` page with buttons for people who already have HSK AI; `assetlinks.json` with the fingerprints from the owner. Verify: tests for each row of the table in design.md; with the flag off it leads to today's page; the guest path to onboarding still carries no code.
- [ ] 3.4 QR matrix from the server, drawn by each client. Verify: a decoder test reads back the exact link; the owner scans it with an Android phone, an iPhone and Telegram, and the result of each is written here.
- [ ] 3.5 Mini App and PWA: the button on the rating sheet, the existing Friends tab and the existing invite menu; `challenge_ref` on rating and invited rows. Verify: the parity guard, asset and i18n checks, a new service-worker token when an `iphone-pwa-*` file changes, and browser checks in both hosts with the flag on, off and failing.
- [ ] 3.6 Android: the same on the rating sheet and `RatingTab.FRIENDS`, the HTTPS app link, and the `friend` link as its fallback. Verify: unit tests, lint and both flavours build in CI; an unknown or disabled answer keeps today's screen.
- [ ] 3.7 Text in `localization/` for the three languages. Verify: `python3 scripts/i18n_build_all_catalogs.py --check` reports 0 stale.
- [ ] 3.8 Inbox notices for requests (one a day) and an acceptance, without a name and without a push. Verify: stored rows contain no name; how installed Android versions draw them is written down.
- [ ] 3.9 Client events and failure reports, registry updated for each surface. Verify: the coverage checker.
- [ ] 3.10 Draft PR with screenshots from both web hosts; stop. Device check is with the owner.

## 4. F3: safety, before opening

- [ ] 4.1 Block and unblock: service, endpoints and screens on the three clients. Verify: both directions, the blocked person sees only "sent", no restored friendship after unblock.
- [ ] 4.2 The Friends switch on the three clients, in the owner-approved place. Verify: off and on without losing friends, three languages.
- [ ] 4.3 Abuse review of the limits and answers. Verify: tests that no answer reveals a block, a decline, a switched-off learner, or whose list is full.
- [ ] 4.4 Friends paragraph on `/privacy`, after the owner answers open question 4. Verify: the public page tests; the owner approves the wording.
- [ ] 4.5 Owner's answers to open questions 5 and 7 recorded in proposal.md.
- [ ] 4.6 Draft PR; stop. Opening the flag (allowlist, then everyone) is the owner's step.

## 5. F4: friend quest (blocked)

Blocked until the owner says the quests hub is on `main` and friendships are visible in production.

- [ ] 5.1 Compare the interface in design.md with the hub's real code and settle with the owner the week window, and what the hub shows when a partner is idle.
- [ ] 5.2 Read-only aggregate SQL for weekly study XP per learner; the owner runs it. Done when the floor, cap and factor are confirmed.
- [ ] 5.3 `course_friend_quests` and `friend_quests_enabled`, with the migration and deletion. Verify: as in 2.2 and 2.5.
- [ ] 5.4 Offer, accept, decline with the 7-day pause, frozen goal, derived progress, `friend_quest`. Verify: replay, time zones, chest XP ignored, one-sided progress, and every early end in the spec.
- [ ] 5.5 Partner picker and progress inside the hub's card on the three clients, events and monitoring. Verify: as in stage F2.
- [ ] 5.6 Draft PR; stop.

## 6. F5: nudge

- [ ] 6.1 Owner confirms D-F7 and D-F8 and approves the preset lines in three languages; the owner-run reachability read (open question 10) is recorded.
- [ ] 6.2 The "reminders from friends" switch and mute: three columns, endpoint, controls. Verify: study reminders are unchanged, and the sender is never told.
- [ ] 6.3 Nudge through the existing inbox and delivery services, once per partner per local day. Verify: quiet hours, notifications off, three hours around a Smart reminder, unreachable partner, no name in stored rows, no change to Smart's jobs.
- [ ] 6.4 Android version gate, so no friend push goes to an app that cannot show it. Verify: tests with an old and a new version.
- [ ] 6.5 Draft PR; stop. Real delivery on a device is the owner's check.

## Workflow follow-up

- Each merge is a production deploy and needs the owner's approval.
- Archive this change only after the owner has accepted the stages that ship.
