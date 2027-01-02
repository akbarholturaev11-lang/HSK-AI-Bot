# Android — AI uchun kontekst

Bu fayl Android kodi, oqimlari va hozir tekshirilishi kerak bo‘lgan holatlar
uchun kontekst beradi. Release amallari alohida `ANDROID_RELEASE_CHECKLIST.md`
da. Sana bilan yozilgan bo‘limlar tarixiy yozuv: eski branch, release,
production config yoki taskga berilgan ruxsatni bugungi holat deb olmang; yangi
ishdan oldin tegishli source va amaldagi policy’ni tekshiring. Doimiy project
kontekst `PROJECT_MEMORY.md`da saqlanadi, u sanali changelog emas.

---

## 1. Ilova nima va qayerda

Native Kotlin/Compose klient, `android/` papkasida. Bot, Mini App, macOS va
Windows bilan **bir xil backend** va yagona `users.id` akkaunti, obuna va
progress. Google/Apple orqali Telegramsiz hisob ochiladi; boshqa kirish usuli
mavjud hisob profilidan aniq ulanadi. Email tengligi hisoblarni birlashtirmaydi.
Kirish — `LinkScreen` dagi uchta karta: Telegram (kodsiz,
botdagi bitta tasdiq), Google va Apple (server taklif qilsa).

Google/Apple bilan ochilgan hisobga profilidan Telegram keyin ulanishi mumkin:
ilovadagi sessiya va o‘rnatishga bog‘langan so‘rov bot shaxsiy chatida alohida
tasdiqlanadi. Boshqa hisobning Telegram’i ko‘chirilmaydi; ulangan Telegram
o‘qish uchun ko‘rsatiladi. Yangi user yoki sessiya yaratilmaydi, mavjud Pro,
progress va Voice/AI sarfi saqlanadi. Oynani yopish kutilayotgan so‘rovni bekor qiladi.

Direct APK’da Pro va alohida HSK 3.0 xaridi mavjud chek/admin oqimi bilan
`users.id`ga yoziladi. Referral kodi yangi hisob yaratilishidan oldin qabul
qilinadi; bonus va chegirmaning mavjud shartlari saqlanadi. Play o‘zida hozircha
xaridsiz, shu hisobdagi kirish holatini o‘qiydi. Limit oynasida server
`pro_in_browser` bersa (alohida kalit `play_button` + TJ/UZ/RU/CN vaqt zonasi),
`Kirishni tekshirish` o‘rnida `Pro olish` turadi va telefon brauzerida shu
hisob bilan obuna oynasi ochiladi; kalit yopiq bo‘lsa ekran avvalgidek.
Kunning oxirgi bepul darsidan keyin server Telegrami ulangan Play o‘quvchisiga 3 kunda ko‘pi bilan
bitta xabar yuboradi (`play_limit_note.py`, kalit `play_telegram`); ilova bu haqda hech narsa bilmaydi.
Direct’da shu limitda server `offer` bersa `ProOfferSheet` chiqadi, bermasa
avvalgi to‘lov oynasi. Javobda `video` bo‘lsa, `Rolik ko‘rish: +1 dars` tugmasi `RestoreVideo` ni ochadi va
server bitta darsni qaytaradi (faqat Direct). Qoida faqat serverda: `app/services/pro_offer.py`. Kurs sarlavhasidagi kunlik
maqsad aylanasi olib tashlangan; o‘rnida server `lesson_limit.icon` bersa toj
(`LimitCrown`) turadi va shu oynani ochadi, Play’da esa qolgan darslar sonini aytadi. Universal o‘zgarishlarni
`main`/production’ga chiqarish hali bloklangan; qabul shartlari
`docs/UNIVERSAL_NATIVE_ACCOUNTS.md`da.

**Ikkita flavour, va bu farq muhim:**

| | `direct` | `play` |
|---|---|---|
| Kanal | bot, sayt, Telegram | Google Play |
| Ilova ichida tashqi to'lov | bor | **yo'q** |
| O'zini yangilash | bor | **yo'q** |

Farq runtime flag emas, **alohida source set**: `src/direct/` va `src/play/`.
Ya'ni Play build'da u kod umuman **kompilyatsiya qilinmaydi**, yashirilgan emas.
Google ikkalasini ham taqiqlaydi, shuning uchun shunday.

`android/tools/check_flavor_parity.py` ikkala flavour bir xil nomlarni bir xil
parametrlar bilan e'lon qilishini majburlaydi — `src/main` ularni qaysi
build'da ekanini bilmay chaqiradi.

## 2. Source holati (live release tasdig‘i emas)

- Source versiya: `android/app/build.gradle.kts` tepasidagi `appVersionName` /
  `appVersionCode`. Yangi release uchun `appVersionCode` oshiriladi. Workflow
  past code’ni rad etadi, lekin teng code’ga faqat byte-identical mavjud
  artifact rerun’iga ruxsat beradi; yangi build’da teng code’ni oldini
  oladigan alohida qat’iy guard yo‘q. Chiqarishdagi aniq qadamlar
  `ANDROID_RELEASE_CHECKLIST.md`da.
- Release signing: workflow himoyalangan GitHub Actions secrets orqali
  keystore va parol kutadi; kutiladigan secret nomlari va release tekshiruvi
  `ANDROID_RELEASE_CHECKLIST.md`da. Source fayllar secret qiymatlari mavjud
  yoki to‘g‘ri sozlanganini isbotlamaydi; credential qiymati yoki joylashuvini
  kontekst hujjatlariga yozmang.
- APK tarqatish workflow’da optional R2 publish va backend release manifesti
  orqali boshqariladi. Manifest sozlanmagan yoki yaroqsiz bo‘lsa, hujjatdagi
  bot-admin fallback ishlatilishi mumkin. Joriy bucket, public URL va
  production manifest qiymatini repo kodi tasdiqlamaydi; release holatini
  `ANDROID_RELEASE_CHECKLIST.md` va hosting sozlamalaridan tekshiring.
- Yo'l bitta: bot profilidagi «📱 HSK AI ilovalari» → Mini App profilidagi
  karta (`?tab=profile&desktop_download=1`, karta fokuslanadi) → Android
  chipi (`POST /api/miniapp/event` → `android_apk_to_chat`) → Mini App
  yopiladi, APK chatga tushadi. Yangi (PR #300, prod'da yoqilmagan): Admin
  PWA ilova reklamasi sozlamasiga Google Play havolasi kiritilsa (faqat
  `play.google.com/store/apps/details?id=com.pomp.hskai`), shu chip va Mini
  App taklifi Play sahifasini ochadi (`android_play_opened` → Android
  cooldown va funnel `play_opened`); havola bo'sh bo'lsa yuqoridagi APK yo'li
  o'zgarmaydi. Tafsilot: `docs/TELEGRAM_PWA_ANDROID_HANDOFF_CONTEXT.md`.
  `/android` buyrug'i va eski xabarlardagi
  `android_app:get` tugmasi ham ishlaydi. Saytdagi `/desktop-download` sahifasi
  Android uchun direct linkni faqat joriy release’da download URL mavjud
  bo‘lsa ko‘rsatadi; u Telegram `file_id`ning o‘zi bilan link yasamaydi va
  URL albatta R2 bo‘lishi shart emas. Backendning stable route’i
  `/downloads/android`; joriy release manbasi `ANDROID_RELEASE_CHECKLIST.md`da.
- Android update policy (PR #247; Direct'da jonli, Play tarixi mirror'i o‘chiq, 2026-12-26): Admin PWA sozlamasidagi 1–4 tanlov haqiqatan **e’lon qilingan release** sonidir, `versionCode` farqi emas. Direct R2 `android/latest.json` ichidagi `published_version_codes` tarixidan oladi va avvalgi APK installerini saqlaydi. Play esa Google Play Developer API’ning production track ma’lumotidan faqat tasdiqlangan release’larni R2’dagi alohida `android/play-releases.json`ga mirror qiladi (`android-play-release-mirror.yml`, opt-in). Play Core faqat Google Play orqali hozirgi qurilmaga mavjud yangi versiyani tasdiqlasa Immediate Update ochiladi. Eski tarix yetarli bo‘lmasa yoki Play sync yoqilmagan bo‘lsa, noto‘g‘ri lock qilinmaydi. Yangi qoida faqat yangilangan Android binary’dagi mijozlarda ishlaydi.
- Yangi (Learning Loop, OpenSpec 3.4, hali release qilinmagan; production rejimi OFF):
  ilova xarita, dars va yakun so‘rovlarida `learning_loop_v1` capability’ni
  e’lon qiladi. Server `ab` rejimida darsga bitta sahna yoki missiya qo‘shadi;
  u indeks, ball, yurak va resume’ga tegmaydi. Dars `event_id`si endi oddiy
  UUIDv4. Natija ekrani 2 qadamdan iborat, fonda nur o‘rniga yumshoq yorug‘lik.
  Profile’da aniqlik halqalari o‘rnida «So‘zlarim» bloki turadi. Tafsilot:
  `openspec/changes/unified-learning-loop-experiment/design.md` («Android client»).
- Yangilanishdan xabar berish (faqat `direct`, majburiy oynadan alohida): ilova ochilganda va kuniga bir
  marta fonda `…/android-update/check` so'raladi (`UpdateWatch`). Har release
  uchun **bitta** bildirishnoma (`app_updates_alerts` kanali, `UpdateNotices`), va
  `versionCode` farqi ≥ 2 bo'lsa tab paneli ustida yopib bo'lmaydigan qator
  (`AppUpdateBanner`); farq 1 bo'lsa yangilanish faqat profildagi kartada
  ko‘rsatiladi. Bu faqat ixtiyoriy xabar/banner threshold’i; majburiy
  yangilash oynasi real nashr qilingan release tarixi bilan hisoblanadi.
- Release avtomati `.github/workflows/android-release.yml` orqali qo‘lda
  (`workflow_dispatch`) boshlanadi. Workflow’da `main` branch bilan cheklov
  yo‘q; manifestdan past `versionCode` rad etiladi. Release tanlash, publish
  va live holat uchun `ANDROID_RELEASE_CHECKLIST.md`ga qarang — eski Actions
  natijalari, signing secret’lar yoki production sozlamalari bu faylda
  current fact sifatida saqlanmaydi.
- Google Play: ilova hammaga ochiq (production), 2026-12-26 da ochiq sahifada
  1.7.35 turgan edi. Hozirgi versiyani sahifadan o‘qing:
  `play.google.com/store/apps/details?id=com.pomp.hskai`. Chiqarish yo‘li
  `ANDROID_RELEASE_CHECKLIST.md`da.
- Android 8–11 da 1.7.36 gacha Direct ilova o‘zini yangilay olmaydi
  (`UpdateDownload.mayExpedite`, 1.7.38 da tuzatilgan). Majburiy yangilash
  bunday telefonni qulflaydi; chiqish yo‘li botdagi `/android` fayli.


## 3. Tarixiy ochiq masalalar — avval qayta tekshiring

Quyidagi holatlar avvalgi auditda ochiq edi. Yangi vazifada ularni bugungi
defect deb taxmin qilmang: main source, test va kerak bo‘lsa haqiqiy release
bilan qayta tasdiqlang. 2026-09/10 tuzatishlar, CI natijalari, eski branch
va push ruxsatlari, APK tarqatish va barcha tafsilotlar
[to‘liq Android tarixida](docs/archive/android/ANDROID_CONTEXT_HISTORY_2026-10-18.md).

### Qayta tekshirilishi kerak bo‘lgan tarixiy bandlar

- Desktop (`desktop/ui/js/lesson.js`, `selectPair`) juftlik mashqini hali
  eski usulda baholaydi: bitta xato bosish kartani ochkosiz qoldiradi va
  mistake yozadi. Mini App va Android (3.20) bunday qilmaydi.
- Android'da `Yodlash` ekrani yo'q.
- Darsni tugatish hali ham internet talab qiladi; offline'da retry CTA'ga
  tushadi. Navbatga qo'yib keyin yuborish yo'q.
- Egasi tanlagan release qoidasi: har bir yangi release `versionCode`ni oxirgi
  published qiymatdan kattaroq qiladi; aynan `+1` bo‘lishi shart emas. Aynan
  bir xil APK’ni qayta ishga tushirish mumkin. Workflow past code’ni rad etadi,
  ammo teng code bilan boshqa artifact’ni alohida bloklamaydi; shu sabab yangi
  release oldidan published manifest bilan qo‘lda solishtiring.

## 4. NXT-001 3-guruh (perf-pwa-android-backend): holat, 2026-12-06

Lab: lokal backend (`android/tools/lab/lab_backend.py`), lab CA'ga ishonadigan
QA release build va `android/lab/` UiAutomator testlari — `android/README.md`,
"Lab". Hammasi shu kompyuterda; hisoblar sintetik (990000000–990000999).

**Bajarilgan:**
- 3.2: `reportFullyDrawn` Course'ning birinchi foydali kadrida bir marta
  (`CourseReportFullyDrawnTest`). O'lchovlar quyida.
- 3.3: Course birinchi ochilishi va Tayyor iboralar skeletonlari
  (`CourseFirstOpenSkeletonTest`, `ReadyPhrasesSkeletonTest`).
- 3.4: back/scroll auditi (`PracticeBackStateTest`, `RatingBackStateTest`,
  `ProfileLoadingLayoutTest`).
- 3.5, dublikat so'rovlar: cold start + bitta Course ochilishi
  13 → 8 so'rov direct'da, 11 → 8 play'da (lab server logi; ilovada OkHttp
  event log yo'q, shuning uchun server sanaydi). Ilova oldinga qaytganda va
  Kurs tabi ko'rsatilganda xarita ViewModel'ning o'z yuklashi ustidan yana
  so'ralar edi. Endi `CourseViewModel.refreshOnShow()` ketayotgan o'qishga
  qo'shiladi va 3 s ichida kelgan yangi xaritani qayta so'ramaydi;
  `foregroundReturnObserver` birinchi `ON_RESUME`ni qaytish deb sanamaydi.
  Testlar: `CourseRefreshQueueTest` (3 ta yangi), `ForegroundReturnsTest`.
  gfxinfo quyida. ANR/crash production'dan o'qildi (quyida).
- 3.6: uch test, `android/lab/` (ikki marta ketma-ket o'tdi, Pixel_8, direct
  QA release): `ProcessDeathTest` (Course va dars ichida Home → `am kill` →
  launcher; dars o'sha qadamda davom etadi), `AccountSwitchTest` (qurilmani
  uzish → boshqa lab hisobi; oldingi daraja/ism/reyting bir kadr ham
  chizilmaydi), `AutomaticReconnectTest` (samolyot rejimi yoqilgan holda
  ochish → o'chirish → "Internet yo‘q" bosilmasdan yo'qoladi). Test topgan
  nuqson tuzatildi: tarmoq almashganda (Wi-Fi ↔ mobil, samolyot rejimi)
  birinchi so'rov tashlab ketilgan tarmoqning pool'dagi socketiga tushib
  "internet yo'q" berardi, chunki API klienti POST ikki marta ketmasligi
  uchun qayta urinmaydi. `NetworkHandover.kt` default tarmoq o'zgarganda
  bo'sh ulanishlarni yopadi (`NetworkHandoverTest`). Burilish (rotation)
  qo'llanilmaydi: `MainActivity` `configChanges` e'lon qiladi.
- 3.7: mahalliy baholash, Pro/trial/limit tuzilmasi, ushlab turilgan javob
  testi; oldin/keyin vaqtlari quyida.
- Ishga tushish splash'i 1 s (egasi, 2026-12-06: "1 s yetarli, 3 s kerak
  emas"). Cold start Golden Logo animatsiyasi tugaguncha ushlanadi, u
  2,92 s edi. Mini App'ning 2 920 ms vaqt shkalasi (tugun, sarlavha, oltin
  yaltirash) o'zgarmaydi; Compose uni `LAUNCH_PLAY_MS` = 1000 ms ichida
  o'ynaydi (`HskBrandLoader.kt`), ikki tebranish 195 va 654 ms'da.
  Jiringlash (2,8 s) kesilmaydi: oxirigacha chalinadi va o'zini bo'shatadi
  (`HskLaunchFeedback`). Testlar: `HskLaunchTimelineTest` (unit),
  `HskLaunchSplashTimingTest` (androidTest), `tests/test_launch_feedback_contract.py`.
  PWA/Telegram Mini App 2,92 s qoladi. Muqobil: ulanmagan 1 150 ms
  `HskLaunchMark` ("Knot Thread"). `MainActivity.kt` izohidagi "2,920ms"
  eskirdi; fayl monitoring kuzatuvida bo'lgani uchun tegilmadi.

**O'lchovlar (2026-12-06).** Usul:
- Qurilma: Pixel_8 AVD (API 36, 2 GB, 4 yadro, `-gpu host`). Host 8 yadro,
  16 GB, boshqa sessiyalar bilan umumiy (load 8–12). Raqamlar emulyatorniki:
  solishtirish uchun, mutlaq qiymat emas.
- Build: QA release (`-PPOMP_QA_RELEASE=1`, 1.7.29-qa), lab backend TLS bilan
  (`https://10.0.2.2:8443`), Lab A (990000001). "Oldin" = 5442cfa0 +
  `ReportDrawnWhen` o'lchov ilgagi; "keyin" = 62917566 (#371).
- Har qator 10 ishga tushirish, ABBA tartibda (oldin→keyin, keyin→oldin,
  5 tadan); median (p90), ms.
- Cold: `am force-stop` + `am start -W`. TotalTime = birinchi kadr; fully
  drawn = logcat "Fully drawn"; PSS = `dumpsys meminfo` 8 s'dan keyin;
  so'rov va baytlar lab serverda sanaldi.
- Warm: API 36 emulyatorda shell'dan warm start yaratib bo'lmaydi
  (`always_finish_activities` e'tiborsiz, `MainActivity` singleTask,
  `am stack remove` jarayonni o'ldiradi). O'rniga HOT (Home → `am start`).
- Animatsiya: emulyatorda uchala animation scale 0 edi; bunda splash darhol
  tugaydi. Oldin/keyin jadvallari scale 0 da (splash ta'sirisiz), splash va
  gfxinfo scale 1 da (foydalanuvchi ko'radigan holat). Keyin 0 ga qaytarildi.

3.2, Pixel_8, oldin → keyin:

| Flavour | Cold TotalTime | Cold fully drawn | Hot TotalTime | So'rov | Yuklab olingan | PSS |
|---|---|---|---|---|---|---|
| direct | 1072 (1482) → 1286 (2019) | 2972 (3402) → 3222 (4541) | 363 (491) → 540 (820) | 13 → 8 | 15,6 → 8,8 KB | 56,5 → 55,8 MB |
| play | 1192 (1438) → 1252 (1700) | 3255 (3623) → 3110 (3555) | 348 (550) → 440 (619) | 11 → 8 | 14,8 → 8,8 KB | 56,0 → 55,5 MB |

Cold farqlari tasodifdan ajralmaydi (permutatsiya testi p = 0,46–0,70). Hot:
direct p = 0,04, play p = 0,12; 6 ta solishtirishga tuzatilgach ahamiyatsiz.
Har o'rnatishdan keyin blok ichida isinish trendi bor (kompilyatsiya holati
`verify`). "Oldin"dagi dublikatlar: `course/map`, `profile`, `trial/status`
ikki martadan; "keyin"da dublikat yo'q.

Splash, Pixel_8, cold, 10 run, main (bc66c73c) → main + 1 s splash:
- scale 1: fully drawn direct 4933 (5398) → 3510 (3880), play 4892 (5965) →
  3522 (4037); −1,4 s, ikki taqsimot ustma-ust tushmaydi. TotalTime
  o'zgarmagan (~1,3 s).
- scale 0: farq yo'q (splash baribir sakraydi).

Sekin 4G, Pixel_8, direct, scale 0. Emulyatorning `network delay/speed`
buyrug'i bu API 36 obrazida TCP vaqtini o'zgartirmadi (Wi-Fi'da ham, eth0'da
ham; `nc -z` bilan tekshirildi). Shuning uchun PWA lab'ining slow 4G'si
(RTT 150 ms, 1,6 Mbps pastga, 750 kbps yuqoriga) host'da, lab serveri
oldidagi TCP proxy bilan berildi (TLS ulanishi 0,04 → 0,36 s).
- Matritsa, 2 raund (ABBA va BAAB), har build 20 run: TotalTime 1059 (1456)
  → 1359 (3258), fully drawn 3447 (3915) → 4170 (6157); so'rov 10 → 9,
  yuklab olingan 14,1 → 8,9 KB. Farq bloklar bo'yicha barqaror emas
  (birinchi juftlikda "keyin" tezroq), host load o'lchov davomida 18 → 8.
- Tekshiruv, har build 8 run (4 talik ABBA), qurilma va server voqealari bitta
  vaqt o'qida: birinchi kadr 1170 → 1112, onboarding javobi 3461 → 3408,
  fully drawn 3567 → 3501. Regressiya yo'q.
- Vaqt qayerga ketadi (median, `am start`dan): birinchi kadr ~1,1 s;
  refresh serverga ~2,4 s yetadi (TCP + TLS + so'rov); keyin refresh →
  bootstrap → assistant/status → course/map + onboarding ketma-ket, har biri
  bitta RTT; onboarding javobi ~3,4 s; fully drawn ~3,5 s.

Baseline profile qarori (3.2 qoidasi: cold warm'dan 40% dan ko'p uzun
bo'lsa va trace JIT/class loading ustunligini ko'rsatsa). Bir xil "keyin"
APK, cold, 10 run, scale 0: `verify` (sideload qilingan APK holati) →
`speed` (hammasi AOT, baseline profile yetishi mumkin bo'lgan shift):
TotalTime 1294 (1452) → 1086 (1534), −16%; fully drawn 3453 (3919) → 2719
(3487), −21%; PSS 59 → 87 MB. Cold HOT'dan ~2,4 barobar uzun, lekin JIT
ulushi birinchi kadrning ~1/6 qismi, ustun emas: profile qo'shilmadi.
Direct APK (bot orqali) cloud profile olmaydi; ~0,2 s keyingi imkoniyat
sifatida qoladi.

3.5 gfxinfo, Pixel_8, direct, scale 1. Har o'tishda 6 marta pastga/yuqoriga
fling, 10 o'tish (ABBA); median, ms:

| Ekran | Kadrlar | Janky % | p50 | p90 | p95 | p99 |
|---|---|---|---|---|---|---|
| Course, oldin | 462 | 52,6 | 57 | 101 | 131 | 175 |
| Course, keyin | 463 | 51,7 | 57 | 99 | 121 | 150 |
| Lug'at, oldin | 424 | 29,1 | 39 | 65 | 81 | 115 |
| Lug'at, keyin | 374 | 31,8 | 40 | 69 | 83 | 150 |

Oldin va keyin bir xil: 3-guruh aylantirish kodiga tegmagan. Mutlaq
qiymatlar ortiqcha yuklangan host'dagi emulyator GPU yo'liniki (host load
~10, swap 11 GB); haqiqiy telefon raqami emas.

3.7, Pixel_8, direct, Xatolarim takrori, 12 savol, median "Tekshirish" →
verdict:

| Holat | Oldin | Keyin |
|---|---|---|
| Oddiy | 225 ms | 170 ms |
| Javob so'rovi 3 s ushlangan | 3245 ms | 168 ms |

Bosishning o'zi ~70–100 ms. Limit oynasi (bepul hisob, limit tugagan,
`/api/v3/android/subscription/` so'rovlari 3 s ushlangan, 2 run har build):
sarlavha 1,6–3,9 s (`review/start` 403 javobidan keyin chiziladi, obuna
so'rovlarini kutmaydi), narxlar 7,2–8,4 s, "yuklanmoqda" matni hech bir
runda yo'q. Bu oynaning kodi 3-guruhda o'zgarmagan.

Past profil, `HSK_LowEnd_API36_20261130` (API 36, 2 GB, 2 yadro, 720×1280,
320 dpi), xuddi shu usul, oldin → keyin:

| Flavour | Cold TotalTime | Cold fully drawn | Hot TotalTime | So'rov | Yuklab olingan | PSS |
|---|---|---|---|---|---|---|
| direct | 990 (1148) → 902 (1322) | 2513 (3118) → 2800 (3397) | 265 (337) → 272 (357) | 12 → 8 | 15,8 → 8,9 KB | 55,1 → 54,6 MB |
| play | 1008 (1863) → 876 (1020) | 2636 (3758) → 2675 (2937) | 254 (323) → 278 (380) | 11 → 8 | 14,9 → 8,9 KB | 54,7 → 54,0 MB |

Farqlar tasodifdan ajralmaydi (p = 0,20–0,86). Bu AVD raqamlari Pixel_8'dan
past chiqdi: u host yengilroq paytda (load ~6) o'lchandi va GPU host'niki;
"past profil" bu yerda faqat RAM va yadrolar soni.

Splash, past profil, direct, scale 1, cold, 10 run, main → main + 1 s
splash: fully drawn 5096 (5329) → 3622 (5966), −1,47 s; TotalTime 1298 →
1308.

gfxinfo, past profil, direct, scale 1, 6 o'tish (ABBA, 3 tadan); median:

| Ekran | Kadrlar | Janky % | p50 | p90 | p95 | p99 |
|---|---|---|---|---|---|---|
| Course, oldin | 475 | 41,6 | 47 | 89 | 107 | 150 |
| Course, keyin | 464 | 43,1 | 48 | 89 | 105 | 150 |
| Lug'at, oldin | 428 | 23,5 | 32 | 57 | 69 | 133 |
| Lug'at, keyin | 420 | 29,5 | 35 | 63 | 69 | 103 |

Lug'atdagi farq tasodifdan ajralmaydi (p = 0,11; 1-blokda 21,6 va 23,6%),
Pixel_8'da ham yo'q. Bu AVD host swap ~10 GB bo'lganda ikki marta qotdi
("Process system isn't responding"); jadval qayta yuklangandan keyingi toza
run'dan.

3.7, past profil, direct, 12 savol, median "Tekshirish" → verdict: oddiy
228 → 142 ms; javob so'rovi 3 s ushlangan 3237 → 158 ms. Limit oynasi
faqat Pixel_8'da o'lchandi (bepul, limiti tugagan hisob kerak; Lab A'da
trial bor).

Egasining telefoni: berilmagan.

ANR/crash (3.5), production, 2026-12-07 (egasi ruxsat berdi; faqat-o'qish
tranzaksiyasi, `railway connect Postgres`, faqat sonlar, user id chiqmadi).
Play vitals berilmagan. Intake rejimi `MONITORING_MODE=all`.
- `diagnostic_incidents`da Android `crash_uncaught` / `crash_native` / `anr`:
  0 ta. Android bo'yicha butun jadvalda bitta incident: `voice_practice`
  `live_session_failed` / `live_connection_lost`, 1 marta, 1.7.35, 2026-12-03.
  Taqqoslash uchun iphone_pwa 7 incident (19), server 5 (16).
- Qamrov kichik, shuning uchun "crash yo'q" degan xulosa chiqarib bo'lmaydi.
  Hisobotchi (`AndroidDiagnostics.reportExitReasons()`) main'ga 2026-11-13 da
  kirdi (e7e6641a). R2 direct APK oxirgi marta 2026-11-05 da nashr qilingan:
  1.7.29 (60), 503730e5, hisobotchisiz. 2026-11-27/28 dagi release run'lari
  ham 1.7.29 (60) edi va APK nashr qilmadi. `desktop_devices` (revoke
  qilinmagan, Android): oxirgi 7 kunda 24 qurilma — 18 tasi 1.7.29, 1 tasi
  1.7.21 (ikkalasi hisobotchisiz), 3 tasi 1.7.35, 2 tasi 1.7.32 (ikkalasi
  hisobotchili; `qa/play-direct-apk-1.7.32-63` va `-1.7.35-66` QA
  branchlaridan, main'da emas); 30 kunda 1.7.29 da 47 ta. Hisobot yuborishi
  mumkin bo'lganlar ~5 qurilma, 4–5 kun.
- Exit reason'larning birinchi ishga tushishi faqat belgini qo'yadi
  (`ExitReasons.report`), shuning uchun yangilanishdan oldingi ANR/crash'lar
  kelmaydi.
- Xulosa: tuzatiladigan "top offender" topilmadi; 3.5 bo'yicha kod
  o'zgarmadi. Haqiqiy signal hisobotchi bor build ko'pchilikka yetgach
  (keyingi direct/Play release) yoki Play vitals bilan keladi — o'shanda shu
  so'rovni qayta o'qish kerak (so'rov: incidentlar `platform='android'` va
  `failure_code IN ('crash_uncaught','crash_native','anr')`, receipt'lar
  versiya/kanal bo'yicha, qurilmalar `desktop_devices` versiya bo'yicha).

**Ko'rilgan, tuzatilmagan:**
- Cold start'da splash'dan keyingi to'siq — auth zanjiri.
  `authRepository.bootstrap()` birinchi kadrdan keyin `LaunchedEffect`da
  boshlanadi; refresh serverga birinchi kadrdan ~0,75 s keyin yetadi
  (Keystore shifri, OkHttp/TLS init), keyin bootstrap, xarita va onboarding.
  Pixel_8, scale 0: birinchi kadr 0,97 s, auth 1,82 s, fully drawn 2,40 s.
  Sekin 4G'da zanjir (refresh → bootstrap → assistant/status → xarita va
  onboarding) har qadamda bitta RTT qo'shadi: birinchi kadrdan fully drawn
  gacha ~2,4 s.
  Taklif (auth oqimi, egasining roziligi kerak): bootstrap'ni `onCreate`da
  boshlash va/yoki keshdagi hisob va xarita bilan Course'ni darhol ko'rsatish.
- Limit oynasida narxlar ikki ketma-ket so'rovni kutadi: `lava/overview`,
  keyin `checkout/overview`.
- Refresh token aylanishi: server refresh'da tokenni almashtiradi va oldingi
  token qayta kelsa sessiyani butunlay bekor qiladi
  (`desktop_auth_service.py`, `desktop_refresh_reuse_detected`). Javob
  klientga yetmasa yoki yangi token saqlanmasdan jarayon o'lsa (low-end'da
  refresh 200 dan 170 ms keyin force-stop), keyingi ishga tushish eski token
  bilan 401 oladi va foydalanuvchi hisobdan chiqadi. Real hayotda: tarmoq
  uzilishi yoki ilova yopilishi aynan shu oynaga tushsa. Variantlar (xavfsizlik
  siyosati, egasining qarori): oldingi tokenga bir martalik qisqa imtiyoz
  oynasi yoki yangi tokenni klientda so'rovdan oldin saqlash.
- Emulyator lab'i: host swap ~11 GB bo'lganda emulyator vaqti-vaqti bilan
  qotadi va adb "offline" beradi; o'lchov skriptlari kutib qayta urinadi.
- Tarmoq qaytgach ikkinchi so'rovlar to'plami (course/map, profile, trial,
  smart-reminder ×2): `LaunchedEffect(offline)` qayta yuklashi VM
  yuklashlari ustidan — 3.5 nomzodi.
- Birinchi kirishda bootstrap ×2 (til sinxroni activity'ni qayta ochadi).
- Bir marta: rad etilgan kirishdan keyin onboarding salomi allaqachon
  onboard qilingan hisobga chiqdi; 3 urinishda takrorlanmadi.
- Lab artefakti: uvicorn'ning 5 s keep-alive'i soxta "eskirgan ma'lumot"
  banneri berardi; lab 75 s qo'yadi. Production Railway orqali HTTP/2, qayta
  urinish siyosati o'zgartirilmadi.

## 5. Qayerga qarash kerak

| Nima | Qayerda |
|---|---|
| Ekranlar | `android/app/src/main/java/com/pomp/hskai/feature/*/` |
| Tarmoq modellari | `data/api/AndroidFeatureDto.kt` |
| Retrofit interfeyslari | `data/api/Android*Api.kt` |
| Flavour farqlari | `src/direct/`, `src/play/` |
| Statik tekshiruvlar | `android/tools/check_*.py` — **Gradle'dan oldin ishga tushiring** |
| Import qolib ketishi | `check_unresolved_references.py` — chaqirilgan nom import qilinganini tekshiradi |
| Server tomoni | `app/api/android_*.py`, `app/services/android_*.py` |
| Bosh ekran: 2×1/4×2 seriya vidjeti va holat ikonkasi | `widget/HomePresence*.kt`, `widget/LauncherIcons.kt`; kontrakt `docs/smart-reminders/panda-widgets-icons/HOME_PRESENCE_CONTRACT.md`; ikonka server ruxsat ro‘yxati bilan, odatiy holatda o‘chiq. Haqiqiy activity `AppActivity`; `.MainActivity` endi faqat launcher aliasi, ichki intentlar unga yo‘naltirilmaydi |
| Vazifalar (yopiq, OpenSpec `course-quests-hub`) | `feature/course/Quest*.kt`, sandiq kartada: `TodayPlanCard.kt`. Faqat kurs xaritasida `quests` kelsa ko‘rinadi |
| Do‘stlar (yopiq, OpenSpec `course-friends`) | `feature/rating/Friends*.kt`, `data/api/FriendsDto.kt`. Faqat kurs xaritasida `friends: true` kelsa ko‘rinadi. `https://hskai.app/i/<kod>` ilovada ochilishi uchun serverda `ANDROID_APP_LINK_SHA256` kerak |
| «Davom etamizmi?» va yangi yil maqsadi (yopiq, OpenSpec `early-days-retention`) | Qoidalar: `feature/moments/EarlyDaysPlan.kt`; oynalar: `EarlyDaysSheets.kt`; navbat: `MainActivity` dagi `homeTurn`. Faqat kurs xaritasidagi `moment` (`first_lesson`, `year_goal`) bilan keladi. Darajani `CourseViewModel.startAtLevel` almashtiradi; server rad etsa (409), kurs o‘z holicha ochiladi. Eslatma yoki havola bilan kelgan odamdan so‘ralmaydi. Haqiqiy telefonda hali ko‘rilmagan |
| Lenta va Trenirovka (yopiq, OpenSpec `story-series-training-hub`) | Lenta: `feature/stories/*` (qoidalar `StoriesViewModel`, barmoq `StorySwipe`, video `StoryPlayer` — Media3, kesh ko‘pi bilan 64 MB), Trenirovka: `feature/training/*`, tablar: `MainTab.shown`. Faqat kurs xaritasida `training` kelsa ko‘rinadi, aks holda eski Mashq va AI Voice. Javob telefonda darhol baholanadi, serverga orqadan ketadi. Yuqoriga surish boshqa serialni o‘zining navbatdagi qismidan ochadi, pastga surish oldingi qismga qaytaradi; oxirigacha ko‘rilgan yoki surib yuborilgan qism o‘zi qaytib chiqmaydi, o‘rtasida Lenta yopilgani o‘sha soniyadan bir marta davom etadi (`seen` yo‘li orqali aytiladi); keyingi qismi yo‘q film savolidan keyin sahifa o‘zi buriladi (`StoriesUiState.turns`, `StorySwipe.goOn`), limitga emas; yangisi qolmasa film o‘rnida yozuv va «takrorlash» tugmasi turadi (`StoriesUiState.pick/beside/none`). «Yangi bo‘lim» oynasi (`StoriesNews.kt`) kurs xaritasidagi maslahat bo‘lib keladi va hisobga bir marta chiqadi. Lentadan chiqqanda mavjud fikr oynasi Lenta haqida so‘rashi mumkin (`feature/feedback`, `topic = stories`); javob darhol qabul qilinadi va orqadan yuboriladi. Haqiqiy telefonda hali ko‘rilmagan |
| Darslar orasidagi bekatlar (yopiq, OpenSpec `course-path-steps`) | `feature/course/PathSteps.kt` (ko‘rinishi), `CourseMap.pathSteps`, bosilganda `MainActivity.openPathStep`. Mashq, video va AI suhbat dars orasida turadi, lekin ixtiyoriy. Holatini server aytadi, telefon faqat chizadi. Xarita so‘rovidagi `steps=1` ilova bekatlarni va kunlik rejadagi `story` vazifasini bilishini bildiradi; usiz server ularni yubormaydi. Haqiqiy telefonda hali ko‘rilmagan |
| Eslatma so‘rovlari (yopiq, OpenSpec `course-reminder-optin`) | `feature/optin/*`, `core/notify/ReminderPermission.kt`, tasma uchun `MainScaffold` dagi `topBand`. Faqat kurs xaritasida yoki dars yakunida `optin` kelsa ko‘rinadi; u kelsa, kirgandan keyingi avtomatik tizim oynasi ochilmaydi |
| Onboardingdagi ikki so‘rov (yopiq, o‘sha OpenSpec) | `feature/onboarding/LiOnboardingAsks.kt`: eslatma va vidjet, «necha daqiqa» bilan «urg‘u» orasida. Hisobsiz berilgan javob telefonda saqlanadi (`KeptReports`), kirgandan keyin serverga aytiladi. Vidjet so‘rovi bitta joyda: `widget/WidgetPin.kt`; chizilgan telefon va vidjet: `feature/optin/DrawnPhone.kt` |
| Vidjet Pandalari: 20 ta sahna, «Vidjetga yangi Panda ochildi» oynasi va to‘plam sahifasi (OpenSpec `widget-panda-collection`) | Raqam va qoidalar: `widget/WidgetScenes.kt`; ekranlar: `feature/optin/WidgetSceneScreens.kt`; vidjetda chizish: `HskAiSmartWidget.WidgetContent` (`visual.scene`). Rasmlar `scripts/sync_panda_pose_drawables.mjs` dan chiqadi, qo‘lda tahrirlanmaydi |
| Dars yakunidagi vidjet taklifi va Sozlamalardagi karta (yopiq, o‘sha OpenSpec) | `feature/optin/WidgetOffers.kt`; dars oxirida `LessonCompletionCelebration`, so‘rovdan keyin. Ochiq bo‘lsa, har kungi vidjet oynasi chiqmaydi (`opensByItself`). Qo‘yilgan va olib tashlangan vidjet: `widget/WidgetInstallations.kt` |
| Seriya taymeri: kechki eslatma kartasi (20:00 dan) va vidjetlarning oxirgi soati (23:00 dan) (yopiq, OpenSpec `streak-countdown`) | Bitta qoida: `core/notify/StreakCountdown.kt`. Karta: `StreakCardViews.kt`, `StreakCardWorker.kt`, `StudyNotifications.followStreakReminder`; holati eslatmaning o‘zida turadi, shuning uchun surib yopilgani qaytmaydi. Vidjet: `widget/LastHourViews.kt`, `presence_last_hour_*.xml`. Rasmlar `scripts/streak_countdown_art.mjs` dan chiqadi. Haqiqiy telefonda hali ko‘rilmagan |
| Vidjetlar kunni o‘zi hisoblaydi: yarim tun, internetsiz kun, kechki soatlar, xato telefon soati | Vaqt faqat `core/time/ServerClock.kt` dan (server vaqti + telefon yoqilganidan beri o‘tgan vaqt), telefon soati o‘qilmaydi. Yarim tun: `widget/WidgetDay.kt` = `app/services/home_presence.py` `roll`. Kechki soatlar 16/20/22/23:00: `WidgetVisualResolver.EVENING_STAGES`. Ikkalasi `home_presence_v1.json` testlari bilan bog‘langan. Haqiqiy telefonda hali ko‘rilmagan |
| Rang palitrasi | Mini App bilan bir xil bo'lishi shart, `check_palette_matches_miniapp.py` tekshiradi |
| Offline lug'at | `android/app/src/main/assets/` — so'zlar `hsk-words.js`, chiziqlar `strokes/`, misollar `hsk-examples.json`, qismlar `hanzi-parts.json`, ovoz `audio/words/`. Generatorlar `build_stroke_assets.py`, `build_dictionary_insights.py`, `build_word_audio.py`; tekshiruv `check_stroke_assets.py`, `check_dictionary_assets.py` (3.22) |

## 6. Ishlash qoidalari

- **Statik gate va Gradle tekshiruvlari:** ayni vaqtdagi aniq buyruqlar
  `android/README.md`da. Android CI va release workflow’lari Gradle’dan oldin
  to‘qqizta project-specific statik tekshiruvni ishga tushiradi; CI workflow’lari
  tekshiruvlar ro‘yxati va bajarilish tartibining source of truth’idir. Lokal
  ishda o‘zgarishga mos tekshiruvlarni bajaring, kengroq PR/release gate’larini
  README va workflow’dan oling.
- **Matn qo'shsangiz** — uchta tilda (uz/ru/tg). `check_strings_translated.py`
  buni majburlaydi. Backend kodlari `uz/ru/tj`, Android qualifierlari
  `values/values-ru/values-tg` — `tj` va `tg` farqini `core/i18n/AppLanguage`
  boshqaradi.
- **Release build'ni ishonmang** — R8 kodni o'chiradi. Yangi `@Serializable`
  model yoki reflectiv chaqiruv qo'shsangiz, release APK'da ham sinang.

## 7. Tarixiy material va qabul qilingan qarorlar

Oldingi release'lar, UI, login, dict/offline, botga APK yuborish,
2026-10-04 HSK 3.0/limit regression tafsilotlari **asl matnida**
[arxivda](docs/archive/android/ANDROID_CONTEXT_HISTORY_2026-10-18.md).
Tarixiy operatsion ko‘rsatmalar bugungi production/release holati emas.
Joriy release tartibi: `ANDROID_RELEASE_CHECKLIST.md`; build, source-set
va test: `android/README.md`. Hech qanday dastur kodi bu tozalashda o‘zgarmaydi.
