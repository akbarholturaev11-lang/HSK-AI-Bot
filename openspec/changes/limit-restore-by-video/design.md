# Design

## Decisions

| Question | Decision | Why |
|---|---|---|
| Who decides | The server, in `app/services/limit_restore.py`, called by `pro_offer.attach` | One rule for every client; the client only plays |
| What a watched video gives | The day's lesson allowance is raised by one in `EntitlementEngine._with_restored` | The spent lessons stay counted, so nothing is rewritten |
| Which day | The learner's own day (`course_daily_window`), the same one the limit uses | A video begun before midnight gives nothing the next day |
| How the server knows it was watched | Its own clock between the start and the end request, at least the video's length | A client's number of seconds proves nothing |
| Two phones | The learner's row is locked while a lesson is given; the daily number is checked there | Two answers cannot give two lessons |
| A lost answer | The same viewing asked again answers «given» and gives nothing more | The learner does not watch twice |
| Suitable product | Its `hskN` tag equals the learner's level, or a skill tag equals a kind of the learner's recent mistakes; a skill match goes first; another level's tag excludes it | Uses data that exists; no guess about the learner |
| Where the video is tied to its product | In the Shop, on the product's card (owner, 2026-12-24) | One place knows the product, its sale and its video; HSK AI only chooses, plays and gives the lesson |
| Shop's «once in 3 days» rule | Does not apply | The learner asks for the video |
| Country | The trusted header first. Without one, the phone's time zone: `Asia/Dushanbe` is Tajikistan; UTC+5 without a city is Tajikistan only for a learner who reads Tajik; anything else is unknown (`phone_place`) | The owner's exception for this video alone (2026-12-24): no header comes to the server, and a wrong guess costs one video, never money or Pro. The other Shop features keep the trusted header only |
| What is on the picture | A filling ring that becomes the cross, the sound, the product button (owner, 2026-12-24) | The owner wants nothing else on the video. The words «Reklama» and the seconds stay only for a screen reader |

## Limits to know

- The server receives no trusted country header today, so the time zone decides. A learner in Dushanbe whose phone keeps Moscow time under a clock set by hand is recognised only while `LEARNER_ZONE_FIX_ENABLED` is open (`learner-zone`); with the right clock and Moscow time the phone stays unknown.
- A Shop video needs a fresh catalogue snapshot from the Shop. The snapshot takes a `video` only on the Shop's own origin, 5–120 seconds long, with the interface languages it is for; a wrong one refuses the whole snapshot.
- The Shop has to answer byte ranges and allow the file to be played from another site, or iPhones will not play it.
- Views of Shop videos are counted together, not for each product; the Shop sees the visits to the product.
- The video carries no visible «Reklama» mark, by the owner's choice. Where the law asks for one, it has to be in the video itself.
- Watching is proved by time, not by attention. The daily number bounds what a false client could gain: at most the lessons the owner allowed.

## Closing it

The admin switch is read on every request; turning it off hides the button at once. A lesson already given that day stays given.
