# Duolingo 6.109.5 → HSK AI: tadqiqot to'plami (bulutdagi agent uchun kirish nuqtasi)

**Holat:** 2026-12-22 da yakunlandi. Egasi ishni o'zi davom ettiradi; bulutdagi agentga faqat do'stlar beriladi (`planning/course-friends-handoff-20261222`). Bu papka va `openspec/changes/course-engagement-mechanics`, `course-quests-hub`, `course-lesson-formats` **Duolingo'ni qayta tadqiq qilmasdan** ishni davom ettirish uchun yetarli.

## Avval shularni o'qing (shu tartibda)

1. [ROADMAP.md](ROADMAP.md): bajarish tartibi, qarorlar, bulut cheklovlari.
2. Uchta reja: `openspec/changes/course-engagement-mechanics/`, `course-quests-hub/`, `course-lesson-formats/` (`proposal.md`, `specs/`, `design.md`, `tasks.md`; `tasks.md` yagona ro'yxat).
3. Kontekst: [`../ADAPTIVE_LEARNING_RETENTION_CONTEXT.md`](../ADAPTIVE_LEARNING_RETENTION_CONTEXT.md), ALR-31–43 qatorlari va "Reference mechanics" bo'limi.
4. Loyiha qoidalari: `AGENTS.md`, `AI_RULES.md`, `PROJECT_MEMORY.md`.

## Hujjatlar xaritasi

| Fayl | Nima |
|---|---|
| [MASTER_RESEARCH.md](MASTER_RESEARCH.md) | manba, dalil belgilari, chegaralar |
| [DUOLINGO_MECHANISMS.md](DUOLINGO_MECHANISMS.md) | har bir mexanizm: qachon, nima uchun, shartlar, hisob, qaror kimda |
| [LEARNING_ALGORITHMS.md](LEARNING_ALGORITHMS.md) | mashq turlari, xato bilan ishlash, takrorlash |
| [TRIGGER_AND_STATE_MATRIX.md](TRIGGER_AND_STATE_MATRIX.md) | triggerlar va holatlar |
| [SCREEN_CATALOG.md](SCREEN_CATALOG.md) | ekranlar: ID, trigger, oldingi va keyingi |
| [ANIMATION_CATALOG.md](ANIMATION_CATALOG.md) | animatsiya vaqtlari, resurs inventari |
| [CHARACTER_EMOTIONS.md](CHARACTER_EMOTIONS.md) | personaj holatlari va Panda topshirig'i |
| [LESSON_FORMATS_DESIGN.md](LESSON_FORMATS_DESIGN.md) | yangi dars formatlari: etalon o'lchovlari, rang xaritasi, holatlar, matn |
| [QUESTS_RESEARCH.md](QUESTS_RESEARCH.md) | Vazifalar bo'limi, oylik ball, do'st vazifasi, bog'lanishlar |
| [HSK_AI_GAP_ANALYSIS.md](HSK_AI_GAP_ANALYSIS.md) | Duolingo ↔ HSK AI jadvali |
| [IMPLEMENTATION_REQUIREMENTS.md](IMPLEMENTATION_REQUIREMENTS.md) | realizatsiya talablari |
| [VERIFICATION_LOG.md](VERIFICATION_LOG.md) | nima tekshirildi, nima tekshirilmadi |
| [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) | noma'lum narsalar |
| [WIDGET_ICON_NEW_FINDINGS.md](WIDGET_ICON_NEW_FINDINGS.md) | vidjet agenti uchun yangi topilmalar (ularning ishiga tegilmaydi) |
| [RESEARCH_LOG.md](RESEARCH_LOG.md) | xronologiya |
| `Screenshots/` | 141 ta Duolingo kadri (`K*`) va bizning joriy ekranlar (`hskai-e2e/`, 10 ta) |
| `Prototypes/` | **yangi ekranlar prototipi** (`lesson-formats.html`) va PNG kadrlar |
| `Videos/` | seriya ekrani animatsiyasi (o'lchov uchun) |
| `catalogs/` | CSV va JSON: 1 276 hodisa, 1 462 enum, 7 682 data-class, resurs inventari, o'lchovlar |
| `sql/` | ishlab chiqarish bazasidan jamlama o'qish so'rovlari |
| `tools/` | o'lchash va tahlil skriptlari (tadqiqot uchun, ilovaga tegishli emas) |
| `report.html` | qidiruv va filtrli rasmli hisobot (brauzerda lokal oching) |

**Dalil belgilari:** `[KOD]` kod, `[RES]` resurs, `[KUZ]` haqiqiy ilovada kuzatuv, `[VID]` vidjet agenti, `[EHT]` taxmin, `[SERVER?]` server ichida, `[EGASI]` egasi kuzatgan, `[PROTOTIP]` taklif.

## Nima GitHub'ga qo'yilmagan va nega

| Qo'yilmagan | Sabab |
|---|---|
| Dekompilyatsiya qilingan Duolingo kodi (80 877 fayl, 775 MB) va resurslar | uchinchi tomon kodi; hajmi katta. `[KOD]` ko'rsatkichlari sinf nomi va qiymat bilan beriladi |
| APK fayllari | uchinchi tomon; SHA-256 (pastda) bilan aniqlanadi |
| Xom logcat va uiautomator daraxtlari | qurilma identifikatorlari va ismlar. Kerakli satrlar `Evidence/excerpts/` da |
| Ba'zi kadrlar | 10 ta kadrda ism **xiralashtirilgan** (egasi va sherik ismi); liga ro'yxati kadri (`K50`) boshqa odamlar ismi uchun butunlay olib tashlangan |

**Qayta chiqarish (kerak bo'lsa, egasi):** Duolingo 6.109.5 (versionCode 2520) `base.apk`, SHA-256 `ec74bcd8ed7904126dda03c9e8760db5b74302401e169d090a97b8dfc810b08d`, imzo egasi `O=Duolingo` (sertifikat SHA-256 `1233ff6d…1731`). `jadx -d out base.apk`. `tools/build_catalogs.py` kataloglarni qayta quradi.

## Huquqiy va xavfsizlik eslatmasi

- Bu papkadagi Duolingo kadrlari, kod nomlari va resurs ro'yxatlari **uchinchi tomon tadqiqot materiali**. Repozitoriy yopiq (egasi, 2026-12-22) va shunday qolishi kerak.
- **Ilovaga, veb-sahifaga, do'konga yoki ijtimoiy tarmoqqa ko'chirilmaydi.** Duolingo rasmi, animatsiyasi, ovozi, matni va personaji HSK AI mahsulotiga kirmaydi.
- Mahsulotda: o'z Pandamiz, o'z ranglarimiz (`design-tokens.css`), o'z ovozlarimiz va matnlarimiz.
- Shaxsiy ma'lumot, token va kalit materialga kiritilmagan. Yangi material qo'shsangiz ham kiritmang.
- Tadqiqotning hech bir bandi ishlab chiqarishda tasdiqlangan deb yozilmagan: `VERIFICATION_LOG.md` va `OPEN_QUESTIONS.md` ni o'qing.
