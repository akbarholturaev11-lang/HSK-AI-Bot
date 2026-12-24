# Smart eslatma, vidjet va taymer: emulyator sinovi hisoboti

Sana: 2026-12-24. Vazifa: [`DEVICE_QA_TASK.md`](DEVICE_QA_TASK.md). PR 497, kod `b98256874`.
Rasmlar: [`device-qa-20261224/`](device-qa-20261224/).

## Xulosa

51 qatordan 46 tasi o'tdi, 5 tasida xato bor. Shundan 2 tasi (5.1, 5.2) shu yerda tuzatildi va qayta sinaldi.

| Savol | Javob |
|---|---|
| Telefon soati (X8) tuzaldimi? | **Ha.** Soat 1 va 20 daqiqa orqada, 20 daqiqa oldinda; Android 16, 13 va 9 da eslatma chiqdi |
| 00:00 dan keyin internetsiz seriya soni turadimi (X3)? | **Ha**, 00:01 va 08:00 da |
| Platforma tanlash to'g'rimi? | **Ha**, 4.1–4.9 o'tdi |
| Noto'g'ri mintaqa (D44)? | **Ha**, 2.15–2.20 o'tdi |
| Relizdan oldin nima tuzatilsin? | **Q-1, Q-2 va Q-3** kodda tuzatildi. Q-2 va Q-3 ni shu emulyatorlarda qayta ko'rish qoldi (pastdagi izohlar) |

Bu emulyator natijasi. Samsung, Xiaomi va Tecno'da hech narsa ko'rilmagan.

## Topilgan xatolar

### Q-1. Vidjet qo'shish oynasidagi rasm buzilgan (o'rta, 5.1 ★ va 5.2) — tuzatildi

- **Qadamlar:** onboardingda «Pandaga joy berish» yoki Sozlamalar → «Vidjet qo'shish».
- **Kutilgan:** va'da qilingan Panda, kirgan odamga o'z ko'rinishi. **Haqiqiy:** deyarli bo'sh karta, o'ng chetda mayda Panda. API 36 va 33.
- **Sabab:** Glance rasmni vidjetning eng kichik o'lchamida so'raydi (`smart_widget_info.xml`: 130 × 48 dp). `WidgetContent` 110 dp dan past
  balandlikni tor yo'lakcha deb chizadi, launcher uni 2×2 joyga cho'zadi. Qo'shilgan vidjetning o'zi to'g'ri.
- **Tuzatish:** `HskAiSmartWidget.kt`, bu oyna uchun 160 × 200 dp. Test: `WidgetSampleTest`, eski kodda yiqiladi, yangisida o'tadi.
- Rasm: `13`, `14` (xato), `15` (tuzatilgan), `29` (Profildan: yangi taklif oynasi, eski, tuzatilgan).

### Q-2. Yarim tundan keyin vidjetda manfiy vaqt (o'rta, 2.7 va 3.6) — kodda tuzatildi

- **Telefon uxlab yotgan bo'lsa:** API 36, ekran 23:37 da o'chdi, chuqur uyqu, 00:02:30 da yoqildi: vidjetda **«−02:31»**, 25 soniyadan keyin
  «−02:56». Uyqudan chiqqach 3 soniyada tuzaldi.
- **Ekran yoqiq bo'lsa:** «−00:01» 2×1 da 0,3 s, 2×2 da 0,7 s turadi.
- **Sabab:** yarim tun budilnigi `setAndAllowWhileIdle` bilan qo'yiladi, Android unga **1 soatlik oyna** beradi (`window=+1h0m0s0ms`), fon ishi esa
  uyquda umuman ishlamaydi. Ekran yoqiqda qayta chizish yarim tundan 200 ms keyin boshlanadi.
- **Chegara:** uyqu `deviceidle force-idle` bilan qilingan, u ekran yonganda ham uyquni ushlab turadi. Haqiqiy telefonda manfiy vaqt bir necha
  soniya ko'rinishi kutiladi, lekin buni o'lchamadim.
- **Taklif:** budilnikni bosqichma-bosqich yaqinlashtirish (oyna qolgan vaqtga qarab qisqaradi), ekran yoqiqda esa yarim tundan sal oldin chizish.
- **Tuzatish:** taklifdagidek, ustiga ikki narsa. Chuqur uyqudagi telefonda taymer umuman turmaydi: budilnik uni olib qo'yadi, seriya soni va
  kechki oxirgi ko'rinish qoladi, telefon uyg'onsa taymer qaytadi. 2×2 vidjetni Glance fon ishi orqali chizadi, uyquda u ham kutib qolardi,
  shuning uchun ekran o'chiqda vidjet to'g'ridan-to'g'ri chiziladi. Aniq budilnik ruxsati so'ralmaydi.
- **Test:** `LastHourWidgetTest` (budilnik eng kech kelganda ham yarim tundan oldin) va qurilmada `WidgetMidnightTest` (chuqur uyqu va yoqiq
  ekran, haqiqiy budilnik bilan), u CI emulyatorida (API 35) ishlaydi.
- **Qoldi:** 2.7 va 3.6 ni qayta ko'rish. Android 8–11 uxlagan telefonni bitta ilova uchun 9 daqiqada bir marta uyg'otadi: telefon 23:50 dan
  keyin chuqur uyquga ketsa, yoqilganda manfiy vaqt bir lahza ko'rinishi mumkin.
- Rasm: `27`, `07`; video: `08`.

### Q-3. Soati oldinda ketgan telefonda qisqa ruxsat tugaganda Profil yangilanmasligi mumkin (kichik, 5.8) — kodda tuzatildi

- API 28, soat 20 daqiqa oldinda, ilova yangi ochildi, Profil ochiq turdi: muddat tugagach 17 soniya kuzatdim, so'rov ketmadi.
- **Sabab:** `/profile` javobi `/course/map` dan 0,1 s oldin keldi. `AppClock` hali server vaqtini bilmaydi, `MainActivity.kt:969` telefon soatiga
  qarab «muddat o'tgan» deb qaytadi va keyin qayta hisoblamaydi. Server vaqti ma'lum bo'lganda aynan vaqtida yangilandi.
- **Taklif:** shu effekt `AppClock` server vaqtini eshitganda ham qayta ishlasin.
- **Tuzatish:** taklifdagidek (`feature/profile/ShortAccess.kt`). Sinov muddati kartasidagi qolgan vaqt ham shunda qayta hisoblanadi.
  Test: `ShortAccessTest` (soat 20 daqiqa va 2 kun oldinda va orqada). Emulyatorda 5.8 ni qayta ko'rish qoldi.

### Kuzatuvlar

- **Eski 2×2 vidjet** seriya 0 bo'lganda «0» yozadi, muzlagan ko'rinishi yo'q. 2×1 va 4×2 da bor.
- **Boshqa qurilmada tugagan dars:** karta va vidjet 18 daqiqadan keyin yangilandi, Android 10 daqiqalik ishni shuncha kechiktiradi.
- **Mintaqa almashib sana orqaga qaytsa** (24 → 23), hisobdagi mintaqa eskiligicha turguncha vidjet neytral. Avvalgi hisobotdagi X-3 ning davomi.

## Natijalar

★ — vazifada birinchi navbatda so'ralgan qatorlar. «Vaqt surildi» — ilovaning saqlangan server vaqti oldinga surilgan, telefon internetsiz.

| № | Android | Natija |
|---|---|---|
| 1.1 | 16 | o'tdi, signal bilan bir soniyada |
| 1.2 ★ | 13, 9 | o'tdi |
| 1.3 ★, 1.4, 1.5 | 16 | o'tdi |
| 2.1 | 16 | o'tdi: 21 daqiqa va 3 soatdan keyin Panda o'sha (vaqt surildi) |
| 2.2 | 16 | o'tdi (vaqt surildi) |
| 2.3 | 16 | o'tdi, jonli yarim tun, video `08` |
| 2.4 ★ | 16 | o'tdi, 00:01 va 08:00 (vaqt surildi) |
| 2.5, 2.6 ★ | 16 | o'tdi (vaqt surildi); «uzildi» faqat serverdan keyin chiqdi |
| 2.7 | 16 | **xato**, Q-2; keyin kodda tuzatildi, qayta ko'rilmagan |
| 2.8 ★, 2.9, 2.10 | 16 | o'tdi (vaqt surildi) |
| 2.11 | 16 | o'tdi |
| 2.12 ★ | 16 | o'tdi, to'rtala soatda taymer haqiqiy yarim tungacha |
| 2.13 | 16 | o'tdi, lekin emulyator qayta yonganda soatni o'zi to'g'riladi; soat xatosi bilan yonishi ko'rilmadi |
| 2.14 | 16 | o'tdi |
| 2.15 ★, 2.16 ★ | 16 | o'tdi (telefonda Numea, ekranda Tonga vaqti) |
| 2.17, 2.18, 2.19 | 16 | o'tdi: dars 24-dekabrga yozildi, telefon mintaqasida 23-dekabr edi |
| 2.20 | 9 | o'tdi |
| 3.1 ★ | 16 | o'tdi, sekundigacha to'g'ri |
| 3.2 | 16 | o'tdi: ikkinchi yorug'lik jonli; uchinchisi faqat `showCard` bilan. Tovushsizligi avtomatik testda |
| 3.3 | 16 | o'tdi |
| 3.4 | 16 | o'tdi, dars boshqa qurilmada tugaganda. Shu telefonda karta turganda dars tugatish ko'rilmadi |
| 3.5 | 9 | o'tdi |
| 3.5a | 16 | o'tdi |
| 3.6 ★ | 16, 13 | 59:59 dan boshlanishi va sanashi o'tdi; oxiri **xato**, Q-2; keyin kodda tuzatildi, qayta ko'rilmagan |
| 3.7 | 13 | o'tdi: internetsiz 23:00:00 da boshlandi. Internetsiz 00:00 jonli ko'rilmadi |
| 3.8 | 9, 13 | o'tdi: uz, ru, tj; shrift 1.0–2.0; qorong'i mavzu. «Hammasini tozalash»: 7 kun qoldi, 6 kun ketdi |
| 4.1 ★ | 16 | o'tdi, 23 daqiqada ham Telegram yo'q |
| 4.2 ★ | 13, 9 | o'tdi: 15 daqiqadan keyin Telegram, internet va qayta signaldan keyin ikkinchisi yo'q |
| 4.3 | 16 | o'tdi: 23:54 dagi eslatma 23:59:13 da Telegramga o'tdi |
| 4.4, 4.5, 4.8 ★ | server | o'tdi |
| 4.6, 4.7 | 13 | o'tdi |
| 4.9 | 16 | o'tdi (1.3 bilan bir xil sinov) |
| 5.1 ★, 5.2 | 16, 13 | **xato**, Q-1; tuzatilgan yig'mada o'tdi (16) |
| 5.3 ★, 5.6 ★ | 16, 13, 9 | o'tdi |
| 5.4 | 13 | o'tdi |
| 5.5 | 9 | o'tdi |
| 5.7 ★ | 13, 9 | o'tdi, muddatdan 1 soniya keyin |
| 5.8 | 9 | **xato**, Q-3; keyin kodda tuzatildi, qayta ko'rilmagan. Topshiriqlar sahifasi ko'rilmadi |

### Avtomatik testlar

| Test | Natija |
|---|---|
| Server, 3-bo'limdagi 6 fayl (SQLite) | 145 o'tdi, 87 PostgreSQL kutib o'tkazildi |
| Shu testlarning PostgreSQL qismi, alohida bazada | platforma 72, Android 89 o'tdi, 3 tadan o'tkazildi |
| Android JVM, direct va play | 1187 va 1106 o'tdi; tuzatishdan keyin ham |
| Qurilmada `StreakCardTest` va `SmartStudyProtocolTest` | 9 va 13 da o'tdi. 16 da bittasi yiqildi |

16 da yiqilgani testning xatosi edi: Android 16 har bir bildirishnomaga 3 kunlik muddat beradi, test 0 kutgan. Tuzatildi, endi o'tadi.

## Lab vositasi va yo'riqnomaga tuzatishlar

`lab_backend.py` da tuzatildi:

- signal Firebase kabi ilovaga 20 soniya internet ochadi (`tempwhitelist`), aks holda Android 15+ fondagi ilovani to'sadi;
- `reminder` Telegramga ketgan kundan keyin ham takrorlanadi;
- `presence --state kept` yangi hisobda birinchi martadayoq to'g'ri ishlaydi (avval «bugun o'qidi» bo'lib qolardi);
- bo'sh ulanish 330 soniya ushlanadi.

Yo'riqnomada yetishmaydi:

- **Lab HTTP/2 da ishlashi kerak**, production shunday. HTTP/1.1 da Android 16 ilova yopilgach ulanishlarni uzadi, eslatma bir necha marta
  yiqiladi va 5.7 ham yolg'ondan yiqiladi. Men serverni Hypercorn orqali yoqdim, xato yo'qoldi. Loyihaga hali qo'shilmagan.
- 5.1 uchun serverda `ANDROID_LI_ONBOARDING_ENABLED` va `COURSE_REMINDER_OPTIN_ENABLED` ochiq bo'lsin, aks holda eski taklif oynasi chiqadi.
- Kechki karta uchun hisobga **kunduzgi** mintaqada kirish kerak: kechqurun kirgan zahoti eski mahalliy eslatma kunni band qiladi.
- API 28 da `date @…` soatni noto'g'ri qo'yadi, `date -u MMDDhhmmYYYY.ss` ishlaydi. `cmd alarm` va `airplane-mode` ham yo'q.

## Muhit

MacBook Air, arm64, 16 GB. AVD: `hsk_presence_36`, `_33`, `_28` (Google APIs, 1080×2400). Google Play services o'chirilgan. Lokal server va bo'sh baza,
sun'iy hisoblar 990000001–990000035. Production'ga faqat bosh sahifa, `/health` va ulanish turi (HTTP/2) uchun bir necha so'rov ketdi.
