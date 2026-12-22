# Duolingo 6.109.5 mexanizmlari

Har bir mexanizm bir xil tartibda yozilgan:

- Qachon ishlaydi, shartlar, qachon ishlamaydi.
- Qanday ma'lumot ishlatadi, qanday hisoblaydi.
- Takror va cheklov, oldin va keyin chiqadigan ekranlar.
- O'quvchi rad etsa yoki ilovadan chiqib qaytsa nima bo'ladi.
- Qaror klientdami yoki serverdami.
- Psixologik maqsad va o'lchov.

Dalil belgilari [MASTER_RESEARCH.md](MASTER_RESEARCH.md) da. Rasmlar [SCREEN_CATALOG.md](SCREEN_CATALOG.md) dagi ID'lar bilan. Kod yo'llari `Evidence/jadx/src/sources/` ga nisbatan.

---

## A. Dars ichida

### A1. To'g'ri javoblar seriyasi (kombo)

| Savol | Javob | Dalil |
|---|---|---|
| Qachon | Har bir to'g'ri javob `currentCombo` ni 1 ga oshiradi, xato uni 0 ga tushiradi | [KUZ] K10, K15; [KOD] `ComboRunSessionState(currentCombo, startingCombo, …)` |
| Darslararo | **Seriya keyingi darsga o'tadi.** `startingCombo` darsdan darsga uzatiladi: K10 da «50 ПОДРЯД»; vidjet agenti «16 → 17 подряд» ni ko'rgan | [KUZ] K10; [VID §14]; [KOD] `ComboRunState(startingCombo, highestComboThatGrantedEnergy, longestCombo, longestComboDate)` |
| Belgili lahzalar | 5, 10, 15, 20, 25, keyin uzun sessiyada har 5 ta; xatosiz dars uchun `PERFECT` | [KOD] `ComboMoment` (`IN_A_ROW_5…25`, `IN_A_ROW_LONG_SESSION`, `PERFECT`), `defpackage/lu8.java` `C()` |
| Ko'rinish 1 | Javobdan keyin javob maydoni ustida katta ko'k «N ПОДРЯД» yozuvi. Butun ekranni yopmaydi va kiritishni to'xtatmaydi | [KUZ] K10 |
| Ko'rinish 2 | Ba'zi lahzalarda alohida ekran: «Браво!» va energiya mukofoti (A3) | [KUZ] K26 |
| Ovoz | To'g'ri javob ovozi 15 bosqichda ko'tariladi (`CORRECT_SCALING_0_0 … 4_6`). 5 va 10 ta seriya hamda xatosiz dars uchun alohida «chaqmoq» ovozlari | [KOD] `core/audio/SoundEffects$AscendingCorrectSFX.java`; [RES] `correct_answer_5_in_a_row_lightning*.mp3`, `…10_in_a_row…`, `…perfect_lesson…` |
| Uzilish | `ComboLost(numComboLost)` holati bor, «COMBO LOST» satri mavjud. Bu dars kursida alohida «yo'qotildi» yozuvi ko'rinmadi, faqat chiziq rangi yashilga qaytdi | [KOD] `InLessonStreakState.ComboLost`; [RES] `combo_lost`; [KUZ] K15 |
| Rekord | `new_highest_combo_reached` hodisasi. `MidLessonMessage.ComboRecord(newBestCombo)` darsning o'rtasida chiqadi | [KOD] hodisa katalogi, `MidLessonMessage` |
| Klient yoki server | Hisob klientda; eng uzun seriya va sanasi saqlanadi (sinxronlash [SERVER?]) | [KOD] |
| Psixologiya | Kichik, tez-tez keladigan yutuq; ovoz va rang bilan "oqim" holati; yo'qotishdan qochish (seriyani buzmaslik) | [EHT] |
| O'lchov | `new_highest_combo_reached`; dars tugatish; o'rtacha seriya | [KOD] |

### A2. Progress chizig'ining "issiqligi"

**Holatlar** ([KOD] `data/session/progressbar/model/ProgressBarStreakColorState.java`):

| Holat | Seriya chegarasi | Rang |
|---|---|---|
| `ROOM_TEMPERATURE` | 0 | yashil `juicyOwl` |
| `WARM` | 3 | sariq `juicyBee` |
| `HOT` | 4 | sariq |
| `BURNING` | 5 | to'q sariq `juicyFox` |
| `BLUE_GRADIENT` | — | ko'k `juicyMacaw` |

**Kuzatuvlar** ([KUZ]):

- K10: uzun seriyada chiziq ko'k-zangori gradientda.
- K15: xatodan keyin yashil.
- K26: 5 ta seriyada oltin rang.

**Qo'shimcha.** `perfect_session_progress_bar_sparkles.json` xatosiz sessiyada chiziq ustida uchqunlar chiqaradi [RES].

**Psixologiya.** O'quvchi qayerga qarasa, o'sha joyda "olov kuchaymoqda" hissi paydo bo'ladi; matn kerak emas [EHT].

### A3. Dars ichidagi energiya mukofoti

| Savol | Javob | Dalil |
|---|---|---|
| Qachon | Kombo lahzasida (K26 da xatodan keyin 5 ta to'g'ri javob) | [KUZ] K26 |
| Shartlar | `InLessonReward(rewardId, comboMoments, acceptedSessionLengths, acceptedSessionTypes, acceptedSubjects, requiresLegendary, allowedNumberMistakes, checkComboRun, clientOverrides, experimentRequirements, probabilityDistribution)`. Qaysi kombo lahzasi, sessiya turi va uzunligi, nechta xatoga ruxsat va **ehtimollik taqsimoti** belgilangan | [KOD] `InLessonReward` |
| Konfiguratsiya | APK ichida yo'q. Serverdan yoki remote config'dan keladi | [KOD] qidiruv natijasi; [SERVER?] |
| Miqdor | +3 (K26). Bir sessiyada bir necha bor mumkin; `highestComboThatGrantedEnergy` bir xil seriya uchun takror berilmasligini ta'minlaydi | [KUZ]; [KOD] |
| Ko'rinish | Butun ekran: tepada sariq «Браво!», markazda Duo chaqmoq bilan batareyani to'ldiradi, «ПРОДОЛЖИТЬ». Rive `energy_battery_reward_004.riv`, ovoz `energy_battery_reward_v8.mp3` | [KUZ] K26; [RES] |
| Psixologiya | **O'zgaruvchan mukofot** (ehtimollik bilan) + resurs qaytishi: yaxshi o'qisang, ko'proq o'qiysan | [EHT] |

### A4. Dars o'rtasidagi Duo (Lesson coach)

- **Qachon.** Progress taxminan 50% bo'lganda chiqdi. Matn: takrorlash darsi uchun «Вы освежаете…» [KUZ] K15.
- **Tuzilishi.** `LessonCoachMidLessonUi(animation, message, dialogueText, …, isCoachFlipped, midLessonHapticsEligible)` va `LessonCoachHorizontalDockPoint (LEFT, CENTER, RIGHT)` [KOD]. Duo chap, markaz yoki o'ng chetdan chiqadi.
- **Narxi.** Energiya sarflanmaydi. Butun ekran va bitta tugma [KUZ].
- **Hodisa.** `lesson_coach_shown` [KOD].
- **Ochiq savol.** Matn tanlash qoidasi (dars turi, natija) aniqlanmadi, qarang [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).

### A5. Xatolar bilan ishlash

**Tanlov mashqlarida yumshoq xato.** Noto'g'ri variant xiralashib o'chadi, karta yiqilmaydi. O'quvchi to'g'risini o'zi topadi. Bu hisobda xato bo'lib qoladi [KUZ] K12b, K68.

**Dars oxirida qayta ishlash.**

- Oldin «Давайте исправим ошибки. Для этого не нужна энергия!» ekrani chiqadi.
- Keyin «ИСПРАВЛЯЕМ ОШИБКИ» yorlig'i bilan aynan o'sha karta qayta beriladi.
- Bu energiya sarflamaydi [KUZ] K35–K36.

**Birinchi xato.** `first_mistake_drawer_shown` hodisasi bor. Qaytgan o'quvchi uchun `ResurrectedOnboardingState.seeFirstMistakeCallout` mavjud [KOD].

**Qiynalishni aniqlash.**

- Hodisalar: `frustration_lesson_start`, `frustration_session_end_grade`, `easier_lesson_nudge_drawer_tap` [KOD].
- `EasierLessonNudgeTrackingData` ichida to'g'ri, noto'g'ri va o'tkazilgan kartalar soni bor.
- Osonroq darsga o'tish taklif qilinadi. Chegara [SERVER?].

**Global xatolar to'plami.** `mistakes_collection_shown` va `mistakes_global_practice_*`: Practice hub'dagi xatolar mashqi [KOD].

### A6. «Не могу слушать / говорить»

- Shu darsda tinglash yoki talaffuz mashqlarini o'chiradi va buni bir satrda tushuntiradi [KUZ] K19, K32.
- O'tkazilgan karta energiya sarflamaydi [KUZ].

### A7. Darsdan chiqish oynasi

- **Ko'rinish.** Pastki varaq. Ko'zida yosh bilan Duo va «Постойте, до конца урока всего **1 минута**!». Ko'k «УЧИТЬСЯ ДАЛЬШЕ», qizil «ВЫЙТИ» [KUZ] K58.
- **Qayta chiqishi.** Energiya tugab «Потерять прогресс» bosilganda ham yana chiqadi: ikkinchi imkoniyat [KUZ] K73.
- **Psixologiya.** Qolgan vaqtni aniq aytish va yo'qotishni oldindan ko'rsatish [EHT].

### A8. Energiya (yurak o'rniga)

| Savol | Javob | Dalil |
|---|---|---|
| Sarf | Har bir yangi karta 1 energiya. O'tkazilgan karta, coach ekrani va xatoni qayta ishlash sarflamaydi | [KUZ] K05–K36 |
| Maksimum | 25 | [KUZ] K05, K75 |
| Tiklanish | «ЗАРЯЖАЕТСЯ 23 Ч. 59 МИН.»: 1/25 dan to'liq bo'lguncha | [KUZ] K75 |
| Darsdan oldin taklif | Energiya to'liq bo'lmasa, birinchi darsdan oldin varaq chiqadi: Super / 154 gem / reklama +5. Ikkinchi darsda chiqmadi, ya'ni chastota cheklangan | [KUZ] K05, K57 |
| 0 bo'lganda | Dars o'rtasida varaq: «Вы можете потерять прогресс…», Super / 450 gem / do'st qo'shish +15; ikkinchi tugma «ПОТЕРЯТЬ ПРОГРЕСС» | [KUZ] K72 |
| Boshqa manbalar | Kombo mukofoti (A3); reklama +5; bepul +5; do'st +15; vidjet (`widget_energy_reward`) | [KUZ] K75; [KOD] |
| Hodisalar | `energy_change`, `energy_low`, `energy_empty`, `energy_refill_*`, `no_energy_slide_up_show` | [KOD] |
| Psixologiya | Bepul foydalanuvchi uchun kunlik chegara va monetizatsiya. Kombo energiyani qaytargani uchun **sifatli o'qish rag'batlanadi** | [EHT] |

> HSK AI uchun eslatma: biz energiyani rad etganmiz (ALR-10). Bu yerdan faqat "yaxshi natija resurs beradi" g'oyasi va ekranlar ritmi olinadi, qarang [HSK_AI_GAP_ANALYSIS.md](HSK_AI_GAP_ANALYSIS.md).

---

## B. Dars yakuni

### B1. Yakun ekranlari navbati

**Bosqichlar** ([KUZ] logcat):

1. `session_end_generate_screens`: klient nomzodlarni yig'adi.
2. `session_end_backend_arrange`: server tartiblaydi, ≈3,7 soniya.
3. `session_end_finalize`.

**Javob tuzilishi.** `SessionEndMessagesResponse(messages, canWaitDecisionId, mustShowDecisionId)` [KOD]. Server qaysi ekran majburiy (`mustShow`) va qaysi biri kutishi mumkinligini (`canWait`) aytadi.

**Kuzatilgan navbatlar:**

- Bu sessiya (kunning birinchi darsi, 2-kun): `SESSION_COMPLETE, STREAK_EXTENDED, PLUS_PROMO_INTERSTITIAL, PLUS_PROMO_CAROUSEL, DAILY_QUEST_COMPLETE, LEGENDARY_PROMO`.
- Vidjet agenti: `SESSION_COMPLETE → SCORE_PROGRESS_TOUCH_POINT → STREAK_EXTENDED → PLUS_PROMO_INTERSTITIAL → PLUS_PROMO_CAROUSEL → POKEMON_PROGRESS → PROGRESS_MILESTONE_CALLOUT → CALENDAR_EVENT_PROMOTION → LEADERBOARD_PROMOTED_LAST_CONTEST` [VID §17].

**Klient tomonidagi asosiy tartib** ([KOD] `defpackage/a950.java` ≈3030–3330):

1. Dars natijasi.
2. Kunlik vazifalar progressi.
3. Oylik vazifa mukofoti.
4. Muzlatish sovg'asi taklifi.
5. Bildirishnomaga ruxsat so'rovlari.
6. Seriya ekranlari (society, earnback va boshqalar).
7. Taklif.
8. Maqsad tanlash (`StreakGoalPicker`).
9. O'rganilganlar xulosasi (`LearningSummary`).
10. Do'stlar, oylik vazifa, yutuqlar.

**Har bir ekranning taymerlari.** `session_end_screen_inactivity_timeout` va `…increment_timeout` [KOD].

**CTA kechikishi.** `DelaySessionEndCtaConfig(shouldShowCtaAnimation, …, delayLength, duration)`. Tugma animatsiyadan keyin paydo bo'ladi [KOD]. Kuzatuvda ham CTA darhol bosilmadi [KUZ] K40.

**Psixologiya.** Bir nechta qisqa ekran va har birida bitta his. Tartibni server boshqaradi, ya'ni har bir ekran A/B qilinadi [EHT].

### B2. Dars natijasi (SESSION_COMPLETE)

**Ketma-ketlik.** Avval «Конец урока!»: katta Duo, diagonal lenta, konfetti. Keyin natija: Duo, sarlavha, izoh va 3 karta [KUZ] K37–K38.

**Kartalar.** Har bir kartaning sarlavhasi qiymatga qarab o'zgaradi:

- XP;
- aniqlik, masalan «ЗДОРОВО»;
- vaqt, masalan «ПРИЛЕЖНО».

**Personaj animatsiyalari** ([KOD] `SessionCompleteCharacterAnimation`). 40+ variant, masalan `BUFF_DUO`, `EPIC_DUO`, `CHEFS_KISS_DUO`, `RECORD_LIGHTNING_DUO`, `NEW_WORD_DUO`, `FIREBALL_DUO`, `ZEN_DUO`, `DIZZY_DUO`. Boshqa personajlar uchun ham variantlar bor (Oscar va boshqalar). Tasodifiy yoki natijaga bog'liq tanlanadi: `SessionCompleteAnimation.Lottie/Rive` ro'yxatidan `y1(collection, random)` [KOD] `a950.java:1553–1557`.

**Fon.** Kombo seriyasida natija foni va matn rangi boshqacha: `BgColorRiveInput.COMBO_RUN`, `TextColorRiveInput.COMBO_RUN` [KOD].

**XP.**

- Yo'l tugmasidagi ochko: birinchi marta +30, takrorlashda +5, Legend +40 [KUZ] K04, K51.
- Natija: 37 XP. Vidjet agenti 25 + 7 bonus (`bonusXP=7`) ni ko'rgan [VID §14].

**Xatosiz dars.**

- Ovoz `lessoncomplete_perfectlesson_finalaudio.mp3`.
- Rive `duo_perfect_*` (8 ta poza).
- `LessonAccoladeType` (birinchi va uchinchi shaxs matnlari).
- Satrlar: `lesson_accolade_perfect_lesson*`, `no_mistakes_*` [RES], [KOD].

### B3. Seriya uzaytirildi (STREAK_EXTENDED)

**Ko'rinish.** Gap pufagi (bitta satr), olov va Duo, katta son, «дня в ударе», hafta qatori (✓), «ДО ЗАВТРА» va ulashish [KUZ] K39, video V01.

**Matnlar.** `session_end_streak_body_N` satrlari kunga qarab. 2-kun matni «вернётесь» ga urg'u beradi [RES], [KUZ].

**Holat** ([KOD] `SessionEndStreakState`):

- `userGotStreak`, `isStreakEarnbackComplete`, `isEligibleForStreakRepair`;
- `streakAfterSession`, `hasStreakExtendedBeforeSession`;
- `perfectStreakUiState`, `streakToEarnBack`.

**Tugmalar.** `StreakExtendedButtonAction (CONTINUE, SHARE, REPAIR_STREAK, NONE)` [KOD].

**Kalendar.** `SessionEndStreakCalendarUiState(columns, isMilestone, perfectStreakUiState, perfectWeekChallengeState, streakLength, tieredTheme, perfectWeekChest)` [KOD]. Hafta qatoridagi «Вс» dagi ko'zoynak belgisi, ehtimol, haftalik maqsad yoki perfect-week belgisi [EHT].

**Kunning keyingi darslari.** Bu ekran chiqmaydi, chunki `hasStreakExtendedBeforeSession` [KOD].

### B4. Kunlik vazifalar va sandiqlar

**Kunlik vazifalar.** Har kuni 3 ta, 23 soatlik taymer bilan. Kuzatilgan to'plam [KUZ] K41, K48:

- 10 XP;
- 3 daqiqa o'qish;
- 90% dan yuqori natijali 2 ta dars.

**Sxema** ([KOD]):

- `GoalsGoalSchema(threshold, period, metric, category, tiers, difficultyTiers, numTargetSessions)` server tomonidan beriladi.
- Kunlik vazifa metrikalari `DailyQuestSessionEndData` da: tinglash va gapirish soni, `numCorrectInARowMax`, sessiya davomiyligi.

**Sandiqlar.**

- Har bir vazifa sandiq beradi: «+4 алмаза» va reklama orqali «ещё 25» [KUZ] K43.
- Ikkinchi sandiq **ertaga ochiladigan** uch baravar XP (23 soat) [KUZ] K45.
- Kod: `ComebackTomorrowSubtitle`, `TieredChestRewardConfig`, `ComebackXpBoost(…)` [KOD].

**Oylik vazifa.** 20 ball, nishon [KUZ] K49.

**Do'st bilan vazifa.** Bir hafta, 1550 XP, eslatma va sovg'a [KUZ] K49.

**Psixologiya.**

- Kichik va aniq kunlik maqsadlar.
- Sandiq — o'zgaruvchan mukofot.
- **Ertangi mukofot** keyingi kun qaytishiga sabab bo'ladi [EHT].

### B5. Legendary va takrorlash

- Tugallangan tugunda «Повторить +5» yoki «Легенда +40» [KUZ] K51.
- Yakunda `LEGENDARY_PROMO` va «Напомнить позже» [KUZ] K46.
- Takrorlash ochkosi kamaytirilgan, qiyin rejim mukofotlanadi [EHT].

---

## C. Seriya (streak)

### C1. Seriya oynasi (Streak drawer)

- **Tabllar.** «Личный» va «С друзьями».
- **Bugun uzaytirilmagan bo'lsa.** Xira son va olov, soat ikonkali «Пройдите урок сегодня…» kartasi, «НАЧАТЬ УРОК».
- **Kalendar.** Ketma-ket kunlar lentasi, muz tomchilari, bugun.
- **Pasti.** Maqsad progressi «1 / 7 ДНЕЙ» va «Элита Duolingo» (7-kundan) [KUZ] K02–K03.
- **Kod.** `StreakDrawerTab`, `StreakDrawerManager$CoverStatus`, `StreakDrawerScreenType.FullscreenStreakDrawer(takeoverVariant)` [KOD].

### C2. Seriya maqsadi (Streak Goal)

- **Variantlar** ([KOD] `data/streak/streakgoal/StreakGoalsToPick.java`):
  - `DAY_SEVEN(7, 4, 5)`, `DAY_FOURTEEN(14, 5, 10)`, `DAY_THIRTY(30, 8, 7)`, `DAY_FIFTY(50, 10, 7)`;
  - maydonlar: kun, «kursni tugatish ehtimoli koeffitsienti», kuniga gem;
  - `DAY_ONE_STREAK_GOAL_MAX_TIER = 3`: birinchi kuni faqat 7, 14 va 30.
- **Keyingi maqsadlar.** 30 dan keyin 10 ga va 25 ga karrali qadamlar, 100 gacha va undan keyin (`fia0.d()`). Milestone ro'yxati: 3, 7, 14, 30, 50, 75, 100, 125, 150, 200, 250, 300, 365 [KOD] `defpackage/fia0.java`.
- **Mukofot.** Maqsadga erishguncha har kuni gem beriladi (`gemsPerDayTier`) [KOD].
- **Tanlov ekrani.** Variantlarda `completionProbability` ko'rsatiladi (`GoalOptionsState`). `streak_goal_starter_reward_shown` [KOD].

### C3. Muzlatish (Streak Freeze)

- **Turlari.** `FreezesToUse(numStreakFreezeGiftToUse, numSocietyStreakFreezeToUse, numStandardStreakFreezesToUse)`: standart, society va do'st sovg'asi [KOD].
- **Hisob.** 1/2 ko'rsatildi [VID §18]. Kalendarda muz tomchilari [KUZ] K02.
- **Qo'shimcha manbalar:**
  - `streak_freeze_random_award` (tasodifiy sovg'a);
  - `DoubleStreakFreezeReward` (kunlik vazifa);
  - `ChurnStreakFreezeRewardUiState` (ketib qolish xavfidagi o'quvchiga sovg'a);
  - `StreakFreezeOptimizationVariablesState` (server optimizatsiyasi) [KOD].
- **Muzlatishdan keyin.** `PostStreakFreezeNudge`: kalendar va "kecha muzlatildi, bugun uzaytiring". `streak_freeze_used_banner_*` [KOD].
- **Muzlatishsiz chaqiriq.** `NoStreakFreezeChallenge`: «agar ertaga muzlatish ishlatmasangiz N gem» [KOD], [RES].

### C4. Seriyani tiklash: earnback, restoration, repair

- **Earnback.**
  - Seriya uzilgach server `numTotalSessions` ni beradi; klient `numSessionsCompleted` ni sanaydi.
  - Har bir darsdan keyin progress ko'rsatiladi, tugaganda `StreakEarnbackComplete(repairedStreakLength)`.
  - Muddat: tugash sanasi + 2 kun, keyin 3 kun. Tajribada 4/5 kun, qisqa seriya uchun 2 kun [KOD] `defpackage/wm90.java`, [VID §19].
  - `useLossAversionCopy` bayrog'i bor [KOD].
- **Restoration.** `StreakRestorationComplete(expiresAt, restorableStreakLength, daysRequired)`: N kun ketma-ket o'qisang, seriya qaytadi [KOD].
- **Pullik tiklash.** Gem yoki Super bilan (`StreakRepairIAPItem`, `RepairGemsPurchaseButtonUiState`). Do'st ham tiklab berishi mumkin (`StreakRepairGiftingOffer`) [KOD].

### C5. Perfect Streak va Society

- **Perfect Streak.** Muzlatishsiz hafta (`PerfectStreakWeekChallengeComplete(weekNum)`), «jackpot» gemlari [KOD].
- **Society («Элита»).**
  - 7-kunda induction: `streakSociety/a.java`.
  - Mukofotlar: 30-kun XP boost, 100-kun qo'shimcha muzlatish, 365-kun VIP [KOD] `StreakSocietyReward`.

### C6. Seriya eslatmalari dars yakunida

`StreakNudgeType` [KOD]:

- `STREAK_NUDGE_COMPOSE`;
- `STREAK_HABIT`;
- `PERFECT_STREAK_NUDGE`;
- `POST_FREEZE_NUDGE`;
- `NO_STREAK_FREEZE_CHALLENGE`.

Ular `SessionEndStreakNudgeScreenKey(kind)` orqali chiqadi. `StreakPrefsState` qachon va qaysi uzunlikda ko'rsatilganini saqlaydi.

---

## D. Qaytish va eslatmalar

### D1. Qaytgan o'quvchi (resurrection)

- **Login sovg'alari.** Birinchi haftada (`ResurrectedLoginRewardsState(daysSinceLastResurrection, rewards)`), turlari `ResurrectedLoginRewardType` [KOD].
- **Comeback XP Boost.** `ComebackXpBoostState(…, comebackBoostDuration, comebackBoostMultiplier)`. Matn: «Welcome back! … double XP for 10 minutes» [KOD], [RES].
- **Takrorlash tuguni.** `resurrection_review_node_*`, `reactivation_review_node_*`. Eski ko'nikmalar takrorlanadi (`ResurrectionReview(skillIds, …)`) [KOD].
- **Birinchi dars.** `ResurrectedOnboardingState(shouldDelayHeartsForFirstLesson, seeFirstMistakeCallout, …)` [KOD].

### D2. Bildirishnomalar

- **Kanallar.** `practice_reminder`, `streak_saver`, `resurrection` [RES].
- **Kontent.** Asosiy push'lar serverdan keladi [SERVER?].
- **Follow-up:**
  - javobsiz push 1 soatdan keyin qayta yuboriladi (`ONE_HOUR`);
  - streak saver 23:00 dan oldin kelsa, 23:50 da lokal oxirgi eslatma (`LATE_STREAK_SAVER`, tajriba).
  
  [KOD] `defpackage/lan.java`, `h1h.java`.
- **Ruxsat so'rash.** 8 yoki 12 marta, bosqichli kutish bilan (`NotificationOptInImpressionPolicy`). Kontekstli so'rovlar dars yakunida: seriya uzaytirilgandan keyin, muzlatishdan keyin [KOD].
- **Streak alarm.** Foydalanuvchi tanlagan vaqtda, seriya uzaytirilgan bo'lsa jiringlamaydi (`StreakAlarmRingDecision`) [KOD].

---

## E. Ma'lumotlarni qayerdan olish

| Nima | Fayl |
|---|---|
| Barcha analitika hodisalari (1276) | `catalogs/tracking_events.csv` |
| Barcha enumlar va qiymatlari | `catalogs/enums.csv`, `catalogs/enums.json` |
| Data-class maydonlari | `catalogs/dataclass_fields.csv` |
| Resurslar (Lottie 188 + 27, Rive 301, ovoz 528, haptik `.hla` 338, drawable 13 627) | `catalogs/resources_inventory.csv` |
| Ekran kuzatuvlari | `catalogs/captures.csv` |

---

## F. Kalendarga dars qo'shish (Calendar promo)

**Joyi.** Dars yakunidagi ekran `CALENDAR_EVENT_PROMOTION`. Vidjet agentining kuzatgan navbatida `PROGRESS_MILESTONE_CALLOUT` dan keyin keldi [VID §17]. Kod: `sessionend/calendar/CalendarPromoFragment`, `feature/calendar/event/CalendarPromoScenario` [KOD].

**Qadamlar** (`sessionend/calendar/Step`) [KOD]:

1. `CALENDAR_INTRO`: «Make time for learning on your calendar!»;
2. `TIME_PICKER`: «Pick a time for your daily lesson», soat va daqiqa;
3. `PERMISSION_PROMPT`: kalendarga ruxsat;
4. `SUCCESS` («Your calendar is all set!») yoki `FAIL`.

Intro uchun alohida ovoz va haptik bor (`CalendarOptInSound`, `CalendarOptInHaptic`).

**Hodisa (event)** [KOD]:

- `CalendarEventRequest(title, description, startTimeMillis, durationMinutes, recurrenceRule, alertMinutesBeforeStart, timeZone)`;
- har kuni takrorlanadi (`recurrenceRule`) va oldindan eslatadi (`alertMinutesBeforeStart`);
- «We will only access and manage calendar events created by Duolingo» [RES].

**Kuzatuv (audit)** [KOD]:

- `CalendarEventAuditState(startTimeMinutes, durationMinutes, recurrenceRuleSchema, alertMinutesBeforeStart, hasTrackedPermissionRevoked, hasTrackedEventDeleted, …)`;
- hodisalar: `calendar_user_time_change`, `calendar_user_duration_change`, `calendar_user_recurrence_rule_change`, `calendar_user_deleted_todo`, `calendar_user_revoked_permission`.

Ya'ni Duolingo o'quvchi hodisani o'zgartirganini yoki o'chirganini ham o'lchaydi. `CalendarEventOTAWorker` hodisani masofadan yangilaydi [KOD].

**Kimga va qachon (server qarori).**

- `CalendarPromoMadEligibilityData(isEligibleForCalendarPromo, lifetimeShowCount, hoursSinceLastShow, streakLength)` va lokal `CalendarMadState(lifetimeShowCount, lastShownTimestamp)` [KOD].
- **Muhim arxitektura.** Kalendar, vidjet (`WidgetMadEligibilityData`), DET va Super takliflari bitta so'rovda (`DuoVideoClientParams`) yuboriladi, sessiyalar tarixi (`GlobalShowHistory`) bilan birga. Server dars yakunidagi **bitta taklif joyi** uchun ulardan **bittasini** tanlaydi [KOD], [EHT].

**Matn tajribasi.** `CalendarOptInCopyChangeCondition`: CONTROL, SET_IT_UP, SIGN_ME_UP, CHOOSE_A_TIME, IM_IN [KOD].

**Psixologiya.** "Qachon o'qiyman?" degan aniq reja tuziladi (implementation intention). Kalendar Duolingo'dan tashqaridagi eslatma kanaliga aylanadi [EHT].

---

## G. Qo'shimcha kuzatuvlar (2026-12-22, 3-dars)

**Energiya.**

- Tiklanish taxminan soatiga 1 birlik.
- Har soatda bepul +5 olish mumkin.
- To'ldirish narxi o'zgaruvchan: 154, 350, 450 [KUZ] K76–K79.

**Chiqish.** Darsdan chiqilsa, progress yo'qoladi va dars boshidan boshlanadi [KUZ] K81.

**Chizishda qiynalish.**

- Ko'p noto'g'ri chiziqdan keyin «Давайте пока пропустим»: karta o'tkaziladi.
- O'sha darsning oxirroq qismida qayta beriladi.
- Bu qiyin qo'l mashqida qotib qolmaslik uchun [KUZ] K89, K98.

**Yangi xitoy mashqlari.**

- Komponentlardan belgi yig'ish (穴 + 工).
- Ko'rsatilgan ierogliflarni pinyin klaviaturasi bilan yozish («Введите эти китайские символы»).

[KUZ] K91–K94

**Kunning 2-darsi yakuni.** Seriya ekrani yo'q, uning o'rniga:

1. **`STREAK_NUDGE`.** 3 kunlik qator, ertangi kun o'rnida personaj, ism bilan «ertaga qaytasizmi?» savoli, bitta tugma. Bu "va'da olish" (commitment) ekrani.
2. **`DAILY_LEARNING_SUMMARY`.** Shu kungi takrorlangan so'zlar soni va aniqlik foizi, katta raqam bilan, «maqtanish» (ulashish) tugmasi.

Super taklifi kunda 2 marta chiqdi (server tanlovi) [KUZ] K101–K106.

**Seriya bilan rang.** Progress chizig'i 5+ seriyada oltin rangga o'tadi (yana tasdiqlandi) [KUZ] K98.

---

## H. Practice hub («Тренировка»)

**Kirish.**

- Pastki menyuning «…» tugmasi orqali ochiladi (`menuTabViewPracticeHub`). Asosiy menyuda emas, yo'l ichida esa takrorlash tugunlari bor [KOD], [KUZ] K109.
- Asosiy menyuda bo'lmagani ham Duolingo'ning ustuvorligini ko'rsatadi: yo'l, Vazifalar, Liga [EHT].

**Tuzilishi.**

- Tepada kunlik karta (masalan, talaffuz +20).
- «Отработка навыков»: xatolar (son belgisi bilan), tinglash, nutq.
- «Коллекции»: hikoyalar, radio.

[KUZ], [EGASI]

**Narxi.**

- Mashqlar ochko beradi (+20).
- Energiya sarflaydi: xatolar mashqida bitta xato javobdan keyin 18 → 17 [EGASI].
- Hub ichida energiyasiz bepul rejim ko'rinmadi.

**Kod.** `PracticeHubCardType` (`VIDEO_CALL`, `ROLEPLAY`, `MISTAKES`, `WORDS_LIST`, `LISTEN`, `SPEAK`, `STORIES`, `DUO_RADIO`). Super/Max foydalanuvchilarga ko'proq kartalar ko'rsatiladi (`PracticeHubHeaderUiStyle`) [KOD].
