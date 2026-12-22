# O'qitish algoritmlari: dars, mashq tanlash, qiyinlik, takrorlash

**Asosiy xulosa.** Duolingo'da darsning tarkibi, kartalar tanlovi va qiyinligi **serverda** tuziladi. Bu Birdbrain va session generator. APK sessiyani tayyor ro'yxat ko'rinishida oladi. Shuning uchun quyidagi algoritmlarning ko'pi **[SERVER?]**. Klient faqat:

- baholaydi (grading);
- xatolarni qayta ishlaydi;
- kartani o'tkazadi;
- natijani yuboradi.

Bu bo'limdagi faktlar shu chegarada yozilgan.

## 1. Yo'l (path) tuzilishi

| Element | Fakt | Dalil |
|---|---|---|
| Darajalar | `PathLevelType`: `SKILL`, `DUO_RADIO`, `MATH_*`, `MUSIC_*`, `CHESS_PUZZLES`. Xitoy kursi uchun `PathLevelSubtype.KANJI_BASIC` (ierogliflar amaliyoti) | [KOD] |
| Yo'l elementlari | `PathItemViewType`: oval tugun, Rive tugun, sandiq, kubok (passed, legendary, score), personaj animatsiyasi guruhi, bo'lim yakuni | [KOD] |
| Tugun ichida darslar | Halqa progressi (5/6), «Урок 6 из 6» | [KUZ] K04 |
| Tugun oynasidagi mukofot | Birinchi o'tish +30, takrorlash +5, Legend +40, audio tugun +25 | [KUZ] K04, K51, K54, K56 |
| Ixtiyoriy tugun | DuoRadio uchun «ПОЗЖЕ» bosilsa, yo'l keyingi tugunga o'tadi | [KUZ] K55 |
| Bo'lim boshida | «МОДУЛЬ 2, РАЗДЕЛ 3» va o'quv maqsadi («Используйте частицы для предложений»), qo'llanma (guidebook) tugmasi | [KUZ] K01 |

## 2. Dars ichidagi mashq turlari

Xitoy kursida ko'rilgan turlar [KUZ]:

- **so'z juftlari** («Нажмите на пары»): 5 juft;
- **gap tarjimasi** so'z banki bilan (xitoychaga va ruschaga), «Использовать клавиатуру» varianti bilan;
- **dialogni tugatish**, ikki variant;
- **bo'shliqni to'ldirish**;
- **tinglash:** «Что вы услышали?» bo'g'in bloklari, oddiy va sekin karnay;
- **talaffuz:** «Повторите за Лили»;
- **ierogliflar:**
  - «Какой это звук?» (belgi → pinyin);
  - «Выберите правильный символ для …» (pinyin → belgi, 4 ta yirik karta);
  - «Выберите правильное произношение»;
  - **chizish** «Обведите символ» (namuna va strelkalar bilan);
  - «Добавьте недостающие черты».

**Koddagi ro'yxat.** `ChallengeType` da 56 tur bor [KOD]. Xitoy kursi uchun muhimlari:

- `CHARACTER_MATCH`, `CHARACTER_TRACE`, `CHARACTER_TRACE_FREEHAND_INTRO/PARTIAL_RECALL/RECALL`;
- `SYLLABLE_LISTEN_TAP`, `LISTEN_ISOLATION`, `LISTEN_TAP`, `LISTEN_COMPLETE`;
- `TRANSLITERATE`, `SELECT_TRANSCRIPTION`, `MEANING_GUESS`, `DIALOGUE`, `TAP_COMPLETE`;
- `SPEAK`, `SPEAK_RECALL`, `TRANSLATE`.

**Chizish mashqlarining bosqichlari.** `INTRO → PARTIAL_RECALL → RECALL`: avval namuna bilan, keyin qisman, keyin xotiradan. Bitta belgi bir darsda shu tartibda **ketma-ket** 3 xil yo'l bilan mashq qilinadi [KUZ] K63–K70.

## 3. Ketma-ketlik va qiyinlik

**Yangi belgi darsidagi ketma-ketlik (2-dars, 空):**

1. tovush (belgi → pinyin);
2. tinglash (bloklar);
3. chizish (qisman);
4. chizish (to'liq);
5. talaffuzni tanlash;
6. yetishmayotgan chiziqlar;
7. belgini tanlash.

Bitta birlik **turli modallikda ketma-ket** qaytariladi: tanib olish → eshitish → yozish → eslab qolish [KUZ].

**Takrorlash darsi (6/6, «закрепление лексики»).** Aralash: juftlar, tarjima, dialog, tinglash, talaffuz. Coach matni «освежаете в памяти» [KUZ].

**Qiyinlikning moslashuvi:**

- Ko'p xatoda «osonroq dars» taklifi: `EasierLessonNudge`, `frustration_*` [KOD].
- Server darajasi: `GoalsProgressResponse.difficulty`, `difficultyTiers` (vazifalar qiyinligi) [KOD].
- Kartalarni moslashtirish formulasi [SERVER?].

## 4. Xatolar

**Baholash.**

- `GradingVariant`: `CORRECT`, `INCORRECT`, `TRY_AGAIN`.
- `TRY_AGAIN` yumshoq xato: noto'g'ri variant xiralashadi va o'quvchi qayta urinadi [KOD], [KUZ] K12b, K68.

**Yozuvdagi kichik xatolar.**

- `MistakeType`: bitta so'zni tushirib qoldirish, qo'shish, almashtirish yoki ikki so'z o'rnini almashtirish.
- Bunday javob "deyarli to'g'ri" deb ko'rsatiladi [KOD].
- Baholash klient kutubxonasida (`GradingMethod.CLIENT_LIBRARY`) [KOD].

**Dars oxirida qayta ishlash.** Xato kartalar dars oxirida «ИСПРАВЛЯЕМ ОШИБКИ» sifatida qayta beriladi, energiyasiz [KUZ] K35–K36.

**Uzoq muddat.**

- `mistakes_collection` va `mistakes_global_practice` (Practice hub, `PracticeHubCardType.MISTAKES`).
- `MistakesPractice` [KOD].

## 5. Takrorlash va shaxsiylashtirish

| Mexanizm | Fakt | Dalil |
|---|---|---|
| Takrorlash darsi tugunda | «Отработка: закрепление лексики» | [KUZ] K04 |
| Spaced repetition | `EarnbackCourseInfo(totalSpacedRepetitionSessions…)`. Takrorlash sessiyalari hisoblanadi | [KOD] |
| Practice hub | `PracticeHubCardType`: so'zlar ro'yxati, xatolar, tinglash, gapirish, hikoyalar, DuoRadio, video qo'ng'iroq, roleplay. `UNIT_REWIND`, `SPEAKING_PRACTICE` | [KOD] |
| Qaytgan o'quvchi | `ResurrectionReview(skillIds, numGlobalPracticeTargets…)`: eski ko'nikmalar bo'yicha maxsus takror tuguni | [KOD] |
| «Bugun 10 ta yangi so'z» | Dars ichidagi alohida tabrik. Sanash qoidasi noma'lum | [VID §14]; [SERVER?] |
| Yangi so'zlar soni | Sandiqdan keyin kursdagi so'zlar soni (175) | [VID §17] |

## 6. HSK AI uchun nimani olish mumkin

Bizda bular allaqachon bor:

- Leitner SRS (ALR-01 dalili);
- moslashuvchan dars ichidagi takror (UIUX-007).

Duolingo'dan olinadigan **o'qitish g'oyalari** (mexanikasi, kodi emas):

1. **Bitta birlik, ko'p modallik.** Yangi ierogliflar uchun ketma-ketlik: tanib olish → eshitish → chizish (namuna bilan → xotiradan) → talaffuz. Bizda `course_v3_data` kartalari shunga moslab tuzilishi mumkin.
2. **Yumshoq xato.** Tanlov kartalarida noto'g'ri variant o'chadi va o'quvchi to'g'risini topadi. Bunda ham xato hisobga yoziladi, takror ro'yxatiga tushadi.
3. **Xatolar dars oxirida, bepul.** Bizdagi dars ichidagi takrorda ham shu ishlatiladi. "Bepul" degani bizda "yuraklar kamaymaydi".
4. **«Не могу слушать / говорить».** Tinglash yoki talaffuz kartasini shu dars uchun o'tkazish (bizda talaffuz kartalarida bor-yo'qligi tekshiriladi).
5. **Qiynalish signali.** Bir darsda ≥ N xato bo'lsa, osonroq takror taklif qilinadi. N bizning ALR-01 dalillari bilan belgilanadi.
