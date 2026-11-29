# Android dars oynalari — 2026-11-29 tekshiruvi

Holat: native UI, ko‘zdan kechirish, unit va Direct/Play lint tekshiruvlari o‘tdi.

Bu ish Android darslarining umumiy rendererlarini, shaxsiy takrorni, Starter 0,
dars sozlamalari va yozuv oynasini qamraydi. PWA namuna sifatida olindi;
PWA kodi o‘zgartirilmadi. 746 ta darsning har birini hisob orqali qo‘lda
bosib chiqish bilan umumiy rendererlarni tekshirish bir xil dalil emas.
Quyidagi ro‘yxat haqiqatan ochilgan UI turlari va holatlarini ajratadi.

## Qoida va haqiqiy manba

Asosiy manba: [hsk-ai-ui](../../.agents/skills/hsk-ai-ui/SKILL.md), uning
[professional shartnomasi](../../.agents/skills/hsk-ai-ui/references/PROFESSIONAL_FIRST_CONTRACT.md),
[tasdiqlangan qarorlari](../../.agents/skills/hsk-ai-ui/references/APPROVED_DECISIONS.md)
va tegishli batafsil bo‘limlar. Bu hujjat yangi dizayn qoidasini yaratmaydi.

| Qoida | Androidda qo‘llanishi |
| --- | --- |
| Layout, spacing, composition | Bitta vazifa oilasi; umumiy gutter; 4/8/12/16/24 tokenlari; material va javoblar bir scroll guruhida; yangi kartada scroll yuqoridan |
| Typography, redundant copy | Bitta ko‘rsatma; Hanzi/pinyin/tarjima zarur bosqichda; savol, variant, grammatika va xato izohlari kesilmaydi; ixtiyoriy uzun yangi izoh kiritilmadi |
| Colors, semantic colors | Haqiqiy Pomp light/dark palitrasi; matn uchun Ink variantlari; xato va to‘g‘ri javob faqat rang bilan ifodalanmaydi |
| Buttons, radio, text field | Native selection/disabled holatlari; kamida 48 dp; yagona asosiy Check/Continue; tokenning haqiqiy qiymati va tartibi saqlanadi |
| Surfaces, borders | Flat dars sirtlari va boshqaruvlari; sun’iy CTA/variant chuqurligi olib tashlandi; modal alohida qatlam bo‘lib qoladi |
| Progress | Haqiqiy progress va bitta sonli hisoblagich; yurakcha ko‘rinmaydi |
| Iconography | Phosphor Regular vektorlar: gear, pencil-simple, speaker-high, check-circle, x-circle, clock-counter-clockwise, microphone, skip-back/forward, play/pause, x, check; odatda 24 dp, dekorativ inline 16 dp; bosish maydoni kamida 48 dp |
| Characters, illustration, motion | Asl personajlar va ikkala javob reaksiyasi saqlanadi; tasvirning learner-language tavsifi accessible; Hanzi/pinyin baholashgacha yashirin; mavjud reduced-motion yo‘li saqlanadi |
| Modals, navigation | Haqiqiy native sheet/dialog; Android Back, tanlov, yozuv yuklanishi/fallback va stroke boshqaruvi; darsdan chiqish himoyasi |

PWA solishtirish manbasi: `app/static/course-v3.html` dagi `#flow`, `.ftop`,
`#f-cta`, `App.pinyinSheet`, `cardWord`, tanlov, grammatika va gap tuzish
rendererlaridir. PWA’dagi yurakcha owner so‘roviga ko‘ra Androidga ko‘chirilmadi.
Android insets, dp/sp, native Back va sheet geometriyasi brauzer pikseliga
majburan tenglashtirilmadi. Personaj/deckning tasdiqlangan animatsiya geometriyasi
oddiy spacing qiymati sifatida mexanik o‘zgartirilmadi.

Phosphor SVG manbasi: [rasmiy core](https://github.com/phosphor-icons/core/tree/main/assets/regular).
Android VectorDrawable formatiga yo‘llari o‘zgartirilmasdan o‘tkazildi;
[MIT litsenziyasi](../../android/app/src/main/assets/licenses/phosphor-icons-MIT.txt)
APK ichiga qo‘shildi. Yangi kutubxona yoki vendor shrifti kiritilmadi.

## Oyna va holatlar ro‘yxati

75 xil oyna/holatning har biri alohida ko‘zdan kechirildi: 55 dars/adaptive/natija,
15 Starter 0 va 5 yordamchi oyna. Jadvaldagi har bir satr uchun UZ/light/100%
bazaviy tasvir ko‘rildi; dark, RU/TJ va 200% namunalar, natija scroll-end hamda
40 ta yordamchi oyna bottom tasviri qo‘shimcha ko‘rildi. Barcha 2 416 tasvirni
qo‘lda birma-bir ko‘rdim degan da’vo yo‘q; barcha konfiguratsiyalar avtomatik
layout/target tekshiruvidan o‘tdi.

Bazaviy fayl ID: dars/Starter uchun `uz-light-320-100-{ID}.png`, yordamchi
uchun `uz-light-100-{ID}-top.png`. `screens*.txt` faqat muvaffaqiyatli yakunlangan
run eksportlarini belgilaydi. Galereya/manifest shu whitelist’dan tuzildi;
eski yoki yarim running qoldiq fayllari dalilga qo‘shilmadi.

| # | Oyna/holat ID | Ko‘zdan kechirilgan nuqta | Natija |
| --- | --- | --- | --- |
| 1 | `adaptive` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 2 | `adaptive-correct` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 3 | `adaptive-correct_choice` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 4 | `adaptive-dialog_choice` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 5 | `adaptive-gap_fill` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 6 | `adaptive-hanzi_choice` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 7 | `adaptive-hanzi_from_pinyin` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 8 | `adaptive-listen_builder` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 9 | `adaptive-listening_choice` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 10 | `adaptive-listening_pinyin` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 11 | `adaptive-pinyin_choice` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 12 | `adaptive-sentence_builder` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 13 | `adaptive-sentence_listening` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 14 | `adaptive-sentence_meaning` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 15 | `adaptive-wrong` | Shaxsiy takror materiali, tanlov/builder, listening reveal va feedback | Ko‘rildi; o‘tdi |
| 16 | `audio-error` | Audio xatosi va mavjud qayta urinish yo‘li | Ko‘rildi; o‘tdi |
| 17 | `audio-loading` | Material o‘rnini yo‘qotmaydigan yuklanish | Ko‘rildi; o‘tdi |
| 18 | `choice-correct` | Savol/variantlar, radio holati, yagona Check va aniq feedback | Ko‘rildi; o‘tdi |
| 19 | `choice-dialog_cloze` | Savol/variantlar, radio holati, yagona Check va aniq feedback | Ko‘rildi; o‘tdi |
| 20 | `choice-gap_fill` | Savol/variantlar, radio holati, yagona Check va aniq feedback | Ko‘rildi; o‘tdi |
| 21 | `choice-hanzi` | Savol/variantlar, radio holati, yagona Check va aniq feedback | Ko‘rildi; o‘tdi |
| 22 | `choice-listening` | Savol/variantlar, radio holati, yagona Check va aniq feedback | Ko‘rildi; o‘tdi |
| 23 | `choice-meaning` | Savol/variantlar, radio holati, yagona Check va aniq feedback | Ko‘rildi; o‘tdi |
| 24 | `choice-pinyin` | Savol/variantlar, radio holati, yagona Check va aniq feedback | Ko‘rildi; o‘tdi |
| 25 | `choice-quick_quiz` | Savol/variantlar, radio holati, yagona Check va aniq feedback | Ko‘rildi; o‘tdi |
| 26 | `choice-selected` | Savol/variantlar, radio holati, yagona Check va aniq feedback | Ko‘rildi; o‘tdi |
| 27 | `choice-translation` | Savol/variantlar, radio holati, yagona Check va aniq feedback | Ko‘rildi; o‘tdi |
| 28 | `choice-wrong` | Savol/variantlar, radio holati, yagona Check va aniq feedback | Ko‘rildi; o‘tdi |
| 29 | `completed` | Asl personaj, o‘qiladigan natija, katta shrift scrolli va yagona Continue | Ko‘rildi; o‘tdi |
| 30 | `completed-checkpoint` | Asl personaj, o‘qiladigan natija, katta shrift scrolli va yagona Continue | Ko‘rildi; o‘tdi |
| 31 | `completed-learning-review` | Asl personaj, o‘qiladigan natija, katta shrift scrolli va yagona Continue | Ko‘rildi; o‘tdi |
| 32 | `completed-rank` | Asl personaj, o‘qiladigan natija, katta shrift scrolli va yagona Continue | Ko‘rildi; o‘tdi |
| 33 | `completed-rank-fallback` | Asl personaj, o‘qiladigan natija, katta shrift scrolli va yagona Continue | Ko‘rildi; o‘tdi |
| 34 | `completed-streak` | Asl personaj, o‘qiladigan natija, katta shrift scrolli va yagona Continue | Ko‘rildi; o‘tdi |
| 35 | `error` | Tarmoq xatosi, matn va mavjud yopish amali | Ko‘rildi; o‘tdi |
| 36 | `exit-guard` | HSK sirt/ranglari, ikkita turli amal va Android Back | Ko‘rildi; o‘tdi |
| 37 | `foundation-builder` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 38 | `foundation-builder-filled` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 39 | `foundation-choice` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 40 | `foundation-choice-correct` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 41 | `foundation-choice-wrong` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 42 | `foundation-explain` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 43 | `foundation-intro` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 44 | `foundation-listen_choice` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 45 | `foundation-parts` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 46 | `foundation-result` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 47 | `foundation-sandhi` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 48 | `foundation-save-error` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 49 | `foundation-saving` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 50 | `foundation-speak` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 51 | `foundation-tones` | Starter 0 materiali, pinyin/tarjima, moslashuvchan scroll va bitta asosiy amal | Ko‘rildi; o‘tdi |
| 52 | `grammar` | To‘liq qoida, Hanzi/pinyin/tarjimali misol | Ko‘rildi; o‘tdi |
| 53 | `loading` | Asl personaj va ixcham yuklanish holati | Ko‘rildi; o‘tdi |
| 54 | `new-word` | Hanzi/pinyin/ma’no reveal va barqaror Continue joyi | Ko‘rildi; o‘tdi |
| 55 | `offline` | Offline banner bilan saqlangan dars materiali | Ko‘rildi; o‘tdi |
| 56 | `pairs` | Ikkala ustun, 48 dp hujayralar, matn/semantics bilan holat | Ko‘rildi; o‘tdi |
| 57 | `picture-ask` | Accessible tasvir, baholashgacha yashirin Hanzi/pinyin, o‘lchanadigan reveal va boshqaruv | Ko‘rildi; o‘tdi |
| 58 | `picture-correct` | Accessible tasvir, baholashgacha yashirin Hanzi/pinyin, o‘lchanadigan reveal va boshqaruv | Ko‘rildi; o‘tdi |
| 59 | `picture-recording` | Accessible tasvir, baholashgacha yashirin Hanzi/pinyin, o‘lchanadigan reveal va boshqaruv | Ko‘rildi; o‘tdi |
| 60 | `picture-scoring` | Accessible tasvir, baholashgacha yashirin Hanzi/pinyin, o‘lchanadigan reveal va boshqaruv | Ko‘rildi; o‘tdi |
| 61 | `picture-wrong` | Accessible tasvir, baholashgacha yashirin Hanzi/pinyin, o‘lchanadigan reveal va boshqaruv | Ko‘rildi; o‘tdi |
| 62 | `preview-end` | Mavjud preview chegarasi va qaytish amali | Ko‘rildi; o‘tdi |
| 63 | `pronunciation` | Hanzi/pinyin/ma’no, replay, mikrofon va recording/scoring/error holati | Ko‘rildi; o‘tdi |
| 64 | `pronunciation-error` | Hanzi/pinyin/ma’no, replay, mikrofon va recording/scoring/error holati | Ko‘rildi; o‘tdi |
| 65 | `pronunciation-recording` | Hanzi/pinyin/ma’no, replay, mikrofon va recording/scoring/error holati | Ko‘rildi; o‘tdi |
| 66 | `pronunciation-scoring` | Hanzi/pinyin/ma’no, replay, mikrofon va recording/scoring/error holati | Ko‘rildi; o‘tdi |
| 67 | `reverse-builder` | Hanzi/pinyin, tarjima tokenlari, yagona footer Check | Ko‘rildi; o‘tdi |
| 68 | `save-error` | Natijani saqlash xatosi va mavjud retry/exit yo‘li | Ko‘rildi; o‘tdi |
| 69 | `sentence-builder` | Savol, asl tokenlar, yagona footer Check | Ko‘rildi; o‘tdi |
| 70 | `settings` | Native radio tanlovi, exit va Android Back | Ko‘rildi; o‘tdi |
| 71 | `submitting` | Submit holatida takroriy amal bloklanishi | Ko‘rildi; o‘tdi |
| 72 | `unsupported` | Noma’lum karta uchun mavjud xavfsiz fallback | Ko‘rildi; o‘tdi |
| 73 | `writer-fallback` | Kesilmaydigan fallback Hanzi, pinyin/ma’no va boshqaruv | Ko‘rildi; o‘tdi |
| 74 | `writer-loading` | Yozuv oynasi yuklanishi, pinyin/ma’no va boshqaruv | Ko‘rildi; o‘tdi |
| 75 | `writer-strokes` | Haqiqiy stroke, replay/oldingi/keyingi va Android Back | Ko‘rildi; o‘tdi |


## Sinov usuli

`LessonUiContractTest`: haqiqiy Compose rendererlar, lokal fixture ma’lumotlari.
UZ/RU/TJ (`uz/ru/tg`), light/dark; 320×640, 390×780, 430×860 dp va 320×640 dp
200% shrift: jami 24 kombinatsiya. Har holat yuqoridan, scroll kerak bo‘lsa
pastidan ham olinadi. Bosiladigan node’ning UI owner threaddagi to‘liq layout
hajmi 48 dp bilan solishtiriladi. Matnning haqiqiy glyph kengligi, balandlik
sig‘ishi va ellipsis tekshiriladi; ekran chetida qisman ko‘rinayotgan scroll
node o‘lchami soxta xato sifatida baholanmaydi.

Alohida interaksiya sinovlari: variant tanlashning o‘zi baholamaydi; bitta Check
baholaydi; builder aynan tanlangan tokenlarni yuboradi; listening transcripti va
yozuv shortcuti oldindan ko‘rinmaydi; rasmning savol tavsifi accessible, yashirin Hanzi/pinyin oldindan ochilmaydi.

`LessonAuxiliaryUiTest`: haqiqiy native sheet/dialog; uch til, ikki mavzu va
100/200% shrift; tanlov va Android Back. `LessonContrastTest`: haqiqiy palitra
juftliklari uchun kamida 4.5:1. Bu testlar server/provider javobini soxtalashtirib
ishlaydigan akkaunt sinovi deb ko‘rsatilmaydi.

## Natijalar

Native: asosiy contract 7/7; yordamchi oyna contract 1/1; yakuniy completion
matritsasi 1/1; yakuniy builder/pairs/picture/streak regressiyalari 27/27.
50 asosiy holat × 24 + 15 Starter holati × 24 + 5 qo‘shimcha completion holati
× 24 + 5 yordamchi oyna × 12 = **1 740 noyob konfiguratsiya-holat**, **2 416 PNG**.
Completion matritsasi avvalgi `completed` holatini ham yakuniy manbada yangiladi.
Streak haftaligining 7 ta yorlig‘i ham 320 dp ekranda gutter ichida ekanligi
scroll orqali ko‘rinishga keltirilib tekshirildi; week-card sarlavhasi 200%
shriftda count yonida o‘raladi. Oddiy oraliqlar PompSpacing tokenlariga mos.
Kichik so‘nggi patch completion/streak taqdimoti bilan chegaralangani uchun to‘liq o‘zgarmagan
matritsa o‘rniga completion va unga tegishli regressiyalar qaytarildi.


- Unit: Direct — 107 sinf / 801 sinov; Play — 97 sinf / 722 sinov; 0 failure/error/skipped.
- Yig‘ish: Direct/Play debug assemble o‘tdi; yakuniy renderer QA app/test APK’da qayta yig‘ildi. Yakuniy Direct/Play lint o‘tdi (`BUILD SUCCESSFUL`, 4m 53s).
- Static: named arguments, unresolved references, 30 interface fake, 9 flavor declaration,
  20 rang, 2 462 UI kaliti / 26 source set, Play kontrakti, 1 055 stroke.
- Lug‘at: 1 247 audio so‘z, 1 605 misol, 1 055/1 055 eski character breakdown;
  HSK 3.0 offline asset sinxron.
- Lokalizatsiya: 85 artifact, 0 stale; frozen-source guard: 812 manba, 746 dars,
  10 tasdiqlangan revision, 0 blocker. Darsning source/answer/grade ma’lumotlari o‘zgarmadi.

Analytics Impact: yangi event yoki o‘lchov ta’rifi yo‘q. Mavjud ViewModel,
repository, natija yuborish va analytics writerlar o‘zgarmadi. UI fixture hisob
progressini yoki analytics natijasini yozmaydi.

Monitoring Impact: lessons uchun mavjud `lessons` diagnostikasi va Inbox zanjiri
saqlangan. Starter 0’ning oldindan mavjud `not_instrumented` holati yashirilmadi;
faqat taqdimot o‘zgarishi uchun aniq foundation-package exemption yozildi.
Yangi API, auth, access yoki provider xato yo‘li kiritilmadi.

## Dalil chegarasi

Bu emulator UI va mavjud unit/regression sinovlari dalilidir. Haqiqiy telefon,
mikrofon/provider, akkaunt orqali 746 darsning har birini ketma-ket tugatish,
serverning real progressni qabul qilishi, Play/Direct signed release yoki yangi
APK tarqatilishi sifatida talqin qilinmaydi. QA build alohida `.qa` identity va
ishlamaydigan `.invalid` origin ishlatadi; u tarqatiladigan mahsulot emas.

## Qayta bajarish va manba identifikatsiyasi

Native dalil `HSK_Lesson_UI_20261129` AVD’da, density 320’da olindi. Fixture
katta virtual ekran ichida haqiqiy `requiredSize(dp)`/`Density` bilan telefon
viewportlarini yaratadi; native dialoglar 320×640 dp host oynasida tekshiriladi.
Natija hisoblari faqat test fixture qiymatlari; mahsulotda yangi yutuq yo‘q.

`renderer-identity.json` 14 ta o‘zgargan Kotlin fayli/scope’ining integration
worktree va QA manbasi orasida byte-identical ekanini SHA-256 bilan qayd etadi.
`MainActivity.kt` uchun scope faqat mavjud `PinyinPicker`dan fayl oxirigacha;
boshqa checkout ishi bu vazifaga qo‘shilmadi. Native APK identity va test loglari
`logs/hsk-lesson-final-native-results.json` hamda
`logs/hsk-lesson-frozen-native-results.json`da; har PNG hash `manifest.json`da.

```sh
android/gradlew -p android testDirectDebugUnitTest testPlayDebugUnitTest lintDirectDebug lintPlayDebug
# Dedicated local fixture identity, never a distributable build:
android/gradlew -p android -PPOMP_QA_API_ORIGIN=https://lesson-ui-qa.invalid assembleDirectDebug assembleDirectDebugAndroidTest
adb -s emulator-5566 shell am instrument -w -r -e class com.pomp.hskai.feature.lesson.LessonUiContractTest com.pomp.hskai.qa.test/androidx.test.runner.AndroidJUnitRunner
adb -s emulator-5566 shell am instrument -w -r -e class com.pomp.hskai.feature.lesson.LessonAuxiliaryUiTest com.pomp.hskai.qa.test/androidx.test.runner.AndroidJUnitRunner
```
