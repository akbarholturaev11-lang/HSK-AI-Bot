# Pomp HSK AI — Android client

Native Kotlin/Compose client of the existing HSK AI backend. One canonical
`users.id` owns subscriptions, HSK 3.0 purchases, referrals and course progress
across Android, macOS, Windows and explicitly linked Telegram clients.
Google or Apple can create an account without Telegram. Add another sign-in
method from the existing account's profile; equal email addresses do not merge
accounts. Verify provider availability at runtime. The Android client reuses the shared backend auth and course contracts.

The current Play flavor has no purchase flow. The website-distributed Direct
APK keeps manual payment and receipt review for every sign-in method. Universal
registration remains held from `main` and production pending the acceptance
checks in `../docs/UNIVERSAL_NATIVE_ACCOUNTS.md`.

Provider-first learners can attach an unused Telegram identity from Profile.
The dedicated private-bot confirmation requires explicit approval; dismissal
cancels a pending proof. Existing Telegram owners are never moved or merged,
and attachment preserves Pro, progress and AI/Voice usage.

## One-time bootstrap: the Gradle wrapper

`gradlew`, `gradlew.bat` and `gradle/wrapper/gradle-wrapper.jar` **must be
committed** so that no build depends on a globally installed Gradle. Only
`gradle/wrapper/gradle-wrapper.properties` is written by hand; the other three
are produced by Gradle itself.

If they are missing, generate them once and commit them:

```bash
cd android
gradle wrapper --gradle-version 8.14.5
git add gradlew gradlew.bat gradle/wrapper/gradle-wrapper.jar
git commit -m "build(android): add the Gradle wrapper"
```

Any Gradle 8.x can generate them (Homebrew, SDKMAN, or the one bundled with
Android Studio). That bootstrap Gradle is used exactly once — afterwards every
build, local and CI, goes through `./gradlew`.

CI enforces this: the workflow fails if any wrapper file is absent, and
`gradle/actions/wrapper-validation` verifies the jar against Gradle's published
checksums so a committed binary cannot be swapped for a tampered one.

## Build and test

```bash
./gradlew testPlayDebugUnitTest   # JVM unit tests (Play build)
./gradlew lintPlayDebug           # Android Lint
./gradlew assemblePlayDebug       # debug APK
./gradlew bundlePlayRelease       # unsigned AAB unless signing is configured
```

Requires JDK 17 and `compileSdk 36` installed through the Android SDK Manager.

Nine project-specific checks run before Gradle in both Android CI and the
release workflow. The workflows are the source of truth for this list; run
these scripts locally to catch contract, asset, and reference mismatches early:

```bash
python3 tools/check_interface_fakes.py     # a fake fell behind its interface
python3 tools/check_named_arguments.py     # a call passes a name that is gone
python3 tools/check_flavor_parity.py       # the flavours can no longer swap
python3 tools/check_play_release_contract.py  # Play billing/signing safeguards
python3 tools/check_strings_translated.py  # a string is missing uz, ru or tg
python3 tools/check_palette_matches_miniapp.py  # a colour drifted from the Mini App
python3 tools/check_stroke_assets.py       # the bundled stroke data fell behind
python3 tools/check_dictionary_assets.py   # dictionary assets are incomplete
python3 tools/check_unresolved_references.py  # a called name is not imported
```

## Distribution flavours

Two flavours ship the same product through different channels, and differ in
exactly one thing — whether the app may point the learner at a checkout
outside the app.

| Flavour  | Channel                    | External checkout |
|----------|----------------------------|-------------------|
| `play`   | Google Play                | no                |
| `direct` | APK, website, Telegram     | yes               |

Google Play forbids sending users out of the app to pay, so the `play` build
must not even contain the wording. That is why the difference is a source set
(`src/play`, `src/direct`) rather than a runtime flag: the strings and the
screens simply are not compiled into the build that must not have them. The
`play` build only ever *reads* limit and subscription status from the server.

Both flavours keep the same `applicationId`, so a learner who installed the
APK can be updated from Play later without reinstalling.

Keep `bundle.language.enableSplit = false`: the account/login language picker
works independently of the device language, so Play must install UZ/RU/TJ
resources together. `localeFilters` alone does not prevent language splitting.
Test a device-targeted APK set, not just a universal APK. The actual AAB
preflight rejects bundles that would omit a selected language; see
[`android-play-language-splits.md`](../knowledge/bugs/android-play-language-splits.md).

Play also suppresses subscription, trial and discount offer notifications,
including offers already posted by a previous Direct installation. Neutral
course reminders and server-granted access remain available. A Direct-to-Play
update clears restored checkout state and cancels old sideload-update work.

The manual **Android Play preflight** workflow validates the signed APK/AAB
certificate and runs `tools/check_play_artifacts.py` against the built files.
This verifies matching package/version/SDK, safe release flags, no installer
or Billing permission, official bundletool validation and native ELF/ZIP
16 KB compatibility, and disabled language splitting. It uploads an AAB plus a
JSON validation report for manual submission. It does not publish to Google Play
or distribute an APK.

## Configuration

`gradle.properties` holds `POMP_API_ORIGIN`, the compile-time API origin. It
matches the desktop client's allowlisted origin and is a public value, not a
secret. Requests to any other host are rejected at runtime by
`OriginGuardInterceptor`.

The Android Google and Apple buttons use the system browser and the server's
configured confidential web-client credentials. Google discovery therefore
does not require `POMP_GOOGLE_WEB_CLIENT_ID` in the APK or Google Play Services.
That optional public Web client ID remains for the separately supported
Credential Manager API, whose token audience is verified by the backend.
Neither flow requires the `google-services` plugin or `google-services.json`.

For isolated staging acceptance, build a debug client with the actual staging
HTTPS origin after its separate backend and OAuth callback configuration exist:

```bash
./gradlew :app:assembleDirectDebug \
  -PPOMP_QA_API_ORIGIN=https://YOUR_STAGING_HOST
```

This opt-in builds `com.pomp.hskai.qa` labelled **HSK AI QA**, with separate
Android storage/Keystore credentials and the fixed `pomp-hsk-ai-qa` deep-link
scheme. Set the staging server's `OAUTH_NATIVE_RETURN_SCHEME=pomp-hsk-ai-qa`;
the production default stays `pomp-hsk-ai`. The QA client disables Firebase
registration and Direct APK update checks/downloads/install actions. Its
release variants are disabled, and its API origin must differ from the normal
build origin. Omitting this property keeps existing release/debug behavior.
Never distribute an APK built with an example or placeholder staging host.

Payment decision alerts use Firebase Cloud Messaging when configured. Supply
the Android Firebase app's public `POMP_FIREBASE_APP_ID`,
`POMP_FIREBASE_SENDER_ID`, `POMP_FIREBASE_PROJECT_ID`, and
`POMP_FIREBASE_API_KEY` as Gradle properties or environment variables. The
manual release workflow reads these from GitHub Actions repository **variables**.
The release workflow now refuses to publish a build without all four values.
The package name must match `com.pomp.hskai`; debug builds use
`com.pomp.hskai.debug` and need their own Firebase Android app ID.

On the backend, set `ANDROID_FCM_PROJECT_ID` and provide a service account
with Firebase Messaging permission through the private
`ANDROID_FCM_SERVICE_ACCOUNT_JSON` environment variable (or Application
Default Credentials). Never put that JSON in Gradle, GitHub variables, or the
APK. Without FCM configuration, an Android-submitted pending payment is
checked by WorkManager about every 15 minutes; Android may defer that work.
Users must allow app notifications, and the phone's channel/lock-screen
settings still control heads-up and lock-screen presentation.

Two Google OAuth Android clients cover every variant, because `play` and
`direct` share an `applicationId` and only the debug build type suffixes it:

| Package | Certificate fingerprints |
|---|---|
| `com.pomp.hskai` | release upload key SHA-1, plus the Play-issued app-signing SHA-1 if Play App Signing is enabled |
| `com.pomp.hskai.debug` | the local debug keystore SHA-1 |

Apple has no native Android SDK, so Sign in with Apple runs in a Custom Tab
against an Apple **Services ID** configured on the server. The app never holds
an Apple secret and needs no extra configuration for it.

## Lab: local backend, measurements and UiAutomator tests

The NXT-001 group 3 measurements and the reliability tests in `lab/` run a
QA release build against the real backend on this machine. Nothing leaves
the machine: the database is a scratch Postgres on loopback, the TLS CA is
made for the lab, and the accounts are synthetic Telegram ids
990000000–990000999 (the tools refuse any other id). Keep the lab
directory below outside the repository.

**1. Certificates and the signing secret** (once):

```bash
LAB=~/hsk-lab-tls && mkdir -p $LAB && cd $LAB
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=HSK AI lab CA" \
  -addext basicConstraints=critical,CA:TRUE -keyout ca.key -out ca.pem
openssl req -newkey rsa:2048 -nodes -subj "/CN=10.0.2.2" -keyout server.key -out server.csr
printf 'subjectAltName=IP:10.0.2.2,IP:127.0.0.1,DNS:localhost\nextendedKeyUsage=serverAuth\n' > ext.cnf
openssl x509 -req -in server.csr -CA ca.pem -CAkey ca.key -CAcreateserial -days 30 \
  -extfile ext.cnf -out server.pem
openssl rand -hex 32 > signing.secret
```

**2. The QA release build that trusts that CA.** `POMP_QA_TRUSTED_CA` adds
the CA to the trust anchors of QA variants only: it requires
`POMP_QA_API_ORIGIN`, and a QA invocation builds no production variant, so
no store or production APK can trust it. `play` and `direct` share the
package `com.pomp.hskai.qa`, so `adb install -r` switches flavour and keeps
the signed-in account.

```bash
./gradlew :app:assembleDirectQaRelease :app:assemblePlayQaRelease \
  -PPOMP_QA_API_ORIGIN=https://10.0.2.2:8443 -PPOMP_QA_RELEASE=1 \
  -PPOMP_QA_TRUSTED_CA=$LAB/ca.pem
```

**3. The backend** (repository root, project virtualenv, an empty scratch
database on `127.0.0.1`):

```bash
DB=postgresql+asyncpg://postgres@127.0.0.1:55439/hsk_android_lab
.venv/bin/python android/tools/lab/lab_backend.py --database-url $DB \
  --signing-secret $LAB/signing.secret serve --tls-dir $LAB --adaptive --hold-file $LAB/hold.txt
.venv/bin/python android/tools/lab/lab_backend.py --database-url $DB \
  --signing-secret $LAB/signing.secret approver --serial emulator-5554
```

- `serve` listens on `127.0.0.1` only (the emulator reaches it as
  `10.0.2.2`). It logs a `START` line when a request arrives (before any
  hold), one `REQ` line per answered request and one `BYTES` line with its
  payload size; a Course open is counted from these lines.
- `--hold-file`: while the file exists, a request whose path starts with one
  of its lines waits until the file is removed (at most 60 s). This is the
  "server held" case: `echo /api/v3/android/mistakes/review/answer > $LAB/hold.txt`.
- `approver` stands in for the bot: a lab test (or you, with
  `adb shell log -t HskLab "approve 990000001 Lab A"`) asks for an account and
  it approves the device's pending Telegram link as that account.
- `seed-mistakes --telegram-id 990000001` records wrong answers on real
  lesson cards through the lesson service, for Mistakes review and the
  personal review.
- `quests --telegram-id 990000001 --state week-ready` puts the account at a
  Quests chest that would take days to reach (states and steps:
  `docs/learning-retention/course-quests/DEVICE_QA_TASK.md`).
- `presence --telegram-id 990000001 --state frozen --zone Asia/Tashkent` gives
  a lab account the server facts of one home presence state (kept, secured,
  frozen, repairable, broken, away-week/month/season, empty); `--study-time`
  moves the day's steps, and `--study-time none` makes the first-day streak
  screen ask for one (start `serve` with `SMART_REMINDER_ENABLED=true`).
  The device pass that uses it:
  `docs/smart-reminders/panda-widgets-icons/DEVICE_QA_TASK.md`.
- `serve --smart --adb <path> --wake-serial emulator-5554` also runs the study
  reminder: a Telegram message is only logged (`SMART TELEGRAM`), and the push
  that wakes the phone goes through adb, which needs a *Google APIs* image.
  `reminder --telegram-id 990000001 --zone Asia/Tashkent --minutes 3` sets that
  account's reminder, and `reminder … --show` tells where it went. Steps:
  `docs/smart-reminders/DEVICE_QA_TASK.md`.
- `account --telegram-id 990000001 --state trial --minutes 4500` gives a trial
  that ends then (`short` a short access, `messages` two dated messages).

**4. Accounts.** Sign the QA build in through Telegram with the approver,
once as `Lab A` and once (after "Bu qurilmani uzish") as `Lab B`, choose
different course levels and the Uzbek interface: the lab tests find screens
by their Uzbek text.

**5. The UiAutomator tests** live in `lab/`, an app of their own, so the
HSK AI process can be killed underneath them. They are included only with
`-PPOMP_LAB_TESTS=1`, so CI and normal builds never see them:

```bash
./gradlew -PPOMP_LAB_TESTS=1 :lab:connectedDebugAndroidTest
```

`ProcessDeathTest` (Home, `am kill`, relaunch on Course and in a lesson),
`AccountSwitchTest` (unlink, sign in as the other lab account, nothing of
the first is ever drawn) and `AutomaticReconnectTest` (airplane mode on,
then off, the offline banner clears without a tap). Results and the
measurement tables are in `ANDROID_CONTEXT.md`.

**6. Timing runs** (NXT-001 3.7) are not pass/fail and need a prepared
account, so they are skipped unless `-e timing 1` is given. Install the lab
APKs (`:lab:assembleDebug :lab:assembleDebugAndroidTest`), then:

```bash
adb shell am instrument -w -e timing 1 -e targetPackage com.pomp.hskai.qa \
  -e class com.pomp.hskai.lab.ReviewFeedbackTimingTest \
  com.pomp.hskai.lab.test/androidx.test.runner.AndroidJUnitRunner
adb logcat -d -s HskLab:I | grep "timing "
```

- `ReviewFeedbackTimingTest` answers one Mistakes review round (seed it
  with `seed-mistakes`; a free account may hit its review limit, a lab
  account whose `users.pro_trial_ends_at` in the scratch database is in the
  future does not) and logs
  `review_feedback_ms` per question: from the Tekshirish tap to the verdict.
  For the held case, hold `/api/v3/android/mistakes/review/answer`.
- `LimitSheetTimingTest` needs a free account whose review allowance is
  spent; it logs the time to the limit sheet's title and to its prices,
  and whether any loading text was drawn. Hold `/api/v3/android/subscription/`
  to show that the sheet does not wait for prices.

## Release signing

Never committed. Provide either `android/keystore.properties`:

```properties
storeFile=/absolute/path/to/release.jks
storePassword=...
keyAlias=...
keyPassword=...
```

or the environment variables `POMP_ANDROID_KEYSTORE_FILE`,
`POMP_ANDROID_KEYSTORE_PASSWORD`, `POMP_ANDROID_KEY_ALIAS`,
`POMP_ANDROID_KEY_PASSWORD`.

When none are present the release build is produced unsigned, so a public
release stays fail-closed rather than silently shipping an unsignable bundle.

The keystore itself lives outside the repository (`~/.pomp-hskai/`) so that a
clean checkout or a `git clean -fdx` cannot destroy it. Back it up: every
future update — through the bot today, through Play later — must be signed with
the same key, and a direct-install APK signed by a different key will not
upgrade over the installed one.

## Android release delivery

The source supports two delivery paths for a signed `direct` APK: the release
workflow can publish an artifact and `android/latest.json` manifest to the
configured object storage, and the admin bot can store a release for Telegram
delivery. `AndroidReleaseService` prefers a resolvable manifest and falls back
to the admin-published bot record; the bot reuses a Telegram `file_id` for the
matching version or fetches the artifact once and caches the returned ID.

`/downloads/android` redirects to the artifact only when the resolved release
has a direct download URL. A bot-only release can still be delivered in chat
without a public download link. Whether a Play Store listing or any live
release is currently available cannot be established from repository source;
check Play Console and deployed release settings before describing live
availability.

```bash
cd android && ./gradlew assembleDirectRelease
# → app/build/outputs/apk/direct/release/hsk-ai-<version>-<code>-direct-release.apk
```

For the bot-delivery path, open **Admin panel → 📱 Android ilova → ⬆️ Yangi
APK yuklash** in Telegram. Send the file as a *document*, confirm the version,
and publish. Learners reach it with `/android` or the **📱 Android ilova**
button in their profile.
**🚫 Tarqatishni to'xtatish** stops the handout immediately — one settings
write, no deploy.

The artifact name is load-bearing. `archivesBaseName` makes Gradle emit
`hsk-ai-<versionName>-<versionCode>-<flavour>-<buildType>.apk`, which is the
only place the version survives the trip through Telegram — the bot never opens
the APK. It is also how the upload step refuses a `play` or `debug` build:
both install perfectly and then strand whoever installed them, the first with
no way to pay and the second with an application id that no real release can
ever update.

Server side: `app/services/android_release_service.py` (the stored release),
`app/bot/handlers/admin_android.py` (publishing), `app/bot/handlers/android_app.py`
(handing it over). The published release lives in one `bot_settings` row, so
there is no migration and withdrawing a bad build is a single write.

## Cutting a release

`.github/workflows/android-release.yml`, run by hand from the Actions tab. It
runs the same static checks and tests CI does, builds the signed `direct`
release, uploads it to the same Cloudflare R2 bucket the desktop installers
live in under `android/v<version>/`, and rewrites `android/latest.json`.

`publish_to_r2` defaults to false. Public APK/manifest promotion requires
explicit owner acceptance after personal device testing; a generic continuation
is not that approval. Owner-only test APKs are built locally outside Git and
are not uploaded to Actions artifacts, R2 or Play. Source pushes remain governed
by the separate tested-main Git policy.

That manifest is what makes a release take effect. With
`ANDROID_RELEASE_MANIFEST_URL` set, the server reads the current build from it
and nobody pastes a link per release — the same arrangement `desktop/latest.json`
has had since the desktop client shipped. Leave the setting blank and the
manual bot-panel flow is used instead; it still works and is the fallback
whenever the manifest cannot be read.

Telegram's copy of the APK follows on its own. The first learner who asks after
a release is served straight from storage, and what Telegram hands back is
cached against that version code, so everyone after them gets a `file_id`. A
`file_id` from an older build is never attached to a newer version — that would
announce one release while delivering a different APK.

It refuses to publish an APK signed by anything but the expected key: the
certificate SHA-256 is pinned in the workflow, because an APK signed by a
different key cannot update any app anyone already installed. It also refuses
to overwrite a published key with different bytes — re-running the same
release is fine, silently replacing one is not.

Secrets it needs, beyond the `R2_*` ones the desktop release already uses:

| Secret | What it is |
|---|---|
| `POMP_ANDROID_KEYSTORE_BASE64` | `base64 -i release.jks` of the keystore |
| `POMP_ANDROID_KEYSTORE_PASSWORD` | its password |
| `POMP_ANDROID_KEY_ALIAS` | `pomp-hskai` |
| `POMP_ANDROID_KEY_PASSWORD` | the key password |

For manifest-backed releases the Telegram bot can download the verified R2 APK
once and cache Telegram's `file_id` automatically. Manual admin upload stays
available for bot-only releases when no manifest is configured.

## In-app updates, and why only one flavour has them

Android cannot update a sideloaded app silently. The system always shows its
own install confirmation, so the `direct` build's update is one tap and then
that dialog — never a background swap the way the Tauri desktop client does it.

The Play build has **no sideload APK installer**, because Google Play updates
must be delivered by Google Play. The source sets enforce this separation:
`src/direct` holds the APK card, downloader, `REQUEST_INSTALL_PACKAGES`
and `FileProvider`; `src/play` instead contains a Google Play Core
Immediate Update gate. It does **not** include those APK-install components.
Verify its manifest lacks `REQUEST_INSTALL_PACKAGES` using `aapt2`.

How it works:

1. `GET /api/v3/android-update/check?version_code=N` is asked from three
   places: the profile screen when it opens, once when the app starts, and
   once a day in the background (`UpdateWatch`, WorkManager — the daily check
   is what reaches a phone nobody has opened this week). The answer is 204
   unless a newer build with a download link is published — no release, no
   link, no version code, or a caller already current all collapse to the same
   empty answer. The release comes from the manifest when one is configured,
   and from the bot panel otherwise.
2. A card appears in the profile. For one missed release that is still all of
   it: an update is not urgent enough to stand between someone and the lesson
   they opened the app for.
3. The first check to see a release posts **one** notification, on its own
   `app_updates_alerts` channel, and writes the version code down so the same release
   is never announced twice — not the next day, not after a reinstall.
   `POST_NOTIFICATIONS` is asked for once, at the end of onboarding
   (`NotificationPrimerScreen`), for both kinds of notification at once —
   Android grants them per app, not per channel, and stops showing its dialog
   after two refusals, so there is no second chance to spend. Granting it also
   switches the evening study reminder on. Refusing costs nothing: the card
   and the banner do not depend on it, and the question is not asked again.
4. The Direct-only legacy nudge banner appears at a **versionCode gap of 2**;
   this is an informational hint, **not** how mandatory release counting works.
   The common mandatory gate is controlled by Admin PWA with a choice of
   **last 1, 2, 3 or 4 actually published releases** (default 4). A shared
   `/api/v3/android-update/policy?channel=direct|play` endpoint returns the
   oldest allowed published version code for that specific channel. If the
   ledger is unavailable/incomplete or has fewer than N verified releases,
   the server returns a null minimum: do not block on guesses.
5. Direct retrieves the confirmed release list from the R2 `android/latest.json`
   manifest (`published_version_codes`); the existing manual release workflow
   appends it only after publishing. Its update card/banner/gate still downloads
   the current signed APK into `filesDir/updates/update-<versionCode>.apk`,
   verifies size and asks the Android system installer to confirm it.
6. Play retrieves only the separately confirmed Google Play **production**
   publication history from R2 `android/play-releases.json`, written by the
   opt-in `android-play-release-mirror.yml` job after Google Play Developer
   API verification. The installed Play app also requires Play Core to report
   a real available update and then uses Immediate Update/Play Store, **never**
   an APK URL. The mirror requires the Play API service-account secret and an
   explicit enabled repository variable; Play Preflight merely builds an AAB,
   and publishing that AAB in Play Console is a separate decision.
7. An already installed older Android binary cannot learn this new gate
   until that binary itself has been updated. Runtime network failure is
   fail-open, to prevent making an unreachable app unrepairable.

Android refuses an update signed by a different key, so a swapped file cannot
replace the app with something else. The size check catches the one thing that
signature check cannot: a release uploaded to the bot and to storage as two
different builds.

Publishing an update is the same panel as the APK itself: **Admin panel → 📱
Android ilova → 🔗 Yangilanish havolasi**, pasting the https link to the APK in
storage. Publishing a new APK **clears** the previous link on purpose — a new
version must never be advertised with the old file behind it.

Every release must raise `versionCode` in `android/app/build.gradle.kts`.
Nothing compares version names; an update nobody's app can see is the failure
mode of forgetting.

## Localisation

Backend language codes are `uz` / `ru` / `tj`. Android resource qualifiers are
`values` (Uzbek default), `values-ru` and `values-tg` — Tajik is ISO 639-1
`tg` on Android. `core/i18n/AppLanguage` owns that mapping; never send `tg` to
the API and never create a `values-tj` folder.
