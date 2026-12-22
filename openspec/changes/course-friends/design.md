# Design

## Context

Motivation and scope: [proposal.md](proposal.md). Required behavior: [course-friendship](specs/course-friendship/spec.md), [course-friend-quest](specs/course-friend-quest/spec.md). Existing code by path: [EVIDENCE_HSK_AI_CODE.md](../../../docs/learning-retention/course-friends/EVIDENCE_HSK_AI_CODE.md), re-read at `origin/main` `0d083b604`. Nothing was run against production, an emulator or a device.

What shapes the approach:

- `users.telegram_id` is nullable, so every relation keys on `users.id`.
- One router factory can already serve three surfaces: `app/api/course_exercise_receipts.py` with `authenticated_course_user(session, request, surface, settings)` from `app/api/course_adaptive.py`.
- The Mini App and the PWA are one page (`app/static/course-v3.html`); new host differences are refused by `tests/test_web_host_parity_guard.py`.
- Each learner has their own local day and week (`CourseGamificationService._local_day`, `_week_start`).
- Android changes reach learners only with a release.
- The rating already opens a person's sheet with a challenge button on the Mini App and Android; the PWA sheet has no action yet.

### Not in the corrected pack

The pack was corrected on 2026-12-22 after the first version of this plan. The points it now covers are removed here. These still shape the plan and are not in it, or still differ:

1. **An existing learner can become a referral today.** `cmd_start` attaches the code from an invite link to any Telegram learner who has no inviter and no approved payment, not only to new ones (`can_attach_start_referral`, `onboarding_service.py:28`). Someone who has already asked two AI questions counts as an active invite at once. The download page tells people the opposite. Read in code, not run. Adding a friend must therefore never go through the plain `?start=<code>` link.
2. **No link opens the learner's own app yet.** The invite link (`/apps?ref=<code>`) opens the download page. Android has a custom scheme but no HTTPS app links. On iPhone a link cannot open an installed Home Screen app ([compatibility notes](https://firt.dev/notes/pwa-ios/); to be checked on a real iPhone).
3. **No age data (the D-F13 question).** Neither the models nor the migrations have an age, birth date or guardian column. The `/privacy` page (effective 3 November 2026) does not mention age, children, or what one learner sees of another.
4. **`GET /api/v3/invite` has the same raw shape as the league.** It returns Telegram ids, usernames and paid state of invited people. It belongs to the owner's separate fix.
5. **The hub copy is only partly updated.** Its `tasks.md` now defers to this change, but its `design.md` and `course-quests-hub` spec still say "first name and weekly XP only" and "able to leave". This plan follows D-F4 and D-F10 in `FRIENDS_CONTEXT.md`.
6. **Three things the new values touch do not exist on `main`:** a QR generator, a learner data export, and the shared XP boost.
7. **No switch for social messages.** `course_miniapp_profiles.notifications_enabled` turns off motivational messages and the study reminder together; Smart's own preferences cover only the study reminder.

## Goals / Non-Goals

**Goals:** the smallest model that gives consent, narrow visibility, limits, silent exit and full deletion; one server implementation for three clients; an interface the quests hub can use without reading friend tables; one way to become friends and one invite menu, not two.

**Non-Goals:** a social graph, feeds, suggestions, chat; changing the rating, referrals (including their known threshold defect) or challenges; choosing the F2 layout (a prototype does that); building the quest card or its reward.

## Decisions (D-F1 … D-F13)

**Every answer here is proposed unless it says decided.** The working values and their basis are in [FRIENDS_CONTEXT.md](../../../docs/learning-retention/course-friends/FRIENDS_CONTEXT.md) §7. Where this plan differs from them, the text says so and why.

**D-F1, relationship. Proposed: mutual only, one mechanism.** One person taps "add friend", the other accepts. Every entrance below leads to the same request, so there is one thing to learn and one thing to build. If both asked each other, they are friends at once.

**D-F2, finding each other. Decided by the owner (2026-12-22): add from the rating, like the reference app; one invite menu, no second one; the QR opens the app the person uses, not Telegram.** This replaces the one-time codes of the first version. How, proposed:

| Entrance | What happens |
|---|---|
| **Rating** (main) | Tap a person, tap "add friend" on the sheet that opens today |
| **The existing invite menu**, link or QR | Someone new joins exactly as today. Someone who already has HSK AI gets "add friend" |
| **People I invited / who invited me** | "Add" on their row |

- *One code.* The menu keeps the learner's existing `users.referral_code`; no second code is created. It is permanent and may be posted publicly, so using it only sends a request, and the owner of the link accepts. That one tap is what makes a public link safe.
- *What changed against the pack:* the pack had no way to ask someone from the rating. The sender still learns nothing new until the other person accepts.
- *Still not included:* search by name or username, and contact sync.

**D-F3, referrals. Proposed: one menu, two outcomes, unchanged counters.** The server decides by the account, not the person by choosing a link:

- **New account:** the referral is recorded exactly as today. The new learner then sees who invited them, with an "add friend" button. This is what the pack asked for; the first version of this plan had it the other way round.
- **Existing account:** a friend request only. No referral is created or activated, even when the learner has no inviter (finding 1). In the bot this is a separate payload, `fr_<code>`, with the existing `new_account_referral_only` option.
- Requests, acceptances and removals never read or write `referrals`.
- *First-friend XP boost (owner's option, not planned).* Recommendation: not in the first release. The main metric is friendships per active learner, and a reward would make it impossible to tell real pairs from pairs made for the reward. Decide after four weeks of data, and only with the shared XP boost, once it is on `main`.

**D-F4, what a friend sees. Proposed: name, avatar, weekly XP, streak, "studied today".**

- Name: `display_name`, else the first word of `full_name`, else a neutral label. The rating's `full_name` fallback and the referral list's `username` fallback are not reused.
- Weekly XP: the same sum and week as the rating, so the two screens agree. The rating already shows it to everyone; streak and "studied today" are what a friend sees in addition.
- Streak: `visible_streaks_for_users` (one query).
- Studied today: an XP event of a type in `LEARNING_ACTIVITY_TYPES` on the friend's local day, so a chest does not count.

**D-F5, limits. Proposed: one friend-quest partner at a time, 50 friends, 20 open requests, 14 days, plus 20 new requests per 24 hours.** The daily number matters more now that anyone in the rating can be asked, and because cancel-and-repeat would otherwise pass the "20 open" limit. Counted from request rows, like the challenge cooldown.

**D-F6, quest goal. Proposed:** `goal = clamp(round10(1.1 × (wA + wB) × days_left / 7), 150, 800)`, where `w` is a partner's average weekly study XP over the last four completed weeks they studied in, or 100 with no history. The floor is three median study days (about 50 XP each) shared by the two. The cap is roughly two learners studying five days at the upper quartile (85). **These are estimates from three quartiles, not a calibration**; F4 starts with an owner-run aggregate read. Separate difficulty tiers are not planned: the formula already grows with the pair, and tiers need a history of finished quests that does not exist yet.

**D-F7, nudge. Proposed: one preset line per partner per the recipient's local day, with its own "reminders from friends" switch.** With that switch off no nudge is offered at all. It is separate from `notifications_enabled`, so a learner can stop friends' reminders in one tap and keep the study reminder. Muting one friend stays as well, because the next week's partner is someone else. The notice always goes to the in-app inbox. The push part is skipped, never queued, when notifications are off, in quiet hours, or within three hours of a Smart reminder. Quiet hours come from `SmartReminderPreference` when set, otherwise 22:00–08:00. *Rejected:* "no push on a day with a Smart reminder". Smart targets exactly the learners who have not studied, so nudges would almost never be pushed.

**D-F8, gift. Proposed: none in the first release.** No gems is **decided**. A later gift would reuse the shared XP boost.

**D-F9, delivery. Proposed: `NotificationDeliveryService` and `CourseNotificationService` only.** The in-app item is always written; Telegram, PWA push or Android is added when allowed. When none of those can reach the partner the nudge is hidden: an item they see only after opening the app cannot call them back. The server returns one `can_nudge` value with no reason. Android is used only for app versions that know friend notices.

**D-F10, leaving. Proposed: remove or block any time, silently; no "leave quest" button.** *Changed to the working value.* A quest ends on its own with the week and takes nothing away when it fails, so most people need no button. Someone who wants out midweek can switch friend quests off, remove the friend or block; the ordinary weekly quest then returns. A removed friend simply disappears from the list. A block also ends open requests; to the blocked person a new request just stays unanswered.

**D-F11, deletion. Proposed: explicit deletes in `user_repo._delete_account`, plus `ON DELETE CASCADE`.** This is the pattern for referrals and challenges. It moves from F3 to **F1**: the tables must never exist without deletion. Notices from this feature carry no friend's name, so nothing about a deleted person stays in someone else's inbox. Data export: the app has no learner export today, so there is nothing to extend; an export built later should include the friend list.

**D-F12, plans. Proposed: everyone.** The owner confirms.

**D-F13, age and consent. Proposed: a "Friends" switch and a "friend quests" switch, no age question for now, and the flag stays closed to the public until the owner sets an age rule.**

- *Friends switch (new).* Off means: no friend sees you, you see no friend list, your invite link no longer adds friends (it still invites new people) and no request reaches you. Friendships are kept and return when it is on again. It gives one tap instead of removing people one by one, and an age rule could later set it off by default. On by default, because nothing happens without the learner's own confirmation.
- *Friend quests switch (new, F4).* Off means no offers, and a running friend quest ends for both without a penalty. Declining already pauses one person for 7 days, but a learner may have many friends.
- *Age.* Checked: no such data exists. Needed from the owner: the intended audience, and whether learners under some age should be excluded. HSK AI cannot tell a child's account today. Adding from the rating makes this rule more important: a stranger can now ask. What lowers the risk: accepting is needed, there is no chat and no free text except the display name, which the rating already shows, and one switch stops all requests. Today any learner in the rating can already send a challenge. F3 adds a friends paragraph to `/privacy`. This is an engineering reading, not legal advice.

## New pieces, and why existing ones do not fit

| New | Needed for | Existing one considered |
|---|---|---|
| `course_friendships` | a consented, symmetric, removable pair | `referrals`: one row per invited person, feeds trial and discount, and an invite is not consent. `course_challenges`: game sessions, open to any league row |
| `course_friend_requests` | who asked whom, with expiry and a silent decline | `referrals`: only new people, one inviter each. `course_challenges`: a game with questions. The invite code itself **is** reused: `users.referral_code` |
| address `/i/<code>` and the file `/.well-known/assetlinks.json` (**F2**) | one address that opens the right app | `/apps?ref=<code>`: the app would then open for every visit to the download page, because app links are matched mainly by path. The new address only redirects: to the app, or to today's invite page |
| `course_friend_blocks` | a block must outlive the friendship | a status on the friendship row: the row is deleted on removal, and a request can be blocked before any friendship exists |
| `CourseFriendsService` | one place for consent, limits and the narrow payload | `ReferralService` and `CourseChallengeService` return Telegram ids and usernames |
| `app/api/course_friends.py` | one contract on three surfaces | extending `invite` or `gamification` would tie friends to payloads that expose ids |
| `friends_enabled`, later `friend_quests_enabled` and `friend_reminders_enabled` on `course_miniapp_profiles` | the three switches | `notifications_enabled` on the same table: one switch for all motivational messages. A settings table: not needed for three values on a row that already holds preferences and is already deleted with the account |
| `course_friend_quests` (**F4**) | an accepted offer with a frozen goal and window | per-learner profile JSON (quests-hub decision 1) cannot hold a shared state; the hub plan itself says stage 5b is where a table is first needed |

**Not added:** a sender, a scheduler, a rate-limit table, a nudge table (the inbox's unique `(user_id, key, dedupe_key)` already gives "once per day"), a settings table, a new web page, a second code, a second invite menu.

### Tables (F1)

All in one additive migration. The head is `0179_portfolio_category_and_owner_time` today; the number is chosen at F1.

- **`course_friendships`**: `id`, `ref` (random, unique), `user_low_id`, `user_high_id` (FK `users.id`, cascade), `created_at`. `CHECK (user_low_id < user_high_id)`, `UNIQUE (user_low_id, user_high_id)`, index on `user_high_id`. Removal deletes the row.
- **`course_friend_requests`**: `id`, `ref` (unique), `from_user_id`, `to_user_id`, `source` (`rating`, `link`, `invited`), `status` (`pending`, `accepted`, `declined`, `cancelled`), `created_at`, `expires_at`, `resolved_at`. `CHECK` the two differ. Indexes on `(from_user_id, created_at)` and `(to_user_id, status)`. Expiry is read from `expires_at`, so no job changes a status.
- **`course_friend_blocks`**: `id`, `ref` (unique), `blocker_user_id`, `blocked_user_id`, `created_at`. `UNIQUE (blocker_user_id, blocked_user_id)`, `CHECK` they differ, index on `blocked_user_id`.

Request rows are deleted 30 days after `expires_at` by the existing hourly retention loop in `app/main.py`, next to the other cleanups. Until then a declined request keeps the sender from asking again without any extra field.

The same migration adds **`course_miniapp_profiles.friends_enabled`** (`NOT NULL`, server default true), the way `0171` added `streak_freezes`. The other two switches come with F4 and F5, when they start to have an effect.

**Mute moves from F3 to F5.** It only affects nudges; a mute button before nudges exist would do nothing. F5 adds its two columns next to the reminder switch.

### References

- **A person in the rating or the invited list** is named by the existing `challenge_ref()`. Android rating and invited rows already carry it as `challenge_ref`; F2 adds the same field to those rows on the Mini App and the PWA. So no client sends a user id or a Telegram id. The server resolves it only among people the caller's rating or invited list shows.
- **A friendship, a request or a block** has its own random `ref`, resolved only among the caller's own rows. It ends with the row, so an old reference cannot reach a person who left.

### Endpoints (F1; block in F3)

One factory registers each path for `/api/v3/friends/…` (Telegram), `/api/v3/pwa/friends/…` and `/api/v3/android/friends/…`. All are `POST` with a strict JSON body, so the existing auth helper covers them, including the PWA origin and CSRF check. Responses are `no-store`.

| Path | Body | Answer |
|---|---|---|
| `overview` | – | `enabled`, `settings`, `invite` (`link`, `code`; `qr` in F2), `requests[]`, `friends[]`, `limits` |
| `person` | `person_ref` or `code` | `name`, `avatar_key`, `state` (`none`, `asked`, `asks_you`, `friend`) |
| `request` | `person_ref` or `code` | `state` |
| `accept`, `decline`, `cancel` | `request_ref` | `ok`; `accept` returns the friend |
| `remove` | `friend_ref` | `ok` |
| `settings` | `friends` (F4, F5: `quests`, `reminders`) | `settings` |
| `block`, `unblock` (F3) | `friend_ref` or `request_ref`; `block_ref` | `ok` |

- Invited people and their counters keep coming from today's invite endpoints; nothing here repeats them. Friends and requests carry the same `person_ref`, so a client can show each person once.
- A blocked sender, a declined request and a person with Friends off all look like `asked`: sent and not answered. The person who blocked sees `blocked` (F3) and can unblock.
- Someone who declined can still change their mind: tapping "add friend" while the other's request is open makes them friends.

With the flag off, `overview` answers `{"enabled": false}` and the rest answer 404. With the learner's own switch off, `overview` answers `enabled` and `settings` only.

### Consistency

- `accept` reads the request, locks both `users` rows in id order, then locks and re-reads the request before checking blocks, limits and the pair. `request` takes the same locks, so two people asking each other at the same moment become friends once. Account deletion takes the `users` lock first too, so the two cannot deadlock and an accept cannot recreate a relation for a deleted account.
- A repeated accept by the same person returns the existing friendship.
- A friendship counts only while both people have Friends on; every read goes through that one rule. A hidden friend still counts toward the 50, so switching back on cannot exceed the limit.
- `overview` uses a fixed number of queries whatever the friend count (friends with profiles, weekly XP, studied today, requests), and it does not delay the rating. The state on a person's sheet comes from one `person` call when the sheet opens.

### Clients (F2)

**One Friends screen, one invite button (owner's decision).** It stays where it is today, from top to bottom: the invite card (the same menu, now with a QR and the code), requests, my friends, people I invited. Each person appears **once**: an invited person who is a friend is shown among friends with their invite status. The order and look are approved on an HTML prototype.

With `enabled: false` the screen stays exactly as it is today. If the request fails, the invite card and the invited people still show and only the friend part offers a retry.

**With the flag on, the link and the QR carry one address, `https://<our site>/i/<code>`:**

| Who opens it | What happens |
|---|---|
| Android with the new app version | The app opens at "add friend" (HTTPS app link) |
| Android with an older version | It has no friends yet: today's page, with "update" and "open in Telegram" |
| iPhone, signed in to HSK AI in Safari | "Add friend" opens at once |
| iPhone with the Home Screen app, or no session | The page: open in Safari, open in Telegram, or copy the code and type it on the Friends screen |
| Learner in Telegram | The page's Telegram button; the bot answers with a button that opens "add friend" in the Mini App |
| Someone without HSK AI | Today's invite page and today's referral, unchanged |

- A web page cannot know which HSK AI a person uses on the same phone. So it opens the app when the phone allows it, and otherwise one more tap remains: at most two buttons for people who already have HSK AI. It shows no name and does not say whether a code exists.
- Links already sent (`/apps?ref=…`) keep working and get the same buttons. With the flag off again, `/i/<code>` still leads to today's invite page, so a shared link or a printed QR never breaks.
- The code goes to the PWA only for a signed-in session. The guest path from the download page to onboarding still carries nothing, as `AGENTS.md` requires.
- App links need the site to list the certificate fingerprints of the app: the release key, and the Play signing key, which only the owner can read in Play Console ([Android documentation](https://developer.android.com/training/app-links/configure-assetlinks)).
- The server returns the QR as a matrix and each client draws it: one small server library, no camera permission, no in-app scanner.
- `/start fr_<code>` is handled before the referral path. A malformed one stops there, like `shop_`; a valid one counts as a referral only for a new account.
- New requests give the recipient at most one inbox notice a day, without a name and without a push. A push would need the switch that comes in F5.

## Interface to the quests hub

The hub calls the service in-process and never reads friend tables.

| Call | Returns |
|---|---|
| `are_friends(user_id, other_user_id)` | `bool`; false while either has Friends off |
| `list_friends(user)` | the D-F4 items: `ref`, `name`, `avatar_key`, `weekly_xp`, `streak`, `studied_today` |
| `friend_card(user, ref)` | one item, or `None` when the friendship ended or is hidden |
| `friend_quest(user)` (F4) | `None`, or `ref`, `friend_ref`, `state`, `goal_xp`, `my_xp`, `partner_xp`, `starts_at`, `ends_at`, `can_nudge` |

- The hub may store `ref` as plain text with no foreign key. `None` means "show the ordinary weekly quest", without a penalty.
- **Mine:** pairing, the goal, shared progress, the nudge. **The hub's:** the card, its place, the reward and its dedupe key (`friend_quest:<ref>`), and the Panda quest.
- Quest progress is a sum over `course_xp_events` in the window, limited to study types. The award transaction does not change and nothing is counted twice.
- **Window (proposed):** from acceptance to the next Monday 00:00 at UTC+5, which is local midnight in both Uzbekistan and Tajikistan. Offers can be accepted Monday to Thursday. The Panda quest resets on the learner's own Monday, so for someone far from UTC+5 the two end at different moments. To be settled with the hub at F4.
- A reward event for this quest must stay out of `LEARNING_ACTIVITY_TYPES`, or a reward would look like study.

## Analytics Impact

New behavior, so new measurement; it lands in the same PR as the behavior (F1 server, F2 clients).

- **Source of truth:** the friend tables and `course_xp_events`. Main metrics: friendships formed per active learner; friend pairs where both studied on the same day; requests sent → accepted, by entrance (rating, link, invited). The denominator is learners active in 30 days on that surface. A pair is counted once and is not split by platform.
- **Events** in `course_miniapp_events`, written by the server after commit, with the actor's own surface: `friend_request_sent` (with its entrance), `friend_request_accepted`, `friend_request_declined`, `friend_removed`, `friend_blocked`, `friends_switch_changed` (which switch, on or off). From clients: `friends_section_shown`. F4: `friend_quest_started`, `friend_quest_completed`, `friend_quest_ended`. F5: `friend_nudge_sent`. No event carries the other learner's id, name or a code.
- **Registry:** a new flow `friends` in `FEATURE_ANALYTICS_COVERAGE.json`, Desktop `not_applicable` (frozen), and an Admin reader for the counts with its chain test. An event without the reader does not count as done.
- **Unchanged:** `referrals` stays `not_instrumented`; friend numbers are never shown as referral conversion. Removals and blocks are reported as totals only.

## Monitoring Impact

- New feature code `friends` in `app/services/monitoring/catalog.py`, and one `ROUTE_MAP` line for each route on each surface.
- Failure signals: 5xx and unhandled errors through `report_server_failure("friends", …)`; list load and confirm failures through the existing web and Android reporters; a nudge transport error (F5).
- Expected answers (unknown code, limit, disabled, 401, 403, 409, 429) are not reported.
- The checker accepts only `covered` or a justified `not_applicable` for new work, so F1 needs a runtime chain test for the server and F2 for each client.
- No report contains a code, a reference or a name.

## Risks / Trade-offs

- **[Few pairs form]** → The friend list has value alone, and the hub always has the Panda quest. If friendships per active learner stay near zero four weeks after opening, stop before F4 and ask the owner.
- **[An idle partner costs the other the weekly reward]** → Without a "leave" button the way out is less visible. What the hub shows beside a friend quest is settled at F4, so that nobody misses the weekly reward only because of a partner.
- **[An invite link is posted publicly]** → It only creates requests; nobody becomes a friend without the owner's tap.
- **[Unwanted requests from the rating]** → 20 a day per sender, one inbox notice a day, silent decline that also blocks repeats for 14 days, block, and the Friends switch.
- **[Someone scans the QR with an app that has its own browser]** → That browser may not open our app. The page then still shows the code.
- **[A friend link creates a referral by mistake]** → Separate payload, new accounts only, and a test with an existing learner who has no inviter.
- **[Display names are free text]** → The rating already shows them to everyone. Whether a report button is required for friends is not checked (open question 7).
- **[A blocked person can still challenge or appear in the rating]** → Out of scope here and stated on the screen; the owner decides (open question 5).
- **[Android lags behind web]** → The server and web work without it; the feature is announced only after the release.
- **[A scan lands in a second account]** → The page never signs anyone up by itself; a person who already has HSK AI sees "open" before "install".
- **[Old Android and friend notices]** → No Android friend push below the first version that knows it.
- **[Deadlock on accept]** → One lock order everywhere: users by id, then the request. Covered by a PostgreSQL concurrency test.

## Migration Plan

1. **Deploy F1 with the flag off.** The migration creates three empty tables and one profile column with a constant default; no existing value changes. The new column and the foreign keys take a short lock on `course_miniapp_profiles` and `users`, so it sets a `lock_timeout` and fails cleanly instead of waiting.
2. **Before the PR:** on a scratch PostgreSQL over TCP, with `DATABASE_URL` asserted first: `create_all` without the new tables, stamp 0179, `upgrade head`, `downgrade -1`, `upgrade head`. Compare `users`, `referrals`, `course_challenges`, payments, profiles and course progress before and after.
3. **Update with the new head:** `EXPECTED_HEAD` and the table list in `scripts/qa_standalone_bootstrap.py`, `tests/test_qa_standalone_bootstrap.py`, the model registry.
4. **Test on production:** the existing flag pattern (the button is hidden for people outside the test list), `COURSE_FRIENDS_ENABLED`, `COURSE_FRIENDS_ALLOWLIST` (user ids) and `COURSE_FRIENDS_ROLLOUT_PERCENT`, with the percent default **0**, so turning the flag on reaches only the allowlist.
5. **Open to everyone** (percent 100) only after F3, the D-F13 answer and the Android release. Values between 0 and 100 are not used: a random part of learners would rarely include both friends.

**Rollback.** Flag off: immediate, keeps the data. Code rollback: older code ignores the tables and the column (it has a server default), and cascade keeps account deletion correct. `downgrade` drops them and **deletes friendships for good**, so it needs the owner's word once real data exists.

## Testing

- **Service (SQLite and PostgreSQL):** consent, every entrance, crossed requests, expiry, limits, silent decline, removal, block in both directions, the Friends switch from both sides, name fallback, "studied today", Telegram-less accounts, deletion.
- **PostgreSQL only:** both ask at once, two accepts at 49 friends, accept against deletion.
- **Privacy:** each response is compared with an exact key list on all three surfaces.
- **Referral safety:** a new account through the shared link is counted exactly as today; an existing learner without an inviter gets no referral row; malformed `fr_` payloads never reach the referral path.
- **Clients:** the web parity guard, both hosts in a browser, Android unit tests, three languages.
- Device checks are with the owner.

## Open Questions

For the owner. None is needed to approve F0. Numbers are kept from the first version.

| № | Question | My recommendation | Needed |
|---|---|---|---|
| 4 | Who is the app for by age, and is there a minimum age for friends? | Owner's rule, then the privacy text | before opening |
| 5 | Should a block also stop challenges? | Yes, as a separate small change | F3 |
| 7 | What do the Google Play answers for this app say about audience and user content? And the SHA-256 of the Play signing key, for the QR to open the app | Owner reads both in Play Console | F2 (key), before the Android release (answers) |
| 10 | How many learners can Telegram, PWA push and Android reach? | Owner-run aggregate read | F5 |
| 11 | An XP boost for both after a first friendship? | Not in the first release (D-F3) | after four weeks of data |
| 12 | In the bot an existing learner can become someone's referral (finding 1), while our page says they cannot. Which is right? | Not touched here; decide separately | any time |

**Closed:** 1 (two meanings of "Friends") and 2 (one-time code): the owner chose one screen, one invite menu and the rating. 3 and 6 are part of approving D-F4 and D-F12. 8 is the owner's separate fix. 9 is a known defect outside this work.

**Not verified:** production data after 2026-12-22, push reachability, Play Console content, any device, the live quests hub (only its copy was read), whether the QR opens the app on real phones, Apple's own statement on links and Home Screen apps, and how installed Android versions draw an inbox notice with an unknown key.
