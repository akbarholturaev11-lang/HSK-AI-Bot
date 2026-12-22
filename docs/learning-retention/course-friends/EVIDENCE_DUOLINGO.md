# Evidence: how Duolingo's friend mechanics work (6.109.5, Android)

Method: the APK was decompiled (jadx 1.5.7) and the live app was driven on an emulator. Only **mechanics and numbers** are used here. No code, art, copy or sound goes into HSK AI. The decompiled tree is not in this repository; class and string names are given so they can be found again. Tags: **[KOD]** read in code, **[RES]** read in resources or strings, **[KUZ]** seen in the live app, **[EHT]** inference, **[SERVER?]** decided on the server and not visible in the app.

## 1. The relationship model

| Fact | Evidence |
|---|---|
| Duolingo's base relation is **follow**, not friendship. `FollowerStatus` = `MUTUAL`, `FOLLOWER`, `FOLLOWEE` (+ display states). Mutual follow is what the UI calls friends | [KOD] `com.duolingo.plus.familyplan.FollowerStatus` |
| A third-person profile has categories `FIRST_PERSON`, `THIRD_PERSON_COMPLETE`, `THIRD_PERSON_STREAK_ONLY`, `THIRD_PERSON_FRIEND_STREAK_ONLY`: **what you may see of a person depends on the relation** | [KOD] `ProfileUserCategory` |
| Privacy switch: allow others to find your profile and follow you. **Turning it off also turns leaderboards off.** A private account is not shown to others on leaderboards | [RES] strings `allow_profile_and_follow`, `allow_profile_and_follow_disables_leaderboards`, `compete_with_other_learners_to_keep_your_private_account_saf…` |
| Block: a blocked person cannot follow you or see your profile; there is a confirmation dialog and a "private" variant of the message | [RES] `block_user_title`, `block_user_message`, `block_user_message_private`; events `block_user_dialog_show`, `block_user_dialog_tap`, `block` |
| Finding people: follow suggestions (`FollowSuggestion`), contact sync with a permission primer, share-your-profile link, referral links | [KOD] `com.duolingo.data.followsuggestions.FollowSuggestion`; [RES] `connect_your_contacts_to_find_people_you_know`, `contacts_permission_step_*`; events `contacts_primer_show`, `contacts_permission_requested`, `contact_match_selected`, `follow_suggestions_*` |
| Incentives for adding friends: reward contexts `ADD_A_FRIEND_QUEST`, `FIRST_FRIEND_XP_BOOST`, `CONTACT_SYNC_GEMS` (hearts, immersive Super) | [KOD] `AddFriendsRewardContext` |

**Meaning for HSK AI.** The follow model plus public profiles is the heavy part and the privacy risk. A mutual, consent-based friendship with a minimal friend payload (proposed D-F1, D-F4) gets the benefit without a public profile.

## 2. The Friends Quest (weekly, two people)

| Fact | Evidence |
|---|---|
| Weekly. **3 days left** in the observed card. A new one starts on a schedule; the partner is chosen before it starts («Choose your next partner! Friends Quest starts in …») | [KUZ] K49; [RES] `choose_your_next_partner_friends_quest_starts_in_spantimeunt`, `a_new_friends_quest_started` |
| Quest kinds: shared **XP**, **lessons**, **lessons with ≥90% accuracy**, **perfect lessons** (and the same four for a family quest) | [KOD] `com.duolingo.feature.friendsquest.SocialQuestType` (8 constants) |
| Card: both people's shares are shown separately (observed: "You 101 XP" and the partner 0), one progress bar against the shared goal (observed goal **1550 XP**), a shared chest | [KUZ] K49, K133, K135; [KOD] `FriendsQuestCardView`, `FriendsQuestProgressBarView` |
| **Entry condition:** you must have done a lesson this week to be matched | [RES] `friends_quest_empty_complete_lesson` |
| The partner is picked by the learner or suggested, on a **session-end screen** | [KOD] `FriendsQuestPartnerSelection` (session-end screen); `FriendsQuestPotentialMatch` carries (string, `UserId`, string) |
| No friends yet → the app pushes to add friends (and rewards it: `ADD_A_FRIEND_QUEST`, 1 monthly point) | [RES] `add_friends_to_claim_the_reward`; [KOD] `QuestPoints.ADD_A_FRIEND_QUEST` |
| Progress and reward screens at the end of a lesson: `FriendsQuestProgress`, `FriendsQuestReward` (event name `friendsQuestComplete`); the reward expires (`expirationTimestamp`) | [KOD] `com.duolingo.sessionend.screen.*` |
| **Win streak:** consecutive completed quests are counted (`FriendsQuestWinStreak`, a win-streak card) | [KOD] `FriendsQuestWinStreakCardView` |
| After a quest the app offers to turn the pair into a **Friend Streak** (`FriendsQuestToFriendStreakConversion`, session-end `FriendStreakAfterFriendsQuest`) | [KOD] |
| Weighted in the monthly challenge: `FRIENDS_QUEST` = 5 points, `ADD_A_FRIEND_QUEST` = 1, `SOCIAL_COLLABORATION_EVENT` = 5, weekend variant 3 | [KOD] `QuestPoints` |
| Quest state is server-driven: the client reads a `Quest` object (name, state, goals, partner `UserId`, flags) | [KOD] `com.duolingo.data.goals.models.Quest` |

## 3. Nudge (a reminder to the partner)

| Fact | Evidence |
|---|---|
| The sheet offers a **preset line** and **4 stickers** to pick from; the button is free. Observed line: a short "time to finish" phrase | [KUZ] K133 |
| 12 sticker types in 3 categories: `WELCOME` (4), `NUDGE` (4), `FRIEND_STREAK` (4) | [KOD] `NudgeType`, `NudgeCategory` |
| A **cooldown** exists and is shown to the sender in **hours or minutes** («send another in N hours/minutes»). The real length is **not in the client** | [KOD] `FriendsQuestUiConverter$CoolDownType` (`NUDGE`, `GIFTING`); [RES] plurals `nudge_send_another_in_num_hour`, `…_minute`; [SERVER?] |
| The debug screen says the cooldown can be overridden to **30 seconds**, so the normal value is much larger | [RES] `debug_friends_quest_info` |
| There is a "reset nudged partners" debug action: nudges are remembered **per partner** | [RES] `debug_friends_streak_reset_nudged_partners` |
| The nudge text is built from the quest type ("N XP remaining" etc.) | [KOD] `SocialQuestType` last plural: `nudge_num_xp_remaining`, `nudge_num_lesson_remaining`, … |
| A **settings switch for nudges** exists in notification settings (friend nudges, leaderboard updates, followers) | [KOD] `SettingsNotificationsScreen` (`FRIENDS`, `LEADERBOARDS`, `NUDGES`); [RES] `friend_nudges` |
| Recipient side: a red dot (`NUDGE_RECEIVE`) and a received-nudge event; nudge sources include the leaderboard and friend streak | [KOD] `RedDotChangeReason.NUDGE_RECEIVE`, `NudgeSource`; events `nudge_received`, `nudge_drawer_show`, `nudge_drawer_tap`, `nudge_offer_tap` |

**Observed, not sent.** The nudge and gift sheets were opened and declined (K133, K134, K135). Sending reaches a real person, so it was not done.

## 4. Gift (an XP boost to the partner)

- The sheet offers "send a bonus XP so we finish the pair quest" for **20 gems**, with the sender's gem balance shown (observed 457) [KUZ] K135.
- Cooldown shown in hours or minutes like the nudge [KOD] `CoolDownType.GIFTING`.
- Other gifts exist (streak freeze gift, streak repair gift, a "gifting hub" to send and claim) [KOD] `NudgeSource.STREAK_FREEZE_GIFT_*`, `STREAK_REPAIR_GIFT`; events `gifting_hub_gifts_sent`, `gifting_hub_gifts_claimed`.
- **For HSK AI:** no gems. A gift needs its own economy decision (proposed D-F8: not in the first release).

## 5. Friend Streak (out of scope here)

A separate daily mechanic: two people keep a streak together; invite, accept, decline, rescind, delete; a goal picker; reminders from the partner; repair gifting; a streak-drawer tab. Event names `friend_streak_*` are in `evidence/catalogs/social_events.txt`. **Not part of this work.** It is listed only because the quest hands a pair over to it, and because a later version of HSK AI may want it.

## 6. Social analytics (what Duolingo measures)

195 of 1,276 event names are social. Families: `add_friends_*`, `contacts_*`, `follow_suggestions_*`, `friend_streak_*`, `friends_quest_*`, `kudos_*`, `nudge_*`, `gift*`, `leaderboard*`, `family_*`, `block*`. The list is in `evidence/catalogs/social_events.txt`; the enum rows (368) are in `evidence/catalogs/social_enums.csv`. Use them as a **checklist of the moments worth measuring** (invite shown, sent, accepted, declined; nudge shown, sent, opened, studied after; friendship ended), not as a copy list.

## 6b. Other places friends show up in Duolingo (context only)

Leaderboard session-end screens that name a friend (`leaderboardPassedFriend`, `leaderboardAboveFriend`, `leaderboardBelowFriend`), a kudos feed (offer, receive, nudge offer), a notification opt-in for friend streak, and widget and share cards. **None of these are in scope.**

## 7. Not known

- The nudge and gift cooldown lengths (server).
- How partners are suggested (server).
- The quest goal formula; the observed 1550 XP is one learner's value on one day and is not a rule.
- What a nudge does to the recipient's push settings beyond the notification switch.

## 8. Visual references

`evidence/screenshots/`: K49 (the quest card), K133 (nudge sheet), K134 (after declining), K135 (gift sheet), K105 (session-end streak nudge, a different feature), K48 and K114–K116 (the Quests tab around the card). Names of other people are blurred or absent. These are references for layout and rhythm only: the HSK AI screens use our Panda and our colours.

## 9. Settings, privacy and discovery (observed live 2026-12-22; nothing was changed or sent)

| Fact | Evidence |
|---|---|
| **Learning preferences** have separate switches for **«Pair quests»** and **«Friend streaks»** (next to sound, vibration, animation, motivating tips, listening and post-lesson event screens). All were on | [KUZ] K143 |
| **Notifications** have five categories: reminders (practice and streak), friends (new followers and friends' achievements), rankings (league place), **reminders from friends**, announcements | [KUZ] K144 |
| **Reminders from friends** has **three separate switches** (friend streaks, pair quest, family), each with a per-channel (phone) icon | [KUZ] K145 |
| **Privacy** screen holds only data collection (ad tracking) and speech-sample sharing. The social switches are not there; they are in learning preferences | [KUZ] K142 |
| Server-sent privacy flags on the user: `AGE_RESTRICTED`, `COPPA_WAIVED`, `DISABLE_SOCIAL`, `DISABLE_FRIENDS_QUESTS`, `DISABLE_LEADERBOARDS`, `DISABLE_SHARED_STREAK`, `DISABLE_FEED_CARD_PUBLIC_VISIBILITY`, `DISABLE_EVENTS`, `CHINA_SOCIAL_RESTRICTED` | [KOD] `com.duolingo.data.settings.PrivacySetting` |
| Strings say: «Allows others to find your profile and follow you. Disabling this also disables leaderboards» and «to keep your private account safe, we won't show your profile to others» | [RES] `allow_profile_and_follow_disables_leaderboards`, `compete_with_other_learners_to_keep_your_private_account_saf…` |
| **Friends tab** is a news feed with **five friend-streak slots** (empty «+»), a line about sending and receiving gifts every day through friend streaks, and feed items (avatar updates, likes) | [KUZ] (not stored: other people's names) |
| **Find friends** screen: search by name, a link to your profile, «people you may know» cards with the reason «mutual friend» and a Follow button, dismiss (×) on each | [KUZ] (not stored) |
| **Own profile:** username handle, following and followers counts, an **Add friends** button and a **QR code** button, a friend-streaks section | [KUZ] (not stored) |
| **Account settings:** «Export data» and «Delete account» | [KUZ] (not stored: account data) |
| Quest card after two days: partner shown with their share of XP; the nudge and gift buttons stay on the card | [KUZ] (that later frame is not stored; K49 shows the same card two days earlier) |

## 10. Why this matters for the working values in `FRIENDS_CONTEXT.md` §7

- Friend features are **opt-out per feature**, not one global switch, and the reminders from friends are a separate notification category. That supports D-F7, D-F9, D-F13.
- Discovery in the reference app is wide (name search, suggestions, contacts, QR). Our narrower first release (link, code, QR) is a deliberate privacy choice, not a gap.
- Nothing in the client reveals the nudge or gift cooldown, the quest goal formula or the suggestion ranking. Those are ours to decide and to measure.

