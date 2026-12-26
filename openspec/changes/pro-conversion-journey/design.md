# Design

## Context

Checked in code at `047317e9`. Where the owner's task and the code differ, the code wins and the row says so.

| Subject | What the code does |
| --- | --- |
| Limit window | One shared sheet for both web hosts, `iphone-pwa-inline-pro.js`. Eight places open it (`LIMIT_PRO_SOURCES`, `course-v3.html:2765`). No Trial, no reopening time |
| Reopening time | The server already sends it: `LimitDecision.window` and `reset_at` (`entitlements/decision.py`) |
| Offer text in a refusal | **Not in the task:** every refusal already carries a `paywall` block with UZ/RU/TJ text (`PaywallHint`). The web does not use it |
| Double rule | **Not in the task:** `learning_pro_eligible` is computed twice with the same rule (`main.py`, `pwa_auth.py`) |
| Trial | One per account, works on every client. The start routes store a fixed source, so the place it started from is unknown |
| Trial has limits | 10 lessons a day (`limits_config.py`). It must never be called unlimited, and a Trial learner can also meet the limit window |
| Trial notices | Two: 2 days before and the last 24 hours. The second says «bugun tugaydi» about a day too early |
| Expiry sheet | Exists for Trial and Pro. Its Trial text says "subscription" and threatens a loss |
| Pro ending notice | One, a day before. It also goes to learners whose payment repeats by itself, for whom it is untrue |
| Trial offers of today | **Not in the task:** before a purchase (`beforePurchase`) and once at the first start of the installed iPhone app (`trialAfterBoot`) |
| 20% offer | Once per account, ever. Today it comes on the X of the Pro window wherever that was opened, on the web and in Android Direct. Shown to a learner with an unused Trial it is spent too early |
| Renewal line | `PWA_INLINE_PRO_CONTEXT.md` (2026-11-29) removed renewal text from the plans, and tests hold it. The owner kept that decision on 2026-12-23, so item 3 of the task loses its line |
| Shared cap on offers | None |
| Trial length in texts | **Not in the task:** the length is a server setting the owner changes in the admin PWA, but «7 kun» is written by hand in the course page, `ads.js`, the web catalogs, the bot texts and the Android strings. After a change they would promise the wrong length |

## Goals / Non-Goals

**Goals:** one answer per moment, given by the server. A learner always sees when or how to go on for free. A new Pro feature costs one record.

**Non-Goals:** no admin editor for doors, no weights, no A/B engine, no new table, no second entitlement system.

## Decisions

### Two centres, one direction

`app/services/entitlements/` answers «is it open, how much is left». The new `app/services/pro_offer.py` answers «do we offer now, and what». The second asks the first and never the other way round.

### A door is one record

```python
DOORS = {
    "lesson_limit": Door(
        moment="limit_reached",        # limit_reached | locked_tap | after_success
        action=A.LESSON_START,         # the entitlement it asks; None for after_success
        benefit="proOffer.lesson",     # one sentence, UZ/RU/TJ catalog key
        free_path="wait",              # wait | practice
        back_to="lesson",              # where the learner stopped
        clients={"telegram", "pwa", "android_direct", "android_play"},
    ),
}
```

`PRO_OFFER_DOORS` (comma-separated, empty by default) opens doors. `PRO_OFFER_ALLOWLIST` holds the user IDs that have every registered door while it is still closed for the others. One pair of settings serves every door.

### One function, one answer

`decide(user, door, client)` goes in this order and stops at the first answer:

1. Pro is active → nothing.
2. Quiet time → nothing. Only for `after_success`.
3. The client may not sell → no offer. Play gets no offer at all; see «Play» below.
4. The cap is full → nothing. Only for `after_success`.
5. The Trial is unused → free Pro. Otherwise the price.

The answer is a short code, `trial`, `price` or `none`, with `opens_at`, `free_path` and `back_to`. The words live in the client's own catalog, so nothing waits for a text. For a limit and a closed feature `opens_at` or `free_path` is always there, so `none` is never a dead end. «Ertaga» is written only for a daily window whose `reset_at` is the learner's next local day; otherwise the exact time, and for a one-time allowance the free way on.

### The answer travels with the refusal

The offer is an `offer` block beside the existing `paywall` block of the same refusal: `lesson_limit` in the course map and the refused lesson start. The window therefore opens with the right screen at once, with no extra request and no flicker. `after_success` comes with the finished lesson. An older client ignores the block and shows today's window.

A client reports `shown`, `accept` or `later` through the existing preferences call, as moments and study time do. Stage 1 stores only the two events; counts for caps (stage 4) will live in `moment_state["pro_offer"]`, one count for all devices.

### The smallest first step

Stage 1 builds the centre with one door, `lesson_limit`. No caps, no pauses, no other doors. The other seven limit places keep working as today and move in stage 4, one record each.

| Place today | Becomes | Stage |
| --- | --- | --- |
| `v3_locked_lesson` | `lesson_limit` | 1 |
| The daily goal ring in the course header | `lesson_icon` (`locked_tap`): the crown | 1 |
| Lesson end, ALR-26 | `lesson_success` (`after_success`) | 5 |
| recognition, memorize, pronunciation, test, mistakes, voice, Q&A limits | one door each (`limit_reached`) | 4 |
| `learning_pro_eligible`, twice | the door's benefit | 4 |
| `trialAfterBoot` | `after_success` rules: quiet time, cap and pauses (owner, 2026-12-23) | 4 |

### The crown in the course header

Owner, 2026-12-23. The daily goal ring left the course header, and the streak and the XP lost their cards. In the ring's place stands a gold crown with one bar for each free lesson of the day: green is left, grey is used, red means none is left. A plan with more than four lessons has one bar that gets shorter. The daily goal stays in Settings and in today's plan.

Owner, 2026-12-24. The gem button with the XP total left the header too: the streak and the crown stay. The XP itself, the league, the quests and the lesson results did not change.

A tap opens the same three-card sheet. While lessons are left it says how many («Bugun 2 ta bepul dars bor»), and nothing stopped the learner, so there is no 20% after it and the free Pro leads back to the course. At zero it is the limit's own sheet. The server sends `icon` only where the door is open and the lessons are counted, so Pro has no crown and a closed door has none either. Google Play gets the crown without an offer: with lessons left the tap says the number, at zero it opens today's Play screen.

### No settings inside the words

Owner instruction 2026-12-23. The Trial length, the daily lesson count and the gift length are server settings, so no offer text names them. The button says «Bepul olish» / «Получить бесплатно» / «Ройгон гирифтан». The end date is shown once, after the Trial has started, from the answer of the start call. Notices are written on the server and may name real days left. The old hand-written «7 kun» goes from every existing text in stage 1, by the same rule.

### Speed

- The window opens on the tap, with no request: the answer came with the course map or with the refused lesson.
- «Bepul olish» makes one call, the existing Trial start. The button answers at once and the lesson opens from that call's answer.
- `shown`, `accept` and `later` are sent in the background and never hold a screen.
- A closed door returns before any work. An open one reads the learner and the day counters the refusal has already loaded. Only a learner who may still take the Trial costs up to three small reads (the Trial setting and the AI budget).
- The window and Panda's poses are one separate module, loaded after the course is ready. The poses are vector lines, about 3 KB compressed. No picture, video or library is added, and `course-v3.html` gains no line.
- Motion uses only `transform` and `opacity` and stops with reduced motion.

### The look follows the owner's samples

Owner instruction 2026-12-23: the layout, the order and the buttons are taken from the sample screens, and so is the character's state on each of them; only Panda and the colours are ours. The words are the owner's own table, not the sample's. Where an older line of the task says «the layout does not change» or lists benefits, this instruction wins.

| Our screen | Layout of the sample | Kept different, and why |
| --- | --- | --- |
| Limit | Bottom sheet over the dimmed page, three cards, Pro selected, one button, one text button | The other two cards are the free practice and the opening time; there are no gems |
| 20% on leaving the limit | Small sheet, character, one sentence, two buttons | Panda already has this state in the app |
| Plans | Dark screen, plan cards, the longest plan first with its real saving, button, «all plans» | The country choice stands directly above the button and its list opens upwards; no renewal line (owner, 2026-12-23) |
| `locked_tap` | One headline, one large picture, one button | — |
| Free Pro after a good result | Headline with one word in colour, bubble, character with a bell, clouds, one line, two buttons | No card, so the line says it ends by itself; no date, because it is a setting |
| Last Trial day | The result screen with three numbers | Only the learner's real counts |
| Trial ended, no study, gift | Small sheet, character, one sentence, one or two buttons | No red «lose» button |

Panda gets six new states: flying with a bell, foam finger, sitting with teary eyes, paws on the cheeks, clipboard with ticks, greeting. The head, the body, the colours and the proportions are those of the one model in `hsk-character-pack.js`; the states are added to that file's module family and to Android, not drawn as a second Panda.

### Item 1: the window

- The Trial starts from the sheet with one tap. The start call names the door, checked against `DOORS`, and it is stored as the Trial source. Then the lesson the learner stopped at opens.
- The practice card is shown only while a free practice is left today. The third card always says when the lessons open: «Ertaga», or the exact time the refusal carries.
- A learner without a Trial sees Pro on the first card; the prices are one tap further, on the plans screen. Until stage 3 that is today's window.
- The word «unlimited» is not used: a Trial has its own limits.
- Like the sample, the sheet has no X.
- **20% belongs to the limit only** (owner, 2026-12-23). A learner without an unused Trial who leaves a limit window sees it once, whether from the sheet or from the plans opened from it. The plans opened from anywhere else close at once. The server checks the place the request names, so an older client cannot bring it back. A learner who still has the Trial does not see it and keeps the discount for later (question 3).
- **Words of the 20% sheet** (owner, 2026-12-23): «Agar hozir Pro olsang, 20% chegirma bilan beramiz», «Hozir olaman», «Keyinroq». The offer keeps today's rule: after «Keyinroq» it may come back within its 24 hours, so the button does not say that the discount is lost. With the old text gone, nothing says that the discount is for the first payment only: the next screen says just «20% chegirma qo'llandi». Proposed for that line: «Birinchi to'lovga 20% chegirma» / «Скидка 20% на первый платёж» / «20% тахфиф барои пардохти аввал» (question 12).
- **Play** (owner, 2026-12-23, the later answer). Today's limit screen stays as it is, everywhere. Only its button changes, and only when the phone's time zone is in Tajikistan, Uzbekistan, Russia or China: «Check access» becomes «Get Pro». It opens the subscription window in the phone's browser, already signed in to the same account, through the existing one-use link `/api/v3/android-auth/website-handoff`. When the learner comes back, the app reads the access again, as it already does. No price, plan or payment form is inside the app. The server decides (`pro_offer.play_opens_browser`, field `pro_in_browser` of the course map) from the zone sent with the request; the checkout's own rule is not reused, because it also compares the phone's language, so a phone in Dushanbe set to Russian would count as «other».
- **Risk of the Play button.** It changes the earlier rule «no way out of the app to pay» for this store version. Google's Payments policy is the owner's risk to accept; it was named to the owner before opening. It has its own name in the switch, `play_button`, so opening the limit window for the other clients does not open it (its own pull request, owner, 2026-12-25). Closed by default; it takes effect without a new app version.
- **Telegram message for Play** (owner, 2026-12-26). The Play build cannot offer Pro on its own screen, so the bot writes once when the day's last free lesson is finished: at most once in 3 days, to a learner with a linked Telegram, reminders on and the bot not blocked, in every country. It is the one exception to the decision of 2026-09-29 that a limit is not repeated in Telegram. Unused Trial: the button opens the Mini App's profile, where the free Pro card is; otherwise the plans. Its own name in the switch, `play_telegram`. It runs after the lesson's answer has left and the app is told nothing, so no app release is needed (1.7.38 already names its build). An older Play build gets no message.
- **Direct** keeps the plan and the drawings: the three-card sheet.
- Three tests forbid the Trial here on purpose. They change in the same PR, with the owner's answer to question 1 as the reason: `test_course_v3_static_data.py`, `test_profile_limit_ui_contract.py`, `test_trial_entry_points.py`.

### Items 2, 3 and 6 are not doors

They speak to a learner who already has Trial or Pro, or about a price already on screen. Item 3 is now only the new layout of the plans screen, for every place that opens it. They reuse the existing notices and the sheet's payment steps; the number of messages does not grow except the new 3-day notice of item 6. Words come from `course_year_review.period_facts`. A learner without study gets an invitation to one lesson and no selling. Item 6 leaves out payments that repeat by themselves.

### Item 4: caps and pauses, only for `after_success`

- At most one a day, never inside a lesson.
- Quiet: the first 2 lessons, 3 days after a payment, 3 days after a long break (8 days, `LONG_BREAK_AFTER_DAYS`).
- After «Keyinroq» the pause grows: 1, 3, 7, 30 days.
- The Trial offer keeps the stricter ALR-26 caps: once in 3 days, 3 in all, two refusals in a row end it.
- A refused limit window also silences offers for that day.

### Item 5 and the lesson end

Order: result, streak, goal, rating, then **one** extra screen at most. PR 489 adds a reminder ask and a widget offer to the same place. If the finished lesson already carries one of them, no Trial offer is sent. Stage 5 is built on `main` after PR 489.

### Protection

`tests/test_pro_offer_doors.py`:

- every entitlement action with a free limit has a door or stands in a `WAITING` list that may only shrink;
- every source given to the Pro window in web and Android has a door or stands in that list;
- every door has its benefit in UZ, RU and TJ;
- the moment of each door is written in the test, so changing it needs the owner's word.

An unknown door gives no offer and one bounded monitoring code.

### A new Pro feature and one free try

No new mechanism. The entitlement layer already has a one-time allowance (`limit: 1, window: lifetime`, as the level test has). The owner's rule: a cheap feature gives it, a feature that costs money on every use is asked about first.

### Text for `AGENTS.md`, added in stage 1

> **Pro taklifi faqat markazdan.** Yangi Pro yoki limitli funksiya: (1) limitni `entitlements/limits_config.py` ga yoz; (2) `pro_offer.py` dagi `DOORS` ga bitta yozuv qo'sh: moment, foyda (UZ/RU/TJ), bepul yo'l, qaytish joyi, platformalar; (3) klientda faqat serverdagi `offer` javobini ko'rsat, sotuv sharti yozma; (4) eshik `PRO_OFFER_DOORS` da yopiq qoladi, ochish va momentni o'zgartirish egasining ruxsati bilan. `tests/test_pro_offer_doors.py` ro'yxatdan tashqari joyni to'xtatadi.

### Analytics Impact

`pro_offer_shown` and `pro_offer_answered` in `course_miniapp_events`, passive, with door, moment, answer and client. The Trial start keeps its event and gains the door as its source. The payment already carries the window's source, which becomes the door's name. So seen, Trial and payment are counted per door and per client. Today Telegram records only the opening of the window; the two events close that gap.

### Monitoring Impact

One code when a decision fails. The refusal, the lesson and the map are answered without `offer`, so the client shows today's window. No new category.

## Risks / Trade-offs

- [Free Pro replaces a first payment] → Compare payments within 14 days per door before opening the next one.
- [Android learns the channel late] → A call without the channel header counts as Play, the strict side, as `checkout_allowed_for` does today.
- [The free tomorrow button lowers sales] → Next-day return and payments are read together; the button belongs to the same switch.
- [A promise that is not kept] → The bubble says «Tugashidan oldin ilovada eslataman», because not everyone allows notifications. The in-app screen of item 2 must work before item 5 opens.
- [Prices are one tap further at a limit] → Same as the sample. Payments started per limit are compared before and after.
- [Several rules overlap at a lesson end] → One extra screen at most, decided on the server.

## Migration Plan

Stages 1 → 2 → 3 → 4 → 5 → 6 → 7. Each is merged closed, opened for the allowlist, then for everyone, each step by the owner. 4 and 5 open after 1–3 have been read. Rollback is the switch.

## Open Questions

For the owner; the numbers follow the owner's list.

1. Free Pro in the limit window? **Answered: yes.**
2. «Ertaga bepul davom etaman»? **Answered: yes.**
3. No 20% but free Pro for a learner with an unused Trial? **Answered: yes.**
4. Conditions and caps of the lesson-end offer? Stage 5 waits.
5. Pauses 1, 3, 7, 30 days? Stage 4 waits.
6. Two gift days? Stage 7 waits.
7. What may Play do at a limit? **Answered: today's screen everywhere; in Tajikistan, Uzbekistan, Russia and China its button opens the subscription window in the browser, signed in to the same account.**
8. One free try of a new Pro feature? **Answered: yes for a cheap one; ask each time for one that costs money on every use.**
9. Renewal line beside the price? **Answered 2026-12-23: no.** The country choice moves above the button.
10. Where does the 20% offer appear? **Answered: only at a limit.**
11. The automatic Trial offer at the first start of the iPhone app? **Answered: under the common rule.**
12. «Birinchi to'lovga 20% chegirma» on the screen after the discount is taken? **Answered: yes.**

Also needed before stage 5: the owner's result of `sales_value_v1`, which tried this place in Telegram.

## Drawings

`mockups/screens-{uz,ru,tj}.jpg` at 390 × 844 and `-320.jpg` at 320 × 568, with the one Panda and our colours. Prices, savings, dates and counts are samples. The saving on a plan is counted from the real prices or not shown. «4» shows the look of `locked_tap` on an example; no feature uses it yet. The owner reads the Russian and Tajik words.
