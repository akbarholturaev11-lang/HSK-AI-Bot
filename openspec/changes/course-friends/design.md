# Design

## Context

Motivation and scope: [proposal.md](proposal.md). Behavior: [course-friendship](specs/course-friendship/spec.md), [course-friend-quest](specs/course-friend-quest/spec.md). Code was read at `origin/main` `0d083b604`.

What shapes the approach:

- `users.telegram_id` is nullable, so every relation keys on `users.id`.
- One router factory can already serve three surfaces: `app/api/course_exercise_receipts.py` with `authenticated_course_user` from `app/api/course_adaptive.py`.
- The Mini App and the PWA are one page (`course-v3.html`). Android changes reach learners only with a release.
- The rating shows every learner with a profile, and already opens a person's sheet.

Found in the code, and not in the handoff pack:

1. **An existing learner can become a referral today.** `cmd_start` attaches the code of an invite link to any Telegram learner who has no inviter and no approved payment, not only to new ones (`can_attach_start_referral`, `onboarding_service.py:28`). The download page tells people the opposite. Read, not run. Adding a friend must therefore never go through a plain `?start=<code>` link.
2. **No link opens the learner's own app yet.** The invite link opens the download page. Android has a custom scheme but no HTTPS app links. On iPhone a link cannot open an installed Home Screen app ([compatibility notes](https://firt.dev/notes/pwa-ios/); to be checked on a real iPhone).
3. **No age data before this change.** No model, migration or public text had it, and `/privacy` did not mention what one learner sees of another.
4. **The quests hub copy still differs in two places** ("first name and weekly XP only", "able to leave"). This plan follows `FRIENDS_CONTEXT.md`.

## Goals / Non-Goals

**Goals:** the smallest model that gives agreement, narrow visibility, limits, silent exit and full deletion; one server for three clients.

**Non-Goals:** a social graph, feeds, suggestions, chat; changing the rating or referrals, or challenges beyond the block; choosing the screen layout (a prototype does that).

## Simplified on 2026-12-22

The owner asked to simplify without losing quality and to merge similar work.

| Before | Now | Why nothing is lost |
|---|---|---|
| Three tables: friendships, requests, blocks | **One row per pair of learners** | Between two people only one thing is true at a time. One unique row makes a duplicate friendship impossible, and "both asked" is simply the second tap on the same row |
| Random references per friendship, request and block, plus the rating's | **One reference: the one the rating already has** | It never exposes an id, and is looked up only among people the caller may see |
| Ten commands on three surfaces | **Four:** `overview`, `person`, `action`, `settings` | Accepting is adding someone who asked you. Cancel, decline and remove are one "remove": the row knows which it is |
| Separate lists of friends, sent and received requests, blocks | **One list of people, each with a state** | The same item everywhere, so the client groups by `state` |
| Three flag settings, one with a "0 or 100 only" rule | **Two:** on for everyone, or on for a test list | No percent that must never be set wrong |
| Friend events in the analytics log | **Numbers from the table itself** | The row has who asked, from where, when, and when it was accepted. An event could be lost or doubled. Limit: old requests are kept 30 days, so the numbers about requests cover the last 30 days |
| Five stages, three of them with server work | **Three** | Blocking, the switch and deletion exist before anyone can use the feature |
| Mute for one friend | **Dropped** | There is one quest partner a week. The reminder switch, removing and blocking cover it |

## Decisions

**D-F1, one mechanism.** One person taps "add friend", the other agrees. If both tapped, they are friends at once. Every entrance leads to this.

**D-F2, entrances.**

| Entrance | What happens |
|---|---|
| **Rating** (main) | Tap a person, tap "add friend" on the sheet that opens today |
| **The existing invite menu**, link or QR | Someone new joins exactly as today. Someone who already has HSK AI gets "add friend" |
| **People I invited / who invited me** | "Add" on their row |

The invite code is the existing `users.referral_code`. It is permanent and may be public, so using it only sends a request. No search by name, no contact sync.

**D-F3, referrals.** The server decides by the account, not by the link. A new account is a referral exactly as today, and then sees who invited them with "add friend". An existing account can only send a friend request. The friend code never writes `referrals`; it only reads who came by whose invitation, to show it on the row. No XP for a friendship in the first release: a reward would make it impossible to tell real pairs from pairs made for the reward.

**D-F4, what a friend sees.** Name (`display_name`, else the first word of `full_name`, else empty and the client shows its own neutral word; never the username), avatar, weekly XP (the same sum and week as the rating), streak (`visible_streaks_for_users`), and "studied today" (an XP event from `LEARNING_ACTIVITY_TYPES` on the friend's local day, so a chest does not count).

**D-F5, limits.** 50 friends, 20 open requests, 20 new requests in 24 hours, a request lives 14 days.

**D-F10, silence.** Nobody is told about a decline, a removal, a block or a switch. A blocked sender, a declined request and a person with Friends off all look the same to the sender: sent, not answered.

**Block and challenges** (question 5, the owner on 2026-12-22: a block stops them). The same silence as with requests. `CourseChallengeService` asks `CourseFriendsService.has_blocked`:

| Who challenges | What happens |
|---|---|
| The blocked learner | It looks sent. The row is stored as `hidden`, answers "pending" to the sender, never appears for the blocker, sends no bot message, and stays hidden after an unblock |
| The blocker | No challenge or chat button in that profile; the server refuses with `challenge_blocked_by_you` |
| A challenge already waiting when the block is set | Ends: theirs becomes hidden, the blocker's own is closed as rejected |
| One already being played | Can be finished; the blocker gets no message about it |

A block works while Friends is open for the blocker, like everything else here. It can be set on a friend, on someone who asked and from a code, not on any stranger in the rating.

**D-F11, deletion.** An explicit delete in `user_repo._delete_account` plus `ON DELETE CASCADE`. In stage 1, because the table must never exist without it. HSK AI has no learner data export today; one built later should include friends.

**D-F13, switch and age.** Friends is on by default, because nothing happens without the learner's own tap. Off hides the learner from friends and stops requests; friendships are kept. The owner's age rule is below.

### The age rule (question 4, decided by the owner on 2026-12-22)

The owner's words: as in Duolingo, 13 years or the country's age of digital consent. A younger learner is found only by an exact username or an invite link, is not recommended to adults, gets no free text, and appears in the rating under a random name.

| Part of the rule | In HSK AI |
|---|---|
| Who is protected | Under 13, or under the consent age of the learner's country (`app/services/learner_age.py`) |
| Exact username or link | The invite code, link or QR, and people already connected by an invitation. HSK AI has no username of its own, and a Telegram one would open a chat |
| Not recommended | HSK AI recommends nobody. The rating is the only place to pick a person, so it never reaches a child: the request looks sent and stays unanswered, as with a block. A child cannot add from the rating either |
| No free text | HSK AI has no chat. The Mini App's "write" button opens Telegram by username, so a child's username is never sent. The Mini App rating still carries Telegram ids, for everybody; the owner's branch `fix/miniapp-rating-ids-20261222` removes them and should be merged before opening |
| Random name in the rating | An ordinary first name, always the same one for that learner. The rating, challenges, the bot's challenge messages and "you were overtaken" use it, on every client. The learner sees their own name |

- **Found first** (the owner, the same day: "the app finds the country and the age itself"). An hourly pass, `protect_children`, reads what is already there:
  - **Age:** the birth date in the learner's Telegram profile, when it has a year and Telegram shows it to the bot (`getChat`, field `birthdate`).
  - **Country:** the device time zone the clients already save for reminders (`smart_reminder_preferences.timezone_name`). It names a country well enough, because only the consent age is needed. An unknown zone means 13.
- **Nothing else says how old a learner is.** Google, Apple and email sign-in give no age, a browser and a phone neither. How many learners that leaves is not known; it can be counted after the first pass (`child_until IS NULL`).
- **Asked once, when it is needed** (question 13, the owner on 2026-12-22: handle unknown ages in a safe way, and ask the age only at the right moment, without bothering anyone). Between strangers from the rating an unknown age counts as unsafe, everywhere else nothing changes:

  | Moment, age unknown | What happens |
  |---|---|
  | Taps "add friend" on a stranger in the rating | The window asks for the birth year; then the request goes out by itself, or the learner is led to the code |
  | A stranger from the rating asks them | The request waits, and the sender sees "sent". The Friends screen opens the same window by itself, once; when it is closed one row stays: how many wait, not who |
  | A code, link, invitation or an existing friend; the rating; challenges; lessons | No question, as before |

  - Only the year, because it is enough: the protection ends after December of the year in question, so a learner is protected some months too long, never too short.
  - **The window** (the owner, the same day: no extra step, one screen, a title, a wheel like a drum, in the middle, the background a little blurred, with a character, not too formal or frightening): the Panda, "Your birth year?", one short line, three rows of the wheel, one button. The wheel starts 20 years back, which says nothing about the learner, so the button waits for a turn or a tap.
  - The window does not say which age leads where, so it does not teach a child what to answer. A false year cannot be noticed; this is the limit of every such question.
  - The first answer counts. The wheel offers 3–110 years; the server refuses anything else and stores nothing. Correction is through support, as below.
  - The rating name and the Mini App's "write" button of a learner with an unknown age stay as today. Hiding them would change the rating for most adults.
- **Google Play's Age Signals** is the one other source found ([documentation](https://developer.android.com/google/play/age-signals/use-age-signals-api)). It returns an age range to an app installed from Play after Google's own prompt to the learner, was announced for all users from 2026-12-11, and needs a new library and the owner's agreement in Play Console. Not built (question 14).
- **What is kept.** `users.age_checked_at` and `users.child_until`: empty while the age is unknown, 1970-01-01 when no protection applies, otherwise the first day of the month after the birthday that ends it. Not the birth date, not the year and not the country, but the end of the protection lets one work out a child's birth year, so the window says "others do not see it", not "we do not keep it". The protection ends by itself, at most a month late.
- **Not lifted by editing the profile.** A learner whose age is known is not read again. Correction is through support: `UPDATE users SET age_checked_at = NULL, child_until = NULL WHERE id = …` reads the profile again. Admin has no button for it.
- **When.** Up to 200 profiles an hour, the most recently active first; an empty answer is read again after 30 days. Requests from the rating that waited for a child disappear when they are found; a friendship both sides had agreed to stays. While Friends is closed nothing is read; while it is tested, only testers.
- **Why an ordinary name.** "Panda 4821" next to real names would point at the children. A made-up first name does not.
- **Consent ages** come from secondary sources read as search excerpts on 2026-12-22 ([gdprlocal](https://gdprlocal.com/digital-age-of-consent-under-the-gdpr/), [privacydesign](https://privacydesign.ch/kb/ages/), [alphabetaminds](https://alphabetaminds.com/articles/digital-age-of-consent-europe), [sporty.plus](https://www.sporty.plus/blog/age-of-digital-consent-by-country), [FPF on China](https://fpf.org/wp-content/uploads/2022/06/ABLI-FPF-Consent-Project-China-Jurisdiction-Report.pdf)). Where they disagree the higher age is used. **Not found, so 13:** Uzbekistan, Tajikistan, Russia, Kazakhstan, Kyrgyzstan. **Entered without reading a source:** South Korea 14. A lawyer has not looked at the list, and whether parental consent is needed for the account itself is outside this change.
- **Compared with Duolingo.** Its [privacy policy](https://www.duolingo.com/privacy) defines child users the same way. The random name and the exact-username search were not found there; they follow the owner's words.

**Stage 3 (D-F6, D-F7, D-F9):** see "Stage 3 as built".

## New pieces, and why existing ones do not fit

| New | Needed for | Existing one considered |
|---|---|---|
| `course_friendships` | an agreed, symmetric, removable pair, its request and its block | `referrals`: one inviter per new person, feeds trial and discount. `course_challenges`: game sessions. Both return Telegram ids and usernames |
| `CourseFriendsService`, `app/api/course_friends.py` | one place for agreement, limits and the narrow answer | extending the rating or invite endpoints would tie friends to payloads that expose ids |
| `course_miniapp_profiles.friends_enabled` | the switch | `notifications_enabled`: all motivational messages in one switch |
| address `/i/<code>` and `/.well-known/assetlinks.json` (**stage 2**) | one address that opens the right app | `/apps?ref=<code>`: the app would then open for every visit to the download page |
| `course_friend_quests` (**stage 3**) | an accepted offer with a frozen goal and window | per-learner profile JSON cannot hold a shared state |

Not added: a sender, a scheduler, a rate-limit table, a settings table, a web page, a second code or invite menu.

### The table

`course_friendships`, one row per pair (`app/db/models/course_friendship.py`):

| Column | Meaning |
|---|---|
| `user_low_id`, `user_high_id` | the two learners, lower id first; unique together; cascade with the account |
| `status` | `pending`, `friends` or `ended` |
| `requested_by_id`, `requested_at`, `source` | who asked last, when, and from where (`rating`, `link`) |
| `declined_at` | the request is hidden from the other person: they declined it, had blocked the sender, or had Friends off. The sender still sees "sent" |
| `accepted_at` | when they became friends |
| `low_blocked_at`, `high_blocked_at` | set when that learner blocks the other |

A request is open for 14 days after `requested_at`; no job changes a status. The existing hourly cleanup deletes rows that are not a friendship, carry no block and did not change for 30 days.

### Commands (stage 1)

`POST /api/v3/friends/…` (Telegram), `/api/v3/pwa/friends/…`, `/api/v3/android/friends/…`, with a strict JSON body and `no-store`. A person is named by `person_ref` (the rating's `challenge_ref`) or by an invite `code`.

| Path | Body | Answer |
|---|---|---|
| `overview` | – | `enabled`, `friends_on`, `rating_add` (false for a child), `age_needed`, `waiting` (requests that wait for the age), `invite` (code, link, QR as rows of 0 and 1), `people[]` |
| `person` | who | one person |
| `action` | who, and `add`, `remove`, `block` or `unblock` | the person after it |
| `settings` | `friends_on` | `friends_on` |
| `settings` | `birth_year` | `age_needed`, `rating_add` |

A person is `person_ref`, `name`, `avatar_key`, `state`; a friend also has `weekly_xp`, `streak`, `studied_today`. In the list a person connected by an invitation also has `invite`: `inviter`, `active` or `pending`. States: `none`, `asked`, `asks_you`, `friend`, `blocked` (by the caller), `self`.

- `person_ref` is looked up first among the caller's own rows, then among learners in the rating. An account id in a body is refused.
- Outside the test list, `overview` answers `{"enabled": false}` and the rest 404. A person outside the test list cannot be found either, so testers never disturb real learners.
- With the caller's switch off, `overview` returns no people, and `person` and `action` answer 409.
- When a friend has Friends off, they leave the caller's list. In the rating they look like someone the caller is not friends with; asking again looks sent. The friendship is kept underneath.
- An account blocked by the admin gets the same answer as a closed feature.
- At most 50 people per state in one answer, because incoming requests have no limit of their own.
- Refusals: `friend_not_found`, `friend_self`, `friend_limit` (never says whose list), `friend_request_limit`, `friend_blocked_by_you`, `friends_off`, `friend_link_only` (a child who adds from the rating), `friend_age_needed` (the age is unknown there), `friend_age_invalid`.

### Consistency

- Every change locks both `users` rows, lower id first, then reads the pair. The lock is `FOR NO KEY UPDATE`: it stops other friend changes and account deletion, but not unrelated writes that only refer to the learner. So limits hold under double taps, two people asking each other become friends once, and an answer cannot bring back a deleted account. Account deletion takes the same lock.
- Repeating an action gives the same answer and changes nothing.
- Asking again after a cancel continues the same request: it does not wake a declined one, does not restart its 14 days and does not avoid the daily limit.
- `overview` uses a fixed number of queries whatever the number of friends.

## Stage 2: clients

- **One Friends screen**, where it is today: the invite card, requests, friends, people I invited. Each person appears once. With `enabled: false` it stays exactly as it is now. If the request fails, the invite card and invited people still show.
- **The rating sheet** shows the person's state and one button. `challenge_ref`, which Android rows already have, is added to the Mini App and PWA rows.
- **The link and the QR** carry `https://<our site>/i/<code>`:

| What opened it | Order of checks (owner, 2026-12-23) |
|---|---|
| Android with the new version, any scanner | The app opens at "add friend" before any browser (HTTPS app link) |
| A browser where the learner is signed in to HSK AI | "Add friend" opens at once |
| Telegram's own browser, or a browser inside another Android app | The bot |
| An Android browser | The app, if it is installed; otherwise the bot. The browser checks this itself (`intent:` address with a fallback) |
| iPhone or iPad | The bot. Android is never checked. If HSK AI was open in this Safari before, the page stays and lets the learner choose |
| A computer, a search engine, a link preview | The invite page |

- The bot answers a learner with a button that opens "add friend" in the Mini App. A new person goes through the ordinary start with the invitation kept.
- Going on happens once per tab, after the page is in the history, so Back returns to the page: two buttons for people who already have HSK AI, the code to type, and the ordinary invitation.
- **What a page cannot know.** iOS tells no page whether an app is on the Home Screen, and a link cannot open that app. The nearest sign is `__Host-hskai-known`: the signed-in PWA course page leaves it for a year, with no identity in it and only while friend links are open. Which app scanned the code is visible only when that app opens its own browser.
- The Android rules were read in Chromium's code (`ExternalNavigationHandler`, `RedirectHandler`), not tried on a phone.
- The address only redirects. With the feature off it leads to today's page, so a shared link or a printed QR never breaks. The page shows no name.
- The code reaches the PWA only in a signed-in session; the guest path to onboarding still carries nothing, as `AGENTS.md` requires.
- App links need the certificate fingerprints of the app ([Android documentation](https://developer.android.com/training/app-links/configure-assetlinks)). The default is the certificate every release is checked against (`RELEASE_CERT_SHA256` in `android-release.yml`), so the Direct APK is covered. It covers Google Play too if Play App Signing uses the same key, as our Play documents require; the owner sees that in Play Console → App integrity.
- In the bot, `fr_<code>` is handled before the referral path. A malformed one stops there; a valid one counts as a referral only for a new account.
- The QR comes from the server as a matrix; each client draws it.
- The three clients learn that Friends is open from one field, `friends: true`, in the course map they already load. Without it nothing of Friends is loaded or asked.
- `ANDROID_APP_LINK_SHA256` (comma-separated) replaces that default. Android versions without the app link open the page, and the page opens the app.
- **Notices** use the existing course notices (`course_user_notifications`): one for new requests and one for accepted requests, each at most once per local day of the reader. No push, no name, nothing for a request the reader will never see, and nothing for a decline.
- **Installed Android versions** draw a notice as title and text, and its stored action `rating` opens the Rating tab. They cannot answer there: the learner answers in the Mini App, the PWA or the new version. The Mini App has no inbox; it shows the number of waiting requests on the Friends button and in the profile.

### The owner's reference frames

The twelve frames in `docs/learning-retention/course-friends/evidence/screenshots/` are a sample of layout only: no art, colour or text is taken. **None of them shows a friend list, a friend's profile or a QR**; those screens follow the written facts in `EVIDENCE_DUOLINGO.md` §9 and HSK AI's own design.

| Frame | What it shows | Here |
|---|---|---|
| K49 | Pair quest: shared bar, both shares, remind button | Stage 3: prototype only |
| K133, K134 | Reminder sheet: preset line, four pictures, one button | Stage 3: prototype only |
| K135 | Gift for gems | Not planned (D-F8) |
| K143–K145 | A switch per friend feature | One Friends switch now; the pair quest and its reminder get theirs in stage 3 |
| K48 | "A new pair quest started" | Stage 3: prototype only |
| K114–K116 | Quests tab around the card | The owner's quests hub |
| K105 | Streak after a lesson | Not part of this work |

The stage 3 prototype is `docs/learning-retention/course-friends/prototype/friends-stage3.html`: the frames' layout (K49, K133, K48, K143) with our own drawings, colours and lines. There is no gift button (D-F8). The month and the chests only stand in for the hub; the daily part is the app's own plan. It proposes three things the spec leaves open: the preset lines are short Chinese phrases with pinyin and meaning, an unanswered offer can be withdrawn, and a full goal with an idle partner says that one lesson is enough.

**People and the Panda (owner, 2026-12-22).** Learners will make their own avatar later; the maker is separate work. Friends screens show people, not the Panda. The Panda stays only where it is the partner itself: the hub's weekly quest of a learner without a friend quest. The birth year window has it too, because the owner asked for a character there. The new-friend message shows the friend's avatar, and the empty list shows 友, like the invite card. The avatar maker needs to change only this:

- Server: what `course_miniapp_profiles.avatar_key` may hold (today the values in `ANDROID_PROFILE_AVATARS`). Friend cards already carry the field.
- Mini App and PWA: `pwaAvatarArt(key)`, which `avatar(person)` in `course-friends.js` and the opened profile use.
- Android: `InitialsAvatar(name, avatarKey)`, which every friend row, sheet and message uses.
- Stage 3: the silhouettes of the quest picture, and the letters in the reminder and on the start and finish screens.

**The way into Quests (owner, 2026-12-22).** Quests is not a bottom tab, and the Practice tab stays as it is. Quests opens from a tile on the Course map. The tile takes the place of the recap badge (`.rcb-dock` on the web, `RecapBadge` on Android), and the badge moves down below it. That badge is the year in review or the month's recap and shows only in its window, so most days the tile stands alone. This replaces "Quests second, Practice behind it" in the hub plan (`reference/quests-hub/design.md`, section 5). The hub builds the tile. It must also keep the path's own Panda clear of the lower badge.

**One plan for the day (owner, 2026-12-22).** The plan card on the Course map and Quests must never disagree. The card already is a set of daily quests: `DailyPlanService` picks one to four tasks once per local day, `CourseTodayService` freezes them and marks them done from confirmed activity, and the Mini App, the PWA, Android and the study reminder read the same plan. The hub plan does not mention it and would pick a second set (`reference/quests-hub`, design sections 1 and 2, spec `course-daily-quests`). So, for the hub:

- The daily part of Quests is `today` from the course map: the same tasks, order, names, done marks, actions and `done_xp` / `goal_xp`. There is no second picker and no counter of its own, such as "2 lessons" or "30 XP".
- The hub adds only what the plan does not have: a chest for a finished task and the points for the month.
- If new or returning learners need fewer tasks, that becomes a rule in `DailyPlanService`, so the card follows.
- A chest is given once per learner, local day and task type, because the plan is rebuilt when the learner changes level, goal, daily minutes or focus.
- XP from a chest is a decision for the hub: today it would count towards `done_xp`, because the plan adds up all XP of the day.
- The card stays on the map as the short view with its button. The tile shows a number only for what the card cannot show: an invitation to a friend quest or an unopened chest.

**Connected places, read in the code on 2026-12-22.**

| Place | What it reads | What stage 3 or the hub must do |
|---|---|---|
| Plan card on the map, the side column on wide web screens, Android `TodayPlanCard`, Desktop | `today` | Nothing |
| Goal ring, XP page, "goal reached" moment | The same XP sum and the same goal | Nothing |
| Hint after a lesson, Android assistant context | `today` | Nothing |
| Android widget and on-phone reminder, Smart reminder | `today` or the stored plan | Nothing now. The hub's planned "quests left" must be the unfinished tasks of the plan |
| Links to Practice from reminders, push and the practice pages | `tab=mashq` | Nothing, because the Practice tab stays |
| Task that is locked or needs an ad | `available`, `access` | Show the same state as the card. A locked task must not make the day's reward impossible |
| No plan: Starter 0 comes first, or the plan failed to load | The card is hidden or offers a retry | The daily part does the same |
| Place of the tile | `--rcb-top` is measured only when the recap badge exists | Measure it for the tile too, on the web and on Android, and check wide screens |
| Weekly XP of a friend in Friends and Rating | All XP of the calendar week | A quest share counts study XP since the start, so the numbers can differ. Settle in 3.1 how the screen says so |
| Friend's reminder or invitation that opens Quests | `PUSH_TARGETS` in `iphone-pwa-sw.js` knows notices and Practice; Android opens the course, Practice, the subscription or the profile | A new target on the PWA, Android and Telegram |
| Invitation in the notices and on the tile | Friend notices exist | One answer clears both |

## Stage 3 as built (2026-12-23)

`CourseQuestsService` calls `FriendQuests` (`app/services/course_friend_quest_service.py`) in-process and never reads its table. Friends own pairing, goal, shared progress and the reminder; the hub owns the card, its place, the chest and its once-only key. "No friend quest" always means the learner's own week with the Panda.

**One table, `course_friend_quests` (migration `0181`).** One row per pair and week, lower id first: the question, the "no", the running week and its end are states of that row. It holds the goal, the two moments (`accepted_at`, `ends_at`) and the day each was last reminded. It holds no XP: both shares are a sum over study rows of `course_xp_events` between the two moments, so nothing is counted twice and a failed write cannot make the shares differ. Two profile columns are the switches.

**Settled against the hub's code (3.1):**

| Topic | Decision |
|---|---|
| The week | From the acceptance to the earlier end of the two learners' own weeks: one moment for both. Nobody is asked with less than a day left |
| Who can be asked | Both studied this week, neither shares a week or has filled or opened this week's own goal, both have Friends, Quests and the switch on. Others are only not in the list |
| Goal | `clamp(round10(1.1 × (wA + wB) × time left / week), 150, 800)`; `w` is the average study XP of the last four weeks with study, or 100. Set at the acceptance; the question already shows the goal it would have |
| An idle partner | The chest needs both to have studied. While only that is missing, the page says who, and the reminder is there. If the week ends so, the learner's own week with the Panda has been counting all along, and a full one waits for the same weekly chest like any finished week. So nobody loses the weekly reward because of a partner |
| Chest | The hub's weekly chest, 20 XP, once per learner and week whichever way it was earned |
| A "no" | The row keeps it; the sender still sees "waiting for an answer" until they take the question back or the week ends, and cannot ask that friend for 7 days |
| Ending early | Removing, blocking, switching off or deleting ends the row for both; the page shows the Panda again |
| Both ask each other | The second question is the acceptance |
| Weekly XP in Friends and Rating | Stays all XP of the calendar week. The shared card names its own numbers only as shares of the goal, so the two are never side by side |
| Reminder | One of four ready lines (加油, 一起学习吧, 太好了, 我等你) with its meaning, once per the friend's local day, only while they have not studied and can be reached. It names nobody. It always goes to the in-app notices; the phone or Telegram gets it only at once, outside quiet hours (their Smart setting, else 22:00–08:00) and with no study reminder within three hours. Nothing is kept for later |
| The way into Quests | Notices of a friend quest open Quests on all three; the bot's button carries `quests=1`, used once. A phone push opens the app as other notices do |
| Invitation in the notices and on the tile | The tile counts what the server says now, so one answer clears it; the notice stays as history |

**Clients.** One route per surface, `…/quests/friend`, with one action: `partners`, `offer`, `cancel`, `accept`, `decline`, `nudge`. The answer carries the hub's whole state again, so no screen adds anything up. A map older than a minute is asked again when the page opens and friends are part of it.

## Analytics Impact

The Admin Course view, Overall only, has a `friends` block read from the table (`app/admin_api/pwa_analytics_friends.py`): requests by entrance with the accepted share, friendships now, learners with a friend and their share of learners active in 30 days, and pairs where both studied on one day as friends. Requests are read for at most 30 days, because older refused ones are deleted. A pair is counted once and not split by platform. While nobody has used Friends the block says "no data", not zero. Friend numbers are never shown as referral conversion. No learner event was added. The birth year question has no event either: how many ages are known can be read from `users.child_until`. No Admin number reads challenges, so `hidden` ones change none. A friend quest adds no event and no Admin number: its study is counted where it always was, and the chest is the `quest_chest` row of Quests. How many weeks were shared can be read from `course_friend_quests`.

## Monitoring Impact

Feature code `friends`, one `ROUTE_MAP` line per route. Server failures go through `report_server_failure`; the web module and Android report a failed or unreadable answer as `friends` too. Expected answers (limits, not found, off, the age question, 401, 403, offline) are not reported. No report has a code, a reference, a name or a year. A failed birth year is reported as the `friends` action that failed, without the year. Friend quest commands belong to Quests: `learning_rewards` with the action `v3_quests_friend`; a reminder that could not be sent after the answer is `friends`, `friends_nudge`, and names nobody.

## Risks / Trade-offs

- **[Few pairs form]** → The friend list has value alone. If friendships stay near zero four weeks after opening, stop before stage 3 and ask the owner.
- **[Unwanted requests]** → 20 a day per sender, one notice a day, a silent decline that also stops repeats for 14 days, block, and the switch.
- **[An invite link is public]** → It only sends requests.
- **[A friend link creates a referral by mistake]** → A separate payload, new accounts only, and a test with an existing learner who has no inviter.
- **[An idle quest partner]** → The learner's own week keeps counting behind the shared one, so nobody misses the weekly reward because of a partner.
- **[A blocked person still appears in the rating]** → Stated on the screen. They cannot ask or challenge.
- **[A child tells a false year]** → Cannot be noticed. The neutral question gives no hint, the first answer counts, and blocking and the switch remain.
- **[The question stops adults from adding]** → It is asked only at the tap that needs it, takes one turn of a wheel, and the request then goes out by itself. A code never needs it.
- **[Resolving a reference reads all learners in the rating]** → Two integers per learner and one hash. Fine for thousands, and own friends are checked first. To be revisited at tens of thousands.

## Migration Plan

1. Migration `0181_course_friend_quests` (stage 3): one empty table and two profile columns with a constant default. Its downgrade drops only weeks, which end by themselves; friendships stay.
1. Migration `0180_course_friendships`: one empty table, one profile column with a constant default and two empty `users` columns. It takes short locks on `users` and `course_miniapp_profiles` and sets `lock_timeout`, so it fails cleanly instead of waiting.
2. Checked on a scratch PostgreSQL: up, down, up again, existing rows unchanged. `EXPECTED_HEAD` and the table list in `scripts/qa_standalone_bootstrap.py` updated.
3. Test: `COURSE_FRIENDS_ALLOWLIST` with user ids. Open to everyone: `COURSE_FRIENDS_ENABLED=true`, after stage 2 and the Android release. The `/privacy` paragraph then appears by itself; the policy's effective date is set by hand in the same release.

**Rollback.** Settings off: keeps the data. Older code ignores the table and the column, and cascade keeps account deletion correct. `downgrade` refuses while the table has rows or a learner is protected by the age rule, so nobody can delete learners' friendships by accident; emptying it is a separate, deliberate step.

## Open Questions

For the owner. Numbers are kept from the first version. Answered on 2026-12-22: 5 (yes) and 13 (safe by default between strangers, asked once), both above.

| № | Question | My recommendation | Needed |
|---|---|---|---|
| 7 | Play Console: is the "App signing key certificate" SHA-256 the one in `ANDROID_APP_LINK_SHA256`? And the answers about audience and user content | Owner reads both | stage 2 |
| 10 | How many learners can Telegram, PWA push and Android reach? | Owner-run aggregate read | stage 3 |
| 11 | An XP boost for both after a first friendship? | Not in the first release | after four weeks of data |
| 16 | Should any stranger in the rating be blockable, not only friends and people who asked? | Yes, small: the server allows it, only the button is missing | after the first test |
| 14 | Add Google Play's Age Signals to the Play version? Google then shows the learner its own prompt | After opening, if the first numbers show that few ages are known | after opening |
| 15 | Should a friend request also reach the phone (Telegram message, push)? Now it is only a notice and a badge inside the app, so a learner who does not open it never knows | Yes, one a day outside quiet hours, with its own switch as in K144 | after the first test |
| 12 | In the bot an existing learner can become someone's referral (finding 1), while our page says they cannot. Which is right? | Not touched here; decide separately | any time |

**Not verified:** production data after 2026-12-22, push reachability, Play Console content, any device, the live quests hub, and whether the QR opens the app on real phones.
