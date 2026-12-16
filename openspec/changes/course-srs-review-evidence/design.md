# Design

## Context

- The single schedule rule is `schedule_box()` in `app/services/course_word_mastery_service.py`; `CourseWordMasteryService.apply_results()` is the only writer of `course_word_mastery` rows (`_schedule()` overwrites box, due date, counters and `last_result_at`). `record_drill()` wraps it with the learner's timezone.
- Writers on the baseline (`03f4377e5`): Telegram/PWA practice report (`app/api/miniapp_practice.py`, client-graded recognition/pronunciation drills), Android practice (`app/api/android_features.py`), voice pronunciation scoring (`app/services/voice_practice_service.py`), mistake-review closure hand-off (`app/services/course_mistake_service.py`, in a savepoint) and Learning Loop unaided recognition answers (`app/services/course_knowledge_collection_service.py`, in a savepoint).
- The adaptive in-lesson review (`course_adaptive_lesson_service.py`) uses `schedule_box()` on its own mistake-target state, not on `course_word_mastery`; it is out of scope.
- Production Postgres headroom is unverified and was close to full on the last record (catalog, operational risk).

## Goals / Non-Goals

**Goals:** capture every graded SRS review outcome with its interval context and grading source at bounded storage cost; expose Knowledge Retention in the existing Admin Course analytics.

**Non-Goals:** changing intervals, the lapse rule, practice selection or anything learners see; per-word review histories for FSRS fitting; per-platform attribution; the adaptive review's own state; the Learning Loop experiment's probe report.

## Decisions

1. **Daily per-learner aggregate, not raw rows.** Table `course_word_review_daily`, primary key `(review_day, user_id, skill, source, box_before, timing)`, columns `correct_count`, `wrong_count`. Rows per learner per day are bounded by bucket cardinality (2 skills × 5 sources × 5 boxes × 5 timings, in practice a handful), and stay per learner, so a learner-weighted mean is possible and heavy users cannot dominate silently. *Alternatives:* raw per-review rows (enable FSRS fitting but grow with review volume on an almost full volume); a global daily counter (no per-learner weighting, every review would update the same few rows, a cross-learner hot spot).
2. **Primary key leads with `review_day`.** Retention purge and the Admin reader filter by day, so the key serves both without another index. Account deletion cascades through the `user_id` foreign key without an index of its own; it is a rare, single-account operator action on a 90-day table. *Alternative:* an extra `user_id` index (doubles index storage for a rare path).
3. **Timing from local days, same as the schedule.** `new` when no schedule existed; otherwise `overdue = today − due_on` in the learner's local days: `< 0` early, `0–1` due, `2–6` late, `≥ 7` break. `box_before` is the box before the update (0 for `new`). Recall after a full interval is `box_before ≥ 1` with timing `due`; `box_before = 0` with `due` is a same-day relearning step, not retention.
4. **Written in `apply_results()` after the schedule flush, inside a savepoint.** Buckets are counted in memory from the merged results (one outcome per word, wrong wins, unknown words skipped — the existing rules). One multi-row upsert with rows sorted by key (`ON CONFLICT DO UPDATE` adding counts), so concurrent reports of the same learner cannot deadlock on these rows. A savepoint failure rolls back only the evidence; the method's return value and the schedule are unchanged; the failure is logged without content and reported as `lessons/server_exception` at the new integration site `srs_review_evidence`. Sessions without savepoint support (unit doubles) skip evidence.
5. **Provenance is a keyword argument.** `apply_results(..., source=...)` and `record_drill(..., source=...)` default to `unspecified`; each production caller passes its source. A source guard test fails if a production caller omits it.
6. **Retention reuses the hourly loop in `app/main.py`.** `cleanup_review_evidence_retention()` deletes the oldest expired days (at most three days per pass) in its own transaction; failure is logged and reported at `srs_review_evidence` and does not stop other cleanups.
7. **Reader in the existing Course section.** `knowledge_retention(db, since, now)` in `app/admin_api/pwa_analytics_learning.py`: one grouped query over the window (`source, box_before, timing` sums), one query of distinct learners (all, on-time, per interval, with `FILTER`), one per-learner subquery for the learner-weighted mean (at least five on-time reviews), and the first retained day of the whole table (`min(review_day)` on the key), so a long window shows how much history exists. Day bounds use the UTC date of the Admin window (`since` date to `now` date), a ±1-day approximation against local review days, stated in the panel note. Registry entry: Course, Overall filter only; platforms `not_instrumented`.

## Risks / Trade-offs

- [Practice outcomes are client-graded] → source is stored and shown separately; server-graded sources are labelled.
- [Review-weighted rates favour heavy users] → learner-weighted mean shown beside it.
- [Selection bias: only learners who practise produce evidence] → panel shows the learner count; no claim beyond reviewed words.
- [Adaptive in-lesson review (UIUX-007) keeps its own state on `course_mistake_targets` and does not call `apply_results()`] → its reviews are not in this evidence; it is flag-off in production. Measuring it is a separate decision, not part of ALR-01.
- [Storage on an almost full volume] → bounded rows, 90-day retention, no raw rows; owner verifies volume (ALR-00).
- [Hot rows] → per-learner keys; sorted upsert.

## Migration Plan

Migration `0166_course_word_review_daily` creates the table (no backfill: past reviews were never recorded). The standalone QA initializer pins the new head and defers the table to its migration. Downgrade drops the table after refusing if it holds rows, like other evidence tables, unless the operator empties it first. Rollback of the code alone stops writes; the reader then shows no new data.
