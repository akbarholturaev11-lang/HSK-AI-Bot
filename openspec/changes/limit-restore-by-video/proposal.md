# A lesson back for a watched video

## Why

A free learner whose daily lessons are spent can take Pro or wait. The owner asked for a third way (2026-12-24): watch one suitable advertiser's video and get one lesson back. It must appear only when a suitable video exists, and be governed from the admin.

## What changes

- The limit window gets a second button under the Pro button, «Rolik ko'rish: +1 dars», only when the server names a video.
- The video belongs to a product and is uploaded in the Shop, on that product's card. It reaches HSK AI inside the Shop's signed catalogue; HSK AI stores no copy and has no upload for it. The product is on sale and suits the learner's level or a skill the learner gets wrong. The owner may allow ordinary ads as a second source.
- The owner sets in the admin: on or off, lessons a day (1–5), platforms, source, and where a Shop video may be shown.
- Telegram Mini App, iPhone PWA and Android Direct. Google Play keeps its limit screen.

## What does not change

Free limits, the Trial, the 20% offer, the two existing ad places and their rules, the Shop recommendation cards with their «once in 3 days» rule, XP and progress. Desktop is frozen.

## Impact

- Depends on the `lesson_limit` door of `pro-conversion-journey`: while that window is closed, the button has no place to appear.
- The Shop side (a video on the product card, learning tags, sending the catalogue) is separate work in the Shop repository. Until it exists only ordinary ads can fill this window.
- No migration: a watched video is a row of `course_ad_views` with `placement = limit_restore`; the setting is one `bot_settings` row.
- Closed by default. The setting off, no suitable video, or an unknown country with «only Tajikistan» all mean today's behaviour.
