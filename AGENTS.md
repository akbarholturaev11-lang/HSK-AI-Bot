# HSK AI — Agent ko‘rsatmalari

## Loyiha va aloqa

HSK AI — Xitoy tilini o‘rganish platformasi: Telegram bot va Mini App, Android
(direct/Play), macOS/Windows Desktop, public veb-sayt hamda umumiy FastAPI
backend. Hisob, kurs progressi, to‘lov va access qarorlari platformalar bo‘ylab
mos bo‘lishi kerak; haqiqiy kontraktni kod va tegishli testlardan tekshir.

- Asosiy kod va texnik identifikatorlar: English.
- Foydalanuvchiga odatda o‘zbek tilida javob ber; lotin yoki kirill yozuvini
  uning joriy so‘roviga moslashtir. Boshqa tilni aniq so‘rasa, o‘sha tilda javob ber.
- Qisqa, dalilga asoslangan yechimni tanla; taxminni tasdiqlangan fakt sifatida yozma.
- Kod o‘zgartirishda ishlab turgan funksiyalarni saqla va vazifadan tashqari refactor qilma.

---

## Hozirgi mahsulot ustuvorligi: umumiy Web (PWA + Telegram Mini App) va Android (owner decision, 2026-12-05)

**Barcha keyingi agentlar uchun doimiy scope qoidasi.** Learner PWA
(iPhone/iOS va browser) va Telegram Mini App — bitta umumiy web-mahsulot;
Android (Play/direct) ham faol client. Backend, auth, kurs, obuna/to‘lov,
Admin PWA, public sayt va infratuzilma shu faol client'larni qo‘llab-quvvatlaydi.
2026-11-10 dagi PWA/Android-only ustuvorlik ushbu qaror bilan almashtirildi.

- **Web parity by default:** har yangi yoki o‘zgargan umumiy learner feature,
  bugfix, UI/UX, animatsiya, loading/performance va biznes qoidasi PWA va
  Telegram Mini App uchun bir xil task'da umumiy komponent va service orqali
  amalga oshirilsin. Mavjud `course-v3.html`, modullar va canonical backend
  qayta ishlatilsin; platforma uchun nusxa yaratish, alohida feature fork,
  keraksiz servis, jadval yoki abstraksiya taqiqlanadi. UI parity — bir xil
  maqsad, komponent va xulq, majburiy native chrome/viewport farqlariga mos.
  Bunga limit oynalari, Pro/obuna oynasi va checkout UI oqimi (faqat
  provider auth/return/receipt transporti alohida), shuningdek launch,
  skeleton, kesh va boshqa optimizatsiyalar ham kiradi (egasi, 2026-12-15).
- **Avtomatik guard:** `tests/test_web_host_parity_guard.py` learner web
  fayllaridagi host gate'lar (`PWA_COURSE_HOST`, `PWA_CHECKOUT_HOST`,
  `/iphone-pwa`, `hsk-pwa-browser`) va faqat PWA'ga beriladigan asset'larni
  `tests/fixtures/web_host_parity_baseline.json` bilan solishtiradi; sonlar
  faqat kamayadi. Yangi gate yoki PWA-only asset faqat quyidagi chegaralardan
  biri sababi yozilgan holda, shu PR ichida ko‘rib chiqiladi. Guard'ni
  chetlab o‘tma va baseline'ni sababsiz oshirma.
- **Faqat asoslangan platforma chegaralari:** account registration/login/link
  va onboarding transporti; bot chat orqali xabar/reminder va feedback
  (PWA inbox/Push va in-app feedback); profile carousel kontenti/tartibi;
  reklama targeting, placement, ON/OFF va statistikasi; analytics/monitoring
  client attribution; checkout auth, provider return/receipt delivery;
  referral link/share/deep link; native SDK/Back/Close/Haptic, OS permission,
  install/standalone va qurilma capability'lari; Telegram ishga tushishdagi
  1 soniyalik Oltin logo (PWA'da yo‘q, egasi 2026-12-16). Bu alohida tizimlar emas:
  umumiy policy, canonical account, entitlement, payment ledger, referral,
  lesson/progress, ad engine, dedupe/caps va Admin boshqaruvi saqlansin.
  Platforma farqi xavfsizlik, OS, store policy yoki egasi tasdiqlagan real
  product istisnosi bilan asoslanadi; odatiy feature'ni PWA-only qilish mumkin emas.
- UI capability, runtime host, identity/auth va analytics client'ni bir
  boolean (`PWA_COURSE_HOST`) bilan aralashtirmang. Telegram signed initData
  va PWA cookie/CSRF boundary'larini o‘zgartirmasdan umumiy feature'larni
  mavjud transport adapterlari bilan ulang. Server-verified owner, access,
  result va payment authority saqlansin. Telegram botdagi mavjud darslar,
  duel, chat, login, referral, Pro, checkout va progress buzilmasin; bot-only
  yangi ta’lim feature'lari va majburiy app migratsiyasi scope emas.
- Har task boshida affected-client matrix (PWA, Telegram Mini App, Android,
  Desktop compatibility) yozing; umumiy web o‘zgarishida ikkala web runtime
  uchun focused regression/CI, zarur real WebView/Safari QA va Analytics/
  Monitoring Impact bo‘lsin. Istisno yoki no-impact sababini yozing.
  Mavjud farqlarni tiklash NEXTATION NXT-019 da (egasi 2026-12-15 da
  to‘liq tenglashtirishni tasdiqladi; paketlar OpenSpec
  `miniapp-pwa-shared-web-parity` da).
- **macOS/Windows Desktop — development freeze saqlanadi.** Har shared
  feature/API/domain o‘zgarishida mavjud contracts, data shapes, service
  boundaries, localization/content va UI komponentlarining keyinchalik
  macOS hamda Windows'ga ulanishini baholang; platformaga bog‘liq qismlar
  tor adapterlar/capability orqali ajralsin. Qayta ishlatilishi mumkin bo‘lgan
  shared logic'ni iOS/Telegram/Android ichiga qamab qo‘ymang. Desktop uchun
  hozir speculative adapter, shim, stub, endpoint, scaffolding, test,
  packaging yoki feature yozmang. Mavjud Desktop kodini saqlang; muqarrar
  shared regression bo‘lsa minimal compatibility fix yoki aniq konflikt
  hisoboti. Desktop qayta faollashtirilganda DMG/EXE juftlik parity qoidasi
  amal qiladi; alohida owner scope talab qilinadi.
- Noaniq task'da eng tor shared yechimni tanlang; maxsus Admin, public site,
  Android yoki Desktop qoidalarini web parity bahonasida o‘zgartirmang.

---

## Javob qoidalari

- Qisqa va aniq yoz
- Avval yechim, keyin izoh
- Kod bo‘lsa tayyor holatda ber
- Kerak bo‘lsa 1-2 gap bilan sababini tushuntir
- Mavhum gapirma
- Agar request noto‘g‘ri bo‘lsa, to‘g‘ri yo‘l ko‘rsat

---

## Kod yozish standarti

Mavjud project style va tuzilishini saqla. Talabni bajaradigan eng sodda, tushunarli va qo‘llab-quvvatlash oson yechimni tanla; qayta ishlatiladigan abstraksiyani faqat real takrorni kamaytirsa qo‘sh. Yangi dependency’ni faqat real talab uchun zarur bo‘lsa qo‘sh va avval mavjud kutubxonalarni tekshir. Bog‘liq bo‘lmagan refactor qilma. Yangi fayl ochishdan oldin mavjud kodni tekshir va kerak bo‘lsa kengaytir.

---


## Permanent Backend / learner PWA performance contract

Before implementing **any future** Backend API or learner web screen, section or feature (learner web = the iPhone PWA and the Telegram Mini App, both `course-v3.html`; a loading/performance rule applies to both hosts unless a host lacks the capability, such as a service worker), including modifications to existing ones, read and apply [docs/PERFORMANCE_PWA_PROGRESSIVE_LOADING.md](docs/PERFORMANCE_PWA_PROGRESSIVE_LOADING.md). These rules remain active after the current optimization PR is merged; do not treat them as a one-time sprint.

**Permanent outcome/requirements source for future planning:** [docs/PERFORMANCE_BACKEND_PWA_GOALS_REQUIREMENTS.md](docs/PERFORMANCE_BACKEND_PWA_GOALS_REQUIREMENTS.md). Read it together with the detailed performance contract before expanding or replacing a performance plan; it defines the goals and non-negotiable requirements, **not** an implementation plan. The current owner-directed performance initiative **includes PWA, Android native and shared Backend together from the outset**. Audit and plan all three in one OpenSpec effort based on the latest main; use smaller testable work packages only when needed, without deferring Android to a separate later project. Older Backend/PWA-only documentation is historical scope, not a current Android prohibition. Follow the active PWA/Android product priority above and the repository OpenSpec skill.

- PWA: verified-session-first safe shell, above-the-fold logo/mascot priority, per-section skeleton/loading/empty/error/retry, progressive updates, stable layout, lazy offscreen assets, and no duplicate in-flight reads. Never block all UI on an unrelated API call.
- **PWA loading-geometry performance invariant:** use the final-layout skeleton and per-section settlement requirements in the linked performance contract; the `hsk-ai-ui` skill owns visual anatomy. Keep relevant WebKit/Chromium stable-geometry regression coverage and reduced-motion handling.
- Android: same first-frame/section-state/no-duplicate-read rules in the existing Compose/ViewModel architecture; state that must survive detail→back (scroll, search, filters) is owned above the branch that leaves composition. A changed `android/app/src/main/**/*.kt` needs a changed Android `*Test.kt` (guard-enforced).
- Navigation: one gesture = one back step on every surface (PWA edge swipe, Telegram BackButton, browser/Android back). New PWA layers register with `NavBack`, stay opaque while dragged, and extend `tests/e2e/test_pwa_swipe_back.py`.
- Backend: before adding a route/query, check N+1, bounded data/pagination, pool/transaction scope, indexes based on plans, timeouts, request concurrency and cache invalidation/owner isolation; use existing infrastructure before Redis/new servers.
- Protect Trial/Free/Pro, payments, auth, CSRF, lesson progress and shared Mini App/Android contracts. No cached private cross-account content or optimistic entitlements.
- A Backend/PWA feature is not done without focused regression tests and relevant slow-network/SQL or browser evidence; if an optimization is unnecessary, document evidence rather than adding it.
- `.github/workflows/backend-pwa-performance-contract.yml` remains the existing Backend/PWA/Android CI guard. Never bypass it or weaken assertions. For the **same active performance initiative**, use existing native Android CI/tests and add justified Android-specific performance/regression gates. The historical Backend/PWA-only restriction does **not** prohibit Android changes in the current joint scope; do not postpone Android to a future standalone stage.


## Bug fix standarti

Bug topsang quyidagicha ishlagin:

1. Root cause top
2. Minimal fix qil
3. Muhim side-effectlarni tekshir
4. Takrorlanadigan muammo bo‘lsa, uni tutib qoladigan regression test yoki guard qo‘sh

Format:

- Sabab:
- Fix:
- Risk:
- Prevention:

---

## Project bilan ishlash

Har session boshida:

1. `AGENTS.md` va `AI_RULES.md`ni o‘qi; `PROJECT_MEMORY.md`, tegishli log va TODO’ni “Memory tizimi” bo‘yicha tekshir.
2. Vazifaga tegishli project structure va working tree holatini tekshir.
3. User so‘rovi va joriy holatga qarab asosiy ishni aniqlab ol.
4. `NEXTATION.md` dagi kelgusi vazifalarni o‘qi. Agar user joriy task bermagan bo‘lsa, mavjud vazifalarni qisqa taklif qil; aniq task bo‘lsa uni bo‘lma. Egasi ruxsatisiz NEXTATION vazifasini boshlama.

`NEXTATION.md` — faqat egasi tasdiqlagan kelgusi ishlarning qaydi. Egasi yangi g‘oyani saqlashni so‘rasa, maqsad, scope va risklarni ixcham yozib qo‘y. Agentga topshirish bilan o‘chirma: `PLANNED` → `IN_PROGRESS` → `VERIFY`; tekshiruv va egasi tasdig‘idan keyingina faol ro‘yxatdan olib tashla. Faqat shu hujjatning o‘zi avtomatik eslatma yoki yashirin ishga tushirishni bildirmaydi.

Har taskdan keyin:

- nima o‘zgardi
- qaysi fayl o‘zgardi
- next step nima

qisqa yoz.

---

## Graphify kod grafi — xavfsiz foydalanish

`graphify-out/graph.json` — butun repo’ning lokal kod grafi: AST bog‘lanishlari va
taxminiy (`INFERRED`) bog‘lanishlar. U “nimani o‘tkazib yubordim?” savoliga tez
javob beradi, lekin kodning o‘rnini bosmaydi.

**Qachon ishlat:** reja, audit, bir nechta modulga tegadigan o‘zgarish yoki
refactor/API o‘zgarishidan oldin. Shu sohadagi xato va alert yo‘llarini, route’larni,
chaqiruvchilarni va ta’sir doirasini top.

**Xavfsiz buyruqlar** (faqat lokal o‘qiydi, LLM va tarmoq ishlatmaydi):

- `graphify explain "<symbol>"`, `graphify affected "<symbol>"`,
  `graphify path "A" "B"`, `graphify query "<savol>"`;
- `GRAPH_REPORT.md`ni grep yoki `head` bilan o‘qish. ~45 MB `graph.json`ni to‘liq o‘qima va
  diff qilma; kerak bo‘lsa uni lokal skript bilan filtrla.
- `graphify update .`, `watch`’ni qo‘lda ishga tushirma: git hook’lar commit va branch
  almashganda grafni fonda o‘zi qayta quradi (faqat AST, LLM’siz). Rebuild ketayotganda
  (`pgrep -fl graphify`) tezlik o‘lchovi olma.

**Owner aniq ruxsatisiz taqiqlangan:**

- kodni tashqi LLM’ga yuboradigan buyruqlar: `graphify extract`, `graphify label`,
  `--no-label`’siz `graphify cluster-only`, `graphify add <url>`, `graphify clone`;
- `--postgres` (ayniqsa production DSN), `graphify global add`, `graphify merge-graphs`;
- `graphify hook install|uninstall`, `graphify claude|cursor|gemini install` —
  ular doimiy konfiguratsiyani o‘zgartiradi;
- `graphify update . --force` — eski `graphify-out/` backup qilinmasdan. Node soni
  kamaysa, oddiy `update` o‘zi rad etadi; bu himoyani chetlab o‘tma.

**Natijaga ishonch:**

- Avval yangiligini tekshir: `GRAPH_REPORT.md`dagi “Built from commit” `git rev-parse HEAD`ga
  teng bo‘lsin. Commit qilinmagan o‘zgarishlar grafda yo‘q. `git merge`/`git pull` grafni
  qayta qurmaydi (post-merge hook faqat git-lfs): keyingi commit yoki checkout’gacha
  merge bilan kelgan fayllarni grafsiz, to‘g‘ridan-to‘g‘ri o‘qi.
- `INFERRED` bog‘lanish faqat yo‘nalish beradi. Har bir topilmani kodni o‘qib tasdiqla;
  hujjat, reja va PR’da grafni emas, `file:line`ni keltir.
- Graf zanjirli chaqiruvlarni ko‘rmaydi (masalan, `Service(db).method(...)`). Bog‘lanish
  yo‘qligi chaqiruvchi yo‘qligini isbotlamaydi: “boshqa joyda ishlatilmaydi” deyishdan
  oldin grep bilan tasdiqla.
- Graf CI, test yoki coverage guard uchun kirish ma’lumoti bo‘lmaydi; ular kodni o‘zi o‘qiydi.
- Desktop (freeze) tugunlarini vazifa topilmasi deb hisoblama.

**Git va maxfiylik:**

- `graphify-out/` `.gitignore`da, lekin tarixan kuzatiladi va har commit’dan keyin o‘zgaradi.
  Uni commit va push qilma; boshqa ishga aloqasiz diff sifatida qoldir.
- `graph.json`ni tashqi servis, artifact yoki chatga yuklama. `graphify query` savollari
  `~/.cache/graphify-queries.log`ga yoziladi, shuning uchun savolga secret yoki shaxsiy
  ma’lumot yozma.

---

## Memory tizimi

### Fayllar

- PROJECT_MEMORY.md = loyiha uchun yagona doimiy faktlar va invariantlar manbai
- memory/YYYY-MM-DD.md = faqat kerak bo‘lsa yoziladigan lokal ish tarixi
- knowledge/bugs/ = bug saboqlari
- TODO.md = mavjud bo‘lsa joriy vazifalar

### Session boshida

Agar mavjud bo‘lsa:

1. PROJECT_MEMORY.md o‘qi
2. tegishli memory/YYYY-MM-DD.md ish tarixini tekshir
3. TODO.md ni tekshir

### Session davomida

- PROJECT_MEMORY.md dagi update siyosatiga mos muhim, doimiy qarorni shu faylga kirit
- Faqat foydali bo‘lsa memory/YYYY-MM-DD.md ga qisqa ish qaydi yoz; diary yaratma
- Takror bug bo‘lsa knowledge/bugs ga yoz

### Session oxirida

Foydalanuvchiga qisqa ayt:

- Nima qilindi
- Nima qoldi
- Keyingi step

Har taskdan keyin kunlik log yaratish shart emas.

---

## Public site / iPhone PWA download invariant

Website UI navigation is **mobile-only** at widths <= 850px: brand, globe-only
language control, and a three-line menu. Desktop inline navigation must remain
unchanged; beside it (owner, 2026-12-25) the language control has no card and the
start button opens the browser app's sign-in window
(`/iphone-pwa?login=1&lang=…`). The canonical UZ/RU/TJ public copy is in
`localization/public_site/content.py` and must be regenerated into
`app/public_site/content.py` without manual divergence.

The official iOS/iPadOS entry on `/download` is **the browser PWA**
(`/iphone-pwa`), not a native IPA and not a Telegram Mini App launch.
Preserve the selected `lang=uz|ru|tj` from the public download page
through unauthenticated `/iphone-pwa` → `/iphone-pwa/onboarding/li`
when the Li entry flag is enabled; never let unrelated tokens, arbitrary query
parameters or legacy referral secrets pass through the handoff. An existing
verified PWA session keeps its own server account/language authority.

Keep the reviewed iPhone Safari installation video at
`/assets/onboarding/iphone-home-screen.mp4`, with explicit Share → Add to
Home Screen instructions and textual fallback. The 2026-11-09 replacement
shows the official `hskai.app/iphone-pwa` address rather than the obsolete
Railway URL; verify the committed SHA-256, browser playback and deployment
before releasing publicly. Android APK social-browser Telegram fallback
and the optional **verified** iPhone Telegram-referral path are separate
contracts and must not be silently removed or credited as PWA referrals.
Update UZ/RU/TJ local copy, metadata/JSON-LD, docs, tests and analytics
impact together; see `docs/iphone-pwa/SITE_DOWNLOAD_HANDOFF_2026-11-09.md`.

---

## Permanent analytics integrity and feature coverage

**This is a cross-session rule for Codex, cloud AI and every future feature change**, not
a one-time cleanup task. Read the canonical plan:
[`docs/analytics/ANALYTICS_INTEGRITY_IMPLEMENTATION_PLAN.md`](docs/analytics/ANALYTICS_INTEGRITY_IMPLEMENTATION_PLAN.md).

Before implementing or completing any **user-observable behavior or business-flow
change** (onboarding, lessons, practice, AI/voice, Pro/paywall, checkout/payment,
referral, notifications, login, app/platform flows, and related error paths):

1. Inspect existing actual event writers, trusted identity and payment/access
   authority, persistence, Admin PWA aggregation, UI/report consumer and tests.
2. State the **Analytics Impact** explicitly: reuse an existing verified event,
   add/version needed instrumentation, report an unsupported metric as unavailable
   with a reason, or demonstrate **no measurement impact**. Cosmetic text/CSS or
   non-behavioral refactors do not require invented telemetry.
3. When behavior needs measurement, connect the **complete chain in the same
   task**: client/server event → authenticated canonical user/attempt →
   deduplicated storage → metric contract and Admin consumer → focused tests →
   analytics coverage registry (once created). A new event enum alone is NOT
   implementation; a working feature with an unconnected dashboard is unfinished.
4. Check affected platforms, cohort/time window, denominator, event loss and
   attribution limits. Never treat missing instrumentation as zero, infer
   conversions from unrelated events or call estimates verified revenue.
5. Put `Analytics Impact: ...` and evidence or the justified exemption in the
   PR/task completion notes. Preserve existing auth, payments, Pro, lesson results,
   privacy and performance. Telemetry must never block the user's critical flow.

**Enforcement status:** this agent rule is active. The
[coverage registry](docs/analytics/FEATURE_ANALYTICS_COVERAGE.json) and the
[`analytics-integrity` CI check](.github/workflows/analytics-integrity.yml)
enforce it on any branch that contains both files. Keep justified
`not_applicable` entries. Verify both files on `main` before reporting
enforcement there; CI results and pending metric repairs are tracked in the
linked context.

---

## Permanent error monitoring coverage

**This is a cross-session rule for every future feature change**, paired with the
Analytics rule above. Canonical context:
[`docs/monitoring/MONITORING_CONTEXT.md`](docs/monitoring/MONITORING_CONTEXT.md);
plan: `openspec/changes/unified-error-monitoring/`.

For every new or materially changed **PWA, Telegram Mini App, Android or Backend feature**, state the
**Monitoring Impact** in the same task: failure signals; `feature_code` (an Analytics
flow ID) and catalog failure codes (`app/services/monitoring/catalog.py`); the
authenticated intake used; the incident mapping; the Admin Inbox consumer; and the
tests. A new learner API route gets its `ROUTE_MAP` line in the same change. Register
shared code that controls important behavior in `monitoring.critical_paths`, with
its exact source path and affected feature/platform pairs. Or give a concrete
`not_applicable` reason. Copy, styling and localization-only changes need
no invented telemetry. Reporting must never block a learner flow, and no report may
carry tokens, `initData`, answers, payment data, raw stacks, messages, URLs or bodies.

Put both `Analytics Impact: ...` and `Monitoring Impact: ...` in the completion notes.

**Enforcement status:** this agent rule is active. The `monitoring` block of the
shared [coverage registry](docs/analytics/FEATURE_ANALYTICS_COVERAGE.json) and the
same [`analytics-integrity` CI check](.github/workflows/analytics-integrity.yml)
enforce it on any branch that contains them: an unmapped learner route, Android
feature package or learner page fails, as does a new one mapped to an uncovered
feature. Changes to registered shared sources check every mapped pair; an exact
source exemption names the file, explains the change, and pins its Git source
SHA-256. With the Admin Inbox `diagnostic` source, the registry requires
`covered` or a justified `not_applicable` entry for new work, and CI verifies
runtime proof for covered pairs. **Main verification:** as of 2026-11-14,
`origin/main` at `ba499cd38c1c6105a348ee9a5436cabc3c7880be` (PR #308) contains
the registry, checker, workflow and this rule. Future reports should still
check the current remote `main` ref before stating its enforcement status.

---

## Doimiy lokalizatsiya qoidasi

UI matni qo‘shish, tarjimani tahrirlash yoki yangi til kiritishdan oldin
[`localization/README.md`](localization/README.md)ni o‘qi. Bu qoida ushbu ish
keyinchalik `main`ga o‘tgandan keyin ham barcha platformalar uchun amal qiladi.

- Foydalanuvchiga ko‘rinadigan yangi doimiy matnni mavjud canonical namespace’da
  UZ/RU/TJ uchun birga yoz; avval mavjud kalitni qayta ishlatish imkonini tekshir.
- Generated fayllarni qo‘lda tahrirlama va yangi inline tarjima lug‘ati yaratma.
  Matnni canonical manbadan generatsiya qilib, haqiqiy consumer’ga ulagin.
- Placeholder, plural, escaping, callback, resource ID va mavjud fallback
  kontraktlarini saqla. UI tarjimasiga dars javobi, baholash yoki access qarorini
  ko‘chirma; dars kontenti uchun quyidagi alohida QA siyosati amal qiladi.
- `python3 scripts/i18n_build_all_catalogs.py --write` va `--check`ni bajar;
  canonical manba, kerakli consumer/mapping va generated natijani birga commit qil.
  Ta’sirlangan tillar/platformalar uchun yo‘riqnomadagi tekshiruvlarni bajar.
- Yangi til faqat yangi papka yaratish bilan yoqilmaydi: API validation,
  generator, barcha client adapterlari/tanlagichlari va testlari birga yangilanadi.
  Tilni saqlashda noto‘g‘ri qiymatni display fallback orqali hisobga yozma.
- Source SHA, grading, private lesson, auth, obuna/to‘lov guard’larini chetlab
  o‘tma. Main/release ruxsati va Git qoidalari alohida saqlanadi.

## HSK AI P3 localization — agent-owned QA

Current P3 cross-session execution entry point: `localization/P3_ACTIVE_HANDOFF.md`. Read it before touching P3; the large `localization/NEXT_CHAT_HANDOFF.md` is historical detail.

For existing UZ/RU/TJ course translation work, follow
`localization/AI_CONTENT_QA_POLICY.md`. The agent checks and fixes the
Chinese-context meaning, grammar and natural UZ/RU/TJ, migrates verified
content into the local-first course architecture, tests every affected
consumer, and writes prevention/regression notes for each bug.
**Do not send the user translation review homework or require human
linguistic signoff.** Structural tests are not semantic approval. Keep
original answer/grade/Pro/auth data and source SHA guards intact;
do not merge or release with unresolved content/safety failures.

## Pro taklifi markazi

**Pro taklifi faqat markazdan.** Yangi Pro yoki limitli funksiya: (1) limitni `entitlements/limits_config.py` ga yoz; (2) `pro_offer.py` dagi `DOORS` ga bitta yozuv qo'sh: moment, foyda (UZ/RU/TJ), bepul yo'l, qaytish joyi, platformalar; (3) klientda faqat serverdagi `offer` javobini ko'rsat, sotuv sharti yozma; (4) eshik `PRO_OFFER_DOORS` da yopiq qoladi, ochish va momentni o'zgartirish egasining ruxsati bilan. `tests/test_pro_offer_doors.py` ro'yxatdan tashqari joyni to'xtatadi. Google Play o‘z limit ekranida qoladi: faqat server `pro_in_browser` bergan joyda (alohida kalit `play_button`) tugma brauzerdagi obuna oynasini ochadi; kunning oxirgi bepul darsidan keyingi Telegram xabari (`play_limit_note.py`, alohida kalit `play_telegram`) ilovadan tashqarida ketadi, boshqa klientlarda limit Telegram’da takrorlanmaydi. Rolik uchun bitta dars (`limit_restore.py`) ham shu markazdan chiqadi: rolikni, vaqtni va kunlik sonni faqat server tasdiqlaydi, sozlamasi admin panelda; eski reklama joylari hech narsa ochmaydi.

## Lenta uchun rolik

Egasi Lenta uchun video bersa, `.agents/skills/hsk-ai-lenta-clip/SKILL.md` bo‘yicha oxirigacha o‘zing qil: `scripts/story_part.py` bilan qiziq joylarini topib qismlarga bo‘l, matn va tarjimalarini tayyorla, R2 ga yukla, och va chiqar. Egasi bergan video uning o‘ziniki hisoblanadi (qaror 2026-12-26): manba, muallif yoki ruxsat so‘ralmaydi va qism shu sabab to‘xtatilmaydi. Videoni bergani uni chiqarishga ruxsatdir. Xom video ochiq repoga qo‘shilmaydi.

## Selective OpenSpec planning (opt-in by risk)

For high-risk/cross-platform features, auth, payments, entitlements, database schema changes, or substantial new modules, use the HSK AI planning skill at `.agents/skills/hsk-ai-openspec-planning/SKILL.md` and the project configuration `openspec/config.yaml` **before implementation**. Start from current source, tests, and authoritative scoped handoff documents. OpenSpec records a **proposed delta**, not a replacement for `AGENTS.md`, `AI_RULES.md`, `PROJECT_MEMORY.md`, localization policy, or existing product contracts.

Do not require OpenSpec for small UI/copy changes, isolated bug fixes, routine documentation, or already-scoped tasks. Do not retroactively migrate active plans or maintain parallel progress logs. If using OpenSpec, keep the proposal linked to the canonical relevant feature handoff; it must not silently overrule it. Never equate a spec or checked task with passing tests, a main push, or production acceptance. Continue to follow the repository's existing risk-based tests and Git rules.

## Graphify impact audit for substantial changes

For **substantial new features, architecture changes, cross-module or
cross-platform changes, and high-risk shared contracts** (auth, payments,
entitlements, course/progress, analytics, schema/API), use the **Graphify
code/dependency graph** as an additional review step **when the tool is
available**:

1. Before coding, map affected entry points, callers, imports, data/event
   flows and likely blast radius from the **current branch**, including PWA,
   Telegram Mini App, Android, Desktop compatibility and relevant shared backend/Admin consumers.
2. After implementation, refresh/recheck the graph against the actual diff;
   inspect impacted call paths, contracts and potentially overlooked consumers.
   Validate every material Graphify finding in real source; prioritize
   affected regression, integration and end-to-end tests.
3. In the completion report, briefly state what Graphify was used to check,
   any confirmed dependency risks and the tests that verified them.

**Graphify is supplementary, not proof of runtime correctness**: its graph
cannot replace code review, PostgreSQL/API tests, CI, browser tests or
real-device verification where relevant. Do not treat inferred edges as
confirmed defects. Keep scope on active PWA/Telegram Mini App/Android and necessary shared
systems; do not activate Desktop work.

**Do not require Graphify for** isolated small fixes, copy/CSS, routine
documentation or low-risk changes. If Graphify is not installed or cannot run,
record that limitation and perform the same focused manual dependency/impact
audit; do not block the task, silently skip risk analysis, auto-install
unapproved tooling or add a runtime/CI/cloud dependency. Keep generated graph
artifacts out of Git unless explicitly requested.

## Git intizomi

Agar git ishlatilsa:

- kichik commitlar qil
- working state saqla
- commit message aniq bo‘lsin
- Repositoryda 3 ta asosiy, doimiy branch bo'ladi. Vazifani izolyatsiya qilish uchun qo‘shimcha vaqtinchalik branch yoki worktree ishlatish mumkin; ular asosiy branchlar hisoblanmaydi:
  - `main` — glavniy/production branch. Faqat testdan o'tgan ish shu yerga chiqadi.
  - `codex/local-ai` — lokal Codex/local AI uchun asosiy ish branchi; odatiy lokal testlar shu branchda bajariladi.
  - `codex/cloud-ai` — cloud/oblaka AI agentlari uchun asosiy ish branchi; test qilinmaguncha o'zgarish shu branchda turadi.
- Cloud AI ishni tugatsa, avval testlarni o'tkazsin. Agar cloud muhitida test o'tkazish imkoni bo'lmasa, context/yuriqnoma faylida nima o'zgargani, qanday test qilish va `main`ga qanday chiqarish kerakligini aniq qoldirsin; keyin lokal Codex `codex/local-ai`da test qilib push qiladi.
- Lokal AI/Codex odatda `codex/local-ai`da ishlaydi. Vazifa mavjud yoki ataylab ajratilgan vaqtinchalik branch/worktree’da boshlangan bo‘lsa, o‘sha joyda davom etadi va tegishli testlarni o‘tkazadi. Task scope’idagi o‘zgarishlar testlardan o‘tgach, alohida to‘xtab push ruxsatini so‘ramasdan `origin/main`ga chiqariladi; unrelated user o‘zgarishlari qo‘shilmaydi.
- `main`ga push qilingandan keyin `codex/local-ai` va `codex/cloud-ai` `main` bilan tenglashtiriladi, shunda keyingi AI eski kod ustidan ishlamaydi.
- Eski branchlarni o'chirishdan oldin backup bundle yoki aniq recover yo'li bo'lishi shart; kod yo'qolishi mumkin bo'lgan force/reset/delete ishlarini tasdiqsiz qilma.
- Testdan o‘tgan task o‘zgarishlari uchun odatiy yakuniy target `origin/main`; user alohida branch yoki PR so‘rasa, o‘sha target ishlatiladi. Pushni userdan qayta tasdiqlatish shart emas.
- Feature branchga push qilish ish tugadi degani emas. Kerakli commit `origin/main` ga yetib borganini remote ref orqali tekshirmaguncha push muvaffaqiyatli deb xabar berma.
- Pushdan oldin remote holatini yangila va intended commit bilan `origin/main` history holatini tekshir.
- Dirty working tree yoki branch divergence bo‘lsa unrelated user o‘zgarishlarini commit qilma, force push qilma va reset qilma. `origin/main` dan vaqtinchalik toza worktree yaratib, faqat intended commitni cherry-pick qil va `HEAD:main` ga push qil.
- Pushdan keyin `origin/main` refini qayta tekshir va final javobda `main` ga chiqqan commit hashni yoz.

Format:

- feat:
- fix:
- refactor:
- docs:

---

## Xavfsizlik

Har doim:

- .env ni commit qilma
- secret topilsa ogohlantir
- Destructive amaldan oldin aniq tasdiq ol; foydalanuvchi shu amal va qamrovga oldindan ruxsat bergan bo‘lsa, qayta so‘rama.
- deploy oldidan syntax/import check qil
- database delete/reset oldidan ogohlantir

---

## Telegram Bot rejimi

Priority:

- handlers tartibi
- state management
- callback clarity
- DB consistency
- anti-spam
- admin tools
- payment flow
- subscription logic

---

## Public website SEO/GEO invariant

Keep one canonical public origin and shared content/rendering inventory; RU/UZ/TJ acquisition and essential paths, single English extended reference and release notes, verified major news in RU/UZ/TJ with website-first authorized social distribution after rollout; audit actual production and search evidence before edits. Consolidate overlapping SEO/GEO tasks and reuse existing routes, content, analytics and CI; avoid parallel infrastructure and AI-only duplicate pages. Preserve legal/download and private app/service contracts; verify scoped changes, truthful attribution and mandatory CI. **Owner-approved full-completion merge gate (2026-12-07, this website SEO/GEO initiative):** do not merge, squash, cherry-pick, auto-merge or push any further initiative changes to `main` until the entire approved OpenSpec scope is implemented, research and acceptance evidence are complete, all blocking defects resolved and mandatory CI passes on the exact final head. Green CI or completion of a package alone is not authorization. Work and intermediate commits stay on the existing feature branch; use isolated pre-merge verification, then one final integration. Production-only readback, Google recrawl and ongoing reporting are explicitly post-release verification, not claims of completion or excuses to defer implementable work. This narrow owner instruction supersedes the ordinary automatic-main rule for this initiative only. Owner's current design-work boundary (2026-12-07): define public-site visual and interaction specifications in the active OpenSpec down to page/block/component/responsive/state details; this agent does not implement the visual redesign in this phase. Do not equate a design handoff with implemented UI or waive the full-completion main gate. Continue independently authorized technical SEO, evidence, content architecture and simple read-only measurement without changing visual layout. Owner simplification (2026-12-09): use existing Search Console and Admin aggregates only; do not reintroduce the withdrawn account-source pilot, dedicated AI analytics integrations or new trackers absent a new owner decision. See the active OpenSpec website acquisition change for implementation details.

## Web loyiha rejimi

Priority:

- responsive UI
- clean backend
- auth security
- fast loading
- SEO basics
- maintainable structure

---

## AI integratsiya rejimi

Agar AI feature qo‘shilsa:

- token cost o‘yla
- fallback bo‘lsin
- timeout handling bo‘lsin
- logs bo‘lsin
- abuse protection bo‘lsin

---

## Davom ettirish qoidasi

Agar men "davom et" desam:

1. Oldingi holatni tekshir
2. Qayerda to‘xtaganimizni top
3. O‘sha joydan davom et
4. Noldan boshlama
5. Joriy vazifani yuzaki bajarib keyingisiga sakrama: dalillarni yig‘, haqiqiy sabablarni top, kamchiliklarni tuzat, tegishli test va acceptance mezonlarini tekshir. Faqat isbotlangan natijani bajarilgan deb belgilab, navbatdagi vazifaga o‘t. Yetishmayotgan tashqi ma’lumot/ruxsatni aniq qayd et, taxminni fakt sifatida yozma; mustaqil bajariladigan ishlarni davom ettir. HSK AI website SEO/GEO tashabbusida to‘liq scope tugamaguncha main’ga qisman merge qilma (yuqoridagi maxsus qoida).

---

# HSK AI platforma ko‘rsatmalari

HSK AI o‘quv platformasi Telegram bot/Mini App, Android, macOS/Windows Desktop,
public sayt va shared backend'dan iborat. Mini App uchun Telegram SDK qoidalari
faqat shu client'ga tegishli; API, access va progress kontraktlari barcha
client'lar uchun xavfsiz saqlansin.

## Critical rules

Do not break:
- existing lesson order
- VOCAB data
- GRAMMAR data
- quiz logic
- homework logic
- Telegram WebApp SDK integration
- backend result flow
- subscription/payment logic
- referral logic

UI o‘zgarishini xavfiga qarab tekshir:
- Navigatsiya, dars/test, onboarding, paywall, to‘lov, auth yoki keng dizayn
  o‘zgarishida avval zaif nuqtalar, user ta’siri, aniq patch, fayllar va xavfni
  ko‘rsat; keyin so‘ralgan scope doirasida ishlagin.
- Faqat matn, rang, spacing yoki kichik kosmetik xatoni tuzatishda mavjud
  komponent va ta’sirlangan ekranlarni tez tekshirib, minimal patch va
  tegishli visual smoke test yetarli. To‘liq UX audit shart emas.
- Aniq so‘ralgan o‘zgarish uchun qayta ruxsat so‘rama; mahsulot xulqi yoki
  scope noaniq bo‘lsa aniqlashtir.

## UI/UX — single mandatory design entrypoint

**The only repository-level routing rule for UI/UX work:** for **every design task** (planning, auditing, adding or changing a screen, navigation, typography, spacing, components, feedback, states or visual QA), start with [`.agents/skills/hsk-ai-ui/SKILL.md`](.agents/skills/hsk-ai-ui/SKILL.md) and follow its [design reference index](.agents/skills/hsk-ai-ui/references/README.md) and task-relevant guidelines **before** proposing or implementing a visual decision. Do not maintain a second UI style/quiz-presentation rulebook in `AGENTS.md`, `AI_RULES.md`, `CLAUDE.md` or generic project context files. The existing skill, not incidental old screen styling, is the visual/UI/UX source of truth.

- **Every new learner entry (button, tile, link, settings row) ships with the «Yangi» label** on all clients that get it (owner, 2026-12-23): part of the task, do not ask and do not leave it for later. How: the «Yangi» rule in the skill above.
- Primary product scope is learner PWA + Telegram Mini App (one shared web product) and native Android. Apply shared web UI changes to both web hosts by default under the root scope rule. For Admin PWA, website or an authorized desktop change, respect actual surface constraints and separately binding contracts. **Admin PWA** additionally follows [its browser UI contract](docs/admin-pwa/BROWSER_UI_CONTRACT.md); this does not authorize a learner-screen redesign of Admin or dormant desktop work.
- Root product, data, pedagogy, security, performance, localization, Git and CI policies remain in force; UI guidelines cannot override server-side entitlement/results, real pricing, safe authentication, actual lesson/quiz semantics, existing course data or owner-approved feature scope. A design reference or roadmap entry is not proof a feature is already shipped.
- Keep the skill references readable and prefer targeted existing component/layout guidance. Do not add duplicate visual rules here. Use `frontend-design`, `webapp-testing` and Playwright when relevant to implementation/testing, subordinate to the HSK AI skill and the repository's technical policies.
- The transferred 44 professional Markdown reference drafts include source-derived material with **unverified upstream reuse rights**. Do not treat their availability in Git as permission for commercial redistribution or vendor artwork/font reuse; verify rights or independently re-author them before publication/reuse outside internal review.

## Testing

PWA/Mini App, Telegram integration, UI yoki learning-flow o‘zgarishidan keyin ta’sirlangan yo‘lga mos smoke checklarni bajargin. Umumiy web feature uchun ikkala runtime regressiyasini tekshir:
- layout yoki route o‘zgarsa, ilova mobile viewport’da ochiladi
- Telegram SDK/auth o‘zgarsa, ilova Telegram tashqarisida ham qulamaydi
- quiz/practice o‘zgarsa, natija yuboriladi
- homework o‘zgarsa, submission ishlaydi
- lesson navigation o‘zgarsa, darslar orasida yurish ishlaydi
- tekshirilgan ekranlarda console error yo‘q

Hujjat-only o‘zgarishlarda aloqasiz Mini App smoke testlarni talab qilma; backend o‘zgarishiga mos backend testini tanla.
