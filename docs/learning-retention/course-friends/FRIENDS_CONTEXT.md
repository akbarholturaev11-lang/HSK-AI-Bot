# Course friends: context for the cloud agent

**The single context file for this work direction.** Checklists live only in the OpenSpec change you will create (`openspec/changes/course-friends/tasks.md`). Do not keep a second progress log.

**Status 2026-12-22.** Owner decision: friends are built, and this work goes to a cloud agent. Everything else stays with the owner's local session and is not yours: `course-engagement-mechanics`, `course-quests-hub` (stages 1–5a and 6), `course-lesson-formats`, widgets and app icons. Do not edit those, and do not create files under their names.

## 0. Update after the first handoff (read this if you have already started)

The F0 plan (draft PR 470) was written against the first version of this pack. That plan found real mistakes here; each was checked in the code and is now corrected. Nothing in your plan has to be thrown away.

**Corrected in this pack**

1. A **Friends screen already exists** on all three clients (`App.openFriends()` in `course-v3.html`, `RatingTab.FRIENDS` on Android). It lists invited people.
2. The Mini App league response does expose other learners' ids, usernames and plan state. Do not reuse that shape. The owner has it as a separate fix.
3. The PWA page calls `/api/v3/pwa/gamification` and `/api/v3/pwa/invite`, not the desktop routes.
4. Referral threshold: «6» was **not** an owner's rule. The constant is 5 (`REFERRAL_TRIAL_REQUIRED_ACTIVE`), and the reward arrives on the 6th activation because the first one falls outside its own counting window. `tests/test_referral_trial_contract.py` pins that behavior. It is a known defect outside this work: leave it alone.
5. `NotificationDeliveryService.reachable()` already answers «can this person be reached» (D-F9).
6. The quests-hub copy allowed invites by username. That was wrong; D-F2 stands.

**New input for §7** (from the reference app's settings screens, `EVIDENCE_DUOLINGO.md` §9). Compare it with your answers and say in the PR what you keep and why:

- D-F7 and D-F13: reminders from friends are their **own notification category** with a separate switch, and the pair quest has its own on/off switch in learning preferences. Your plan adds no notification setting.
- D-F2: a **QR code** of the same invite is a cheap addition to the code and link.
- D-F3: a one-time XP boost for a first friendship is an **option for the owner**, not something to build now.
- D-F5: one friend-quest partner at a time.

Moving deletion and limits to F1, and mute to F5, is a sensible change to §5.

## 1. Goal

Let two learners connect as friends and, on top of that, study toward a shared weekly goal (the "friend quest"). The product reason: a learner who studies together with a real person returns more often and gets bored less. The honest constraint: in production almost nobody has a partner today (see §6), so friendship has to be useful on its own and must never be the only path to a quest.

## 2. What exists today (verified in code, details in `EVIDENCE_HSK_AI_CODE.md`)

- **No friendship model.** `referrals` is an invite relation (who invited whom, reward bookkeeping), not a friendship.
- **A challenge feature** between two learners already exists (`course_challenges`, `CourseChallengeService`), Android names the opponent by an opaque `challenge_ref` resolved against a visible leaderboard or referral row; the Mini App page still sends a Telegram id.
- **A weekly XP source:** `course_xp_events` (`week_start` is the Monday of the learner's local week).
- **A leaderboard** that already shows other learners' name, username and avatar, and a **Friends tab** next to it that lists invited people.
- **Accounts without Telegram exist** (PWA, Google, Apple, Android). `users.telegram_id` is nullable, so a friendship must key on `users.id`.
- **Three client surfaces with separate routers:** Mini App (`/api/miniapp/*`, `/api/v3/profile`), learner PWA (`/api/v3/pwa/*`), Android (`/api/v3/android/*`).
- **Social messages already go outside Smart.** Smart is the only *study* reminder (decision D38); the «you were overtaken» message and challenge invites are not study reminders.

## 3. What Duolingo does (evidence in `EVIDENCE_DUOLINGO.md`, version 6.109.5)

Duolingo has two friend mechanics: the **Friends Quest** (weekly, two people, one shared goal, a shared chest) and the **Friend Streak** (a daily streak two people keep together). Under them sits a follow model (follow, follow back, mutual = friends) with profile privacy, blocking and contact sync. Around the quest: a partner picker, a nudge (a preset line and one of four stickers, with a cooldown counted in hours), and a gift (costs gems, gives the partner an XP boost). **Scope here is the Friends Quest and the friendship under it. Friend Streak is out of scope** (it is a later candidate; do not build it).

## 4. Scope split and the interface to the owner's work

| Yours (the agent) | The owner's local session |
|---|---|
| `course-friends` OpenSpec change | Quests hub stages 1–4: daily and monthly quests, the Quests tab |
| Friendship data model, invites, privacy, block, deletion, limits | Stage 5a: the Panda partner quest (fallback with no human) |
| Friends API on all three surfaces, plus the friend list UI | The container that shows a quest card inside the Quests tab |
| Friend quest pairing and shared weekly progress (stage F4, **blocked**, see below) | Smart reminder lines, widget fields (the widget agent draws widgets) |
| Nudge and gift rules (stage F5) | Reward economy (XP, freeze, tomorrow's reward) |

**Interface.** Keep it narrow and write it down in `design.md`: (a) "are A and B friends", (b) "list a user's friends with minimal fields", (c) a partner reference that the quests hub can store. The quests hub will consume that. If the quests hub stage you need has not reached `main` yet, **stop at F3 and ask the owner**; do not build the quest card yourself.

## 5. Stages (each its own small draft PR from the latest `main`)

| Stage | What | Needs the owner first |
|---|---|---|
| **F0** | **Start here.** Write the OpenSpec change `course-friends` (proposal, design, specs, tasks). Docs only. It must answer every question in §7 and mark each answer *proposed* or *decided*. | Review of the PR |
| F1 | Tables, migration, service, API, tests. Behind a server flag, default off. | F0 approved |
| F2 | Invite and accept flows, friend list, on Mini App, PWA and Android | F1 merged |
| F3 | Privacy, block, mute, leave, account deletion, rate limits, abuse handling | F2 merged |
| F4 | Friend quest: pairing and shared weekly progress, against the quests hub interface | Owner says the quests hub is ready |
| F5 | Nudge, and the gift if the owner wants it | decisions D-F7 and D-F8 |

Rules of motion: one stage per PR, never merge, never push to `main`, every stage names the decisions it used.

## 6. Production reality (read-only aggregates, 2026-12-21/22, 30 days)

- 191 active learners; 51% studied on only one day. Median daily XP about 50 (quartiles 25/50/85).
- `referrals`: 136 pending, 90 active. **Only 1 referral pair studied in the same week.**
- So: a quest that needs two learners active in the same week will rarely start by itself. Success of F1–F3 should be measured by *friendships formed per active learner* and *friends who studied the same day*, not by quest completions. F4 comes after that is visible.
- The SQL that produced these numbers is `sql/referral-pairs-and-activity.sql` (read-only, aggregates). The owner runs production reads; you cannot.

## 7. Decisions the OpenSpec must settle (working values, closed on Duolingo evidence 2026-12-22)

Each value below is a **working value** with its Duolingo basis (`EVIDENCE_DUOLINGO.md`). It is not decided until the owner says so; mark each *proposed* in the OpenSpec. Where the basis says "server-side", the reference app gives no answer and the value is our own choice.

| № | Question | Working value | Basis |
|---|---|---|---|
| D-F1 | Relationship type | Mutual friendship, created only when the other person accepts. No one-way follow, no public profile | The reference app has a follow-back selection screen for friend-streak partners, which suggests shared mechanics need a **mutual** relation (inferred from the screen name). Its open follow model is the privacy cost we skip |
| D-F2 | How people find each other | Invite **link, code and QR**. Suggestions only from the invite graph (who invited whom). No search by name and no contact sync in the first release | The reference app offers name search, a profile link, a profile **QR code**, «people you may know» with a mutual-friend reason, and contact sync. We take the cheap, private ones |
| D-F3 | Relation to referrals | A friend invite is separate from a referral invite and never touches referral counters, rewards or the discount. Accepting a referral invite may *offer* «add as friend». **Option for the owner:** a one-time XP boost for both after the first accepted friendship | The reference app rewards adding friends (`FIRST_FRIEND_XP_BOOST`, an add-a-friend quest worth 1 monthly point) |
| D-F4 | What a friend sees | Display name, avatar, weekly XP, visible streak, «studied today». Never username, Telegram id, payment status or email | The reference app has four visibility levels by relation (`ProfileUserCategory`) |
| D-F5 | Limits | One friend-quest partner at a time. 50 friends, 20 pending invites, an invite expires after 14 days | The reference app shows **5 friend-streak slots**; list limits are server-side, so the 50 / 20 / 14 are our own |
| D-F6 | Quest goal size | Calibrated from both partners' trailing weeks, with a floor and a cap; tiered difficulty. The quest needs at least one lesson this week to start | The reference app computes the goal on the server (`difficultyTiers`, `ThresholdDeterminator`) and gates entry on a lesson this week. Its observed 1550 XP is out of scale for us |
| D-F7 | Nudge | A free preset message per partner per local day, recipient quiet hours, recipient mute. It is a **social message with its own category and switch**, outside Smart | The reference app has a separate notification category «reminders from friends» (friend streaks, pair quest, family), each with its own switch. The cooldown (shown in hours) and its length are server-side |
| D-F8 | Gift | Not in the first release | The reference gift costs 20 gems. A friend can also send a 15-minute XP boost. HSK AI has no gems; a later gift can reuse the shared XP-boost primitive |
| D-F9 | Delivery | An **in-app item always**, push in addition where a transport reaches the partner. If neither can reach the partner, hide the nudge | The reference app delivers both a push and an in-app red dot (`NUDGE_RECEIVE`). The challenge feature today reaches only accounts with a Telegram id |
| D-F10 | Leaving | Remove a friend or block at any time, silently. A friend quest ends at week end without a penalty; there is no «leave quest» button | No leave action was seen on the reference friend quest. Friend streaks have delete and rescind; blocking hides the blocker's profile |
| D-F11 | Account deletion | Delete friendships, invites and quest participation, like referrals and challenges today. Offer data export if the existing flow has it | The reference settings have «export data» and «delete account». Existing pattern in `user_repo` |
| D-F12 | Who gets it | All plans, no gating | The reference friend quest and friend streak are not paid features |
| D-F13 | Age and consent | **Open for the owner:** does HSK AI hold any age or guardian data? One «Friends» switch, plus a switch for the friend quest, both off-able | The reference app keeps separate per-feature switches (`DISABLE_SOCIAL`, `DISABLE_FRIENDS_QUESTS`, `DISABLE_SHARED_STREAK`, `DISABLE_LEADERBOARDS`) and age flags (`AGE_RESTRICTED`, `COPPA_WAIVED`). Our age data is unverified |

**Shared XP-boost primitive.** The owner's local plan introduces one boost `{multiplier, minutes, source, expires_at}` (comeback, tomorrow's reward). A first-friend bonus or a later gift should reuse it, not invent another. You do not build it; consume it if it exists on `main` when you reach that point.

## 8. Hard rules (from `AGENTS.md`, `AI_RULES.md`, `PROJECT_MEMORY.md` and the owner)

Read those three files yourself before any code. The short list:

- **OpenSpec** for this change (database schema, new module, cross-platform). Use `.agents/skills/hsk-ai-openspec-planning/SKILL.md` and `openspec/config.yaml`. Validate with `openspec validate course-friends`.
- **Existing system first.** Before adding a table, service or sender, read the existing one and justify the addition in `design.md`. In particular reuse the challenge opacity pattern and the existing push transports.
- **Database safety.** Additive migration only, tested up and down on a scratch PostgreSQL (the full chain does not build from zero here: use `create_all` + stamp + upgrade/downgrade over TCP). Assert `DATABASE_URL` before running alembic. Nothing about existing users changes. The latest migration on `main` at the time of writing is `0179`; check again.
- **Feature flag, default off,** with a documented rollback.
- **Parity.** Mini App, learner PWA and Android in the same change (analytics, ads, login and Telegram-specific bits may differ). UZ, RU and TJ text together. Text is short.
- **Localization.** Do not hand-edit generated i18n files; follow `AGENTS.md` "Doimiy lokalizatsiya qoidasi" and run `python3 scripts/i18n_build_all_catalogs.py --write` and `--check`.
- **Analytics Impact and monitoring.** Friends is user-observable behavior: state the Analytics Impact (`AGENTS.md` "Permanent analytics integrity"), register new routes in `app/services/monitoring/catalog.py`, and cover failure paths ("Permanent error monitoring coverage").
- **Security and privacy.** No Telegram id, username or email of another learner in any friend payload. Use opaque references. Rate-limit invites and nudges. Never trust a client-sent user id.
- **UI.** Start from `.agents/skills/hsk-ai-ui/SKILL.md`. You have no Penpot: put a self-contained HTML prototype in the PR (the style reference is the real Panda and the tokens in `app/static/course_v3_data/design-tokens.css`) and wait for the owner to approve it. Telegram Mini App shows only the Telegram BackButton (our own arrows are hidden with `hsk-native-back-duplicate`).
- **Tests.** Async tests use `unittest.IsolatedAsyncioTestCase` (there is no pytest-asyncio; `@pytest.mark.asyncio` fails silently). Real-PostgreSQL test modules each get a fresh database. Run the full suite locally: "CI is green" does not mean every test ran. A change to a shared learner JS/page token needs the four guards (asset test, i18n baseline, monitoring, analytics exemption); an `iphone-pwa-*` change needs a new service-worker token.
- **Never** publish a result as verified on a real device: you have none. Say "device check is with the owner".
- **Never** use the Duolingo material in the product: no art, copy, animation, sound or character. Only mechanics and numbers. Our Panda, our colours, our text.
- **Never** push to `main`, merge, or use `--admin`. Draft PRs only. No `graphify-out/` in commits.
- `graphify-out/` shows as modified in git status; it is tracked noise, leave it.

## 9. Where things are in this folder

| Path | What |
|---|---|
| `EVIDENCE_HSK_AI_CODE.md` | existing code, read at commit `0d083b604`, with paths and what each means for friends |
| `EVIDENCE_DUOLINGO.md` | how the Duolingo friend mechanics work, tagged by evidence strength |
| `reference/QUESTS_RESEARCH.md` | the quests research (sections 4 and 8.4 are the friend parts) |
| `reference/quests-hub/` | read-only copy of the owner's quests-hub plan (it lives on another branch; do not turn it into a change here). Paths inside the copies point at files that exist only on the owner's branch: ignore them |
| `evidence/screenshots/` | twelve reference frames: the quest card, the nudge and gift sheets, and the learning-preference, notification and friend-reminder settings (K143–K145) |
| `evidence/catalogs/` | the 195 social analytics event names and 368 social enum rows from Duolingo |
| `sql/` | read-only aggregate SQL for the production numbers |
| `HANDOFF_PROMPT.md` | the text the owner gives you |

The owner talks Uzbek (either script; match theirs). Code, documents and OpenSpec are English.
