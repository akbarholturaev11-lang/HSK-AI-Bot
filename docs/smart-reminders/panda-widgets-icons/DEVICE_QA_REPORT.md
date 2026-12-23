# Vidjet, ikonka va dars vaqti: emulyator sinovi hisoboti

Sana: 2026-12-22 / 23. Vazifa: [`DEVICE_QA_TASK.md`](DEVICE_QA_TASK.md). PR 473.

## Xulosa

| Savol | Javob |
|---|---|
| Vidjetlarni chiqarish mumkinmi? | **Hali yo'q.** Avval X-1 va X-2 tuzatilsin, keyin Samsung va Xiaomi'da ko'rilsin |
| Dars vaqtini chiqarish mumkinmi? | **Ha**, emulyatorda to'siq topilmadi. X-4 kichik telefonda katta shriftga tegishli, chiqarishni to'smaydi |
| O'zgaruvchan ikonkani yoqish mumkinmi? | **Hali yo'q**, o'chiq qolsin. Pixel launcherda (API 33, 36) to'g'ri ishladi, lekin Samsung va Xiaomi sinalmagan, X-1 ikonkani ham to'xtatadi |

Eng xavfli joy, **eski ilovadan yangilash, o'tdi**: ikonka uy ekranida, papkada va dock'da joyida qoldi, uchalasi ochildi,
eski kvadrat vidjet ishladi.

Bu emulyator natijasi. Samsung va Xiaomi launcherlari sinalmagan, OpenSpec 5.3 ochiq qoladi.

## Muhit

| | |
|---|---|
| Kompyuter | MacBook Air, arm64, 16 GB |
| Asosiy AVD | `hsk_presence_36`: API 36, `google_apis` arm64-v8a, Pixel Launcher 16, 1080×2400, 420 dpi, 3 GB RAM, 4 yadro, host GPU, port 5580 |
| Qo'shimcha AVD | `hsk_presence_33` (API 33, Pixel Launcher), `hsk_presence_28` (API 28, AOSP Launcher3) |
| Jonli sinov (3-, 4-, 5-bo'lim) va API 36 avtomatik sinov | mahsulot kodi `0458651d4` |
| T1–T4, API 28, API 33 (vidjet va ikonka testi) | mahsulot kodi `4088ba732`, shu branchning keyingi holati |
| `StreakMomentScreenTest`, 1080×2400 va 320×568 dp | mahsulot kodi `5af04fa01` ("Yuqoriga suring" joyi tuzatilgan), 6 / 6 |
| Eski ilova | `origin/main` `671c32ca1`, 1.7.37 (68) |
| Server | lokal lab, `127.0.0.1`, bo'sh Postgres, sun'iy hisoblar 990000001 va 990000002 |

Vazifadagidan farqlar: Google Play services, Google va Telefon ilovalari emulyatorda o'chirilgan (fonda protsessorni band
qilib, bildirishnoma chiqargan). Lab build'lari egasining kaliti bilan emas, vaqtinchalik kalit bilan imzolangan. Emulyator
soati o'zgartirilmagan, faqat vaqt mintaqasi almashtirilgan.

## Ochiq xatolar

### X-1. Telefon soati biroz orqada bo'lsa, vidjet va ikonka umuman ishlamaydi (yuqori, `main`da ham bor)

- **Qadamlar:** telefon soati serverdan tarmoq kechikishidan ko'proq orqada. Emulyatorda farq bor-yo'g'i **0,26 soniya** edi.
- **Kutilgan:** karta seriya va bugungi holatni ko'rsatadi. **Haqiqiy:** hamma vidjet doim "Yangilab olamizmi?", ikonka oddiy,
  ilovani qayta-qayta ochish yordam bermaydi.
- **Sabab:** `WidgetPersonalContext.kt:52` javobni `now < generated_at` bo'lsa rad etadi, `WidgetStore.kt:99` esa butun
  holatni o'chiradi (`snapshot = null`). Qoida `main`da ham shu, eski kvadrat vidjetga ham tegadi.
- **Isbot** (soatga tegmasdan, server javobi kechiktirildi, ikki marta takrorlandi):

  | Javob kechikishi | Omborda | Karta |
  |---|---|---|
  | 0 s | `snapshot: null` | "Yangilab olamizmi?" |
  | 0,6 s | holat bor | "4 kun" |

- **Qamrovi:** bu Android obrazi avtomatik soatni faqat 2 soniyadan katta farqda tuzatadi
  (`mSystemClockUpdateThresholdMillis=2000`), shuning uchun bir-ikki soniya orqada yuradigan telefonlar ehtimoli bor.
  Haqiqiy foydalanuvchilarda ulushi o'lchanmagan.

### X-2. Tor katakda bugungi kun Panda orqasida, matn kesiladi (yuqori)

- **API 28, AOSP launcher, odatiy sozlama:** kunlar qatori bor deyarli hamma 4×2 kartada **bugungi kun** Panda orqasida.
  So'zlar o'rtasidan bo'lingan, uch tilda ham: "Подкл / ючите", "uy / g'otamizmi", "Иероглиф / ҳо". Ruscha 2×1 da "Здорово, что вы" va "Пожалуйста," dan keyingi so'z yo'q. Shrift
  juda ingichka (qalinligi qo'llanmaydi).
- **API 36, 5×5 to'r:** bugungi kun Panda orqasida.
- **API 36, ekran o'lchami kattalashtirilganda:** 480 dpi (360 dp kenglik) da 2×1 matni Panda boshiga tegadi, bugungi kun
  Pandaga yopishadi; 540 dpi da matn yuz ustida.
- **Shrift 2.0:** 2×1 da matn raqamga tegadi. 1.0 va 1.3 da joyida.
- Avtomatik test buni ushlamaydi: matn tugunda to'liq turadi, faqat ekranda ko'rinmaydi. 360 dp ko'p telefonlarning odatiy
  kengligi, shuning uchun Samsung'da birinchi shuni ko'rish kerak.
- Rasm: [`15-api28.jpg`](device-qa/15-api28.jpg), [`13-sizes.jpg`](device-qa/13-sizes.jpg).

### X-3. Boshqa vaqt mintaqasiga o'tgan telefonda vidjetlar qotib qoladi (o'rta, `main`da ham bor)

- **Qadamlar:** hisobda mintaqa saqlangan (dars vaqti yoki eslatma tanlangan) → telefon boshqa mintaqaga o'tadi → ilova internet
  bilan bir necha marta ochiladi.
- **Haqiqiy:** hamma vidjetda "Yangilab olamizmi?". **Sabab:** `WidgetPersonalContext.kt:51` hisob va telefon mintaqasi aynan teng
  bo'lishini talab qiladi, ilova esa o'zgarganini serverga yubormaydi.
- **Chiqish yo'li:** Sozlamalardagi "Dars vaqti"ni qayta saqlash; karta darhol tiklandi.
- Dars vaqti endi mintaqa bilan saqlanadi, demak bu holat ko'proq odamda uchraydi.

### X-4. Birinchi kun ekrani 320×568 dp da katta shriftda siqiladi (o'rta)

- **1.0:** uch tilda ham hammasi sig'adi, tugma bir qatorda.
- **1.3:** ruscha va tojikchada hafta doiralari ezilgan, tojikcha tugma ikki qator.
- **2.0:** "kun ketma-ket!" kesiladi, hafta qatori ko'rinmaydi. Tugma va "Boshqa vaqt" doim ko'rinadi.
- Rasm: [`14-small-screen.jpg`](device-qa/14-small-screen.jpg).

### X-5. Birinchi kun taklifi yo'qolishi mumkin (past)

- Ekran o'lchami yoki shrift shu ekran ochiq turganda o'zgarsa, oyna qayta quriladi va ekran yopiladi. Burilish xavfsiz.
- Tugma samolyot rejimida bosilsa, keyingi qadamga o'tadi, lekin vaqt saqlanmaydi va tarmoq qaytgach yuborilmaydi.
- Ikkala holatda ham shu kuni qayta so'ralmaydi, o'quvchi buni bilmaydi.

### X-6. Ilova oflayn ochilsa, yangi karta ham neytral bo'ladi (past)

- Bir daqiqa oldin yangilangan karta ham "Yangilab olamizmi?"ga o'tadi (`publishForeground` → `invalidateContext`). Xavfli son
  ko'rsatilmaydi, tarmoq qaytgach ~7 soniyada tiklanadi.

### X-7. "Vidjet uchun yangi panda ochdingiz" tugmasi pastki chetda (past, `main`da ham bor)

- 1080×2400 da "Davom etish" y=2378–2400 oralig'ida, tizim chizig'i ostida. `WidgetLookUnlockScreen.kt` bu PR'da o'zgarmagan.
  Rasm: [`12-lessons-and-button.jpg`](device-qa/12-lessons-and-button.jpg), oxirgisi.

### Kuzatuvlar

- **Tasodifiy chiqib ketish.** Token yangilanayotgan paytda jarayon o'ldirilsa, keyingi so'rov 401 oladi va hisobdan chiqadi.
  Sinovda jarayonni ikki marta majburan to'xtatganimda bo'ldi, ikkinchisida **vidjet fon ishi** endi boshlangan edi. Bu
  `ANDROID_CONTEXT.md`dagi eski muammo. Vidjetlar soatiga bir marta fonda yangilangani uchun ehtimoli ortishi mumkin.
- API 28 da ro'yxatdagi ikonka 6 soniya ichida har doim ham yangilanmadi, suratlarda oldingi holat turgan. Tizimda to'g'ri
  kirish yoqilgan edi. Kechikish qancha davom etishi o'lchanmadi.
- 2×1 `frozen` kartada Pandaning og'zi qor ostida (galereyada ham shunday). `inactive_3` ikonkasi qora fonda deyarli ko'rinmaydi.
- `screenrecord` emulyator ichida ishlaganda bir marta ANR chiqdi: video kodlagich protsessorning 117–138% ini olgan
  (`No response to onStartJob`). Tashqi yozuvchi bilan qaytmadi.

## Tuzatilganlarni qayta tekshirish (T1–T4, `4088ba732`)

| № | Tekshiruv | Natija |
|---|---|---|
| T1 | HSK 1, 3-qism «Takrorlash» | o'tdi: o'zbekchada 14 karta (11 + 3 savol) oxirigacha, keyingi qism ochildi. Ruscha va tojikchada **ochilishi** ko'rildi (1/14), oxirigacha ishlanmadi. Avval `main`da ham "Kutilmagan xatolik" chiqardi |
| T2 | Ikonka almashganda birinchi ko'rinish | o'tdi: bo'sh qolip o'rniga Panda va "HSK AI — Panda", 0,2 s dan keyin odatdagi karta |
| T3 | 星期日 / 星期天 | o'tdi: to'rt xil tartibda ikkalasi ham qabul qilindi |
| T4 | Tojikcha ikki «давидан» | o'tdi: ro'yxatdagi birinchisi bosildi, "Дуруст" va yashil |

## 2-bo'lim: avtomatik sinov

| Tekshiruv | API 36 direct | API 36 Play | API 33 direct | API 28 direct |
|---|---|---|---|---|
| Vidjetlar: 37 ko'rinish × uz, ru, tg | o'tdi | o'tdi | o'tdi | test o'tdi |
| 9 ikonka: almashishi, doim bitta kirish | o'tdi | o'tdi | o'tdi | o'tdi |
| Ilova ochiqligida almashmaydi, holat ikonkasidan ochiladi | o'tdi | o'tdi | o'tdi | o'tdi |
| Rasmlar ko'z bilan, uch til | o'tdi | o'tdi | o'tdi* | **yiqildi**, X-2 |

\* Tojikcha ikkita 2×1 karta (`signed_out`, `offline`) ustini tizim bildirishnomasi yopgan, ular shu yerda ko'rilmadi.

| Til (411 dp, 4 ustunli to'r, shrift 1.0) | Matn kesilmagan | "…" yo'q | Rasm ustiga chiqmagan | Kunlar qatori |
|---|---|---|---|---|
| O'zbekcha | o'tdi | o'tdi | o'tdi | o'tdi |
| Ruscha | o'tdi | o'tdi | o'tdi | o'tdi |
| Tojikcha | o'tdi | o'tdi | o'tdi | o'tdi |

Test ilgari ishga tushmagan edi va avval o'z xatolari bilan yiqildi. Tuzatildi (`HomePresenceLauncherTest.kt`):

- fon navbati bo'shab qolsa, Android vidjetni yangilashni so'raydi va hisobga kirilmagan test ilovasi sun'iy holatni o'chiradi.
  Shu sabab avval hamma ikonka suratida tugun ko'ringan;
- Pixel launcher sahifani boshqacha aylantiradi va til almashgach birinchi sahifaga qaytadi;
- surat har bir kartada o'z matni borligi tekshirilgandan keyin olinadi.

Testni samolyot rejimida va mahalliy vaqt 22:10–23:30 bo'lganda yuritish kerak.

## 3-bo'lim: jonli sinov

| Tekshiruv | Natija |
|---|---|
| Vidjetlar launcher ro'yxatidan; nom, tavsif, namuna | o'tdi (uz, tg). Ruscha nomlar resursda to'g'ri, jonli ro'yxatda **ko'rilmadi** |
| `empty`: "Asoslardan boshlaymiz" | o'tdi (yangi Lab B hisobida) |
| `kept`: tinch → kutyapti → kech → xavf → oxirgi | o'tdi, ikonka ham mos |
| `secured`, `frozen`, `repairable`, `broken` | o'tdi |
| `away-week`, `away-month`, `away-season` va ikonkalari | o'tdi |
| Muzlatilgan kun kechga o'tganda kecha muz belgisi qoladi | o'tdi |
| Bosqich o'zi almashadi (ilova jarayoni yopiq) | o'tdi: chegara 23:15, ikonka 23:15:51, karta 23:15:58 |
| Yarim tun: kechagi son neytral kartaga | o'tdi, lekin 00:04:14 da. Ish 00:00:31 ga qo'yilgan, tizim uni ~4 daqiqa kechiktirdi; shu vaqtda "Oxirgi imkoniyat!" turgan |
| Yangi kun kartasi o'zi keladi | o'tdi: 00:06:00, ilova ochilmagan |
| Fon ishlari: bitta soatlik, bitta chegara, ko'pi bilan bitta tiklash | o'tdi |

## 4-bo'lim: qo'lda yo'llar

| № | Yo'l | Natija |
|---|---|---|
| 1 | Vidjet → sovuq start → dars → natija → Home | o'tdi: 2,55 s da to'g'ri dars; Home'dan 0,5 s keyin "bugun o'qildi". Ikkinchi dars seriyani o'zgartirmadi |
| 2 | Yarim dars → Home → vidjet | o'tdi: "Darsni davom ettiramizmi?", 8/18 dan chiqib aynan 8/18 ga, jarayon o'ldirilgandan keyin ham |
| 3 | Dars ochiq turganda vidjet | o'tdi: o'sha qadam, bitta oyna, bitta Back |
| 4 | Hisobdan chiqish, Lab B bilan kirish | o'tdi: darhol neytral karta va oddiy ikonka, Lab A ma'lumoti ko'rinmadi |
| 5 | Samolyot rejimi, server o'chiq | o'tdi, izoh X-6 |
| 6 | `main` ustidan yangilash | **o'tdi**: uy ekrani, papka, dock, eski vidjet |
| 7 | Ikonka almashishi: uy, papka, dock, ro'yxat | o'tdi: joyida, bitta kirish, recents'dagi vazifa qoldi, ilova ochiqligida almashmadi, themed icons'da tugun |
| 8 | `adb reboot` | o'tdi: ikkala karta va ikonka qaytdi |
| 9 | Tillar, shrift, ekran o'lchami, qorong'i mavzu, 5×5 | **yiqildi**, X-2. Tillar, 1.0–1.3 shrift va qorong'i mavzu o'tdi |
| 10 | Havolalar va oddiy ikonka | o'tdi: `lesson/current`, `course`, `practice`. Haqiqiy bildirishnomani bosish **bajarilmadi** (lab'da push yo'q); shunga teng intent bilan dars 3/18 da qoldi, `practice` Mashqni ochdi |
| 11 | Vidjetlarni o'chirish va qayta qo'yish | o'tdi: 4 soniyada fon ishlari to'xtadi, qayta qo'yilgani darhol to'g'ri |
| 12 | Eslatma va vidjet birga | **bajarilmadi**: lab'da server push yo'q |
| 13 | Logcat, TalkBack tavsiflari | o'tdi: ilovada `FATAL` yo'q, bitta ANR (Kuzatuvlar). Seriya va kunlar tavsifi bor |

## 5-bo'lim: dars vaqti

| № | Qadam | Natija |
|---|---|---|
| 5.1 | `StreakMomentScreenTest` | o'tdi: API 36, 33, 28 |
| 1 | Tugmada ertangi vaqt | o'tdi: 23:31 da "Ertaga 23:30 da!", 19:22 da "Ertaga 19:20 da!"; yoqilguncha ikkalasi ham yo'q |
| 2 | Tugma → Home | o'tdi: yumshoq saqlandi, karta ~4 soniyada "Birinchi kun!" |
| 3 | Sozlamalar qatori | o'tdi: o'qish guruhida, "Kunlik maqsad"dan oldin |
| 4 | "Boshqa vaqt" → "Ertalab" | o'tdi: "Ertaga 08:00 da!", ikkinchi so'rov yo'q |
| 5 | Tizim soati | o'tdi: 24 soatlik, streak'da qorong'i, Sozlamalarda yorug' |
| 6 | "Panda o'zi topsin" | o'tdi: "Ertagacha!", Sozlamalarda "Panda topadi" |
| 7 | Vaqt o'zgarsa vidjet | o'tdi: ikkala yo'nalishda darhol, har saqlashga bitta `course/map` |
| 8 | Vaqt ma'lum, `broken` | o'tdi: "Ertagacha!", "Boshqa vaqt" yo'q |
| 9 | Yarim tundan keyin | o'tdi: vaqt yo'q, "Boshqa vaqt" bor, hech narsa saqlanmadi |
| 10 | Seriya maqsadi ekrani | o'tdi: vaqt tugmasidan keyin ochildi |
| 11 | Samolyot rejimi | o'tdi: tugma keyingi qadamga o'tadi (X-5); oyna "Saqlanmadi, qayta bosing" deydi, vaqt eski qoladi |
| 12 | Ikki marta bosish, Back, burish | o'tdi: bitta so'rov; Back saqlashni bekor qildi, vaqt eski holida |
| 13 | Vidjet ham, ikonka ham yo'q | o'tdi: faqat `POST` |
| 14 | Yangilangan ilovada 1 va 3 | o'tdi: jonli sinov `main` ustidan yangilangan ilovada o'tkazildi |
| 5.4 | 320×568 dp, uch til | shrift 1.0 o'tdi; 1.3 va 2.0 **yiqildi**, X-4 |

## Bajarilmadi

- Samsung va Xiaomi telefonlari, haqiqiy telefon.
- Server push eslatmasi va uning vidjet bilan birga ishlashi (4-bo'lim 12).
- Ruscha tizimda vidjet ro'yxati; T1 ni ruscha va tojikchada oxirigacha ishlash.
- API 33 va 28 da jonli server sinovi va yangilash: u yerda faqat avtomatik testlar yurdi.
- 4-bo'lim 6 ning to'liq videosi: yozuv buzilgan, dalil sifatida oldin va keyin skrinshotlari bor.

## Rasmlar

| Fayl | Nima |
|---|---|
| [`01-looks-uz.jpg`](device-qa/01-looks-uz.jpg), [`ru`](device-qa/01-looks-ru.jpg), [`tg`](device-qa/01-looks-tg.jpg) | launcher chizgan 37 ko'rinish |
| [`02-icons.jpg`](device-qa/02-icons.jpg), [`03-widget-list.jpg`](device-qa/03-widget-list.jpg) | 9 ikonka va ularning joylari; vidjet ro'yxati |
| [`04-live-states.jpg`](device-qa/04-live-states.jpg), [`05-day-steps.jpg`](device-qa/05-day-steps.jpg) | server holatlari va kun bosqichlari |
| [`06-upgrade-midnight.jpg`](device-qa/06-upgrade-midnight.jpg) | yangilashdan oldin va keyin; yarim tun |
| [`08-first-day.jpg`](device-qa/08-first-day.jpg), [`09-study-time-sheet.jpg`](device-qa/09-study-time-sheet.jpg), [`10-study-time-widget.jpg`](device-qa/10-study-time-widget.jpg) | dars vaqti |
| [`11-widget-flash.jpg`](device-qa/11-widget-flash.jpg) | ikonka almashish lahzasi: tepada eski, pastda tuzatilgan |
| [`12-lessons-and-button.jpg`](device-qa/12-lessons-and-button.jpg) | T1, T3, T4 va X-7 |
| [`13-sizes.jpg`](device-qa/13-sizes.jpg), [`14-small-screen.jpg`](device-qa/14-small-screen.jpg), [`15-api28.jpg`](device-qa/15-api28.jpg) | X-2 va X-4 |

Video va xom loglar commit qilinmagan. Ular sinov kompyuteridagi vaqtinchalik papkada, qayta yoqilganda o'chadi:
`/private/tmp/claude-501/s/947958984141/scratchpad/video` va `/private/tmp/claude-501/s/947958984141/scratchpad/logs`.

## Qayta sinash uchun eslatma

- `presence --study-time none` endi kursni boshidan boshlaydi: takroriy dars XP bermaydi va ekran chiqmaydi. Shu kuni ikkinchi marta
  ko'rish uchun ilova jarayonini ham yopish kerak.
- Kichik ekran testi: `-e momentShots true` (streak ekrani), `-e momentShots device` (oyna, har til va shrift uchun alohida).
- `StreakMomentScreenTest` o'zbekcha matnni kutadi: tizim tili boshqa bo'lsa, avval
  `cmd locale set-app-locales com.pomp.hskai.qa --locales uz`.
- Emulyatorda avto-mintaqani o'chir (`settings put global auto_time_zone 0`) va har `reboot`dan keyin mintaqani qayta qo'y.
- X-1 tuzatilmaguncha emulyator soatini solishtir: u orqada bo'lsa, hamma karta neytral chiqadi va bu boshqa xatoga o'xshaydi.
