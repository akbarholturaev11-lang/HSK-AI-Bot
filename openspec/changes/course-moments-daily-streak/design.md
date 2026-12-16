# Design

## Decisions

1. **One hook, two branches.** `showStreakScreen` asks `HSKMoments.takeOver(next, ps)` first (server ignition on day 1), then `HSKMoments.daily(next, ps)`. Only when both decline does the old screen run, so it is now just the fallback when the module fails to load.
2. **Shared sequence.** The ignition's lit sequence (count roll, label, panda arrival and typed line, week, today's pop, share, button) is one function, `play()`, used by both the ignition and the daily screen. The daily screen starts lit, so the swipe hint and the hero's button role are removed.
3. **Only server numbers.** The count is `streak.now` from the completion response, rolling from `now - 1`. The week uses `weekCalendarMeta()` (the server's local week and active dates); without real dates only today is marked. Nothing is invented.
4. **No acknowledgement.** The server already recorded the day. The daily screen sends no preferences call and records no event, so a replay cannot double count.
5. **Plural label.** `courseMessage("streakDisplay.one|few|many")`, which the old screen already used. Russian follows the usual one/few/many rule; Uzbek and Tajik have one form.
6. **Share text (choice, no plan copy existed).** «Xitoy tili: {n} {label} 🔥» / «Китайский: {n} {label} 🔥» / «Забони чинӣ: {n} {label} 🔥». It only states the real count and the same label the screen shows, and follows the existing `shareText` pattern of ALR-16.
7. **Copy stays in the module.** The new strings sit in the module's inline `COPY` map, as the ALR-16 strings do (#436). The two fallback lines that changed in `course-v3.html` are catalog keys and changed in the UZ/RU/TJ catalogs too.
8. **Test hook.** `HSKMoments._daily` exposes the line and label functions read-only so a Node unit test can pin the exact strings and the Russian plural without a browser.

## Risks / Trade-offs

- [A lesson finished on a day already counted] → `streak.extended` is false, so neither screen shows, exactly as before.
- [The module fails to load] → the old flame screen still shows, with the corrected copy.
- [Longer than the old screen] → the whole sequence is about 2.5 s; reduced motion shows everything at once.
