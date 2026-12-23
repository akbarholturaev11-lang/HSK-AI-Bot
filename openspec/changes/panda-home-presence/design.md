# Design

## Context

See proposal.md for the why. The current chain:

- `WidgetRefreshWorker` fetches the course map. `WidgetRefreshBridge` turns it into a fenced
  `WidgetSnapshot` with epoch, binding and revision. `WidgetStore` keeps it in DataStore.
- `WidgetVisualResolver` is the only engine that produces a state. The rule is in
  `ANDROID_SMART_WIDGET.md`.
- `WidgetCoordinator.render()` redraws the square Glance widget.
- The launcher has one `MainActivity` entry with the HSK AI knot (`branding/README.md`).
- Streak freezes and the Pro repair offer live in `course_streak_freeze.py`.
- The research report (`references/duolingo-6.109.5/`) shows a reference app that switches widget
  copy and its icon on fixed local hours (16:00, 20:00, 22:00 for the widget; 12:00, 18:00, 21:00 for
  the icon). HSK AI explicitly forbids fixed-hour urgency.

## Goals / Non-Goals

**Goals**

- One pure projection with the same answer in Python and Kotlin. A later Swift adapter is tested
  against the same goldens.
- Every redraw comes from an event or a known boundary minute.
- An icon change can never leave the app with zero or two launcher entries.

**Non-Goals**

- No new server state.
- No new scheduler. The boundary is one more unique WorkManager job beside the existing periodic one.
- No widget resizing beyond the two target sizes, and no Glance rewrite of the square widget.
- No iOS code.

## Decisions

### 1. Projection over the existing engine, not a new calculator

**Decision.** The projection is built on the existing engine.
- Its input is the engine's output (state, secured, at risk, return band, special) plus snapshot facts.
- The urgency steps are shared as a named constant (`URGENCY_STEPS`). A Python test reads the Kotlin
  source and fails if the two copies drift.

**Alternative.** Port the engine to the server and push frames. Rejected: the frame must change at
the study minute and at every urgency step while the phone is offline.

### 2. Stable pick, not random

**Decision.** `fnv1a("{key}|{local_date}|{state}") % pool`. Two widgets, the icon and every redraw on
the same day agree, and the look changes the next day.

Along the clock path of one unfinished day (`calm` → `waiting` → `evening` → `late` → `final`) the
pick skips a look whose pose or line an earlier step already showed. The earlier steps are the same
pure function, so this needs no record of what was drawn. `final` holds a `write` look beside
`worried`, so the path always has a free choice.

**Alternatives.**
- Random per redraw: makes widgets flicker.
- The reference's weighted random: needs stored history.
- The reference's "used today" lists (`assetsUsedToday`, `copiesUsedToday`): the same visible
  effect, but a device-local history the iPhone and the goldens would have to replay.

### 3. RemoteViews for the new sizes

**Decision.** Use XML layouts in a plain `AppWidgetProvider`.
- Sizes come from the measured reference grid: 2×1 about 172×104 dp, and 4×2 about 359×169 dp on a
  Pixel 8.
- The text uses the project's `widget_round` font. Calendar dots are 27 dp, and the character bleeds
  off the bottom edge.

**Alternative.** Glance. Rejected because Glance's measured text layout and negative margins are less
predictable than RemoteViews. The square widget stays on Glance.

### 4. Own design on the measured grid

**Decision.** Only the layout grid is taken from the reference: sizes, the placement of count, line,
calendar and character, and the type scale. Every element is HSK AI's own:
- the HSK AI Panda, generated from the web character pack;
- the existing `widget_bg_*` palette and the existing streak flames;
- new calendar marks;
- copy written for HSK AI (Chinese study, freezes and repair), including the reused HSK AI line
  `moments_line_freeze`.

The Panda never cries, scolds or threatens, so the reference's crying and furious looks have no
counterpart. Worry, hurry, tiredness and pleading are drawn plainly: the first set reused the calm web
poses, and on 2026-12-22 the owner found the emotion unclear and the composition unlike the reference.
`scripts/panda_presence_art.mjs` now composes 16 home poses and 8 icon faces from the pack's own head and
body (ALR-28), each with one readable meaning. It refuses a scowling lid. A long break has three looks per
band, because that learner sees the widget every day.

### 5. Dynamic icon via activity-aliases

**Decision.** Use nine aliases of `AppActivity`; only `.MainActivity` (the knot) is enabled in the manifest.
- The default alias keeps the component name of every shipped release, so an update does not touch the
  learner's home screen. The first version of this change used a new `.LauncherDefault` name and relied
  on Launcher3's remapping; the review replaced it.
- `AppActivity` is the real activity, and every explicit intent names it, because the default alias is
  disabled while a state icon is shown.
- `LauncherIcons.plan()` enables the target first, then disables the rest. On API 33+ it uses the
  batch call; it always passes `DONT_KILL_APP`.
- The switch is deferred while any activity is started (`AppForeground`) and runs on the next
  background.
- Any `RuntimeException` restores the default alias.
- The labels stay "HSK AI". The reference's emoji labels are not used.

**Alternatives.**
- `setComponentEnabledSetting` on the activity itself: this can kill the task.
- Shortcuts: these do not change the icon.

### 6. Brand exception, scoped

**Decision.** `branding/README.md` bans the mascot in the launcher icon. The exception is scoped:
- the default stays the knot;
- the eight Panda state icons ship only behind `ANDROID_DYNAMIC_APP_ICON_ENABLED` and
  `ANDROID_DYNAMIC_APP_ICON_ALLOWED_USERS`, which default to off and empty;
- themed (monochrome) icons always show the knot, so HSK AI stays recognizable.

The owner must approve a wider rollout.

### 7. Return tap

**Decision.** The tap carries `source=widget`, a study reminder `source=notification`.
`NavigationSession.DestinationRequest.keepsOpenLesson` drops such a request when a lesson is already open and the destination is the lesson or the
course. Lesson progress, XP and payment are server-owned and untouched. A cold start resumes from the
stored resume point.

### 8. One story with the Smart reminder

**Decision.** The reminder keeps its own policy: who gets it, when and on which channel does not
change. Only four contradictions between it and the cards are removed: a handled Smart push refreshes
the cards; a reminder about a finished day leaves the shade; tapping a reminder keeps an open lesson;
and the reminder reads the streak by the app's one rule (`visible_streak`), so a run a freeze keeps
alive is not told as a break.

**Rejected.** A silent push to redraw widgets after a lesson on another device: one more server send
per lesson for a card that refreshes hourly anyway.

### Time boundaries: reference vs HSK AI

| Moment | Reference app | HSK AI |
|---|---|---|
| Widget copy bands | Fixed 00–16, 16–20, 20–22, 22–24 | Engine states from the personal study minute; steps at 0.33, 0.66 and 0.85 of the span to midnight |
| Icon bands | Fixed 12:00, 18:00, 21:00 | The same engine boundaries. Waiting until the step at 0.66, at risk after it |
| Midnight | Random 0–59 min after midnight | Redraw at local midnight + 30 s, one unique job; the refresh is spread over 0–45 min |
| Quiet mode | Not observed | The server's `quiet` / `paused` phase maps to the neutral day: no urgency, no risk icon; the widget never notifies |
| No study time | Same fixed bands | Neutral: no clock-driven urgency |

## Risks / Trade-offs

- **[Launcher drops a pinned shortcut or recent task when the alias changes]** → The switch happens
  only in the background, is gated by the allowlist, and needs a Pixel, Samsung and Xiaomi pass before
  any rollout.
- **[OEM grid makes a cell smaller than the measured size]** → Fixed text sizes with `maxLines`, a
  min size in the provider info, and `resizeMode="none"`.
- **[Snapshot from another account after a switch]** → The existing epoch and binding fences: the
  frame is `signed_out` or `offline`, and the icon is the default.
- **[Python and Kotlin drift]** → Shared goldens, plus the source-level urgency constant check.
- **[Upgrade from a build with a MAIN filter on MainActivity]** → The default alias has that same
  component name, so the entry survives. The update is still part of the device pass.
- **[Every phone of a time zone is stale at the same midnight]** → The recovery refresh is spread over
  45 minutes in the first hour of the day.

## Migration Plan

1. Ship the server fields; they are additive, and old clients ignore them.
2. Ship Android with both flags off. Users get the new widgets in the picker, and the icon stays the
   knot.
3. Run the device pass: placement, cold and warm tap, midnight, reboot, update, account switch and
   offline.
4. Add internal ids to the allowlist. Widen only after owner approval.

**Rollback.** Empty the allowlist; the next render enables `.MainActivity`. Removing the receivers
removes the widgets; the server fields can stay.

### Later reference findings (W1–W9)

The second research pass found nine more reference mechanics. Only those that fit HSK AI's rules
changed this design; the rest are recorded so nobody adds them by accident.

| # | Reference mechanic | Decision here |
|---|---|---|
| W1 | No look repeats within a day | Adopted as the pure day-path rule above |
| W2 | Cracked-card stages after a break | Not adopted: a breaking-card image reads as blame (Panda Bible) |
| W3 | "N days since the streak was lost" | Not adopted: `inactive_1..3` invite back without counting the loss |
| W4 | Streak repair for placing a widget | Not adopted: reward and repair policy is the owner's; repair stays the existing Pro offer |
| W5 | Energy for a placed widget | Not applicable: HSK AI has no energy |
| W6 | XP boost for placing a widget | Not adopted: XP comes only from lessons; no widget path writes XP |
| W7 | Widget offers at session end (days 1–3, returning learners) | Not here: no new screen; a session-end offer belongs to the one-moment arbiter (ALR-15, not merged yet) |
| W8 | Unlockable milestone and special-moment looks | Already covered by the existing widget looks ladder and the `milestone` state |
| W9 | Redraw origins (push, boot, update, periodic, zone, startup) | Already covered; a device language change is added |

While checking W7, the install offer was found to treat a following launcher icon as a placed
widget. `WidgetScheduler.hasWidgets` now means placed widgets only; `followsLearner` (widgets or
icon) keeps the refresh jobs alive.

Shared facts with the smart-reminder work: the freeze ledger (`recent_days`), `streak_repair` and,
when it exists, a streak earn-back offer feed the same `frozen` and `repairable` states; a future
"tomorrow's reward" would be a new fact and a new contract version, not a client guess.

## Open Questions

- The exact cell sizes on Samsung One UI and MIUI launchers. This is measured during the device pass
  and does not change the contract.
