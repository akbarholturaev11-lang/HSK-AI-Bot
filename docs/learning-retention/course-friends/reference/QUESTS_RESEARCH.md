# Vazifalar (Quests) mexanizmi: alohida yo'nalish (ALR-43)

**Egasi qarori, 2026-12-22.**

- Vazifalar bo'limi uchun Duolingo to'liq namuna qilib olinadi, do'st bilan bajariladigan vazifalar ham kiradi.
- Bu ish joriy rejadan (`course-engagement-mechanics`) **alohida** yuradi.
- Vidjet va xabarlarga tegadigan joylari ham o'rganiladi.

Dalil belgilari [MASTER_RESEARCH.md](MASTER_RESEARCH.md) da. Kod yo'llari `Evidence/jadx/src/sources/` ga nisbatan. Boshqa odamlarning ismlari yozilmaydi.

## 1. Bo'lim tuzilishi [KUZ] K48, K49, K114–K116

Pastki menyuning 2-tabi. Tepadan pastga:

1. **Oylik vazifa.** To'q binafsha sarlavha, oyning personaji, «9 дней» taymeri, oq kartada «20 ball yig'ing» va 10/20 chiziq.
2. **Do'st bilan vazifa.** «3 дня» taymeri, ikki avatar, umumiy chiziq 101/1550 XP, har kimning ulushi alohida rang va sonda, sandiq. Ikki tugma: «Напоминание» va «Подарок».
3. **Kunlik vazifalar.** «12 ч» taymeri, 3 ta karta, har birida chiziq va o'z sandig'i.

Tartib uzoq muddatlidan qisqa muddatliga: oy → hafta → bugun.

## 2. Kunlik vazifalar

### 2.1. Nechta vazifa beriladi [KOD]

`DailyQuestsSlotEligibility` konstruktori (bytecode ko'rinishidan o'qildi):

| O'quvchi turi | Slotlar | «Seriyani boshla» vazifasi |
|---|---|---|
| Yangi (`NEW_USER`) | 1 | yo'q |
| Yangi, 2-kun (`NEW_USER_ONBOARDING_DAY_TWO`) | 2 | yo'q |
| Doimiy (`CURRENT_USER`) | 3 | mumkin |
| Qaytgan (`RESURRECTED_USER`) | 1 | mumkin |

Bitta slot bo'lganda yangi o'quvchiga faqat `DAILY_GOAL`, qaytganga `DAILY_GOAL` yoki `START_STREAK` beriladi (`DailyQuestType` dagi `m` va `n` to'plamlari).

### 2.2. Slotlar va tanlash [KOD] `defpackage/uha.java`, `wga.java`, `eia.java`

- Uch slot: `DAILY_GOAL`, `CORE`, `HARD`. 1 slot bo'lsa faqat birinchisi, 2 bo'lsa birinchi ikkitasi.
- **Tanlovni klient qiladi.** Server vazifalar ro'yxati va chegaralarini (`GoalsGoalSchema`) beradi.
- Har slotdan bittasi **og'irlikli tasodif** bilan olinadi (`getWeight()`). Ko'pchiligining og'irligi 1, vaqt vazifasi 2, bo'lim tugatish va hikoyalar 40.
- **Bir-birini istisno qiladi:**
  - aniqlik oilasi: 80%, 90%, xatosiz dars;
  - dars soni va yo'ldagi eng uzoq tugun;
  - vaqt (asosiy) va vaqt (qiyin);
  - Practice hub va xatolarni takrorlash.

  To'plam qoidaga tushmasa, qayta tanlanadi.
- Kun davomida to'plam o'zgarmaydi. Yaroqsiz bo'lib qolgan vazifagina almashtiriladi (`reassignInvalidDailyQuests`).

### 2.3. Kimga qaysi vazifa [KOD] `DailyQuestType.canBeAssignedToUser`

- Seriya 0 bo'lsa birinchi slot «seriyani boshla», aks holda kunlik maqsad yoki N dars.
- Gapirish vazifasi faqat gapirish mashqlari yoqilgan bo'lsa beriladi. Tinglash uchun ham shunga o'xshash shart bor [EHT].
- «Bo'lim tugat» faqat tugatishga yaqin bo'lsa beriladi. Bajarib bo'lmaydigan vazifa chiqmaydi.

### 2.4. Vazifa turlari

| Slot | Turlar |
|---|---|
| Boshlang'ich | kunlik maqsad (XP), N dars, seriyani boshlash |
| Asosiy | N dars, 80%/90% aniqlik, xatosiz dars, vaqt, tinglash, gapirish, xatolarni takrorlash, Practice hub |
| Qiyin | 80%/90% aniqlik, xatosiz darslar, vaqt, bo'lim tugatish |

Server metrikalari orasida `FIVE_CORRECT_IN_A_ROW` va `TEN_CORRECT_IN_A_ROW` ham bor: seriya vazifaga aylanishi mumkin.

Kuzatilgan to'plam: 10 XP, 3 daqiqa, 90% dan yuqori 2 dars [KUZ].

### 2.5. Qiyinlik, muddat, mukofot

- Har vazifada `difficultyTiers` bor, darajani server beradi (`GoalsProgressResponse.difficulty`). Ko'tarilish formulasi [SERVER?].
- Yangilanish **mahalliy yarim tunda**: 11:12 da taymer 12 soat ko'rsatdi [KUZ].
- Mukofot turlari `DailyQuestRewardType`: XP boost (3 daraja), gem (3 daraja), muzlatish. Sandiq turlari: oddiy, noyob, epik, mega [KOD].
- Ikkinchi sandiq ertaga ochiladigan bo'lishi mumkin (K45) [KUZ].

### 2.6. Dars yakunidagi ekran

- `DailyQuestProgressSessionEndType`: `FIRST_SESSION_OF_DAY`, `COMPLETED_QUEST`. Ya'ni kunning birinchi darsida va vazifa bajarilganda chiqadi, har darsda emas [KOD].
- 2-darsda (K101) bu ekran chiqmadi: vazifalar allaqachon bajarilgan edi [KUZ].
- Chiziq to'lishiga 25/50/75/100% uchun alohida ovoz, 30/60/100% uchun haptik [RES].

## 3. Oylik vazifa

- Metrikasi vazifa ballari (`QUESTS`): kunlik vazifalar oylikni to'ldiradi [KOD].
- Chegara 20 ball, kuzatuvda 10/20 [KUZ].
- Ikki oraliq bosqich bor: hodisalar `monthly_challenge_milestone_one_reached` va `…two_reached`, ekran `MonthlyChallengeMilestoneRewards` [KOD].
- Yakunda oy nishoni, nishonlar yillar bo'yicha saqlanadi (`SimplifiedMonthlyChallengeYearInfo`) [KOD].
- Oy boshida kirish ekrani (`monthly_challenge_intro_show`) va ochilish hodisasi (`monthly_challenge_unlock`) bor [KOD].
- **Koddan tasdiqlandi** (`QuestPoints`):

  | Manba | Ball |
  |---|---|
  | kunlik vazifa | 1 |
  | «do'st qo'sh» vazifasi | 1 |
  | do'st vazifasi, oila vazifasi | 5 |
  | hamkorlik tadbiri | 5 |
  | dam olish kuni hamkorlik tadbiri | 3 |
  | yakka va biznes tadbirlari | 0 yoki 3 |
  | mukofot yo'li tadbiri | 0 |

  Haftalik do'st vazifasi oyga 5 ball beradi, kunlik vazifadan 5 baravar ko'p.
- **Tushuntirilmagan:** 9/20 dan 10/20 ga o'tishdagi qo'shimcha +1 (qarang [VERIFICATION_LOG.md](VERIFICATION_LOG.md), 8-band).

## 4. Do'st bilan vazifa

| Savol | Javob | Dalil |
|---|---|---|
| Muddat | Haftalik; kuzatuvda 3 kun qolgan | [RES], [KUZ] |
| Turlar | Birgalikda XP, N dars, 90% dan yuqori N dars, N xatosiz dars; oila uchun ham shular | [KOD] `SocialQuestType` |
| Sherik | O'quvchi tanlaydi yoki tizim taklif qiladi. Tanlash ekrani dars yakunida chiqadi | [RES], [KOD] |
| Kirish sharti | Shu hafta dars qilgan bo'lish kerak | [RES] `friends_quest_empty_complete_lesson` |
| Do'st yo'q bo'lsa | Taklif qilingan odamlarga obuna bo'lish | [RES] |
| Turtki | 12 xil stiker (`NudgeType`), kutish vaqti bilan | [KOD]; davomiyligi aniqlanmagan |
| Sovg'a | Sherikka XP boost, gem evaziga, kutish vaqti bilan | [KOD], [RES] |
| Mukofot | Umumiy sandiq, XP boost. Muddati o'tadi (`expirationTimestamp`) | [KOD] |
| Davomi | Ketma-ket g'alabalar (`FriendsQuestWinStreak`) va do'st seriyasiga o'tish taklifi | [KOD] |

Turtki va sovg'a **oynalari** ko'rildi (K133, K135), lekin yuborilmadi: ular haqiqiy odamga xabar. Turtki: tayyor gap va 4 stiker, bepul. Sovg'a: sherikka XP boost, 20 gem. Kutish vaqti noma'lum.

## 5. Boshqa joylar bilan bog'lanish

| Joy | Bog'lanish | Dalil |
|---|---|---|
| Xabarlar | Do'st vazifasi: boshlandi, yangilanish, ertaga tugaydi, tugadi, sizni tanladi, turtki. Sozlamada alohida o'chiriladi (`FriendsQuestNudgePushToggled`) | [RES], [KOD] |
| Kunlik vazifa xabari | Kunlik vazifa uchun alohida eslatma matni topilmadi. Kunlik turtkini seriya eslatmasi bajaradi | [EHT] |
| Ikonka | «Ikonka vazifasi»: seriyani uzaytir, yangi ikonka och (W12) | [KOD], [RES] |
| Vidjet | Ikonkaga juft maxsus vidjet mukofoti (W13). Vazifa progressini vidjetda ko'rsatish topilmadi | [RES], [EHT] |
| Seriya | «Seriyani boshla» vazifasi; mukofotda muzlatish | [KOD] |
| Yutuqlar | «Quest Explorer» yutug'i: bajarilgan vazifalar soni | [RES] |
| Tab belgisi | Tabda qizil nuqta: yangi vazifa, mukofot, sovg'a (`FriendsQuestIndicatorInputs`) | [KOD], [KUZ] K01 |

## 6. Nega ishlaydi [EHT]

1. **Bugun bajarsa bo'ladigan kichik maqsad.** Birinchi vazifa bitta dars bilan yopiladi.
2. **Yuk asta oshadi.** 1, 2, keyin 3 vazifa. Qaytgan odam ham 1 tadan boshlaydi.
3. **Uch xil masofa.** Bugun, hafta, oy. Bir kun o'tib ketsa ham oylik saqlanadi.
4. **Boshqa odam oldidagi mas'uliyat.** Ulushlar yonma-yon ko'rinadi.
5. **Har xillik.** Tasodifiy tanlov tufayli kunlar bir xil bo'lmaydi.

## 7. Ochiq savollar

- Qiyinlik darajasi qanday oshadi.
- Turtki va sovg'a kutish vaqti.
- Oylik bosqichlarning aniq chegarasi va mukofoti.
- Sherik takliflari qanday tanlanadi.

## 8. HSK AI hozir va production ma'lumoti

Faqat o'qish rejimi, jami sonlar, shaxsiy ma'lumotsiz. Davr: oxirgi 30 kun, 191 faol o'quvchi.

### 8.1. «Mashqlar» bo'limi haqiqatda qanchalik ishlatiladi

| Faoliyat (XP yozuvi) | O'quvchi | Oxirgi 7 kunda |
|---|---|---|
| Dars | 183 | 78 |
| AI Voice | 42 | 9 |
| Test | 16 | 5 |
| Xatolar takrori | 12 | 3 |
| Qiyinchilik (challenge) | 3 | 0 |

**Hodisalar** (boshlagan o'quvchilar): AI Voice 33, test 32, xatolar 28.

**Kunlik cheklov hodisasi (`practice_daily_used`).** 30 kunda 237 o'quvchi. Deyarli hammasi dars hisobidan: dars ~2/3 va xatolar mashqi 13. Lug'at, tayyor iboralar, tanib olish, talaffuz (`pronunciation`) bo'limlari **kuniga bir-ikki martadan ko'p emas**, ya'ni juda kam.

**Ogohlantirish.** Lug'at, iboralar va tanib olish XP yozmaydi, shuning uchun ularning ishlatilishi shu ma'lumotdan ko'rinmaydi. Bo'limni almashtirishdan oldin ularga ekran ochilishi hodisasi qo'shib o'lchash kerak.

**Xulosa.** Mashqlar bo'limining ko'p qismi hozir deyarli ishlatilmaydi. AI Voice, xatolar va test esa ishlatiladi. Vazifalar bo'limi bo'sh tushmaydi, lekin AI Voice, xatolar va testni yo'qotmaslik kerak.

### 8.2. Kunlik vazifalar qanchalik bajariladigan (Duolingo'dagi 3 ta kabi)

522 o'quvchi-kun (30 kun):

- kunlik XP: o'rtacha 50; 25-foiz 25, 75-foiz 85;
- kuniga darslar: o'rtacha 2; 321 kun (61%) da 2 va undan ko'p dars;
- kuniga 2 xil faoliyat: 80 kun (15%).

**Taklif qilingan boshlang'ich vazifalar** shundan kelib chiqadi: «1 dars» ko'pchilikka oson, «2 dars» taxminan 61%, «20 XP» osongina yopiladi. «Ikki xil mashq» 15% da bajariladi, shuning uchun uni «qiyin» slotga qo'yish kerak.

### 8.3. Faollik chuquri

191 faol o'quvchining 97 tasi (51%) 30 kunda atigi **1 kun** o'qigan. 64 tasi 2–4 kun, 22 tasi 5–9 kun, 8 tasi 10+ kun.

Demak asosiy vazifa "ikkinchi kunga qaytarish". Vazifalar yangi o'quvchiga 1 ta oson vazifa bilan boshlanishi kerak (Duolingo'dagi yangi foydalanuvchi slot qoidasi).

### 8.4. Do'st bilan vazifa uchun sherik topilishi

- Taklif jadvali (`referrals`): 136 kutilmoqda, 90 faol.
- **Oxirgi 7 kunda ikkalasi ham o'qigan juftlar: 1 ta.**
- HSK AI'da hozir haqiqiy "do'stlik" modeli yo'q. Taklif aloqasi (kim kimni chaqirgan) bor, lekin u do'stlik emas.

**Xulosa.** Duolingo kabi "do'st bilan vazifa" hozirgi hajmda deyarli hech kimda ishlamaydi. Buni inobatga olib uch yo'l kerak:

1. **Panda bilan birga** vazifa: haftalik umumiy maqsad, sherik Panda (o'z progressi bilan). Har kimga mos, do'st talab qilmaydi.
2. **Umumiy haftalik maqsad:** barcha o'quvchilar birgalikda N XP, jamoa ruhi, hech kimning ismisiz.
3. **Haqiqiy do'st bilan:** do'stlik (taklif asosida, ikki tomonlama tasdiq) va sherik tanlash. Yangi ma'lumotlar modeli va maxfiylik qoidalari kerak, shuning uchun oxirgi bosqich.

## 9. Bog'liq joylar

| Joy | Duolingo'da | HSK AI uchun taklif |
|---|---|---|
| **Smart eslatma** | Kunlik vazifa uchun alohida push topilmadi. Do'st vazifasi uchun 6 xil xabar va alohida o'chirgich bor | «Bugungi vazifa» maydoni Smart kontentiga kiradi: seriya eslatmasiga bitta qator («2 ta vazifa qoldi»). Alohida push yo'q, Smart yagona yuboruvchi qoladi |
| **Vidjet** | Vazifa progressi vidjetda topilmadi | Server holat maydoniga `quests_left` qo'shish. Ko'rsatish vidjet agentiniki |
| **Ikonka** | Ikonka vazifasi (W12): seriya bilan yangi ikonka ochiladi | Oylik vazifa to'lganda oy ikonkasi. Vidjet agenti bilan kelishiladi |
| **Dars yakuni** | Kunning 1-darsida va vazifa bajarilganda vazifa ekrani | Bizning bitta-moment qoidamizga mos: kunning 1-darsidan keyin yoki vazifa bajarilganda faqat bitta qator, mavjud kunlik streak momentining ichida |
| **Seriya** | «Seriyani boshla» vazifasi, mukofotda muzlatish | Sandiq/vazifa mukofoti muzlatish bo'lishi mumkin (ALR-10 bilan mos) |
| **Ertangi mukofot** (ALR-39) | Ikkinchi sandiq ertaga ochiladi | Vazifalar mukofoti ALR-39 bilan bir mexanizm bo'ladi |
| **Learning Loop** | — | Learning Loop `unified-learning-loop-experiment` allaqachon "missiya" va "kolleksiya" deydi. **Ikkita parallel tizim bo'lmasligi uchun** Vazifalar bo'limi Loop missiyasini kunlik vazifa turlaridan biri sifatida ishlatadi |

## 10. Reja ichiga kirgan qarorlar

1. **Vazifalar** asosiy menyuning 2-o'rniga chiqadi; **Mashqlar** o'rniga kirmaydi, balki **Amaliyot** nomi bilan ikkinchi darajaga ketadi (AI Voice, xatolar, test, lug'at) va **Vazifalar sahifasining pastidan ham** ochiladi. Sabab: Mashqlar bo'limining bir qismi ishlatiladi (8.1).
2. **Vazifa turlari faqat HSK AI'da bor narsalarga:** dars, XP, aniq javob, xatosiz dars, ketma-ket to'g'ri javob (R1 bilan), AI Voice, xatolarni tuzatish, tinglash, talaffuz.
3. **Mukofot** faqat real: XP, muzlatish, ertangi mukofot. Gem yo'q.
4. **Oylik vazifa** kunlik vazifa ballarini yig'adi (har bajarilgan vazifa 1 ball), chegara oy kunlariga qarab (masalan 20) va oy nishoni.
5. **Sherik vazifasi:** 1-bosqichda Panda bilan, haqiqiy do'st keyinroq.
