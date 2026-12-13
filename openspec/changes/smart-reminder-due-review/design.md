# Design

## Context

`smart_study_content()` resolves one variant key per job (stored in `smart_reminder_jobs.content_key`) inside the caller's authorization transaction; Telegram, PWA and Android render the same key, and the inbox re-renders it in the learner's current language. The destination today is always the job's lesson: Telegram builds a Mini App URL with `lesson`, the PWA service worker always opens `/iphone-pwa/course?notice=1`, Android opens the current lesson.

## Decisions

1. **Precedence (D34).** `long_break` → `comeback` → `streak` → `review` → `daily`. `review` needs `due_words ≥ 3` and a channel that can open Practice. Below streak/reactivation, above the generic habit, as Master Plan §4.1 orders `due_review`.
2. **Due words.** Distinct `zh` in `course_word_mastery` for the account with `due_on ≤` the learner's local day (profile offset, as `load_facts` already computes it), any skill, counted through a subquery capped at 99. Practice selects due words first, so the destination serves them.
3. **Destination follows the stored key.** `opens_practice(key)` is true only for `review.*`. Custom Admin text (no key) and every other situation keep the lesson. A retry reuses the stored key, so copy and destination never diverge.
4. **Telegram.** `course_study_miniapp_url(tab="mashq", lesson=None)`: a `lesson` parameter would make the Mini App open the lesson sheet and override the tab. The URL guard checks the exact parameters for each destination; the open proof stays in the fragment and is navigation-independent.
5. **PWA.** The push payload `url` is `/iphone-pwa/course?tab=mashq` for review, otherwise the existing `/iphone-pwa/course?notice=1`. The service worker opens a payload URL only if it is one of these two exact same-origin paths; anything else falls back to the existing target. A device still on the old worker opens the old target until the worker updates.
6. **Android capability.** `AndroidStudyClaim.practice_target` (optional boolean; old APKs omit it). `smart_study_content(..., allow_review=False)` never chooses `review`, and a stored `review` key on such a device renders the default text. The new APK routes `situation == "review"` with usable server copy to `AppDestination.Practice()`; anything else keeps the current lesson.
7. **Copy.** Six variants per language, `{words}` only (plus no `{lesson}`), RU phrased without a plural-dependent noun after the number, titles ≤ 60 and bodies ≤ 160 characters, unique per language; catalog tests extended to allow `{words}` for `review` keys only.

## Risks / Trade-offs

- [Practice may be limited for Free accounts] → reminders go out on days without verified study, so the daily practice quota is normally unused; noted for the owner's acceptance check.
- [Old PWA service worker] → opens the inbox target until it updates; no wrong destination, only the old one.
- [Client-graded practice] → outcome counting is unchanged and already documented as partial.

## Migration Plan

No schema change (`content_key` is `VARCHAR(48)`). Server first; the Android build follows on owner request.
