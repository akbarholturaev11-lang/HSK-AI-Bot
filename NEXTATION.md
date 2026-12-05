# NEXTATION — HSK AI kelgusi ishlar

Bu fayl loyiha egasi kelajakda bajarish uchun saqlagan g‘oya va vazifalarning yagona ro‘yxati. Admin PWA, yangi server, avtomatik eslatma yoki doimiy monitoring talab qilinmaydi.

**Ochiq repo:** bu fayl hammaga ko‘rinadi. Tokenlar, shaxsiy ma'lumotlar va maxfiy biznes g‘oyalarini yozmang.

## Agentlar uchun qoidalar

1. Har yangi ish sessiyasida `AGENTS.md`, `AI_RULES.md` va `PROJECT_MEMORY.md` bilan birga ushbu faylni o‘qing.
2. Egasi yangi topshiriqni aniq bermagan bo‘lsa, ochiq vazifalarni qisqacha aytib, qaysisini boshlashni taklif qiling. Joriy topshiriq aniq bo‘lsa, uni bo‘lmang; faqat tegishli yozuvlarni kontekst sifatida ishlating.
3. Yangi g‘oyani faqat egasining aniq «saqlab qo‘y» yoki boshqa tasdig‘idan keyin yozing. Qisqa maqsad, scope, asosiy xavf va qabul mezonini qayd eting; takror yozuv yaratmang.
4. Taklif va qayd **implementatsiyaga ruxsat emas**. Egasi ruxsat bermasa, ishni boshlamang.
5. Vazifa boshqa agentga topshirilganda uni o‘chirmang: `IN_PROGRESS` holatiga o‘tkazing. Natija tayyor bo‘lgach `VERIFY` ga o‘tkazing. Tekshiruv muvaffaqiyatli va egasi yopishga rozi bo‘lgach, yozuvni faol ro‘yxatdan olib tashlang. Git tarixi qaydni saqlaydi.
6. `main` dagi branch protection, CI va egasi ruxsati talablariga amal qiling. Lokal agent GitHub’dagi eng yangi ro‘yxatni ko‘rishi uchun repozitoriyni sinxronlashtirish kerak.

## Statuslar

- `PLANNED` — tasdiqlangan, hali boshlanmagan.
- `IN_PROGRESS` — egasi ruxsat bergan, amalga oshirilmoqda.
- `VERIFY` — bajarilgan, tekshiruv/yakuniy tasdiq kutilmoqda.

## Kelgusi vazifalar

### NXT-017 — Shoshilinch: PostgreSQL ulanish va Smart Reminder timeout'larining ildiz sababini bartaraf etish
- Status: PLANNED
- Added: 2026-12-05
- Priority: urgent (backend ishonchliligi; avval dalilli audit, keyin tor doiradagi tuzatish)
- Goal: Nima uchun backend baza ulanishini ololmaganini va Smart Reminder statistikasi nega vaqtida yozilmaganini alohida isbotlash, har biri uchun dalil ko‘rsatgan sababni tuzatish.
- Production dalili: 4 dekabr 21:45 (UTC+8) atrofidagi bitta to‘planishda SQLAlchemy 5 asosiy + 3 qo‘shimcha ulanish band bo‘lganini va 10 soniya kutib timeout bo‘lganini qayd etdi. Gemini model sozlamasi o‘qishi shu yerda kutgan va standart modelga qaytgan; u barcha ulanishlarni band qilgani isbotlanmagan. PostgreSQL logida alohida statement timeout bor. So‘nggi deploydan keyin Smart Reminder reconciliation’da 4 timeout qayd etildi: ulanish taxminan 3 ms da olingan, xato commit bosqichida 2 soniyalik umumiy limitga urilgan. Bu eslatma yetkazilmagani yoki ikkala muammoning ildizi bitta ekanini isbotlamaydi.
- Scope: Avval production’da faqat read-only dalil: vaqt va deploy bo‘yicha pool checkout/hold, endpoint va worker parallelizmi, uzoq tranzaksiya, lock, so‘rov rejasi va commit vaqtini solishtiring. Gemini kesh yangilanishi bir paytda takrorlanishi, mavjud sessiya ichida yana ulanish olish, tashqi API kutayotgan paytda tranzaksiya ochiq qolishi, shuningdek Smart Reminder’ning ko‘p bosqichli capture/rollback yo‘lini alohida tekshiring. Yetarli dalil bo‘lmasa sababni `unknown` deb belgilang; zarur bo‘lsa shaxsiy ma'lumotsiz o‘lchov uchun PR taklif qiling. NXT-001 va NXT-016 dagi mavjud mexanizmlarni qayta ishlating; NXT-016 yetkazish siyosatini bu ishda o‘zgartirmang. Pool/timeout’ni ko‘r-ko‘rona oshirmang, yangi servis yoki to‘liq qayta yozish faqat zarurat isbotlansa baholansin.
- Acceptance: Har bir timeout uchun sabab va tasdiqlovchi dalil; tuzatishdan oldin/keyin bir xil staging yukida pool kutishi, uzoq tranzaksiya, commit va timeout’lar taqqoslansin. Majburiy CI, PostgreSQL integratsiya va dars, kirish, Pro/to‘lov hamda eslatma regressiyalari o‘tsin. Tasdiqlangan deploydan keyin bir xil 72 soatlik oynada takrorlanish va Smart Reminder qamrovi solishtirilsin; o‘lchanmaganini muvaffaqiyat deb yozmang.
- Implementation: Faqat kelgusi ish sifatida qayd. Kod, deploy, production sozlamalari yoki alohida xarajat uchun ruxsat emas.

### NXT-001 — HSK AI optimizatsiyasi (PWA + Android + Backend)
- Status: IN_PROGRESS
- Added: 2026-11-18
- Priority: current
- Goal: HSK AI ilovasining tezligi va ishlash samaradorligini yaxshilash.
- Scope: Avval kelishilgan umumiy PWA + Android + Backend optimizatsiyasi; [talablar](docs/PERFORMANCE_BACKEND_PWA_GOALS_REQUIREMENTS.md) va [performance qoidalari](docs/PERFORMANCE_PWA_PROGRESSIVE_LOADING.md) bo‘yicha. Desktop rivojlantirish hozircha scope'dan tashqarida.
- Risks / open questions: Tezlikni yaxshilash auth, kurs, progress, Pro va to‘lov oqimlarini buzmasligi kerak. Realizatsiya bosqichi egasining 2026-11-18 dagi xabariga asoslangan; aniq bajarilgan qismlar va testlar bu qaydda hali tasdiqlanmagan.
- Acceptance: Tegishli performance talablari, platformalararo regression testlari va real o‘lchovlar tekshirilgach `VERIFY` bosqichiga o‘tkaziladi.
- Implementation: Reja — [OpenSpec perf-pwa-android-backend](openspec/changes/perf-pwa-android-backend/tasks.md) (2026-11-22 da to‘liq audit bilan qayta yozildi; tartib PWA → Android → Backend). Bajarildi: PWA chetdan svayp 2 bo‘lim orqaga qaytishi va lug‘at so‘z sahifasi shaffofligi (2.1–2.2), Android lug‘at scroll joyi (3.1), doimiy guard Android va svayp regressiyasini qamraydi (6.1), takrorlanadigan PWA lab profili (1.1, PR #347). Reja 2026-11-22 da egasining qarorlari bilan to‘ldirildi: root-tab jonli peek (a), panda faqat sessiya boshlanishi 300 ms dan sekin bo‘lsa, Test/Xatolar markazlari skeleton bilan. 2026-11-30: PWA o‘lchovlari (1.2–1.4) va PWA guruhi (2.3–2.16) bajarildi, 2.13 shartlar matritsasi bilan tekshirildi; 2.9, 2.13, 2.14 va 2.15 PR #366 orqali main'ga qo‘shilgan, qolganlari main'da. Keyingisi: Android 3.2, 3.5, 3.7; Backend 4.1–4.3, 4.5–4.6; real qurilma QA 5.1. 2026-11-22 da egasining yana 3 talabi qo‘shildi: Lug‘at/Iboralarda yuklanish matni yo‘q, faqat skeleton (2.4); PWA ochilishi tez, sekin bo‘lsa skeleton (2.9); pastga tortib yangilashda aniq masofa, aylanuvchi 🔄 halqa va skeleton bo‘limlar (2.10). 2026-11-23: dars ichidagi shaxsiy takror va Xatolarim javobi serverni kutmaydi — qurilmada baholanadi, keyin yoziladi (2.11; Xatolarim ham darsdek qurilmada — egasi (a), 2026-11-23); Pro/trial/limit oynalari tez va silliq ochiladi (2.12).
- Main audit (2026-12-02): PR #366 main'da (`543c4c4a`); [joriy checklist](openspec/changes/perf-pwa-android-backend/tasks.md) bo‘yicha PWA 1.1–1.4/2.1–2.16 bajarilgan, Android 3.1/3.3/3.4/3.6 va Backend 4.4 belgilangan; qolgan bandlar ochiq. Butun optimizatsiya hali tugamagan.

### NXT-002 — AI Voice: ustozdek tabiiy gapirish va uzilishlarni kamaytirish
- Status: PLANNED
- Added: 2026-11-18
- Priority: normal (NXT-001 dan keyin, egasi o‘zgartirmasa)
- Goal: HSK AI ovozli mashg‘ulotlari haqiqiy xitoy tili ustoziga o‘xshab tabiiy, izchil, tez va uzilishlarsiz o‘tishi; o‘quvchi gapiga moslashib, xatosini foydali tuzatishi.
- Scope: Avval PWA va Android Live Voice kechikishi, gap o‘rtasidagi audio uzilishlari, turn-taking, uzilib-qayta ulanish va audioni buferlashni o‘lchash; keyin ustoz roli va javob uzunligi bo‘yicha prompt/UX yaxshilash; shundan keyin joriy Live modelni kuchliroq muqobil bilan bir xil ssenariylarda solishtirish. Model almashishi oldindan qabul qilingan qaror emas.
- Risks / open questions: Uzilishlarning ildiz sababi hozircha isbotlanmagan; server, tarmoq, VAD, audio playback va model kechikishini ajratish kerak. Kuchliroq model narx yoki kechikishni oshirishi mumkin. Joriy Live kod konfiguratsiyasi production konfiguratsiyasini tasdiqlamaydi.
- Acceptance: Real qurilmada davomli nutq, javob boshlanish kechikishi, audio uzilishlar, noto‘g‘ri interruptlar, qayta ulanish, pedagogik sifat va bir suhbat narxi solishtirilib, regressiya testlari o‘tgach `VERIFY`ga o‘tadi.
- Owner qo‘shimchasi (2026-12-04): Arzon, tabiiy real-time voice API muqobillarini benchmark qiling: birinchi nomzod Alibaba Qwen Omni Flash Realtime, keyin Google Gemini Live va OpenAI Realtime Mini; GPT-Live sifat benchmarki, amaldagi provider esa baseline bo‘lsin. Ish boshlanishida haqiqiy model ID, API mavjudligi, region va rasmiy amaldagi tariflarni tekshiring. Bir xil HSK 3–4 xitoycha dialoglarda (tonlar, talaffuz/grammatika xatolarini tuzatish, darajaga mos javob, barge-in, turn-taking, latency, audio uzilish/reconnect) real qurilmada sifatni solishtiring. 5/10/30 daqiqalik sessiyalarda kirish/chiqish audio, qayta hisoblanadigan kontekst, cache, idle va boshqa billable usage bilan haqiqiy tannarxni o‘lchang; Pro marjasi, kvota/abuse himoyasi, timeout/fallback, maxfiylik va mavjud PWA/Android voice arxitekturasiga mosligini baholang. Natijada dalilli provider tavsiyasi va xarajat limiti bering; GPT-Live darajasidagi sifat yoki oldingi taxminiy narxlar isbotlangan deb qabul qilinmasin. Model migratsiyasi yoki yangi pullik infratuzilma faqat egasi keyin tasdiqlasa boshlansin.
- Implementation: Hozircha faqat rejalashtirilgan; kod o‘zgartirilmagan.
- Main audit (2026-12-02): Mavjud Live Voice kodi bor (`app/static/voice-live.js`, `app/services/android_live_voice_service.py`); bu NXT-002 dagi sifat, uzilish, latency va model/xarajat solishtiruvi yakunlanganini isbotlamaydi. PLANNED saqlansin.

## UI/UX rejadagi tugallanmagan ishlar (2026-11-18 main auditi)

Manba: [HSK_AI_UI_UX_IMPROVEMENTS.md](HSK_AI_UI_UX_IMPROVEMENTS.md); kod ko‘rilgan `main` HEAD: `5bbbf707ad5874284d1a509561abb54ceee48055`.
Bu yozuvlar **takror implementatsiya qilish buyrug‘i emas**. Boshlashdan avval hozirgi `main`, tegishli OpenSpec va loyiha qoidalarini qayta tekshiring. `VERIFY` — asosan amalga oshirilgan, ammo real qurilma/rollout tekshiruvi tugamagan; `PLANNED` — kelishilgan yakuniy UX hali bajarilmagan (qisman mavjud kod qayta ishlatiladi).

### NXT-003 — UIUX-007: Adaptive Learning'ni qurilmada tasdiqlash va rollout
- Status: VERIFY (BAJARILDI — kod main'da; device QA/rollout ochiq)
- Added: 2026-11-18
- Priority: UI/UX rejadagi 1
- Goal: Oddiy dars ichida avvalgi xatolar bo‘yicha shaxsiy tekshiruvlarni xavfsiz ishga tushirish.
- Implemented: Server, PWA va Android oqimlari `main`ga PR #325 orqali qo‘shilgan; `openspec/changes/course-adaptive-lesson-engine/tasks.md` dagi 1–3.5 bandlari bajarilgan deb qayd etilgan.
- Remaining: Shu checklistdagi **3.6** — Safari/Home Screen PWA, Android Play/Direct, HSK 2.0/3.0, UZ/RU/TJ real qurilma QA; **3.7** — shadow → allowlist → percent rollout va egasining production flag yoqish qarori.
- Risks / open questions: Feature flag default OFF; XP, oddiy dars natijasi, xatolar va progressga aralashmasin. Real qurilma va production yoqilishi tekshirilmagan.
- Acceptance: Device QA natijalari, regressiya va xavfsiz rollback isboti; egasi tasdig‘idan keyin yopilsin.
- Implementation: [OpenSpec tasks](openspec/changes/course-adaptive-lesson-engine/tasks.md), PR #325.
- Main audit (2026-12-02): PR #325 merged; `app/api/course_adaptive.py`, `app/services/course_adaptive_lesson_service.py` va Android `LessonAdaptiveReview.kt` main'da; checklist 3.6–3.7 ochiq.

### NXT-004 — UIUX-008: Rasmli talaffuz kartochkalarini tasdiqlash va rollout
- Status: VERIFY (BAJARILDI — PWA/Android/Backend implementatsiyasi main'da, egasi bajarilgan deb tasdiqladi)
- Added: 2026-11-18
- Priority: UI/UX rejadagi 2
- Goal: O‘tilgan xitoycha so‘zni aniq rasm/emoji orqali aytib tekshiradigan kartochkalarni ishonchli ishlatish.
- Implemented: Server reja, PWA/Android deck va kuratsiya qilingan mapping `main`ga PR #326 va #328 orqali qo‘shilgan. `lesson_picture_words.json`ni qayta yaratish shart emas.
- Historical QA / rollout checklist (yangi implementatsiya emas; mustaqil tekshiruv dalili yo‘q): `openspec/changes/course-interactive-flashcards/tasks.md` **3.5** — Android parser/ViewModel unit test, static gates, Direct debug build va emulator; **4.1** — iPhone PWA + Android real ovoz sinovi; **4.2** — allowlist → percent rollout va staging'da flag-off rollback. O‘rganilgan so‘zlar, aniq tasvir semantikasi va HSK darajalari qamrovi ham real darslarda tekshirilsin.
- Risks / open questions: Noto‘g‘ri emoji/so‘z ma'nosi, mikrofondagi aniqlash xatosi, Android emoji glyph va mavjud talaffuz kvotasi; tugallanmagan device acceptance.
- Acceptance: Checklistdagi ochiq bandlar sinov dalili bilan yopilib, egasi tasdiqlasin.
- Implementation: [OpenSpec tasks](openspec/changes/course-interactive-flashcards/tasks.md), PR #326 / #328.
- Main audit (2026-12-02): Egasi 2026-12-02 da bajarilgan deb tasdiqladi. PR #326/#328 merged; `app/static/course-v3.html` (picture_review/cardPictureReview), Android `data/lesson/LessonPlan.kt` (PictureReviewCard) va backend plan checklist 1–3.4 mavjud. 3.5/4.1/4.2 hali checklistda ochiq; production QA/rollout bajarilgan deb uydirmang. Qayta implementatsiya qilmang.

### NXT-005 — UIUX-012: Checkout'dan chiqishda aniq 20% taklif UX'ni yakunlash
- Status: PLANNED (qisman bajarilgan; yakuniy UX/eligibility ochiq)
- Added: 2026-11-18
- Priority: UI/UX rejadagi 3
- Goal: Eligible foydalanuvchi checkout'ni yopmoqchi bo‘lsa bir marta markaziy 20% taklif berish, rad etgach esa keyingi X'da bevosita chiqish.
- Existing: `app/services/pwa_exit_offer_service.py` va Android Lava'da 20% exit-offer ning qismi bor; PWA inline checkout X hozir to‘g‘ridan-to‘g‘ri qaytishga ulanadi, Android Direct manual X ham bevosita yopadi.
- Remaining: PWA va Android qo‘llaydigan checkout yo‘llarida bir xil bir-attempt X → offer → X dismiss → keyingi X exit oqimi; qadamli Back va checkout tanlovlari saqlansin; real server quote bilan chegirma aktivatsiyasi; owner tasdiqlagan **never paid OR never redeemed discount** tarixiy eligibility va repeat-attempt semantikasi, invoice/paid/refund test matritsasi; RU/TJ/UZ va accessibility.
- Risks / open questions: Hozirgi 24 soatlik/consumed offer modeli talab etilgan eligibility bilan bir xil emas. `OR` iqtisodiy jihatdan avval to‘lagan, lekin chegirma ishlatmaganlarga ham 20% berishi mumkin — owner qarori o‘zgarmasdan `AND`ga aylantirilmasin. Play payment policy, double offer va pending invoice saqlansin.
- Acceptance: [UIUX-012](HSK_AI_UI_UX_IMPROVEMENTS.md) dagi 1–8 qabul ssenariysi va server-paid tasdiqlari o‘tsin.
- Implementation: Mavjud checkout/offer kodi; yangi to‘liq UX hali tasdiqlanmagan.
- Main audit (2026-12-02): `app/static/course_v3_data/iphone-pwa-inline-pro.js` requestDismiss/claimExit mavjud; X exit holatida butun oynani yopadi, server `pwa_exit_offer_service.py` 24 soatlik/consumed modeli saqlangan. To‘liq talab bajarilgan emas.

### NXT-006 — UIUX-002: Alohida XP va Streak ekranlari
- Status: IN_PROGRESS (PWA BAJARILDI; Android qolgan)
- Added: 2026-11-18
- Priority: UI/UX rejadagi 4
- Goal: Kurs tepasidagi 🔥 Streak va 💎 XP ko‘rsatkichlaridan har biri alohida **to‘liq ekran** ochsin.
- Existing: PWA'da kurs XP/Streak tugmalari `HskPwaProgress.open('xp'/'streak')` orqali alohida ekran ochadi; `iphone-pwa-progress.js` XP jami/kun/hafta, streak kalendari va maqsadni o‘zgartirishni beradi. `tests/e2e/test_pwa_progress_destinations.py` mavjud.
- Remaining: Android full-screen XP va Streak ekranlari va bosiladigan kurs indikatorlari; PWA'ni qayta yaratmaslik. Platformalararo real qurilma acceptance.
- Risks / open questions: XP valyuta emas; server anti-dedupe va timezone saqlansin. Oldingi `showStreakScreen` level-up ko‘rinishi yangi target detail ekranining o‘rnini bosmaydi.
- Acceptance: [UIUX-002](HSK_AI_UI_UX_IMPROVEMENTS.md) 1–6 mezonlari UZ/RU/TJ va real PWA/Android'da o‘tsin.
- Implementation: PWA bajarilgan (egasi tasdiqladi); Android qolgan.
- Main audit (2026-12-02): PWA `app/static/course-v3.html:4246–4247`, `app/static/course_v3_data/iphone-pwa-progress.js`; Android `CourseScreen.kt:936–965` StatChip hali faqat ko‘rsatkich, click action yo‘q.

### NXT-007 — UIUX-003: Smart Dictionary filter va akkauntga bog‘langan saqlangan so‘zlar
- Status: PLANNED
- Added: 2026-11-18
- Priority: UI/UX rejadagi 5
- Goal: Lug‘at avtomatik joriy HSK 2.0/3.0 versiyasini olsin, yagona level qatori va ⭐ Saved filtri bo‘lsin.
- Existing: PWA `hsk-lugat.html`da versiya/level ikkita filter, Android `DictionaryScreen.kt`da versiya bottom sheet va `DictionaryViewModel.kt`da qo‘lda filtrlash bor; tayyor iboralarda mahalliy favorites mexanizmi mavjud.
- Remaining: Joriy account/course versiyasi asosida default `All levels`, versiyani oddiy lug‘at ekranida qayta tanlamaslik; har so‘zga ☆/★; saved filter; PWA↔Android account-scoped sync uchun minimal xavfsiz API/store (agar mavjud bo‘lmasa), stable word identity va user-switch xavfsizligi.
- Risks / open questions: Tayyor iboralar localStorage'ini so‘zlarga server authority deb ko‘chirmang. HSK 2.0/3.0 kesishadigan so‘zlar yo‘qolmasin.
- Acceptance: [UIUX-003](HSK_AI_UI_UX_IMPROVEMENTS.md) bo‘yicha qayta login, ikki qurilma, HSK switch, qidiruv va empty/error tekshiruvi.
- Implementation: Yakuniy UX hali kodda yo‘q.
- Main audit (2026-12-02): `app/static/hsk-lugat.html:1182–1187` alohida version/level filtrlarini render qiladi; Android `DictionaryScreen.kt` versionFilter/levelFilter ishlatadi. Kelishilgan yagona filter va account Saved sync yakunlanganiga dalil yo‘q.

### NXT-009 — UIUX-005: Profilni ixchamlashtirish, dublikat bloklarni olib tashlash
- Status: IN_PROGRESS (PWA asosiy cleanup bajarilgan; Android va yakuniy QA qolgan)
- Added: 2026-11-18
- Priority: UI/UX rejadagi 7
- Goal: PWA va Android profilda bitta haqiqiy Pro holati/CTA, bitta aniqlik bloki, haftalik streak, bitta «100 dars» achievement va do‘stlar bo‘lsin.
- Existing: PWA'da bitta accuracy, haftalik streak, 100 dars achievement, alohida 30 kun achievement va takror Pro link olib tashlangan; friends va Pro promo root mavjud. Android profilida Pro CTA, Achievements(streak) va promo carousel saqlangan.
- Remaining: Android profilini tasdiqlangan UIUX-005 tartibiga moslash; PWA promo/Pro CTA va access state'lar bo‘yicha yakuniy QA; Liquid Glass va safe-area saqlansin.
- Risks / open questions: Checkout, notification, settings, account va scrolling yo‘qolmasin. UIUX-002 tayyorlanishi bilan mos bog‘lash.
- Acceptance: [UIUX-005](HSK_AI_UI_UX_IMPROVEMENTS.md) profil acceptance va client parity, barcha access state'lar tekshirilsin.
- Implementation: PWA asosiy qismlari main'da; Android parity hali to‘liq emas.
- Main audit (2026-12-02): `app/static/course-v3.html:8226–8265` PWA shartlari; Android `ProfileScreen.kt:275–296` alohida CTA va streak achievement. PWA'ni noldan takrorlamang.

### NXT-010 — UIUX-009: Ikkinchi darajali ikonkalarning ortiqcha fonlarini tozalash
- Status: PLANNED
- Added: 2026-11-18
- Priority: UI/UX rejadagi 8
- Goal: PWA va Android lesson/course/practice/profile da utility ikonkalarning ikki qavat kartochka, qalin doira, takroriy border/dekor fonlarini bir xil qoida asosida kamaytirish.
- Existing: Alohida ekranlarda minimalistik o‘zgarishlar bor, ammo [UIUX-009](HSK_AI_UI_UX_IMPROVEMENTS.md) dagi **ilova bo‘ylab tekshirilgan yagona cleanup** uchun tugallangan acceptance dalili topilmadi.
- Remaining: Aniq screenshot/component inventari, faqat ortiqcha dekorni olib tashlash, touch target va focus/contrast/VoiceOver/TalkBack saqlanishi, PWA/Android visual regression.
- Risks / open questions: Primary CTA va Liquid Glass pastki navigatsiyani bekor qilmang; hamma ikonkalardan fonni ko‘r-ko‘rona olib tashlamang.
- Acceptance: Katta ekranlarda izchil dizayn, mos contrast/press/focus/safe area sinovlari.
- Implementation: Vizual QA talab qilinadi; avtomatik universal CSS almashtirish emas.
- Main audit (2026-12-02): Ayrim ekranlarda cleanup bor; barcha lesson/course/practice/profile utility ikonkalari bo‘yicha to‘liq kod/visual acceptance tasdiqlanmadi. PLANNED saqlansin.

### NXT-011 — PWA JavaScript incident'larini aniqroq guruhlash (monitoring collision)
- Status: VERIFY (BAJARILDI — kod main'da; production tekshiruvi ochiq)
- Added: 2026-11-21
- Priority: high (diagnostika ishonchliligi; joriy release'ni shoshilinch o‘zgartirish uchun ruxsat emas)
- Goal: Bir xil `/iphone-pwa/course` sahifasidagi **turli** `js_uncaught` / `js_rejection` xatolarini bitta incident sifatida noto‘g‘ri birlashtirmaslik; aynan bir xato qaytarilganda esa dedup va occurrence hisobini saqlash.
- Observed: `app/static/course_v3_data/hsk-diagnostics.js` barcha course sahifasi JS xatolarini `feature_code=lessons`, `site_code=course_v3` bilan yuboradi; `app/services/monitoring/intake.py` fingerprint'ni `platform+feature_code+failure_code+site_code` dan hisoblaydi. Natijada boshqa-boshqa JS xatolari bir incident'ga tushishi mumkin. Admin'dagi 2026-11-16 → 2026-11-21 (2 occurrence, 2 account) bitta asl xato qaytganini isbotlamaydi. U yerda exception nomi, sabab va kod manzili qayd etilmagan; ildiz sababni taxmin bilan to‘ldirmang.
- Scope: Avval haqiqiy `DiagnosticReceipt` sample/retention va JS reporter→intake→Admin zanjirini audit qiling, optional source `error_name`, `reason_code`, allowlisted `asset_id`/line yo‘qolish sababini isbotlang. Keyin minimal, server-owned va privacy-safe incident identity strategiyasini tanlang: mavjud qat'iy allowlist bilan tasdiqlangan exception/source dalili bo‘lsa turli xatolar ajralsin; yetarli dalil bo‘lmasa bu holat `unknown/aggregated` sifatida aniq ko‘rsatilsin, soxta aniqlik qo‘shilmasin. `asset_version`/build o‘zgarganda bir xil xatoni keraksiz bo‘lib yubormaslik, eski incident/receipt, reopen/resolve, dedup, rate-limit, Push va Analytics kontraktlarini saqlash shart. PWA ustuvor; Android va Telegram monitoring regressiyasi ham tekshirilsin.
- Risks / open questions: Raw exception message, raw stack, URL, user content, token yoki PII'ni fingerprint, DB, Admin yoki loglarga qo‘shmang. Client yuborgan arbitrary fingerprint'ga ishonmang. Bir xil location'dagi turli runtime sabablar, source-map yo‘qligi va iOS/WebKit inline/cross-origin xatolari uchun aniq fallback siyosatini hujjatlashtiring. Diagnostika sample'ining yo‘qligi production rollout/migration yoki allowlist sababmi — tekshirishsiz taxmin qilmang.
- Acceptance: (1) Bitta PWA route'dagi ikki alohida, allowlist orqali ishonchli ajratiladigan JS exception ikkita incident hosil qiladi; (2) bir xil xato qayta kelganda bitta incident va to‘g‘ri occurrence count; (3) metadata yetishmaganda xavfsiz va ochiq `unknown` holat; (4) resolved/reopened, old-version compatibility, retry/dedup, Admin detail va Apple Push spam cheklovlari buzilmaydi; (5) WebKit/Chromium + backend integration/CI testlari, production'ga chiqishdan oldin staging/device acceptance.
- Implementation: 2026-11-22 — server fingerprint'iga JS xatolari uchun allowlist'dagi `error_name` + `reason_code` + asosiy `asset_id` qo‘shildi (line/version yo‘q), reporter coalescing kaliti ham shunga moslandi, Admin qatorida xato nomi/fayl yoki «Номаълум» ko‘rinadi; migratsiya yo‘q. Tafsilot: [MONITORING_CONTEXT](docs/monitoring/MONITORING_CONTEXT.md) «Incident identity». Qolgani: staging va real iPhone/Telegram qurilmada tekshiruv, production receipt'larini ko‘rish, egasining yopish tasdig‘i.
- Main audit (2026-12-02): `app/services/monitoring/intake.py:144–164` js_identity va `app/static/course_v3_data/hsk-diagnostics.js:413–417` coalescing mos; production receipt va real qurilma dalili alohida.

### NXT-013 — Android Widget Events: takrorlanuvchi HTTP 422 va telemetriya navbati bloklanishi
- Status: VERIFY (BAJARILDI — PR #351 main'da; production trend ochiq)
- Added: 2026-11-22
- Priority: high (Android widget/notification telemetriyasining ishonchliligi; asosiy dars/to‘lov serveri nosozligi deb talqin qilinmasin)
- Goal: Android'dan `POST /api/v3/android/events` ga yuboriladigan haqiqiy event'lar qat'iy backend allowlist'iga mos kelsin; noto‘g‘ri eski event boshqa to‘g‘ri event'larni navbatda bloklamasin.
- Confirmed cause in code (2026-11-22 `main`): `android/app/src/main/java/com/pomp/hskai/MainActivity.kt:645` kunlik Widget taklifini ko‘rsatganda `android_widget_daily_prompt_viewed` ni enqueue qiladi; `app/api/android_events.py`dagi `AndroidEventRequest.event_name` Literal allowlist'ida ham, `app/db/models/course_miniapp_event.py` dagi `COURSE_MINIAPP_EVENT_NAMES` registry'da ham bu nom yo‘q. Shunday payload backend validatsiyasidan **422** bilan rad etiladi. `android/app/src/main/java/com/pomp/hskai/widget/WidgetCoordinator.kt` `flushEvents()` xatoda `break` qilib, rad etilgan elementni acknowledgement qilmaydi; navbat saqlangani sabab takroriy 422 va keyingi valid event'larning tiqilishi xavfi bor (`WidgetStore.kt`dagi max queue 32). Bu haqiqiy kod-kontrakt nomuvofiqligi; ammo aniq bitta production 422 so‘rovining body/event nomi logda yo‘q.
- Production evidence: 2026-11-21T18:06:46Z dagi `/api/v3/android/events` `422` (Android `okhttp/4.12.0`); 20–21 noyabr loglarida bu endpoint bo‘yicha avval ham ko‘p 422 bor. Audit paytida oxirgi 24 soat HTTP metrikasida **47 ta POST: 46 ta 4xx, 1 ta 2xx** qayd etildi; har bir 4xx aynan shu event'dan kelganini yoki ularning barchasi 422 ekanini **isbotlangan deb yozmang**.
- Scope / fix gate: Avval current `main` va real deployed Android versiyalari, endpoint 422 response validation details (PII/token saqlamasdan), event ishlab chiqaruvchilar, queue retry tartibi va analytics consumer'larini qayta tekshiring. Minimal fix sifatida tasdiqlangan `android_widget_daily_prompt_viewed` ni backend schema va canonical analytics registry'da mos ravishda ro‘yxatga oling; agar nom va ma'no kontrakti boshqacha ekanligi aniqlansa, avval manbani tuzating. Android queue'da **faqat tasdiqlangan permanent invalid** event boshqalarni bloklamasligi uchun xavfsiz drop/quarantine/ack siyosatini o‘rnating; transient 5xx/network, 401/403 auth, rate-limit va owner/device isolation'ni ko‘r-ko‘rona discard qilmang. Eski ilovalardan allaqachon saqlangan event'lar va yangi server bilan backward compatibility'ni hisobga oling.
- Risks / open questions: User/account spoofing, server-side allowlist, dedupe (`device+event_id`), event UUID, queue max 32, navbatdagi tartib, user activity/DAU metrikalarini sun'iy oshirmaslik, widget onboarding/notification, Android Play/Direct versiyalari va privacy-safe logging saqlansin. Kundalik prompt view'ni passiv observation sifatida hisoblash kerakmi, degan savolni analytics semantikasi bilan tasdiqlang; bu avtomatik `last_active_at` yangilash degani emas.
- Acceptance: (1) `daily_prompt_viewed` qat'iy auth/owner-bound API orqali **200** va DB'da to‘g‘ri event yozadi; (2) unauthorized/forged/unknown event va ortiqcha field'lar rad etilishda davom etadi; (3) valid qayta yuborish bitta yozuv sifatida dedupe bo‘ladi; (4) oldingi invalid item boshqa valid event'ni abadiy bloklamaydi, navbat tiklanadi va transient xatolar yo‘qotilmaydi; (5) backend `tests/test_android_events_api.py`, Android widget queue/coordinator unit testlari, analitika contract va Android CI + production release kuzatuvlari bilan tasdiqlansin. 4xx/422 trendi oldin/keyin bir xil oynada solishtirilsin.
- Implementation: PR #351 (egasi 2026-11-22 da ruxsat berdi). Backend nomni allowlist, `COURSE_MINIAPP_EVENT_NAMES` va coverage registry'ga qo‘shdi; event passiv (`last_active_at` yangilanmaydi). Android `flushEvents()` faqat `desktop_request_invalid`/`desktop_request_too_large` javobini olgan event'ni navbatdan olib tashlaydi, qolgan xatolar qayta yuboriladi. Qolgan tekshiruv: deploydan keyin `/api/v3/android/events` 4xx ulushini oldingi 24 soat bilan solishtirish.
- Main audit (2026-12-02): PR #351 merged (`48fbaf87`); `app/api/android_events.py:30` va `app/db/models/course_miniapp_event.py:119` allowlist; `WidgetCoordinator.kt:98–115` permanent rejectni acknowledge/continue qiladi. Production 422 trendi qayta o‘lchanmagan.

### NXT-014 — Ochilish effekti va Pro panda komponentlarini mavjud joylarga ulash
- Status: IN_PROGRESS (komponentlar va Android limit panda qismi main'da; to‘liq ulash qolgan)
- Added: 2026-11-23
- Priority: normal
- Goal: Tayyor, hozircha ulanmagan vizual komponentlarni haqiqiy ekranlarga joylash: "Knot Thread" ochilish effekti (`app/static/assets/brand/hsk-launch-mark.{js,css}`, Android `core/design/components/HskLaunchMark.kt`), Pro panda + halo + uchqunlar + oltin nur (`app/static/assets/characters/hsk-pro-panda.{js,css}`, Android `feature/limit/ProPanda.kt`, `Modifier.hskProGlint()`), umumiy Pro/Trial ranglari (`assets/brand/hsk-pro-theme.css`, `core/design/ProColors.kt`).
- Scope: (1) PWA inline Pro oynasidagi `pandaSvg()` ni `HSKProPanda.render()` ga almashtirish va CSS'ni `_PWA_INLINE_PRO_HTML` ga qo‘shish; (2) Android `SectionLimitOverlay.kt` va Trial intro (`LiOnboardingChoices.kt`) ga `ProPanda` va `ProColors` ni qo‘yish, literal hex ranglarni tokenlarga almashtirish; (3) Pro faollashgan (server tasdiqlagan) lahzada `celebrate` + uchqunlar, Pro kartochkada bir martalik oltin nur; (4) ochilish effektini Golden Logo o‘rniga qo‘yish — alohida qaror: ovoz/vibratsiya vaqti va `tests/test_launch_feedback_contract.py` ikkala platformada birga yangilanadi, Mini App'ga tegilmaydi (faqat `html.hsk-pwa-browser` + Android). Narx, trial berish, access, matn o‘zgarmaydi.
- Risks / open questions: Golden Logo ovoz/haptic sinxroni; splash birinchi ekranni kechiktirmasligi (`docs/PERFORMANCE_PWA_PROGRESSIVE_LOADING.md`); `course-v3.html` Mini App bilan umumiy; content-addressed `?v=` va i18n reviewed blob qayta anchorlanadi; reduced-motion; Android kodi CI'da kompilyatsiya qilinadi.
- Acceptance: PWA (Chromium + WebKit) va Android'da real ekran screenshotlari, reduced-motion holati, `tests/test_launch_mark_pro_panda_contract.py` "not wired" tekshiruvi ulangan holatga moslab yangilanadi, Pro/Trial e2e va Android CI o‘tadi; `Analytics Impact` / `Monitoring Impact` bahosi.
- Implementation: Komponentlar va ulash yo‘riqnomasi — `docs/design/LAUNCH_MARK_AND_PRO_PANDA.md`, PR #348.
- Main audit (2026-12-02): PR #348 merged; Android `SectionLimitOverlay.kt:75` ProPanda va ProColors ishlatadi. PWA `iphone-pwa-inline-pro.js:104,174` eski pandaSvg ishlatadi; Android `LiOnboardingChoices.kt:131` OnboardingPandaMascot. Launch mark to‘liq ulanganiga dalil yo‘q. `tests/test_launch_mark_pro_panda_contract.py:82–91` hali ProPanda ulanmagan bo‘lishini talab qiladi — joriy kodga zid, keyingi QA'da tekshirilsin.

### NXT-015 — HSK AI Creator Program: blogerlar bilan hamkorlik piloti
- Status: PLANNED
- Added: 2026-12-02
- Priority: normal (pilot; egasi boshlashga alohida ruxsat beradi)
- Goal: Mos, haqiqiy auditoriyaga ega kontent mualliflari orqali HSK AI'ni tanitish, sifatli yangi o'quvchilar va to'lovchi mijozlarni jalb qilish.
- Scope: Mos blogerlarga bir martalik 30 kunlik bepul Pro; obunachilar soni yagona yoki majburiy minimal mezon bo'lmasin. Auditoriya mavzuga mosligi, oxirgi 10 ta post median ko'rilishi (platformaga mos reach), haqiqiy izoh/reaksiyalar, kontent muntazamligi va obunachilar soni birgalikda baholansin. Kichik, lekin faol va mos auditoriya ham qabul qilinishi mumkin. Dastlab qo'lda tekshiriladigan cheklangan pilot; mavjud referral va Pro grant imkoniyatlarini audit qilib, PWA/Android uchun shaxsiy referral havolasini sinash. Birinchi 30 kun uchun reklama yoki ijobiy sharh majburiy emas; hamkorlik va bepul access oshkor qilinsin. Keyingi Pro uzaytirilishi haqiqiy natijalarga bog'lansin. To'lovdan komissiya varianti, baholash chegaralari va pilot limiti alohida iqtisodiy tekshiruv hamda egasi tasdig'idan keyin belgilanadi.
- Risks / open questions: Soxta auditoriya, self-referral, takroriy bepul Pro, AI/API va support tannarxi, refund/double-credit, iOS/Android install/login handoff'da referral attribution yo'qolishi, payment/entitlement siyosati va reklama oshkoraligi. Katta avtomatlashtirish yoki yangi infratuzilma pilotdan oldin qurilmasin.
- Acceptance: 30 kunlik pilotda tasdiqlangan hamkorlar, real postlar, unique referral click, yangi canonical account, first lesson, D7 retention va tasdiqlangan to'lov/refund ko'rsatkichlari o'lchansin; bepul Pro, komissiya (agar tasdiqlansa) va operatsion xarajatlar bilan CAC/marja baholansin. Attribution yo'q bo'lsa unknown deb qayd etilsin. Masshtablash faqat natija va egasi tasdig'i asosida.
- Implementation: Faqat kelgusi ish sifatida qayd etildi; kod, Pro grant, outreach yoki payment siyosati o'zgartirilmagan.


### NXT-016 — Smart Reminder: kundalik eslatmalarni soddalashtirish va yetkazish ishonchliligini yaxshilash
- Status: PLANNED
- Added: 2026-12-02
- Priority: high
- Goal: Kunlik maqsad/reja bajarilmagan, eslatmaga rozilik bergan va yetkazish mumkin bo‘lgan o‘quvchiga har kuni ko‘pi bilan bitta o‘qish eslatmasi yuborilsin. Shaxsiylashtirish xabar vaqti, mazmuni va mos kanalni tanlasin, o‘qish kunlari oralig‘ini uzaytirmasin.
- Observed on main `44bc3902`: `app/services/smart_reminder_cadence.py` dagi `personal_cadence_cooldown` avvalgi o‘qish kunlari median oralig‘iga bog‘liq; 2–3 kunda bir o‘qiydigan odam oraliq kunlarda eslatmasiz qolishi mumkin. `smart_reminder_policy.py` va `smart_reminder_policy_context.py` da keyingi dars access'i, foundation, progress, course-day/timezone, history coverage (512 yozuv chegarasi), o'tib ketgan shaxsiy vaqt kabi guard'lar bor. `smart_reminder_rollout.py`, `smart_reminder_planner.py`, `smart_reminder_destination.py` va transportlarda 24 soatlik hold/drain, 30 kunlik admission, qisqa Android capability/review muddati, D1 48 soatlik holdout, rollout pause va bir kanalli ownership mavjud. Ularning real production yuborishga ta'siri hali o‘lchanmagan; analytics ishlashi yetkazishni isbotlamaydi.
- Scope: Avval read-only production funnel audit: eligible → admitted/reviewed → reserved → due → attempted → provider accepted/posted → verified study return, platforma va reason code bo‘yicha; opt-in test akkauntlarida yetib kelmaslik sababini tekshiring. Har bir guard'ni zarur xavfsizlik/rozilik, biznes qoidasi yoki ortiqcha murakkablikka ajrating. Kunlik yuborishda o‘qish oralig‘i cooldown'ini olib tashlash bo‘yicha D32 va cadence kontraktini yangilang; vaqt ustuvorligi manual → habit → saved → 21:00 local saqlansin. Lesson access bo‘lmasa ruxsatli mashq yoki neytral CTA kabi xavfsiz alternativani baholang; pullik kontentni ochmang. Sparse/over-limit history, foundation/progress, timezone, qisqa Android review/capability, admission/rollout va o'tib ketgan vaqt holatlarida xavfsiz soddalashtirish variantlarini dalil bilan tanlang; zarur bo‘lsa kunlik fallback rejasini taklif qiling. Telegram, Android Play/Direct va iPhone PWA birga tekshirilsin; mos bitta kanal tanlansin. Keraksiz shartlar va takror SQL kamaytirilsin, diagnostika aniq bo‘lsin; to‘liq qayta yozish talab emas.
- Risks / open questions: Explicit OFF, OS/push consent, blocked/deletion, auth/session/device isolation, quiet/pause, tugallangan kunlik maqsad/reja, account/local-day dedupe, noma'lum external attempt'ni qayta yubormaslik, eski client double-send fencing, access/Pro va maxfiylik saqlansin. D1 tajribasi va rollout/drain himoyasini dalilsiz bekor qilmang; o‘zgarishlarni asoslang. Analytics timeout fix/checkpoint/retention va amaldagi 72 soatlik validation'ni buzmaslik. Provider accepted/Android posted — real ekranda ko‘rildi degani emas.
- Acceptance: (1) 1/2/3+ kunlik avvalgi o‘qish intervaliga ega, bugun maqsadini bajarmagan eligible learner'lar uchun mos mahalliy vaqtda kundalik eslatma; (2) yangi/sparse/katta history, locked lesson, timezone va capability expiry holatlari xavfsiz natija yoki aniq reason code beradi; (3) maqsad bajarilgan, OFF/quiet/pause, bloklangan yoki o‘chirilayotgan akkauntlarda tegishli yuborish yo‘q; (4) bitta akkaunt/kun uchun barcha platformalarda dublikat yo‘q, noaniq attempt replay qilinmaydi; (5) PostgreSQL/integration/CI va haqiqiy Telegram/Android/iPhone PWA qurilma sinovlari; (6) oldin/keyin funnel, suppress sabablar, yuborish/return va opt-out trendi, API/worker latency va analytics yaxlitligi bir xil vaqt oynalarida solishtirilsin. O‘lchanmagan natija unavailable deb belgilanadi.
- Implementation: Hozircha faqat egasi tasdiqlagan kelgusi vazifa. Boshlashdan oldin current main, [Smart Reminder Master Plan](docs/smart-reminders/SMART_REMINDER_MASTER_PLAN.md), tegishli OpenSpec va loyiha qoidalarini o‘qing; yangi OpenSpec delta, Analytics Impact va Monitoring Impact bilan rejalashtiring. Kod yoki production sozlamalari o‘zgartirilmagan.

### NXT-018 — HSK AI Shop: kontekstli o‘quv mahsulotlari tavsiyasi (pilot)
- Status: PLANNED
- Added: 2026-12-05
- Priority: normal (optimizatsiya va backend ishonchliligi ishlariga xalaqit bermaydigan pilot; egasi alohida boshlaydi)
- Goal: O‘quvchiga mos jismoniy o‘quv vositasini ixtiyoriy tavsiya qilish, o‘qish sifati, Pro qiymati va foydalanuvchi ishonchini saqlagan holda talabni tekshirish.
- Scope: Avval kichik assortiment va Tojikistonda real xarid imkoniyatini tekshiring. PWA + Android va shared backend'da mavjud `CourseAdCreative`, `AdPlacementService`, `CourseAdService`, Admin PWA media/CTA boshqaruvi va canonical account analytics'ni qayta ishlating. Faqat dars muvaffaqiyatli yakunlangach, HSK darajasi, ishonchli xarid hududi va faol/mavjud mahsulotga asoslangan oddiy server qoidasi bilan bitta ixtiyoriy kartochka: nom, rasm, narx, qisqa izoh va LakLak mahsulot havolasi. Noma’lum hudud, mos/mavjud mahsulot yo‘qligi, xato yoki timeout bo‘lsa kartochka chiqmasin; tilni mamlakat deb qabul qilmang. Sozlanadigan pilot chegaralari: yangi akkauntga 48 soat ko‘rsatilmasin, har canonical akkauntga 3 kunda ko‘pi bilan 1 tavsiya, ayni mahsulot 7 kun takrorlanmasin; Free/Pro uchun majburiy video, taymer yoki access sharti yo‘q, Pro’da faqat nointruziv tavsiya. Umumiy reklama limitini chetlab o‘tmang; boshqa reklamalar siyosatini o‘zgartirmang. Cross-device dedupe, xavfsiz tashqi havola, UZ/RU/TJ copy va stock'ni admin orqali o‘chirish. Talab tasdiqlangachgina mavjud mashq/xato signalidan foydalanishni baholang; AI API, yangi server, ichki shop/savat/checkout/ombor yoki alohida reklama tizimi qurilmasin.
- Admin architecture compatibility (owner requirement, 2026-12-05): Ish boshlanishida joriy `main` va [Unified Admin Control Center V9.4 — PR #390](https://github.com/akbarholturaev11-lang/HSK-AI-Bot/pull/390) holatini qayta tekshiring. Uning yagona OpenSpec execution checklist'i (`openspec/changes/unified-admin-control-center/tasks.md`), D26 minimal artifact ledger, W1 canonical authority/exact proof, W2 media, W3 scoped policy/audience/analytics va W4 mavjud V10 operator UX bilan moslashtiring. Shop boshqaruvi mavjud Marketing/Ads oqimida bitta canonical CRUD/aktivatsiya/stop va analytics yo‘li orqali ishlasin; yangi parallel admin panel, scheduler, media storage, RBAC yoki analytics pipeline ochilmang. Mavjud role/scope, passkey proof, audit, private media va safe rollback qoidalari saqlansin. Ikki ish parallel ketayotgan bo‘lsa, contract va merge tartibini kelishtiring, eng yangi admin rejasi bilan zid yoki takror implementatsiya qilmang; PR #390 yoki uning main'ga qo‘shilgan reja holatini tekshiring; W0 gate'larini bajarilgan deb hisoblamang. Shop talabini tegishli OpenSpec delta orqali uyg‘unlashtiring; egasi tasdiqlagan D27/S41–S44 doirasidagi moslik rejasiga kiritildi; bu qayd W1–W5 yoki Shop pilot implementatsiyasiga avtomatik ruxsat bermaydi.
- Owner qo‘shimchasi (2026-12-05): Bitta Admin PWA, yuqorida HSK AI / HSK AI SHOP kontekst tugmalari. Shop uchun faqat 4 bo‘lim: Mahsulotlar (mavjud Marketing/Ads bilan bir canonical CRUD, LakLak link, narx va availability), Partiyalar (olingan sotiladigan son, xarid va qo‘shimcha tannarx, sana/valyuta), Moliya (faqat zarur ishonchli Seller aggregate yoki egasi kiritgan dalilli reconciliation, matched COGS, realizatsiya qilingan foyda va marja), Talab va tavsiyalar (HSK AI eligible region/daraja, unique impression/click va tasdiqlangan xarid bo‘lsa attribution; keyingi partiya uchun signal). LakLak Seller’dagi tayyor buyurtma, mijoz, yetkazish, savdo dashboard/statistika yoki omborni takrorlamang. API mavjudligi tasdiqlanmaguncha minimal qo‘lda aggregate yetarli; noma’lum qiymat unknown, click sotuv emas. Net tushumdan komissiya/refundni ikki marta ayirmang, sotilmagan tovarni COGSga kiritmang; Shop moliyasi HSK AI Pro/to‘lov/partner hisobidan alohida. Haqiqiy biznes qiymatlari maxfiy. D27 va S41–S44, mavjud D26 ledger, bir xil passkey/audit/role/scope va UI/analytics orqali; kontekst almashtirish mutation scope'ni o‘zgartirmasin. Shop pilot avvalgi default OFF, kill switch va lesson/Pro himoyalari bilan alohida ruxsatgacha PLANNED.
- Risks / open questions: Xarid hududi va LakLak attribution/API mavjudligi tasdiqlanmagan; stock/narx eskirishi, cross-device cap race, Pro/no-ads va platforma siyosati, dars yakuni latency, reklama charchog‘i, noto‘g‘ri attribution. Click sotuv degani emas; tasdiqlangan sotuv bo‘lmasa conversion/revenue unknown, qo‘lda aggregate reconciliation alohida belgilansin. Pilot oldidan kichik talab testi; flag default OFF, kill switch, dars oqimi reklamadan mustaqil.
- Acceptance: PWA va Android Play/Direct'da eligible/ineligible hudud, HSK darajasi, stock, 48h/3d/7d limitlari, parallel qurilma, Free/Pro, ad OFF, timeout va eski client regressiyalari; admin yaratish/tahrirlash/stop, scope/proof va haqiqiy link. Canonical unique impression/click, verified purchase (mavjud bo‘lsa), net margin hamda control cohort bilan lesson completion, D7 retention va Pro conversion solishtirilsin; threshold'lar pilotdan avval belgilanadi, o‘lchanmagan natija unknown. Analytics Impact va Monitoring Impact, mavjud performance va localization contract, focused tests va majburiy CI. Shop uchun Desktop yoki bot-only yangi ish ochilmasin; mavjud client kontraktlari buzilmasin.
- Implementation: Faqat egasi tasdiqlagan kelgusi ish. Admin PR #390 reja darajasida D27 bilan moslashtiriladi; kod, deploy, reklama aktivatsiyasi yoki xarajat uchun ruxsat berilmagan. Boshlashdan oldin current main asosida lean OpenSpec va admin rejasiga moslik auditi.

### NXT-019 — Telegram Mini App va PWA: yagona web funksional/UI parity
- Status: PLANNED
- Added: 2026-12-05
- Priority: normal (egasi alohida boshlaydi; NXT-001/NXT-017 va faol admin ishlariga xalaqit bermasin)
- Goal: Mavjud Mini App'ni PWA darajasiga yetkazish, ikkalasini bitta umumiy web-mahsulot sifatida rivojlantirish. PWA'ni Telegram ichiga ko‘chirish, auth almashtirish yoki yangi alohida frontend yaratish emas.
- Baseline: main c6bebf7 auditida ikkala host `app/static/course-v3.html`dan foydalanadi, lekin `PWA_COURSE_HOST` feature, auth va host'ni birga boshqaradi. PWA-only aniqlangan 11 yo‘nalish: profile name/avatar, XP detail, Streak detail/goal, inbox, in-app feedback, shake report, inline Pro, checkout exit discount, lesson learning-result, adaptive local grading/outbox, pull-to-refresh. Inbox/feedback Telegram chat orqali saqlansin; shake report va refresh real WebView capability'ga mos xavfsiz ekvivalent bilan tekshirilsin. Ro‘yxat minimal audit, to‘liq inventar emas. Telegram duel/chat/account linking va server reward-chest oqimlari PWA parity auditida tekshirilsin; demo reward real XP sifatida ko‘rsatilmasin. Current `miniapp_ads.py` PWA va Telegram uchun bir xil `client="miniapp"` ishlatadi; analytics service Telegram/PWA/Android client taglarini allaqachon ajratadi.
- Scope: Ish boshlanishida latest main va mavjud OpenSpec/feature handoff'larni audit qilib, lean OpenSpec reja tuzing. Umumiy design, animations, navigation behavior, course/practice/dictionary/test, XP/Streak/rating, AI Voice, profile/settings, Pro/Trial, performance va future features uchun mavjud common components/services'ni kengaytiring; PWA/Telegram auth boundary va canonical users.id/progress/entitlement/payment authority saqlansin. Root AGENTS.md dagi 11 platforma istisno yo‘nalishi bilan mos: registration/login/link; onboarding; bot chat vs PWA push/inbox; feedback transport; profile carousel; ads; analytics; checkout transport; referral links; device/SDK/install; technical monitoring. Ads uchun yagona engine/creative/Admin, alohida platforma ON/OFF/targeting/placement/statistika, server-verified client attribution va account-wide caps/dedupe; eski miniapp setting'larini xavfsiz saqlash/migrate, noma’lum tarixiy attribution'ni unknown. Analytics/monitoring'da platforma alohida, umumiy canonical account/revenue dedupe; Telegram event'ni iPhone activation deb hisoblamang. NXT-018 Shop va Unified Admin rejasiga mos, parallel admin/analytics/reklama tizimi yo‘q. Android Play/Direct kontraktlari saqlansin. macOS/Windows keyin qayta faollashganda shared feature'larni oson ulash uchun compatibility review; hozir desktop feature, stub, build yoki rewrite yo‘q.
- Risks: Telegram SDK va cookie/CSRF aralashuvi, account/data leak, double XP/Trial/receipt/payment, ad overfrequency, promo/feedback double-send, stale cache, iOS/Telegram WebView permission/nav farqlari va event attribution. Mavjud PWA/Telegram ishlayotgan yo‘llar saqlansin. Platforma istisnolari sababli yashirilgan funksiya o‘rniga imkonga mos ekvivalent; unsupported capability'ni ishlaydi deb ko‘rsatmang.
- Acceptance: Joriy to‘liq feature matrix (shared, platform exception, missing, partial, unverified); shared web UI/flow bir koddan ikkala hostda, auth/onboarding va platforma istisnolari to‘g‘ri; ad platform ON/OFF/targeting/statistika va global caps, server-owned analytics & payment attribution; existing Telegram duel/reward/referral/chat, PWA and Android regressions, UZ/RU/TJ, focused mandatory CI, real Telegram iOS/Android/Desktop WebView va Safari/Home Screen QA where applicable, low-network/error/back/payment tests and rollback. Future shared-web parity uchun existing CI'ni targeted testlar bilan mustahkamlang, yangi CI pipeline yoki speculative framework yaratmasdan. Analytics Impact va Monitoring Impact. Desktop reuse/compatibility evidence, not desktop implementation.
- Implementation: PLANNED; faqat backlog va doimiy rule yangilanishi. Kod, deploy, production flag yoki Desktop feature ishlari uchun alohida ruxsat kerak.

<!-- Yozuv namunasi (vazifa emas):

### NXT-XXX — Qisqa nom
- Status: PLANNED
- Added: YYYY-MM-DD
- Priority: normal
- Goal: Kutilgan natija
- Scope: Kiritiladigan va kiritilmaydigan ishlar
- Risks / open questions: ...
- Acceptance: Qanday tekshiriladi
- Implementation: PR yoki commit havolasi (agar mavjud bo‘lsa)

Birinchi haqiqiy vazifa qo‘shilganda "Hozircha saqlangan vazifa yo‘q." satrini olib tashlang.
-->
