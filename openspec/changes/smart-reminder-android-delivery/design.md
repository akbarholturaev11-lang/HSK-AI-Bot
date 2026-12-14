# Design

## Context

- `SmartReminderCapabilityService.patch` stored `expires_at = min(access token expiry, session expiry)`, i.e. about 15 minutes (`DESKTOP_AUTH_ACCESS_TTL_SECONDS=900`).
- Rollout admission (`_facts`, `native=True`) needs every active Android device's report to be live, and `_review` caps `verified_until` at the earliest report expiry.
- The runtime plans only accounts with a live review, and a planned job expires at `min(day end, verified_until)`.
- The phone (`SmartStudyBridge`) reports when the server says the report is not `fresh`, then calls `due` and `claim` in the same run; WorkManager runs it about once an hour. The server never sent the `smart_study_reminder` FCM hint.
- Result in production: reviews lived at most 15 minutes, jobs expired with them, and the next phone run found no live review or job.

## Decisions

1. **Capability lifetime is the observation, not the bearer.** `OBSERVATION_LIFETIME = 36 h`, bounded by the device session; a write still needs a valid bearer. The facts it carries (protocol, server-only study mode, OS permission) do not change with token refresh, and a permission change is reported on the phone's next run because the bridge compares the stored permission with the OS. Logout or revocation ends the session and so every admission and claim. The posting grant itself stays bounded by the request's bearer.
2. **`fresh` means "report again soon".** The API returns `fresh=false` once a report is `OBSERVATION_REFRESH_AFTER = 20 h` old, while the server keeps using it until 36 h. An active phone refreshes daily and the review is refreshed by the next admission pass (`capped` → `refresh`), so authority never lapses between runs. Server-side checks use the real expiry only.
3. **Wake hint from the runtime, once per due job.** Each runtime tick (60 s) selects up to 32 pending Android jobs whose scheduled time has passed, joins the selected device's FCM token, and sends a HIGH-priority data-only hint with TTL up to 30 minutes. Successful sends are remembered in memory for a day; a failed send is retried on the next tick. A restart can repeat a hint; the claim stays single-use per job. The query uses `ix_smart_job_due`.
4. **Kill switch.** `SMART_REMINDER_ANDROID_WAKE_ENABLED`, default on in production settings, read exactly as `True`.
5. **Telegram keeps a working path.** Admission tried the native path before Telegram. With 15-minute reports that path was practically never available, so every account with Telegram was owned by Telegram. With 36-hour reports, the old order would re-hold and move these accounts to Android without any owner decision. D06 chooses by learning activity and delivery reliability, and Telegram has proven provider acceptance here. So a working Telegram path now comes first. The native path serves Android-only accounts and an explicit Android lock, where `telegram_ok` is already false.
6. **Phones are destinations only for a native owner.** The destination ranking prefers a phone (it has a last-active time, Telegram has none). A Telegram- or PWA-owned account cannot pass the native admission, so its day would stay unplanned. `select(..., native_owner=False)` drops phones for those accounts.

## Risks / Trade-offs

- [A phone loses notification permission between reports] → it reports on its next run (permission mismatch triggers an observation); a claim before that is posted by a phone that checks OS permission itself before notify and receipts `client_declined_before_post`.
- [A phone stops running for more than 36 h] → its report expires; the review lapses and planning stops, as before.
- [Wake hint reaches an old APK] → versions without the handler ignore unknown kinds.

## Migration Plan

No schema change. Existing 15-minute reports expire naturally; the next phone run writes a 36-hour report. Rollback as in the proposal.
