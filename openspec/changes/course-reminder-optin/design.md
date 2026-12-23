# Design

## Context

`moment_state` already holds each account's once-only screens. The widget's unlocked looks and the study-time offer follow the same pattern: the server decides, the client draws, one preferences call reports back.

## Who knows what

| Fact | Where |
| --- | --- |
| Account age, local day, streak, freezes, league place, first lesson, counts, own OFF | server |
| Permission `granted` / `askable` / `blocked`, any widget installed | phone, read each time |

So a decision means "may be shown". A phone that has the permission shows no ask, and a phone with any of our widgets shows no offer. Nothing is counted until the client reports `shown`.

## The blocks

- Course map: `optin: {banner: {key} | null, sheet: {key} | null}`; Android's also has `look: {key} | null`.
- Lesson completion: `optin: {ask: {key, reason, time?} | null, widget: {key, screen, reward, without_reminders} | null}`. `time` is the learner's own study time once it is known; it is written on the sample notification of the streak reason.
- An empty block still means the feature is open: the client's old automatic windows stay closed. No block means today's app.

## The rules

| Screen | Rule |
| --- | --- |
| E7 | Account older than 48 hours. A viewing goes on for 60 minutes and counts once. Fewer than 7 viewings: one a day. From 7: once in 7 days. Closed: hidden for 1 hour. |
| E8–E11 | Not on the day the account was opened, not after the very first lesson. Reasons turn: friend, freeze (reserve ≥ 1), streak (always), league (XP this week). Each at most 2, all at most 8. Gap 2 days while fewer than 4 were shown, then 7, from the sixth 14. |
| E12 | Until «Kerak emas». More than 5 days after the last one, at least 3 days after the onboarding (the account's first day, or the question there) and the last lesson-end ask. |
| E3 / E4 / E5 | Streak exactly 1 / 2 / 3, once a day. |
| Reward | Streak ≥ 8, at most 3, 7 days apart, 3 days after any other offer, not yet received. Closed until the 2× XP mechanism exists. |
| E14 | A new widget scene whose screen was not shown today; after the reward, before E6. No pause of its own, but it counts for the others (OpenSpec `widget-panda-collection`). |
| E6 | Reminders off, not after the very first lesson, nothing asked today, at most 2, 4 days apart, 3 days after any other offer. |

One lesson end brings at most one ask and one offer. The order is the same with the new lesson ending (`card_shell`): result, streak, rank, then these.

## Decisions

- **Every decision carries its number** (`lesson_end:3:streak`). A report counts only the next number, so a repeated, late or second-phone report changes nothing, and one screen gives one event.
- **Counts per account and channel**, not per install. A new install or a second phone goes on from the same number. Android and the iPhone app count apart, because their permissions are apart.
- **Whole local days for day rules, exact time for 60 minutes, 1 hour, 48 hours and 5 days.** A day that goes back with the time zone asks nothing twice.
- **Reports use the preferences call.** It already verifies the owner on both transports. Telegram answers 422.
- **An account's own OFF is the account switch or the old motivation switch; Android adds this phone's own switch.** The other phones and the web did not say so and keep their asks. A client also checks the switch it shows.
- **A repeated completion gets today's decision.** The block is outside the stored answer; an answer of an earlier day brings nothing.
- **A failing decision is no decision.** It runs in a savepoint, reports a bounded monitoring code and leaves the block out. The map and the lesson are never lost to it.
- **The onboarding screens are the client's**, since they show in a fixed place and once; the server only opens and counts them (`onboarding:1`, `widget_onboarding:1`).
- **They stand after the daily minutes and before the focus.** The learner has just promised a time, so a reminder of it makes sense, and the progress bar stays on that question. They are in the Li onboarding only; the older forms keep their old order.
- **`"optin": true` in the onboarding answers opens them.** A guest has no account yet, so only the switch for everyone does it; the allowlist works for an account that has not finished its questions. The web also needs a configured web push: without it nothing could be sent.
- **E1 is shown only where the system window can really open**: Android before its first answer, the installed iPhone app with the permission never asked. Any answer goes on, and an answered screen does not return. Back leads to the minutes; without an answer the screen stays due.
- **E2 is shown only without any of our widgets and where the launcher takes a request.** It goes on when the widget lands, when the launcher's sheet closes, or when nothing opens. Xiaomi drops the request until its own permission is on, so there the known explanation stands above the button with «Davom etish» below it: the only addition to the drawing.
- **What happened there is kept on the phone** and told after sign-in, one report after another, until the server has it. The permission itself needs no report: Android turns the reminder on when a session starts with it, and the iPhone app subscribes then. A widget placed by a guest is an `android_widget_pinned` of the account that follows.
- **After E2 the old widget window does not come on the same day**, so nobody is asked twice.
- **The widget offer is the last word of a lesson**, after its scenes and after an ask, if one is due. The phone knows an offer by its key and leaves out one it cannot draw, so a reward that an older version could not promise is never half shown.
- **The learner's closed launcher sheet is an answer**: the lesson ends. A widget that lands is confirmed for a moment and the lesson ends too. Only where the phone stands in the way does the screen stay: Xiaomi's permission, or a launcher that opens nothing, with the known explanation above the button.
- **E13 takes the place of the widget row in Settings** while no widget is installed, and opens the grey screen of E6. The collection's row stands under it. «Eslatma yoqmaydimi?» is its title only where reminders are really off; otherwise it is the title of E3. Until the 2× XP mechanism exists the card says what the widget shows and promises nothing. Standing there is no offer and is not counted; its answers are.
- **The old widget windows wait for the map's word**, like the old permission window: with a block they stay closed, without one they are as before. Without a connection the last copy of the map decides.
- **A widget is one event when it lands and one when it goes**, for all three sizes (`WidgetInstallations`). The removal is sent at once, because the refresh that would send it may have gone with the last widget.

- **One permission per phone, three answers.** Android: `granted` means a study reminder would really be shown (app switch, permission and the reminder channel); `askable` only until the system window was once opened on this phone; everything else is `blocked`, and the button opens the switch that is off. iPhone: `Notification.permission`; allowed but not subscribed is the learner's own OFF.
- **The banner is the top of the screen.** It takes the status bar's place and colour, and the course starts under it. On Android it is the scaffold's `topBand`; an open sheet, a moment or a lesson keeps every other ask away.
- **Only the newest answer of the server is applied**, so a late one cannot bring back a banner that was just put away. Android sends its reports one after another.
- **The next automatic system window waits for the map.** Android's old window after sign-in and the iPhone app's first-tap window open only once a fresh map without `optin` says the feature is closed.

## Risks

- **More asks may make more learners switch reminders off.** 14 days after the switch-on the share of permissions, next-day return and own OFF are compared; a rise in OFF stops it.
- **An allowlisted tester does not see E1 and E2 as a guest**, since a guest has no account to look up. They are tested with a signed-in account whose onboarding is not finished.
- **A reported screen can be lost offline.** Then the same screen comes once more; it is never skipped and never counted twice.
