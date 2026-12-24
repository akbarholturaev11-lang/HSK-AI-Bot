## ADDED Requirements

### Requirement: Android Smart authority outlives the access token

A phone's capability report SHALL remain valid for 36 hours, never past its device session, and the API SHALL ask the phone for a new report once a report is 20 hours old. Admission review, planning and claim SHALL use this validity, not the 15-minute access token.

#### Scenario: Claim on the next hourly run

- **WHEN** a held Android-only learner's phone reports under a 15-minute access token, the account is reviewed and today's job is planned, and the phone claims 30 minutes later with a refreshed token
- **THEN** the claim issues a posting grant

#### Scenario: Old report

- **WHEN** a report is more than 20 hours old but less than 36 hours
- **THEN** the API returns `fresh=false` and the server still accepts the report until 36 hours

### Requirement: Due Android jobs wake their phone

When an Android Smart job is due and unclaimed, the runtime SHALL send one data-only FCM hint `smart_study_reminder` with `version=1`, the job id and the local day to the selected phone. A failed send SHALL be retried on the next tick, and a claimed job SHALL never be hinted again. The hint SHALL grant nothing by itself.

#### Scenario: Reminder at the planned time

- **WHEN** the job's scheduled time passes and the job is still pending
- **THEN** the phone receives one hint and claims through the existing bridge

#### Scenario: Kill switch

- **WHEN** `SMART_REMINDER_ANDROID_WAKE_ENABLED` is not exactly true
- **THEN** no hint is sent and the phone claims on its periodic run

### Requirement: The phone's wall clock does not decide a reminder

The phone SHALL judge a live grant without its wall clock. The deadline SHALL be measured by the time since boot from before the claim request, and the local day SHALL be the server's issue time carried on by that measure, in the grant's time zone. The day reserved before the claim SHALL come from the server: from the `due` answer, or from the grant when the answer has none. One grant SHALL still give at most one reminder, and one local day at most one reminder.

#### Scenario: Clock behind the server

- **WHEN** the phone's clock is one second or twenty minutes behind the server and a due job is claimed
- **THEN** the reminder is shown

#### Scenario: Clock ahead of the server

- **WHEN** the phone's clock is twenty minutes or a whole day ahead of the server
- **THEN** the reminder is shown, once

#### Scenario: Late answer

- **WHEN** more time since boot has passed than the grant's lifetime, or the learner's midnight has come by the server's time
- **THEN** no reminder is shown and the phone reports `client_declined_before_post`

### Requirement: Every supported Android version reads the grant's times

The server SHALL write a grant's times in UTC with a `Z` suffix, and the app SHALL also read an explicit offset.

#### Scenario: Android 8 to 13

- **WHEN** a phone whose `Instant.parse` refuses `+00:00` receives a grant
- **THEN** it reads the times and shows the reminder
