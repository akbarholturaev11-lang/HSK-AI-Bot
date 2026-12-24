# Shared passive widget context, versions 1 and 2

Canonical scope/progress: [Master Plan](SMART_REMINDER_MASTER_PLAN.md), D15 and
latest checkpoint. This document defines the wire and cache contract, not a
second progress ledger. The pure implementation is
`app/services/smart_widget_context.py`; authenticated source reads are in
`smart_widget_context_service.py`. The Android passive renderer/store adapter is task 5.5; task 5.6
separately validates launcher/installed lifecycle. iOS and paired macOS/Windows hosts remain later adapters.

## Authenticated optional map field

Existing Android bearer-authenticated `GET /api/v3/android/course/map` accepts
the optional pair `widget_context_version=1` (unchanged legacy shape) or
`widget_context_version=2` (current Android adapter) and
`widget_context_epoch=<canonical UUID for the current local link>`.
Existing `tz` remains the bounded coarse course offset; it does not choose an
IANA zone. No pair means the original map contract and no new Smart reads.
The response adds `widget_context` only for an explicit supported request.
Existing map/goal/display-XP/notification fields remain unchanged.

The opt-in request allows only these three query keys. Missing, unsupported,
malformed or duplicate protocol fields, duplicate `tz`/Authorization and mixed
Telegram proof return `422 widget_context_request_invalid`. A cookie or query
owner is never authentication. Real native bearer auth is required; the first
bridge requires an Android device. macOS/Windows routes and consent are not
expanded. Future authenticated adapters reuse the pure contract with their
own verified platform bridge, without an independent habit model.

Fresh canonical ownership, session/device expiry/revocation, account state and
submitted deletion are checked using P1 before normal map work and again for
projection. Existing P1 `smart_*` refusal codes/statuses remain applicable.
A changed course returns `409 course_context_changed`; a proof expiring during
validation returns `401 widget_auth_expired`. Responses are `Cache-Control:
no-store`; existing normal map initialization/writes are unchanged. The added
projection itself performs no writes, autoflush, commit, migration, event,
consent import, study reservation or provider call.

## Envelope and minimal cache allowlist

`WidgetContext` is the strict, immutable v1 schema; `WidgetContextV2` explicitly
extends it. Adapters do not copy the entire course map into widget storage.

| Fields | Meaning |
|---|---|
| `version=1` / `2`, matching `policy_version=smart-widget-context-v1` / `smart-widget-context-v2` | Explicit contract/semantic version. Unknown or mismatched versions require neutral rendering. Version 1 never adds the version-2 field. |
| `binding`, `request_epoch` | Opaque SHA-256 correlation of the verified canonical owner/device/session and the captured per-link UUID. Neither authorizes an operation. No raw owner/session/device ID is stored. |
| `revision`, `generated_at`, `valid_until` | Current preference revision and aware UTC validity window; equality with expiry is expired. |
| `level`, `track`, `local_day`, `timezone_name` | Canonical content level/track and authoritative IANA day/zone. Missing zone gives NULL day/zone and neutral daily state; no offset-to-zone guess. |
| `completed_parts`, `total_parts` | Fresh matching-course progress; NULL when inconsistent. |
| `verified_today_xp`, `goal_xp`, `goal_state`, `plan_completed` | Corroborated learning XP, existing goal and stored-plan result. Unknown/mismatched day cannot assert completion. `not_proven` is not proof of no study; verified XP can undercount legacy activity. |
| `time_local`, `time_source`, `time_reason`, `calibration_version` | Shared policy time and source (`manual`, `saved`, `habit`, `unknown`), with no new confidence default. A missing usable minute has unknown source. |
| `phase`, `reason`, `action`, `lesson_order`, `coverage_limits` | Semantic presentation and a normal navigation suggestion. No layout/art/OS/size IDs or private lesson content. |
| `last_observed_study_at` (v2 only, required nullable aware timestamp) | Latest observed owned positive learning at or before generation. Missing evidence is NULL, never proof of no study. |
| `dispatch_allowed=false`, `action_requires_authorization=true` | Fixed real JSON booleans, including on retries; JSON 0/1 are rejected. No notification or access grant. |

No credentials, names, raw learning history, message bodies or private lesson
data enter this envelope. Store only this allowlist in the platform's protected
minimal widget bridge. The existing local epoch remains the installation's
response fence, not an account identifier or a server credential.

The deadline is the minimum of the verified bearer expiry, actual next IANA
midnight and the next known personal-time/quiet/pause boundary. It never extends
the proof, adds a product TTL or promises an OS refresh at that instant. DST
days use real midnight boundaries, including 23/25/23.5-hour days. Ambiguous or
nonexistent personal clocks remain neutral instead of silently shifting time.
If time advances while User is locked/validated, generated time is sampled
again. The end of the proof is not the end of the facts
(owner decision 2026-12-24): the personal time, the rest and today's result stay
true until local midnight, so an offline draw keeps them and only the phase is
answered again from the clock (`phaseAt`). Access is never extended: every tap
is checked live. The OS may keep a previously drawn frame until
the next permitted redraw; this is not an extension of proof or an access grant.

## Positive history and native reference presentation

Version 2 reuses reviewed positive scored/voice activity within a bounded
90-day source window and the latest retained owned positive canonical learning
XP (which may be older). Reward XP, foreign/future records and unfinished
activity cannot supply this hint; a limited source returns unknown. It reads
under the existing owned User lock without autoflush, writes, new tables,
transcripts or scheduler work. Version 1 performs no additional age query.
This is partial positive history, not a complete inactivity interval, failed
reminder outcome or a new learning unit.

D27's Android presentation uses the actual displayed server streak for
1–2 / 3–29 / 30+ decorative tiers. Current canonical game-streak activity or
reviewed positive learning today secures the streak appearance without claiming
a full lesson/goal; verified goal/plan completion still owns completion captions.
Unsecured nonzero streak moods advance at .33/.66/.85 of the interval from the
actual personal minute to local-day end. Since 2026-12-24 a nonzero streak without a
lesson today also has the evening's hours as a floor (16:00, 20:00, 22:00, 23:00;
[contract](panda-widgets-icons/HOME_PRESENCE_CONTRACT.md) §9). They change only
the drawing, never the time of a reminder.
With zero streak, no today security and a known older positive timestamp,
7/30/90 local-calendar-day bands select playful return illustrations and generic
invitations. Unknown, quiet, paused, inaccessible and stale frames stay calm.
These local visual cutoffs are not claimed as Duolingo's private algorithm or
proof the learner did not study elsewhere. They create no notifications,
consent, failure/backoff events or access grant. See
[art provenance and mappings](SMART_WIDGET_ART_ASSETS.md).

## Beside the envelope: `home_presence`

The same map answer carries two more facts for the widgets, outside this strict
allowlist: `rest` (`pause_until_ms`, `quiet_start`, `quiet_end`; null when the
request did not ask for widgets) and `server_time_ms`, the server's moment of the
answer. A context that has ended cannot tell a quiet hour from an unknown one,
and the phone counts its day from that moment. Older clients ignore both.

## Semantics and reason codes

| Phase / reasons | Behavior |
|---|---|
| `before_study` / `before_personal_time` | A real manual/saved/explicitly calibrated habit clock is still ahead. |
| `study_time_reached` / `personal_time_reached` | That personal clock has been reached. This is not overdue, failure or a critical mood. The evening's hours of a streak belong to the drawing, not to this phase. |
| `completed` / `goal_completed`, `plan_completed`, `course_completed` | Calm completion from verified current-course facts. Reward XP, app/widget opens and shadow job completion do not count. |
| `paused` / `personal_pause`; `quiet` / `personal_quiet` | Restrained view; no notification fallback. Incomplete/all-day quiet settings and DST-ambiguous/nonexistent quiet boundaries also restrain. |
| `neutral` / `study_off`, `personal_time_unknown`, `timezone_unknown`, `course_day_mismatch`, `target_inaccessible`, `local_time_nonexistent`, `local_time_ambiguous` | Keep permitted ordinary progress without inventing urgency, habit, comeback or inactivity. Unknown daily context exposes no daily completion. |
| `neutral` / `foundation_required` | Suggest only the normal foundation route, with no lesson target. |
| `unavailable` / `course_context_changed` | No progress claim or continuation target from inconsistent course state. |

Priority: consistent course/day, required foundation, proven completion, global
OFF, pause, quiet, current target access, then personal time. `course` opens the
normal authenticated course shell; `continue` suggests the next allowed order;
`foundation` opens normal foundation; `none` has no target. All destinations
revalidate live foundation, order, course track and entitlements. A cached
action is not a quota reservation or lesson-access ticket.

Notification channel OFF or OS denial does not blank permitted passive progress
or create consent. Global OFF restrains unfinished presentation; a completed
day can still be calmly completed while OFF. The authenticated passive bridge explicitly supplies D16–D18's approved
`smart-habit-interval-v1` preset: a circular 60-minute sliding interval,
at least three matching distinct active days and 2/3 concentration; five matching
days is stable rather than provisional. It queries recent 30-day evidence first
and extends to 90 only when recent distinct active days are insufficient. The
pure evaluator selects actual IANA calendar days and an observed circular medoid,
never a midnight arithmetic average. Existing verified pre-Smart history counts
immediately; no activation-date waiting period. The original accepted completion
time is an observation, not a claimed lesson-start timestamp. Missing, conflicting
or incomplete history keeps manual/saved/neutral fallback. No cadence/send or
retention purge is activated by this passive preset. No per-refresh LLM call is made.

The context reader's explicit `personal_time=True` option now owns this history
extension for the widget and integrated queue/Android/Telegram paths. Recent
history starts at the oldest eligible IANA calendar midnight, including DST;
manual time and default explicit-window readers remain unchanged. Cadence may
retain a wider caller-requested positive-history window, while its original
ledger/negative-coverage boundary remains separate and cannot become complete
from the extension. All integrated evaluations explicitly pass the approved
habit calibration. This connects existing rules; it creates no producer or
dispatch authority. A changed personal clock cancels an unattempted mismatched
frozen job instead of moving its time or restoring its daily ownership.


## Response acceptance and lifecycle

`widget_cache_reason` is a reference contract validator, not an installed
adapter or snapshot signature. `widget_context_current` only permits passive
presentation under its current bindings. Rejections are `widget_context_invalid`,
`widget_session_changed`, `widget_context_changed`, `widget_context_replayed`,
`widget_context_future` and `widget_context_expired`; all require a neutral or
cleared view and normal authenticated refresh. The time they are judged
by is the server's own, carried on by the phone (`ServerClock`), so a wrong phone
clock neither refuses an answer nor needs a tolerance: 0.26 seconds of difference
used to keep every widget neutral.

1. Capture the current protected native-session generation and local link epoch
   when issuing the authenticated map request. Never put bearer proof in a URL
   or widget cache.
2. Before accepting even a first response, verify that the app still has that
   same session/generation/epoch. A response echo alone cannot establish this.
   Establish opaque binding and canonical course/day/zone only from that
   confirmed-current authenticated response/account bridge. Never establish a
   current owner by copying an arbitrary cached envelope's own fields.
3. Compare subsequent envelopes against the bridge's current expected binding,
   epoch, course/day/zone and known minimum revision/latest accepted generation.
   Reject future, expired, unsupported, wrong-context, lower-revision or older
   generated responses. Known track/zone/clock changes neutralize old snapshots
   pending refresh; an old response cannot choose a previous course again.
4. Logout, relink, session loss/revocation and deletion clear visible/cache
   state and rotate the local epoch; discard every pending old-epoch response.
   Do not restore an account from cached progress or a widget tap.

An offline adapter cannot discover a remote revocation or OFF immediately.
Finite presentation expiry, local generation fences, known revision changes
and mandatory live action checks bound that limitation. No instant global
cache revocation or exact-time refresh is claimed.

Shared fixture source: `tests/fixtures/smart_widget_context_v1.json` (36 semantic
cases). Reference tests also cover envelope/session/replay failures, source
ownership/zero writes and the actual authenticated Android map. Later render
adapters must consume these semantics and add their real storage/host/privacy/
launcher lifecycle acceptance. Rollback omits the optional field or uses a
neutral renderer, preserving P1 OFF/revision/epoch guards and shadow ownership.

## Android passive adapter

`WidgetRefreshBridge` and `WidgetCoordinator` use the existing Retrofit client
for the exact optional map request. Only a live native auth-generation proof
can commit a frame under the auth lock; local epoch/request generation and the
store's separately established binding/revision/generated floors fence replays.
Ordinary Room/maps never initialize or overwrite accepted personalization.
A live foreground map replaces the day's facts at once, keeps the personal times
told before and revokes older answers still on their way; a map from the disk
changes nothing.
Expiry and device zone/day are checked again inside durable store acceptance.

`WidgetSnapshot.personalContext` is optional raw JSON to preserve installed cache
decoding when a future or malformed envelope appears. `WidgetPersonalContext`
checks the complete strict v1 allowlist and semantics before rendering. Unknown
data renders calm, with no daily completion inferred from raw XP/dayComplete;
today's record in the server's streak calendar alone does prove a lesson. New-session replacement clears old widget state before new
credentials persist; logout/revoke clears state, and token refresh preserves the
same link. No bearer token enters the widget cache or intent.

All 36 shared semantic fixtures are exported as complete backend-generated
wire envelopes by `scripts/export_smart_widget_goldens.py` and consumed by JVM
resolver/store tests. Generated Android resources use canonical UZ/RU/TJ XML.
The existing 28 scene assets remain unchanged for recovery. The owner-requested
active renderer uses three flat transparent panda poses with separate text/art
cells, rounded readable semantic-color text on a solid canvas, and no overlay panel. The normal
fresh-auth/access destination and best-effort OS schedule remain. Rendering neither grants notification permission nor emits
learning/study jobs. Existing install/open telemetry is separate.

No exact-deadline launcher redraw, remote OFF discovery while offline, real
provider delivery or installed iOS/Desktop widget support follows from this
adapter. Task 5.6 covers pin/resize/tap/OS lifecycle; later hosts consume the same
contract after protected platform bridges exist. Rollback is neutral/ordinary
projection, retaining OFF, epoch and known revision floors.

An active Glance session observes an in-process render clock, advanced by
coordinator redraw, provider update and host resize. This is necessary even
when stored Preferences are unchanged: `update` alone does not restart an
active `provideGlance`. Existing best-effort hourly work and OS clock/zone
broadcasts remain; no exact alarm or background timer is added.

### Isolated launcher regression

`WidgetLauncherTest` is opt-in (`-e widgetHost true`) and refuses non-QA
packages and non-emulator hardware. Use a fresh isolated QA app installation
on an owned API 36 emulator with the English Pixel Launcher and notification
permission denied. It seeds synthetic widget cache only, not credentials or
real learning, and temporarily changes/restores the emulator timezone. Normal
instrumentation runs skip this test. The three existing render sizes and
UZ/RU/TJ remain covered by the separate renderer/JVM fixtures.

Build both test APKs from `android/` using a reserved, unreachable origin:

```bash
./gradlew --no-daemon -PPOMP_QA_API_ORIGIN=https://hsk-widget-qa.invalid \
  assembleDirectDebug assembleDirectDebugAndroidTest assemblePlayDebugAndroidTest
```

After installing the Direct QA app and instrumentation APK on that emulator,
run with its explicit serial and a fresh output directory name:

```bash
adb -s OWNED_EMULATOR_SERIAL shell am instrument -w -r \
  -e class com.pomp.hskai.widget.WidgetLauncherTest \
  -e widgetHost true -e widgetQaOutput UNIQUE_RUN_DIRECTORY \
  com.pomp.hskai.qa.test/androidx.test.runner.AndroidJUnitRunner
```

Require the successful result, then inspect that run's screenshots, UI dumps
and real `AppWidgetManager` options under the QA app's external files. Pinning
uses the real OS confirmation and resize uses launcher accessibility actions;
hidden-page nodes do not count as visible proof. The test cancels QA work after
pinning to isolate cached frames from missing-credential refresh. Its
unauthenticated tap verifies the ordinary entry intent and failed auth, not a
real account's lesson/access acceptance. Do not use a production account or
claim real FCM, signed-build, Doze timing or another OS host from these fixtures.
