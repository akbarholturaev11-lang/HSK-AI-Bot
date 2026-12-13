# Spec Delta

## Purpose

Keep bounded, privacy-safe evidence of every graded word spaced-repetition review, so recall at each interval can be measured and the schedule can later be calibrated from facts rather than assumptions.

## ADDED Requirements

### Requirement: Graded SRS reviews leave bounded evidence

Every graded word review that changes the spaced-repetition schedule SHALL add its outcome to a per-learner daily aggregate keyed by the learner's local review day, skill, grading source, box before the review and review timing. The aggregate SHALL hold only counts, never a word, answer, question or device identifier.

#### Scenario: Timing buckets

- **WHEN** a review is recorded
- **THEN** its timing is `new` without a prior schedule for that word and skill, `early` before the due day, `due` at 0–1 local days overdue, `late` at 2–6 days and `break` at 7 or more days

#### Scenario: A due review is recorded with its interval

- **WHEN** a learner answers a word that sat in box 2 and came due today correctly in a recognition practice drill
- **THEN** the learner's aggregate for today, `recognition`, `practice`, box 2, `due` gains one correct answer, and the word's schedule advances exactly as before this change

#### Scenario: The same review sent twice in one request counts once

- **WHEN** one request reports the same word twice with different outcomes
- **THEN** one review is recorded, with the wrong outcome, matching the existing schedule rule

#### Scenario: Words outside the course vocabulary are ignored

- **WHEN** a request reports a word the server vocabulary does not know
- **THEN** no schedule and no evidence are written for it

### Requirement: Evidence never changes or blocks learning

Writing evidence SHALL NOT change the review's schedule, the practice result, XP, streak, progress, mistakes, access or payments. A failure to write evidence SHALL leave the schedule write and the rest of the request intact and SHALL be reported to monitoring without private content.

#### Scenario: Evidence storage fails

- **WHEN** the evidence write fails inside a graded practice report
- **THEN** the schedule is still saved, the learner receives the same response as without this change, and monitoring receives a `lessons/server_exception` report for the evidence site with no word, answer or token

### Requirement: Grading provenance is explicit

Each evidence row SHALL carry the grading source of its writer: `practice` (client-graded drills), `voice` (server pronunciation scoring), `mistake_review` (server-verified mistake closure), `learning_loop` (server-graded Learning Loop answer) or `unspecified` for a writer that does not declare one. Every production writer SHALL declare its source.

#### Scenario: A server-graded Learning Loop answer

- **WHEN** an unaided Learning Loop recognition answer schedules a word
- **THEN** its evidence carries source `learning_loop`, separable from client-graded practice

### Requirement: Evidence is bounded and removable

Evidence SHALL be kept for 90 days after its review day and then removed by the existing hourly retention loop in bounded batches. Deleting an account SHALL delete its evidence. Rows per learner per day SHALL be bounded by the number of distinct (skill, source, box, timing) buckets, independent of how many reviews the learner makes.

#### Scenario: Old evidence expires

- **WHEN** the hourly retention pass runs and evidence older than 90 days exists
- **THEN** at most a bounded number of the oldest days are removed in that pass, and a failure is reported without blocking the other retention cleanups

### Requirement: Knowledge Retention in Admin Course analytics

The Admin PWA Course analytics (Overall filter) SHALL show Knowledge Retention for the selected period, computed from the evidence only with grouped aggregates and no learner identity. Its headline SHALL be the recall rate at on-time scheduled reviews (box 1 or higher, timing `due`). A count of zero SHALL show no percentage.

#### Scenario: Evidence exists for the period

- **WHEN** the owner opens Course analytics for 30 days and learners reviewed due words in that period
- **THEN** the panel shows on-time recall overall and per interval (1, 3, 7, 21 days) with review and learner counts, a learner-weighted mean over learners with at least five on-time reviews, recall after a late return (`late` and `break`), first-attempt accuracy on new words, the share of early reviews among reviews of known words, on-time recall per grading source marked client- or server-graded, and the first day with evidence

#### Scenario: No evidence yet

- **WHEN** no evidence exists in the period
- **THEN** the metric reports no data instead of zero percent

### Requirement: Knowledge Retention is Overall-only

Platform filters SHALL report Knowledge Retention as not instrumented, because the evidence has no trusted platform dimension.

#### Scenario: Platform filter

- **WHEN** the owner selects the Android, Telegram or iPhone PWA filter
- **THEN** Knowledge Retention is shown as not instrumented for that platform
