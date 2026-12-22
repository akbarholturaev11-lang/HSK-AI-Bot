# Realizatsiya talablari (keyingi agent uchun)

Bu fayl Duolingo'ni qayta o'rganmasdan ish boshlash uchun yetarli bo'lishi kerak.

- **Reja:** OpenSpec `openspec/changes/course-engagement-mechanics/`, branch `planning/duolingo-mechanics-parity-20261221`, worktree `.claude/worktrees/duolingo-parity`.
- **Kontekst:** `docs/learning-retention/ADAPTIVE_LEARNING_RETENTION_CONTEXT.md`, ALR-31 va undan keyingilar.

## Umumiy qoidalar (hamma bosqich)

1. **Mualliflik huquqi.** Duolingo kodi, rasmi, animatsiyasi, ovozi va matni ishlatilmaydi. Faqat mexanika, raqam va ritm olinadi. Panda, ranglar, ovozlar va UZ/RU/TJ matnlar yangidan yaratiladi.
2. **Platformalar birga.** Har bir bosqich bitta PR:
   - Telegram Mini App va iPhone PWA (bitta `course-v3.html`, `course-moments.js`);
   - Android (Direct va Play);
   - umumiy backend.

   Play build'ga faqat Play'da ruxsat etilgan kod kiradi (`check_play_release_contract`).
3. **Server qaror qiladi, klient chizadi** (ALR-15). Har bir yangi mukofot yoki holat server javobida bo'lishi kerak.
4. **Bitta moment qoidasi** (ALR-15 rule 3) saqlanadi. Yangi yakun ekranlari arbiter orqali o'tadi.
5. **Qisqa matn** (ALR-23). **Avval Penpot** (fayl "HSK AI"), egasi tasdiqlaydi.
6. **Migratsiyasiz.** Yangi kalitlar `moment_state` va `streak_freeze_state` JSON'iga qo'shiladi. Yangi jadval kerak bo'lsa (kunlik vazifalar), alohida OpenSpec va egasi qarori kerak.
7. **Kelajakdagi iPhone ilovasi.** Barcha qarorlar server javobida, platformaga bog'liq bo'lmagan maydonlarda bo'lsin. iOS adapteri faqat chizadi.

## Bosqichlar va talablar

### R0. Yo'qolgan momentlar (P0)

- **Talab.** Rejalashtirilgan har bir moment yo dars natijasida, yo bosh sahifada ko'rsatiladi. Ko'rsatilmasa, muddati tugaganda yo'l va platforma bilan qayd etiladi.
- **Dalil.** 26 ta moment ko'rsatilmay qolgan (2026-12-14 – 12-20).
- **Qabul mezoni:**
  - har bir yo'l uchun test;
  - deploydan keyin 7 kunda faqat o'qish rejimida qayta sanash.

### R1. Dars ichidagi ritm (P1)

1. **Seriya yozuvi.** 5, 10, 15, 20 va 25 da, keyin >25 kartali darsda har 5 da:
   - javob maydoni ustida yirik son va bir so'z;
   - ≤1,2 s, kiritishni to'xtatmaydi;
   - faqat Panda.

   `comboPop` overlay olib tashlanadi.
2. **Seriya kunning keyingi darsiga o'tadi.**
   - Seriya keyingi darsda davom etadi: server `best_run` va `current_run` ni (kun bo'yicha) saqlaydi.
   - Mahalliy kun almashsa yoki xato bo'lsa, 0 ga tushadi.
3. **Progress chizig'i issiqligi.**
   - 0 yashil, 3 sariq, 5 to'q sariq, ≥10 maxsus rang (brend tokenlari).
   - Xatosiz darsda chiziq ustida uchqun.
   - `edgeGlow` olib tashlanadi.
4. **Ko'tariluvchi to'g'ri javob ovozi.**
   - 3–5 bosqich, o'zimiz yaratgan ovozlar.
   - Ovoz o'chiq bo'lsa ijro etilmaydi.
5. **Dars o'rtasida Panda.** ≈50% da, faqat o'quvchi yaxshi ketayotganda:
   - bir satr;
   - qisqa karta yoki javob paneli ichida (egasi tanlaydi);
   - XP sarflanmaydi, dars vaqtiga ≤2 s qo'shadi.
6. **Xatosiz dars.** O'z Panda pozasi va ovozi; faqat server tasdiqlagan 0 xato bilan.
7. **Birinchi xato.** Birinchi 3 darsda va qaytgandan keyingi birinchi darsda bitta mehribon satr.
8. **Chiqish oynasi.**
   - Xafa Panda va «Yana N daqiqa qoldi», N haqiqiy hisob.
   - Asosiy tugma «Davom etish», ikkinchisi «Chiqish».
   - Progress saqlanadi (`saveLessonResume` bor).
9. **Tinglay olmayman.** Tinglash kartalari uchun shu darsda o'tkazish (gapirish uchun `skipSpeak` bor).
10. **Qabul mezonlari:**
    - lesson e2e (Telegram host va PWA, Chromium va WebKit, 320/390/430 px);
    - Android lesson testlari;
    - reduced-motion;
    - UZ/RU/TJ skrinshotlar.

### R2. Dars natijasi (P1)

1. «Dars tugadi!» kadri (≤1 s), keyin natija: Panda, bitta so'zli sarlavha va 3 karta. Karta sarlavhasi qiymatga qarab bir so'z:
   - XP (server);
   - aniqlik %;
   - vaqt.
2. Panda pozasi natijaga qarab, har birida 2–3 variant (tasodifiy).
3. **Qabul mezoni:** raqamlar serverdan; mavjud natija va moment zanjiri buzilmaydi.

### R3. Seriyani qaytarib olish (earnback) (P1)

OpenSpec Stage 2. Qo'shimcha:

- Earnback progressi har bir darsdan keyin daily moment ichida ko'rsatiladi.
- Matnda yo'qotish emas, imkoniyat aytiladi: Duolingo `useLossAversionCopy` bilan ikkala variantni ham sinaydi, biz yumshog'ini tanlaymiz.

### R4. Ertangi mukofot (P1, egasi qarori D7)

- **Talab.** Kunning birinchi darsidan keyin bir marta server "ertaga ochiladigan" mukofot yaratadi, masalan ertangi birinchi darsga ×2 XP.
- **Ko'rinishi.**
  - Bugun natijada qulflangan holda ko'rinadi.
  - Ertaga bosh sahifada "ochildi".
  - Smart eslatma va vidjet uni tilga olishi mumkin (vidjet agenti bilan kelishiladi).
- **Qabul mezonlari:**
  - faqat keyingi mahalliy kunda ishlaydi, ertasi kuni tugaydi;
  - XP real va ligada hisoblanadi;
  - bir kunda bittadan ko'p emas.

### R5. Kunlik vazifalar (egasi qarori D5)

- **Talab.** Har kuni 3 ta kichik vazifa:
  - XP;
  - daqiqa;
  - ≥90% natijali N dars.
- **Mukofot.** Har bir vazifaga real mukofot. Hammasi bajarilsa, R4 ertangi mukofot.
- **Learning Loop.** Missiyalar bilan birlashtiriladi, ikki tizim bo'lmaydi.
- **Ma'lumot.** Yangi jadval kerak bo'lishi mumkin, shuning uchun alohida OpenSpec.

### R6. Seriya zinasi, comeback va eslatma

OpenSpec Stage 3, 4 va 6 (o'zgarishsiz). D6 dalili: Duolingo javobsiz push'ni 1 soatdan keyin qayta yuboradi va 23:50 da kechki saver yuboradi.

### R7. Yumshoq xato va xatolarni oxirida qayta ishlash (P2)

- UIUX-007 (dars ichidagi takror, flag OFF) egasi QA dan keyin yoqiladi.
- 2–4 variantli tanlov kartalarida xato variant o'chadi (tajriba sifatida, flag bilan).

## Kesishgan talablar

| Soha | Talab |
|---|---|
| Ma'lumotlar bazasi | R1, R3 va R4 JSON kalitlari bilan, migratsiyasiz. R5 yangi jadval talab qilishi mumkin: lokal Postgres'da up/down, `DATABASE_URL` assert (xotiradagi qoida) |
| Analitika | Mavjud `moment_shown` / `moment_completed`, yangi `kind` qiymatlari. Dars ichida: `combo_moment` (count), `lesson_quit_prompt` (`shown`/`stay`/`quit`), `perfect_lesson`. Mavjud analitika qamrovi guard'i (`check_analytics_coverage.py`) |
| Lokalizatsiya | UZ/RU/TJ kanonik kataloglarda; `i18n_build_all_catalogs.py --check` |
| Panda grafikasi | [CHARACTER_EMOTIONS.md](CHARACTER_EMOTIONS.md) dagi 8 holat; #434 modelining eksportlari (ALR-28), Rive state machine |
| Performance | Animatsiyalar CSS/Lottie/Rive; dars kartasi almashinuviga ≤16 ms qo'shimcha; ovoz fayllari ≤30 KB, oldindan yuklanadi |
| Rollback | Har bosqich server flag (earnback, ertangi mukofot, vazifalar) yoki PR revert (klient). Yangi JSON kalitlarini eski klientlar e'tiborsiz qoldiradi |
| Test | Server: SQLite + PG (alohida DB, port 55439). Web: Node va Playwright (Telegram host + PWA). Android: JVM testlari, lint, Direct instrumentation (Play'da yiqiladi, xotiradagi qoida) |
| Qabul | Penpot tasdig'i → lokal testlar → CI → egasi PR'ni tasdiqlaydi → deploy → 7 kunlik faqat o'qish rejimidagi o'lchov. Haqiqiy qurilmada tekshirilmagani "tasdiqlangan" deb yozilmaydi |

### R8. Dars formatlarini boyitish (egasi 2026-12-22, ALR-42)

**Egasi:** "dars formatlari boyigan sari zerikish kamayadi va qadr oshadi".

**Hozir HSK AI'da bor** (`course_v3_data`, 425 qism):

- `active_word`, `pronunciation`, `listening_choice`, `meaning_guess`, `translation_choice`, `match_pairs`;
- `hanzi_choice`, `pinyin_choice`, `quick_quiz`;
- `sentence_builder`, `reverse_builder`, `gap_fill`, `dialog_cloze`;
- grammar, picture review, speak;
- qalam tugmasi (`writebtn`): lug'atdagi yozuvchini ochadi (chiziq ma'lumoti 1 055 belgi uchun bor). Bu baholanadigan dars kartasi emas.

**Ierogliflar uchun darsda yo'q formatlar** (Duolingo xitoy kursida ko'rilgan, K63–K99):

| # | Format | Duolingo | HSK AI'da | Talab |
|---|---|---|---|---|
| F1 | **Namuna bo'yicha chizish** | `CHARACTER_TRACE`: kulrang namuna, strelka bilan chiziq tartibi va yo'nalishi | Darsda yo'q. **Lug'atda yozuvchi va 1 055 ta belgining chiziq ma'lumoti bor** (`hsk-extra.js`, Android `assets/strokes`, hanzi-writer-data shakli) | Mavjud ma'lumot va yozuvchini darsga olib chiqish; qolgan belgilar uchun ma'lumot manbasi va uning litsenziyasi tekshiriladi |
| F2 | **Yetishmayotgan chiziqlar** | `CHARACTER_TRACE_FREEHAND_PARTIAL_RECALL` | Yo'q | F1 dan keyin, ayni dars ichida |
| F3 | **Xotiradan yozish** | `CHARACTER_TRACE_FREEHAND_RECALL` | Yo'q | Takror darslarida |
| F4 | **Komponentlardan yig'ish** | «Соберите ханьцзы» (穴 + 工 = 空) | Yo'q | Komponent ma'lumoti (radikal / qism) generator orqali |
| F5 | **Ierogliflarni yozish** | «Введите эти китайские символы»: ko'rsatilgan 有空儿 pinyin klaviaturasi bilan yoziladi (`TRANSLITERATE`) | Faqat tanlash | Matn maydoni, ierogliflarni solishtirish; tizim klaviaturasi/IME bo'lmasa kartani o'tkazish |
| F6 | **Bo'g'in bloklari bilan tinglash** | `SYLLABLE_LISTEN_TAP` (puzzle bloklar) | `listening_choice` | Bloklarni yig'ish varianti |
| F7 | **Qiynalganda keyinga surish** | Chizishda ko'p xato → «пока пропустим», karta dars oxirida qaytadi | Yo'q | Har qanday qiyin kartaga: 3 ta urinishdan keyin dars oxiriga surish |

**Ketma-ketlik qoidasi.** Bitta yangi belgi bir darsda: tanib olish → tovush → chizish (namuna bilan) → chizish (qisman) → tanlash/yozish. LEARNING_ALGORITHMS §3 ga qarang.

**Platformalar.** Web: canvas va pointer events, Telegram'da sahifa skrollini bloklash. Android: Compose Canvas.

**Analitika.** ALR-01 dalillari har yangi formatda yoziladi (recall o'lchovi uchun).

**Alohida OpenSpec** (kontent generatori va yangi karta oilalari).
