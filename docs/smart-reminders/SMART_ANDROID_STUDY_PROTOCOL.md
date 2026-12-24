# Android selected-study protocol v1

Execution evidence is in the [Master Plan](SMART_REMINDER_MASTER_PLAN.md).

> **D43 (2026-12-24, closed by default).** For opened accounts a phone may also
> claim a job that names it under a reviewed Telegram or PWA owner, with its own
> fresh report. After 15 minutes without a claim (5 before midnight), or after
> `client_declined_before_post`, the job passes to Telegram: a later `due`
> answers `android_no_due_job`, a later claim gets 404, and a repeated receipt
> still gets its first answer. The wire format is unchanged. See
> `SMART_REMINDER_PLATFORM_CHOICE.md`.

> **Delivery fix (2026-12-14, ALR-14 b, `openspec/changes/smart-reminder-android-delivery`).**
> Production had never issued an Android Smart grant: the capability report
> expired with the 15-minute access token, and the review and the planned job
> were capped by it, while the phone reports and claims once an hour. A report
> now needs a valid bearer but lives 36 hours (never past the device session);
> `fresh` turns false at 20 hours so an active phone re-reports first. The
> runtime sends the `smart_study_reminder` hint when a job is due (kill switch
> `SMART_REMINDER_ANDROID_WAKE_ENABLED`). A working Telegram path stays the
> account owner, and phones are destinations only for a native (`held`) owner.
> All claim checks below are unchanged.

> **Phone clock fix (2026-12-24, ALR-14 d, same OpenSpec change).** The phone
> compared the grant with its own wall clock. One second behind the server made
> the grant look issued in the future; the phone declined it and the day closed
> without a reminder. The wall clock no longer takes part anywhere on this path:
> the deadline is the time since boot (`age < ttl`), the local day is
> `issued_at + age` in the grant's zone, and the day a request reserves is the
> server's own (`local_day`, now also in the `due` answer; without it the grant
> brings the day). One grant, one reminder and every other check are unchanged.
> The learner's zone (`LearnerZone`, usually the phone's own) must still have the
> grant's time on the clock; its name may differ (Tashkent, Dushanbe, `Etc/GMT-5`).
>
> The same day a second cause was found: the grant's times were written with
> `+00:00`, which `Instant.parse` reads only since Java 12 (Android 14). Android
> 8–13 refused **every** grant, whatever their clock (checked on Java 11). The
> server now writes `Z`, which also repairs the apps already installed, and the
> app reads both forms.

> **Current production status (2026-11-05, Master Plan §17.96–§17.99).** The
> production runtime wires the real admission reader and delivery factory, and
> its automatic admission calls `review_android`/`refresh` for accounts whose
> current device has Android consent and a fresh Smart capability. The review
> inventory digest now binds stable facts only (devices with release, sessions,
> Smart protocol/autonomous flag, study flag); capability generation and
> timestamps are excluded because the claim itself checks them, so a routine
> capability report no longer invalidates a review. Native authority still
> requires a fresh capability. Text below records the original dormant
> protocol and its unchanged guards.
This is P4 task 5.1b's dormant backend protocol. The real router constructs a
disabled service. No production job producer, Android admission reader,
authoritative complete-learning reader or enabled delivery factory is wired.
Positive capability, an environment switch, client fields or a pending job
alone cannot activate it. Android trigger integration is implemented within
task 5.2's synthetic/isolated acceptance boundary; signed,
mixed-build, actual fencing and canary acceptance remain tasks 5.3–5.4.

The internal opt-in account planner can bind a reviewed pending destination
using the same admission and fresh-policy checks as claim. It is unregistered
in production and creates no grant/attempt or client authentication. See
[destination contract](SMART_REMINDER_DESTINATION.md) and Master Plan §17.77.

## Android migration observation and triggers

GET `/api/v3/android/smart-reminder/mode` uses the same native authentication,
User-first rechecks and no-store response. It creates nothing and returns only
`ok=true`, integer `version=1`, `dispatch_allowed=false` and a Boolean
`server_claim_required`. An existing sticky routing row or this device's
recorded autonomous-disable observation makes it true, even after observation
expiry. It is neither consent, a cohort attestation nor posting authority.

The client persists true in WidgetStore's current link epoch before reporting
its autonomous sender disabled. False/missing/expired answers cannot undo that
local latch. Unknown mode fails closed; a fresh explicit false allows the old
non-migrated path. Logout/relink clears local account state and requires a new
live observation. A call already beyond its legacy veto still needs actual
hold/drain review; this is not a physical recall guarantee.

New data-only FCM hints use `kind=smart_study_reminder`, `version="1"`, a
canonical lowercase UUID `job_id` and ISO `local_day`. The handler enqueues
unique network-constrained WorkManager work; it does not perform posting IO
inside the FCM callback. Periodic and hinted workers share one bridge and the
same server due/claim identity. A hint cannot select a different due job;
old-day, malformed and legacy study hints never trigger a new Smart job.
Cancel removes both periodic and pending hinted work. Payment/account/update
notice routing is independent.

A per-link durable journal reserves the request before HTTP and records a
possible unknown outcome before OS IO. The current auth generation, epoch,
local OFF, observed completed goal, OS study permission, strict version/types,
job/fence/target binding, server day/zone and the elapsed-time deadline are
rechecked before notify. A persisted grant is historical evidence and cannot
be replayed. Lost responses, crashes, notify exceptions and receipt failures
never restore the request/day or create another posting attempt. Receipts use
one immutable ID/outcome and retry under the original current link/session,
including after OFF/permission loss. Local logout/relink clears this private
journal; remote deletion follows ordinary auth/session cleanup and cannot
physically erase an offline device. Automatic authority-evidence pruning
remains unspecified.

The native transport explicitly serializes required default fields and rejects
quoted Boolean/integer authority fields. Existing canonical notification copy
and fresh-access open behavior are reused. The adapter makes no claim of
shown/read/learning, actual provider delivery or two-device installed acceptance.

## Shared rule time

Queue reservation/fresh checks and Android/Telegram cadence/final checks use
the same explicitly approved D16–D18 personal-time calibration as the passive
widget. The shared reader adds recent 30-calendar-day history and, only when
needed, the approved 90-day extension; it does not shorten requested cadence
history, change ledger/complete-learning boundaries or override manual time.
Existing verified pre-Smart history contributes immediately. Saved time remains
the fallback for sparse/limited evidence.

A newly different personal time never moves an existing frozen job: the current
clock/target/day context guard cancels unattempted mismatches while preserving
unique day ownership. Original issued/uncertain attempts and historical receipts
retain their original behavior. Wire versions, cadence calibration, cohort
admission, factories and default-disabled production behavior are unchanged.

## Authentication and admission

The existing `smart_study` notification-template enabled flag is a shared
Admin permission veto for Android and Telegram. A fresh read in common policy
validation and a final Android read before issuance cancel new authority with
`admin_study_disabled` when OFF. A missing template retains the existing enabled
default. ON removes this veto only: dispatch factories, consent, admission,
coverage and all other guards remain required. Already issued/externalized
attempts cannot be recalled; their original receipts remain accepted and their
day/attempt evidence cannot be replayed or refunded.

Every route requires the existing Android native bearer. Cookie, query/body
identity, Telegram proof, Desktop sessions and duplicate/mixed proof are
refused. User-first locking rechecks current account/status/submitted deletion,
session/device ownership and revocation/expiry. Responses use `no-store` and
`no-referrer`; failures expose stable codes, not credentials or SQL.

Issuance requires all of the following:

- Current explicit device study consent and no account OFF/manual other-channel
  choice; fresh supported capability with autonomous posting disabled and
  study OS permission allowed. Account-notice permission is independent.
- An already reserved pending job selecting exactly this canonical account
  and device, current policy version, preference revision/grant epoch and frozen
  IANA day/window/course/accessible continuation target.
- Sticky routing quarantine (`held`) followed by a separately privileged
  `AndroidAdmission` for this job/device/session and held generation. The hold
  itself grants nothing. Review binds the current bounded inventory digest,
  explicit drain/outcome/other-sender fencing evidence and validity. New device,
  session, release or Smart protocol/autonomous drift invalidates the old review
  (a routine capability report with a new generation/timestamp does not).
  A second hold changes generation and revokes the previous proof. No HTTP
  caller can submit these attestations; the production reader is absent.
- Fresh D1/holdout, goal/access/quiet/pause/course/time and cadence checks plus
  trusted complete learning coverage. Existing best-effort history cannot
  prove no learning. Known overlapping legacy Telegram/Android contact vetoes
  issuance. Unknown old/offline installations still require external fencing.

## Persisted native review source

The existing privileged routing service accepts a currently owned native actor
for `hold`, including accounts with no Telegram identity. A distinct account-wide
native hash in the existing binding column keeps this review separate from
Telegram activation. Hold increments generation, clears proof and invalidates
unattempted work while preserving original externalized/day/receipt facts.

`review_android` requires the existing typed `RoutingReview` with all three
explicit external fencing attestations, exact held generation/revision/epoch,
unchanged inventory and a finite valid window within capability coverage. It
leaves the account held. An exact current retry does no rewrite; differing
reviewed evidence needs another hold. These helpers have no learner/HTTP/admin UI
entry and require trusted operator authorization before invocation. They do not
perform or infer the actual external review.

`read_android_admission(session, actor, job_id, now, history_window=...)` is a
read-only dependency that may be explicitly supplied to the existing runtime and
native factory. It accepts only that persisted native-reviewed binding and an
owned unselected/unleased/unattempted shadow or matching selected pending native
job. Current consent/manual/OFF, revision/epoch, owned active session, protocol
capability and unchanged inventory are rechecked. Its deadline is capped by
review, inventory, capability, session, job and frozen day. A positive explicit
history window is required. No autoflush, commit, proof creation, token-value
selection, new attempt/grant, Telegram identity or provider IO follows.

The returned admission reflects the persisted privileged attestation; it is not
a client proof or posting grant. Original native authentication, final policy and
commit-before-response issuance remain mandatory. Production does not register
this reader automatically. Authoritative learning coverage, approved calibration
and actual fencing/canary acceptance remain separate. Rollback removes the
callback or creates a new hold, preserving historical receipts/uncertain intent.

## Routes

### GET `/api/v3/android/smart-reminder/due`

No query parameters. Returns at most one selected pending job with its
`job_id`, `preference_revision`, `grant_epoch` and `capability_generation`.
It is read-only and always has `dispatch_allowed=false`. A due candidate
requires a fresh claim; its existence is no permission to post. The actual
default router returns `android_dispatch_disabled` with no job/grant.

### POST `/api/v3/android/smart-reminder/jobs/{job_id}/claim`

Strict JSON, at most 4096 bytes, no duplicate or extra keys:

| Field | Requirement |
| --- | --- |
| `version` | Integer 1; JSON boolean/string is refused. |
| `request_id` | Lowercase canonical UUID, persisted for this operation. |
| `local_epoch` | Lowercase UUID from the current local account link; response fence, not server authentication. |
| `capability_generation` | Current own-device observation generation. |
| `preference_revision`, `grant_epoch` | The selected server job's fences, rechecked against current authority. |

After all guards, the caller-owned transaction creates one grant tombstone and
one `in_flight` study attempt, then commits before the HTTP response can reach
the client. Grant binds job/attempt/owner/device/session/local epoch, request,
capability/cohort generation, policy, revision/epoch and evidence hash. Deadline
is the minimum of job/auth/session/capability/all-present-fence/review validity
and known quiet/day boundaries. SQL waiting past expiry withholds the response
grant and retains a cancelled-attempt tombstone. No arbitrary product TTL is
introduced. Client code must independently reject an expired response.

Only that first response can contain `dispatch_allowed=true`, opaque `grant_id`,
issue/expiry times and minimal current course/target/day facts. There are no
private lesson contents, credentials, access tickets or embedded authorized
lesson URLs. Every open uses the ordinary fresh-auth/access destination.

Exact or changed-request repeats never return posting authority again, even
after expiry or a lost response. One unique job grant and account/request
uniqueness backstop User-first serialization. A client must persist its local
day/epoch guard, verify current OS permission/account epoch and expiry just
before notify, and never start an autonomous fallback after offline/error.
FCM is a job hint, not authority; wake-only hint telemetry must not pre-create a
study posting attempt or reuse the legacy `last_study_push_day` as new display
proof. Both FCM and WorkManager participate in the same claim in task 5.2.

### POST `/api/v3/android/smart-reminder/jobs/{job_id}/receipt`

Strict JSON fields: integer `version=1`, UUID `grant_id`, UUID `receipt_id`,
original `local_epoch` and one `outcome`:

| Client outcome | Stored attempt truth |
| --- | --- |
| `client_declined_before_post` | `confirmed_not_displayed`, explicitly an authenticated client's pre-OS declaration. |
| `client_posted_unverified` | Notification call reported; display/read is unverified. |
| `client_outcome_unknown` | Unknown; no alternate or retry authority follows. |

The same original native session/device/epoch must own the issued grant. The
first receipt is immutable. Exact retries acknowledge it; another receipt ID
or outcome returns `409 android_receipt_conflict`. Client `verified_shown`, read
and learning outcomes are rejected. No course/XP writes or notification inbox
record are created by these receipts.

An expired grant, master OFF or disabled dispatcher may still record a fresh
authenticated historical receipt, without renewing authority. Revoked/expired
native sessions and blocked/deletion accounts remain refused. Device/session
cleanup retains the issuance tombstone with nullable FKs; it cannot restore a
posting grant. Posted/unknown outcomes close the job as `unknown`; a reported
pre-post decline closes it as `cancelled`. All retain account-day ownership.

## Storage, rollout and limits

`0136_smart_android_grants` adds the User/job/attempt-owned grant table with
unique job/attempt and account/request constraints. Canonical account purge
explicitly deletes its grants before attempts/jobs, even without FK cascades;
other accounts retain their outcomes. Populated downgrade refuses removal. The empty-QA initializer registers the
model but defers its DDL to the actual migration. Apply the migration before
installing any reviewed enabling factory. Do not run the initializer on an
existing DB or treat local migration tests as a staging backup/restore drill.

Rollback disables admission/dispatch while preserving schema, issuance,
outcomes and P1 OFF/revision/epoch guards. Optional P6 source capture runs only
after the successful claim/receipt HTTP body is sent and the source transaction
closes; it never changes posting authority or client receipt meaning. See
`SMART_REMINDER_ANALYSIS.md` for the default-OFF gate, failure isolation and
incomplete observational coverage. D21 analysis-detail cleanup does not
silently delete authority/dedup evidence. A claim loss/timeout/unknown receipt
does not allow another device or Telegram attempt. Controlled same-job
fallback is not implemented here; task 5.4 must separately prove any extension
revokes the old authority and cannot replay a late original hint.

No atomic transaction spans the server, network and Android notification OS
call. An already authorized in-flight client cannot be physically recalled by
a later OFF/hold. Provider acceptance or a successful notify call proves no
display/read/learning. Real signed builds, two devices, offline client behavior,
legacy-client fencing, provider delivery and monitored rollout remain open.

## Repeatable two-device QA acceptance

`tests/e2e/smart_android_two_device.py` drives only two explicitly named
`Codex_Smart_Mixed_` emulators containing the separate `.qa` app/test package.
It requires an owned disposable loopback `smart_reminder_qa` PostgreSQL DSN,
an ephemeral loopback SAN certificate/key and an outside-Git output folder.
It starts a loopback-only TLS FastAPI router with the existing synthetic native
SQL fixtures and explicit test-only delivery factory. Real production remains
disabled. No endpoint/fixture reads real accounts or real provider credentials.

The driver writes synthetic bearer input into the private QA app cache through
`run-as`, removes it after each test, counts HTTP paths without logging proof,
and checks committed grants/attempts/outcomes. `SmartStudyTwoDeviceTest` pins
only that fixture certificate, keeps hostname validation and the normal origin
guard, and uses no global TLS or production auth bypass. Real API/native auth,
Retrofit scalar decoding, PostgreSQL and Android durable/OS boundaries run.

One compatible Direct QA and one Play QA installation share a canonical
synthetic account: only the selected installation can claim/post/receipt.
A second scenario leaves the other synthetic inventory record without trusted
capability and requires zero new authority/notify. This negative inventory
case does not execute or attest a real historical APK/account. Separate signed
artifact/cold-start evidence likewise does not prove an authenticated signed
study flow. See Master Plan §17.53; parent 5.3 and canary remain open.
