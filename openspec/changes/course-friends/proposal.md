# Proposal

## Why

Learners who study with someone they know tend to come back more often, and HSK AI has no way to connect two learners. The owner decided on 2026-12-22 to build friends (quests-hub decision D3). Production shows the constraint: 191 active learners in 30 days, 51% of them on one day only, and **one** referral pair that studied in the same week. So friendship has to be useful on its own and may never be the only way to a quest.

**Why OpenSpec.** This adds tables, a new module and a contract for three clients, and it changes the privacy surface. The handoff pack describes scope and defaults, but not the contract.

**Authoritative sources** (linked, not copied):

- scope, stages, defaults D-F1…D-F13: [FRIENDS_CONTEXT.md](../../../docs/learning-retention/course-friends/FRIENDS_CONTEXT.md);
- code and reference-app evidence: [EVIDENCE_HSK_AI_CODE.md](../../../docs/learning-retention/course-friends/EVIDENCE_HSK_AI_CODE.md), [EVIDENCE_DUOLINGO.md](../../../docs/learning-retention/course-friends/EVIDENCE_DUOLINGO.md) (mechanics and numbers only);
- the owner's quests plan: read-only copy in [reference/quests-hub](../../../docs/learning-retention/course-friends/reference/quests-hub/proposal.md).

The evidence was re-checked at `origin/main` `0d083b604`. The pack was corrected the same day; what it still does not cover is in [design.md](design.md#not-in-the-corrected-pack).

## What Changes

Each stage is its own draft PR. Everything sits behind `COURSE_FRIENDS_ENABLED`, default **off**, then a test allowlist.

- **F1, server.** Friendships, requests and blocks (three new tables), one service, one API for the three surfaces, limits, account deletion, analytics and monitoring.
- **F2, clients.** "Add friend" on a person in the rating, the existing invite menu with a QR, requests, and a friend list, on the Telegram Mini App, the learner PWA and Android together. UZ, RU and TJ.
- **F3, safety.** Block and unblock, the Friends switch, abuse handling, the privacy text. The flag opens beyond the test allowlist only after F3.
- **F4, friend quest.** Pairing and shared weekly progress for two friends, and its on/off switch. **Blocked** until the owner says the quests hub is on `main`.
- **F5, nudge.** One preset line to the quest partner, a separate "reminders from friends" switch, and mute. No gift.

What the learner gets: they tap someone in the rating, or show the QR from the invite menu they already know. The other person accepts. Both then see each other's name, avatar, weekly XP, streak and whether they studied today.

**Not in scope:** Friend Streak, one-way follow, public profiles, search by name or username, contact sync, chat or any free text between learners, gifts, a reward for making friends, a new notification sender or scheduler, any change to how referrals are counted or to challenges, a second invite menu or code, Desktop (frozen), and the owner's quests hub, lesson rhythm, lesson formats, widgets and icons.

## Decisions

Only the owner decides. **Decided** = the owner has said it. **Proposed** = my recommendation, open until the owner confirms. Reasons and alternatives are in [design.md](design.md#decisions-d-f1--d-f13).

| № | Answer | Status |
|---|---|---|
| (scope) | Friends are built; Friend Streak is out; Smart stays the only *study* reminder; no gems | **Decided** |
| D-F1 | Mutual friendship, created only when the other person confirms. No follow, no public profile | Proposed |
| D-F2 | Add from the rating. One invite menu: the existing one, no duplicate. Its QR opens the app the person uses, not Telegram | **Decided** (2026-12-22); the details are proposed |
| D-F2 | No name or username search, no contact sync | Proposed |
| D-F3 | The same invite link: a new account is a referral exactly as today, an existing account can only become a friend. No counter changes. No reward; an XP boost for a first friendship stays the owner's option | Proposed |
| D-F4 | A friend sees: display name, avatar, weekly XP, streak, "studied today". Nothing else | Proposed |
| D-F5 | One quest partner at a time, 50 friends, 20 open requests, 14 days, and 20 new requests per 24 hours | Proposed |
| D-F6 | Goal from both partners' last four weeks of study XP, floor 150, cap 800 | Proposed; numbers need an owner-run read |
| D-F7 | One preset nudge per partner per local day; its own on/off switch, apart from study reminders; quiet hours silence the push; mute | Proposed |
| D-F8 | No gift in the first release | Proposed |
| D-F9 | An in-app item always, plus the existing transports; the nudge button is absent when none of them can reach the partner | Proposed |
| D-F10 | Remove or block a friend any time, silently. No "leave quest" button: a quest ends with the week, without a penalty | Proposed |
| D-F11 | Deleting an account deletes friendships, requests, blocks and quest participation; the partner loses nothing | Proposed |
| D-F12 | All plans, no gating | Proposed; the owner confirms |
| D-F13 | Checked: HSK AI stores **no** age, birth date or guardian data. A "Friends" switch and a "friend quests" switch, both on by default. The flag stays closed to the public until the owner sets an age rule | Proposed; the age rule itself is the owner's |

## Capabilities

### New Capabilities

- `course-friendship`: how two learners become friends, what a friend sees, limits, removal, blocking and deletion.
- `course-friend-quest`: the weekly shared goal of two friends, and the nudge.

### Modified Capabilities

None. `openspec/specs/` holds only four Admin capabilities. Referrals, challenges and Smart reminders keep their behavior.

## Impact

- **Server:** new `app/services/course_friends_service.py`, `app/api/course_friends.py`, three models and one additive migration (three tables and one profile column); small edits in `user_repo._delete_account`, `start.py` (one guarded payload prefix, F2), `config.py`, the monitoring catalog, the event list and the retention loop.
- **Web (Mini App and PWA, one page):** the person sheet in the rating, the existing Friends tab and the invite menu in `course-v3.html`; one reference field on rating and invited rows.
- **Public site:** the short address `/i/<code>`, buttons for people who already have HSK AI on today's `/apps` page, and `/.well-known/assetlinks.json`.
- **Android:** the same three places and an HTTPS app link in the manifest. It reaches learners only with the next app release.
- **New dependency (F2):** one small server-side QR library.
- **Untouched:** `referrals`, `course_challenges`, payments, Pro rights, lesson progress, XP and streak rules.

## Risks

- **Few pairs.** Most learners will have no friend for a while. Success for F1–F3 is friendships per active learner and friends who studied on the same day, not quest completions.
- **Requests from strangers.** Anyone in the rating can now ask. Accepting stays necessary, and there are limits, a silent decline, a block and an off switch.
- **The QR cannot always finish the job.** On an iPhone with the Home Screen app no link can open it; one more tap or the typed code remains.
- **Privacy.** A friend feature shows one learner's activity to another. The payload is narrow and fixed by tests; the age rule (D-F13) is open.

## Rollback

Turn `COURSE_FRIENDS_ENABLED` off: every friend endpoint answers "disabled" and the clients show today's screen and today's invite link. The tables stay, nothing else reads them. Dropping them (migration downgrade) is a separate, later step because it deletes learners' friendships.
