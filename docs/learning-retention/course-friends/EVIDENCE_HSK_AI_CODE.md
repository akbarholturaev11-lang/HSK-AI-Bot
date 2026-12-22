# Evidence: what HSK AI already has that friends will touch

Read at `origin/main` commit `0d083b604` (2026-12-21). Re-check before relying on any line: the code moves. Evidence tags: **[CODE]** read in the file named; **[OWNER]** a decision or rule the owner stated; **[UNVERIFIED]** not checked here.

## 1. Referrals are not friendships [CODE]

- `app/db/models/referral.py`, table `referrals`: `referrer_user_id`, `invited_user_id` (unique), `status` (`pending`/`active`), `bonus_granted`, `counts_for_discount`, `discount_platform`, `discount_qualified_at`, `activated_at`. One row per invited learner, so a person can be invited once.
- It carries reward bookkeeping (discount and trial). The trial threshold is the constant `REFERRAL_TRIAL_REQUIRED_ACTIVE = 5` (`app/services/referral_service.py`), but the reward arrives on the **6th** activation, because the first falls outside its own counting window (`tests/test_referral_trial_contract.py::test_the_first_activation_does_not_count_toward_its_own_window` pins this). A known defect, not an owner's rule, and not part of this work. **A friend invite must not feed this table or these counters** (proposed D-F3).
- `app/repositories/referral_repo.py` still keys several methods on Telegram ids (`referrer_telegram_id`). Native accounts without Telegram are covered through `referrer_user_id`.
- Invite links: Telegram `https://t.me/<bot>?start=<referral_code>` (`app/api/desktop_referral.py:_invite_link`) and a public app URL from `public_apps_url(settings, code, trial=True)`. The code lives in `users.referral_code` (unique).
- Overview endpoints: `GET /api/v3/desktop/referral/overview` (`app/api/desktop_referral.py`) and `GET /api/v3/android/referral/overview` (`app/api/android_features.py:1705`). The public item strips ids and returns `name`, `avatar_key`, `status`, `joined_at`, `activated_at`, `course_level`, `completed_lessons`, `is_paid`.

## 2. Identity [CODE]

- `users.telegram_id` is **nullable**. PWA, Google, Apple and Android accounts can exist without it. `app/services/account_identity.py` (`account_user_id`, `actual_telegram_id`, `owner_clause`) is the shared way to resolve an actor. **A friendship must reference `users.id`.**
- `app/db/models/user_identity.py`: Google or Apple login is never a separate account; it is an identity row on the same `users.id`. **Rule in that file: never resolve or merge accounts by email.** A friend feature must not match people by email either.
- `users` display fields: `full_name`, `username`; the course profile has `display_name` and `avatar_key` (`CourseMiniAppProfile`). The leaderboard shows `display_name or full_name or "HSK Student"`, cut to 40 characters.

## 3. Weekly XP and the week boundary [CODE]

- `app/db/models/course_xp_event.py`, table `course_xp_events`: `user_id`, `activity_type`, `activity_ref` (unique per user), `xp`, `activity_date`, `week_start`, `created_at`. Weekly XP is `SUM(xp) WHERE week_start = ...`.
- `app/services/course_gamification_service.py`: `_week_start(day)` is `day - weekday` (the **Monday** of the learner's local week); `_local_day(offset_minutes)` clamps the offset to −720…+840 minutes; `_weekly_reset(...)` gives the reset moment. **Each learner has their own local week.** Two partners in different time zones do not share a week boundary: the design must pick a rule (for example, the quest week is anchored to one zone).
- `leaderboard(...)`, `rank_window(...)`, `_league_query(...)`, `_leaderboard_row(...)` build the league. `visible_streak(...)` and `visible_streaks_for_users(...)` give the streak that is safe to show.
- `app/services/learning_signals.py:40` documents that `reward_chest`, `challenge_win` and `challenge_tie` XP rows are gamification records, not study, and are excluded from learning evidence. **A friend-quest reward event must not count as study either**: check the allow-list before adding an `activity_type`.

## 4. What the leaderboard already exposes about other learners [CODE]

- League rows (`_leaderboard_row`) carry `user_id`, `telegram_id`, `username`, `name`, `avatar_key`, weekly and total XP, `course_level`, `completed_lessons`, `is_paid`. The **desktop public entry strips `user_id` and `telegram_id`** and keeps `username` and `is_paid` (`app/api/desktop_rating.py:_public_entry`). The Android referral item adds `username`, XP and a `challenge_ref` on top of the referral row (`app/api/android_features.py:_public_android_referral_item`, line 593).
- **[CODE, verified 2026-12-22]** the Mini App league endpoint `GET /api/miniapp/gamification` (`app/main.py:6269`) returns the **whole league** in the raw `_leaderboard_row` shape, including `telegram_id`, `user_id`, `username` and `is_paid` of every learner. The league is every learner with a profile (`_league_query`). The learner PWA route (`app/api/pwa_auth.py:2844`) removes `telegram_id` and `username` but keeps `user_id` and `is_paid`. **Never reuse this row shape for friends**; a friend payload is much narrower (D-F4). This is a pre-existing finding, reported to the owner as a separate fix; it is not part of this work.
- `challenge_ref(telegram_id, secret, user_id=...)` (`app/api/desktop_rating.py:65`) is an HMAC over the id with the server secret: it names a row without revealing who is behind it, and is only resolved against a row the caller can already see. **Reuse this idea for friend references** instead of inventing another one. Note it falls back to `user:<id>` for accounts with no Telegram id.

## 5. The challenge feature: the closest existing social flow [CODE]

- Table `course_challenges` (`app/db/models/course_challenge.py`): `challenger_user_id`, `opponent_user_id`, `winner_user_id` (SET NULL), `status`, `level`, `lang`, `mode`, `question_payload`, per-side score/total/percent/duration/completed_at, `created_at`, `accepted_at`, `updated_at`.
- Service `app/services/course_challenge_service.py`: `create` (with a per-challenger **cooldown**, `_challenge_cooldown_remaining`), `respond` (accept or reject), `start`, `submit`, `list_for_user` (last 20), `_award_final_rewards`.
- Routes: Mini App `/api/miniapp/challenges*` (`app/main.py:6328–6405`); Android `/api/v3/android/challenges*` (`app/api/android_features.py:1876–2002`). The Mini App page posts `opponent_telegram_id` (`app/static/course-v3.html:8441`). The Android route takes an opaque `opponent_ref` and resolves it **only against the caller's own visible leaderboard rows or invited-referral list** (the code comment says it must not be able to challenge an arbitrary user). So today **any learner in your league can be challenged without consent beyond accept or reject**: friends are a different, narrower relation and do not replace this.
- **Notification path today:** `notify_invite` / `notify_response` / `notify_submit` call `bot.send_message(chat_id=telegram_id)` and return silently when `actual_telegram_id(opponent)` is `None`. **So a challenge invite never reaches an account that has no Telegram id.** A nudge must not repeat that gap (proposed D-F9).
- Account deletion deletes the learner's challenges both ways and sets `winner_user_id` to NULL elsewhere (`app/repositories/user_repo.py`, around line 817). Referral rows are deleted on both sides too (same function). **Friendships, invites and quest participation follow the same pattern** (proposed D-F11).

## 6. Notifications and the Smart boundary [CODE]

- `openspec/changes/smart-reminder-sole-sender/proposal.md`: Smart is the only **study** reminder. The «you were overtaken» message, the weekly report and transactional messages stay outside Smart. **A friend nudge is a social message and stays outside Smart, but it must not collide with Smart's reminder for the same learner** (same day, same hour). The collision rule is yours to design.
- Existing transports: `app/services/learner_pwa_push.py` and `learner_pwa_push_copy.py` (PWA web push), `app/services/android_push_service.py` and `android_realtime_push_service.py` (Android), Telegram via the bot. `app/services/notification_delivery_service.py` already routes a notice across them and has `reachable(user)`. Reuse it; do not add a sender. Android's `AccountNoticePolicy.kt` does not know a friend notice today: Play hides it and Direct opens the subscription screen, so app versions must be checked before one is sent. Admin-editable notice templates live in `app/services/notification_template_service.py`.

## 7. Client surfaces that exist [CODE]

| Surface | Profile | Rating | Referral | Challenge |
|---|---|---|---|---|
| Mini App | `/api/miniapp/profile`, `/api/v3/profile` | in the course page | in the bot and page | `/api/miniapp/challenges*` |
| Learner PWA | `/api/v3/pwa/profile` | `/api/v3/pwa/gamification` | `/api/v3/pwa/invite` | via the shared page |
| Android | `/api/v3/android/profile` | `/api/v3/android/rating/leaderboard` | `/api/v3/android/referral/overview` | `/api/v3/android/challenges*` |

Android screens: `android/app/src/main/java/com/pomp/hskai/feature/rating/` (`RatingScreen.kt`, `RatingViewModel.kt`); main tabs are `COURSE, PRACTICE, VOICE, RATING, PROFILE`. The learner web page is `app/static/course-v3.html` (88 mentions of referral or challenge). Every new route must be added to `app/services/monitoring/catalog.py`.

## 7b. Where friends would show up [PROPOSED, not decided]

A **Friends** view already exists and lists *invited people* with referral progress: `App.openFriends()` opens the Rating tab `friends` in `course-v3.html`, and Android has `RatingTab.FRIENDS`. A real friends list extends that view. A quest card belongs in the owner's Quests tab. Do not decide the layout in F0; propose it in a prototype.

## 8. Production numbers [OWNER-RUN READS]

Aggregates only, 2026-12-21/22, in `sql/referral-pairs-and-activity.sql`: 191 active learners in 30 days; 136 pending and 90 active referrals; one referral pair studied in the same week. Daily XP quartiles 25/50/85. No row-level data left the database.

## 9. Not verified in this pack

- Age and guardian data on `users` (D-F13).
- How many accounts are reachable by each push transport (this decides how often a nudge can be delivered).
- Whether a Telegram Mini App user can receive a web push at all. The course page registers its service worker under `/iphone-pwa/`; nothing shows push working inside Telegram. Assume **no** and deliver to Telegram-only accounts through the bot, as challenges do.
