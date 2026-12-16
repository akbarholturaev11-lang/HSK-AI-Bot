# Design

## Context

T7 (ALR-20). The year in review (T3) already counts a learner's own rows (`course_year_review.build`) and draws them as story cards on the web (`course-moments.js`) and on Android (`YearReviewScreen`). The plan says to reuse that engine for a weekly and a monthly recap.

## Decisions

Where the plan left a choice open, the option below was chosen as the closest fit to the owner's rules (server-decided numbers, no estimates, one path for every host).

- **The facts travel with the home moment.** The year needs its own route because its facts are fetched only inside the window; the recap's are small, so `course_recap.home_moment` puts them on the moment itself. No new route, no PWA route alias, no new monitoring target.
- **`week:<monday>` names the week recapped**, not the Monday the recap is shown. The key then says which facts were shown, and a report can never be mixed up with the next week's.
- **Shown on the day itself.** The weekly recap is offered on the Monday (any course-home open that day, until it is reported shown), the monthly one on the 1st. If the learner does not open the course home that day, there is no catch-up the next day, as the plan says "on Monday" and "on the 1st".
- **The month wins on a Monday that is the 1st.** One recap a day; the month covers more.
- **Two active days, bonus rows excluded.** The same active-day rule as the year (`active_days_between`), so a streak bonus is no day studied.
- **The year goes first and takes the day.** On a Monday or a 1st in the year window, an unseen year review is offered instead. When the year is reported shown, the local day is stored (`year_day`) and no recap is offered that day.
- **The cards.** Intro (the period as a label: «07.12–13.12» for a week, «11.2026» for a month), days, lessons, XP, words, streak (only 2 days or more), and the share card with up to four tiles. Zero cards are left out. No level, reveal or persona card: those are about a year.
- **Copy.** The plan gives no recap wording, so new lines were written in UZ, RU and TJ in the year's voice: «O'tgan haftangizga nazar tashlaymiz!» / «Посмотрим на вашу прошлую неделю!» / «Ба ҳафтаи гузаштаатон назар мекунем!» and the month's equivalents, «O'tgan hafta {n} kun o'qidingiz.», «{n} kun ketma-ket o'qidingiz.», «Yangi haftada ham davom etamiz!» and share texts «Xitoy tili, o'tgan hafta: …». Lessons, XP and words reuse the year's lines, which name no period.
- **Android shares the pager.** `YearReviewScreen`'s pager became `StoryCardsScreen` with the card's words passed in, so the year and the recap look and behave the same; the year's test tags are unchanged.
