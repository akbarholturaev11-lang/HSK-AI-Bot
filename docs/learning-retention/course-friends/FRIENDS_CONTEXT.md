# Course friends: context for the cloud agent

**The single context file for this work direction.** Checklists live only in the OpenSpec change you will create (`openspec/changes/course-friends/tasks.md`). Do not keep a second progress log.

**Status 2026-12-22.** Owner decision: friends are built, and this work goes to a cloud agent. Everything else stays with the owner's local session and is not yours: `course-engagement-mechanics`, `course-quests-hub` (stages 1–5a and 6), `course-lesson-formats`, widgets and app icons. Do not edit those, and do not create files under their names.

## 1. Goal

Let two learners connect as friends and, on top of that, study toward a shared weekly goal (the "friend quest"). The product reason: a learner who studies together with a real person returns more often and gets bored less. The honest constraint: in production almost nobody has a partner today (see §6), so friendship has to be useful on its own and must never be the only path to a quest.

## 2. What exists today (verified in code, details in `EVIDENCE_HSK_AI_CODE.md`)

- **No friendship model.** `referrals` is an invite relation (who invited whom, reward bookkeeping), not a friendship.
- **A challenge feature** between two learners already exists (`course_challenges`, `CourseChallengeService`), with an opaque `challenge_ref` so the opponent is chosen from a visible leaderboard or referral row and no Telegram id is exposed.
- **A weekly XP source:** `course_xp_events` (`week_start` is the Monday of the learner's local week).
- **A leaderboard** that already shows other learners' name, username and avatar.
- **Accounts without Telegram exist** (PWA, Google, Apple, Android). `users.telegram_id` is nullable, so a friendship must key on `users.id`.
- **Three client surfaces with separate routers:** Mini App (`/api/miniapp/*`, `/api/v3/profile`), learner PWA (`/api/v3/pwa/*`, `/api/v3/desktop/*`), Android (`/api/v3/android/*`).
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

## 7. Decisions the OpenSpec must settle (proposed defaults; the owner confirms)

| № | Question | Proposed default | Why |
|---|---|---|---|
| D-F1 | Relationship type | Mutual friendship, created only when the other person accepts. No one-way follow, no public profile | Privacy; simple; matches a shared quest |
| D-F2 | How people find each other | Invite link or code only. No search by name, no contact sync | Contact sync needs a permission flow and a privacy review |
| D-F3 | Relation to referrals | A friend invite is separate from a referral invite. Accepting a referral invite can *offer* "add as friend" but never creates one by itself. Friend invites give no referral reward and never count toward the discount | Avoids fake-friend reward abuse; `referrals` semantics (including the 6-activation rule) stay untouched |
| D-F4 | What a friend sees | Display name, avatar, weekly XP, visible streak, "studied today". Never username, Telegram id, payment status or email | The leaderboard row today carries more than a friend should see |
| D-F5 | Limits | 50 friends, 20 pending invites, an invite expires after 14 days | Abuse and clutter |
| D-F6 | Quest goal size | Calibrated from our own data (trailing weeks of both partners), with a floor and a cap. Duolingo's 1550 XP is out of scale for us | Median learner earns about 50 XP a day |
| D-F7 | Nudge | One preset message per partner per local day, recipient quiet hours, recipient can mute a partner | Duolingo shows the cooldown in hours; its length is server-side and unknown |
| D-F8 | Gift | Not in the first release | Duolingo's gift costs gems; HSK AI has no gems (owner: real XP instead). An XP gift needs an economy decision |
| D-F9 | Delivery channels | Reuse the existing per-account transports (Telegram, PWA web push, Android push). If none can reach the partner, hide the nudge | No new sender |
| D-F10 | Leaving | Either side can remove a friend or leave a quest at any time, without a reason shown to the other. Blocking is silent | Safety |
| D-F11 | Account deletion | Delete friendships, invites and quest participation, like referrals and challenges are deleted today. The partner's quest ends without penalty | Existing deletion pattern in `user_repo` |
| D-F12 | Who gets it | All plans (free, trial, Pro). No gating | Social features should not sit behind a paywall; confirm with the owner |
| D-F13 | Age and consent | **Unverified in this pack.** Check whether any age or guardian data exists before F1 | A friends feature changes the privacy surface |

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
| `evidence/screenshots/` | nine reference frames (the quest card, the nudge sheet, the gift sheet) |
| `evidence/catalogs/` | the 195 social analytics event names and 368 social enum rows from Duolingo |
| `sql/` | read-only aggregate SQL for the production numbers |
| `HANDOFF_PROMPT.md` | the text the owner gives you |

The owner talks Uzbek (either script; match theirs). Code, documents and OpenSpec are English.
