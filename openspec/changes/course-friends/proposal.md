# Proposal

## Why

Learners who study with someone they know tend to come back more often, and HSK AI has no way to connect two learners. The owner decided on 2026-12-22 to build friends (quests-hub decision D3). Production shows the constraint: 191 active learners in 30 days, 51% of them on one day only, and **one** referral pair that studied in the same week. So friendship has to be useful on its own and may never be the only way to a quest.

**Why OpenSpec.** A new table, a new module, a contract for three clients, and a change of the privacy surface.

**Sources** (linked, not copied): [FRIENDS_CONTEXT.md](../../../docs/learning-retention/course-friends/FRIENDS_CONTEXT.md), [EVIDENCE_HSK_AI_CODE.md](../../../docs/learning-retention/course-friends/EVIDENCE_HSK_AI_CODE.md), [EVIDENCE_DUOLINGO.md](../../../docs/learning-retention/course-friends/EVIDENCE_DUOLINGO.md) (mechanics and numbers only), and the read-only copy of the owner's [quests hub plan](../../../docs/learning-retention/course-friends/reference/quests-hub/proposal.md).

## What Changes

What the learner gets: they tap someone in the rating, or show the QR from the invite menu they already know. The other person accepts. Both then see each other's name, avatar, weekly XP, streak and whether they studied today.

Three stages. Everything is off for learners until the owner opens it.

| Stage | What | Stages in the handoff pack |
|---|---|---|
| **1. Server** | One table, one service, four commands for the three surfaces. Add, accept, decline, remove, block, the Friends switch, limits, account deletion, monitoring | F1 and the server half of F3 |
| **2. Clients** | "Add friend" in the rating, the Friends screen, the existing invite menu with a QR, block and the switch, on the Mini App, the PWA and Android together, in UZ, RU and TJ. Privacy text and Admin numbers. Then the owner opens it | F2 and the rest of F3 |
| **3. Friend quest** | The shared weekly goal and one reminder a day inside it. Started on 2026-12-23 by the owner, after Quests came to `main` | F4 and F5 |

**Not in scope:** Friend Streak, one-way follow, public profiles, search by name or username, contact sync, chat or free text between learners, gifts, a reward for making friends, a second invite menu or code, a new notification sender or scheduler, any change to how referrals are counted or to challenges, Desktop (frozen), and the owner's quests hub, lesson rhythm, lesson formats, widgets and icons.

## Decisions

On 2026-12-22 the owner reviewed the plan twice and then said to simplify it and start. **Decided** = the owner said it. **Working** = my proposal, approved to build with; the owner can still change it. **Open** = needs the owner before the stage named. Reasons are in [design.md](design.md#decisions).

| № | Answer | Status |
|---|---|---|
| (scope) | Friends are built; Friend Streak is out; Smart stays the only *study* reminder; no gems | **Decided** |
| D-F1 | Mutual friendship, only when the other person agrees | Working |
| D-F2 | Add from the rating. One invite menu, the existing one. Its QR opens the app the person uses, not Telegram | **Decided** |
| D-F3 | The same invite link: a new account is a referral exactly as today, an existing account can only become a friend. No reward for a friendship | Working |
| D-F4 | A friend sees: name, avatar, weekly XP, streak, "studied today" | Working |
| D-F5 | 50 friends, 20 open requests, 20 new requests a day, 14 days, one quest partner | Working |
| D-F6 | Quest goal from both partners' last four weeks, floor 150, cap 800 | Working: built with these numbers, to be checked after the first weeks |
| D-F7 | One preset reminder per partner per day, with its own switch; quiet hours silence the push | Working |
| D-F8 | No gift | Working |
| D-F9 | Existing in-app notices and transports only | Working |
| D-F10 | Remove or block any time, silently. No "leave quest" button | Working |
| D-F11 | Deleting an account deletes its friendships, requests and blocks | Working |
| D-F12 | All plans, no gating | Working |
| D-F13 | One "Friends" switch now, a "friend quests" switch in stage 3. Age rule as the owner wrote it: under 13 or the country's age of digital consent, a learner is reached only by code or link, gets no free text and has a random name in the rating. The app finds the age and the country itself where it can; otherwise the birth year is asked once, only when somebody from the rating is added or has asked. A block also stops challenges | Switch: working. Age rule: **Decided** on 2026-12-22 |

## Capabilities

### New Capabilities

- `course-friendship`: how two learners become friends, what a friend sees, limits, removal, blocking and deletion.
- `course-friend-quest`: the weekly shared goal of two friends, and the reminder inside it.

### Modified Capabilities

None. Referrals, challenges and Smart reminders keep their behavior; the rating, challenges and one reminder show a protected learner under another first name.

## Impact

- **Server:** new `app/services/course_friends_service.py`, `app/api/course_friends.py`, one model, one additive migration (one table, one profile column, two `users` columns); `app/services/learner_age.py`, used by the rating, challenges, the invited list and the "overtaken" reminder; small edits in `user_repo._delete_account`, `config.py`, the hourly cleanup, the monitoring catalog and the coverage registry.
- **Clients, bot and public site:** stage 2 only.
- **Untouched:** `referrals`, `course_challenges`, payments, Pro rights, lesson progress, XP and streak rules.

## Risks

- **Few pairs.** Most learners will have no friend for a while. Success is friendships per active learner and friends who studied on the same day, not quest completions.
- **Requests from strangers.** Anyone in the rating can ask. Agreement stays necessary, and there are limits, a silent decline, a block and an off switch. A child cannot be reached from the rating. While an age is unknown, requests to and from the rating wait for the learner's birth year. A false year cannot be noticed.
- **The QR cannot always finish the job.** On an iPhone with the Home Screen app no link can open it; one more tap or the typed code remains.

## Rollback

Set `COURSE_FRIENDS_ENABLED` to false and empty `COURSE_FRIENDS_ALLOWLIST`: every friend command answers "disabled" and the clients show today's screens. The data stays. The migration's downgrade refuses while friendships exist, so dropping them is a separate, deliberate step.
