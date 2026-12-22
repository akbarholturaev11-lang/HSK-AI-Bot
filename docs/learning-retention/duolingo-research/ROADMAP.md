# Yo'l xaritasi: tartib, qarorlar va cheklovlar

> **2026-12-22 yangilanishi.** Bu rejaning bajarilishini egasi o'zi (mahalliy sessiyada) olib boradi. Bulutdagi agentga faqat **14-qadam, do'stlar** beriladi: branch `planning/course-friends-handoff-20261222`, papka `docs/learning-retention/course-friends/`. §3 (bulut cheklovlari) faqat shu agentga tegishli. Qolgan qadamlar va ularning qarorlari shu fayldagidek qoladi.


**Holat:** 2026-12-22. Egasi rejani aniqlashtirishni va bulutdagi agentga topshirishni so'radi. Bu fayl **uchta OpenSpec reja uchun yagona tartib va qarorlar manbai**. Alohida progress fayli yuritilmaydi: bajarilgan ishlar faqat har rejaning `tasks.md` da belgilanadi.

| Reja | Mazmuni | Ustuvorlik |
|---|---|---|
| [`course-engagement-mechanics`](../../../openspec/changes/course-engagement-mechanics/proposal.md) | dars ritmi, natija, earnback, ertangi mukofot, zina, qaytish, kechki eslatma (ALR-31–39) | P0–P2 |
| [`course-quests-hub`](../../../openspec/changes/course-quests-hub/proposal.md) | kunlik va oylik vazifalar, Vazifalar tabi, sherik va do'st vazifasi (ALR-43) | P1 |
| [`course-lesson-formats`](../../../openspec/changes/course-lesson-formats/proposal.md) | chizish, yig'ish, yozish, bo'g'in bloklari bilan tinglash (ALR-42) | P1 |

Kontekst: [ADAPTIVE_LEARNING_RETENTION_CONTEXT.md](../ADAPTIVE_LEARNING_RETENTION_CONTEXT.md) (ALR-31–43 qatorlari). Tadqiqot: [README.md](README.md).

## 1. Bajarish tartibi

Har qadam **alohida PR**, eng yangi `main` dan, qoralama (draft) holatida. Bog'liqlik bo'lsa pastda ko'rsatilgan.

| № | Qadam | Reja va bosqich | Bog'liq | Eslatma |
|---|---|---|---|---|
| 1 | Mashqlar bo'limlari ochilishini o'lchash | quests-hub Stage 1 | yo'q | Kichik; 14 kunlik o'lchov soatini shu boshlaydi. Birinchi qiling |
| 2 | Ko'rsatilmagan momentlar | engagement Stage 0 | yo'q | 1.1 va 1.5 ishlab chiqarish bazasini **o'qishni** talab qiladi (qarang §3) |
| 3 | Formatlar oldidan tekshiruvlar | lesson-formats Stage 0 | yo'q | 0.1, 0.2, 0.3 kodda bajariladi; 0.4 va 0.5 egasi |
| 4 | Dars ichidagi ritm | engagement Stage 1 | 2 dan keyin yaxshi | Javob paneli va progress chizig'iga tegadi; 6–9 dan oldin tugasin |
| 5 | Dars natijasi | engagement Stage 2 | 4 | |
| 6 | Chizish formatlari (F1, F2) | lesson-formats §1 | 3, 4 | Qurilmada egasi tekshiradi |
| 7 | Seriyani qaytarib olish | engagement Stage 3 | 4 | Server bayrog'i, default o'chiq |
| 8 | Ertangi mukofot | engagement Stage 4 | 7 | Server bayrog'i, default o'chiq |
| 9 | Kunlik vazifalar | quests-hub Stage 2 | 4, 8 | `max_run`, xatosiz dars va ertangi mukofot kerak |
| 10 | Oylik vazifa | quests-hub Stage 3 | 9 | |
| 11 | Vazifalar tabi va Amaliyot | quests-hub Stage 4 | 1 ning 14 kunlik natijasi, 9 | Server bayrog'i, default o'chiq |
| 12 | Yozish va tinglash formatlari (F4, F5), keyin F3 | lesson-formats §2–4 | 3 | |
| 13 | Panda bilan haftalik vazifa | quests-hub Stage 5a | 9 | |
| 14 | `course-friends` rejasi, keyin do'st vazifasi | quests-hub Stage 5b | 13 | Qaror qilingan: do'stlar qilinadi. **Bulutdagi agentga beriladi** (alohida branch, qarang yuqorida) |
| 15 | 50 kundan keyingi maqsadlar | engagement Stage 5 | 7 | |
| 16 | Qaytgan o'quvchi | engagement Stage 6 | 4 | |
| 17 | Bog'lanishlar (vidjet maydonlari, Smart qatori) | quests-hub Stage 6 | 9 | Vidjetni chizish vidjet agentida |
| 18 | Kechki eslatma | engagement Stage 7 | egasi 2026-12-28 | Qaror kelguncha hech narsa qilinmaydi |

## 2. Qarorlar

**Holat qoidasi.** Egasi 2026-12-22 da rejani aniqlashtirishni so'radi, lekin har bir qiymatni alohida tasdiqlamadi. Quyidagi qiymatlar **ish uchun qabul qilingan standart qiymatlar**. Agent ularga tayanib ishlaydi va **har bir PR tavsifida o'sha PR ishlatgan qarorni aniq yozadi**, egasi o'zgartira olsin. Faqat egasi aytgan narsalar "egasi" deb belgilangan.

### `course-engagement-mechanics`

| № | Qaror | Standart | Kim aytgan |
|---|---|---|---|
| D1 | Seriya qaytarib olish | seriya ≥3 kun, 3 dars, 3 kun ichida; qaytgan = eski + o'qilgan kunlar | taklif |
| D3 | 50 kundan keyingi maqsad XP'si | kuniga 7 XP | taklif |
| D4 | Qaytganlarga XP bonus | yo'q | taklif |
| D5 | Kunlik vazifalar | `course-quests-hub` da | egasi (2026-12-22) |
| D6 | Kechki eslatma varianti | 28-dekabrgacha hozirgi +3 soat saqlanadi | egasi: 28-dekabrda hal qiladi |
| D7 | Ertangi mukofot | ertangi kunning birinchi darsiga ×2 XP, kuniga bitta | taklif |
| D8 | Dars o'rtasidagi Panda | javob paneli ichida | taklif |

### `course-quests-hub`

| № | Qaror | Standart | Kim aytgan |
|---|---|---|---|
| D1 | Birinchi vazifa to'plami | 1 dars, 2 dars, 20 XP (ma'lumot: faol kunlarning 61% da 2+ dars) | taklif |
| D2 | Oylik chegara | 20 ball, kunlik vazifa 1 ball | taklif (kod: `DAILY_QUEST` = 1) |
| D3 | Haqiqiy do'st vazifasi | **ha, qilinadi** | **egasi (2026-12-22)** |
| D4 | Sandiq mukofoti | XP, muzlatish (zaxira to'lmaguncha), ertangi mukofot | taklif |
| D5 | Amaliyot sahifasi nomi | «Amaliyot» | taklif |

### `course-lesson-formats`

| Qaror | Standart | Kim aytgan |
|---|---|---|
| Yetishmayotgan chiziqlar: ko'rsatma va o'tkazish chegarasi | 3 xatodan keyin ko'rsatma, 6 dan keyin o'tkazish | taklif (etalonda noma'lum) |
| O'tkazilgan karta hisobda | xato hisoblanmaydi | taklif |
| Format tayyorlash | yangi dars formatlari Duolingo kadrlari kabi, faqat Panda va bizning ranglar | **egasi (2026-12-22)** |

Bundan tashqari **egasining qoidalari**, o'zgarmaydi:

- Mavjud Duolingo uslubidagi satrlar (momentlar) o'zgarmaydi.
- Matn qisqa (ALR-23), UZ/RU/TJ birga.
- Panda yagona personaj; xatoda yig'lamaydi.
- Tekshirilmagan narsa "tasdiqlangan" deb yozilmaydi.
- Android reliz va qurilma tekshiruvi egasida.

## 3. Bulutdagi agent uchun cheklovlar

Agentda **mahalliy kompyuter, emulyator, Penpot va ishlab chiqarish bazasi yo'q** deb faraz qilinadi.

| Cheklov | Nima qilinadi |
|---|---|
| Penpot yo'q | Dizayn manbai: `Prototypes/lesson-formats.html` (jonli Panda va bizning tokenlar). Yangi ekran uchun shu uslubdagi HTML prototipni PR'ga qo'shing; egasi tasdiqlaydi yoki Penpot'da qayta chizadi. **Bu "avval Penpot" qoidasidan vaqtinchalik chekinish**, egasi PR'da ko'radi |
| Emulyator va qurilma yo'q | Android o'zgarishlari JVM testlari, lint va CI bilan tekshiriladi. "Qurilmada tekshirildi" deb **yozilmaydi**; PR tavsifida "qurilma tekshiruvi egasida" deyiladi. Instrumentation testlari faqat `direct` flavourda (Play'da yiqiladi) |
| Ishlab chiqarish bazasi yo'q | Faqat o'qish SQL'lari `sql/` da. Ularni egasi yoki Railway'ga kira oladigan agent bajaradi. Yangi so'rov yozsangiz, `BEGIN READ ONLY … ROLLBACK`, faqat jamlama |
| Duolingo APK yo'q | Qayta tadqiq qilinmaydi. Hamma kerakli fakt shu papkada. Yangi savol tug'ilsa, `OPEN_QUESTIONS.md` ga yozing va egasidan so'rang |
| Push | Faqat o'z branchingizga aniq refspec bilan. `main` ga hech qachon. Merge qilmang: har bir merge ishlab chiqarishga chiqish va egasi tasdig'ini talab qiladi |

## 4. Majburiy qoidalar (loyiha qoidalarining qisqasi)

Manba: `AGENTS.md`, `AI_RULES.md`, `PROJECT_MEMORY.md`. Ularni **o'zingiz o'qing**: bu qisqa ro'yxat ularni almashtirmaydi.

- Kod o'zgartirishdan oldin yo'riqnoma fayllari va tegishli mavjud kod o'qiladi; mavjud mexanizmni qayta ishlating, parallel tizim yaratmang.
- Migratsiya xavfsiz: skratch PostgreSQL'da yuqoriga va pastga, `DATABASE_URL` ni tekshirib. Foydalanuvchi ma'lumoti yo'qolmasin.
- Katta o'zgarishlar server bayrog'i orqali, orqaga qaytarish bilan.
- Har bir PR: Telegram Mini App, iPhone PWA va Android (Direct va Play) birga; UZ/RU/TJ matn birga.
- `course-v3.html`, `course-moments.js` o'zgarsa, sahifa tokeni va 4 ta guard (aktiv test, i18n bazaviy chizig'i, monitoring va analytics istisnosi).
- Majburiy CI o'tmaguncha "tayyor" deb yozilmaydi; "CI yashil" to'liq testlar o'tganini bildirmaydi.
- `graphify-out/` ni commit qilmang.
- Async testlar `unittest.IsolatedAsyncioTestCase` bilan.
- Boshqa agentlarning hududiga tegmang: vidjet va ikonkalar `codex/panda-widgets-icons-research-20261221` branchida.
