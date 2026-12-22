# HSK AI ↔ Duolingo: farqlar tahlili

## Manbalar

**HSK AI (`origin/main` `0d083b604`).**

- Web dars: `app/static/course-v3.html`.
- Momentlar: `app/static/course_v3_data/course-moments.js`.
- Server: `app/services/course_moments.py`, `course_gamification_service.py`, `course_streak_freeze.py`, `course_widget_looks.py`, `course_recap.py`.
- Android: `feature/lesson`, `feature/moments`, `widget/`.
- Analitika: 2026-12-14 – 12-20 dagi production'ni faqat o'qish rejimida tekshirish natijalari (ALR jurnali).

**Duolingo.** [DUOLINGO_MECHANISMS.md](DUOLINGO_MECHANISMS.md) va [SCREEN_CATALOG.md](SCREEN_CATALOG.md).

**Cheklov.** HSK AI Android ilovasi emulyatorda tizimdan chiqqan holatda: faqat Telegram va Google orqali kirish mumkin. Shuning uchun "hozirgi HSK AI" ustuni koddan va avvalgi skrinshotlardan olingan. Jonli skrinshotlar uchun egasi kirishi kerak, qarang [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) Q1.

## Belgilar

- **Ustuvorlik:** P0 (avval tuzatish), P1, P2, P3.
- **Murakkablik:** S (1 PR, bir platforma), M (1 PR, uch platforma), L (bir necha PR yoki migratsiya).
- **Natija:** "+" ijobiy kutilgan natija. Kichik namuna (kuniga 13–30 faol o'quvchi) bilan sabab-oqibat haqida xulosa **qilinmaydi**. O'lchov faqat yo'nalishni ko'rsatadi.

## 1. Dars ichida

| # | Mavzu | Duolingo | HSK AI hozir | Nima yetishmaydi yoki noto'g'ri | Saqlash / moslash / yaratish | Kutilgan natija | Xavf | Ust. | Mur. | Qabul mezoni |
|---|---|---|---|---|---|---|---|---|---|---|
| L1 | To'g'ri javoblar seriyasi | 5/10/15/20/25, keyin uzun sessiyada har 5; katta «N ПОДРЯД» yozuvi, ekranni yopmaydi; seriya keyingi darsga o'tadi; eng uzun seriya saqlanadi | `comboPop` har 5 da **butun ekranni yopadi** (1,35 s), maymun va ajdaho bilan (ALR-28 ga zid); `edgeGlow` 3/5/10; seriya har darsda 0 dan | Yopuvchi overlay; Panda emas; seriya darslararo o'tmaydi; rekord yo'q | **Moslash:** javob maydoni ustida qisqa son yozuvi (≤1,2 s); Panda; seriyani kunning keyingi darsiga uzatish; eng uzun seriya serverda | Oqim buzilmaydi, "yana bitta" hissi | Seriyani uzatish ikki darsni bog'laydi: Telegram/PWA/Android bir xil hisoblashi kerak | P1 | M | 5/10/15/20/25 da yozuv chiqadi; kiritish to'xtamaydi; kunning ikkinchi darsida seriya davom etadi; uch platformada bir xil |
| L2 | Progress chizig'i issiqligi | 0 yashil → 3 sariq → 5 to'q sariq → uzun seriya ko'k gradient; xatosiz dars uchqunlari | Chiziq bir rangda; issiqlik ekran chetida (`edgeGlow`) | Ko'z qaraydigan joyda emas | **Moslash:** chiziq rangini 3/5/10 bilan o'zgartirish, chetdagi glow olib tashlanadi | Chalg'itmasdan "isinish" hissi | Ranglar brend tokenlarida bo'lishi kerak | P1 | S | 4 holat 320/390/430 px da; reduced-motion |
| L3 | To'g'ri javob ovozi | 15 bosqichda ko'tariladigan ton, 5 va 10 da alohida ovoz | Bitta `beep` | Ovozda o'sish yo'q | **Moslash:** 3–5 bosqichli ko'tariluvchi ton (o'z ovozimiz) | Kichik dofamin | Ovoz o'chiq bo'lsa ta'siri yo'q | P2 | S | Ovozlar o'zimiz yaratgan; ovoz sozlamasi hurmat qilinadi |
| L4 | Seriya uchun mukofot | Kombo lahzasida ehtimollik bilan energiya (+3) | Yo'q (energiya rad etilgan, ALR-10) | Seriyaga real mukofot yo'q | **Yaratish (egasi qarori):** seriya lahzasida kichik real mukofot, masalan +XP. Ehtimollik serverda, faqat real XP | Sifatli o'qishga turtki | Ligadagi XP balansi; "soxta mukofot" qoidasi | P2 | M | Server tasdiqlagan XP; dars ichida bir martadan ko'p emas |
| L5 | Dars o'rtasidagi personaj | ~50% da Duo chetdan chiqib bir gap aytadi, energiya sarflanmaydi | Yo'q (ALR-25 rejada: feedback bar ichida) | — | **Yaratish:** yarim yo'lda Panda bir satr (to'liq ekran emas, feedback bar ichida yoki alohida qisqa karta, egasi tanlaydi) | Charchoqni bo'ladi | Dars uzayishi | P1 | M | Faqat yaxshi ketayotganda; dars vaqtiga ta'sir ≤2 s |
| L6 | Tanlovdagi xato | Noto'g'ri variant o'chadi, o'quvchi to'g'risini topadi, xato hisobga yoziladi | Xato bar + to'g'ri javob ko'rsatiladi | Yumshoq urinish yo'q | **Moslash (tajriba):** faqat 2–4 variantli tanlov kartalarida "o'chib ketadi" | Kamroq ranjish, o'zi topish | Juda oson bo'lib qolishi mumkin; mastery hisobiga ta'siri | P2 | M | Xato ALR-01 dalilida yoziladi; grading o'zgarmaydi |
| L7 | Xatolarni oxirida qayta ishlash | Darsdan keyin «исправим ошибки», bepul | Adaptiv ta'mirlash kartalari (UIUX-007, `_repair`, flag OFF) | Production'da o'chiq | **Saqlash va yoqish:** UIUX-007 ni egasi QA dan keyin yoqish; oxirida qisqa sarlavha | Xato o'z vaqtida tuzatiladi | Dars uzayadi | P1 | S | Flag ON qilingandan keyin dars tugatish ulushi tushmaydi |
| L8 | Qiynalishni aniqlash | `frustration_*`, «osonroq dars» taklifi | Yo'q | — | **Yaratish (keyinroq):** ≥N xato bo'lganda osonroq takror taklifi. N ALR-01/08 dalilidan | Tashlab ketishni kamaytiradi | Kam ma'lumot (ALR-08 data-gated) | P2 | M | N data asosida; A/B yo'q, faktlar bilan o'lchanadi |
| L9 | Chiqish oynasi | Yig'layotgan Duo, «yana 1 daqiqa», «Учиться дальше» / qizil «Выйти» | Dars progressi saqlanadi (`saveLessonResume`); chiqishda qanday oyna chiqishi tekshirilmagan | Qolgan vaqt aytilmaydi | **Moslash:** Panda (xafa poza), «Yana N daqiqa qoldi» (real hisob), asosiy tugma «Davom etish» | Yarim tashlashni kamaytiradi | Manipulyativ ko'rinmasligi kerak (qisqa matn) | P1 | M | N = qolgan kartalar × o'rtacha vaqt; UZ/RU/TJ |
| L10 | «Tinglay olmayman / gapira olmayman» | Shu darsda o'tkazish | `Foundation.skipSpeak` bor; tinglash uchun yo'q | Tinglashni o'tkazish yo'q | **Moslash:** tinglash kartalari uchun ham | Jamoat joyida ham dars | Tinglash mahorati kamayishi | P2 | S | Faqat shu dars; analitikada belgisi |
| L11 | Yangi ierogliflar ketma-ketligi | Tanib olish → tinglash → chizish (namuna) → chizish (xotiradan) → talaffuz | Lug'atda yozuvchi va 1 055 belgi chiziq ma'lumoti bor, darsda qalam tugmasi uni ochadi; baholanadigan yozish kartasi yo'q | Bitta belgi bo'yicha ko'p modallikli ketma-ketlik kafolatlanmagan | **Moslash (kontent):** `course_v3_data` generatorida belgi uchun tartib | Yaxshiroq eslab qolish | Kontent qayta generatsiyasi | P2 | L | Generator testlari; ALR-01 recall o'lchovi |

## 2. Dars yakuni

| # | Mavzu | Duolingo | HSK AI hozir | Nima yetishmaydi | Harakat | Ust. | Mur. | Qabul |
|---|---|---|---|---|---|---|---|---|
| E1 | Natija ekrani | «Конец урока!» → Duo + sarlavha + 3 karta (XP, aniqlik, vaqt), karta sarlavhasi qiymatga qarab, «Забрать опыт» | Gibrid natija ekrani (ALR-29), aniqlik bo'yicha sarlavhalar | Vaqt kartasi va "olish" harakati yo'q | **Moslash:** 3 karta (XP, aniqlik, vaqt); sarlavha qiymatga qarab bir so'z; «XP olish» tugmasi ixtiyoriy | P1 | M | Raqamlar serverdan; matn ALR-23 bo'yicha |
| E2 | Xatosiz dars | Alohida ovoz va 8 xil poza | Bir satr | O'z reaksiyasi yo'q | **Yaratish** (ALR-25 bor): xatosiz darsda alohida Panda pozasi va ovoz | P1 | M | Faqat real 0 xato |
| E3 | Yakun ekranlari navbati | Klient yig'adi, server tartiblaydi (`mustShow` / `canWait`), har darsda 3–9 ekran | Arbiter: bitta moment (ALR-15) | — | **Saqlash:** bizning "bitta moment" qoidamiz (egasi qarori). Duolingo'dan faqat `mustShow` / `canWait` g'oyasi: kechiktirish mumkin bo'lgan moment ertaga o'tadi | P2 | M | Moment yo'qolmaydi (S0 bilan bog'liq) |
| E4 | Seriya ekrani | Bir satr, son, hafta, «До завтра» | ALR-16b xuddi shunday | — | **Saqlash** | — | — | — |
| E5 | Kunlik vazifalar | 3 ta kichik vazifa, sandiq, oylik nishon | Yo'q | Kunlik "kichik maqsadlar" yo'q | **Yaratish (egasi qarori D5):** 3 ta vazifa (XP, daqiqa, ≥90% dars) va real mukofot; Learning Loop "missiya" bilan birlashtirish | P1 | L | Server vazifalarni beradi; mukofot real; uch platforma |
| E6 | Ertangi mukofot | Sandiqdan "ertaga ochiladi" bonus (23 soat) | Yo'q | Ertaga qaytish uchun sabab yo'q | **Yaratish (egasi qarori):** dars yakunida "ertaga ochiladi" mukofoti (masalan, ertangi birinchi darsga ×2 XP), vidjet va eslatmada ko'rinadi | P1 | M | Faqat ertangi mahalliy kunda ochiladi; bir kunda bitta |
| E7 | Takrorlash ochkosi | Takrorlash +5, yangi dars +30, Legend +40 | Takrorlash ham to'liq XP | Takror va yangini farqlash yo'q | **Moslash (ehtiyot bilan):** takror XP kamroq; Legend o'rniga "xatosiz qayta o'tish" bonusi | P3 | S | Liga balansiga ta'sir tekshiriladi |

## 3. Seriya va qaytish

| # | Mavzu | Duolingo | HSK AI hozir | Nima yetishmaydi | Harakat | Ust. | Mur. | Qabul |
|---|---|---|---|---|---|---|---|---|
| S1 | Muzlatish | Standart, society, sovg'a; tasodifiy sovg'a; ketib qolish xavfida sovg'a; muzlatishdan keyingi nudge | 0–2 zaxira, 7-kunda +1, sandiqdan, `freeze_used` moment | Tasodifiy va "xavfli" sovg'a yo'q | **Saqlash**; keyinroq (P3) churn xavfida bitta sovg'a | P3 | M | — |
| S2 | Seriyani tiklash | Hamma uchun earnback (N sessiya, 3–5 kun), pullik repair, do'st yordami, vidjet bilan repair | Faqat Pro repair (oyiga 1, 48 soat) | Bepul yo'l yo'q | **Yaratish:** earnback (OpenSpec Stage 2, D1) | P1 | L | Server testlari SQLite/PG; flag |
| S3 | Maqsad zinasi | 7/14/30/50 → 75/100… 365; 1-kun maks. 3-pog'ona; har kuni mukofot | 7/14/30/50; 50 dan keyin hech narsa | Zina yo'q | **Moslash:** Stage 3 | P2 | M | — |
| S4 | Society / Elita | 7-kunda induction, 30/100/365 mukofot | Yo'q | — | **Keyinroq:** 30-kun freeze slot, 100-kun nishon | P3 | M | — |
| S5 | Qaytgan o'quvchi | Haftalik login sovg'alari, comeback XP boost, takror tuguni, birinchi dars yumshoq | Comeback ignite + goal | Birinchi dars yengillatilmagan | **Moslash:** Stage 4 + qaytganda SRS due so'zlar bilan qisqa takror (bor xizmat) | P2 | M | — |
| S6 | Eslatma | 1 soatdan keyin qayta yuborish; 23:50 dagi kechki saver | D39 shadow +3 soat, 22:00 gacha | 21:00 kontakt bilan ishlamaydi | **Egasi qarori 12-28 (D6)** | P1 | M | Shadow ma'lumoti |

## 4. Analitikadagi muammolarni qayta baholash

Ma'lumot: 2026-12-14 – 12-20, faqat o'qish rejimi. Kuniga 13–30 faol o'quvchi, shuning uchun xulosalar ehtiyot bilan.

| Muammo | Dalil | Baho | Harakat |
|---|---|---|---|
| **26 ta moment ko'rsatilmadi** (24 ignite, 1 goal_reached, 1 record) | `moment_state.pending` ko'rsatilmay qolgan | **Haqiqiy nuqson bo'lishi mumkin**, lekin sababi hali isbotlanmagan. Gipotezalar: Android APK'da ekranlar yo'q (5 tasi `android_*`); onboarding yo'li (5 ta `course_onboarding`); kun tugashidan oldin qaytmaslik (dizayn bo'yicha) | OpenSpec Stage 0: yo'l va platforma bo'yicha sanash, keyin tuzatish |
| **Android Smart: 58% rad etildi** (`client_declined_before_post`, 31/53) | 16 o'quvchi | Kichik namuna, lekin ulush katta. Klient rad etish sababi noma'lum (ruxsat, kanal, vaqt?) | Alohida tergov (Smart domeni). Duolingo'da ruxsat so'rash 8–12 marta va kontekstda (dars yakunida seriyadan keyin) |
| **D39 follow-up deyarli ishlamaydi** | 7 kunda 8 nomzod; 14 kontakt soat 21:00 da | Mantiqiy nuqson: +3 soat 22:00 ga yetmaydi | D6 qarori; Duolingo dalili: 1 soat va 23:50 |
| **Seriya boshlangandan keyingi D1 qaytish 24% → 19%** | 34/139 vs 14/72 | **Statistik farq yo'q** (namuna kichik). Momentlar "yomonlashtirdi" degan xulosa yo'q | D7 va 2–4 hafta kuzatish |
| **Ignite tugatgan vs tugatmagan D1: 5/17 vs 5/25** | — | Juda kichik | Faqat yo'nalish |
| **Sekin COMMIT (DB)** | 179 marta ≥1 s, o'sib bormoqda | Infratuzilma. Momentlar va eslatmalar yozilishiga ta'sir qiladi | Alohida (NXT-017) |

## 5. Integratsiya: vidjet agenti bilan

Qarang [WIDGET_ICON_NEW_FINDINGS.md](WIDGET_ICON_NEW_FINDINGS.md), "Integratsiya nuqtalari". Bizning OpenSpec rejamizdan **Stage 5 (vidjet holatlari) olib tashlanadi**. U vidjet agentining hududi. Biz faqat server snapshot maydonlarini beramiz:

- `streak_earnback`;
- ertangi mukofot (agar qabul qilinsa).

## 6. Qo'shimcha (2026-12-22, egasining savollari)

### Kalendarga dars qo'shish

| Duolingo | HSK AI hozir | Taklif |
|---|---|---|
| Dars yakunida (server tanlasa): vaqt tanlash → ruxsat → har kuni takrorlanadigan hodisa va eslatma; o'zgartirish yoki o'chirishni kuzatadi; Super va vidjet takliflari bilan bitta joyda raqobat qiladi | Yo'q. Smart eslatma vaqti bor | **Yaratish (P2, M).** Seriyaning 2–3-kunidan keyin bir marta (arbiter orqali, boshqa moment bo'lmagan kunda): «Darsni kalendarga qo'shamizmi?». Vaqt Smart'ning shaxsiy vaqtidan taklif qilinadi. Android: `CalendarContract` `ACTION_INSERT` intent (ruxsatsiz, o'quvchi o'zi saqlaydi). iPhone PWA va Telegram: server bergan `.ics` havola (har kuni takrorlanadi, 0 daqiqalik eslatma). Hodisani boshqarish yo'q, faqat yaratish. O'lchov: `calendar_offer_shown/added` va keyingi 7 kunda dars soati ayni vaqtga to'g'ri kelishi |

### «Mashqlar» o'rniga «Vazifalar» bo'limi

| Fakt | Dalil |
|---|---|
| Duolingo pastki menyusida Vazifalar 2-o'rinda; Practice hub ikkinchi darajada | [KUZ] K47 tablar: Learn, Goals, Leagues, Feed, Super, «…» |
| Vazifalar tabi: kunlik vazifalar (3 ta, 23 soat), oylik vazifa (20 ball → oy nishoni), do'st bilan vazifa | [KUZ] K48–K49 |
| Kunlik vazifa bajarilsa ball beradi, ballar oylik nishonga yig'iladi | [KOD] `earn_num_quest_points_this_month_to_claim_your_month_badge`, `MonthlyChallenge*` |
| HSK AI menyusi: Kurs, Mashqlar (lug'at, tayyor iboralar, tanib olish, talaffuz, test markazi, xatolar), AI Voice, Reyting, Profil | `course-v3.html` `renderMashq`, `renderVoice` |

**Baho.**

- Oylik vazifa foydali, lekin faqat kunlik vazifalar ustiga qurilganda. U kunlik ballarni bitta uzoqroq maqsadga yig'adi: oy nishoni (Learning Loop kolleksiyasiga mos).
- Mashqlarni AI Voice bilan birlashtirib, bo'shagan joyga Vazifalar tabini qo'yish Duolingo tuzilishiga to'g'ri keladi.

**Shartlar.**

1. Birlashgan tab yangi nom oladi (masalan «Amaliyot»), AI Voice uning birinchi kartasi bo'ladi.
2. Xatolar va test bir bosishda qoladi. Xatolar vazifa sifatida ham chiqadi («5 ta xatoni tuzat»).
3. Avval faqat o'qish rejimida tekshiruv: Mashqlar ichidagi har bir bo'lim qancha ishlatilgani (agar biror bo'limni ko'pchilik ishlatsa, u yashirinib qolmasin).
4. Bu navigatsiya o'zgarishi: AGENTS.md risk-audit, Mini App = PWA = Android birga, Penpot.
5. Vazifalar faqat real mukofot bilan (XP, muzlatish, ertangi mukofot), gem yo'q.

**Ustuvorlik:** P1, murakkablik L (alohida OpenSpec ALR-40).

### Vidjet va ikonka bir xil holatda

Duolingo'da ikkalasi bitta seriya holatidan foydalanadi [VID §12]:

- `XpSummaries`;
- `STREAK_FROZEN_APP_ICONS`.

Tavsiya: server bitta "bosh ekran holati"ni bersin, vidjet ham, ikonka ham shuni o'qisin:

- bugun bajarildi;
- xavf ostida (vaqt bosqichi bilan);
- muzlatilgan;
- tiklash ochiq;
- milestone;
- qaytgan o'quvchi.

Ikonka sekin almashadi (Android alias cheklovlari), shuning uchun u faqat yirik holatlarni ko'rsatadi. Vidjet nozik bosqichlarni ko'rsatadi. Bu vidjet agentining hududi; bu yerda faqat yo'nalish.

### Bizdagi matnlar haqida

**Egasi qarori (2026-12-22).** Seriya satrlari (masalan, RU «Я знал, что вы вернётесь! Жду вас и завтра») Duolingo uslubida **shundayligicha qoladi**. Qayta yozish taklif qilinmaydi.

### Hozirgi HSK AI skrinshotlari

`Screenshots/hskai-e2e/` papkasida, `main` dagi joriy web koddan e2e testlar orqali olingan:

- olov yoqish va maqsad;
- 2- va 6-kun seriya, UZ/RU/TJ.

Emulyatordagi HSK AI 1.7.22 eski versiya va tizimdan chiqqan (egasi tasdiqladi).

### Kunning 2-darsidan keyingi ekranlar (yangi kuzatuv)

| Duolingo | HSK AI hozir | Taklif |
|---|---|---|
| `STREAK_NUDGE`: 3 kunlik qator, ertangi kun joyida personaj, «Ertaga qaytasizmi, [ism]?» va bitta tugma | Kunning 2-darsidan keyin seriya momenti yo'q (to'g'ri), o'rnida hech narsa yo'q | **Moslash (P1, S):** kunning 2-darsidan keyin arbiter orqali bir marta (boshqa moment bo'lmasa) Panda ertangi kun joyida, ism bilan bitta savol |
| `DAILY_LEARNING_SUMMARY`: bugun takrorlangan so'zlar soni va aniqlik (katta raqam), ulashish | Ma'lumot bor (ALR-01 kunlik takror agregati), ekran yo'q | **Yaratish (P1, M):** kunning 2-darsidan keyin «Bugun N ta so'z, X%». Raqamlar serverdan (`course_word_review_daily`) |
| Chizishda qiynalsa «keyinroq», karta dars oxiriga suriladi | Yozish kartasi bor (writer) | **Moslash (P2):** 3 ta noto'g'ri chiziqdan keyin kartani dars oxiriga surish |

### Vazifalar bo'limi: 2026-12-22 yangilanishi

Batafsil: [QUESTS_RESEARCH.md](QUESTS_RESEARCH.md). Ma'lumotga qarab tuzatilgan baho:

- **«Mashqlar» o'rniga «Vazifalar» to'g'ridan-to'g'ri almashmaydi.** Mashqlar bo'limining AI Voice, xatolar va test qismlari ishlatiladi (42, 12, 16 o'quvchi, 30 kunda). Ularni yo'qotib bo'lmaydi: ikkinchi darajali «Amaliyot» sahifasiga ko'chiriladi.
- **Kunlik vazifalar bajariladi:** 61% faol kunda 2+ dars bo'lgan, shuning uchun «1 dars», «2 dars» va «20 XP» to'plami haqiqatga yaqin.
- **Do'st bilan vazifa hozir ishlamaydi:** oxirgi haftada ikkalasi ham o'qigan juft 1 ta. Panda bilan va umumiy haftalik maqsad bilan boshlanadi.
- **Faollik chuquri:** 51% o'quvchi 30 kunda 1 kun o'qigan. Vazifalar 1 ta oson vazifa bilan boshlanishi kerak.
