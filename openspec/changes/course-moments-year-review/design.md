# Design

## Context

The plan (T3, ALR-19) gives the facts, the window, the persona rule, the copy and the analytics events. This document records the choices the plan left open. Each one fits the owner's rules: real numbers only, the same experience on every client, and no production change.

## Decisions

### Server

- **Where it is offered.** The year moment is offered only on the course home (`progress.moment` of the course map, the same field on desktop and Android). It is not offered in the lesson result snapshot, so it never competes with a lesson's streak moment. A pending ignition wins; the year waits for the next home visit.
- **Read-only endpoints.** The three review endpoints compute and return the review. They create no profile and write no `moment_state`. Outside the window they return `review: null`. Only the acknowledgement (`/api/v3/preferences`, the PWA mapping, the Android study call) writes state.
- **What is counted.**
  - Days: distinct `course_xp_events.activity_date` in the calendar year.
  - Lessons: `activity_type = 'lesson'` only.
  - XP: every XP event in the year, the bonus types (`streak_goal`, `reward_chest`) included, because that XP is real. Bonus events do not count as active days and do not count toward the persona.
  - Words: distinct `zh` in `course_word_mastery` created inside the learner's local year, converted to UTC bounds with the learner's time zone.
  - Persona: the largest group among lessons / practice / voice; a tie goes to the earlier group in that order. «Streak keeper» wins when the longest streak in the year is 14 or more.
  - The most active month is returned but not shown, because the plan gives it no copy.
- **Once only.** `shown` stores the key in `moment_state["year"]` and records `moment_shown` with `kind="year"` and `card`. A share is recorded once per card (dedupe `share:<card>`); close and done once together (dedupe `end`). A close or done that arrives without an earlier `shown` also marks the moment handled, so a lost `shown` never replays the story.
- **Monitoring routes.** The Telegram and PWA endpoints map to the `lessons` monitoring feature (server status covered), and `app/api/pwa_auth.py` lists `lessons` among its analytics flows. `learning_rewards` was considered, but its server status is partial, which a new route may not use.

### Web (Telegram Mini App and iPhone PWA)

- **PWA path.** The PWA reaches the review through `PWA_COURSE_POST_PATHS` (`/api/v3/year-review` → `/api/v3/pwa/year-review`). The entry sits on the existing preferences line, so `course-v3.html` keeps its line count and no re-anchoring is needed.
- **Pager.** The plan shows «N / 7»; the pager counts the cards actually shown («N / T»), because zero cards are skipped and a fixed 7 would be wrong.
- **Share tiles.** The four tiles are the first four non-zero facts in card order (days, lessons, XP, words, longest streak).
- **Reveal card.** It has no button: a swipe up or a tap opens the persona. A persona card shows only the persona's name, because the plan gives no other line for it.
- **Strings the plan does not list.** These are needed by the layout:
  - «Davom etish» / «Далее» / «Идома» for the next button, reused from the existing moments copy;
  - «Yopish» / «Закрыть» / «Пӯшидан» for the close button's label;
  - the share-tile labels (day, lesson, XP, word, streak) in each language, with Russian plurals;
  - the share text «Xitoy tili, {year}: {line}» / «Китайский, {year}: {line}» / «Забони чинӣ, {year}: {line}».
- **Colours.** Each card has its own background colour; numbers are gold on the dark cards.

### Android

- **Same decisions.** `YearReviewPlan` makes the same card choices as `yearCards` in the web module. `YearReviewScreen` uses the existing panda poses, `HskPrimaryButton` and the streak moments' share sheet (`shareMoment`, now `internal`).
- **When it shows.** The course home loads the review only when the map offers `year:YYYY` and the home is idle, with the same conditions as the streak moment. It shows only if the loaded key matches.
- **Russian intro.** The Russian intro has no year in its text (as in the plan), so its string has no placeholder.

## Risks

- **Not verified here.** Playwright browsers and the Android SDK cannot be downloaded in the executor's environment. The browser e2e, Gradle builds and screenshots are pending the owner's local run.
