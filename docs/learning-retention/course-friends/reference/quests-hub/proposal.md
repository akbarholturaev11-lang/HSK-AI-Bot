# Proposal

## Why

Owner brief 2026-12-22: model the Quests section on the reference app in full, including quests done with a friend, even where it affects everything else, and study the places it connects to (widget, messages, icon) so they follow. It is a separate workstream so the lesson-rhythm plan keeps its focus ([course-engagement-mechanics](../course-engagement-mechanics/proposal.md)).

**Evidence.** Duolingo Android 6.109.5: decompiled code, enums and strings, plus the live app on the emulator. It is kept in the private repository: `docs/learning-retention/duolingo-research/QUESTS_RESEARCH.md`, screenshots K48–K49 and K114–K116, and the code catalogs. No Duolingo code, art, sound or text enters HSK AI. Mechanics, numbers and rhythm are adapted. The copy, Panda art and sounds are new, in UZ / RU / TJ.

**What the reference does** (short):

- A tab of three horizons: the month, the week with a partner, and today.
- Today has 1 to 3 quests depending on the learner (1 for a new learner and for a returning one, 2 on day two, 3 for a regular one). Quests are drawn by weight from three slots, and quests that overlap never meet.
- Each quest has its own progress bar and chest. The set resets at local midnight.
- Completed quests add points to a monthly challenge that ends in a badge.
- The lesson-end screen shows quests on the day's first lesson and when one completes.

**What HSK AI data says** (read-only production, 30 days, 191 active learners):

- 51 % of active learners studied on only one day, so the first quest set must be small and easy.
- 61 % of active learner-days had two or more lessons, so «1 lesson» and «2 lessons» quests are realistic.
- AI Voice, mistakes and tests are used by 42, 12 and 16 learners. Dictionary, ready phrases and recognition write no XP and their use is unmeasured.
- Only one referral pair studied in the same week, so a friend quest has no partners at this size.

**Why the existing plans are not enough.** The Learning Loop OpenSpec has missions and a collection but no daily quests, no monthly challenge and no home for them in navigation. The lesson-rhythm plan only touches the lesson itself.

## What Changes

**Stage 1 — measure first.** Add a screen-open event for every Practice section, including the ones that write no XP, and read it for 14 days before moving anything.

**Stage 2 — daily quests.**

- The server assigns 1 to 3 quests per local day from the learner's type, and keeps them stable for the day.
- Quests come only from what HSK AI really has: lessons, XP, accuracy, a lesson with no mistakes, a correct-answer run, AI Voice, mistake review, listening and pronunciation.
- Overlapping quests are never assigned together.
- Each quest has progress and a reward chest.
- Rewards are real: XP, a streak freeze, or tomorrow's reward (ALR-39). There are no gems.

**Stage 3 — monthly challenge.**

- Each completed quest adds one point to the month.
- At the monthly threshold the learner gets a month badge.
- There is an intro on the first day of the month, two midway beats and a share card.

**Stage 4 — the Quests tab and navigation.**

- Quests becomes the second bottom tab.
- The current Practice tab becomes a second-level «Amaliyot» page that holds AI Voice, mistakes, tests, dictionary, phrases, recognition and pronunciation.
- Quests links to it, so nothing is removed.
- Which section sits first is decided from the Stage 1 data.

**Stage 5 — partner quests.**

- 5a: a weekly quest with the Panda as partner and a community weekly goal. No friend is needed.
- 5b: a real friend quest. **Owner decision 2026-12-22: friends are built, not deferred.** It needs a friendship model (two-sided confirmation, privacy, blocking, account deletion) and its own OpenSpec change `course-friends` written first.
- Nudge and gift belong to 5b, each with a cool-down. They are social messages, like the existing «you were overtaken» message: Smart does not send them (D38 covers study reminders only), but they must not collide with Smart's own reminder. The exact delivery rule is decided in the `course-friends` change.
- 5a ships first because today only one referral pair studied in the same week; 5b then adds real partners without waiting for 5a to prove itself.

**Stage 6 — connections.** The server fields the widget and the app icon read (`quests_left`, `month_badge_progress`), one extra line in Smart's streak reminder, and the lesson-end line inside the existing daily streak moment. The widget and icon rendering stay with the widget workstream.

## Capabilities

### New Capabilities

- `course-daily-quests`: assignment, progress, rewards and reset of daily quests.
- `course-monthly-challenge`: quest points, month badge and its moments.
- `course-quests-hub`: the Quests tab, the Practice page behind it and the partner quest.

### Modified Capabilities

None under `openspec/specs/`.

## Impact

- **Server:**
  - a new `course_quests` service and routes;
  - the award adds a quest event hook;
  - the course progress returns `quests`.
- **Database:**
  - Stages 2–4 can keep quest state in the profile JSON, with no migration, because the set is per learner per day.
  - Stage 5b needs new tables (friendship and partner quest) and its own migration plan, written in the `course-friends` change.
  - The decision is recorded in `design.md`.
- **Web (Telegram Mini App and iPhone PWA together):** `course-v3.html` navigation and a new quests module.
- **Android Direct and Play:** `MainTab`, a new quests feature, the Practice page.
- **Future iPhone app:** the whole state is in the server response.
- **Analytics:** a section-open event, plus `quest_assigned`, `quest_completed`, `monthly_challenge_*`.
- **Smart reminders:** one added line, in the existing sole sender.
- **Excluded:** gems and shop, leagues, widget and icon rendering, a new currency.
- **Risk:** navigation affects every learner. It ships behind a server flag, with Practice reachable from the old place for two weeks.
- **Rollback:** a flag returns the old tab order, and quest state is ignored by older clients.
