# Proposal

## Why

Owner task 2026-12-23. A learner who runs out of free lessons sees only prices. A free Trial exists, but the limit window does not mention it, and it does not say when the free lessons come back. The server already sends that time and the web ignores it.

Each screen also decides on its own when to sell, so every new Pro feature brings its own rule. The owner wants one place on the server that decides, and clients that only draw the answer.

**Why a new plan.** ALR-26 (`docs/learning-retention/ADAPTIVE_LEARNING_RETENTION_CONTEXT.md`) covers only the quiet Trial offer after a good result. This change contains it as stage 5 and adds the limit window, the last Trial days and the shared rule. ALR-26 stays the authority for that screen's words and caps. Its line that the limit window still offers the Trial is out of date: the offer was removed on 2026-10-13.

**Sources.** Current code at `047317e9`, `AGENTS.md`, the ALR-26 section, `docs/iphone-pwa/PWA_INLINE_PRO_CONTEXT.md`. Finished neighbours: `value-first-learning-pro` (its benefit line in the Pro window stays) and `learner-lifecycle-states` (read-only admin view). No conflict with either.

## What Changes

- **One offer centre on the server.** One file with a list of doors and one function. A feature adds one record and never its own selling rule.
- **1. Limit window.** An unused Trial gives «Bepul olish». Otherwise prices, as today. Both get «Ertaga bepul davom etaman».
- **2. Last Trial days.** The two existing notices and the existing expiry sheet speak about the learner's own result.
- **3. The plans screen** in the sample's layout, with the country choice above the button.
- **4. Shared caps and pauses** for offers nobody asked for. The old limit places move to the centre one by one.
- **5. Quiet Trial offer after a good result** (ALR-26), as a ready door.
- **6. Pro ending notice** with the learner's own result, 3 days and 1 day before.
- **7. Gift days.** Only if the owner agrees. The discount part of the task moved to item 1: 20% appears only at a limit.

The layout of every screen follows the owner's samples; Panda, colours and words are ours (`design.md`). No text names a length that the owner can change in the admin PWA, and no window waits for the server to open.

Every item is its own draft PR with its own switch, off by default.

## Capabilities

### New Capabilities

- `pro-offer-center`: who sees which Pro offer, when, and what stays free. Items 1, 4, 5 and 7.
- `pro-plans-screen`: the plans, the country and one button. Item 3.
- `pro-ending-messages`: the learner's result when Trial or Pro ends. Items 2 and 6.

### Modified Capabilities

None under `openspec/specs/`.

## Impact

| Client | Change |
| --- | --- |
| Telegram Mini App, iPhone PWA | All items, one shared window, same release |
| Android Direct | All items, after a new release |
| Android Play | Today's screen, no price and no payment form. In Tajikistan, Uzbekistan, Russia and China its button opens the subscription window in the browser |
| Desktop | Nothing. The answer has no client-specific shape, so it can be connected later |

- **Data:** no migration, no new table, no new route.
- **Not touched:** prices, discount size, Trial length, providers, plans, onboarding, lesson rules, energy or gems.
- **Risks:** free Pro may replace some first payments; more offers may tire learners. Both are measured per door before the next stage opens.
- **Rollback:** remove the door from the server switch. Every client then shows today's window without a release.
