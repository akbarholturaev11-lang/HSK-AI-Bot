# Vidjet va ikonka bo'yicha yangi topilmalar (vidjet agenti uchun)

Bu fayl vidjet agentining hisobotini to'ldiradi: branch `codex/panda-widgets-icons-research-20261221`, `docs/smart-reminders/panda-widgets-icons/`. Hisobotning asl nusxasi vidjet agentining branchida. Bu yerda faqat **o'sha hisobotda uchramagan** faktlar bor. Har bir kalit so'z hisobotda `grep` bilan tekshirildi: 0 ta moslik.

**Shart:** ularning kodi va OpenSpec rejasi o'zgartirilmaydi.

| # | Topilma | Dalil | Vidjet ishiga ahamiyati |
|---|---|---|---|
| W1 | **Bir kunda ko'rinish takrorlanmaydi.** Holatda `assetsUsedToday` va `copiesUsedToday` saqlanadi: bugun qaysi rasm va matn ishlatilgani | [KOD] `MediumStreakWidgetState(asset, assetsUsedToday, copyData, copiesUsedToday, lastUpdateLocalDateTime, widgetInstallPromptTime, pastWeekIconTypes, streak, userId, layoutType)` | Kun davomida bir xil panda yoki matn qaytmaydi, tanlash "ishlatilmaganlar" ichidan bo'ladi |
| W2 | **Yoriq vidjet.** `CrackedWidgetState`: `SMALL`, `MEDIUM`, `LARGE` (kulrang, ko'k, pushti yoriq rasmlari) | [KOD] `feature/widget/CrackedWidgetState.java`; `MediumStreakWidgetUiState(…, crackedWidgetState)` | Seriya uzilgandan keyin "darz ketish" vizual bosqichlari (ehtimol, vaqt o'tgani sari kattalashadi) [EHT] |
| W3 | **Salbiy bosqich.** `NegativeStreakMilestoneState(unit, value)`, `NegativeMilestoneUnit` `DAYS(1)`, `WEEKS(7)` | [KOD] | Seriya yo'qolgandan beri o'tgan kun yoki haftani ko'rsatish («N kun o'tdi») [EHT] |
| W4 | **Vidjet orqali seriyani tiklash.** «Add Widget to Repair», `StreakRepairWidgetInstallDialogFragment`, `StreakRepairWidgetInstallUiState(isCloseButtonVisible, primaryButtonTextRes, previousStreakLength)`. Prefs: `STREAK_REPAIR_PROMO_SEEN_COUNT`, `STREAK_REPAIR_REWARD_CLAIMED` | [RES], [KOD] `streak/streakWidget/widgetPromo/` | Vidjetni o'rnatish evaziga seriya tiklanadi (o'rnatishga kuchli turtki) |
| W5 | **Vidjet uchun energiya.** «+8 energy every hour», `BoostedEnergyWidgetPromo`, `widget_energy_reward`, `BOOSTED_ENERGY_*` prefs | [RES], [KOD] | Vidjet o'rnatilgani uchun takroriy mukofot. HSK AI'da energiya yo'q: mos ekvivalent kerak bo'ladi |
| W6 | **Vidjet uchun XP Boost.** «You earned an XP Boost for installing the widget.» | [RES] `widget_reward_body_installed` | Bir martalik o'rnatish mukofoti |
| W7 | **Dars yakunidagi vidjet takliflari.** Session end ekranlari: `WidgetPromo`, `WidgetPromoStreakDay1To3` (seriyaning 1–3-kunlarida), `ResurrectedUserWidgetPromo`, `ReactivatedUserWidgetPromo`, `WidgetUnlockable`. CTA tajribalari `ReplaceD1To3WidgetContinueCtaCondition`, `ReplaceUnlockablesSeWidgetContinueCtaCondition` | [KOD] `sessionend/screen/*`, `feature/widget/*` | Taklif aynan seriyaning birinchi kunlarida va qaytgan o'quvchiga chiqadi |
| W8 | **Ochiladigan ko'rinish turlari.** `UnlockableWidgetType`: `MILESTONE("milestone")`, `SPECIAL_MOMENT("special_moment")`. `UnlockableWidgetAsset` ichida `YEAR_IN_REVIEW_2024`, `SUNRISE`, `SLEEPYTIME` va boshqalar | [KOD] | Biz qilgan "har kuni yangi panda ochish" bilan solishtirish uchun |
| W9 | **Yangilanish manbalari.** `WidgetUpdateOrigin`: `BOOSTED_ENERGY_REWARD`, `NOTIFICATION`, `REWARD_ROAD_DAY`, `SDUI`, `STARTUP_TASK`, `WIDGET_GIFT`, `WORKER_*` (boot, package replaced, periodic, timezone change, update requested) | [KOD] | Vidjet push kelganda ham yangilanadi (`NOTIFICATION`). Hisobotda 2 marta tilga olingan, ro'yxat to'liq emas |

## Integratsiya nuqtalari

Ikkala agent bitta foydalanuvchi holatini ishlatishi kerak:

1. **Muzlatilgan kun va tiklash oynasi.** Server snapshot'idagi `streak_freezes.days`, `streak_repair` va (bizning rejada) `streak_earnback` vidjet holatlari uchun ham manba bo'lsin (`FROZEN`, `REPAIRABLE`).
2. **Ertangi mukofot (dars yakunidagi sandiq).** Agar HSK AI'da paydo bo'lsa, vidjet uni ertalab eslatishi mumkin. Bu umumiy maydon bo'ladi.
3. **Dars yakunidagi vidjet taklifi.** Bizdagi bitta-moment qoidasi (ALR-15) bilan arbiter orqali ishlashi kerak. Vidjet agenti alohida ekran qo'shmasin.
4. **Kombo yoki xatosiz dars.** Duolingo buni vidjetga bog'lamagan (topilmadi). Bog'lash shart emas.

## Qo'shimcha topilmalar (2026-12-22, 2-qism): ikonka ↔ bizning hudud

Har biri vidjet agenti hisobotida `grep` bilan tekshirildi: 0 yoki 1 ta tilga olingan, mexanizmi yozilmagan.

| # | Topilma | Dalil | Bizning ish bilan bog'lanish |
|---|---|---|---|
| W10 | **Darsdan keyingi "bajarildi" ikonkasi muddat bilan.** `AppIconState.extendedAppIconExpiryInstant`, `extendedAppIconLastShownDate`. Tajriba `ExtendedAppIconCondition`: `CONTROL`, `ONE_HOUR`, `TWO_HOURS`. Ikonka dars tugagach 1–2 soat `EXTENDED` holatida turadi, keyin oddiyga qaytadi | [KOD] `AppIconState`, `defpackage/mge.java` | Dars yakuni (bizning arbiter) → ikonka va vidjet "bugun bajarildi" holatiga bir vaqtda o'tishi kerak |
| W11 | **Elita (Streak Society) ikonkasi.** `AppIconType.STREAK_SOCIETY` | [KOD] | Seriya zinasi va milestone (bizning Stage 5) → maxsus ikonka va vidjet ko'rinishi mukofoti |
| W12 | **Ikonka vazifasi (App Icon Quest).** «Продлите ударный режим, чтобы увидеть новый значок приложения!». `AppIconQuestState(questStartDate, shouldShowCompletionScreen)`. Kelish manbalari `AppIconQuestOrigin`: `APP_OPEN`, `REACTIVATED_BANNER`, `RESURRECTED_BANNER`, `SESSION_END`. Mukofot: `SEASONAL_APP_ICON_1…10` | [RES], [KOD] | **Vazifalar ↔ ikonka:** vazifa bajarilsa mavsumiy ikonka ochiladi; qaytgan o'quvchiga banner orqali taklif qilinadi |
| W13 | **Ikonka va vidjet juft mukofot.** «Вы также получаете эксклюзивный виджет в пару к значку приложения!»; `AppIconQuestRewardWidgetPromo`; `AppIconRetentionPlayCondition`: `CONTROL`, `NO_WIDGET_PROMO`, `WITH_WIDGET_PROMO` | [RES], [KOD] | Ikonka va vidjet **bitta mukofot to'plami** sifatida beriladi. Bizda vidjet ko'rinishi ochilganda mos ikonka ham ochilishi mumkin |
| W14 | **Nofaol o'quvchi ikonkalari.** `INACTIVE_DARK`, `SCREAM`, `BLACK_AND_WHITE`, `CHICKEN`, `BONE`, `BUFFERING`, `ROCK`, `BLOB_FISH`, `HORROR`, har birining ko'rsatilish soni hisoblanadi (`inactive*ShowCount`) | [KOD] `AppIconState` | Uzoq tanaffusda ikonka almashadi va takrorlanmaydi. Bizning comeback (Stage 6) va Smart long_break bilan bir holatdan o'qilishi kerak |
| W15 | **Rejali almashtirish.** `hasSetOnboardingAlarms`, `AppIconHelper$Origin`: `ALARM_MANAGER`, `WORKER`. `PRE_STREAK_SAVER_1…11` ikonkalari kun davomida rejalashtirilgan vaqtlarda | [KOD] | Kechki eslatma (Stage 7, D6) va ikonkaning "xavf" bosqichlari **bitta vaqt jadvalidan** chiqishi kerak |
| W16 | **Tiklash ikonkalari** `STREAK_REPAIR_1…3` va **muzlatish** `STREAK_FROZEN_1…6` | [KOD], [VID] qisman | Earnback (Stage 3) ochiq bo'lganda ikonka ham `STREAK_REPAIR` holatida bo'ladi: server maydoni `streak_earnback` |

**Xulosa (egasi so'roviga javob).** Duolingo'da vidjet va ikonka bitta foydalanuvchi holatidan ishlaydi va bir-birini mukofot sifatida to'ldiradi. Bizning ishlarimiz (dars yakuni, seriya zinasi, earnback, comeback, kechki eslatma, vazifalar) shu holatga quyidagi maydonlarni berishi kerak:

- `today_done` va uning muddati;
- `streak_milestone`;
- `streak_earnback` yoki `streak_repair`;
- `inactive_days`;
- `at_risk_stage`;
- `unlocked_rewards` (ikonka va vidjet jufti).

Ularni vidjet agenti o'qiydi.
