# Design

## State

`moment_state["widget"]`: `n` daily scenes open (0–17), `got` `{scene: day}`, `new` the scene opened last, `shown` the key of the last screen shown, `ignite` and `wait` as before. The special scenes are open when they are in `got`. `day` of the 19 looks is dropped at the next award.

## Answer

`widget_looks`: `{unlocked, total: 20, open: {"4": "2026-12-21", "5": null}, newest, newest_day, moment_key}`. A null day is a scene that a day before the collection had earned; the page then shows no date.

## Decisions

- **Scenes are numbered as drawn** (`scripts/widget_scene_art.mjs`), on the server and on Android. A test on each side pins the 20 numbers; a scene a version cannot draw is left out there.
- **The daily scene comes with the award that counts a new streak day; a special one with any award it fits.** A learner who studies at 14:00 and again at 20:00 did study in the evening, and the page tells them to. The day's first award decides which of the two opens: a special scene goes first and the daily one waits for the next streak day.
- **"After a freeze" is the very award that came back** after a covered day.
- **Milestone days** are 3, 7, 14, 30, 50, each hundred and each full year. The handoff lists the first five and «…».
- **"Today's lesson is done" is the kept streak day, not the finished daily goal.** One lesson opens a scene and E14 promises it on the widget, so the widget draws it after one lesson too.
- **One day, one picture.** The turn is counted from the local date over the open scenes, so a refresh or a launcher restart never changes it.
- **No words on the scene.** The square widget shows the flame, the number and the picture; the message is its description for the screen reader. A strip (under 110 dp high) or a wide widget has no room for that, so there the scene stands beside the known words.
- **The key names the scene** (`widget-look:<day>:<scene>`), because a day can open two.
- **E14 stands between the reward and the quiet offer** (handoff §12.1). At one lesson's end there is one widget screen: where E3–E5 is shown, today's scene is the one on its drawn phone, so the scene's own screen counts as seen. With a widget on the home screen E14 comes instead, with «Davom etish» alone.
- **As an offer E14 counts like the others**, so the reward and the quiet offer rest three days after it. While the daily scenes last, a learner without a widget meets it on every streak day, and the quiet offer rarely comes in those weeks.
- **On the course home** the same screen stays the fallback for a day whose lesson end did not show it (Practice, a closed app).
- **The Settings row opens the page.** While the widget's card (E13) is there, a second row with the count stands under it.
- **Texts not on the drawing:** why the evening and the after-freeze scene opened («Kechki dars!», «Muzlatishdan keyin qaytdingiz!»).
