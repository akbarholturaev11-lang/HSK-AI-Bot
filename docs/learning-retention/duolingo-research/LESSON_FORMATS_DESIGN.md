# Yangi dars formatlari: Duolingo etaloni va HSK AI maqsadli dizayni

**Egasi qarori (2026-12-22):** yangi dars ekranlari ham Duolingo'nikidek bo'ladi, faqat **personaj (Panda)** va **interfeys ranglari** bizniki.

Prototiplar: [Prototypes/lesson-formats.html](Prototypes/lesson-formats.html) (jonli Panda: `HSKCharacters.render`), kadrlar `Prototypes/HSKAI-*.png`, varaqlar `Prototypes/sheet-1.png`, `sheet-2.png`. Etalon kadrlar `Screenshots/K*.png`. O'lchovlar `catalogs/measurements.json`.

Dalil belgilari [MASTER_RESEARCH.md](MASTER_RESEARCH.md) da. [PROTOTIP] bu hozirgi taklif, ilovada yo'q.

## 1. Umumiy kadr (etalondan o'lchangan)

Ekran 1080×2400 px, zichlik 420 dpi, ya'ni 1 dp = 2,625 px, kadr 411×914 dp [KUZ].

| Qism | Etalon (dp) | Izoh |
|---|---|---|
| Holat paneli | 0–43 | tizimniki |
| Yuqori qator | y 66–98 | yopish (X) x 16–48; progress x 64–322 (258 dp), balandligi ≈20 dp; o'ngda energiya x 338–395 |
| Sarlavha | y 114–144, x 16–395 | qalin, 24 sp, bitta qator (ba'zan ikki) |
| Mashq maydoni | y 150–750 | har format o'ziniki |
| Pastki panel | y 754–914 (160 dp) | javobdan keyin chiqadi; chap-o'ng chekka 16 dp |
| Tugma | y 822–874, x 16–395 | balandligi 52 dp + 4 dp «lab» (pastki soya); radius ≈16 dp |
| Panel ichidagi xabar | y ≈781–803 | ikonka + qalin 22 sp matn; o'ngda «xato haqida xabar» belgisi |

Ritm: yuqoridan pastga **sarlavha → mashq → pastki panel**, bitta asosiy tugma, tugma doim bir joyda.

### Rang xaritasi: etalon → HSK AI tokeni

Faqat interfeys ranglari almashadi (mavjud `design-tokens.css`, ikkala tema ham).

| Rol | Etalon | HSK AI tokeni |
|---|---|---|
| Fon | #FFFFFF | `--hsk-paper` #FDF9F0 |
| Matn | #4B4B4B | `--hsk-ink` #211D17 |
| Progress to'ldirilishi | #58CC02 | `--hsk-cinnabar` #E04A40 (hozirgi `.pbar>i`) |
| Progress izi | #E5E5E5 | `--hsk-divider` #EAE0CC |
| Progress: ketma-ket 5+ | #FFC800 | `--hsk-gold` #E9A916 |
| Asosiy tugma | yashil #58CC02 / lab #58A700 | brend: `--hsk-cinnabar` / lab `--hsk-cinnabar-ink` #B23530 |
| To'g'ri panel va tugma | #D7FFB8 / #58CC02 | `--hsk-jade-soft` #E3F4EA / `--hsk-jade` #2FA06A (hozirgi `.fbar.ok`) |
| Xato panel va tugma | #FFDFE0 / #FF4B4B, lab #EA2B2B | `--hsk-cinnabar-soft` #FDEBE7 / `--hsk-cinnabar` (hozirgi `.fbar.no`) |
| Ovoz tugmasi, ko'rsatma strelka | ko'k #1CB0F6 | `--hsk-blue` #2E86C1 |
| Kulrang namuna belgi | #E5E5E5 | `--hsk-divider` |
| Qora chiziq (chizilgan) | #4B4B4B | `--hsk-ink`, yumshoqroq #3A332B |

Eslatma: bizning brend (kinovar) va «xato» bir oiladan. Xato holatini rangdan tashqari belgi (✕ ikonka, matn) ham ajratadi, mavjud `.fbar.no` shunday.

### Panda holatlari (`HSKCharacters.render("panda", mood)`)

Mavjud: `idle`, `talk`, `correct`, `wrong`, `celebrate`, `proud`, `dismissive`, `one-heart`, `loading`. Yangi poza kerak emas. Panda qo'llanmasi (`design/panda/README.md`): xatoda yig'lamaydi va cho'chimaydi, o'quvchiga engashib yordam beradi. Shuning uchun etalondagi yig'layotgan personaj o'rniga «yordam» (`wrong`) holati ishlatiladi.

## 2. Formatlar

### F1 · Namuna bo'yicha chizish (`trace_guided`)

**Etalon:** K63, K64, K66 [KUZ]; kod `CHARACTER_TRACE` [KOD].

- Tepada ovoz tugmasi, pinyin va ierogliflar qatori, nishon belgi ko'k.
- Maydon: ikki tomonli punktir o'q (vertikal x=206 dp, gorizontal y≈525 dp), ustida **kulrang namuna belgi** (~270 dp).
- Birinchi chiziq boshida **ko'k doira ichida strelka** (44 dp) va qisqa punktir yo'l: chiziq boshlanishi va yo'nalishini ko'rsatadi.
- To'g'ri chizilgan chiziq kulrangdan **to'q rangga** o'tadi, keyingisiga strelka ko'chadi.
- Hammasi tugagach pastki panel: «Супер!» [KUZ] K64.
- Pastki «Проверить» tugmasi hamma chiziq tugaguncha faol emas.

**HSK AI [PROTOTIP]:** `HSKAI-trace1.png`, `HSKAI-trace2.png`.

- Tokenlar yuqoridagi jadvaldan; belgi shrifti: kaishu uslubidagi (STKaiti / Noto Serif CJK SC), chiziq qalinligi ≈17 dp.
- Panda ko'rinmaydi (mashq maydoni bo'sh qoladi), faqat to'g'ri panelda kichik `correct` Panda (46 px) mumkin.
- Ma'lumot: hanzi-writer-data shakli, ya'ni `strokes` (kontur) va `medians` (o'q chizig'i). **Allaqachon bor:** 1 055 belgi, `hsk-extra.js` va Android `assets/strokes`.
- Chiziqni tekshirish: lug'at sahifasiga (`hsk-lugat.html`) **HanziWriter kutubxonasi** kiritilgan, unda `quiz`, `leniency` va `showHintAfterMisses` bor (grep bilan tasdiqlandi). Lug'at sahifasi uni aynan qanday ishlatishi va chegaralari **tekshirilmagan**; darsga olishdan oldin shu o'qiladi.

### F2 · Yetishmayotgan chiziqlar va «keyinroq» (`missing_strokes`)

**Etalon:** K70b, K98, K99, K89 [KUZ]; kod `CHARACTER_TRACE_FREEHAND_PARTIAL_RECALL` [KOD].

- Belgining bir qismi tayyor (qora), yetishmaydigan qismi ko'rinmaydi. O'quvchi qolganini chizadi.
- To'g'ri bo'lsa «Замечательно!» / «Превосходно!».
- Chiziqlar ko'p marta noto'g'ri bo'lsa pastki panel **xato rangida**, matni «**Давайте пока пропустим.**», tugma «**ПОНЯТНО**». Karta yiqilmaydi: butun belgi ko'rsatiladi va **shu darsning oxirroq qismida qaytib keladi** (K98 da kuzatildi) [KUZ].
- Qancha xatodan keyin o'tkazilishi aniqlanmadi [OCHIQ].

**HSK AI [PROTOTIP]:** `HSKAI-miss1.png`, `HSKAI-miss2.png`.

- Oltin chiziq (5+ seriya) va «5 ketma-ket» yozuvi tepada.
- O'tkazish holati xato paneli bilan, lekin **ayblamaydi**: «Hozircha o'tkazamiz.», tugma «Tushunarli». Karta hisobga **xato** sifatida yozilmaydi (egasi qarori kerak: D-F2).
- Taklif qilingan chegara: 3 ta noto'g'ri chiziqdan keyin animatsiyali ko'rsatma, 6 tadan keyin o'tkazish. Bu o'zimizning taklifimiz, Duolingo qiymati noma'lum. (Kutubxonada `showHintAfterMisses` sozlamasi bor; qiymati lug'at sahifasidan o'qiladi.)
- Dars oxirida qaytarish uchun mavjud «adaptiv takror» mexanizmi (UIUX-007, flag OFF) ishlatiladi.

### F3 · Komponentlardan yig'ish (`build_char`)

**Etalon:** K91, K92 [KUZ].

- Sarlavha «Соберите ханьцзы для «…»», qator: ovoz, pinyin, ierogliflarda yetishmayotgan joy ko'k chiziq.
- O'rtada 228×228 dp **punktirli maydon**; tepa yarmi och ko'k rangda va ichki punktir bilan ajratilgan (yuqori komponent joyi).
- Pastda 2 ta plitka, har biri 80×80 dp, radius 16, oq fon, 2 dp kulrang chiziq va pastki «lab» (K91: 穴 va 工).
- Plitka bosilsa maydondagi o'z joyiga uchib boradi. Hammasi joyida bo'lsa «Проверить» faollashadi.

**HSK AI [PROTOTIP]:** `HSKAI-build.png`.

- Ma'lumot: belgi → komponentlar ro'yxati va ularning joyi (tepa/past/chap/o'ng). Hozir **yo'q**; birinchi 100–200 belgi uchun qo'lda tuziladi (`gen_course_v3_from_seed.py` yangilanadi). Tayyor ochiq dekompozitsiya ma'lumotini ishlatish faqat litsenziyasi tekshirilgandan keyin [OCHIQ].

### F4 · Ierogliflarni yozish (`type_hanzi`)

**Etalon:** K93, K94 [KUZ]. Eslatma: bu **pinyin klaviaturasi bilan ko'rsatilgan ierogliflarni terish** (avval noto'g'ri yozilgandi, qarang [VERIFICATION_LOG.md](VERIFICATION_LOG.md)).

- Sarlavha «Введите эти китайские символы».
- Markazda ovoz tugmasi (40 dp) va katta ierogliflar (~64 sp, qalin).
- Pastda katta yumaloq matn maydoni (fon #F7F7F7, 2 dp chiziq, radius ≈20 dp), tepasida kiritilgan matn tagiga chizilgan.
- Tepada progress chizig'i ustida **«3 ПОДРЯД»** oltin yozuvi (12 sp) [KUZ].
- To'g'ri: «Верно!».

**HSK AI [PROTOTIP]:** `HSKAI-type.png`.

- Kiritish tizim klaviaturasi bilan; pinyin klaviaturasi yo'q bo'lsa «Klaviatura yo'q» havolasi kartani o'tkazadi.
- Tekshiruv: bo'shliq va tinish belgilarisiz to'liq moslik, faqat soddalashtirilgan yozuv.
- Telegram Mini App'da klaviatura sahifani surib yuborishi mumkin: `visualViewport` bilan pastki panelni ushlab turish kerak [XAVF].

### F5 · Bo'g'in bloklari bilan tinglash (`syllable_tap`)

**Etalon:** K61, K62 [KUZ]; kod `SYLLABLE_LISTEN_TAP`, `LISTEN_TAP` [KOD].

- Chapda personaj, o'ngda ovoz pufagi: **ikki tugma** (oddiy va sekin ovoz).
- O'rtada **javob qatori** (ikki chiziq orasida), pastda **bloklar banki**: har blok pinyin + belgi, chetlari "puzzle" ko'rinishida (o'ngga ishora qiluvchi qirra).
- Blok javob qatoriga o'tganda bankda **kulrang iz** qoladi (joyi saqlanadi).
- Pastda «НЕ МОГУ СЛУШАТЬ» havolasi (K19).
- To'g'ri javobdan keyin «Замечательно! Перевод: …» (tinglash kartasi ma'noni ham ko'rsatadi).

**HSK AI [PROTOTIP]:** `HSKAI-syl.png`.

- Personaj Panda (`idle`), ovoz tugmalari bizning ko'k tokenda.
- Mavjud `listening_choice` kartasi o'rniga emas, **qo'shimcha** variant; mavjud so'z/gap bo'g'inlari va chalg'ituvchilar kontent generatorida.
- Audio: mavjud server TTS (`/api/v3/tts`) va oldindan yuklash; sekin variant uchun tezlik 0,75× [PROTOTIP].

### F6 · Darsdan chiqish oynasi (`quit_prompt`)

**Etalon:** K58, K73 [KUZ].

- Pastki varaq, orqa fon xira. Personaj 160 dp, sarlavha «Постойте, до конца урока всего N минут!» (24 sp, markazda), asosiy tugma «Учиться дальше» birinchi, ikkinchi qizil matn «Выйти».
- Hech qanday ish qilinmagan bo'lsa (0 karta) oyna **chiqmaydi** (K124).
- Energiya tugaganda ham chiqadi (K73).

**HSK AI [PROTOTIP]:** `HSKAI-quit.png`.

- Panda `wrong` (yordam) holatida; matn «Yana 1 daqiqa qoldi!»; N haqiqiy hisob (qolgan kartalar × o'rtacha vaqt).
- Chiqish ikkinchi darajali, rangi bo'g'iq (ko'rsatilmaydi qizil bilan, majburlashsiz).

### F7 · Ketma-ket to'g'ri javob (`run_beat`)

**Etalon:** K10, K94; [KUZ], `ComboMoment` [KOD].

- Javob maydoni ustida **katta yozuv** «N ПОДРЯД» (oq kontur bilan, ~54 dp), ekranni to'liq yopmaydi, kiritishni to'xtatmaydi.
- Progress chizig'i rangi seriyaga qarab o'zgaradi (K15 yashil, K98 oltin).
- Chiziq ustida «N ПОДРЯД» kichik oltin yozuv (K94).

**HSK AI [PROTOTIP]:** `HSKAI-run.png`. Oltin `--hsk-gold`, yozuv uchun paper rangli kontur. `comboPop` oynasi olib tashlanadi (OpenSpec `course-engagement-mechanics`, Stage 1).

### F8 · Dars o'rtasida Panda (`mid_coach`)

**Etalon:** K15 [KUZ]; `LessonCoachMidLessonUi` [KOD].

- Oq ekran, personaj chap chetdan qiyshayib mo'ralaydi, bitta gap pufagi, bitta tugma. Energiya sarflanmaydi.

**HSK AI [PROTOTIP]:** `HSKAI-coach.png`. Panda `talk` holatida, bitta qator, bitta tugma. Egasi qarori D8: javob paneli ichida yoki alohida qisqa karta.

## 3. Matnlar (taklif, kanonik katalog tekshiradi)

Qisqa matn qoidasi (ALR-23). UZ prototipda; RU va TJ taklif.

| Joy | UZ | RU | TJ |
|---|---|---|---|
| F1 sarlavha | «bo'sh vaqt» belgisini chizing | Нарисуйте иероглиф «свободное время» | Иероглифи «вақти холӣ»-ро кашед |
| F2 sarlavha | Yetishmayotgan chiziqlarni qo'shing | Добавьте недостающие черты | Хатҳои намерасидаро илова кунед |
| F2 o'tkazish | Hozircha o'tkazamiz. · Tushunarli | Пока пропустим. · Понятно | Ҳозир мегузаронем. · Фаҳмо |
| F3 sarlavha | «bo'sh vaqt» belgisini yig'ing | Соберите иероглиф «свободное время» | Иероглифи «вақти холӣ»-ро ҷамъ кунед |
| F4 sarlavha | Shu ierogliflarni yozing | Напишите эти иероглифы | Ин иероглифҳоро нависед |
| F5 sarlavha | Nimani eshitdingiz? | Что вы услышали? | Чӣ шунидед? |
| F5 havola | Eshita olmayman | Не могу слушать | Шунида наметавонам |
| F6 | Yana N daqiqa qoldi! · Davom etish · Chiqish | Осталось N мин! · Продолжить · Выйти | N дақиқа монд! · Идома додан · Баромадан |
| F7 | N ketma-ket! | N подряд! | N пайдарпай! |
| F8 | Yaxshi ketyapsiz! | Отлично идёте! | Хуб пеш меравед! |

## 4. Ovoz, haptik, harakat

Etalon [RES], [KOD], [KUZ]; HSK AI uchun hammasi **yangi**, o'z ovozimiz.

| Lahza | Etalon | HSK AI |
|---|---|---|
| To'g'ri javob | 15 bosqichli ko'tariluvchi ton | 3–5 bosqichli ko'tariluvchi ton |
| 5 / 10 ketma-ket | alohida «chaqmoq» ovozlari + haptik | alohida qisqa ovozlar + `vibrate` / `HapticFeedback` |
| Chizish | chiziq tugaganda kichik «tak» | chiziq tugaganda yengil tebranish |
| O'tkazish | yumshoq ovoz | ovozsiz, faqat panel |
| Reduced motion | — | animatsiyasiz o'tadi |

## 5. Qabul mezonlari (har format uchun)

1. Bir tayanch kadr: 320, 390 va 430 px, Telegram Mini App va PWA bir xil (`course-v3.html`), Android Compose bir xil joylashuv.
2. Pastki tugma har doim bir joyda, kirish maydoni klaviatura ochilganda yopilmaydi.
3. Tekshiruv natijasi serverda tasdiqlangan darsga ta'sir qilmaydi: baholash mavjud mastery va ALR-01 dalillariga yoziladi.
4. UZ/RU/TJ matn mos, ierogliflar va pinyin ko'rinadi.
5. Reduced motion, ovoz o'chiq va ruxsatsiz holatlar ishlaydi.
6. Mavjud dars e2e (ikki veb host, Chromium va WebKit) va Android dars testlari o'tadi.
7. Haqiqiy qurilmada egasi ko'radi (chizish uchun barmoq bilan).

## 6. Ochiq savollar

- F2: o'tkazishgacha xato chegarasi (etalonda noma'lum).
- F3: komponent ma'lumoti manbai va litsenziyasi.
- Qolgan belgilar (1 055 dan tashqari) uchun chiziq ma'lumoti manbasi va litsenziyasi.
- Telegram Mini App'da kanvas chizish: sahifani surish va yopish imo-ishorasi bilan to'qnashuv (`disableVerticalSwipes`).
- Hamma formatda tinglash va gapirishni dars bo'yicha o'tkazish tugmalari (F5 da «Eshita olmayman» bor).
