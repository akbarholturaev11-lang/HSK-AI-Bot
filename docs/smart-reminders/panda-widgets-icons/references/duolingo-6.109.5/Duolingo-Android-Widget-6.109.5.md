# Duolingo Android vidjeti va ilova belgisi qanday ishlaydi

**Sinov davomi 15-bo‘limdan boshlanadi.** 1–14-bo‘limlar dastlabki kuzatuvni saqlaydi. Keyingi bo‘limlarda emulyator soati sun’iy surilgan. Ekrandagi sana server kuniga teng deb olinmadi. 20–21-bo‘limlarda ikkala vidjet va ikonkalarning rasmli katalogi bor. [Rasmli hisobot](Duolingo-Android-Widget-6.109.5.html#s15) · [Vidjetlar](Duolingo-Android-Widget-6.109.5.html#s20) · [Ikonkalar](Duolingo-Android-Widget-6.109.5.html#s21)

**6.109.5 · versiya kodi 2520 · 20–21-dekabr 2026 · Android 16, API 36**

Duolingo vidjeti ketma-ket necha kun mashq qilinganini (streak), bugungi natijani yoki oxirgi mashqdan beri o‘tgan vaqtni ko‘rsatadi. Server har bir o‘lcham uchun qaysi vaqtda nima chiqishini jadval shaklida bera oladi. Jadval ishlamasa, ilova APK ichidagi qoidalar, matnlar va rasmlardan foydalanishi mumkin. Ikkala yo‘l ham Android bosh ekraniga `RemoteViews` yuboradi.

**Nega 0 kun o‘rniga 5 kun chiqdi?** Emulatorda 4×2 vidjetni qo‘shganimda server so‘rovi muvaffaqiyatsiz tugadi. Saqlangan jadval ham topilmadi. Vidjet baribir besh kunlik taqvimni va joriy streakni ko‘rsatdi. Streak 0 kun edi. 2×1 vidjetni qo‘shganimdan keyin yangi jadval keldi va ikkala vidjet ham yangilandi. Katta vidjetdagi 5 kun xitoy tilini o‘rganishdagi tanaffusni bildiradi. Hisobdagi streak 0 kunligicha qoldi.

**Ikki dars sinovi.** Yarim qolgan darsda vidjetlar ism bilan murojaat qildi. Dars tugagach, XP tugmasi bosilmasidan ikkala vidjetda 1 kunlik seriya ko‘rindi va qizil ikonka yashilga qaytdi.

**Qamrov.** Bu fayl berilgan Duolingo APKlari va emulatordagi kuzatuvlarni jamlaydi. 11–12-bo‘limlarda qizil belgi, ilova nomi va vidjet bilan bog‘liqlik tekshirildi. 13-bo‘lim ikki dars davomida bosh ekrandagi o‘zgarishlarni, 14-bo‘lim dars ichidagi qo‘shimcha kuzatuvlarni jamlaydi. HSK AI bilan taqqoslash keyingi bosqichga qoldirildi. Hisob identifikatori, autentifikatsiya ma’lumoti va xom tarmoq so‘rovlari kiritilmadi.

[Emulator tasvirlari bilan ochish](Duolingo-Android-Widget-6.109.5.html) · [Ikki darsning ekran tasvirlari](Duolingo-Android-Widget-6.109.5.html#s13)

## 1. Emulatorda nima yuz berdi

Pixel 8 AVD, `emulator-5554`, Pixel Launcher, 1080×2400, 420 dpi, `Asia/Shanghai`. Vaqtlar qurilmaning 24 soatlik mahalliy soatidan. Android tanlash oynasi inglizcha, Duolingo hisobi interfeysi ruscha, o‘rganilayotgan til xitoycha edi. Ilova va APKning paket nomi, versiyasi hamda versiya kodi bir xil.

| Mahalliy vaqt | Kuzatuv | Dalil va talqin |
|---|---|---|
| O‘rnatishdan avval | Android ikkala providerni bilardi. Duolingo vidjeti bosh ekranda yo‘q edi. | `dumpsys appwidget` ichidagi provider va joylashtirilgan vidjet ro‘yxatlari alohida tekshirildi. |
| 23:11:17.507 | 4×2 joylandi, `appWidgetId=7`. Avval `Loading…` chiqdi. | `AppWidgetServiceImpl`, `remote_views_medium_widget_loading.xml`. |
| 23:11:18.666 | `RefreshWidgetWorker` ishga tushdi. | WorkManager jurnali. |
| 23:11:29.509–29.619 | Oldingi jadval yo‘q. `POST /timeline request failed`, diskda `NotPresent`. Yangilashdan so‘ng ham `lastEntryEnd=null`. | HTTP holat kodi va muvaffaqiyatsizlik sababi aniqlanmadi. |
| 23:11:30.359 | Worker `SUCCESS` bilan tugadi. 4×2 da `0 дней`, Duo’ning noroziligini ifodalovchi yozuv va chorshanbadan yakshanbagacha besh belgi paydo bo‘ldi. | Ekran tasviri va jurnal bir-birini to‘ldiradi. Bu ko‘rinish lokal yo‘l natijasi ekanini kod va vaqt ketma-ketligi kuchli qo‘llaydi. |
| 23:11:45.743–45.837 | 2×1 joylandi, `appWidgetId=8`. Yangi worker boshlandi. | Kichik vidjetda yuklanish holati ko‘rindi, 4×2 hali oldingi holatda edi. |
| 23:11:47.221–49.260 | `lastEntryEnd=null` o‘rniga `2026-12-21T12:00`, `sameAsBeforeRefresh=false` qayd etildi. | Yangi jadval bor. Oxirgi yozuvning tugashi ertasi tushga to‘g‘ri keladi. Keyingi so‘rovni aynan shu paytga belgilamaydi. |
| 23:11:55.402 | Ikkinchi worker `SUCCESS` bilan tugadi. Ikkala vidjet ham yangi ko‘rinishga o‘tdi. | Ikkala daraxtda `sdui_widget_root` va `sdui_widget_content` bor. |
| 23:13:19 va 23:14:31 | Avval kichik, keyin katta vidjet bosildi. | Ikkalasi `com.duolingo/.splash.LaunchActivity` orqali xitoy tili kursi xaritasini ochdi. Dars boshlanmadi. |
| 23:14 atrofida | Android navbatida keyingi kun 00:58 uchun `APPWIDGET_UPDATE_REQUESTED` bor. | `dumpsys alarm` bir martalik `RTC`, `window=+1h`, `repeatInterval=0` ko‘rsatdi. Tungi kuzatuv natijasi 12-bo‘limda. |

**Qancha vaqt ketdi?** Android vidjetni bog‘lagan paytdan fon vazifasi muvaffaqiyatli tugaguncha 4×2 uchun 12,85 soniya, 2×1 uchun 9,66 soniya o‘tdi. Bu vaqtga ishning navbatda turishi ham kiradi. Birinchi kadr qachon chizilganini alohida o‘lchamadim.

**Ekrandagi farq.** Tanlash oynasidagi 123 soni namuna. Hisobdagi streak 0 edi. Server boshqaradigan 4×2 da `5 дней без китайского` yozuvi chiqdi. Kichik kartadagi yuqori yozuvni yaproqlar qisman to‘sib turgani uchun uning aniq matnini qayta tiklamadim. Ekrandagi besh kunlik tanaffusni server qanday hisoblagani noma’lum.

**Ishonch darajalari.** “Kuzatildi” ekranda, tizim daraxtida yoki jurnalda ko‘rilgan natijani bildiradi. “Kod” va “XML” APKdagi imkoniyatni tasdiqlaydi. “Talqin” bir nechta dalilni bog‘laydi. “Noma’lum” ichki server qoidasi yoki amalda sinab ko‘rilmagan holatni bildiradi.

## 2. Android komponentlari

| Xususiyat | Kichik vidjet | O‘rta vidjet |
|---|---|---|
| Provider | `StreakWidgetProvider` | `MediumStreakWidgetProvider` |
| Android metama’lumoti | `res/xml/streak_widget_info.xml` | `res/xml/medium_streak_widget_info.xml` |
| Katak va eng kichik o‘lcham | 2×1, 110×45 dp | 4×2, 250×100 dp |
| Android davriy signali | 3 600 000 ms, 60 daqiqa | 1 800 000 ms, 30 daqiqa |
| Boshlang‘ich ko‘rinish | `remote_views_streak_widget_provider_layout_initial` | `remote_views_medium_widget_loading` |
| Tanlash oynasi | `widget_streak_preview` va `remote_views_small_streak_widget_preview` | `medium_streak_widget_preview` |
| Amalda ajratilgan joy | 452×284 px | 946×610 px, ichki kontent 946×445 px |

Manifestdagi ikkala receiver ham `com.duolingo.streak.streakWidget` paketida. `exported=false`, `APPWIDGET_UPDATE` filtri, `android.appwidget.provider` metama’lumoti bor. Har ikki XML faqat bosh ekranni ko‘rsatadi, `resizeMode=0`. Alohida sozlash Activity’si ko‘rsatilmagan. `AppWidgetManager.updateAppWidget(ComponentName, RemoteViews)` bir turdagi nusxalarga yangilangan ko‘rinishni uzatadi. Har bir nusxa uchun mustaqil kurs tanlash yo‘li topilmadi.

Uchinchi receiver `StreakWidgetUpdateBroadcastReceiver`. U ham `exported=false`. `goAsync()` orqali ishni alohida oqimga beradi. `sgg0` har bir provider uchun `getAppWidgetIds` chaqiradi. Vidjet mavjud bo‘lsa, receiver yangilash ishini navbatga qo‘yadi va `PendingResult.finish()` chaqiradi.

**Tekshirish joylari.** `AndroidManifest.xml` satrlari 4556–4577 va 4788–4796. XML havolalari `0x7f16000c` va `0x7f160009`. `classes7.dex` ichida ikkala providerning `onReceive` metodi, `StreakWidgetUpdateBroadcastReceiver.onReceive` va `iwr`. `classes2.dex` ichida `sgg0.a/b`, `ydg0.f/g`, `nyr.e/f`.

## 3. Ma’lumot qayerdan keladi

Vidjetni Android ishga tushiradi. Duolingo ilovasi hisob va kurs holatini o‘qiydi, ko‘rinishni tayyorlaydi. Launcher natijani bosh ekranda ko‘rsatadi.

1. `RefreshWidgetWorker.doWork` sababni `widget_update_origin` dan oladi. `t800` orqali `xig0.a` umumiy yangilash metodiga o‘tadi. Ilova old planga qaytganida ham shu metodga keladigan yo‘l bor.
2. `op30` joriy foydalanuvchini, sozlamalarni, kurs va streak ma’lumotini, o‘rnatilgan vidjet turlarini tekshiradi. `kt9` ichida `UserStreak` va `WidgetCourseState` bo‘lmasa, jadval qurish to‘xtaydi. `hp30` shu ikki model va qolgan streak muzlatishlari sonini birlashtiradi.
3. Server boshqaradigan interfeys, ya’ni **SDUI** uchun avval mavjud jadval tekshiriladi. Zarur bo‘lsa yangi jadval so‘raladi. Keyin o‘rnatilgan har bir o‘lchamga mos ko‘rinish tayyorlanadi.
4. Jadval yo‘q yoki uni chizish xato bersa, kichik vidjet `ydg0.i`, o‘rta vidjet `nyr.h` orqali lokal ko‘rinish yo‘liga o‘ta oladi. Shuning uchun workerning `SUCCESS` natijasi HTTP so‘rovi muvaffaqiyatini o‘zi tasdiqlamaydi.

**Faollashish sharti.** `lcg0` da `android_enable_widget_sdui` boshlang‘ich qiymati `false`, `android_widget_sdui_min_version_code` esa `100000`. `classes2.dex → op30.invokeSuspend`, `00da–0135` da birinchi qiymat rost va joriy `2520` minimal versiyadan kichik bo‘lmasligi tekshiriladi. Shu emulatorda SDUI ishlaganini jurnal va UI daraxti tasdiqladi. Demak, ushbu qurilmada kamida shu ikki sozlamaning qiymati APKdagi boshlang‘ich qiymatlardan farq qilgan bo‘lishi kerak. Amaldagi bayroqlar qanday tayinlangani va boshqa hisoblar uchun ularning qiymati noma’lum.

### Serverga yuboriladigan so‘rov

`WidgetApi.postTimeline` marshruti — `POST /widget/users/{userId}/timeline`. `userId` joriy hisobdan olinadi. `hm70.h` Retrofit chaqiruvini bajaradi. Quyidagi maydonlar `WidgetTimelineRequest` serializatoridan olingan. Ixtiyoriy maydonlarning aniq qiymatlari emulatordan olinmadi.

| Maydon | Manba va mazmun | Kontrakt |
|---|---|---|
| `widgetTypes` | `sgg0` orqali topilgan kichik va/yoki o‘rta vidjet turlari. Bir so‘rov ikkala o‘lchamni qamray oladi. | Majburiy |
| `timezone` | Qurilma vaqt mintaqasi, `b58.d()`. | Majburiy |
| `userStreak` | Ilova olgan `UserStreak` modeli, jumladan streak tarixi uchun tuzilmalar. | Majburiy |
| `userCourse` | Til kursida `fromLanguage` va `learningLanguage`. Shaxmat, matematika va musiqa uchun ham alohida modellar bor. | Majburiy |
| `eligibleFeatures` | Shartga qarab `CHESS`, `BOOSTED_ENERGY`, `BRAWL_STARS`. | Standart bo‘sh ro‘yxat |
| `widgetInstallTimestamp`, `lastAppOpenDate` | Vidjet o‘rnatilishi va ilovaning oxirgi ochilish vaqtiga oid kontekst. | Ixtiyoriy |
| `numStreakFreezes` | Qolgan streak himoyalari soni. | Standart 0 |
| `sessionState` | Jumladan `backgroundedSessionTimestamp`. | Ixtiyoriy |
| `brawlProgress` | Maxsus tadbir progressi. | Ixtiyoriy |

`classes6.dex → sp30.invokeSuspend` ichida `0093–00d4` xususiyatlarni tanlaydi va so‘rovni yig‘adi, `00f9` so‘rovni yuboradi. `0115` va `0140` javob bilan so‘rovni diskka yozish yo‘llari. `lhg0`, `phg0` va `gkc0` maydon nomlarini hamda qaysilari majburiyligini ko‘rsatadi. Asosiy host, tarmoqdagi to‘liq JSON, serverdagi tanlash algoritmi va tajriba guruhlari tasdiqlanmadi.

### Javob, kesh va vaqt bo‘yicha tanlash

`WidgetTimelineResponse` ichida umumiy `components` katalogi, o‘lchamga oid `smallWidgetTimeline` va `mediumWidgetTimeline`, shuningdek `expirationTimestamp` va `lastEntryEndTimestamp` mavjud. Har bir `TimelineEntry` uchun `showTimestamp` va `portraitLayout` majburiy. `landscapeLayout` va ko‘rinish o‘rnatilganda qayd etiladigan `onSetTrackingEvents` ixtiyoriy.

| Tekshiruv | Natija |
|---|---|
| Jadvalda o‘rnatilgan o‘lchamlardan biri uchun birorta boshlangan yozuv yo‘q yoki oxirgi muddat o‘tgan | `sdui.b.g` uni yaroqli deb qabul qilmaydi. |
| Jadval yaroqli, ammo `expirationTimestamp` ga yetilgan | Yangilashga urinadi. `lastEntryEndTimestamp` mavjud yozuvlar qachongacha ishlashini alohida cheklaydi. |
| Oldingi so‘rov yo‘q, streak, kurs, oxirgi ochilish, muzlatishlar, sessiya yoki tadbir progressi o‘zgargan | `sdui.b.f` yangi so‘rov uchun sabab topadi. Hozirgi turlarning barchasi avval so‘ralgan turlar ichida bo‘lishi ham tekshiriladi. |
| Oldingi jadval yaroqli va tekshirilgan qiymatlar mos | Keshdagi jadval qaytarilishi mumkin. Demak, Android yangi so‘rov yubormasdan ham ko‘rinishni yangilashi mumkin. |
| Yangilashga urinish bo‘lgan | Disk qayta o‘qiladi. Oxirgi chegaragacha yaroqli natija ishlatilishi mumkin. Yaroqli natija topilmasa lokal yo‘l bor. |
| Bir nechta yozuv boshlangan | `sdui.b.h` ro‘yxatni vaqt bo‘yicha saralaydi, oxiridan yurib `showTimestamp ≤ hozir` bo‘lgan birinchi yozuvni tanlaydi. |

So‘rovda `timezone` mavjud. `sdui.b.f` ning ko‘rilgan solishtirishida vaqt mintaqasi, `eligibleFeatures` va o‘rnatish vaqti bevosita solishtirilmaydi. Boshqa yo‘llardagi ta’sirini shu metoddan aniqlab bo‘lmaydi. `TIMEZONE_CHANGED` signali kelishi yangi HTTP so‘rovini kafolatlamaydi.

`thg0` va `ohg0` keshni hisob bo‘yicha ajratadi. Keshning mantiqiy yo‘llari `rest/2017-06-30/users/{userId}/widget_timeline.json` va `rest/2017-06-30/users/{userId}/widget_timeline_request.json`. Bu disk yo‘llari. Ilovaning yopiq xotirasi ochilmadi.

**Dalil.** `classes2.dex → op30`, `0154–018f` va `0228–0376`. `com.duolingo.feature.widget.sdui.b` metodlari `b/c/f/g/h`, `f` ichida `0056–00ba`. `ja20`, 9-variant. `xig0.a`, `dm9`, `evd0`, `on1`. `evd0` dagi `02d0` va `02e9`, `on1` dagi `0210` va `0229` jadvalni chizish hamda xato yo‘llarini ajratadi.

## 4. Ekranda nimalar chiziladi

### Server boshqaradigan ko‘rinish

`sdui.c` katalogdan komponentlarni identifikator bo‘yicha topadi, ularni Android layoutlariga joylaydi va kerak bo‘lsa portret hamda landshaft variantlarini bitta `RemoteViews` ichida uzatadi. `onSetTrackingEvents` ko‘rinish tayyorlanayotganda qayd qilinadi. Foydalanuvchi uni ko‘rganini bu hodisa orqali isbotlab bo‘lmaydi.

| Komponent | Qanday ishlaydi |
|---|---|
| `Row`, `Column`, `Space` | Qator, ustun, bo‘sh joy. `ComponentStyle` yo‘nalish va to‘rt tomondagi oraliqlarni tashiydi. |
| `Image` | `urlSource` bo‘yicha tasvir olinadi, `setImageViewBitmap` bilan joylanadi. Masshtab turi modelda bor. |
| `Text` | Tizim shrifti va bir xil rangda `TextView` ishlatiladi. Maxsus shrift yoki gradient uchun matn bitmapga chizilishi mumkin. |
| `Animation` | `AnimationType` APK ichidagi tayyor layoutni tanlaydi. 26 ta tip va 26 ta `remote_views_sdui_animation_*` layout topildi. |

**Emulatordagi tekshiruv.** Katta vidjetda `sdui_text` ning biri `ImageView`, ikkinchisi `TextView` edi. UI daraxtida `без китайского` matn sifatida o‘qildi. `5 дней` tasvirdan o‘qildi. Kichik vidjetda `sdui_image`, `sdui_animation`, uning ichida `ProgressBar` va `sdui_text` turidagi rasm bor. Ikkala vidjetning bosiladigan asosiy tasviri `clickable=true` edi.

`remote_views_sdui_animation_creep_duo.xml` ichida `ProgressBar.indeterminateDrawable` qiymati `0x7f0831ec`, ya’ni `widget_animated_vector_creep_duo`. APKda yana 36 ta `res/animator/widget_*` yozuvi bor. 23:15–23:16 oralig‘ida olingan 8 ta alohida kadrning vidjet hududlarini solishtirdim. Har ikkala hududda ham piksellar bir xil chiqdi. Animatsiya uchun mexanizm bor, shu kuzatuvda harakat qayd etilmadi. Qisqa, siyrak namuna harakat hech qachon bo‘lmasligini isbotlamaydi.

**O‘qilish cheklovi.** Kichik kartada bezak yozuv ustiga chiqqan. Ikkala vidjetdagi ayrim yozuvlar ham rasmga aylantirilgan. Ekran o‘quvchisi bilan to‘liq sinov o‘tkazilmadi.

### Ilovaning lokal ko‘rinishi

Kichik model `WidgetUiState` rasm, matn turi, tayyor matn, streak, tanaffus, foydalanuvchi, animatsiya va yoriq holatini saqlay oladi. Katta model `ryr` qo‘shimcha ravishda layout, hafta kuni va taqvim belgilarini oladi.

- **2×1.** `SmallStreakWidgetLayoutType` besh shaklni belgilaydi. Streak va izoh, faqat streak, faqat sarlavha, sarlavha va izoh yoki faqat rasm. Landshaft uchun ham alohida resurslar mavjud.
- **4×2.** `MediumStreakWidgetLayoutType` oltita shaklni belgilaydi. Kichik yoki katta sarlavha va izoh, katta sarlavhaning o‘zi, boshqa matn, yutuq va tanaffus matnlari.
- **Taqvim.** `nyr.f` da layout ruxsat bersa, kun va ikonka sozlamasi bor bo‘lsa va ro‘yxatda aynan 5 ta element bo‘lsa, bugun hamda undan oldingi 4 kun chiziladi. `EXTENDED_SINGLE/START/MIDDLE/END`, `UNEXTENDED` va `FROZEN` belgilaridan foydalaniladi. Birinchi real ko‘rinishda 5 kunning dastlabki ikkitasida belgi bor edi.

**Dalil.** `sdui.c.c/d/e/f`, `WidgetFont`, `WidgetTextColor`, `AnimationType`, `whg0` va `nyr.f`. `res/layout/remote_views_sdui_widget_root_{small,medium}.xml`, `remote_views_medium_widget_calendar.xml` va `res/layout-land/remote_views_small_widget_*`. UI daraxti `uiautomator` orqali olindi.

## 5. Lokal holat, rasm va matn qanday tanlanadi

`UserStreak`, joriy hisob, `XpSummaries`, kurs, sana va vaqt, oldingi ko‘rinish hamda ochilgan maxsus rasmlar ishlatiladi. `o6e0.a` qolgan himoyani hisobga oluvchi vaqtinchalik streak yangilanishini ham qo‘llashi mumkin. `UserStreak.d/e` oxirgi kun va bugungi uzaytirish holatini tekshiradi.

### Bugun streak hali uzaytirilmagan bo‘lsa

| Mahalliy soat | Holat va kuzatuv kaliti | Bir rasmni saqlash oralig‘i | Kichik / o‘rta katalog | Matn turlariga misol |
|---|---|---|---|---|
| 00:00–15:59 | `ACTIVE_MIDNIGHT_TO_4PM` · `before_four_v3` | 2 soat | 8 / 8 | `GET_STARTED_EARLY`, `PRACTICE_TIME` |
| 16:00–19:59 | `ACTIVE_4PM_TO_8PM` · `before_eight_v3` | 1 soat | 5 / 5 | `ITS_GETTING_LATE`, `DUOS_WAITING` |
| 20:00–21:59 | `ACTIVE_8PM_TO_10PM` · `before_ten_v3` | 1 soat | 5 / 5 | `TIMES_ALMOST_UP`, `SAVE_YOUR_STREAK` |
| 22:00–23:59 | `ACTIVE_10PM_TO_MIDNIGHT` · `before_midnight_v3` | 30 daqiqa | 4 / 4 | `NOW_OR_NEVER`, `LAST_CHANCE` |

`WidgetTime.shouldKeepAsset` davr boshidan o‘tgan vaqtni bo‘laklarga ajratadi. Masalan, 16:10 va 16:50 bir bo‘lakda, 17:02 keyingi bo‘lakda. Yangi bo‘lakka o‘tish rasmni qayta tanlash imkonini beradi. O‘sha daqiqada Android ilovani uyg‘otishi yoki rasm albatta o‘zgarishi shart emas.

`ria0.e/f/l` avvalgi variant mosligini tekshiradi, bugun ishlatilgan variantlardan qochishga urinadi, nomzodlar tugasa kengroq to‘plamga qaytadi. 22:00 dan keyingi guruhda ikkala katalog uchun tanlash vaznlari `chasing_v3` 0,110, `terminator_v3` 0,403, `laser` 0,179 va `uno` 0,308. Mavjud nomzodlar va boshqa shartlar yakuniy tanlovga ta’sir qiladi. Bu raqamlar real ko‘rsatish statistikasi emas.

### Istisnolar va maxsus vaziyatlar

| Vaziyat | APKdan o‘qilgan xatti-harakat |
|---|---|
| Hisobdan chiqilgan | `LOGGED_OUT` uchun alohida rasm va `YOURE_LOGGED_OUT` matn turi bor. |
| Aloqa yoki yangilash cheklangan | `DISCONNECTED` guruhiga tegishli variantlar va `DO_A_LESSON_OFFLINE` mavjud. Bitta tarmoq xatosi doim shu holatni bermaydi. |
| Birinchi darsgacha | `PRE_FIRST_LESSON`. `ria0.j` hisob va vaqtga oid bir nechta shartdan foydalanadi. |
| Streak 0 | `INACTIVE`, boshlang‘ich yoki tiklashga oid maxsus holat tanlanishi mumkin. Shaxmat rasmi uchun istisnolar bor. |
| Streak tiklanishi mumkin | Kichik lokal yo‘lda `j7a0.b` musbat natija bersa va tanaffus bosqichi bo‘lmasa, `STREAK_REPAIRABLE` tanlanadi. Tiklash huquqi server tomonidan tasdiqlanishi alohida masala. |
| Kecha streak muzlatilgan | `vi90.l` kechagi `frozen=true` va `streakExtended=false` ni tekshiradi. Kichik lokal yo‘lda streak bugun hali uzaytirilmagan va soat 20 dan oldin bo‘lsa, `STREAK_FROZEN` maxsus guruhi ishlashi mumkin. Himoya tugagan holat uchun ham matn bor. |
| Bugun bajarilgan | `EXTENDED_NEW_STREAK` va `EXTENDED_BASE`, ochilgan maxsus rasm yoki `MILESTONE`. Bularning `getShouldCache()` belgisi yoqilgan. |
| Muhim kun | `fia0.l` va `fia0.c` bo‘yicha 3, 7, 14, 30, keyin 50 dan boshlab 25 ga karrali kunlar va 365 ga karrali kunlar. Bu kichik lokal vidjetdagi bir yo‘l. |
| Uzoq tanaffus | `ria0.i` avval 7 ga karrali muddatni hafta bilan ko‘rsatadi. Boshqa hollarda 3, 5 ga karrali yoki 3 dan katta toq sonlarni kun bilan ifodalashi mumkin. Bu formula server qoidasi sifatida tasdiqlanmagan. |
| Yoriq bezagi | `ria0.b` oddiy `INACTIVE` uchun soat 12 gacha yoriq bermaydi. 12–16 kichik, 16–20 o‘rta, 20 dan keyin katta. `INACTIVE_CHESS` bundan mustasno. Bu qoida barcha SDUI kartalariga tatbiq etilmaydi. |

`ria0.k` til resursidan tayyor matn oladi. Ism, kurs yoki ikkalasi ishlatiladigan variantlarda yo‘nalish va uzunlik tekshiruvlari bor. Matn sig‘masa qisqaroq muqobil tanlanadi. `WidgetCopyType` da 106 tur topildi. Har bir tur bir nechta til varianti yoki muqobil yozuvga bog‘lanishi mumkin.

`widget_state` va `medium_widget_state` lokal holatni ajratadi. `kia0`, `jia0` va `oyr` ichida vaqt, foydalanuvchi, streak, avvalgi rasm va matn, bugun ishlatilgan variantlar, ism/kursga oid ma’lumotlar bor. `ydg0.d` va `nyr.a` ning ko‘rinishni qayta ishlatish shartlari orasida yil ichidagi kun raqami, streak, hisob mosligi va keshga ruxsat bor. Boshqa lokal yo‘lda `android_widget_refresh` qiymati ham ishlatiladi. APKdagi boshlang‘ich qiymati 1,0. Kod uni tasodifiy qiymat bilan solishtiradi.

**Dalil.** `WidgetTime`, `ugg0.a`, `WidgetState`, `WidgetCopyType`, `StreakWidgetResources`, `MediumStreakWidgetAsset`, `ydg0`, `nyr`, `ria0`, `fia0`, `vi90`, `o6e0`, `heo.W`. Katalogdagi to‘liq sonlar 9-bo‘limda.

## 6. Qachon va qanday yangilanadi

Yangilash sababi, tarmoqqa chiqish va ekranni almashtirish alohida qarorlardir. Bitta signal kesh bilan yakunlanishi mumkin. Bitta yangi jadval ikkala o‘lchamga ta’sir qilishi mumkin.

| Sabab | Aniq mexanizm | Tasdiq |
|---|---|---|
| Vidjet qo‘shilishi va Android davriy signali | `APPWIDGET_UPDATE` kelganda kichik yoki o‘rta provider tegishli `WORKER_SMALL_WIDGET_METADATA` yoki `WORKER_MEDIUM_WIDGET_METADATA` sababini beradi. | XML va DEX. Qo‘shilganda worker ishga tushishi amalda ko‘rildi. |
| Tezkor yangilash | `ou00.a` bir martalik `RefreshWidgetWorker` tuzadi. Ikkala provider ham `OneTimeInstantWidgetRefreshRequest` nomi va `ExistingWorkPolicy.REPLACE` dan foydalanadi. | `classes7.dex`, kichik `onReceive` ichida `005c–007a`, o‘rta `0056–0075`. Ketma-ket kelgan ishlar bir-birini almashtirishi mumkin. |
| Davriy fon ishi | `RefreshWidgetWorkerForegroundStartupTask` vidjet bo‘lsa `RefreshWidgetWork` ni 60 daqiqalik davr, 5 daqiqalik moslashuv oynasi va `NetworkType.CONNECTED` bilan `CANCEL_AND_REENQUEUE` orqali rejalaydi. Vidjet bo‘lmasa, shu nomdagi davriy ishni bekor qiladi. | `fd` 10-variant, `RefreshWidgetWorker.i/j`, `y3x`. 5 daqiqa ishni qachon boshlashdagi moslashuv oynasidir. |
| Ilova old planda | `RefreshWidgetForegroundLifecycleTask` hisob, streak va boshqa oqimlardagi signallarni birlashtiradi. `m10` dan `STARTUP_TASK` bilan `xig0.a` ga chaqiruv bor. | `nu00`, `classes.dex → m10`, `02b2–02b6`. Bir darsga nechta chaqiruv to‘g‘ri kelishi o‘lchanmadi. Fonga o‘tish va ikki dars bo‘yicha kuzatuvlar 13-bo‘limda. |
| Kun almashishi | `RefreshWidgetMidnightHomeLoadedStartupTask` vidjet borligini tekshiradi. Ertangi mahalliy kun boshiga 0–59 daqiqa qo‘shadi. `AlarmManager.setAndAllowWhileIdle` orqali bir martalik `RTC` signali buyuradi. | `x90` 6-variant va `cb00.n(0,60)`. Emulatorda `2026-12-21 00:58` ga yozilgan. |
| Mintaqa o‘zgarishi, APK yangilanishi yoki ichki so‘rov | `TIMEZONE_CHANGED`, `MY_PACKAGE_REPLACED` va `com.duolingo.action.APPWIDGET_UPDATE_REQUESTED` bir martalik workerga boradi. | Manifest va `iwr`. Qurilma vaqti yoki mintaqasi o‘zgartirilmadi. |
| Mukofotlar | `REWARD_ROAD_DAY`, `BOOSTED_ENERGY_REWARD`, `WIDGET_GIFT` uchun jadvalni bekor qilish yoki yangilashga qaytuvchi yo‘llar bor. | `gq10`, `es`, `xcg0`, `xig0.b`. Ushbu uchta mukofot yo‘li sinovdan o‘tkazilmadi. |

**Android cheklovlari.** [Android vidjet yangilash qo‘llanmasi](https://developer.android.com/develop/ui/views/appwidgets/advanced) XMLdagi davriy signal uchun 30 daqiqalik quyi chegarani tushuntiradi. [PeriodicWorkRequest](https://developer.android.com/reference/androidx/work/PeriodicWorkRequest) davriy fon ishining tizim shartlariga bog‘liqligini izohlaydi. [AlarmManager bo‘yicha yo‘riqnoma](https://developer.android.com/develop/background-work/services/alarms/schedule) `setAndAllowWhileIdle` belgilangan vaqtdan kechroq bajarilishi mumkinligini ko‘rsatadi. Shu sababdan 30 va 60 daqiqalik vaqtlarni qo‘shib, kunlik HTTP sonini chiqarish ishonchsiz.

`WidgetUpdateOrigin` da `WORKER_BOOT_COMPLETED`, `NOTIFICATION` va `SDUI` ham bor. Ko‘rilgan uchta vidjet receiverida `BOOT_COMPLETED` filtri topilmadi. Ilovaning boshqa receiverlari va enum nomlaridan qayta yuklanish yoki push vidjetni bevosita yangilashini tasdiqlab bo‘lmaydi.

## 7. Qo‘shish, bosish va o‘chirish

**Launcher orqali.** Pixel Launcher’da Duolingo belgisini bosib turib, `Widgets` menyusi ochildi. Avval 4×2, keyin 2×1 tanlandi. Har ikkisi tizimdagi `Add` tugmasi bilan joylandi. Avval mavjud boshqa vidjet saqlandi.

**Ilova ichidan.** `ydg0.h` kichik vidjet preview’sini tayyorlaydi, `StreakWidgetUpdateInstallPromptTimeWorker` ni ishga qo‘yadi va `requestPinAppWidget` ga `appWidgetPreview` hamda `WIDGET_USER_APPROVED` javob signalini uzatadi. `widget_promo_context` qayerdan kelganini bildirishi mumkin. Bu yordamchi worker o‘rnatish taklifining vaqti bilan ishlaydi. Asosiy kontentni `RefreshWidgetWorker` yangilaydi. Katta vidjet uchun aynan bir xil ilova ichidagi pin yo‘li tasdiqlanmadi.

**O‘rnatish takliflari.** `WidgetPromoContext` da 22 tur bor. Ular orasida onboarding, birinchi uch streak kuni, qayta faollashish, do‘kon, streakni tiklash, energiya, sovrin va app shortcut bor. Xiaomi uchun alohida tushuntirish oynalari va tizimda pin qo‘llanishini tekshirish kodi bor. Ushbu variantlar ayni hisobda qachon ochilishi serverga yoki tajribaga bog‘liq bo‘lishi mumkin.

**Bosish.** Lokal renderer `PendingIntent.getActivity` va `setOnClickPendingIntent` orqali `LaunchActivity` ni chaqiradi. `ENTRY_THROUGH_WIDGET`, `widget_type`, `widget_state`, `widget_asset_id`, `widget_copy_id` va `widget_crack` kabi qo‘shimcha qiymatlar uzatiladi. Kichik yo‘lda tanaffus kunlari kaliti ham bor. `201326592` bayroqlari `FLAG_UPDATE_CURRENT` va `FLAG_IMMUTABLE` ga mos. SDUI rendererida alohida komponent ham bosiladigan bo‘lishi mumkin, so‘rov kodi komponent identifikatori hashidan olinadi.

| `OnTapAction` | Ilovaga uzatiladigan parametrlar | Amaliy tasdiq |
|---|---|---|
| `AppOpen` | Vidjet orqali kirish belgisi va kuzatuv hodisalari | Ikkala karta kurs xaritasini ochdi. Ichki action nomi tarmoqdan o‘qilmadi. |
| `RecommendCourseReonboarding` | Qo‘shimcha `widget_course_id` | APK kodi. Ayni ekranda kuzatilmadi. |
| `GrantWidgetGift` | Qo‘shimcha `widget_grant_gift=true` | APK kodi. Mukofot berilishi shartlari tekshirilmadi. |

**Hodisalar.** `onEnabled`, tasdiqlash signali va `onDeleted` uchun `widget_installed`, `widget_user_approved`, `widget_uninstalled` yo‘llari bor. `onEnabled` providerning birinchi nusxasi faol bo‘lishi bilan bog‘liq. `widget_open` va `widget_medium_open` lokal bosish hodisalari, SDUI esa `onSetTrackingEvents` va bosishdagi `trackingEvents` ni ham qabul qiladi. `widget_timeline_update_requested`, `widget_timeline_updated`, `widget_update_work_info` nomlari mavjud. Hodisaning servergacha yetgani o‘lchanmadi.

**Dalil.** `classes7.dex` providerlar, `classes2.dex → whg0` ichida `002b–00d7`, `nyr.f`, `sdui.c.c`, `LaunchActivity`, `be8.i`, `fcg0` va `classes.dex → kvc0`. [Android AppWidgetProvider hayot sikli](https://developer.android.com/reference/android/appwidget/AppWidgetProvider) receiver chaqiruvlari ma’nosini belgilaydi.

## 8. Nimalar aniq, nimalar ochiq qolmoqda

| Savol | Hukm |
|---|---|
| Server boshqaradigan ko‘rinish ishladimi? | **Ha.** Jurnalda jadval paydo bo‘ldi, ikkala Android daraxtida ham SDUI identifikatorlari bor. |
| Birinchi so‘rov muvaffaqiyatsiz tugaganda foydali ko‘rinish chiqdimi? | **Ha.** 4×2 da taqvim va streak chiqdi. Kod va jurnal 4×2 ko‘rinishini ilova lokal tayyorlaganini ko‘rsatadi. O‘sha qisqa holatning UI daraxti olinmadi. |
| Birinchi xatoga nima sabab bo‘ldi? | **Noma’lum.** Jurnalda xato va kesh yo‘qligi bor. Xato tarmoq, server, sessiya yoki boshqa omildan kelganini ajratib bo‘lmadi. |
| Server qanday rasm va matn tanlaydi? | **Qisman.** Kiruvchi maydonlar va chiquvchi format ma’lum. Segmentlar, tajriba foizlari, kontent ustuvorligi va haqiqiy jadvalning barcha yozuvlari noma’lum. |
| Ekran 30 daqiqada albatta o‘zgaradimi? | **Kafolat yo‘q.** Android signali, lokal variantni ushlab turish muddati va server jadvali alohida ishlaydi. |
| Karta doim darsni ochadimi? | Dastlab ikkala vidjet xaritani ochdi. Keyin fonda qolgan darsga 4×2 orqali kirilganda avvalgi mashq qaytdi. 13-bo‘limga qarang. Boshqa hisob, reklama, maxsus tadbir yoki sovrin uchun boshqacha yo‘l bor. |
| Sovrin, muzlatish yoki tiklash vidjetning o‘zida bajariladimi? | Mukofot va kursga oid parametrlar ilovaga uzatilishi aniq. Aktivatsiya, huquq va muvaffaqiyatli server operatsiyasi bu kuzatuvda tekshirilmadi. |
| Qanday holatlar sinovdan tashqarida? | Uzoq muddat oflayn ishlashi, navbatdagi kuni seriyani uzaytirish, aynan yarim tunda ekrandagi tasvir, mintaqa o‘zgarishi, hisobni almashtirish, chiqish, qayta o‘rnatish, vidjetni o‘chirish, boshqa launcherlar, landshaft va ekranni o‘quvchi xizmat. |

**Muhit cheklovi.** Dastlabki kuzatuvda Android tizim interfeysi vaqtincha javob bermadi va tizim jurnali `Watchdog` qayta ishga tushirishini ko‘rsatdi. Yuk kamaytirilgach launcher tiklandi. Vidjetlar shundan keyin qo‘shildi. Bu uzilishni Duolingo xatosi deb baholash uchun asos yo‘q. O‘lchangan soniyalar bitta emulatorga tegishli.

## 9. Lokal katalogni qayta tekshirish

Jadval `StreakWidgetResources` va `MediumStreakWidgetAsset` konstruktorlaridagi `WidgetState` argumenti bo‘yicha sanaldi. Boshqa nom bilan berilgan o‘zgaruvchilar tegishli enumga qaytarildi. Bir xil kuzatuv nomi bir necha yozuvda uchraydi. Bu yerda yozuvlar soni hisoblangan. Ularning hammasi faol, noyob rasm yoki real server variantlari deb qaralmaydi.

| Holat | 2×1 | 4×2 | Katalogdan misol |
|---|---|---|---|
| `PRE_FIRST_LESSON` | 1 | 1 | `pre_first_lesson` |
| `INACTIVE` | 24 | 16 | `anime_v3`, `chess` |
| `ACTIVE_MIDNIGHT_TO_4PM` | 8 | 8 | `alarm_v3`, `butt_v3` |
| `ACTIVE_4PM_TO_8PM` | 5 | 5 | `bored_v3`, `sweating_v3` |
| `ACTIVE_8PM_TO_10PM` | 5 | 5 | `melting_v3`, `desperate_v3` |
| `ACTIVE_10PM_TO_MIDNIGHT` | 4 | 4 | `chasing_v3`, `terminator_v3` |
| `EXTENDED_BASE` | 4 | 4 | `extended_cute`, `extended_flower` |
| `EXTENDED_NEW_STREAK` | 1 | 1 | `omg` |
| `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | 11 | 11 | `sunrise`, `sleeping_v3` |
| `EXTENDED_UNLOCKABLE_MILESTONES` | 9 | 0 | `besties`, `buff` |
| `MILESTONE` | 3 | 3 | `milestone`, `astro_milestone` |
| `STREAK_FROZEN` | 4 | 4 | `streak_frozen`, `popsicle` |
| `STREAK_REPAIRABLE` | 1 | 1 | `nooo` |
| `LOGGED_OUT` | 1 | 1 | `sleepytime`, `sleeping_v3` |
| `DISCONNECTED` | 2 | 2 | `are_you_there_v3` |
| `RETIRED` | 5 | 11 | `flex_v2`, `boosted_energy` |
| **Jami** | **88** | **77** | `RETIRED` ham kiritilgan. |

Shu kataloglarda `RETIRED` guruhidan tashqarida mos ravishda 83 va 66 yozuv bor. `UnlockableWidgetAsset` da 20 ochiladigan tur uchraydi. Ularni jadvalga yana qo‘shib hisoblash noto‘g‘ri bo‘ladi. Serverdan kelgan tasvir va matnlar ushbu lokal ro‘yxat bilan chegaralanganini tasdiqlovchi dalil yo‘q.

## 10. Tekshiruv manbalari va takrorlash

**Manba papkasi** — `~/Documents/Skydive/Duolingo-APK-after-login/`. `base.apk`, paket `com.duolingo`, `minSdk=32`, `targetSdk=36`. Asosiy APKda 10 ta yuqori darajadagi DEX bor. `split_config.arm64_v8a.apk` va `split_config.xxhdpi.apk` ichida alohida `classes*.dex` yoki nomida `widget` bo‘lgan yozuv topilmadi. Splitlardagi umumiy kutubxona va tasvirlarning bilvosita hissasi tekshirilmadi.

**Asosiy APK SHA-256** — `ec74bcd8ed7904126dda03c9e8760db5b74302401e169d090a97b8dfc810b08d`.

**Usul.** `aapt2` orqali manifest va resurslar, JADX 1.5.7 orqali sinflar, `dexdump -d` bilan barcha 10 ta asosiy DEX ichidagi vidjetga oid chaqiruvlar tekshirildi. To‘liq JADX eksporti taxminan 89 foizda to‘xtatildi. Ayrim coroutine va enumlar to‘liq Java ko‘rinishiga qaytmadi. Shu sabab providerlar, worker, bayroqlar, jadvalni saqlash, tanlash va xato yo‘llarida DEX buyruqlari ham solishtirildi. Qisqa `ydg0`, `nyr` kabi nomlar shu versiyadagi obfuskatsiya natijasidir. `defpackage` JADX ko‘rinishidagi katalog nomi. Keltirilgan DEX ofsetlari metod ichidagi o‘n oltilik manzillar.

| Qayta topiladigan joy | Qaysi dalil uchun |
|---|---|
| `classes7.dex` · `com.duolingo.streak.streakWidget` | Providerlar, pin tasdig‘i va alohida broadcast receiver. |
| `classes2.dex` · `com.duolingo.feature.widget` | `RefreshWidgetWorker`, `WidgetType`, `WidgetUpdateOrigin`. |
| `classes2.dex` · `com.duolingo.feature.widget.sdui` | `WidgetApi`, so‘rov, javob, komponentlar, `b` va `c`. |
| `classes2.dex` · `ydg0`, `nyr`, `ria0`, `whg0`, `xig0`, `op30` | Lokal tanlash, chizish, kesh va ko‘rinishni yangilash. |
| `classes5.dex` · `com.duolingo.core.widget.sdui` | `OnTapAction` va `TrackingEvent`. |
| `classes6.dex` · `com.duolingo.feature.widget` | `WidgetState`, `WidgetTime`, ikkala rasm katalogi, matn turlari, taqvim layoutlari. `sdui.TimelineEntry` va `sp30` ham shu DEXda. |
| `adb shell dumpsys appwidget`, `dumpsys alarm` | Haqiqiy nusxalar, launcher, bir martalik tun signali. |
| `adb shell uiautomator dump /dev/tty`, `dumpsys window` | Ekran komponentlari, bosish nishoni va ochilgan Activity. |
| `logcat` ichidagi `AppWidgetServiceImpl`, `WM-WorkerWrapper`, `Widget SDUI` | O‘rnatish vaqti, ish natijasi, so‘rov xatosi va jadval muddati. |

**20-dekabrdagi dastlabki sinov yakuni.** Pixel Launcher’da 4×2 va 2×1 vidjetlar qoldirildi. Soat 23:29 da `dumpsys appwidget` ikkala nusxa uchun ham `RemoteViews` mavjudligini tasdiqladi. Qo‘shish va ochish hodisalari ilovada qayd etilgan bo‘lishi mumkin. O‘sha bosqichda dars boshlanmadi, sovrin olinmadi, bildirishnoma ruxsati o‘zgartirilmadi. 21-dekabrdagi ikki dars natijasi 13–14-bo‘limlarda. APK va HSK AI loyiha fayllari tahrirlanmadi.

## 11. Nega ilova belgisi va nomi almashdi?

**Skrinshotdagi qizil Duo va ⁉️ belgisi.** Android’da faol komponent `com.duolingo.app.StreakSaverLauncherInterrobang` edi. Duolingo oldindan tayyorlangan ikonka va nom juftligini yoqqan. Belgining o‘zida qizil ko‘zlar chizilgan. `⁉️` esa ikonka ostidagi `Duolingo⁉️` matnining bir qismi. Ikkala o‘zgarishni alohida tekshirish mumkin.

### O‘zgarishni qachon ko‘rdik?

| Vaqt, Asia/Shanghai | Dalil | Nimani bildiradi |
|---|---|---|
| 20-dekabr 23:09:48–51 | WorkManager beshta ikonka vazifasini ishga tushirdi va ular `SUCCESS` bilan tugadi. | Birinchi Duolingo vidjetini 23:11 da qo‘shishdan oldin ham ikonka mexanizmi faol edi. Vazifaning tugashi rasm o‘zgarganini isbotlamaydi. |
| 23:11 | 1-bo‘limdagi ikkinchi va uchinchi tasvirlarda pastda odatiy yashil Duo bor. | O‘sha paytdagi boshlang‘ich holat ko‘rinadi. |
| 23:13:19 | Kichik vidjet orqali ilova ochildi. | Vaqtlar ketma-ketligi ma’lum. Bosish qizil ikonkani bevosita tanlagani tasdiqlanmadi. |
| 23:14:16.257 | Pixel Launcher jurnali `Changing shortcut target due to app component name change` deb yozdi. `com.duolingo.app.LoginActivity` eski nishon sifatida ro‘yxatdan chiqarildi. | Eski komponent almashgani tasdiqlandi. Shu yozuvdan yangi rasmning aniq nomi yoki uni tanlagan sababni chiqarib bo‘lmaydi. APKning `lastUpdateTime` qiymati o‘sha kun 12:34:33 edi. |
| 21-dekabr 00:17–00:20 | Foydalanuvchi skrinshoti, soat 00:18 dagi `cmd package resolve-activity`, `query-activities`, `dumpsys package` va 00:20 dagi emulator ekrani bir-biriga mos. | Yagona faol launcher komponenti `StreakSaverLauncherInterrobang`. Qizil ikonka yarim tundan keyin ham ko‘rindi. Ertalab darsdan keyin yashil belgiga qaytish vaqti 13-bo‘limda. |

**Muhim farq.** 00:17 skrinshot olingan vaqt. Ilova belgisi aynan 00:00 da yoki 00:17 da o‘zgargan degan dalil yo‘q. 23:14 dagi eski komponentning almashuvi bilan 00:18 dagi yangi komponent o‘rtasida yana nechta almashuv bo‘lganini jurnaldan aniqlab bo‘lmadi.

### APK ichida rasm va nom qanday bog‘langan?

| Parametr | Dastlabki belgi | Skrinshotda ko‘ringan belgi |
|---|---|---|
| Manifestdagi `activity-alias` | `app.LoginActivity`, 591-satr | `app.StreakSaverLauncherInterrobang`, 1147-satr |
| Ikonka | `0x7f100000` · `mipmap/ic_launcher` | `0x7f10001a` · `mipmap/ic_launcher_streak_saver` |
| Nom | `0x7f130c5a` · `launcher_activity_name` · Duolingo | `0x7f13067d` · `duolingo_4` · Duolingo⁉️ |
| APKdagi boshlang‘ich holat | Yoqilgan | O‘chirilgan |
| Bosilganda ochiladigan Activity | `com.duolingo.splash.LaunchActivity` | `com.duolingo.splash.LaunchActivity` |

Manifestdagi 218 ta `activity-alias` yozuvidan 215 tasida `MAIN` va `LAUNCHER` bor. Hammasi bitta `LaunchActivity` ga yo‘naltiradi. APKda ulardan bittasi dastlab yoqilgan. 215 ta yozuvda 36 ta turli ikonka resursi va 19 ta turli nom resursi ishlatilgan. Masalan, bitta qizil Duo uchun 11 ta nom varianti e’lon qilingan. Bu raqamlar qaysi variant amalda tanlanishiga javob bermaydi.

`res/mipmap-anydpi-v21/ic_launcher_streak_saver.xml` ikki qavatli `adaptive-icon`. Old qatlam `ic_launcher_streak_saver_foreground` (`0x7f082955`), fon `ic_launcher_streak_saver_lower_horizontal_background` (`0x7f082957`). Skrinshotdagi ikonka uchun zarur grafika APK ichida bor.

`ih1` klassi ikonka turidan komponent nomining bosh qismini, `AppDisplayName` dan oxirgi qismini oladi. `StreakSaverLauncher` va `Interrobang` birlashganda emulatordagi nom hosil bo‘ladi. `rk1.k` Android API 33 dan boshlab `setComponentEnabledSettings` orqali bir necha holatni bitta amalda o‘zgartiradi. Eski yo‘lda `setComponentEnabledSetting` ketma-ket chaqiriladi. Android bu usulni [activity-alias](https://developer.android.com/guide/topics/manifest/activity-alias-element) va [PackageManager](https://developer.android.com/reference/android/content/pm/PackageManager) hujjatlarida tavsiflaydi.

### Qaysi holatda qaysi ikonka tanlanadi?

`sn1.b` hisobni, `UserStreak` modelini, bugungi mashq holatini hamda hozirgi ikonka turini tekshiradi. Bugun streak uzaygan bo‘lsa `pge.a` yo‘liga o‘tadi. Uzaymagan va joriy streak musbat bo‘lsa `ui.a`, qolgan holatlarda `ryl.a` ishlashi mumkin. Streak tarixini qayta tekshirish va 02:00 gacha bo‘lgan davr uchun ham shartlar bor.

| Mahalliy vaqt | Faol streak bugun uzaytirilmagandagi odatiy yo‘l | Keyingi tekshiruv uchun chegara |
|---|---|---|
| 00:00–11:59 | Joriy holatni saqlash yoki ilova fonga o‘tishiga oid variant. Mavsumiy rasm va chaqiruv sababi ham tekshiriladi. | 12:00 |
| 12:00–17:59 | Yengil eslatma, `SUBTLE_PRE_STREAK_SAVER` guruhi. | 18:00 |
| 18:00–20:59 | Kuchliroq eslatma, `PRE_STREAK_SAVER` guruhi. Ayrim variantlar tajriba sozlamasiga bog‘liq. | 21:00 |
| 21:00–23:59 | `STREAK_SAVER` guruhi. Qizil Duo shu guruhga kiradi. | Keyingi kunning birinchi soati |

**Streak 0 bo‘lsa ham qizil Duo chiqishi mumkin.** `ryl.a` ichidagi bir yo‘l `XpSummaries.e` ni chaqiradi. U `streakExtended=true` bo‘lgan eng so‘nggi XP yozuvining UTC sanasi bilan qurilmadagi bugungi sana orasidagi kunlarni hisoblaydi. Natija 1–6 kun bo‘lsa, 21:00 dan oldin kechki tekshiruvni rejalashi, 21:00 dan boshlab esa `STREAK_SAVER` guruhini tanlashi mumkin. Boshqa yo‘llar ham bor. Emulatorda ko‘rilgan 0 kunlik streak va besh kunlik tanaffus shu shartga mos keladi. Vidjetdagi 5 soni aynan shu hisobdan kelganini ham, ikonka aynan shu tarmoqdan tanlanganini ham tasdiqlaydigan jurnal yo‘q.

**Nega har gal bir xil rasm va yozuv chiqmasligi mumkin?** `lh1.c` yettita rasm orasidan vazn asosida tanlaydi. `STREAK_SAVER` dan `STREAK_SAVER_7` gacha tartibdagi vaznlar 43,07%, 21,96%, 20,05%, 3,85%, 3,53%, 3,98% va 3,56%. Skrinshotdagi rasm birinchi variantga mos. Bular koddagi vaznlar. Haqiqiy ko‘rsatish ulushini hisoblash uchun kuzatuvlar yetmaydi.

`lh1.b` Google qurilmalarida hamda qo‘shimcha tekshiruvdan o‘tgan Samsung qurilmalarida nomni ham o‘zgartirishga ruxsat beradi. Shu yo‘lda `AppDisplayName.e` to‘plamidagi ⁉️, 👀, ❓, 🚨, ‼️, ⏰ yoki ⏳ tanlanishi mumkin. Aks holda odatiy nom saqlanadi. `wj1.a` mos guruh allaqachon faol bo‘lsa, rasmni yangidan tanlamasdan keyingi tekshiruvni belgilashga imkon beradi.

### Android qachon qayta tekshiradi?

`sn1.g` vaqtga bog‘liq signalni `AppIconUpdateBroadcastReceiver` ga yo‘naltiradi. 12:00, 18:00 va 21:00 kabi kunduzgi chegara vaqtlariga 30 soniya qo‘shiladi. Kun oxiri uchun keyingi kun boshiga tasodifiy 0–59 daqiqa va 30 soniya qo‘shiladi. Tekshirilgan Play versiyasida `uv3.a=false`, shu sabab kod `setAndAllowWhileIdle` yo‘lidan o‘tadi.

| 21-dekabr uchun reja | Tizim signali | Kimga tegishli |
|---|---|---|
| 00:40:30 | `FLAKY_USER_MIDNIGHT_APP_ICON_UPDATE` · `RTC_WAKEUP` | Ikonka uchun alohida yarim tun tekshiruvi |
| 00:56:30 | `UNEXTENDED_STREAK_APP_ICON_UPDATE` · `RTC_WAKEUP` | Ikonka va streak holatini tekshirish |
| 00:58:00 | `APPWIDGET_UPDATE_REQUESTED` · `RTC` | Bosh ekran vidjeti |

Uchala vaqtni `dumpsys alarm` navbatidan o‘qidim. Har birida `window=+1h`, `repeatInterval=0` bor edi. Keyingi tekshiruvda saqlanib qolgan signal va ishlar 12-bo‘limda keltirildi. Yarim tunda darhol yashil belgiga qaytishi shart emas.

**Boshqa sabablar.** `AppIconUpdateBroadcastReceiver` tizim yuklanganda ham ishga tushishi mumkin. `jo1` ichida `STREAK_SAVER_APP_ICON_UPDATE` va `UNEXTENDED_STREAK_APP_ICON_UPDATE` bir xil `UnextendedStreakAppIconUpdateWorker` yo‘liga boradi. Receiver nomlangan ishlarni `REPLACE` bilan navbatga qo‘yadi. `ed` ichida streak holati o‘zgarganda `sn1.h` ni chaqiruvchi yo‘l bor. `NotificationAppIconUpdateWorker` ham mavjud. Bildirishnoma aynan shu ikonkaga sabab bo‘lgani aniqlanmadi.

**Vidjet bilan bog‘liqligi.** Ikkalasi ham streak va mahalliy vaqtga tayanishi mumkin. Vidjet ko‘rinishini `RemoteViews` yangilaydi. Ilova belgisini `PackageManager` orqali launcher komponentini almashtirish yangilaydi. Ikonka tanlashning ko‘rilgan yo‘lida vidjetning `POST /timeline` javobini o‘qish topilmadi. Hisob, tajriba sozlamalari va boshqa server signallarining bilvosita ta’siri ochiq qoladi.

**Qayta tekshirish uchun.** `classes2.dex` ichida `sn1.b` (016e–01c0), `sn1.g`, `tj1`, `ui.a` (00f9–01e4), `ryl.a` (0298–0302 va 0308–0347), `XpSummaries.e`, `XpSummary.toString`, `lh1.b/c`, `ih1`, `rk1.k` (011d–0194), `jo1` (04e3 va 05e5–05f3) bor. `classes5.dex` ichida `oyl` va `qi`, `classes3.dex` ichida `cb00.m/n`, `classes.dex` ichida `uv3` tekshirildi. JADX `ryl.a` metodini to‘liq tiklamadi. 1–6 kun va 21:00 shartlari DEX buyruqlaridan tekshirildi. Tizim soatini, hisobni, komponentlarni va vidjetlarni qo‘lda o‘zgartirmadim.

## 12. Vidjet va ikonka qanday bog‘langan?

**Ikkalasi ham bugungi mashq holatini bir manbadan oladi.** Duolingo bu holatga qarab vidjetda nima yozishni va ikonka qanday ko‘rinishini alohida tanlaydi. Tekshirilgan APKda ikkala tasvirni bir vaqtda belgilaydigan yagona buyruq topilmadi.

### Dars natijasidan bosh ekrangacha

| Qadam | Vidjet | Ilova ikonkasi |
|---|---|---|
| Ilova faol bo‘lganda | `RefreshWidgetForegroundLifecycleTask` streakdagi o‘zgarishlarni yana olti ma’lumot oqimi bilan birlashtiradi. | `AppIconStreakStateUpdateStartupTask` streakdagi o‘zgarishlarni va sanaga oid boshqa oqimni kuzatadi. |
| Ikkalasi tekshiradigan savol | `UserStreak.e` orqali bugun streak uzayganini, `UserStreak.d` orqali necha kunligini oladi. | Shu `UserStreak.e` orqali bugungi holatni tekshiradi. Keyingi tanlovda `sn1.b` kunlar sonini ham oladi. |
| Qanday yangilaydi | `m10` → `xig0.a` → amaldagi jadval yoki ilovadagi mahalliy ko‘rinish → `RemoteViews`. | `ed` → `STREAK_STATE_CHANGE` → `sn1.h`. Yangi belgi kerak bo‘lsa, `rk1.k` orqali launcher komponenti o‘zgaradi. |
| Kechki vaqt | Mahalliy vidjet uchun 20:00 va 22:00 chegaralari bor. Server boshqaradigan jadvalda `showTimestamp` ishlaydi. | Streakni eslatuvchi guruh uchun 21:00 chegarasi bor. Belgini qayta tanlash holat va boshqa shartlarga bog‘liq. |

Shu sabab 21:15 da qizil ikonka va 20:00–22:00 oralig‘iga mos mahalliy vidjet bir hisobda birga ko‘rinishi mumkin. Bu koddan kelib chiqadigan misol. Aynan shu juftlik ekranda sinovdan o‘tkazilmadi.

**Koddagi umumiy manba.** `classes2.dex` ichida `nu00.runTask` (0231–0240) ham, `ho1.runTask` (031f–032f) ham `a7e0.b()` ni chaqiradi. `e1y` (0348–0374) va `fo1` (001b–003b) shu oqimdan `r6e0.a → UserStreak` ni olib, bir xil `e(b58)` tekshiruviga o‘tadi. `ydg0.d`, `nyr.a` va `sn1.b` da `a7e0.a()` o‘qilishi ham bor. Kichik vidjetning `ydg0.b` yo‘li va ikonkaning `lh1.a` yo‘li XP tarixini `epa.a()` dan oladi. Bu dalillar ikkala ekran uchun serverda bir xil rasm tanlanishini isbotlamaydi.

### Ikki funksiyani bog‘laydigan yana uchta joy

- **Ikonkani bosib turish menyusi.** `rk1.k` (01dc–01e9) ikonka bilan ishlaganidan keyin `n770.b` ni chaqiradi. Bu metod `sgg0.a()` orqali o‘rnatilgan vidjet borligini tekshiradi. Vidjet mavjud bo‘lsa, shu yo‘lda `WidgetShortcutCondition.CONTROL` ga o‘tadi. Aks holda launcher va tajriba shartlariga qarab vidjet qo‘shish yorlig‘i taklif etilishi mumkin. `TAP_TO_ADD` va `AUTO_ADVANCE` variantlari bor. Menyudagi yorliq hamda bosh ekrandagi vidjet turli elementlar.
- **Dars oxiridagi taklif.** `classes2.dex → zeg0.c` (0032–005e) da `WITH_WIDGET_PROMO` va qo‘shimcha shartlar bajarilganda `AppIconQuestRewardWidgetPromo` hosil bo‘ladi. `classes7.dex → x8.a` (03e0 dan boshlab) odatiy yoki Xiaomi uchun oynani tanlaydi. Bu yo‘l shu hisobda amalda ko‘rilmadi.
- **Birgalikda o‘lchash.** `classes.dex → lob0.a` (03bd–0427) kichik va o‘rta vidjet borligini, `is_streak_widget_installed`, `current_app_icon` va `current_app_name_variant` ni birga qayd etadi. Bu ma’lumotlar serverga yetib borgani va u yerda qanday ishlatilgani tekshirilmadi.

### Yarim tundan keyingi haqiqiy ishlar

21-dekabr kuni 03:37 dan boshlab `emulator-5554` dagi Android jurnallarini qayta o‘qidim. Vaqtlar qurilmaning `Asia/Shanghai` mintaqasida.

| 11-bo‘limdagi reja | Keyingi kuzatuv | Dalil chegarasi |
|---|---|---|
| 00:40:30 · ikonkaga oid signal | `FlakyUserAppIconUpdateWorker` 00:44:48 da boshlandi va 00:45:08 da muvaffaqiyatli tugadi. `UnhingedAppIconUpdateWorker` 00:45:25–00:45:33 oralig‘ida ishladi. | Android signallar tarixida `FLAKY_USER_MIDNIGHT_APP_ICON_UPDATE` ni `AppIconUpdateBroadcastReceiver` olgan. Workerning tugashi yangi ikonka chizilganini isbotlamaydi. |
| 00:56:30 · streakga oid ikonka signali | Shu signalga mos alohida bajarilishni saqlangan jurnaldan tasdiqlab bo‘lmadi. | Signal bekor qilingan yoki bajarilgan deb hukm chiqarilmadi. |
| 00:58:00 · vidjet signali | `RefreshWidgetWorker` 01:02:30–01:02:40 oralig‘ida muvaffaqiyatli ishladi. | Android tarixida `APPWIDGET_UPDATE_REQUESTED` ni `StreakWidgetUpdateBroadcastReceiver` olgan. Shu vaqtga yaqin alohida ish qayd etilgan. |
| Davriy vidjet ishi | Bir xil WorkManager ish identifikatori bilan 01:11:45 va 02:11:54 da muvaffaqiyat. 03:12:12 da bekor qilish, 03:12:17 da yana boshlanish va 03:12:28 da muvaffaqiyat. | 01:02 dagi ishning identifikatori boshqa edi. Har bir fon ishi tarmoq so‘roviga yoki rasm almashishiga olib kelganini bilmaymiz. |

03:37 da ikkala vidjet ham o‘rnatilgan edi. 03:37 va 03:40 da launcher hali `StreakSaverLauncherInterrobang` ni qaytardi. O‘sha vaqtda vidjetlar ekranda qaysi rasmni ko‘rsatganini tekshirish uchun ochiq turgan ilovadan chiqmadim.

**Ishonch chegarasi.** Dalillar umumiy streak ma’lumoti, alohida yangilanishlar va qo‘shish takliflari orasidagi bog‘lanishni tasdiqlaydi. Keyingi sinovda dars yakuni va bosh ekranda natija ko‘rilgan vaqtlar qayd etildi. Har bir tasvirning birinchi chizilgan soniyasi, serverdagi tajriba qoidalari va barcha rasm juftliklari ochiq qolmoqda.

## 13. Ikki dars davomida vidjetlar va ikonka qanday o‘zgardi?

**Asosiy natija.** Darsni yarim qoldirib bosh ekranga chiqqanimda avval 4×2, keyin 2×1 vidjet ism bilan qaytishga chaqirdi. Ikonka qizil qoldi. Birinchi dars tugagach ikkala vidjet 1 kunlik seriyani tabrikladi, ikonka yashilga qaytdi. Bu paytda XP olish tugmasi hali bosilmagan edi. Keyingi tekshiruvda ilova nomi ham odatiy «Duolingo» bo‘ldi. Shu kunning ikkinchi darsidan keyin kurs oldinga siljidi, seriya 1 kunligicha qoldi.

21-dekabr 2026, Pixel 8 AVD, `Asia/Shanghai`. Ikkala vidjet bir hisobda, bir ekranda. «Katta» shu yerda `MEDIUM` 4×2 ni anglatadi. Soniyalar Android jurnali yoki kadr olingan vaqtga tegishli. Ekrandagi soat ayrim kadrlarda kechikkan. Rasmda holat ko‘ringan payt bilan birinchi chizilgan payt farq qilishi mumkin.

### Bosh ekran darsga qanday javob berdi?

| Vaziyat | 4×2 vidjet | 2×1 vidjet | Ilova belgisi |
|---|---|---|---|
| 03:42 · darsgacha | Ko‘k fon, yig‘layotgan Duo iltimos qiladi. | Yomg‘ir ostida «6 дней без вас». | Qizil ko‘zli Duo, faol komponent `StreakSaverLauncherInterrobang`. |
| 03:51 · 6 ta to‘g‘ri javobdan keyin Home | Binafsha fon, xavotirli yuz va «Ещё немного, [ism]!». | Birinchi kadrda hali eski yomg‘irli rasm. | Hali qizil. |
| 03:51 · keyingi kadr | Binafsha holat saqlandi. | Endi binafsha fon, «Возвращайтесь, [ism]!». | Hali qizil. |
| 03:59 · birinchi darsdan keyin | «1 день», «Вы вернулись!», 5 kunlik taqvim va ko‘zlarida olov aks etgan Duo. | Olov, 1, shu tabrik va shu hissiyotning ixcham rasmi. | Yashil Duo, `LoginActivity`. |
| 13:31–13:39 · ikkinchi dars va tizim qayta ishga tushganidan keyin | Yana 1 kun, tabrik va taqvim. | 1 va tabrik. | Yashil, ilovalar ro‘yxatida «Duolingo» yozuvi, ⁉️ yo‘q. |

**Sonlar qanday o‘qiladi?** 20-dekabr kuni 5, ertasi tongda 6 kunlik tanaffus yozuvi chiqdi. Hisobda bu paytda seriya 0 edi. 21-dekabrda yangi seriya boshlandi. 4×2 dagi beshta belgi taqvim bilan mos tushdi. 17-dekabr muzlatilgan, 18–20-dekabr bo‘sh, 21-dekabr bajarilgan. Taqvimdagi ko‘k belgi avval ishlatilgan himoyani ifodalaydi. Yangi 2 ta himoya qoldig‘i alohida ma’lumot.

### Dars yarim qolganida

Kichik vidjet orqali kirishda Pixel Launcher vaqtincha javob bermadi. Qayta urinishda 03:44:49 da `LaunchActivity` ochildi. 03:46:59 da seriya 0, himoya 0 edi. 03:47:27 da xitoy tili kursining 2-moduli, 3-bo‘limidagi 3/6 dars boshlandi. Oltinchi to‘g‘ri javobdan so‘ng darsdan chiqish tugmasini bosmay, Android bosh ekraniga o‘tildi.

| Vaqt | Dalil | Talqin |
|---|---|---|
| 03:51:15 → 03:51:17.631 | `WidgetTimelineRequest` ichida `widgetTypes=[SMALL, MEDIUM]`, `currentStreak=null`, `numStreakFreezes=0`, `backgroundedSessionTimestamp=2026-12-20T19:51:15.057470Z`. | UTC vaqt mahalliy 03:51:15 ga mos. Ilova darsning fonga o‘tgan vaqtini ikkala o‘lcham uchun bir so‘rovga kiritdi. |
| 03:51:22.157 | `sameAsBeforeRefresh=false`. Jadval oxiri avvalgidek 22-dekabr 12:00. | Jadvaldagi farqni faqat oxirgi vaqtga qarab bilib bo‘lmaydi. |
| 03:51 · ketma-ket ikki kadr | Birinchi kadrda faqat katta vidjet yangilangan, ikkinchisida ikkala vidjet ham yangi. | Ikkita nusxa orasida ko‘rinadigan farq bo‘ldi. Yangilanish tartibi doim shu bo‘lishini bilmaymiz. |
| 03:51:39.316 → 03:51:51 | Katta vidjet bosilganda `LaunchActivity` qayd etildi. Keyingi ilova kadrida avvalgi `看电视` mashqi, qabul qilingan javob va «6 подряд» turibdi. | 03:51:41 dagi bosh ekran kadri ochilish jarayoniga to‘g‘ri keladi. Mavjud dars o‘sha joyidan davom etdi. Bu natijada Android saqlagan ekran va maxsus yo‘naltirishning hissasini ajratib bo‘lmaydi. |
| 03:51:58.649 → 03:52:03.517 | `sessionState=null`, so‘ng `sameAsBeforeRefresh=false`. | Old planga qaytganda so‘rovdagi fon vaqtining yo‘qolishi kuzatildi. |

**Koddagi shart.** `classes2.dex` ichida `v5z.invokeSuspend` (07db–0812) old plandagi `p950` yoki fondagi `o950` holatini tayyorlaydi. `o950.toString` dagi nomlar `isInProgress` va `backgroundedAtTimestamp`. `nu00.runTask` (0273–0281) shu holat oqimini kuzatadi. `tp00.emit` (07d5–07ed) davom etayotgan fon sessiyasining vaqtini yoki bo‘sh qiymatni uzatadi.

`com.duolingo.feature.widget.sdui.b.a` (0031–0059) `n950.d` ni o‘qiydi. `InBackground`, `isInProgress=true` va vaqt mavjud bo‘lganda `WidgetSessionState` yasaydi. Qolgan yo‘llarda `null` qaytadi. `b.f` (009f–00b6) himoyalar soni va sessiyani oldingi so‘rov bilan solishtiradi. Shu sabab seriya o‘zgarmaganida ham yangi jadval so‘rash uchun sabab bor. Binafsha rang, ism va jumlani server aynan qaysi mezonlar bilan tanlagani ochiq qolmoqda.

### Birinchi dars tugaganda

| Vaqt | Nima o‘zgardi | Nima bilan tekshirildi |
|---|---|---|
| 03:57:53 → 03:58:02.221 | Oxirgi mashqdan davom etilgach, ikkala o‘lcham uchun `currentStreak.length=1`, `lastExtendedDate=2026-12-21`, `numStreakFreezes=0`, `sessionState=null`. | `Widget SDUI` so‘rov yozuvi. Kun hisoblagichi allaqachon 1. |
| 03:58:12 → 03:58:24 | Avval qizil komponent faol. 03:58:21.618 da launcher yangilandi, 03:58:23.034 da avvalgi komponent ro‘yxatdan tushdi. 03:58:24 da Android `com.duolingo/.app.LoginActivity` ni qaytardi. | Pixel Launcher jurnali va `cmd package resolve-activity`. Faol komponent shu 12 soniya oralig‘ida almashdi. Rasm launcherda aynan qaysi soniyada chizilgani o‘lchanmadi. |
| 03:58:24.137 → 03:58:45.943 | `RefreshWidgetWorker` boshlandi. Keyingi so‘rovda seriya 1, himoyalar **2**. Jadval oxiri 22-dekabr 04:00 ko‘rinishida qayd etildi. | Bir kunlik natija va himoyalar soni turli so‘rovlarda yangilandi. |
| 03:58:51–03:58:53 | Jadval so‘rovi xatosi, worker uchun `SUCCESS` va `sameAsBeforeRefresh=true` yozuvlari qayd etildi. | Bitta ish bilan bitta HTTP so‘rovini aniq juftlab bo‘lmadi. O‘sha onda qaysi ko‘rinish ishlagani ochiq. |
| 03:59:28 | Natija sahifasidan Home bosilganda ikkala vidjet tabrikka o‘tgan, ikonka yashil edi. | Birinchi darsning XP tugmasi bosilmagan. Bosh ekrandagi natija shu tugmasiz ko‘rindi. |
| 03:59:29 → 03:59:34 | Android `SessionActivity` javob bermaganini qayd etdi va jarayonni yopdi. | `ANR` va `bg anr` jurnal yozuvlari. Sababini aynan vidjetga bog‘lashga dalil yo‘q. |
| 03:59:50.091 → 03:59:58.402 | Qayta kirishda yana 1 kun va 2 himoya, so‘ng `sameAsBeforeRefresh=false`. | Yangi jadval haqidagi bu yozuv 03:59:28 dagi rasmdan **keyin** kelgan. U oldingi kadrni tushuntirmaydi. |
| 04:01–04:02 | Ilova taqvimida 21-dekabr bajarilgan, yangi seriya uchun 2 ta himoya, maqsad 1/7. Dars kartasi 4/6 bo‘ldi. | Ilova oynalari va bosh ekrandagi saqlangan tabrik. |

### Shu kunning ikkinchi darsi va qayta ishga tushish

04:02:57 da 2×1 orqali `LaunchActivity` ochildi. 04:03:41 da 4/6 dars boshlandi. 04:08:53 dan XP natijasi qayd etildi. 04:09:47 da yakuniy natija ko‘rindi. Shu dars boshlanganidan 04:09:04 gacha saqlangan jurnalda yangi vidjet so‘rovi yoki launcher komponentining yana almashishini topmadim. Ikkinchi darsdan darhol keyingi bosh ekran kadri yo‘q. Oraliqda ikonka yoki rasm qisqa muddatga o‘zgargan bo‘lishi mumkin.

Kompyuter qayta ishga tushgach, avvalgi Pixel 8 emulyatori o‘sha ma’lumotlari bilan qayta ochildi. 13:31:12 da vidjet va ikonka ishlari boshlandi. `UnextendedStreakAppIconUpdateWorker`, `UnhingedAppIconUpdateWorker`, `FlakyUserAppIconUpdateWorker`, `BackgroundedAppIconUpdateWorker` va `ExtendedAppIconUpdateWorker` uchun muvaffaqiyat qayd etildi. `RefreshWidgetWorker` uchun 13:31:12 va 13:31:14 da boshlanish, 13:31:20 da ikkita muvaffaqiyat yozuvi bor. Bu yozuvlar nechta rasm chizilganini yoki qaysi ma’lumot diskdan kelganini bildirmaydi.

| Tekshiruv | Natija |
|---|---|
| 13:31:32 · ilovani qo‘lda ochishdan oldin | Ikkala vidjetda «Вы вернулись!» va 1, ikonka yashil. |
| 13:39:08 → 13:39:19 · 4×2 orqali kirish | `.splash.LaunchActivity` kurs xaritasini ochdi. Yulduzni bosganda 5/6 dars taklif qilindi. Uchinchi dars boshlanmadi. |
| 13:39:25 → 13:39:28 · seriya oynasi | `.streak.drawer.StreakDrawerWrapperActivity`, 1 kun, 2 ta himoya berilgani haqidagi xabar va 21-dekabr belgisi saqlangan. |
| 13:39:37 → 13:39:58 · Android tekshiruvi | 4×2 ID 7, 2×1 ID 8, ikkala `RemoteViews` mavjud. UI daraxtida ikkita `sdui_widget_root`, ikkalasida «Вы вернулись!» matni bor. 4×2 da hafta kunlari va beshta kun belgisi qayd etildi. Raqamlar kadrdan o‘qildi. |
| 13:39:56 → 13:39:58 · ilovalar ro‘yxati | Pixel Launcher yozuvi «Duolingo», yashil belgi. `MAIN/LAUNCHER` uchun `com.duolingo/.app.LoginActivity` faol. Ikkala vidjet ham bosh ekranda qoldirildi. |

**Keyingi yangilanish vaqti.** `dumpsys alarm` ichida bir xil maqsad uchun vaqt turli tekshiruvlarda o‘zgardi. Quyidagi kataklar Android navbatida ko‘ringan mo‘ljal vaqtlaridir. Signallar o‘sha daqiqada bajarilganini tasdiqlamaydi.

| Navbat o‘qilgan holat | `UNEXTENDED_STREAK_APP_ICON_UPDATE` | `APPWIDGET_UPDATE_REQUESTED` |
|---|---|---|
| Birinchi dars oldidan | 21-dekabr 21:00:30 | Bu solishtirish uchun yozib olinmagan. |
| Birinchi natijadan keyin | 22-dekabr 00:11:30 | 22-dekabr 00:28:00 |
| 04:02 atrofida | 22-dekabr 00:50:30 | 22-dekabr 00:53:00 |
| Qayta ishga tushgach, 13:32 | 22-dekabr 00:24:30 | Ushbu filtr natijasida ko‘rinmadi. |
| 13:39:58 · xaritadan qaytgach | 22-dekabr 00:16:30, `RTC_WAKEUP` | 22-dekabr 00:06:00, `RTC` |

Oxirgi ikki signalda ham `window=+1h`, `repeatInterval=0`. Birinchi darsdan keyin `LOST_STREAK_APP_ICON_UPDATE` uchun 21-dekabr 21:00:30 ham bir kuzatuvda qolgan. Navbatdagi yozuvning o‘zi foydalanuvchining seriyasi uzilganini yoki kechqurun qizil ikonka albatta chiqishini anglatmaydi.

### Darsga bog‘liq yana qanday ikonkalar bor?

**Emulatorda ko‘rildi.** Yarim qolgan darsda vidjetlar binafsha tusga kirganda ikonka qizil edi. Dars yakunlangach odatiy yashil belgi qaytdi. Quyidagi ikki maxsus variant APKda mavjud. Ushbu sinovda ular ekranda qayd etilmadi.

| Imkoniyat | Koddagi tanlov | Manifest va resurs |
|---|---|---|
| `BACKGROUNDED` | `ui.a` (00f9–0148) dagi ertalabki yo‘lda 12:00 chegarasi, mavsumiy ikonka va `STREAK_STATE_CHANGE` sababi tekshiriladi. `ryl.a` (05d6–0626) da ham shunga o‘xshash yo‘l bor. `tj1.j` da `BACKGROUNDED_APP_ICON_RESET` rejalash uchun tayyorlangan. Oddiy Home harakati bu belgini kafolatlamaydi. | `BackgroundedLauncher`, manifest 3352, `0x7f100021` → `mipmap/ic_launcher_unhinged_cry`. |
| `EXTENDED` | `sn1.b` (016e–018d) bugungi seriya uzaygan bo‘lsa `pge.a` ga o‘tadi. Tanlovda avvalgi holat, mavsumiy belgi, saqlangan sana va muddat, tajriba varianti qatnashishi mumkin. | `ExtendedLauncher`, manifest 3381, `0x7f100002` → `mipmap/ic_launcher_extended`. |

Ikkala `activity-alias` ham dastlab o‘chirilgan, `LaunchActivity` ga olib boradi. `classes2.dex → AppIconType` (0462–0488) va `aapt2 dump resources` orqali komponent va rasm mosligi tekshirildi.

**Vaqtinchalik tabrik belgisi.** `bk1.d` da `reng_android_extended_app_icon_v2` tajribasi mavjud. `classes5.dex → mge` va `classes2.dex → pge.a` (00e6–0154) dagi moslikka ko‘ra `CONTROL` zaxira ikonkaga qaytish qarorini beradi. `ONE_HOUR` 1 soat va `TWO_HOURS` 2 soat bilan `pge.c` ni chaqiradi. Usul joriy vaqtga muddatni qo‘shadi, saqlash yo‘lini chaqiradi va `AppIconType.EXTENDED` ni ko‘rsatish qarorini tuzadi. `pge.b` muddat keyingi mahalliy kun boshlanishidan oldin tugasa `EXTENDED_STREAK_APP_ICON_UPDATE` uchun qolgan vaqtni hisoblaydi. Aks holda shu yordamchi alohida signal qaytarmaydi.

`xj1.toString` da `ResetToFallbackAndSetAlarm`, `zj1.toString` da `ShowAndSetAlarm` yozuvi bor. `sn1.h` (0087–00e2) qarorni qo‘llash va kelgusi tekshiruvlarni ajratadi. Bizda yashil belgi qaytganidan hisob `CONTROL` guruhiga tushgan degan xulosa chiqarib bo‘lmaydi.

### HSK AI uchun keyingi ishga eslatma

**Taklif.** HSK AI o‘z pandasi bilan shu uch vaziyatni alohida ifodalashi mumkin. Tanaffusda o‘quvchini eslash, tugamagan darsda uni aynan qolgan mashqiga qaytarish, bugungi birinchi dars bajarilganda tabriklash. Kunlik natija, mahalliy sana va faol dars holati ikkala vidjet hamda ikonka uchun umumiy bo‘lsin. Kichik vidjetda bitta qisqa xabar, kattasida xabar va taqvim, ikonkada uzoqdan ajraladigan yuz ifodasi yetarli. Bular HSK AI uchun takliflar. Amaldagi arxitektura bilan taqqoslash va kod yozish keyingi ishga qoldirildi.

**Tekshiruv mezonlari.** Bitta kunda ikkinchi dars kursni oldinga olib o‘tishi, kunlik seriya esa bir marta oshishi kerak. Dars saqlangach, tabrik natija oynasidagi tugmaga bog‘lanmasin. Himoyalar soni kechroq kelsa yoki eski so‘rov javobi keyinroq qaytsa, tabrik eski eslatmaga qaytmasin. Jarayon yopilib qayta ochilganda sana va hisob tekshirilsin. Bu mezonlar kelgusi HSK AI sinovi uchun tavsiya.

**Kelgusi sinov uchun.** Bosh ekranda ikkala o‘lcham va ikonka bir kadrda turishi kerak. Bir vaqtda dars holati, seriya va sana, himoya qoldig‘i, jadval o‘zgarishi, faol launcher komponenti va keyingi signal alohida qayd etilsin. Keyingi tabiiy kunning birinchi darsi, dars qilinmagan kecha, avtomatik himoya sarfi, internet uzilib qaytishi va uzoq vaqt fonda qolgan darsni davom ettirish hali ochiq. Qurilma soati va komponentlar qo‘lda o‘zgartirilmadi. Ikkala dars bitta hisobda bajarildi.

**Dalil sifati.** 03:42–04:09 dagi vaqtinchalik asl fayllar kompyuter qayta ishga tushganda yo‘qolgan. Rasmli hisobotga shu suhbatda saqlangan 396×880 o‘lchamli haqiqiy kadrlar va qayta tekshiruv tasvirlari kiritildi. Vaqtli qaydlar kuzatuv paytida o‘qilgan jurnal va ekranlardan jamlandi. Shaxsiy murojaat tushgan ikki mahalliy rasmda profil ismi ko‘rinadi. Ulashishda buni hisobga olish kerak.

## 14. Keyingi ish uchun dars ichidagi kuzatuvlar

**Alohida qayd.** Bu misollar dars paytidagi rag‘batlantirishga tegishli. Ularning vidjet matnini yoki ikonka tanlovini bevosita boshqarganiga dalil topilmadi. HSK AI uchun ularni ko‘rib chiqish vidjet va dinamik ikonka ustidagi ishdan keyinga qoldirildi.

| Holat | Ekranda nima ko‘rindi | Talqin chegarasi |
|---|---|---|
| Birinchi dars, 3/6 | 16 ta ketma-ket to‘g‘ri javob, 100%, 3:57, **32 XP**. Duo medal bilan tabrikladi. | Yakuniy kadr va `totalXp=32` mos. Animatsiya oralig‘idagi 40 yakuniy natija hisoblanmaydi. |
| Ikkinchi dars boshida, 4/6 | 04:04:09 da «17 подряд». | 16 dan 17 ga davom etgan javoblar seriyasi. Kunlik seriya 1 edi. |
| 04:04:47 · yangi so‘zlar | **Duo bugun 10 ta yangi so‘z o‘rganilganini aytdi.** «Супер! Сегодня вы выучили 10 новых слов!» Matnda 10 yangi so‘z rang bilan ajratilgan, Duo chapdan ko‘rinadi. | Dars ichidagi alohida tabrik. Qaysi so‘zlar sanalgani, hisoblash algoritmi va keyingi chegaralar ma’lum emas. |
| Ikkinchi dars yakuni | «Вы же не человек, да?», 0 xato, **32 XP**, ×32, 5:09. | ×32 javoblar ketma-ketligi. XP ko‘paytirgichi jurnalda 1. |
| Kunlik vazifalar | 04:01:54 dagi kadrda seriyani boshlash va xatosiz dars vazifalari 0/1 turibdi. | Shu vaqtda seriya sahifasi va vidjetda 1 kun bor edi. Sinxronlash kechikishi, aloqa yoki vazifa shartlaridan qaysi biri sabab bo‘lgani aniqlanmadi. |

**XP va dars davomiyligi.** Har ikkala dars kartasida +25, natijada 32 XP, jurnalda `bonusXP=7`, `xpMultiplier=1`. Ikki natija yig‘indisi 64 XP. Hisobning serverdagi umumiy XP balansi mustaqil solishtirilmadi. 3:57 va 5:09 ilova ko‘rsatgan davomiylik. Har ikki darsda talaffuz mashqi ilovadagi «Не могу говорить» orqali o‘tkazildi.

**Tekshirilmagan oynalar.** Birinchi natijadan bosh ekranga chiqqach Android ilova javob bermaganini qayd etdi va uni yopdi. Ikkinchi natija bilan keyingi tekshiruv orasida kompyuter qayta ishga tushdi. XP tugmasidan keyingi tabriklar, birinchi kun uchun taklif va sovrinlar ketma-ketligi tasdiqlanmadi. Kursning 3/6 → 4/6 → 5/6 o‘tishi uchta alohida xarita kadrida tasdiqlandi.

## 15. Olti ssenariy bo‘yicha yangi sinovlar

**Bitta holat, uch xil ko‘rinish.** Dars yakunida ilova «2 kun» deb tabrikladi. Bir necha soniyadan keyin bosh ekranda ikonka odatdagi yashil rangga qaytgan, ikkala vidjet esa hali «1 kun» deb ogohlantirayotgan edi. Dars natijasi, qaysi ikonka faolligi va vidjet raqamini alohida tekshirish zarur.

Bu yerda va keyingi bo‘limlarda vaqt Asia/Shanghai bo‘yicha. Asosiy kun 21-dekabr 2026. Pixel 8 emulyatorida Android soati surildi. Kompyuter va xizmat soati o‘zgartirilmadi. 22-dekabrdan boshlab sanalar sun’iy. Bir hisob, bir versiya, ikkala o‘lcham yonma-yon. Rasmlar ichida profil ismi uchraydi. Hisobot shaxsiy tahlil uchun.

**Dalilni o‘qish.** Telefon kadrlari haqiqiy ekranlar. `REQ` vidjet jadvali uchun klient yuborayotgan qiymatni, `Timeline` kesh va yangilash natijasini, `resolve-activity` Android tanlagan ishga tushirish komponentini bildiradi. Bularning birortasi hisobdagi yakuniy server yozuvini yolg‘iz tasdiqlamaydi. Katalogda esa APK resurslarining alohida statik tasvirlari berilgan.

### 1 · Internet uzilganda va qaytganda

- [21-dekabr · boshlanish](Duolingo-Android-Widget-6.109.5.html#cap-atStart) · 1 kun. Ikkala o‘lcham qaytishni tabriklaydi. Oddiy yashil belgi.
- [13:58 · kichik vidjetdan](Duolingo-Android-Widget-6.109.5.html#cap-offOpen) · Wi-Fi va mobil aloqa o‘chirilgach, xarita 5/6 holatida ochildi. «Вы вне сети» tasmasi chiqdi.
- [13:58 · bosh ekranga qaytish](Duolingo-Android-Widget-6.109.5.html#cap-offHome) · Avvalgi kun va tabrik saqlandi.

- [23:56 · internet yo‘q](Duolingo-Android-Widget-6.109.5.html#cap-night21) · Yarim tun oldidagi taqqoslash kadri.
- [00:00:02 · yangi kun](Duolingo-Android-Widget-6.109.5.html#cap-zero22) · Status satri almashgan. Launcher sanasi va vidjetlar hali eski.
- [01:26 · internetsiz](Duolingo-Android-Widget-6.109.5.html#cap-offline22) · 4×2 ichma-ich ikki Duo. 2×1 pushti fonda juft Duo. Bugun darsga taklif bor.

`RefreshWidgetWorker` 01:26:00.497 da boshlanib, 01:26:01.073 da muvaffaqiyat bilan tugagan. Ekran o‘zgargani tarmoqsiz ham qayta chizish mumkinligini ko‘rsatadi. Faqat shu jurnal bilan qaysi piksel avval saqlangan jadvaldan yoki lokal qoidalardan kelganini ajratib bo‘lmaydi.

- [07:45 · tegishdan oldin](Duolingo-Android-Widget-6.109.5.html#cap-morn22) · 01:26 dagi juftlik hanuz turibdi.
- [07:45 · katta vidjetdan](Duolingo-Android-Widget-6.109.5.html#cap-open22off) · 5/6 xaritasi, aloqa yo‘qligi haqidagi tasma saqlangan.
- [07:45 · qaytgach](Duolingo-Android-Widget-6.109.5.html#cap-afterOff22) · 4×2 pastdan mo‘ralagan Duo. 2×1 manzara fonidagi portret. Raqam ikkala joyda ham 1.

- [07:45:46 · aloqa qaytdi](Duolingo-Android-Widget-6.109.5.html#cap-on22) · Ikkala kartada `Loading…`. Kattasida yig‘layotgan Duo, kichigida raqs. Ikonkada nam ko‘zlar.
- [07:45:53 · ikonka orqali](Duolingo-Android-Widget-6.109.5.html#cap-onlineOpen) · Xarita ochildi. Aloqa tasmasi dastlab saqlandi.
- [07:46:01 · kutgach](Duolingo-Android-Widget-6.109.5.html#cap-onlineStable) · Tasma ketdi. Xarita ochiq, olov kulrang.

Tarmoq holati bilan kontent tayyorligi boshqa-boshqa vaqtda yangilandi. 07:45:47 atrofida jadval so‘rovi xato qaytardi, ishchi vazifa esa yakunlandi. `BackgroundedLauncherBrokenHeart` ayni vaqtda faol edi. Uning bevosita sababi internet uzilishi ekanini isbotlaydigan dalil yo‘q.

### 2 · Dars qilmasdan kun o‘tganda

Quyidagi kuzatuvda dars 22:37 gacha boshlanmadi. Soat oraliqlar bo‘yicha surildi, har safar bosh ekran saqlandi va ilovaga kirib chiqildi. Shuning uchun bu kadrlar kun bo‘yi telefonga tegilmagandagi tabiiy almashish tezligini o‘lchamaydi. Bir xil raqam saqlanganda ham yuz, fon va murojaat o‘zgaradi.

- [07:46 · yengil taklif](Duolingo-Android-Widget-6.109.5.html#cap-save07) · Katta kartada ko‘tarilgan ko‘zlar, kichigida portret. Ikonka ko‘zlari yoshlangan.
- [13:15 · kutish](Duolingo-Android-Widget-6.109.5.html#cap-noonAfter) · Ikkalasida ham yon tomonga qaragan Duo. Ikonkada bitta qosh ko‘tarildi.
- [16:10 · shaxsiy murojaat](Duolingo-Android-Widget-6.109.5.html#cap-pmAfter) · Katta kartada charchagan ko‘zlar va ism, kichigida «Duo ждёт!». Olovda qizil ogohlantirish. Ikonka o‘sha.

- [19:15 · shoshirish](Duolingo-Android-Widget-6.109.5.html#cap-eveAfter) · Katta kartada yerga yoyilgan Duo, kichigida sabrsizlik. Ikonkada yonoqlar shishgan.
- [20:25 · vaqt oz](Duolingo-Android-Widget-6.109.5.html#cap-darkAfter) · Fon qizilga o‘tdi. Kattasida qo‘llarini chalishtirgan Duo, kichigida erib tushgan. Ikonka hanuz yashil.
- [21:40 · jiddiy xavf](Duolingo-Android-Widget-6.109.5.html#cap-redAfter) · Katta kartada yuzi to‘lqinlangan Duo. Kichigida yiqilgan Duo. «Последний шанс!» Ikonka qizil.

- [22:37 · kirishdan avval](Duolingo-Android-Widget-6.109.5.html#cap-lateBefore) · Avvalgi qizil kartalar hali ko‘rindi.
- [22:37 · qaytgandan so‘ng](Duolingo-Android-Widget-6.109.5.html#cap-lateAfter) · Binafsha alangali ko‘zlar. Kattasida ism, kichigida «Не забывайте обо мне...». Pastki tavsiyalar qatori ham almashgan.
- [22:37 · ilovalar ro‘yxati](Duolingo-Android-Widget-6.109.5.html#cap-drawer22) · Qizil yuz va `Duolingo👀` shu joyda aniq tasdiqlandi.

| Vaqt | Android tanlagan komponent | Nimani ajratdik |
|---|---|---|
| 07:46 | `BackgroundedLauncherBrokenHeart` | U ikkala vidjet ko‘rinishidan mustaqil saqlangan. |
| 13:15 va 16:10 | `PreStreakSaver3Launcher` | Vidjet rang va matnini almashtirdi. Ikonka bir xil. |
| 19:15 va 20:25 | `PreStreakSaver9Launcher` | Vidjet 20:00 guruhiga o‘tdi. Ikonka o‘sha variantda. |
| 21:40 va 22:37 | `StreakSaverLauncher2Eyes` | Bitta belgi, ikki xil vidjet guruhi. Dastlabki `Duolingo⁉️` bilan bir oilada boshqa nom. |

**Ilovaga qaytish.** Kunduz va kechqurun `LaunchActivity` qayd qilindi. Tugallanmagan sessiya bo‘lmaganda dars xaritasi ko‘rindi. Kun kechikkani uchun alohida jazo oynasi kuzatilmadi. Binafsha karta va qizil ikonka bir paytda turishi mumkin. Launcher tavsiya qatorida boshqa ilova chiqsa, Duolingo belgisi yo‘qolgan degan xulosa chiqarib bo‘lmaydi.

- [13:15 · xarita](Duolingo-Android-Widget-6.109.5.html#cap-noonOpen) · Dars tugallanmagan paytdagi ichki holat.
- [19:15 · xarita](Duolingo-Android-Widget-6.109.5.html#cap-eveOpen) · Tashqi ko‘rinish o‘zgargan paytda ilova ichidagi holat.
- [22:37 · qizil ikonkadan](Duolingo-Android-Widget-6.109.5.html#cap-byDrawer) · 5/6 xarita ochildi. Olovdagi qizil ogohlantirish ko‘rinadi.

## 16. Darsni davom ettirish va 1 → 2 kun

### 3 · Dars ichida bosh ekranga chiqish

- [5/6 · 39 ta to‘g‘ri javob](Duolingo-Android-Widget-6.109.5.html#cap-l207ok) · Mashq tasdiqlangan, keyingi savolga hali o‘tilmagan.
- [22:38 · dars fonda](Duolingo-Android-Widget-6.109.5.html#cap-lateBreak) · Ikkala vidjetda ham binafsha olov saqlandi.
- [2×1 orqali qaytish](Duolingo-Android-Widget-6.109.5.html#cap-lateResume) · Oldingi javob va 39 ta ketma-ket to‘g‘ri javob joyida. Yangi dars boshlanmadi.

22:38:44.515 dagi so‘rovda `backgroundedSessionTimestamp=2026-12-22T14:38:44.423846Z` bor. 22:38:45.361 da `sameAsBeforeRefresh=false`. Jadval tarkibidagi farq shu zahoti boshqa yuz chiqishini talab qilmaydi. Bu misolda darsni aynan qolgan joyidan ochgan omil saqlangan Android vazifasi yoki Duolingo sessiyasidan qaysi biri ekani ajratilmadi.

### Natija va uch xil ekran

- [22:41:17 · natija](Duolingo-Android-Widget-6.109.5.html#cap-l2end) · Sariq qalpoqli Duo olov bilan yuqoriga uchmoqda. 32 XP, ×48, 3:08. `bonusXP=7`, `xpMultiplier=1.0`.
- [Xitoy tili · 10,6](Duolingo-Android-Widget-6.109.5.html#cap-score2) · Kurs ballari uchun alohida oraliq ekran.
- [22:41:33 · «2 дня в ударе»](Duolingo-Android-Widget-6.109.5.html#cap-streak2) · Duo ko‘z qisib, ikki belgi qo‘yilgan varaqni ko‘rsatdi. Dushanba va seshanba to‘q sariq.

- [22:41:49 · Home](Duolingo-Android-Widget-6.109.5.html#cap-day2Home) · Belgi yashil. Katta va kichik vidjet 1 kun, ogohlantirish va binafsha Duo bilan qolgan.
- [4×2 orqali qaytish](Duolingo-Android-Widget-6.109.5.html#cap-day2Back) · Xarita o‘rniga hali tugamagan reklama ko‘rindi.
- [22:44 · ilova taqvimi](Duolingo-Android-Widget-6.109.5.html#cap-cal22) · 1 kun. 22-dekabr belgilanmagan, vaqt tugashiga bir soat qolgan.

| 22-dekabr | Jurnalda | Mazmuni |
|---|---|---|
| 22:41:13.528 | `length=2`, `lastExtendedDate=2026-12-22` | Dars tugagach vidjet so‘roviga yangi kun kirdi. |
| 22:41:14–17 | `RefreshWidgetWorker`, launcher hodisasi, 17.211 da yana `length=2` | Ikkala yangilash yo‘li darsga javob berdi. |
| 22:41:20.366 | `length=1`, `lastExtendedDate=2026-12-21` | Birinchi 2 so‘rovidan 6,838 soniya keyin joriy qiymat qaytdi. |
| 22:41:21.207–21.681 | `lastEntryEnd` 23-dekabr 00:00 dan 22-dekabr 04:00 ga o‘zgardi. Yana `length=1`. | Kesh chegarasi ham o‘zgargan. Tabrik ekranida 2 keyinroq ham ko‘rindi. |

**Ikki kunlik tabrik tasdiqlandi.** Ikki kunlik seriyaning hisobda mustahkam saqlangani tasdiqlanmadi. Vaqtni o‘zgartirish mahalliy reaksiyalarni tezlashtiradi. Xizmatdagi haqiqiy kunni tezlashtirish bu tajribada isbotlanmadi.

## 17. Nima uchun 7 kunlik Super taklifi chiqdi?

**Oyna dars tugashi bilan navbatga kiritilgan.** Ikki kunlik tabrik undan avval ko‘rindi. Tekshirilgan yo‘lda reklama turi va obuna ma’lumotlarining tayyorligi keyingi ekran qo‘shilishiga ta’sir qiladi. Aynan 7 kun berilishi uchun hisobga qaysi taklif mos kelishi ham ahamiyatli. «2 kun», 32 XP, xatosiz dars yoki vidjetdan kirish majburiy shart ekani aniqlanmadi.

- [Tabrikdan keyin · video](Duolingo-Android-Widget-6.109.5.html#cap-afterStreak2) · Super uchun videolavha. Orqada xarid jarayoni ochilgan.
- [22:42:13 · bepul hafta](Duolingo-Android-Widget-6.109.5.html#cap-afterPromo) · Qo‘ng‘iroqli Duo eslatishga va’da beradi. Ekranda 7 kun, 0,00 $ va 29-dekabrgacha deb yozilgan.
- [«Пропустить бесплатную неделю»](Duolingo-Android-Widget-6.109.5.html#cap-afterSkip) · Taklif o‘tkazib yuborildi. Keyingi sovrin oynasi ko‘rindi.

**Vaqt dalili.** 22:41:16.823 da `Ad screen selected is: interstitial_ad`. 22:41:19.058 da `Initializing session end screens` quyidagi navbatni chiqardi. 22:41:38.618 da `PlusPurchaseFlowActivity`, 19 millisoniyadan so‘ng `PlusPromoVideoActivity` ochildi. Foydalanuvchi oldin videoni ko‘rgan. Dastur ikkala oynani bundan avval rejalashtirgan.

`SESSION_COMPLETE → SCORE_PROGRESS_TOUCH_POINT → STREAK_EXTENDED → PLUS_PROMO_INTERSTITIAL → PLUS_PROMO_CAROUSEL → POKEMON_PROGRESS → PROGRESS_MILESTONE_CALLOUT → CALENDAR_EVENT_PROMOTION → LEADERBOARD_PROMOTED_LAST_CONTEST`

### Kodda qaysi qaror qayerda qabul qilinadi?

| Bosqich | APK 6.109.5 dalili | Xulosa chegarasi |
|---|---|---|
| Reklama turi | `classes5.dex · uf7.invokeSuspend` 010a–017d. `plusPromoInterstitialScreens` yo‘liga `nativeAdLoaded`, `isEligibleForDoubleAds`, `isTrialUser`, `subscriptionsReady` oqimlari uzatiladi. | To‘rttala qiymat bir vaqtda rost bo‘lishi shart degan xulosa chiqmaydi. Avval qaysi reklama tanlangani muhim. |
| Videodan keyingi ekran | `w850.invoke` 0030 va `invokeSuspend` 001e–00d5. `.i` dan olingan 4-qiymat `subscriptionsReady`. DET va ayrim maxsus promolarda boshqa tarmoq bor. Oddiy yo‘lda 009c da tayyor bo‘lmasa qo‘shimcha xarid oynasi qo‘shilmaydi. 00a0 da `PostVideoPlusPurchase` yaratiladi, 00ce–00d0 da video indeksidan keyin joylanadi. | `INTERSTITIAL_PLUS_VIDEO` va `INTERSTITIAL_MAX_VIDEO` farqlanadi. Shu tekshiruvda 2 kun yoki aniq XP soniga solishtirish ko‘rinmaydi. |
| Oyna turi va ochish | `classes2.dex · AppSessionEndScreenData$PlusPurchase.getType` 0015 da odatiy `PLUS_PROMO_CAROUSEL`. `yvx.a` 0021–003c da `plus_promo_video_launch`. `classes6.dex · i4r.S` da `video`, `type`, `decision_id`, `ad_decision_data` va `show_purchase_flow_after`. | Qaysi ekran ochilishi va qaysi narx ko‘rsatilishi alohida qarorlar. Video oxirigacha ko‘rilishi barcha holatlarda majburiyligi aniqlanmadi. |
| Bepul sinovga moslik | `classes6.dex · ycb0.toString` 0004–0022 da `FreeTrialEligibility`. `.a` oddiy bepul sinov, `.b` Lite, `.c` Lite foydalanuvchisi, `.d` pulli sinov, `.e` birinchi yil chegirmasi. `mdb0.invoke` 001a–001c da model yaratiladi. `idb0.toString` va `heb0.invokeSuspend` 0049–006b obuna ma’lumotini narx va moslik bilan bog‘laydi. | Obuna ma’lumotlari tayyor bo‘lishi o‘z-o‘zidan bepul hafta kafolati bermaydi. Shu kadrda hisob uchun aynan 7 kun yozilgan. |

**Tayyorlik qiymati nimani bildiradi?** `classes5.dex · uf7.invokeSuspend` 014c–0157 dan `classes2.dex · sya0.a` ga o‘tiladi. `sya0.<init>` 00b3–00bc, `iya0.invoke` 005d–0071 va `zxa0.invoke` 04ec–0505 ushbu Play versiyasida `gya0` ni rost, `eya0` va `fya0` ni yolg‘on qiladi. `classes5.dex · gya0.toString` da `Ready(catalog=…, productDetails=…)` yozuvi bor. Demak bu qiymat tariflar katalogi holatini ifodalaydi. Hisobning sinovga mosligi keyingi alohida qiymat.

### Bu hisobga bepul sinov mosligini qanday tekshiradi?

**Play uchun yig‘ilgan ushbu APKda yana uchta tekshiruv bor.** Birinchi bosqichda `PromoType.NEW_YEARS` kelganida oddiy bepul sinov oqimi `false` beradi. Bu dekabr oyida hamma uchun sinov o‘chadi degani emas. Shart promo turiga bog‘liq. Boshqa holatdagi odatiy tarmoq quyidagicha.

1. Joriy takliflar ro‘yxati tuziladi. Oila aksiyasi bo‘lsa tarkibdagi bir pozitsiya chiqariladi. Hech bo‘lmasa bitta taklifda `freeTrialPeriod` to‘g‘ri o‘qilishi va nolga teng bo‘lmasligi kerak.
2. Shu to‘plamdagi mahsulot identifikatorlari klientga kelgan Play `Purchase.getProducts()` ro‘yxatlari bilan solishtiriladi. Birorta mos mahsulot topilsa, bu tarmoqda oddiy bepul sinov mosligi rad etiladi. Bu ro‘yxat foydalanuvchining butun umr xarid tarixini qamrab olishi isbotlanmadi. Avval boshqa tarifni sinagan har kimga albatta rad javobi chiqadi deb bo‘lmaydi.
3. Odatdagi holatda ikkala tekshiruv o‘tsa moslik rost bo‘ladi. Test sozlamasi uchun alohida istisnolar bor. Ular o‘zgartirilmadi. Moslik rost bo‘lishi reklama aynan shu darsdan keyin tanlanishini kafolatlamaydi.

**DEX bo‘yicha qayta tekshirish.** `classes1.dex · uv3.<init>` 0003–0013 da `.d=false`. `classes2.dex · ieb0.<init>` 027a–0295 → `c3b0.b` (`.j`) → `z2b0.invoke` 009d–00af → `kpz.invokeSuspend` 0256–02ba, 25-tarmoq. `fh60.invokeSuspend` 003c–0045 ro‘yxatni uzatadi. `bpa.invokeSuspend` 000c–0119, 4-tarmoqda 005e da muddat, 0084 da mahsulot ID, 00c2 va 00e8 da xarid mahsulotlari, 00f5–0101 da ikki natija birlashtiriladi. `classes4.dex · ndc.h/i/e` va `ndc.toString` qiymat ma’nosini ko‘rsatadi. `classes6.dex · mdb0.invoke` da birinchi boolean `isFreeTrialAvailable` ga o‘tadi. Obfuskatsiya sabab nomlar shu APK versiyasiga xos.

**Amaliy farq.** 1) Videodan so‘ng obuna kartasi qo‘shiladimi, 2) bu hisob bepul sinovga mosmi, 3) muddat aynan 7 kunmi, 4) tugash sanasi yoziladimi — bular to‘rt xil tekshiruv. Biz ko‘rgan ekran to‘rttalasiga ham mos. Hisobning xususiy xarid ma’lumotlari olinmadi.

### Aynan «7 kun», tugash sanasi va tugma matni

**Ekran tanlovi aniqlandi.** `classes2.dex · ieb0.p` 003d–004a odatiy yo‘lda `PlusFlowPersistedTracking.b() == INTERSTITIAL_PLUS_VIDEO` bo‘lsa `keb0.d` ni qaytaradi. `classes6.dex · keb0.<clinit>` 0004 da uning nomi `single_card_flow_free_trial_intro`. Shu usul avval qayta obuna, `SHERPA_DUO_HOOK`, ro‘yxatdan o‘tish va Super Lite yo‘llarini ajratadi. Ushbu mexanizm ko‘rilgan video va bir kartali taklif ketma-ketligiga mos keladi.

| Kadrdagi belgi | Funksiya va shart |
|---|---|
| 7 kunlik muddat | `classes4.dex · ndc.toString` 0017–001b da `Subscription.freeTrialPeriod`, `ndc.i` 0001–000e da `Period.parse`. `classes6.dex · heb0.invokeSuspend` 00bc–00ee kontekstga mos tarifni tanlaydi, `getDays()` ni oladi. 00ee–00fc da pulli sinov qiymati ustun, oddiy muddat bo‘lmasa ekran hisobida 7 zaxira qiymati ham bor. Zaxira soni o‘zicha bepul obuna bermaydi. |
| «Пропустить бесплатную неделю» | `heb0` 060e–064c. Tanlangan tarifdan o‘qilgan muddat 7 bo‘lsa `0x7f131427 · skip_my_free_week`, 30 bo‘lsa `0x7f131426 · skip_my_free_month`. Maxsus matn uchun `keb0`, `isFreeTrialAvailable=true`, `isLiteUser=false`, `paidTrial=null` va mos o‘qilgan muddat zarur. Boshqa tarmoqlarda `skip_free_trial` yoki `no_thanks_11` bor. Bu tekshiruvga 7 zaxira qiymati emas, tarifdan o‘qilgan qiymat kiradi. |
| «Бесплатно до 29 декабря» | `heb0` 05a3–05f1. Shu kartada bepul sinov ochiq, foydalanuvchi Lite emas, pulli sinov yo‘q bo‘lsa, `annualDetails` va `familyDetails` uchun `ieb0.n` orqali musbat kunlar olinadi. Ikki muddat teng bo‘lganda `LocalDate.plusDays` ishlaydi. 22-dekabr + 7 = 29-dekabr. Ma’lumot yetishmasa sanasiz variant bor. Tarif nomlari `cdb0.toString` bilan bog‘landi. |
| «Попробуйте за 0,00 $» | `heb0` 0392–043e da Lite, pulli variant va chegirma ajratiladi. Bepul sinov tarmog‘ida formatlangan nol narx bo‘lsa `0x7f131779 · try_for_cost`, tegishli format bo‘lmasa `0x7f13177c · try_for_free` mavjud. |

**Xulosa.** Ko‘rilgan tugma va sana oddiy 7 kunlik taklifning klientdagi shartlariga mos. Qaysi foydalanuvchiga aynan hozir reklama tanlanishi, moslik qiymati nega rost bo‘lgani va haqiqiy xaridda do‘kon qanday javob berishi alohida tekshiruv talab qiladi. Bularni aniqlash uchun obuna yoqilmadi.

**Noma’lum.** Reklama qarorining xizmatdagi formulasi, tajriba guruhi, mamlakat, takror ko‘rsatish oralig‘i, oldingi obuna tarixi va do‘kon javobining individual ulushi ushbu kuzatuvda ajratilmadi. Sinov oynasidagi sana emulyator vaqtiga tegishli. Taklif qabul qilinmadi va xarid qilinmadi.

### Taklifni yopgandan keyin

- [Sandiq · ×3 XP](Duolingo-Android-Widget-6.109.5.html#cap-chestDone) · Bepul sandiq ochilgach 10 daqiqalik bonus avtomatik faollashdi.
- [175 ta so‘z](Duolingo-Android-Widget-6.109.5.html#cap-wordsCount) · Kartochkali Duo kursdagi umumiy so‘zlar sonini ko‘rsatdi. Avvalgi «bugun 10 ta» boshqa ko‘rsatkich.
- [Kalendar](Duolingo-Android-Widget-6.109.5.html#cap-afterWord2) · Eslatma taklifida «В другой раз» tanlandi.
- [Liga](Duolingo-Android-Widget-6.109.5.html#cap-league) · Zumrad ligasiga o‘tish tabrigi. Vidjet yoki belgini shu ekran boshqarganiga dalil yo‘q.

## 18. Himoya ishlaganda va darsga qaytganda

### 4 · Birinchi muzlatish

- [23-dekabr · 08:25:18](Duolingo-Android-Widget-6.109.5.html#cap-dawn23After) · Katta karta yuklanmoqda. Kichik kartada olov o‘rnida muz, pastda qamalgan Duo. Ikonka hali qizil.
- [08:25:30 · ikkala vidjet tayyor](Duolingo-Android-Widget-6.109.5.html#cap-freeze23) · 4×2 da qor ichidagi muz skelet. 2×1 da ko‘zini yumgan muz kubi. Har ikkisida 1 kun saqlandi.
- [08:25:39 · ilovalar ro‘yxati](Duolingo-Android-Widget-6.109.5.html#cap-drawer23) · `Duolingo🥶`. Yuzning bir yarmi ko‘k muz, ikkinchi yarmi yashil. `StreakFrozenLauncher1FrozenFace`.

- [Muzli ikonkadan kirish](Duolingo-Android-Widget-6.109.5.html#cap-frozenInside) · Xarita, kulrang 1 va mashq qilish ishorasi. Majburiy muzlatish oynasi ko‘rinmadi.
- [Olovni bosganda](Duolingo-Android-Widget-6.109.5.html#cap-frozenCal) · «1 заморозка из 2». Taqvimda 21-dekabr mashq, 22-dekabr muz. 23-dekabr hali ochiq.
- [12:51 · tanaffusdan keyin](Duolingo-Android-Widget-6.109.5.html#cap-waitUI) · Kattasida bo‘ronga qarshi turgan Duo, kichigida skelet va ism. Muzlagan ikonka pastki qatorda ham ko‘rindi.

08:25:02.119 dagi `REQ` da `numStreakFreezes=1`, 02.651 da 2, 14.946 da yana 1 ko‘rindi. Birinchi so‘rovlarda xato ham bo‘lgan. Kalendar bilan mos kelgan qiymat 1/2. Tashqi yuzlarning almashishi bir lahzada tugamadi. Taqvimdagi ko‘k belgi o‘sha kuni mashq bajarilganini anglatmaydi.

**APK dalili.** `classes2.dex · ui.a` 0088–00f0 da `vi90.l(XpSummaries)`, `STREAK_FROZEN_APP_ICONS` va joriy ikonka tekshiriladi. Kichik vidjetning 20:00 gacha bo‘lgan qoidasi 5-bo‘limda. Lokal katalogda har bir hajmga to‘rttadan `streak_frozen`, `popsicle`, `frostbone`, `blizzard` bor. Manifestda muzga oid uchta rasm, har biriga yettitadan nom mavjud. Real kadr bilan katalog o‘rtasidagi o‘xshashlik tasvirning aynan qaysi kanaldan kelganini aniqlamaydi.

### Ikkinchi qo‘shimcha dars · 6/6

- [08:26 · 6/6](Duolingo-Android-Widget-6.109.5.html#cap-frozen52) · Oldingi darsdan keyingi qadam ochilgan. Tugmada 90 ochko ko‘rsatilgan. Bu hali hisoblangan natija bo‘lmagan.
- [08:27 · takrorlash](Duolingo-Android-Widget-6.109.5.html#cap-l305) · O‘ngdan mo‘ralagan Duo o‘rganilgan materialni takrorlashni maqtadi.
- [08:29 · talaffuz](Duolingo-Android-Widget-6.109.5.html#cap-l311) · Dars yakuniga yaqin tanaffus. Ovoz yozilmadi.

Uzoq tanaffusdan so‘ng Android `System UI isn't responding` ogohlantirishini chiqardi. Emulyator qayta ishga tushirildi. Ushbu uzilish Duolingoning ataylab ko‘rsatadigan reaksiyasi sifatida hisoblanmadi.

## 19. Seriya uzilishi va uni tiklash

### 5 · Qachon tiklash rasmi chiqishi mumkin?

Lokal kichik vidjetda `STREAK_REPAIRABLE` uchun `j7a0.b` dan musbat soat qiymati va tanaffus holati bo‘lmasligi kerak. `classes6.dex` da `nooo` har ikki hajmda bittadan, konstruktor siljishlari 0b76 va 079f. Manifestdagi alohida belgilar `StreakRepairLauncher1`, `StreakRepairLauncher2` va `StreakRepairLauncher3`. Ularning rasmlari 21-bo‘limda.

**Muddat qanday hisoblanadi.** `classes2.dex · com.duolingo.data.streak.TimelineStreak.toString` da `.a=endDate`, `.b=length`. `j7a0.b` 0007–00b8 da tugash sanasi bo‘lmasa qiymat yo‘q. Tayanch vaqt tugash sanasiga ikki kun qo‘shib, qurilma vaqt zonasidagi kun boshidan olinadi. Odatdagi oraliqda tayanchdan yana 3 kun, `EARNBACK_4_DAYS` yoki `EARNBACK_5_DAYS` guruhida 4 yoki 5 kun, uzunlik 7 dan kichik va alohida tajriba yoqilgan tarmoqda 2 kun ishlatiladi. `i7a0.<clinit>`, `classes5.dex` tajriba qiymatlarini bog‘laydi.

Chegarada qo‘shimcha tekshiruvlar bor. Uch kunli hisobda 5 kundan ko‘p vaqt qolganida shu qiymat saqlanadi. Besh kunli hisob manfiy bo‘lganda o‘sha manfiy muddat olinadi. Natija `Duration.toHours()` orqali butun soatlarga o‘tadi. Masalan, 59 daqiqa qolganda natija 0 bo‘ladi. Bu koddan tiklash narxi, hisobga ruxsat yoki barcha foydalanuvchilar uchun majburiy oyna borligi kelib chiqmaydi.

### Sinovning hozirgi chegarasi

**Jonli tasdiq.** Dars 5/6 tugadi. Ikki kunlik tabrik chiqdi va so‘rov 1 kunga qaytdi. 23-dekabrdagi sun’iy kuzatuvda ikkita himoyadan bittasi qolganini ekran ko‘rsatdi. 6/6 darsida talaffuz savoligacha yetildi. Android tizimi va emulyator qayta ishga tushgach vaqt 21-dekabrga qaytdi. `dumpsys appwidget` Pixel Launcher’da 4×2 uchun ID 7 va 2×1 uchun ID 8 saqlanganini ko‘rsatdi.

**Ochiq qolganlari.** 6/6 yakuni, 3 kunlik tabrik, 0/2 himoya, seriyaning haqiqiy uzilishi va undan keyingi tiklash taklifi shu hisobda jonli tasdiqlanmadi. Katalogdagi `nooo` va uchta tiklash ikonkasi ushbu holatda saqlangan APK rasmlari. Himoya hisobda doimiy sarflandi yoki seriya haqiqatan yo‘qoldi deb yozish uchun dalil yetmaydi.

### Avtomatik vaqtga qaytgach

- [21-dekabr · System UI](Duolingo-Android-Widget-6.109.5.html#cap-try5) · Tizim javob bermayotgani haqida Android xabari. Bu buzilish seriyaning holatini bildirmaydi.
- [Bosh ekran · ikkala hajm](Duolingo-Android-Widget-6.109.5.html#cap-afterClose) · Telefon sanasi yana dushanba, 21-dekabr. Ikkala kartada `Loading…`. Oldingi muzli ikonka hamon turibdi.
- [Pixel Launcher](Duolingo-Android-Widget-6.109.5.html#cap-realattempt) · Bosh ekran ham javob bermay qoldi. Bu suratlar yangi sovrin yoki jazo ekranlari emas.

19:00 atrofidagi `dumpsys appwidget` da 7 va 8 saqlangan. 19:01:35, 19:03:37 va 19:04:26 da `am_anr` hodisasi Duolingo jarayoni uchun ham qayd etildi. Qayta ishga tushirganda hisob yoki ilova ma’lumoti tozalanmadi. 19:02 tekshiruvida avtomatik vaqt, Wi-Fi va mobil internet yoqilgan, parvoz rejimi o‘chiq. Avtomatik vaqt zonasi 1, `Asia/Shanghai`. 19:03 da faol tarmoq ham qaytdi. Bu sozlamalar ilovaning xizmat bilan muvaffaqiyatli sinxronlashganini kafolatlamaydi.

**Qolgan tekshiruv tartibi.** Barqaror emulyatorda avval haqiqiy kalendar, himoya soni va 6/6 dars holatini tekshirish kerak. Agar dars allaqachon hisobga o‘tgan bo‘lsa takrorlanmaydi. Haqiqiy 2 va 3 kunlik seriya uchun keyingi tabiiy kunlarda har bir tabrikdan so‘ng ilova qayta ochilgandagi taqvim bilan vidjet so‘rovini solishtirish zarur. Himoya tugashi va tiklash taklifi faqat shu holatlar ekranda paydo bo‘lganda tasdiqlanadi.

**HSK AI uchun dizayn xulosasi.** Panda vidjeti va belgisi bugungi dars, oxirgi tasdiqlangan seriya, muzlatilgan kun, qolgan himoya, mahalliy vaqt va yarim qolgan darsdan foydalansin. Tashqi yuzlar uchun yangilanish vaqtini alohida belgilang. Qaytganda avval yarim qolgan darsni yoki yakun ekranini tiklang. Yangi masofaviy holat eski xabarni bekor qilsin. Obuna oynasiga moslikni alohida tekshiring. «2-kun» sonining o‘zi yetarli dalil bermaydi.

## 20. Vidjetlarning rasmli katalogi · 88 + 77

**6 · APK ichidagi to‘plam.** `classes6.dex` ichidagi `com.duolingo.feature.widget.StreakWidgetResources` va `MediumStreakWidgetAsset` klasslarining `<clinit>` bloklaridan identifikator, guruh va resurs raqamlari o‘qildi. Konstruktorning standart qiymat niqoblari ham tekshirildi. `aapt2` jadvali orqali nomlar tiklandi. Bu yerda 165 ta konstruktor yozuvi bor. Shu jumladan 16 ta `RETIRED` yozuv ham ko‘rsatilgan.

Emulyatorda o‘rnatilgan paket rasmlari Android `Resources.getDrawable` orqali ochilib statik holatda chizildi. 4×2 da asosiy tayyor rasm, 2×1 da fon va ajratilgan qatlamlarning taxminiy joylashuvi berildi. Hisob raqami, sana va matn qo‘shilmadi. Matn kodlari konstruktorning ochiq qiymatlari. Bir xil nomning turli o‘lchamlari saqlandi. `sizzlin` uchun bo‘sh chiqqan `widget_sizzlin_with_padding.xml` ichidagi `widget_sizzlin_base` bevosita ko‘rsatildi. Aniq joylashuvni telefon kadrlaridan tekshiring.

Mahalliy jadval server kelajakda yuborishi mumkin bo‘lgan barcha rasm, matn va kombinatsiyalarni cheklamaydi. Katalogdagi rasmning mavjudligi bu hisobga u tanlanishini kafolatlamaydi. Arxivdagi nomlar dizayn tahlili uchun. HSK AI’da yuz, holat va rang vazifalarini o‘zimizning Panda bilan yangidan chizish kerak.

[Rasmlarni birga ochish](Duolingo-Android-Widget-6.109.5.html#s20) · Arxiv ichidagi `widgets.json` da barcha qatlamlar, matn kodlari va DEX manzillari saqlangan.

| Hajm | Rasm | Guruh | Matn va DEX siljishi |
|---|---|---|---|
| 2×1 | [pre_first_lesson](Duolingo-Android-Widget-6.109.5.html#w2-3) | `PRE_FIRST_LESSON` | READY_TO_START_LEARNING · `00de` |
| 4×2 | [pre_first_lesson](Duolingo-Android-Widget-6.109.5.html#w4-52) | `PRE_FIRST_LESSON` | READY_TO_START_LEARNING · `0597` |
| 2×1 | [alarm_v3](Duolingo-Android-Widget-6.109.5.html#w2-28) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `046b` |
| 4×2 | [alarm_v3](Duolingo-Android-Widget-6.109.5.html#w4-29) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `0321` |
| 2×1 | [are_you_there_v3](Duolingo-Android-Widget-6.109.5.html#w2-32) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `04c9` |
| 4×2 | [are_you_there_v3](Duolingo-Android-Widget-6.109.5.html#w4-30) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `0333` |
| 2×1 | [butt_v3](Duolingo-Android-Widget-6.109.5.html#w2-29) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `0482` |
| 4×2 | [butt_v3](Duolingo-Android-Widget-6.109.5.html#w4-32) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `036d` |
| 2×1 | [buttception_v3](Duolingo-Android-Widget-6.109.5.html#w2-35) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `0522` |
| 4×2 | [buttception_v3](Duolingo-Android-Widget-6.109.5.html#w4-33) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `037f` |
| 2×1 | [flex_v3](Duolingo-Android-Widget-6.109.5.html#w2-31) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `04b2` |
| 4×2 | [flex_v3](Duolingo-Android-Widget-6.109.5.html#w4-37) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `03ec` |
| 2×1 | [halp_v3](Duolingo-Android-Widget-6.109.5.html#w2-30) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `049b` |
| 4×2 | [halp_v3](Duolingo-Android-Widget-6.109.5.html#w4-38) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `0400` |
| 2×1 | [mona_lisa_v3](Duolingo-Android-Widget-6.109.5.html#w2-34) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `0502` |
| 4×2 | [mona_lisa_v3](Duolingo-Android-Widget-6.109.5.html#w4-42) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `046d` |
| 2×1 | [sus_v3](Duolingo-Android-Widget-6.109.5.html#w2-33) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `04e0` |
| 4×2 | [sus_v3](Duolingo-Android-Widget-6.109.5.html#w4-47) | `ACTIVE_MIDNIGHT_TO_4PM` | Standart / dinamik · `04df` |
| 2×1 | [bored_v3](Duolingo-Android-Widget-6.109.5.html#w2-36) | `ACTIVE_4PM_TO_8PM` | Standart / dinamik · `0555` |
| 4×2 | [bored_v3](Duolingo-Android-Widget-6.109.5.html#w4-31) | `ACTIVE_4PM_TO_8PM` | Standart / dinamik · `0351` |
| 2×1 | [fed_up_v3](Duolingo-Android-Widget-6.109.5.html#w2-38) | `ACTIVE_4PM_TO_8PM` | Standart / dinamik · `0587` |
| 4×2 | [fed_up_v3](Duolingo-Android-Widget-6.109.5.html#w4-36) | `ACTIVE_4PM_TO_8PM` | Standart / dinamik · `03d2` |
| 2×1 | [pwetty_pwease_v3](Duolingo-Android-Widget-6.109.5.html#w2-39) | `ACTIVE_4PM_TO_8PM` | Standart / dinamik · `05a0` |
| 4×2 | [pwetty_pwease_v3](Duolingo-Android-Widget-6.109.5.html#w4-43) | `ACTIVE_4PM_TO_8PM` | Standart / dinamik · `0483` |
| 2×1 | [sad_v3](Duolingo-Android-Widget-6.109.5.html#w2-40) | `ACTIVE_4PM_TO_8PM` | Standart / dinamik · `05b9` |
| 4×2 | [sad_v3](Duolingo-Android-Widget-6.109.5.html#w4-44) | `ACTIVE_4PM_TO_8PM` | Standart / dinamik · `0497` |
| 2×1 | [sweating_v3](Duolingo-Android-Widget-6.109.5.html#w2-37) | `ACTIVE_4PM_TO_8PM` | Standart / dinamik · `056e` |
| 4×2 | [sweating_v3](Duolingo-Android-Widget-6.109.5.html#w4-48) | `ACTIVE_4PM_TO_8PM` | Standart / dinamik · `04f9` |
| 2×1 | [desperate_v3](Duolingo-Android-Widget-6.109.5.html#w2-43) | `ACTIVE_8PM_TO_10PM` | Standart / dinamik · `0636` |
| 4×2 | [desperate_v3](Duolingo-Android-Widget-6.109.5.html#w4-35) | `ACTIVE_8PM_TO_10PM` | Standart / dinamik · `03bc` |
| 2×1 | [frozen_fire](Duolingo-Android-Widget-6.109.5.html#w2-46) | `ACTIVE_8PM_TO_10PM` | Standart / dinamik · `0699` |
| 4×2 | [frozen_fire](Duolingo-Android-Widget-6.109.5.html#w4-46) | `ACTIVE_8PM_TO_10PM` | Standart / dinamik · `04c3` |
| 2×1 | [looming_v3](Duolingo-Android-Widget-6.109.5.html#w2-44) | `ACTIVE_8PM_TO_10PM` | Standart / dinamik · `064d` |
| 4×2 | [looming_v3](Duolingo-Android-Widget-6.109.5.html#w4-40) | `ACTIVE_8PM_TO_10PM` | Standart / dinamik · `043d` |
| 2×1 | [melting_v3](Duolingo-Android-Widget-6.109.5.html#w2-42) | `ACTIVE_8PM_TO_10PM` | Standart / dinamik · `061f` |
| 4×2 | [melting_v3](Duolingo-Android-Widget-6.109.5.html#w4-41) | `ACTIVE_8PM_TO_10PM` | Standart / dinamik · `0451` |
| 2×1 | [scream_v3](Duolingo-Android-Widget-6.109.5.html#w2-45) | `ACTIVE_8PM_TO_10PM` | Standart / dinamik · `0664` |
| 4×2 | [scream_v3](Duolingo-Android-Widget-6.109.5.html#w4-45) | `ACTIVE_8PM_TO_10PM` | Standart / dinamik · `04ad` |
| 2×1 | [chasing_v3](Duolingo-Android-Widget-6.109.5.html#w2-48) | `ACTIVE_10PM_TO_MIDNIGHT` | Standart / dinamik · `06e6` |
| 4×2 | [chasing_v3](Duolingo-Android-Widget-6.109.5.html#w4-34) | `ACTIVE_10PM_TO_MIDNIGHT` | Standart / dinamik · `03a2` |
| 2×1 | [laser](Duolingo-Android-Widget-6.109.5.html#w2-50) | `ACTIVE_10PM_TO_MIDNIGHT` | Standart / dinamik · `0726` |
| 4×2 | [laser](Duolingo-Android-Widget-6.109.5.html#w4-39) | `ACTIVE_10PM_TO_MIDNIGHT` | Standart / dinamik · `0425` |
| 2×1 | [terminator_v3](Duolingo-Android-Widget-6.109.5.html#w2-49) | `ACTIVE_10PM_TO_MIDNIGHT` | Standart / dinamik · `0704` |
| 4×2 | [terminator_v3](Duolingo-Android-Widget-6.109.5.html#w4-49) | `ACTIVE_10PM_TO_MIDNIGHT` | Standart / dinamik · `051d` |
| 2×1 | [uno](Duolingo-Android-Widget-6.109.5.html#w2-51) | `ACTIVE_10PM_TO_MIDNIGHT` | Standart / dinamik · `0744` |
| 4×2 | [uno](Duolingo-Android-Widget-6.109.5.html#w4-51) | `ACTIVE_10PM_TO_MIDNIGHT` | Standart / dinamik · `055f` |
| 2×1 | [blizzard](Duolingo-Android-Widget-6.109.5.html#w2-86) | `STREAK_FROZEN` | Standart / dinamik · `0b53` |
| 4×2 | [blizzard](Duolingo-Android-Widget-6.109.5.html#w4-72) | `STREAK_FROZEN` | UNFREEZE_YOUR_STREAK · `0783` |
| 2×1 | [frostbone](Duolingo-Android-Widget-6.109.5.html#w2-85) | `STREAK_FROZEN` | Standart / dinamik · `0b34` |
| 4×2 | [frostbone](Duolingo-Android-Widget-6.109.5.html#w4-71) | `STREAK_FROZEN` | UNFREEZE_YOUR_STREAK · `076f` |
| 2×1 | [popsicle](Duolingo-Android-Widget-6.109.5.html#w2-84) | `STREAK_FROZEN` | Standart / dinamik · `0b0b` |
| 4×2 | [popsicle](Duolingo-Android-Widget-6.109.5.html#w4-70) | `STREAK_FROZEN` | UNFREEZE_YOUR_STREAK · `075b` |
| 2×1 | [streak_frozen](Duolingo-Android-Widget-6.109.5.html#w2-83) | `STREAK_FROZEN` | Standart / dinamik · `0ade` |
| 4×2 | [streak_frozen](Duolingo-Android-Widget-6.109.5.html#w4-69) | `STREAK_FROZEN` | UNFREEZE_YOUR_STREAK · `0747` |
| 2×1 | [nooo](Duolingo-Android-Widget-6.109.5.html#w2-87) | `STREAK_REPAIRABLE` | NOOOOO · `0b76` |
| 4×2 | [nooo](Duolingo-Android-Widget-6.109.5.html#w4-73) | `STREAK_REPAIRABLE` | NOOOOO · `079f` |
| 2×1 | [omg](Duolingo-Android-Widget-6.109.5.html#w2-52) | `EXTENDED_NEW_STREAK` | Standart / dinamik · `0776` |
| 4×2 | [omg](Duolingo-Android-Widget-6.109.5.html#w4-2) | `EXTENDED_NEW_STREAK` | Standart / dinamik · `008b` |
| 2×1 | [extended_cute](Duolingo-Android-Widget-6.109.5.html#w2-53) | `EXTENDED_BASE` | Standart / dinamik · `0795` |
| 4×2 | [extended_cute](Duolingo-Android-Widget-6.109.5.html#w4-0) | `EXTENDED_BASE` | Standart / dinamik · `003d` |
| 2×1 | [extended_flower](Duolingo-Android-Widget-6.109.5.html#w2-54) | `EXTENDED_BASE` | Standart / dinamik · `07b1` |
| 4×2 | [extended_flower](Duolingo-Android-Widget-6.109.5.html#w4-1) | `EXTENDED_BASE` | Standart / dinamik · `0064` |
| 2×1 | [extended_singing](Duolingo-Android-Widget-6.109.5.html#w2-55) | `EXTENDED_BASE` | Standart / dinamik · `07c8` |
| 4×2 | [extended_singing](Duolingo-Android-Widget-6.109.5.html#w4-3) | `EXTENDED_BASE` | Standart / dinamik · `00b5` |
| 2×1 | [extended_sunbathe](Duolingo-Android-Widget-6.109.5.html#w2-56) | `EXTENDED_BASE` | Standart / dinamik · `07df` |
| 4×2 | [extended_sunbathe](Duolingo-Android-Widget-6.109.5.html#w4-4) | `EXTENDED_BASE` | Standart / dinamik · `00d1` |
| 2×1 | [astro_milestone](Duolingo-Android-Widget-6.109.5.html#w2-58) | `MILESTONE` | Standart / dinamik · `0822` |
| 4×2 | [astro_milestone](Duolingo-Android-Widget-6.109.5.html#w4-26) | `MILESTONE` | Standart / dinamik · `02a5` |
| 2×1 | [milestone](Duolingo-Android-Widget-6.109.5.html#w2-57) | `MILESTONE` | Standart / dinamik · `07fc` |
| 4×2 | [milestone](Duolingo-Android-Widget-6.109.5.html#w4-25) | `MILESTONE` | MILESTONE_ACHIEVED · `0272` |
| 2×1 | [rising_milestone](Duolingo-Android-Widget-6.109.5.html#w2-59) | `MILESTONE` | Standart / dinamik · `084f` |
| 4×2 | [rising_milestone](Duolingo-Android-Widget-6.109.5.html#w4-27) | `MILESTONE` | Standart / dinamik · `02df` |
| 2×1 | [besties](Duolingo-Android-Widget-6.109.5.html#w2-71) | `EXTENDED_UNLOCKABLE_MILESTONES` | Standart / dinamik · `097c` |
| 2×1 | [buff](Duolingo-Android-Widget-6.109.5.html#w2-72) | `EXTENDED_UNLOCKABLE_MILESTONES` | Standart / dinamik · `0993` |
| 2×1 | [glam](Duolingo-Android-Widget-6.109.5.html#w2-73) | `EXTENDED_UNLOCKABLE_MILESTONES` | Standart / dinamik · `09b0` |
| 2×1 | [incinerator](Duolingo-Android-Widget-6.109.5.html#w2-74) | `EXTENDED_UNLOCKABLE_MILESTONES` | Standart / dinamik · `09cc` |
| 2×1 | [playful](Duolingo-Android-Widget-6.109.5.html#w2-75) | `EXTENDED_UNLOCKABLE_MILESTONES` | Standart / dinamik · `09e3` |
| 2×1 | [playtime](Duolingo-Android-Widget-6.109.5.html#w2-76) | `EXTENDED_UNLOCKABLE_MILESTONES` | Standart / dinamik · `09fa` |
| 2×1 | [sizzlin](Duolingo-Android-Widget-6.109.5.html#w2-77) | `EXTENDED_UNLOCKABLE_MILESTONES` | Standart / dinamik · `0a19` |
| 2×1 | [toasty](Duolingo-Android-Widget-6.109.5.html#w2-78) | `EXTENDED_UNLOCKABLE_MILESTONES` | Standart / dinamik · `0a37` |
| 2×1 | [zoomies](Duolingo-Android-Widget-6.109.5.html#w2-79) | `EXTENDED_UNLOCKABLE_MILESTONES` | Standart / dinamik · `0a51` |
| 2×1 | [angel](Duolingo-Android-Widget-6.109.5.html#w2-68) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `0933` |
| 4×2 | [angel](Duolingo-Android-Widget-6.109.5.html#w4-13) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `0179` |
| 2×1 | [boiling_cucumber](Duolingo-Android-Widget-6.109.5.html#w2-64) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `08cc` |
| 4×2 | [boiling_cucumber](Duolingo-Android-Widget-6.109.5.html#w4-9) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `0131` |
| 2×1 | [chest_buff](Duolingo-Android-Widget-6.109.5.html#w2-65) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `08e3` |
| 4×2 | [chest_buff](Duolingo-Android-Widget-6.109.5.html#w4-10) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `0143` |
| 2×1 | [chest_mega](Duolingo-Android-Widget-6.109.5.html#w2-67) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `0917` |
| 4×2 | [chest_mega](Duolingo-Android-Widget-6.109.5.html#w4-12) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `0167` |
| 2×1 | [chest_romantic](Duolingo-Android-Widget-6.109.5.html#w2-66) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `08fa` |
| 4×2 | [chest_romantic](Duolingo-Android-Widget-6.109.5.html#w4-11) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `0155` |
| 2×1 | [excited](Duolingo-Android-Widget-6.109.5.html#w2-70) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `0961` |
| 4×2 | [excited](Duolingo-Android-Widget-6.109.5.html#w4-15) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `019d` |
| 2×1 | [love](Duolingo-Android-Widget-6.109.5.html#w2-69) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `094a` |
| 4×2 | [love](Duolingo-Android-Widget-6.109.5.html#w4-14) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `018b` |
| 2×1 | [reheating](Duolingo-Android-Widget-6.109.5.html#w2-62) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `0898` |
| 4×2 | [reheating](Duolingo-Android-Widget-6.109.5.html#w4-5) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `00ef` |
| 2×1 | [sleeping_v3](Duolingo-Android-Widget-6.109.5.html#w2-61) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `0881` |
| 4×2 | [sleeping_v3](Duolingo-Android-Widget-6.109.5.html#w4-6) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `00ff` |
| 2×1 | [sunrise](Duolingo-Android-Widget-6.109.5.html#w2-60) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `086a` |
| 4×2 | [sunrise](Duolingo-Android-Widget-6.109.5.html#w4-7) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `010f` |
| 2×1 | [year_in_review_2024](Duolingo-Android-Widget-6.109.5.html#w2-63) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `08b2` |
| 4×2 | [year_in_review_2024](Duolingo-Android-Widget-6.109.5.html#w4-8) | `EXTENDED_UNLOCKABLE_SPECIAL_MOMENTS` | Standart / dinamik · `0120` |
| 2×1 | [anime_v3](Duolingo-Android-Widget-6.109.5.html#w2-4) | `INACTIVE` | DUO_MISSES_YOU · `0116` |
| 4×2 | [anime_v3](Duolingo-Android-Widget-6.109.5.html#w4-53) | `INACTIVE` | DUO_MISSES_YOU · `05bf` |
| 2×1 | [chess](Duolingo-Android-Widget-6.109.5.html#w2-5) | `INACTIVE` | Standart / dinamik · `014c` |
| 4×2 | [chess](Duolingo-Android-Widget-6.109.5.html#w4-54) | `INACTIVE` | TRY_CHESS · `05dd` |
| 2×1 | [coffee](Duolingo-Android-Widget-6.109.5.html#w2-6) | `INACTIVE` | Standart / dinamik · `016a` |
| 4×2 | [coffee](Duolingo-Android-Widget-6.109.5.html#w4-55) | `INACTIVE` | IGNORING_ME · `05f5` |
| 2×1 | [creep](Duolingo-Android-Widget-6.109.5.html#w2-7) | `INACTIVE` | Standart / dinamik · `018a` |
| 4×2 | [creep](Duolingo-Android-Widget-6.109.5.html#w4-56) | `INACTIVE` | IM_WAITING_FOR_YOU · `060d` |
| 2×1 | [eye_see](Duolingo-Android-Widget-6.109.5.html#w2-8) | `INACTIVE` | Standart / dinamik · `01aa` |
| 4×2 | [eye_see](Duolingo-Android-Widget-6.109.5.html#w4-57) | `INACTIVE` | QUESTION_MARKS · `0625` |
| 2×1 | [ghosted](Duolingo-Android-Widget-6.109.5.html#w2-9) | `INACTIVE` | GHOSTING_ME · `01d5` |
| 4×2 | [ghosted](Duolingo-Android-Widget-6.109.5.html#w4-58) | `INACTIVE` | GHOSTING_ME · `063d` |
| 2×1 | [juicebox](Duolingo-Android-Widget-6.109.5.html#w2-10) | `INACTIVE` | Standart / dinamik · `0202` |
| 4×2 | [juicebox](Duolingo-Android-Widget-6.109.5.html#w4-59) | `INACTIVE` | N3_MINUTES_OF_LEARNING · `0655` |
| 2×1 | [light](Duolingo-Android-Widget-6.109.5.html#w2-21) | `INACTIVE` | Standart / dinamik · `039b` |
| 2×1 | [no_practice](Duolingo-Android-Widget-6.109.5.html#w2-11) | `INACTIVE` | Standart / dinamik · `0222` |
| 4×2 | [no_practice](Duolingo-Android-Widget-6.109.5.html#w4-60) | `INACTIVE` | HELLO · `066d` |
| 2×1 | [noir_v3](Duolingo-Android-Widget-6.109.5.html#w2-12) | `INACTIVE` | READY_TO_COME_BACK · `024c` |
| 4×2 | [noir_v3](Duolingo-Android-Widget-6.109.5.html#w4-61) | `INACTIVE` | READY_TO_COME_BACK · `0683` |
| 2×1 | [raining](Duolingo-Android-Widget-6.109.5.html#w2-13) | `INACTIVE` | PRACTICE_TODAY · `0270` |
| 4×2 | [raining](Duolingo-Android-Widget-6.109.5.html#w4-62) | `INACTIVE` | PRACTICE_TODAY · `0699` |
| 2×1 | [saggy](Duolingo-Android-Widget-6.109.5.html#w2-14) | `INACTIVE` | ITS_BEEN_YEARS · `0293` |
| 4×2 | [saggy](Duolingo-Android-Widget-6.109.5.html#w4-63) | `INACTIVE` | ITS_BEEN_YEARS · `06af` |
| 2×1 | [sewer_baby_ghost](Duolingo-Android-Widget-6.109.5.html#w2-27) | `INACTIVE` | Standart / dinamik · `0438` |
| 2×1 | [sewer_baby_noir](Duolingo-Android-Widget-6.109.5.html#w2-25) | `INACTIVE` | Standart / dinamik · `0404` |
| 2×1 | [sewer_baby_raining](Duolingo-Android-Widget-6.109.5.html#w2-24) | `INACTIVE` | Standart / dinamik · `03ea` |
| 2×1 | [sewer_baby_skeleton](Duolingo-Android-Widget-6.109.5.html#w2-26) | `INACTIVE` | Standart / dinamik · `041e` |
| 2×1 | [sewer_baby_sleeping_beauty](Duolingo-Android-Widget-6.109.5.html#w2-23) | `INACTIVE` | Standart / dinamik · `03d0` |
| 2×1 | [skeleton_v3](Duolingo-Android-Widget-6.109.5.html#w2-15) | `INACTIVE` | REVIVE_YOUR_LEARNING_HABIT · `02b1` |
| 4×2 | [skeleton_v3](Duolingo-Android-Widget-6.109.5.html#w4-64) | `INACTIVE` | REVIVE_YOUR_LEARNING_HABIT · `06c5` |
| 2×1 | [sleeping_beauty](Duolingo-Android-Widget-6.109.5.html#w2-17) | `INACTIVE` | TAP_TO_REVIVE_SLEEPING_BEAUTY · `0308` |
| 4×2 | [sleeping_beauty](Duolingo-Android-Widget-6.109.5.html#w4-66) | `INACTIVE` | TAP_TO_REVIVE_SLEEPING_BEAUTY · `06f1` |
| 2×1 | [sleeping_v3](Duolingo-Android-Widget-6.109.5.html#w2-16) | `INACTIVE` | WAKE_DUO_UP_WITH_A_LESSON · `02e4` |
| 4×2 | [sleeping_v3](Duolingo-Android-Widget-6.109.5.html#w4-65) | `INACTIVE` | WAKE_DUO_UP_WITH_A_LESSON · `06db` |
| 2×1 | [spotlight_v3](Duolingo-Android-Widget-6.109.5.html#w2-18) | `INACTIVE` | DUO_IS_BORED_WITHOUT_YOU · `0329` |
| 4×2 | [spotlight_v3](Duolingo-Android-Widget-6.109.5.html#w4-67) | `INACTIVE` | DUO_IS_BORED_WITHOUT_YOU · `0707` |
| 2×1 | [tired](Duolingo-Android-Widget-6.109.5.html#w2-19) | `INACTIVE` | Standart / dinamik · `0356` |
| 4×2 | [tired](Duolingo-Android-Widget-6.109.5.html#w4-68) | `INACTIVE` | PLEASE · `071f` |
| 2×1 | [watch](Duolingo-Android-Widget-6.109.5.html#w2-20) | `INACTIVE` | Standart / dinamik · `0380` |
| 2×1 | [where_r_u](Duolingo-Android-Widget-6.109.5.html#w2-22) | `INACTIVE` | Standart / dinamik · `03b6` |
| 2×1 | [are_you_there_v3](Duolingo-Android-Widget-6.109.5.html#w2-81) | `DISCONNECTED` | DO_A_LESSON_OFFLINE · `0a9d` |
| 2×1 | [are_you_there_v3](Duolingo-Android-Widget-6.109.5.html#w2-82) | `DISCONNECTED` | START_A_LESSON · `0ab0` |
| 4×2 | [are_you_there_v3](Duolingo-Android-Widget-6.109.5.html#w4-75) | `DISCONNECTED` | DO_A_LESSON_OFFLINE · `07cb` |
| 4×2 | [are_you_there_v3](Duolingo-Android-Widget-6.109.5.html#w4-76) | `DISCONNECTED` | START_A_LESSON · `07de` |
| 4×2 | [sleeping_v3](Duolingo-Android-Widget-6.109.5.html#w4-74) | `LOGGED_OUT` | YOURE_LOGGED_OUT · `07b3` |
| 2×1 | [sleepytime](Duolingo-Android-Widget-6.109.5.html#w2-80) | `LOGGED_OUT` | YOURE_LOGGED_OUT · `0a76` |
| 2×1 | [ahhh](Duolingo-Android-Widget-6.109.5.html#w2-41) | `RETIRED` | Standart / dinamik · `05f6` |
| 4×2 | [ahhh](Duolingo-Android-Widget-6.109.5.html#w4-28) | `RETIRED` | Standart / dinamik · `0309` |
| 2×1 | [anime_2025](Duolingo-Android-Widget-6.109.5.html#w2-2) | `RETIRED` | REMEMBER_YOUR_POWERS · `00a4` |
| 4×2 | [besties](Duolingo-Android-Widget-6.109.5.html#w4-16) | `RETIRED` | Standart / dinamik · `01b5` |
| 2×1 | [boosted_energy](Duolingo-Android-Widget-6.109.5.html#w2-1) | `RETIRED` | YOUVE_GOT_ENERGY · `006c` |
| 4×2 | [buff](Duolingo-Android-Widget-6.109.5.html#w4-17) | `RETIRED` | Standart / dinamik · `01c7` |
| 2×1 | [flex_v2](Duolingo-Android-Widget-6.109.5.html#w2-0) | `RETIRED` | LETS_GET_STARTED · `002f` |
| 4×2 | [glam](Duolingo-Android-Widget-6.109.5.html#w4-18) | `RETIRED` | Standart / dinamik · `01dd` |
| 4×2 | [incinerator](Duolingo-Android-Widget-6.109.5.html#w4-19) | `RETIRED` | Standart / dinamik · `01f3` |
| 4×2 | [playful](Duolingo-Android-Widget-6.109.5.html#w4-20) | `RETIRED` | Standart / dinamik · `0205` |
| 4×2 | [playtime](Duolingo-Android-Widget-6.109.5.html#w4-21) | `RETIRED` | Standart / dinamik · `0217` |
| 4×2 | [sizzlin](Duolingo-Android-Widget-6.109.5.html#w4-22) | `RETIRED` | Standart / dinamik · `0229` |
| 2×1 | [this_is_fine_v3](Duolingo-Android-Widget-6.109.5.html#w2-47) | `RETIRED` | SAVE_YOUR_STREAK · `06c1` |
| 4×2 | [this_is_fine_v3](Duolingo-Android-Widget-6.109.5.html#w4-50) | `RETIRED` | SAVE_YOUR_STREAK · `053c` |
| 4×2 | [toasty](Duolingo-Android-Widget-6.109.5.html#w4-23) | `RETIRED` | Standart / dinamik · `023b` |
| 4×2 | [zoomies](Duolingo-Android-Widget-6.109.5.html#w4-24) | `RETIRED` | Standart / dinamik · `024d` |

## 21. Ilova belgilarining rasmli katalogi · 36 ta resurs

Manifestda `android:icon` ko‘rsatilgan 215 ta launcher taxallusi 36 ta `mipmap` resursiga murojaat qiladi. Bir nechta nom yoki emoji bitta rasmga bog‘lanishi mumkin. Xususan `ic_launcher` ga 80 ta taxallus bog‘langan. Android tanlagan muayyan resurs konfiguratsiyasi va launcher niqobi yakuniy ko‘rinishga ta’sir qiladi. Nomini ochsangiz bog‘langan komponentlar chiqadi. Qidiruv yashirilgan ro‘yxatlar ichidan ham izlaydi.

| Resurs | ID | Taxallus | Birinchi nom |
|---|---|---|---|
| [mipmap/ic_launcher](Duolingo-Android-Widget-6.109.5.html#i0) | `0x7f100000` | 80 | `LoginActivity` |
| [mipmap/ic_launcher_boiling_cucumber](Duolingo-Android-Widget-6.109.5.html#i1) | `0x7f100001` | 1 | `FixedRetentionChallengeLauncher` |
| [mipmap/ic_launcher_pre_streak_saver_3](Duolingo-Android-Widget-6.109.5.html#i2) | `0x7f10000d` | 1 | `PreStreakSaver3Launcher` |
| [mipmap/ic_launcher_pre_streak_saver_4](Duolingo-Android-Widget-6.109.5.html#i3) | `0x7f10000e` | 1 | `PreStreakSaver4Launcher` |
| [mipmap/ic_launcher_pre_streak_saver_5](Duolingo-Android-Widget-6.109.5.html#i4) | `0x7f10000f` | 1 | `PreStreakSaver5Launcher` |
| [mipmap/ic_launcher_pre_streak_saver_6](Duolingo-Android-Widget-6.109.5.html#i5) | `0x7f100010` | 1 | `PreStreakSaver6Launcher` |
| [mipmap/ic_launcher_pre_streak_saver_7](Duolingo-Android-Widget-6.109.5.html#i6) | `0x7f100011` | 1 | `PreStreakSaver7Launcher` |
| [mipmap/ic_launcher_pre_streak_saver_8](Duolingo-Android-Widget-6.109.5.html#i7) | `0x7f100012` | 1 | `PreStreakSaver8Launcher` |
| [mipmap/ic_launcher_pre_streak_saver_9](Duolingo-Android-Widget-6.109.5.html#i8) | `0x7f100013` | 1 | `PreStreakSaver9Launcher` |
| [mipmap/ic_launcher_pre_streak_saver_10](Duolingo-Android-Widget-6.109.5.html#i9) | `0x7f10000b` | 1 | `PreStreakSaver10Launcher` |
| [mipmap/ic_launcher_pre_streak_saver_11](Duolingo-Android-Widget-6.109.5.html#i10) | `0x7f10000c` | 1 | `PreStreakSaver11Launcher` |
| [mipmap/ic_launcher_streak_saver](Duolingo-Android-Widget-6.109.5.html#i11) | `0x7f10001a` | 11 | `StreakSaverLauncher` |
| [mipmap/ic_launcher_streak_saver_2](Duolingo-Android-Widget-6.109.5.html#i12) | `0x7f10001b` | 11 | `StreakSaverLauncher2` |
| [mipmap/ic_launcher_streak_saver_3](Duolingo-Android-Widget-6.109.5.html#i13) | `0x7f10001c` | 11 | `StreakSaverLauncher3` |
| [mipmap/ic_launcher_streak_saver_4](Duolingo-Android-Widget-6.109.5.html#i14) | `0x7f10001d` | 11 | `StreakSaverLauncher4` |
| [mipmap/ic_launcher_streak_saver_5](Duolingo-Android-Widget-6.109.5.html#i15) | `0x7f10001e` | 11 | `StreakSaverLauncher5` |
| [mipmap/ic_launcher_streak_saver_6](Duolingo-Android-Widget-6.109.5.html#i16) | `0x7f10001f` | 11 | `StreakSaverLauncher6` |
| [mipmap/ic_launcher_streak_saver_7](Duolingo-Android-Widget-6.109.5.html#i17) | `0x7f100020` | 11 | `StreakSaverLauncher7` |
| [mipmap/ic_launcher_unhinged_sick](Duolingo-Android-Widget-6.109.5.html#i18) | `0x7f100022` | 2 | `UnhingedSickLauncher` |
| [mipmap/ic_launcher_unhinged_stuff](Duolingo-Android-Widget-6.109.5.html#i19) | `0x7f100023` | 2 | `UnhingedStuffLauncher` |
| [mipmap/ic_launcher_unhinged_cry](Duolingo-Android-Widget-6.109.5.html#i20) | `0x7f100021` | 4 | `UnhingedCryLauncher` |
| [mipmap/ic_launcher_streak_frozen_1](Duolingo-Android-Widget-6.109.5.html#i21) | `0x7f100014` | 7 | `StreakFrozenLauncher1` |
| [mipmap/ic_launcher_streak_frozen_2](Duolingo-Android-Widget-6.109.5.html#i22) | `0x7f100015` | 7 | `StreakFrozenLauncher2` |
| [mipmap/ic_launcher_streak_frozen_3](Duolingo-Android-Widget-6.109.5.html#i23) | `0x7f100016` | 7 | `StreakFrozenLauncher3` |
| [mipmap/ic_launcher_streak_repair_1](Duolingo-Android-Widget-6.109.5.html#i24) | `0x7f100017` | 1 | `StreakRepairLauncher1` |
| [mipmap/ic_launcher_streak_repair_2](Duolingo-Android-Widget-6.109.5.html#i25) | `0x7f100018` | 1 | `StreakRepairLauncher2` |
| [mipmap/ic_launcher_streak_repair_3](Duolingo-Android-Widget-6.109.5.html#i26) | `0x7f100019` | 1 | `StreakRepairLauncher3` |
| [mipmap/ic_launcher_extended](Duolingo-Android-Widget-6.109.5.html#i27) | `0x7f100002` | 1 | `ExtendedLauncher` |
| [mipmap/ic_launcher_inactive_dark](Duolingo-Android-Widget-6.109.5.html#i28) | `0x7f100007` | 2 | `InactiveDarkLauncher` |
| [mipmap/ic_launcher_inactive_scream](Duolingo-Android-Widget-6.109.5.html#i29) | `0x7f10000a` | 2 | `InactiveScreamLauncher` |
| [mipmap/ic_launcher_inactive_black_and_white](Duolingo-Android-Widget-6.109.5.html#i30) | `0x7f100003` | 2 | `InactiveBlackAndWhiteLauncher` |
| [mipmap/ic_launcher_inactive_chicken](Duolingo-Android-Widget-6.109.5.html#i31) | `0x7f100006` | 2 | `InactiveChickenLauncher` |
| [mipmap/ic_launcher_inactive_bone](Duolingo-Android-Widget-6.109.5.html#i32) | `0x7f100005` | 2 | `InactiveBoneLauncher` |
| [mipmap/ic_launcher_inactive_blob_fish](Duolingo-Android-Widget-6.109.5.html#i33) | `0x7f100004` | 1 | `InactiveBlobFishLauncher` |
| [mipmap/ic_launcher_inactive_rock](Duolingo-Android-Widget-6.109.5.html#i34) | `0x7f100009` | 2 | `InactiveRockLauncher` |
| [mipmap/ic_launcher_inactive_horror](Duolingo-Android-Widget-6.109.5.html#i35) | `0x7f100008` | 2 | `InactiveHorrorLauncher` |

### Qo‘shimcha · animatsiya resurslarining boshlang‘ich holati

Quyida Android `AnimatedVectorDrawable` sifatida ochgan 26 resursning boshlang‘ich kadri. 24 ta `widget_animated_vector_*` va alohida ikkita olov belgisi mavjud. Bu son bilan 4-bo‘limdagi 26 ta SDUI layout alohida sanalgan. Ayrim boshlang‘ich qatlamlar juda kichik yoki chetda. Harakat va takrorlanish tezligi bu suratlarda o‘lchanmagan.

[Boshlang‘ich kadrlar](Duolingo-Android-Widget-6.109.5.html#s21) · widget_animated_vector_blizzard_duo, widget_animated_vector_chasing_duo, widget_animated_vector_chess_duo, widget_animated_vector_chessboard_duo, widget_animated_vector_coffee_duo, widget_animated_vector_creep_duo, widget_animated_vector_eye_see_duo, widget_animated_vector_frostbone_duo, widget_animated_vector_frozen_duo, widget_animated_vector_ghost_duo, widget_animated_vector_juicebox_duo, widget_animated_vector_laser_duo, widget_animated_vector_math_glasses_duo, widget_animated_vector_no_practice_duo, widget_animated_vector_noooo_duo, widget_animated_vector_piano_duo, widget_animated_vector_popsicle_duo, widget_animated_vector_rain, widget_animated_vector_skeleton_duo, widget_animated_vector_sleeping_beauty, widget_animated_vector_spotlight_duo, widget_animated_vector_terminator_duo, widget_animated_vector_tired_duo, widget_animated_vector_uno_duo, widget_frozen_icon_animated_vector, widget_streak_icon_animated_vector
