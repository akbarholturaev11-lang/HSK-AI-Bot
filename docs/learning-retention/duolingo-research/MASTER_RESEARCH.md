# Duolingo 6.109.5 → HSK AI: dars, qaytish va motivatsiya mexanizmlari tadqiqoti

**Holat:** 2026-12-22 holatiga topshirish uchun yakunlandi (bulutdagi agent shu papkadan davom etadi). Kirish nuqtasi: [README.md](README.md). Oxirgi o'zgarishlar [RESEARCH_LOG.md](RESEARCH_LOG.md) faylida.

## Maqsad

Biz HSK AI'da quyidagilarga erishmoqchimiz:

- o'quvchi darsdan zavqlansin va zerikmasin;
- o'z rivojlanishini his qilsin;
- ertasi kuni o'z xohishi bilan qaytsin.

Buning uchun Duolingo'ning dars ichidagi, darsdan keyingi va o'quvchini qaytaradigan mexanizmlarini dalil bilan o'rganamiz. Keyin HSK AI'dagi mavjud mexanizmlar bilan solishtirib, realizatsiyaga tayyor reja beramiz.

## Manba

**Duolingo APK.**

- Duolingo Android 6.109.5 (versionCode 2520), `com.duolingo`.
- Imzo: `O=Duolingo`, SHA-256 `1233ff6d…1731`. U `apksigner` bilan 2026-12-22 da tekshirildi.
- Fayl: `~/Documents/Skydive/Duolingo-APK-after-login/base.apk`.

**Dekompilyatsiya.**

- jadx 1.5.7 bilan dekompilyatsiya qilingan (80 877 Java fayl, 775 MB). **GitHub'da yo'q** (uchinchi tomon kodi va hajmi); hujjatlardagi `[KOD]` ko'rsatkichlari sinf nomlari va qiymatlari bilan beriladi. Kerak bo'lsa APK'dan qayta chiqariladi, qarang README.
- Kod obfuskatsiya qilingan: biznes-mantiq `defpackage/*` da, qisqa nomlar bilan.
- Ochiq qolgan nomlar:
  - `com.duolingo.feature.*`, `com.duolingo.data.*`, `com.duolingo.core.*` dagi Kotlin modellar va enumlar;
  - data-class `toString` satrlari, ya'ni maydon nomlari;
  - analitika hodisalari nomlari.

**Haqiqiy ilova.** Pixel 8 emulyatori, API 36, test profili. Kuzatuvlar `Screenshots/` va `Videos/` da. Xom logcat va UI daraxti qurilma identifikatorlarini o'z ichiga olgani uchun GitHub'ga **qo'yilmagan**; kerakli satrlar `Evidence/excerpts/` da.

**Vidjet agenti.** Vidjet va ilova ikonkasi bo'yicha alohida tadqiqot bor: branch `codex/panda-widgets-icons-research-20261221`, papka `docs/smart-reminders/panda-widgets-icons/`. Uning asl hisoboti shu branchda emas, vidjet agentining branchida. Bu yerda u takrorlanmaydi. Yangi vidjet topilmalari [WIDGET_ICON_NEW_FINDINGS.md](WIDGET_ICON_NEW_FINDINGS.md) faylida.

## Dalil belgilari

Har bir xulosa yonida belgi va manba bor.

| Belgi | Ma'nosi |
|---|---|
| **[KOD]** | Dekompilyatsiya qilingan koddan tasdiqlangan fakt. Fayl yo'li ko'rsatiladi. |
| **[RES]** | APK resursidan (string, plural, drawable, raw, assets) topilgan. |
| **[KUZ]** | Haqiqiy ilovada kuzatilgan (skrinshot, video, logcat, UI dump). |
| **[VID]** | Vidjet agentining hisobotidan olingan. Bo'lim raqami ko'rsatiladi. |
| **[EHT]** | Bir nechta dalildan chiqqan ehtimoliy xulosa. |
| **[SERVER?]** | Qaror serverda qabul qilinadi. Algoritmi APK'dan ko'rinmaydi. |
| **[EGASI]** | Egasi emulyatorda o'zi kuzatgan (2026-12-22). |

## Chegaralar

**Mualliflik huquqi.**

- Duolingo kodi, rasmlari, animatsiyalari, ovozlari va matnlari Duolingo'ning mulki. Ular faqat tadqiqot uchun lokal saqlanadi.
- **Repozitoriy yopiq (PRIVATE)** (egasi, 2026-12-22). Shu sababli material shu papkada. Baribir: bu uchinchi tomon materiali, repozitoriyni ochiq qilmang, ilova paketiga qo'shmang.
- HSK AI uchun hamma narsa yangidan chiziladi va yoziladi: Panda, HSK AI ranglari, UZ/RU/TJ matnlar.

**Hisob.**

- To'lov, obuna, sinov (Trial), gem sarfi va muzlatish sotib olish qilinmaydi.
- Darslar faqat kuzatish uchun o'tiladi.

**Shaxsiy ma'lumot.**

- Profil ismi, e-mail, token va identifikatorlar hujjatlarga yozilmaydi.
- Skrinshotlarda ism ko'rinsa, bu `Screenshots/README.md` da qayd etiladi.

## Hujjatlar xaritasi

| Fayl | Mazmuni | Holat |
|---|---|---|
| [DUOLINGO_MECHANISMS.md](DUOLINGO_MECHANISMS.md) | Har bir mexanizm: qachon, nima uchun, shartlar, hisob, limitlar, ketma-ketlik, klient yoki server | yozilmoqda |
| [LEARNING_ALGORITHMS.md](LEARNING_ALGORITHMS.md) | Dars tuzilishi, mashq turlari, xatolarni qayta ishlash, takrorlash, moslashuv | yozilmoqda |
| [TRIGGER_AND_STATE_MATRIX.md](TRIGGER_AND_STATE_MATRIX.md) | Triggerlar, holatlar va o'tishlar | yozilmoqda |
| [SCREEN_CATALOG.md](SCREEN_CATALOG.md) | Ekranlar: ID, trigger, oldingi va keyingi ekran, skrinshot, kod manbasi | yozilmoqda |
| [ANIMATION_CATALOG.md](ANIMATION_CATALOG.md) | Lottie, Rive, ovoz, haptik, davomiylik | yozilmoqda |
| [CHARACTER_EMOTIONS.md](CHARACTER_EMOTIONS.md) | Personaj holatlari va Panda uchun vizual topshiriq | yozilmoqda |
| [HSK_AI_GAP_ANALYSIS.md](HSK_AI_GAP_ANALYSIS.md) | Duolingo, hozirgi HSK AI va maqsadli HSK AI taqqoslanishi | rejalashtirilgan |
| [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) | Aniqlanmagan, serverga bog'liq yoki tekshirilmagan narsalar | yozilmoqda |
| [IMPLEMENTATION_REQUIREMENTS.md](IMPLEMENTATION_REQUIREMENTS.md) | Keyingi agent uchun realizatsiya talablari | rejalashtirilgan |
| [WIDGET_ICON_NEW_FINDINGS.md](WIDGET_ICON_NEW_FINDINGS.md) | Vidjet agenti uchun yangi topilmalar | yozilmoqda |
| `catalogs/` | JSON va CSV kataloglar | yozilmoqda |
| `report.html` | Qidiruv va filtrli rasmli hisobot | rejalashtirilgan |
