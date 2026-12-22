# Design

## Context

Motivation and scope: [proposal.md](proposal.md). Required behavior: [course-friendship](specs/course-friendship/spec.md), [course-friend-quest](specs/course-friend-quest/spec.md). Existing code by path: [EVIDENCE_HSK_AI_CODE.md](../../../docs/learning-retention/course-friends/EVIDENCE_HSK_AI_CODE.md), re-read at `origin/main` `0d083b604`. Nothing was run against production, an emulator or a device.

What shapes the approach:

- `users.telegram_id` is nullable, so every relation keys on `users.id`.
- One router factory can already serve three surfaces: `app/api/course_exercise_receipts.py` with `authenticated_course_user(session, request, surface, settings)` from `app/api/course_adaptive.py`.
- The Mini App and the PWA are one page (`app/static/course-v3.html`); new host differences are refused by `tests/test_web_host_parity_guard.py`.
- Each learner has their own local day and week (`CourseGamificationService._local_day`, `_week_start`).
- Android changes reach learners only with a release.

### Not in the corrected pack

The pack was corrected on 2026-12-22 after the first version of this plan. The points it now covers are removed here. These still shape the plan and are not in it, or still differ:

1. **A bare code is unsafe in `/start`.** `cmd_start` treats any unknown payload as a referral code.
2. **Links do not reach every client.** An installed iPhone PWA cannot be opened by a link, and Android has a custom scheme but no HTTPS app links. A typed code is the only way that works everywhere.
3. **No age data (the D-F13 question).** Neither the models nor the migrations have an age, birth date or guardian column. The `/privacy` page (effective 3 November 2026) does not mention age, children, or what one learner sees of another.
4. **`GET /api/v3/invite` has the same raw shape as the league.** It returns Telegram ids, usernames and paid state of invited people. It belongs to the owner's separate fix.
5. **The hub copy is only partly updated.** Its `tasks.md` now defers to this change, but its `design.md` and `course-quests-hub` spec still say "first name and weekly XP only" and "able to leave". This plan follows D-F4 and D-F10 in `FRIENDS_CONTEXT.md`.
6. **Three things the new values touch do not exist on `main`:** a QR generator, a learner data export, and the shared XP boost.
7. **No switch for social messages.** `course_miniapp_profiles.notifications_enabled` turns off motivational messages and the study reminder together; Smart's own preferences cover only the study reminder.

## Goals / Non-Goals

**Goals:** the smallest model that gives consent, narrow visibility, limits, silent exit and full deletion; one server implementation for three clients; an interface the quests hub can use without reading friend tables.

**Non-Goals:** a social graph, feeds, suggestions, chat; changing the rating, referrals (including their known threshold defect) or challenges; choosing the F2 layout (a prototype does that); building the quest card or its reward.

## Decisions (D-F1 … D-F13)

**Every answer here is proposed unless it says decided.** The working values and their basis are in [FRIENDS_CONTEXT.md](../../../docs/learning-retention/course-friends/FRIENDS_CONTEXT.md) §7. Where this plan differs from them, the text says so and why.

**D-F1, relationship. Proposed: mutual only.** Creating a code is the sender's consent, confirming is the other side's. No third step, because a code works once and the sender can remove the person silently. *Alternative:* the sender approves each acceptance. Safer if a code leaks, but every friendship then waits for a second visit, and there are few pairs already.

**D-F2, finding each other. Proposed: a 10-character one-time code, a link that carries it, and a QR of that link.** Crockford base32, shown as `XXXXX-XXXXX`, accepted in any case. That is 50 bits: with 10,000 open codes a guess hits once in about 10¹¹ tries, so no failed-attempt table is needed. The Telegram link is `?start=fr_<code>`. *Alternatives:* a permanent personal code is simpler to share but once posted publicly it admits everyone; username search conflicts with "never show a username".

- *QR (new).* It is for two people in one room. It carries the Telegram link, because that is the only link that opens the app today. So it helps Telegram learners only: someone who uses HSK AI through Google and scans it would land in the bot and could start a second account. The code therefore stays the main element, with the QR below it. The server returns the QR as a matrix and each client draws it: one small server library, no camera permission, no in-app scanner.

**D-F3, referrals. Proposed: separate.** The server may list the caller's own *active* referrals as people they can ask. The name is one the caller already sees today. The invited person must accept. *Differs from the working value:* it lets the app offer "add as friend" when a referral is accepted. Here the inviter starts it, because the offer would show the inviter's name to everyone who joins through a publicly posted referral link. *Why keep this at all:* 90 active referral pairs are the only existing seed.

- *First-friend XP boost (owner's option, not planned).* Recommendation: not in the first release. The main metric is friendships per active learner, and a reward would make it impossible to tell real pairs from pairs made for the reward. Decide after four weeks of data, and only with the shared XP boost, once it is on `main`.

**D-F4, what a friend sees. Proposed: name, avatar, weekly XP, streak, "studied today".**

- Name: `display_name`, else the first word of `full_name`, else a neutral label. The rating's `full_name` fallback and the referral list's `username` fallback are not reused.
- Weekly XP: the same sum and week as the rating, so the two screens agree.
- Streak: `visible_streaks_for_users` (one query).
- Studied today: an XP event of a type in `LEARNING_ACTIVITY_TYPES` on the friend's local day, so a chest does not count.

**D-F5, limits. Proposed: one friend-quest partner at a time, 50 friends, 20 open, 14 days, plus 20 new per 24 hours.** The daily number is added because cancel-and-recreate would otherwise pass the "20 open" limit. Counted from invite rows, like the challenge cooldown.

**D-F6, quest goal. Proposed:** `goal = clamp(round10(1.1 × (wA + wB) × days_left / 7), 150, 800)`, where `w` is a partner's average weekly study XP over the last four completed weeks they studied in, or 100 with no history. The floor is three median study days (about 50 XP each) shared by the two. The cap is roughly two learners studying five days at the upper quartile (85). **These are estimates from three quartiles, not a calibration**; F4 starts with an owner-run aggregate read. Separate difficulty tiers are not planned: the formula already grows with the pair, and tiers need a history of finished quests that does not exist yet.

**D-F7, nudge. Proposed: one preset line per partner per the recipient's local day, with its own "reminders from friends" switch.** With that switch off no nudge is offered at all. It is separate from `notifications_enabled`, so a learner can stop friends' reminders in one tap and keep the study reminder. Muting one friend stays as well, because the next week's partner is someone else. The notice always goes to the in-app inbox. The push part is skipped, never queued, when notifications are off, in quiet hours, or within three hours of a Smart reminder. Quiet hours come from `SmartReminderPreference` when set, otherwise 22:00–08:00. *Rejected:* "no push on a day with a Smart reminder". Smart targets exactly the learners who have not studied, so nudges would almost never be pushed.

**D-F8, gift. Proposed: none in the first release.** No gems is **decided**. A later gift would reuse the shared XP boost.

**D-F9, delivery. Proposed: `NotificationDeliveryService` and `CourseNotificationService` only.** The in-app item is always written; Telegram, PWA push or Android is added when allowed. When none of those can reach the partner the nudge is hidden: an item they see only after opening the app cannot call them back. The server returns one `can_nudge` value with no reason. Android is used only for app versions that know friend notices.

**D-F10, leaving. Proposed: remove or block any time, silently; no "leave quest" button.** *Changed to the working value.* A quest ends on its own with the week and takes nothing away when it fails, so most people need no button. Someone who wants out midweek can switch friend quests off, remove the friend or block; the ordinary weekly quest then returns. A removed friend simply disappears from the list. A block also ends open invites and answers like a wrong code.

**D-F11, deletion. Proposed: explicit deletes in `user_repo._delete_account`, plus `ON DELETE CASCADE`.** This is the pattern for referrals and challenges. It moves from F3 to **F1**: the tables must never exist without deletion. Notices from this feature carry no friend's name, so nothing about a deleted person stays in someone else's inbox. Data export: the app has no learner export today, so there is nothing to extend; an export built later should include the friend list.

**D-F12, plans. Proposed: everyone.** The owner confirms.

**D-F13, age and consent. Proposed: a "Friends" switch and a "friend quests" switch, no age question for now, and the flag stays closed to the public until the owner sets an age rule.**

- *Friends switch (new).* Off means: no friend sees you, you see no friend list, your codes stop working and no request reaches you. Friendships are kept and return when it is on again. It gives one tap instead of removing people one by one, and an age rule could later set it off by default. On by default, because nothing happens without the learner's own confirmation.
- *Friend quests switch (new, F4).* Off means no offers, and a running friend quest ends for both without a penalty. Declining already pauses one person for 7 days, but a learner may have many friends.
- *Age.* Checked: no such data exists. Needed from the owner: the intended audience, and whether learners under some age should be excluded. HSK AI cannot tell a child's account today. What lowers the risk: no search, no chat, no free text except the display name, which the rating already shows. F3 adds a friends paragraph to `/privacy`. This is an engineering reading, not legal advice.

## New pieces, and why existing ones do not fit

| New | Needed for | Existing one considered |
|---|---|---|
| `course_friendships` | a consented, symmetric, removable pair | `referrals`: one row per invited person, feeds trial and discount, and an invite is not consent. `course_challenges`: game sessions, open to any league row |
| `course_friend_invites` | one-time code or request with expiry | `users.referral_code`: permanent, public, carries rewards. Reusing it would mix the two systems |
| `course_friend_blocks` | a block must outlive the friendship | a status on the friendship row: the row is deleted on removal, and a request can be blocked before any friendship exists |
| `CourseFriendsService` | one place for consent, limits and the narrow payload | `ReferralService` and `CourseChallengeService` return Telegram ids and usernames |
| `app/api/course_friends.py` | one contract on three surfaces | extending `invite` or `gamification` would tie friends to payloads that expose ids |
| `friends_enabled`, later `friend_quests_enabled` and `friend_reminders_enabled` on `course_miniapp_profiles` | the three switches | `notifications_enabled` on the same table: one switch for all motivational messages. A settings table: not needed for three values on a row that already holds preferences and is already deleted with the account |
| `course_friend_quests` (**F4**) | an accepted offer with a frozen goal and window | per-learner profile JSON (quests-hub decision 1) cannot hold a shared state; the hub plan itself says stage 5b is where a table is first needed |

**Not added:** a sender, a scheduler, a rate-limit table, a nudge table (the inbox's unique `(user_id, key, dedupe_key)` already gives "once per day"), a settings table, a public web page.

### Tables (F1)

All in one additive migration. The head is `0179_portfolio_category_and_owner_time` today; the number is chosen at F1.

- **`course_friendships`**: `id`, `ref` (random, unique), `user_low_id`, `user_high_id` (FK `users.id`, cascade), `created_at`. `CHECK (user_low_id < user_high_id)`, `UNIQUE (user_low_id, user_high_id)`, index on `user_high_id`. Removal deletes the row.
- **`course_friend_invites`**: `id`, `ref` (unique), `inviter_user_id`, `code` (unique, null for a request), `invitee_user_id` (set for a request, or when a code is accepted), `status` (`pending`, `accepted`, `declined`, `cancelled`), `created_at`, `expires_at`, `resolved_at`. Indexes on `(inviter_user_id, created_at)` and `invitee_user_id`. Expiry is read from `expires_at`, so no job changes a status.
- **`course_friend_blocks`**: `id`, `ref` (unique), `blocker_user_id`, `blocked_user_id`, `created_at`. `UNIQUE (blocker_user_id, blocked_user_id)`, `CHECK` they differ, index on `blocked_user_id`.

Invite rows are deleted 30 days after `expires_at` by the existing hourly retention loop in `app/main.py`, next to the other cleanups. Until then a declined request keeps the pair from being asked again (D-F3) without any extra field.

The same migration adds **`course_miniapp_profiles.friends_enabled`** (`NOT NULL`, server default true), the way `0171` added `streak_freezes`. The other two switches come with F4 and F5, when they start to have an effect.

**Mute moves from F3 to F5.** It only affects nudges; a mute button before nudges exist would do nothing. F5 adds its two columns next to the reminder switch.

### References

Friendships, invites and blocks each have a random `ref`, resolved **only** among the caller's own rows. That is the `challenge_ref` rule. Its HMAC is not used for friends, because it gives the same value to every viewer, so two learners could match their lists. For the "people I invited" suggestions, which have no row of their own, the existing `challenge_ref()` is reused as is.

### Endpoints (F1; block in F3)

One factory registers each path for `/api/v3/friends/…` (Telegram), `/api/v3/pwa/friends/…` and `/api/v3/android/friends/…`. All are `POST` with a strict JSON body, so the existing auth helper covers them, including the PWA origin and CSRF check. Responses are `no-store`.

| Path | Body | Answer |
|---|---|---|
| `overview` | – | `enabled`, `settings`, `friends[]`, `requests[]`, `invites[]`, `suggestions[]`, `limits` |
| `settings` | `friends` (F4, F5: `quests`, `reminders`) | `settings` |
| `invite` | – | `code`, `telegram_url`, `qr`, `expires_at`, `ref` |
| `request` | `person_ref` | `ok` |
| `cancel` | `invite_ref` | `ok` |
| `preview` | `code` | `name`, `avatar_key` |
| `accept` | `code` or `request_ref` | the new friend |
| `decline` | `request_ref` | `ok` |
| `remove` | `friend_ref` | `ok` |
| `block`, `unblock` (F3) | `friend_ref` or `request_ref`; `block_ref` | `ok` |

With the flag off, `overview` answers `{"enabled": false}` and the rest answer 404. With the learner's own switch off, `overview` answers `enabled` and `settings` only.

### Consistency

- `accept` reads the invite, locks both `users` rows in id order, then locks and re-reads the invite before checking blocks, limits and the pair. Account deletion takes the `users` lock first too, so the two cannot deadlock and an accept cannot recreate a relation for a deleted account.
- Creating an invite locks the sender's `users` row, so the limits hold under double taps. The challenge service uses the same lock.
- A repeated accept by the same person returns the existing friendship.
- A friendship counts only while both people have Friends on; every read goes through that one rule. A hidden friend still counts toward the 50, so switching back on cannot exceed the limit.
- `overview` uses a fixed number of queries whatever the friend count (friends with profiles, weekly XP, studied today, invites), and it does not delay the current list.

### Clients (F2)

The entry is the existing Friends tab, so navigation does not change. **Proposed:** two sections on it, "my friends" first, then today's invited people. The owner decides on an HTML prototype before any client code. With `enabled: false` the screen stays exactly as it is today. If the request fails, the invited people still show and only the friend section offers a retry.

- **Telegram:** `cmd_start` handles `fr_` before the referral path and fails closed, like `shop_`. The bot answers with the Mini App button; confirming happens in the app.
- **PWA:** typed code only.
- **Android:** typed code, and `pomp-hsk-ai://friend/<code>` next to the existing referral link.
- A person without an account starts normally and enters the code afterwards. The server does not remember a code for an unknown person.
- A request or an acceptance writes one inbox notice without a name, action `rating`, push suppressed.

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

- **Source of truth:** the friend tables and `course_xp_events`. Main metrics: friendships formed per active learner; friend pairs where both studied on the same day; invites created → accepted. The denominator is learners active in 30 days on that surface. A pair is counted once and is not split by platform.
- **Events** in `course_miniapp_events`, written by the server after commit, with the actor's own surface: `friend_invite_created` (code or request), `friend_invite_accepted`, `friend_invite_declined`, `friend_removed`, `friend_blocked`, `friends_switch_changed` (which switch, on or off). From clients: `friends_section_shown`. F4: `friend_quest_started`, `friend_quest_completed`, `friend_quest_ended`. F5: `friend_nudge_sent`. No event carries the other learner's id, name or a code.
- **Registry:** a new flow `friends` in `FEATURE_ANALYTICS_COVERAGE.json`, Desktop `not_applicable` (frozen), and an Admin reader for the counts with its chain test. An event without the reader does not count as done.
- **Unchanged:** `referrals` stays `not_instrumented`; friend numbers are never shown as referral conversion. Removals and blocks are reported as totals only.

## Monitoring Impact

- New feature code `friends` in `app/services/monitoring/catalog.py`, and one `ROUTE_MAP` line for each route on each surface.
- Failure signals: 5xx and unhandled errors through `report_server_failure("friends", …)`; list load and confirm failures through the existing web and Android reporters; a nudge transport error (F5).
- Expected answers (wrong code, limit, disabled, 401, 403, 409, 429) are not reported.
- The checker accepts only `covered` or a justified `not_applicable` for new work, so F1 needs a runtime chain test for the server and F2 for each client.
- No report contains a code, a reference or a name.

## Risks / Trade-offs

- **[Few pairs form]** → The friend list has value alone, and the hub always has the Panda quest. If friendships per active learner stay near zero four weeks after opening, stop before F4 and ask the owner.
- **[An idle partner costs the other the weekly reward]** → Without a "leave" button the way out is less visible. What the hub shows beside a friend quest is settled at F4, so that nobody misses the weekly reward only because of a partner.
- **[A code is posted publicly]** → One use, 14 days, cancel, silent removal, block.
- **[Unwanted requests]** → Only to the sender's own active referrals; a decline blocks repeats until expiry.
- **[Display names are free text]** → The rating already shows them to everyone. Whether a report button is required for friends is not checked (open question 7).
- **[A blocked person can still challenge or appear in the rating]** → Out of scope here and stated on the screen; the owner decides (open question 5).
- **[Android lags behind web]** → Typed codes and the server list work without it; the feature is announced only after the release.
- **[Old Android and friend notices]** → No Android friend push below the first version that knows it.
- **[Deadlock on accept]** → One lock order everywhere: users by id, then the invite. Covered by a PostgreSQL concurrency test.

## Migration Plan

1. **Deploy F1 with the flag off.** The migration creates three empty tables and one profile column with a constant default; no existing value changes. The new column and the foreign keys take a short lock on `course_miniapp_profiles` and `users`, so it sets a `lock_timeout` and fails cleanly instead of waiting.
2. **Before the PR:** on a scratch PostgreSQL over TCP, with `DATABASE_URL` asserted first: `create_all` without the new tables, stamp 0179, `upgrade head`, `downgrade -1`, `upgrade head`. Compare `users`, `referrals`, `course_challenges`, payments, profiles and course progress before and after.
3. **Update with the new head:** `EXPECTED_HEAD` and the table list in `scripts/qa_standalone_bootstrap.py`, `tests/test_qa_standalone_bootstrap.py`, the model registry.
4. **Test on production:** the existing flag pattern, `COURSE_FRIENDS_ENABLED`, `COURSE_FRIENDS_ALLOWLIST` (user ids) and `COURSE_FRIENDS_ROLLOUT_PERCENT`, with the percent default **0**, so turning the flag on reaches only the allowlist.
5. **Open to everyone** (percent 100) only after F3, the D-F13 answer and the Android release. Values between 0 and 100 are not used: a random part of learners would rarely include both friends.

**Rollback.** Flag off: immediate, keeps the data. Code rollback: older code ignores the tables and the column (it has a server default), and cascade keeps account deletion correct. `downgrade` drops them and **deletes friendships for good**, so it needs the owner's word once real data exists.

## Testing

- **Service (SQLite and PostgreSQL):** consent, one-time use, expiry, limits, silent decline, removal, block in both directions, the Friends switch from both sides, name fallback, "studied today", Telegram-less accounts, deletion.
- **PostgreSQL only:** two accepts of one code, two accepts at 49 friends, accept against deletion.
- **Privacy:** each response is compared with an exact key list on all three surfaces.
- **Referral safety:** referral rows and counters are identical before and after; malformed `fr_` payloads never reach the referral path.
- **Clients:** the web parity guard, both hosts in a browser, Android unit tests, three languages.
- Device checks are with the owner.

## Open Questions

For the owner. Only question 2 is needed to approve F0. Numbers are kept from the first version.

| № | Question | My recommendation | Needed |
|---|---|---|---|
| 1 | "Friends" already means invited people. Two sections on one screen, or rename one? | Two sections; decide on the prototype | F2 |
| 2 | Is a one-time code with no second approval by the sender enough? | Yes | F0 approval |
| 4 | Who is the app for by age, and is there a minimum age for friends? | Owner's rule, then the privacy text | before opening |
| 5 | Should a block also stop challenges? | Yes, as a separate small change | F3 |
| 7 | What do the Google Play answers for this app say about audience and user content? I could not check them | Owner checks in Play Console | before the Android release |
| 10 | How many learners can Telegram, PWA push and Android reach? | Owner-run aggregate read | F5 |
| 11 | An XP boost for both after a first friendship? | Not in the first release (D-F3) | after four weeks of data |

**Closed:** 3 (shared fields) and 6 (plans) are now part of approving D-F4 and D-F12. 8 (ids in rating and invite responses) is the owner's separate fix. 9 (referral threshold) is a known defect outside this work.

**Not verified:** production data after 2026-12-22, push reachability, Play Console content, any device, the live quests hub (only its copy was read), how well the QR scans on real phones, and how installed Android versions draw an inbox notice with an unknown key.
