# Ochiq savollar va tekshirilmagan narsalar

Bular "noma'lum" deb belgilangan. Ularni to'qib bo'lmaydi.

| # | Savol | Nega ochiq | Qanday yopiladi |
|---|---|---|---|
| Q1 | ✅ **Yopildi (2026-12-22):** joriy `main` web ekranlari e2e testlar orqali `Screenshots/hskai-e2e/` da. Android 1.7.22 emulyatorda eski versiya (egasi tasdiqladi). | HSK AI'ning hozirgi ekranlari | Emulyatordagi HSK AI 1.7.22 tizimdan chiqqan; faqat Telegram/Google kirish, parol kiritilmaydi | Egasi emulyatorda test hisobga kiradi, yoki PWA demo rejimida lokal server bilan olinadi |
| Q2 | Kombo mukofotining aniq ehtimolligi va sharti | `InLessonReward` sozlamasi APK'da yo'q, serverdan keladi | Bir necha darsda kuzatish (statistika), logcat |
| Q3 | Dars o'rtasidagi coach matni va paydo bo'lish qoidasi | Bitta kuzatuv (≈50%, takrorlash darsi) | Turli darslarda yana 3–5 kuzatuv |
| Q4 | «Bugun N yangi so'z» tabrigining qoidasi | Vidjet agenti ko'rgan, men ko'rmadim | Yangi so'zli dars o'tib kuzatish |
| Q5 | Yakun navbatini server qanday tartiblaydi (`backend_arrange`) | [SERVER?] | Tartib bir nechta sessiyada solishtiriladi; formula baribir yopiq qoladi |
| Q6 | ✅ Yopildi: ≈1 birlik/soat va har soatda bepul +5 (K76–K77). Energiya tiklanish tezligi | «23 ч 59 мин» faqat bitta o'qish | Vaqt o'tgach qayta o'qish (soat surilmaydi) |
| Q7 | Earnback'ning haqiqiy `numTotalSessions` qiymati | Server beradi; seriya hali uzilmagan | Tabiiy uzilishda kuzatish (soat surilmaydi, qarang Q10) |
| Q8 | Qaytgan o'quvchi oqimi (login sovg'alari, comeback boost, takror tuguni) | Hisob qaytgan holatda emas | Kod bo'yicha hujjatlangan; jonli kuzatish faqat haqiqiy tanaffusdan keyin |
| Q9 | ✅ Yopildi: STREAK_NUDGE va DAILY_LEARNING_SUMMARY (K101–K106). Kunning ikkinchi darsidan keyingi yakun | Ikkinchi dars energiya tugagani uchun yakunlanmadi | Energiya tiklangach yana bitta dars |
| Q10 | Soatni surish | Vidjet agentida ANR va beqarorlik bergan; server kunini aldamaydi | Faqat tabiiy kunlarda kuzatish |
| Q11 | Dars ichidagi haptik naqshlarning aniq davomiyligi | `.hla` formati o'qilmadi | `.hla` faylni tahlil qilish (ichki format) |
| Q12 | Liga tugashi, ko'tarilish va tushish ekranlari | Hafta oxiri kerak | 5 kundan keyin |
| Q13 | ✅ Yopildi: chiqilsa dars boshidan boshlanadi (K81). Darsni yarim qoldirib qaytish | Chiqib qayta kirish sinalmadi (energiya 0) | Energiya tiklangach sinash |
| Q14 | Do'stlar seriyasi va vazifalari | Biz uchun ustuvor emas (Learning Loop) | — |
| Q15 | ✅ Yopildi: K109–K111 va egasining kuzatuvlari. Audio va nutq mashqlari sinalmagan. Practice hub ekranlari | Vaqt yetmadi | Keyingi kuzatuv |

## Keyingi kuzatuv rejasi (agar davom ettirilsa)

1. Energiya tiklangach:
   - kunning 2-darsi va uning yakuni (Q9);
   - chiqib qayta kirish (Q13).
2. Practice hub, xatolar mashqi va so'zlar ro'yxati (Q15).
3. Tabiiy ravishda keyingi kunlarda:
   - 3- va 7-kunlar (society induction);
   - 7 kunlik maqsadga yetish;
   - agar uzilsa, earnback.
4. HSK AI ekranlari (Q1).
