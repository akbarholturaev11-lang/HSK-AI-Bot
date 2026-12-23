# Text for the cloud agent

**If the agent has already started** (draft PR 470), do not give it the full task again. Give it this:

```text
The handoff pack on planning/course-friends-handoff-20261222 was corrected and extended. Pull it into your branch (merge, do not force-push). Read FRIENDS_CONTEXT.md §0 first, then §7, then EVIDENCE_DUOLINGO.md §9 and §10. The mistakes you reported are fixed there. Compare the new input for D-F2, D-F3, D-F5, D-F7 and D-F13 with your plan, change only what you agree is better, and write in PR 470 what you kept and why. Remove the differences that no longer exist from design.md, and close open question 9 (the threshold is a known defect outside this work). Still docs only: do not start F1 until the owner approves F0.
```

The full task, for an agent that has not started:

Give the block below to the agent as its task.

```text
You are a Senior Product Engineer on HSK AI (repository akbarholturaev11-lang/HSK-AI-Bot, private). You have no access to the owner's computer, an emulator, Penpot or the production database. Everything you need is on GitHub.

TASK
Build "course friends": a mutual, consent-based friendship between two learners, and on top of it a weekly shared "friend quest". The owner's other workstreams (engagement mechanics, quests hub, lesson formats, widgets, app icons) are NOT yours: do not edit or recreate them.

BRANCH
Stage F0: create your branch from origin/planning/course-friends-handoff-20261222 (it holds the docs folder docs/learning-retention/course-friends/). Later stages: branch from the latest origin/main once the owner has merged the docs, or from your previous stage branch if the owner says so. Never push to main, never merge, never use --admin. Open draft PRs only; push only your own branch, with an explicit refspec.

READ FIRST, in this order
1. docs/learning-retention/course-friends/FRIENDS_CONTEXT.md   (the single context file: scope, stages, decisions, hard rules)
2. docs/learning-retention/course-friends/EVIDENCE_HSK_AI_CODE.md  (what already exists, with paths)
3. docs/learning-retention/course-friends/EVIDENCE_DUOLINGO.md   (how the reference app does it; mechanics only)
4. AGENTS.md, AI_RULES.md, PROJECT_MEMORY.md, .agents/skills/hsk-ai-openspec-planning/SKILL.md, openspec/config.yaml
5. Then the code the evidence names. The evidence was read at main commit 0d083b604: re-check each file before relying on it, and record any difference in the PR.

FIRST DELIVERABLE (stage F0, no owner decision needed)
Create the OpenSpec change openspec/changes/course-friends/ (proposal.md, design.md, specs/<capability>/spec.md, tasks.md). Docs only. It must:
- answer every decision D-F1 … D-F13 in FRIENDS_CONTEXT.md §7, each marked "proposed" or "decided" (only the owner can decide). The working values there already rest on Duolingo evidence (EVIDENCE_DUOLINGO.md §9, §10); keep them unless the code or the owner contradicts them, and say why when you change one;
- state, in design.md, why each new table, service or endpoint is needed and which existing one was considered (reuse the challenge_ref idea, the existing push transports, the deletion pattern in user_repo);
- define the narrow interface to the quests hub (FRIENDS_CONTEXT.md §4);
- state the Analytics Impact and the monitoring coverage;
- include a migration plan with rollback and a feature flag, default off;
- list what you could NOT verify (for example age or guardian data, the Mini App league payload, push reachability) as open questions for the owner;
- have a tasks.md that is the only checklist (no second progress log).
Run openspec validate course-friends. Open ONE draft PR with only these files and stop. Report to the owner what you verified and what you did not, then wait for the owner's review before F1.

HARD RULES (full list in FRIENDS_CONTEXT.md §8)
- Existing system first; no parallel tables, senders or schedulers without a written reason.
- Additive, safe migrations, tested up and down on a scratch PostgreSQL; existing users, referrals, challenges, payments, PRO rights and lesson progress must stay intact. A friend invite never touches the referral counters or rewards.
- Mini App, learner PWA and Android together; UZ, RU, TJ text together and short; generated i18n files are not hand-edited.
- No Telegram id, username, email or payment status of another learner in any friend payload.
- Nothing is called verified on a real device: say "device check is with the owner".
- No Duolingo art, copy, animation, sound or character in the product. Our Panda, our colours, our text.
- Do not guess. If something is unknown, write it down as an open question and ask the owner.
- Talk to the owner in Uzbek (match their script). Code, docs and OpenSpec are English.
```

## For the owner

- The agent cannot read production. Production numbers come from you (`sql/referral-pairs-and-activity.sql`).
- Android release and any real-device check stay with you.
- Each merge is a production deploy: nothing merges without your approval.
