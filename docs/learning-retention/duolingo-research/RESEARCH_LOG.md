# Tadqiqot jurnali

Eng yangi yozuv eng tepada. Sessiya uzilib qolsa, ish shu yerdan davom ettiriladi.

## 2026-12-22

**Tayyorgarlik.**

- Papka ochildi va git'dan chiqarildi (`.git/info/exclude`).
- jadx natijalari scratchpad'dan `Evidence/jadx/` ga ko'chirildi.
- APK imzosi Duolingo'niki ekani tasdiqlandi.
- Vidjet agentining hisoboti o'qildi va nusxasi `Evidence/` ga saqlandi.

**Vidjet agenti allaqachon nimalarni qilgan (takrorlanmaydi):**

- vidjetlar va ilova ikonkalari: katalog 88 + 77, 36 ikonka resursi;
- emulyator soatini surish bilan 2 kunlik seriya, muzlatish, 1/2 himoya va tiklash muddati;
- Trial (7 kunlik Super) taklifining klientdagi shartlari;
- logcat'da "Initializing session end screens" navbati, misol: `SESSION_COMPLETE → SCORE_PROGRESS_TOUCH_POINT → STREAK_EXTENDED → PLUS_PROMO_INTERSTITIAL → …`;
- dars ichida «17 подряд» va «bugun 10 ta yangi so'z» kuzatuvi.

**Oldingi sessiyadan (2026-12-21) olingan statik topilmalar:**

- kombo bosqichlari: 5, 10, 15, 20, 25, keyin uzun sessiyada har 5;
- progress chizig'ining issiqlik holatlari;
- maqsad variantlari 7/14/30/50 va ularning koeffitsientlari;
- milestone kunlari ro'yxati;
- earnback va society;
- 1 soatlik qayta eslatma va 23:50 dagi kechki eslatma.

Bular [DUOLINGO_MECHANISMS.md](DUOLINGO_MECHANISMS.md) ga dalil bilan ko'chiriladi.

**Emulyator.** Hech qaysi emulyator ishlamayapti. Duolingo o'rnatilgan AVD, ehtimol, `Pixel_8`.

## 2026-12-22, 00:25 – 00:41 (emulyator Pixel_8, Asia/Shanghai)

**Darsga qadar.**

- Duolingo ochildi; hisobda seriya 1 kun.
- Seriya oynasi (K02–K03) va dars oldidan energiya taklifi (K05) ko'rildi.

**Dars 6/6.**

- 14 karta o'tildi: 1 ta ataylab xato, tinglash va gapirish o'tkazib yuborildi, xato qayta ishlandi.
- Kuzatuvlar:
  - kombo «50 ПОДРЯД» oldingi darslardan davom etdi;
  - progress chizig'i rangi: ko'k gradient (kombo), yashil (oddiy), oltin (5+ kombo);
  - dars o'rtasida Duo coach chiqdi;
  - «Браво! +3» energiya mukofoti;
  - xatolar dars oxirida energiyasiz qayta berildi.

**Logcat.** `Initializing session end screens [SESSION_COMPLETE, STREAK_EXTENDED, PLUS_PROMO_INTERSTITIAL, PLUS_PROMO_CAROUSEL, DAILY_QUEST_COMPLETE, LEGENDARY_PROMO]`. Pipeline qadamlari: `generate_screens → backend_arrange (≈3,7 s) → finalize`.

**Dars yakuni.** 37 XP, 92%, 5:34 → 2 kunlik seriya → Super taklifi o'tkazib yuborildi → kunlik vazifalar → 2 sandiq: +4 gem va ertaga ochiladigan uch baravar XP.

**Energiya.** Har bir karta 1 energiya sarflaydi: 14 → 6. O'tkazilgan karta va coach ekrani sarflamaydi. Kombo mukofoti +3.

## 2026-12-22, 00:43 – 01:10

**Ikkinchi dars («Практика: ханьцзы»).**

- Energiya taklifi chiqmadi.
- Chiqish oynasi ko'rildi.
- Ierogliflar chizildi.
- Tanlovda xato variant o'chdi.
- Energiya 0 ga tushdi: «Потерять прогресс» bosildi, keyin chiqildi.
- Energiya oynasi: 1/25, 23 s 59 d.

**Tablar.** Vazifalar, Liga, Profil (Liga ismlari hujjatga yozilmadi).

**Animatsiya.** V01 video 4 fps kadrlarga ajratildi, seriya ekrani vaqt chizig'i o'lchandi.

**Kataloglar.** `tracking_events.csv` (1276), `enums.*` (1462), `dataclass_fields.csv` (7682), `resources_inventory.csv` (15 604).

**Hujjatlar to'plami yozildi.**

- `DUOLINGO_MECHANISMS`, `LEARNING_ALGORITHMS`, `TRIGGER_AND_STATE_MATRIX`, `ANIMATION_CATALOG`, `CHARACTER_EMOTIONS`;
- `HSK_AI_GAP_ANALYSIS`, `OPEN_QUESTIONS`, `IMPLEMENTATION_REQUIREMENTS`, `WIDGET_ICON_NEW_FINDINGS`;
- `report.html`.

**OpenSpec `course-engagement-mechanics` qayta ko'rildi va validatsiyadan o'tdi.** Worktree `.claude/worktrees/duolingo-parity`, commit qilinmagan.

**Logcat yozuvi to'xtatildi.**

**Keyingi kuzatuv.** [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) dagi «Keyingi kuzatuv rejasi».

## 2026-12-22, 02:30 – 11:30

- Practice hub ochildi (egasi sichqoncha bilan): K109–K112.
- Vazifalar tabi o'rganildi: K114–K116, `QUESTS_RESEARCH.md`.
- Production'dan faqat o'qish rejimida jami sonlar olindi (shaxsiy ma'lumotsiz).
- Ikonka mexanizmlari: `WIDGET_ICON_NEW_FINDINGS.md` W10–W16.
- Yangi dars formatlari: `IMPLEMENTATION_REQUIREMENTS.md` R8.
- OpenSpec `course-quests-hub` yozildi va commit qilindi (`cca10f4fa`).

## 2026-12-22, 11:30 – 13:30

- Tekshirilmagan bandlar tekshirildi: `VERIFICATION_LOG.md`.
- Practice hub'ga kirish yo'li topildi (pastki varaq).
- Audio va nutq: logcat orqali; muvaffaqiyatli nutq yo'li tekshirilmadi.
- Yangi dars formatlari: `LESSON_FORMATS_DESIGN.md`, prototiplar `Prototypes/`.
- OpenSpec `course-lesson-formats` yozildi va commit qilindi (`ad2b6ed75`).
