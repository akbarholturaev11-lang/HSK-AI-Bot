# Tasks

Implements D34/D38 for Android (catalog ALR-14 b, NXT-016). Found by a read-only production check on 2026-12-14. A checkbox records verified local evidence only.

## 1. Implementation

- [x] 1.1 Capability report lives 36 h (session-bounded), `fresh=false` after 20 h; tests.
  Evidence (2026-12-14): `tests/test_smart_reminder_capabilities.py` — `test_observation_outlives_the_access_token_but_never_the_session` (expiry = observation + 36 h, later than the bearer, shortened by a shorter session) and `test_an_old_report_asks_for_a_new_one_while_its_authority_lasts`.
- [x] 1.2 End-to-end timing: report under a 15-minute token → automatic review → plan → claim 30 minutes later.
  Evidence: `tests/test_smart_reminder_observed_rules.py::NativeChecks::test_report_under_a_15_minute_token_still_yields_a_claim_half_an_hour_later` (real capability endpoint, production rules runtime with admission, real claim). On `origin/main` the review ends with the token (15 minutes) and the test fails.
- [x] 1.3 Runtime FCM hint for due Android jobs, kill switch; tests.
  Evidence: `NativeChecks::test_due_android_job_wakes_its_phone_once_and_never_after_the_claim` (not before due, retry after a refused send, exact payload and TTL, once per job, kill switch, no hint after the claim) and `StartupTests` (wired in the production runtime, off unless exactly true).

- [x] 1.4 Telegram keeps a working path; phones are destinations only for a native owner.
  Evidence: `tests/test_smart_reminder_rollout.py::AdmissionChecks::test_telegram_owner_with_a_reporting_phone_is_still_served_on_telegram` (phone with consent, FCM token and a 36-hour report; production-like runtime with the native admission reader): the owner stays Telegram and one Telegram message is sent. Without the destination rule the day ends `personal_time_passed`.
- [x] 1.5 The phone's wall clock takes no part in accepting a grant (2026-12-24, ALR-14 d).
  Evidence: `SmartStudyBridgeTest` — `a phone clock wrong by any amount still shows the reminder` (0 s to 400 days, both ways; the test machine's own clock plays the phone), the deadline to the millisecond, the learner's midnight, a zone changed while waiting, and a server without `local_day`. `tests/test_smart_reminder_android.py` checks `local_day` in the `due` answer.
- [x] 1.6 The grant's times are written with `Z` and read in both forms: Android 8–13 refused `+00:00` (2026-12-24).
  Evidence: the parse was run on Java 11 (refused) and Java 21 (read); `test_due_is_non_persisting_and_claim_commits_once_before_response` pins the wire form, `SmartStudyBridgeTest` the reading.

## 2. Acceptance

- [ ] 2.1 Smart suites on SQLite and PostgreSQL, coverage checker, OpenSpec strict validation.
- [ ] 2.2 Pull request with required CI green.
- [ ] 2.3 After deployment (read-only): Android Smart jobs, grants and `client_posted_unverified` receipts appear for held Android accounts.
- [ ] 2.4 Owner check on a real Android phone (held account): the reminder arrives at the personal time.
- [ ] 2.5 The same on a phone whose clock is set one and twenty minutes behind and ahead.
