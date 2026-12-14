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
