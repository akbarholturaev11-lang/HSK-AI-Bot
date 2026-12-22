# Trigger va holatlar matritsasi

Ustunlar:

- **Trigger:** nima sodir bo'lganda.
- **Shart / cheklov.**
- **Natija:** ekran yoki holat.
- **Keyin:** qaysi ekran keladi.
- **Qaror:** K — klient, S — server.
- **Dalil.**

## Dars ichida

| Trigger | Shart / cheklov | Natija | Keyin | Qaror | Dalil |
|---|---|---|---|---|---|
| Darsni boshlash | Energiya to'liq emas; kunda birinchi marta (2-darsda chiqmadi) | Energiya taklifi varag'i | 1-karta | K + S (narx) | [KUZ] K05, K57 |
| Har bir yangi karta | — | Energiya −1 | — | K + S | [KUZ] |
| To'g'ri javob | — | `currentCombo` +1; chiziq rangi 3/4/5 chegarada; ovoz bosqichi oshadi | Javob paneli | K | [KOD], [KUZ] |
| Seriya ∈ {5, 10, 15, 20, 25} yoki uzun sessiyada har 5 | — | Kombo lahzasi: «N ПОДРЯД» yozuvi va/yoki `InLessonReward` | — | K (lahza), S (mukofot sozlamasi, ehtimollik) | [KOD], [KUZ] K10, K26 |
| Kombo lahzasi + mukofot sharti | `comboMoments`, `allowedNumberMistakes`, sessiya turi/uzunligi, `probabilityDistribution`; bir seriya uchun bir marta (`highestComboThatGrantedEnergy`) | «Браво! +3» energiya ekrani | Keyingi karta | S + K | [KOD], [KUZ] K26 |
| Seriya eng uzun seriyadan oshdi | — | `ComboRecord` dars o'rtasidagi xabar; `new_highest_combo_reached` | — | K | [KOD] |
| Noto'g'ri javob (tanlov) | Ba'zi turlarda | Variant o'chadi (`TRY_AGAIN`), karta davom etadi; xato yoziladi | Shu karta | K | [KUZ] K12b, K68 |
| Noto'g'ri javob | — | Seriya 0, chiziq yashil; karta xatolar ro'yxatiga tushadi | Javob paneli | K | [KUZ] K15 |
| Progress ≈50% | Ma'lum sessiyalar | Coach ekrani (energiyasiz) | Keyingi karta | K (+ S matn?) | [KUZ] K15 |
| Barcha kartalar tugadi va xato bor | — | «Давайте исправим ошибки» → xatolar qayta | Natija | K | [KUZ] K35 |
| Energiya = 0 | Dars o'rtasida | «Вы можете потерять прогресс» varag'i | Xarid / Super / do'st / yo'qotish | K + S | [KUZ] K72 |
| BACK yoki X | Dars o'rtasida | «Постойте… N минута» | Davom etish yoki chiqish | K | [KUZ] K58 |
| «Не могу слушать/говорить» | — | Shu darsda shu turlar o'chadi | Keyingi karta | K | [KUZ] K19, K32 |

## Dars yakuni

| Trigger | Shart | Natija | Keyin | Qaror | Dalil |
|---|---|---|---|---|---|
| Oxirgi karta | — | «Конец урока!» → SESSION_COMPLETE | Yakun navbati | K | [KUZ] |
| Yakun pipeline'i | Klient nomzodlari; server `mustShow` / `canWait` | Ekranlar ro'yxati | Birma-bir | **S** | [KUZ] logcat, [KOD] |
| Kunning birinchi darsi (seriya uzaytirildi) | `!hasStreakExtendedBeforeSession` | STREAK_EXTENDED | Navbatdagi | K + S | [KOD], [KUZ] K39 |
| Seriya 7 | `i == 7` yoki >7 va society hali ko'rilmagan | Society induction | — | K | [KOD] `streakSociety/a.java` |
| Seriya 30 / 100 / 365 | Society | XP boost / freeze / VIP mukofoti | — | K + S | [KOD] |
| Kunlik 3 vazifa bajarildi | — | DAILY_QUEST_COMPLETE va sandiqlar | Sandiq | S | [KUZ] K41 |
| Sandiq ochildi | — | Gem yoki **ertaga ochiladigan** XP boost | — | S | [KUZ] K43, K45 |
| Bo'lim tugadi | — | LEGENDARY_PROMO | Bosh sahifa | S | [KUZ] K46 |
| Seriyani tiklash ochiq | earnback | Har darsdan keyin progress; tugaganda `StreakEarnbackComplete` | — | S + K | [KOD] |
| Muzlatish ishlatilgan kun | — | `PostStreakFreezeNudge` (kalendar) | — | K + S | [KOD] |

## Seriya holatlari (kun bo'yicha)

```
EXTENDED(today) ─(kun tugadi, dars yo'q)─▶ AT_RISK(today)
AT_RISK ─(dars)─▶ EXTENDED
AT_RISK ─(kun tugadi, muzlatish bor)─▶ FROZEN(yesterday) ─(dars)─▶ EXTENDED (seriya davom etadi)
AT_RISK ─(kun tugadi, muzlatish yo'q)─▶ LOST ─▶ REPAIRABLE (earnback / repair oynasi: end+2 kun, keyin 3–5 kun)
REPAIRABLE ─(earnback N dars / repair)─▶ EXTENDED (tiklangan uzunlik)
REPAIRABLE ─(muddat tugadi)─▶ seriya 0 → 1 (yangi seriya)
```

Dalil: [KOD] `StreakExtendedRepairState`, `SessionEndStreakState`, `TimelineStreak`, `j7a0.b`; [VID §18–19].

## Eslatmalar

| Trigger | Natija | Dalil |
|---|---|---|
| Server push javobsiz qoldi | 1 soatdan keyin qayta yuboriladi (`ONE_HOUR`) | [KOD] `h1h.java` |
| Streak saver push 23:00 dan oldin keldi (tajriba) | 23:50 da lokal oxirgi saver (`LATE_STREAK_SAVER`) | [KOD] `lan.java` |
| Streak alarm vaqti | Seriya uzaytirilgan yoki yo'qolgan bo'lsa jiringlamaydi | [KOD] `StreakAlarmRingDecision` |
| Bildirishnoma ruxsati | 8 yoki 12 marta, bosqichli kutish bilan | [KOD] `NotificationOptInImpressionPolicy` |
