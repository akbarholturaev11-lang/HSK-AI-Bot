# Android — nima qilish kerak

Bu fayl esdan chiqmasligi uchun. Har safar ochib, ustidan yurib chiqing.

---

## 0. JORIY RELEASE HOLATINI TEKSHIRISH

Universal akkauntning eski branch hold’i faol release cheklovi emas;
joriy kontrakt va tarixiy qabul dalillari `docs/UNIVERSAL_NATIVE_ACCOUNTS.md`da.
Har yangi release uchun joriy main va tegishli regression tekshiruvlaridan
foydalaning. Play mavjud entitlement’ni o‘qiydi; Direct APK chek/admin orqali
xaridni qo‘llaydi.

Bu faylda jonli release holati saqlanmaydi. Release yoki muammoni tekshirishdan
oldin:

- GitHub Actions’dagi eng so‘nggi **Android release** run natijasini tekshiring;
  workflow `workflow_dispatch` orqali qo‘lda boshlanadi.
- R2’dagi `android/latest.json` manifestini va uning `version_code` qiymatini
  ko‘ring; fayl mavjudligi yoki serverga deploy qilinganini checkoutning o‘zi
  tasdiqlamaydi.
- `ANDROID_RELEASE_MANIFEST_URL` konfiguratsiyasi production’da yoqilganmi va
  botning hozirgi APK holatini deployed server/admin paneldan tasdiqlang.

Quyidagi release qadamlarida source code va workflow kontrakti berilgan; bu
jonli release yoki ishlab turgan server holati deb talqin qilinmasin.

## 1. HAR SAFAR yangi versiya chiqarganda

Asosiy yo‘l — GitHub release workflow: uni har release’da qo‘lda ishga tushiring
(1.2), sozlamalarini 2-bo‘limdan tekshiring. `ANDROID_RELEASE_MANIFEST_URL`
ishlatilmasa yoki manifest o‘qilmasa, pastdagi bot-panel fallback’iga o‘ting.
Har ikki yo‘ldan keyin 1.3 dagi qurilma tekshiruvini bajaring.

### 1.1 Versiya raqamini oshiring — BU ENG KO'P UNUTILADIGANI

`android/app/build.gradle.kts` dagi `appVersionName` va `appVersionCode` —
build versiyasining source of truth’i. Yangi release’da nomni yangilang va
`appVersionCode` ni R2’dagi eng so‘nggi e’lon qilingan qiymatdan kattaroq
qiling; aniq `+1` shart emas. Teng yoki past code bilan yangi artifact
chiqarmang. Workflow past code’ni ham, teng code bilan URL/sha256/size/nomi
boshqa artifact’ni ham rad etadi; immutable APK yo‘li ham boshqa baytlar bilan
almashtirilmaydi. Publishdan oldin `android/latest.json`ni tekshiring.
Aynan bir xil APK va manifest metadata’sini rerun qilish mumkin.
Android’ning keyingi release uchun kattaroq qiymat talab qiladigan
[rasmiy versiya qoidasiga](https://developer.android.com/studio/publish/versioning)
ham amal qiling. Bu hujjatdagi eski raqamlarni yangi release uchun ko‘chirmang.

### 1.2 GitHub release workflow

**Actions → Android release → Run workflow.**

Workflow faqat qo‘lda ishga tushadi. U statik tekshiruvlar, Android test/lint
va emulator regressiyalarini bajaradi, APK imzosini tekshiradi va artifact
yaratadi. `publish_to_r2` default `false`; ommaviy chiqarish faqat owner
shaxsiy APK sinovidan keyin aniq ruxsat berganda `true` qilinadi. Oddiy
«davom et» public release ruxsati emas. Faqat owner uchun APK lokal yig‘iladi
va GitHub artifact/R2/Play’ga yuklanmaydi. Muvaffaqiyatli public publish
`android/latest.json`ni ham yangilaydi.
Run summary’da publish natijasini, Actions run’dagi Artifacts bo‘limida esa APK’ni
tekshiring.

Production’da `ANDROID_RELEASE_MANIFEST_URL` sozlangan bo‘lsa, server manifestni
o‘qiydi; default cache muddati 60 soniya. Sozlama/deploy holatini Actions run
yoki checkout kodi tasdiqlamaydi. Bot manifestdagi APK’ni `/android` so‘ralganda
R2’dan bir marta olib Telegram `file_id` sini saqlaydi; keyin shu buildni
Telegram’dan qayta yuboradi.

---

### Manual fallback — manifest ishlatilmayotganda

Production `ANDROID_RELEASE_MANIFEST_URL` bo‘sh bo‘lsa yoki manifestni o‘qib
bo‘lmasa, bot admin panelidagi release ishlatiladi. Yaroqli manifest mavjud
bo‘lsa u ustun turadi; panelga yuklangan APK amalda tarqatilayotgan buildni
almashtirmaydi. Bunday holatda GitHub release workflow’dan foydalaning.

**Yig‘ish:**

```bash
cd android && ./gradlew assembleDirectRelease
```

`direct` + `release` imzolangan APK’ni yuboring. Build fayli
`hsk-ai-<versiya>-<kod>-direct-release.apk` ko‘rinishida chiqadi; nomini
o‘zgartirmang. Admin panel `play` yoki `debug` build’ni rad etadi.

**Bot admin panelida chiqarish:**

1. Android ilova panelida **Yangi APK yuklash**ni tanlab, APK’ni siqmasdan,
   hujjat sifatida yuboring va chiqish tasdig‘ini bering.
2. Ilova ichidagi yangilash kerak bo‘lsa, **Yangilanish havolasini qo‘shish**ni
   tanlang va aynan shu APK’ning to‘g‘ridan-to‘g‘ri `https://...apk` URL’ini
   kiriting (masalan, public R2 URL).
3. **O‘zimga yuborib ko‘rish** bilan Telegram faylini, avvalgi versiyadagi
   qurilmada esa yangi-versiya kartasi va o‘rnatishni tekshiring.

Yangi APK chiqarilganda oldingi release yozuvi va update URL o‘rniga yangi
release yoziladi. O‘z-o‘zini yangilash havolasi kerak bo‘lsa, yangi build uchun
uni qayta kiriting.

### 1.3 Tekshirish

- [ ] **📤 O'zimga yuborib ko'rish** — fayl keldimi, versiyasi to'g'rimi?
- [ ] Eski versiyali telefonda Profilga kiring — «Yangi versiya» kartasi chiqdimi?

## 2. GitHub release workflow sozlamalari

`.github/workflows/android-release.yml` allaqachon mavjud va har release’da
Actions’dan qo‘lda ishga tushadi. Repo checkouti GitHub’dagi secret/variable
qiymatlari borligini yoki workflow avval muvaffaqiyatli ishlaganini ko‘rsatmaydi;
release’dan oldin Settings va eng so‘nggi Actions run’ni tekshiring.

**Actions → Settings → Secrets and variables → Actions** ichida:

| Turi | Nomi | Qachon kerak |
|---|---|---|
| Secret | `POMP_ANDROID_KEYSTORE_BASE64` | Har run; release `.jks` faylining base64 qiymati |
| Secret | `POMP_ANDROID_KEYSTORE_PASSWORD` | Har run |
| Secret | `POMP_ANDROID_KEY_ALIAS` | Har run |
| Secret | `POMP_ANDROID_KEY_PASSWORD` | Har run |
| Variable | `POMP_FIREBASE_APP_ID`, `POMP_FIREBASE_SENDER_ID`, `POMP_FIREBASE_PROJECT_ID`, `POMP_FIREBASE_API_KEY` | Har run; payment push build configuration |
| Secret | `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_ACCOUNT_ID`, `R2_BUCKET` | Faqat `publish_to_r2=true` bo‘lsa |
| Variable | `R2_PUBLIC_BASE_URL` | Faqat R2 publish uchun |

Local release keystore uchun base64 qiymatni quyidagicha olasiz; command
natijasi secret bo‘lgani uchun uni hujjatga, chatga yoki logga qo‘ymang:

```bash
base64 -i ~/.pomp-hskai/pomp-hskai-release.jks | tr -d '\n' | pbcopy
```

Serverdagi `ANDROID_RELEASE_MANIFEST_URL` default bo‘yicha bo‘sh. Production
server manifestni avtomatik ishlatishi kerak bo‘lsa, deployment variable’ni
R2’dagi `android/latest.json` URL’iga sozlab, deployed serverdan manifest
o‘qilishini tekshiring. Variable yoki live deployment holati bu repo’dan
tasdiqlanmaydi; bo‘sh bo‘lsa botning manual admin-panel release yo‘li ishlaydi.

---

## 3. YO'QOTIB QO'YMANG

**Imzo kaliti:** `~/.pomp-hskai/pomp-hskai-release.jks`
**Paroli:** `~/.pomp-hskai/MUHIM-OQING.txt`

Bu ikkisi yo'qolsa — ilovaga **boshqa hech qachon yangilanish chiqara olmaysiz**.
Har bir foydalanuvchi eski ilovani o'chirib, yangisini qaytadan o'rnatishga
majbur bo'ladi.

Ikkalasini ham parol menejerida zaxiralang. Bugun.

---

## 4. Google Play — hammaga ochiq (production)

2026-12-26 da tekshirildi: ilova Play Market'da hammaga ochiq turibdi, ochiq
sahifada 1.7.35. Yopiq sinov bosqichi o‘tgan. Hozirgi versiyani taxmin qilmang,
sahifadan o‘qing: `https://play.google.com/store/apps/details?id=com.pomp.hskai`.
Policy talablari quyidagi hujjatda, uning «Status» qatori esa tarixiy:

**[Google Play launch readiness](docs/GOOGLE_PLAY_LAUNCH_READINESS_2026-10-14.md)**

Muhim:

- Mavjud direct APK signing key'ini birinchi Play App Signing uchun
  **app signing key** sifatida import qilish kerak. Bu upload key bilan bir
  xil tushuncha emas; Google yangi app signing key yaratsa, eski APK
  o‘rnatmalari ustiga Play yangilanishi ishlamasligi mumkin.
- Har Play relizi egasining alohida ruxsati bilan chiqadi.
- Play kanalida hali Google Play Billing yo‘q: hozircha consumption-only.
- Google/Apple orqali kirgan, Telegramga ulanmagan foydalanuvchi uchun
  account deletion oqimini tekshirish va to‘ldirish kerak.
- **Actions -> Android Play preflight** signed direct APK va Play AAB
  sertifikatlarini solishtiradi. Default `build-only` Google'ga hech narsa yuklamaydi.

---

## Nima nima uchun

**Ikkita build bor.** `direct` — bot va sayt orqali tarqatiladi, ichida to'lov
yo'li bor, o'zini yangilay oladi. `play` — Play Market uchun, ichida tashqi
to'lov yo'li ham, yangilanish kodi ham **umuman yo'q** (Google ikkalasini ham
taqiqlaydi). Bu farq kodda emas, alohida papkalarda — ya'ni Play build'da u
kodning o'zi yo'q, yashirilgan emas.

**Admin update policy (live for Direct; Play history mirror still off, checked 2026-12-26):** `BotSetting.android_update_allowed_versions` defaults to 4; Admin PWA 1/2/3/4 represent *actually published releases*, not versionCode gaps. Direct appends confirmed R2 publications to `android/latest.json` history without changing its APK download and installer. Play's opt-in `.github/workflows/android-play-release-mirror.yml` reads **production** published releases using read-only Google Play Developer API `applications.tracks.releases.list` (never opens a conflicting Play edit) and writes an independent R2 `android/play-releases.json` list (inProgress/completed only; never drafts or halted releases). The Play app checks actual per-user Google Play Core availability before requesting Immediate Update. Enable Play mirror only after setting GitHub var `ANDROID_PLAY_RELEASE_SYNC_ENABLED=true`, secret `ANDROID_PLAY_SERVICE_ACCOUNT_JSON` with Android Publisher API production access and existing R2 credentials. Existing unknown history is never fabricated from code gaps or R2 APK objects: lockout remains OFF when fewer than N verified published releases are available. Releasing an Android update with this feature is required for installed clients to obey it; CI and device QA are mandatory before merge or rollout.

**Android 8–11 da eski Direct ilova o‘zini yangilay olmaydi.** 1.7.36 gacha hamma versiyada APK yuklovchi u yerda boshlanmasdan yiqiladi; 1.7.38 da tuzatilgan. Majburiy yangilash bunday telefonni qulflaydi, shuning uchun `android_update_allowed_versions` ni shu versiyalar chegaradan tashqarida qolmaydigan qilib tanlang. Chiqish yo‘li: botda `/android`, kelgan faylni ustidan o‘rnatish.

**Yangilanish jim emas.** Android sideload qilingan ilovada har doim o'z
o'rnatish dialogini ko'rsatadi. Bir bosish + dialog. Foydalanuvchiga «avtomatik
yangilanadi» deb aytmang. Jim yangilanishni faqat Play Market beradi.

> **2026-10-22 Play code audit (newer):** [Play release code audit and Data Safety checklist](docs/GOOGLE_PLAY_RELEASE_AUDIT_2026-10-22.md). Follow the new audit's test and signing gates before any Play submission; this older checklist is not proof of live release status.

## Google Play API submission (manual opt-in)

Qisqa yo‘l (production):

1. `Android Play preflight` ni `build-only` bilan `main` dan ishga tushiring va yashil bo‘lishini kuting (~70 daqiqa).
2. `main` dan `production`: `expected_version_code`, `source_run_id`, `source_commit_sha` (1-qadamdagi run) va `PUBLISH production`.
3. Google ko‘rib chiqadi; ochiq sahifadagi versiya almashganda reliz chiqqan bo‘ladi.

- `Android Play preflight` → `auth-check` uses only the live alpha GET endpoint; it does not open an edit or change the closed test. Requires `ANDROID_PLAY_UPLOAD_SERVICE_ACCOUNT_JSON`. Successful read is not proof of write permission or production access.
- `build-only` remains the default; signed AAB and readiness report remain in Actions artifacts. Direct/R2 publishing continues through the existing separate Android release workflow.
- For an explicitly approved closed-test update, review Play Console Publishing overview: no pending/review/draft changes; keep the existing tester enrollment and active track; do not make concurrent Console edits. Only then enable repository variable `ANDROID_PLAY_UPLOAD_ENABLED=true`. Production additionally requires explicit `ANDROID_PLAY_PRODUCTION_ENABLED=true`; Google production access is already there.
- Run from `main`, choose `closed-testing` or `production`, provide the exact approved versionCode and type `PUBLISH alpha` or `PUBLISH production`. This authorizes submission of that release. Build, regression tests, signatures and artifact hash must pass before any edit. A successful upload/commit is not a public release; Google review and managed publishing are separate. Do not retry an uncertain commit before checking the Console. An already uploaded matching AAB can be reused; if rebuilt bytes differ, the workflow rejects the same versionCode rather than replacing it. To submit an earlier verified AAB without rebuilding, set `source_run_id` and `source_commit_sha` to its exact successful same-repository manual Play preflight run and commit. Source must be main or a release/play-closed-testing-X.Y.Z branch. The workflow rechecks provenance, the readiness-report hash and versionCode, and the pinned signing certificate; it never executes artifact content. Leave both source fields empty to build from current main. An expired artifact cannot be reused. The owner explicitly approves every update. Check Publishing overview for pending changes before the first API submission.
- The existing production history mirror remains separate and disabled until explicitly configured. It expects `ANDROID_PLAY_SERVICE_ACCOUNT_JSON` (prefer separate read-only account) and `ANDROID_PLAY_RELEASE_SYNC_ENABLED=true`; submission never writes the published release ledger. The app has been published in production, so the owner may now decide to enable it; it changes when Play learners are asked to update. Verify R2 mirror and live Play Core availability before claiming force-update acceptance.
- Google API reference: https://developers.google.com/android-publisher/concurrency-considerations and https://developers.google.com/android-publisher/api-ref/rest/v3/edits/commit. The script commits with `ERROR_IF_IN_REVIEW` and does not automatically retry writes.
