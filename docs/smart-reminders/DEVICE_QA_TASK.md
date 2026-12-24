# Smart eslatma, vidjet va taymerni lokalda sinash

Branch: `claude/exciting-newton-4mi1dx`, [PR 497](https://github.com/akbarholturaev11-lang/HSK-AI-Bot/pull/497). Hammasi bitta yig'mada:

1. **Telefon soati (X8):** soati xato telefonda va Android 8–13 da ham Smart eslatma chiqadi.
2. **Vidjet va karta:** vidjet kunni o'zi hisoblaydi, kechqurun kuchayadi; «Seriyani saqlash uchun» taymeri.
3. **Platforma tanlash (D43):** eslatma ishlatilayotgan ilovaga boradi, Telegram zaxira.
4. **Noto'g'ri mintaqa (D44):** telefonda Moskva tanlangan, soat qo'lda Toshkentga qo'yilgan bo'lsa, kun Toshkentniki bo'ladi.
5. **Mayda tuzatishlar:** vidjet qo'shish oynasi, sinov muddati, xabarlar sanasi, qisqa ruxsat tugashi (8-bo'lim).

Bu yerda haqiqiy Telegram, haqiqiy hisob va production server ishlatilmaydi. Server kompyuterda turadi, Telegram xabari
faqat server jurnaliga yoziladi.

Unit va server testlari o'tgan. Lab buyruqlari serverda, soxta telefon bilan sinalgan. **Emulyator va haqiqiy telefonda
hali hech narsa ko'rilmagan.**

## 0. Qoidalar

- `main` ga push va merge yo'q. Production kalitlarini yoqma, haqiqiy hisobda dars tugatma.
- Shart, vaqt va matnlarni o'zgartirma. Xato topsang, dalil bilan yoz; kod xatosini shu branchda tuzatsang, testini ham yoz.
- Ko'rilmagan narsani «o'tdi» deb yozma: «ko'rilmadi» va sababini yoz.
- Kechqurunni ko'rish uchun **vaqt mintaqasini** o'zgartir. Soatning o'zi faqat 4, 5.3 va 5.4-bo'limlarda suriladi.
- Emulyator obrazi **Google APIs** bo'lsin, «Google Play» emas: eslatma signalini yuborish uchun `adb root` kerak.

## 1. Tayyorgarlik (bir marta)

**1.1 Kod**

```bash
git fetch origin claude/exciting-newton-4mi1dx && git checkout claude/exciting-newton-4mi1dx && git pull
```

**1.2 Emulyator.** Asosiysi API 36, keyin API 33 va API 28. Tez ishlaydigan sozlama:
[`panda-widgets-icons/DEVICE_QA_TASK.md`](panda-widgets-icons/DEVICE_QA_TASK.md), 1-bo'lim. Quyida port `emulator-5580`.

```bash
export ANDROID_SERIAL=emulator-5580
```

```bash
adb root
```

**1.3 Sertifikat.** `android/README.md`, «Lab», 1-qadam (`~/hsk-lab-tls`). Keyin:

```bash
export LAB=~/hsk-lab-tls
```

**1.4 Bo'sh baza.** Faqat shu sinov uchun yangi baza, boshqa ish bazasi emas. Port va foydalanuvchini o'zingnikiga mosla.

```bash
createdb -h 127.0.0.1 -p 55439 -U postgres hsk_android_lab
```

```bash
export LAB_DATABASE_URL=postgresql+asyncpg://postgres@127.0.0.1:55439/hsk_android_lab
```

**1.5 Ilova.** Bitta yig'ma hamma bo'limga yetadi. Imzo kaliti kerak emas.

```bash
cd android && ./gradlew :app:assembleDirectDebug :app:assembleDirectDebugAndroidTest -PPOMP_QA_API_ORIGIN=https://10.0.2.2:8443 -PPOMP_QA_TRUSTED_CA=$LAB/ca.pem && cd ..
```

```bash
adb install -r android/app/build/outputs/apk/direct/debug/*.apk
```

```bash
adb install -r android/app/build/outputs/apk/androidTest/direct/debug/*.apk
```

**1.6 Server.** Alohida terminalda, repo ildizida. Kalitlar faqat shu lokal serverda yoqiladi.

```bash
SMART_REMINDER_PLATFORM_CHOICE_PERCENT=100 ANDROID_STREAK_COUNTDOWN_ENABLED=true ANDROID_STREAK_COUNTDOWN_ALLOWED_USERS='*' LEARNER_ZONE_FIX_ENABLED=true \
.venv/bin/python android/tools/lab/lab_backend.py --signing-secret $LAB/signing.secret \
  serve --tls-dir $LAB --smart --adb "$(which adb)" --wake-serial $ANDROID_SERIAL
```

Jurnalda qaraladigan qatorlar:

| Qator | Ma'nosi |
|---|---|
| `SMART WAKE sent to the phone` | Vaqt keldi, telefonga signal ketdi |
| `SMART WAKE NOT sent` | Signal ketmadi: `adb root` yoki port noto'g'ri |
| `SMART TELEGRAM 990000001: …` | Eslatma Telegramga ketdi (faqat yozuv) |
| `SMART accounts: …` | Hisoblar holati yoki nega rejalanmagani |

**1.7 Hisob.** Yana bitta terminalda «bot»:

```bash
.venv/bin/python android/tools/lab/lab_backend.py --signing-secret $LAB/signing.secret approver --adb "$(which adb)" --serial $ANDROID_SERIAL
```

Ilovani och, Telegram orqali kirishni bos, keyin:

```bash
adb shell 'log -t HskLab "approve 990000001 Lab A"'
```

Kirgach, bildirishnomaga **ruxsat ber** va Kursni bir marta och.

## 2. Bitta eslatmani chiqarish

Hamma sinov shu uch qadamdan iborat.

1. Mintaqani tanla va ilovani och (server mintaqani shundan biladi).

```bash
adb shell cmd alarm set-timezone Asia/Tashkent
```

2. Hisobni «seriyasi bor, bugun dars yo'q» holatiga qo'y.

```bash
.venv/bin/python android/tools/lab/lab_backend.py --signing-secret $LAB/signing.secret presence --telegram-id 990000001 --state kept --zone Asia/Tashkent
```

3. Eslatmani 3 daqiqadan keyinga qo'y. Mintaqa 1-qadamdagi bilan bir xil bo'lsin. Buyruq telefon javobini
   kutadi (10 soniyacha), shuning uchun internet yoqilgan bo'lsin.

```bash
.venv/bin/python android/tools/lab/lab_backend.py --signing-secret $LAB/signing.secret reminder --telegram-id 990000001 --zone Asia/Tashkent --minutes 3 --adb "$(which adb)"
```

Qayerga ketganini istalgan payt ko'rish:

```bash
.venv/bin/python android/tools/lab/lab_backend.py --signing-secret $LAB/signing.secret reminder --telegram-id 990000001 --show
```

**Bir kunda telefon bitta eslatma ko'rsatadi.** Keyingi sinov uchun ilovani tozalab, boshqa hisob bilan kir
(`990000002`, `990000003`, … `990000999` gacha), so'ng 1.7 va 2-bo'limni qaytar:

```bash
adb shell pm clear com.pomp.hskai.qa
```

| Ko'rinsa | Sababi |
|---|---|
| `foundation_required` | 2-qadam (`presence`) qilinmagan |
| `course_day_mismatch` | Emulyator mintaqasi buyruqdagidan boshqa, yoki ilova undan keyin ochilmagan |
| `personal_time_passed` | Vaqt o'tib ketgan, `reminder` ni qaytar |
| `the phone has not reported` | Bildirishnomaga ruxsat yo'q yoki signal yetmayapti |

## 3. Avtomatik testlar

Server (repo ildizida, SQLite; bir necha daqiqa):

```bash
.venv/bin/python -m pytest -q tests/test_smart_reminder_platform.py tests/test_smart_reminder_android.py tests/test_streak_countdown.py tests/test_home_presence.py tests/test_learner_zone.py tests/test_native_account_lifecycle.py
```

Android, ikkala variant:

```bash
cd android && ./gradlew testDirectDebugUnitTest testPlayDebugUnitTest && cd ..
```

Emulyatorda karta va eslatma yo'li:

```bash
adb shell pm grant com.pomp.hskai.qa android.permission.POST_NOTIFICATIONS
```

```bash
adb shell am instrument -w -e class com.pomp.hskai.core.notify.StreakCardTest,com.pomp.hskai.core.notify.SmartStudyProtocolTest#concurrentTriggersPersistBeforeActualNotify com.pomp.hskai.qa.test/androidx.test.runner.AndroidJUnitRunner
```

`showTheCardToAPerson` so'ralmasa o'tkazib yuboriladi, bu xato emas. API 28 da `pm grant` kerak emas.

## 4. 1-ish: telefon soati

Soatni surish (`-60` = 1 daqiqa orqada, `+1200` = 20 daqiqa oldinda). Avval eslatmani qo'y, keyin soatni sur.
Lab sertifikati soat orqaga surilgandagi vaqtdan oldin yaratilgan bo'lsin, aks holda ilova serverga ulanmaydi.

```bash
adb root && adb shell settings put global auto_time 0
```

```bash
adb shell date @$(( $(date +%s) - 60 ))
```

Tiklash:

```bash
adb shell date @$(date +%s) && adb shell settings put global auto_time 1
```

| № | Nima | Kutilgan |
|---|---|---|
| 1.1 | Soat to'g'ri, API 36 | Eslatma vaqtida telefonda bitta xabar, `SMART TELEGRAM` yo'q |
| 1.2 ★ | Soat to'g'ri, **API 33 va API 28** | Xuddi shunday. Ilgari bu Androidlarda har bir Smart eslatma rad etilardi |
| 1.3 ★ | Soat 1 daqiqa orqada | Eslatma chiqadi |
| 1.4 | Soat 20 daqiqa orqada | Eslatma chiqadi |
| 1.5 | Soat 20 daqiqa oldinda | Eslatma chiqadi |

Har birida `--show`: `android: client_posted_unverified`.

## 5. 2-ish: vidjetlar

Uchala vidjetni (2×1, 2×2, 4×2) bosh ekranga qo'y. Vaqti mos mintaqani topish (`21` o'rniga kerakli soat):

```bash
python3 -c "import datetime as d,zoneinfo as z; print([n for n in sorted(z.available_timezones()) if '/' in n and not n.startswith('Etc') and d.datetime.now(z.ZoneInfo(n)).hour==21][:6])"
```

Mintaqani o'zgartirgach ilovani och, keyin `presence` ni o'sha mintaqa bilan ber va ilovani yana bir marta ochib yop.

### 5.1 Kun va yarim tun

| № | Nima | Kutilgan |
|---|---|---|
| 2.1 | Dars tugadi, ilovada 20 daqiqa o'tirib, keyin chiqildi | Vidjet «bajarildi» holatida, kunlik Panda o'zgarmaydi |
| 2.2 | Kunduzi 3 soat internetsiz | Son va ko'rinish qoladi |
| 2.3 | 00:01, internet bor | Son va yangi kun ko'rinishi |
| 2.4 ★ | 00:01 va 08:00, internetsiz, kecha o'qilgan (`secured`) | Son o'sha, sokin ko'rinish |
| 2.5 | 00:01, internetsiz, kecha o'qilmagan, muzlatish bor (pastdagi buyruq) | Son o'sha, muzlagan ko'rinish |
| 2.6 ★ | 00:01, internetsiz, kecha o'qilmagan, muzlatish yo'q (`kept`) | Son yo'q, lekin «uzildi» yozilmaydi. Internet kelgach «uzildi» chiqadi |
| 2.7 | Ekran 23:30 dan 00:20 gacha o'chiq | Yoqilganda manfiy vaqt ko'rinmaydi |

Zaxiraga muzlatish qo'shish (`presence` dan keyin):

```bash
.venv/bin/python android/tools/lab/lab_backend.py --signing-secret $LAB/signing.secret quests --telegram-id 990000001 --state full-reserve
```

### 5.2 Kechki soatlar (`kept`, `--study-time 21:00`)

| № | Nima | Kutilgan |
|---|---|---|
| 2.8 ★ | 16:00, 20:00, 22:00, 23:00 | Har safar bir pog'ona kuchliroq, hech qachon sokinroq emas |
| 2.9 | Kecha muzlatish ishlatilgan (`frozen`) | 20:00 gacha muzlagan, keyin kechki ko'rinish |
| 2.10 | Seriya 0 (`empty`) | Soatlar hech narsani o'zgartirmaydi |
| 2.11 | Karta surib yopildi | Vidjet sokinlashmaydi |

### 5.3 Soati xato telefonda vidjet (soatni 4-bo'limdagidek sur)

| № | Nima | Kutilgan |
|---|---|---|
| 2.12 ★ | Soat 5 va 20 daqiqa oldinda, 5 va 20 daqiqa orqada | Son va ko'rinish joyida, taymer haqiqiy yarim tungacha sanaydi |
| 2.13 | Soat xato, telefon internetsiz qayta yoqildi | Son va ko'rinish joyida |
| 2.14 | Shundan keyin internetsiz soat yana surildi | Son joyida, faqat taymer yo'q. Internet kelgach qaytadi |

### 5.4 Noto'g'ri mintaqa, soat qo'lda to'g'rilangan

Telefon Moskvani ko'rsatadi, ekrandagi soat esa Toshkentniki. O'quvchining kuni ekrandagi soat bo'yicha bo'lishi kerak.

```bash
adb root && adb shell settings put global auto_time 0 && adb shell cmd alarm set-timezone Europe/Moscow
```

```bash
adb shell date @$(( $(date +%s) + 7200 ))
```

Ilovani och, keyin `presence` va `reminder` ni **`--zone Asia/Tashkent`** bilan ber. Kechqurunni ko'rish uchun juftlikni
almashtir: 5-bo'lim boshidagi buyruq bilan hozir soat 21 bo'lgan mintaqani (`--zone` ga shu) va soat 19 bo'lganini
(telefonga shu) top, soat baribir +7200.

| № | Nima | Kutilgan |
|---|---|---|
| 2.15 ★ | Eslatma | Telefonda, ekrandagi soat bo'yicha o'z vaqtida |
| 2.16 ★ | Ekranda 21:00 (19:00 lik mintaqa tanlangan) | Vidjetda kechki ko'rinish, kartadagi taymer ekrandagi 00:00 gacha |
| 2.17 | Ekranda 00:01 | Vidjetda yangi kun, 02:00 da emas |
| 2.18 | Dars tugatildi, Kurs va Profil | Bugungi kun belgilanadi, son bittaga oshadi |
| 2.19 | Mintaqa to'g'rilandi va avtomatik vaqt yoqildi, ilova ochildi | Hammasi odatdagidek, son o'zgarmaydi |
| 2.20 | Server `LEARNER_ZONE_FIX_ENABLED` siz | Hozirgidek: kun telefondagi mintaqa bo'yicha |

Oxirida 4-bo'limdagi tiklash buyrug'ini ber.

## 6. 2-ish: taymer va karta

Mahalliy vaqti 20:00–23:00 bo'lgan mintaqada 2-bo'limdagidek `kept` holatda eslatma chiqar.

| № | Nima | Kutilgan |
|---|---|---|
| 3.1 ★ | Eslatma 20:00 dan keyin keldi | Yuradigan vaqtli qizil karta, Panda o'ngda, vaqt yarim tungacha |
| 3.2 | 10 va 20 daqiqadan keyin | Panda yorug'ligi almashadi, tovush va titrash yo'q |
| 3.3 | Karta bir marta surildi | Ketadi va qaytmaydi |
| 3.4 | Karta turganda dars tugatildi | Karta va vidjetdagi vaqt darrov ketadi |
| 3.5 | Zaxirada muzlatish bor (5.1 dagi `full-reserve`) | Karta emas, oddiy eslatma |
| 3.5a | Oxirgi muzlatish kecha ketgan (`presence --state frozen`) | Karta chiqadi |
| 3.6 ★ | 23:00, vidjetlar | Uchalasida 59:59 dan sanaydi, son joyida; 00:00 da yo'qoladi, «−00:05» hech qachon ko'rinmaydi |
| 3.7 | 23:00–00:00 internetsiz (22:00 dan keyin ilova bir marta ochilgan) | Vaqt yuraveradi |
| 3.8 | Shrift 1.3 va 2.0, uz/ru/tj, qorong'i mavzu | Matn kesilmaydi, Panda ustiga chiqmaydi |

Kartani kutmasdan ko'rish (`light` 0, 1, 2 — yorug'lik, `days` — kun):

```bash
adb shell am instrument -w -e class com.pomp.hskai.core.notify.StreakCardTest#showTheCardToAPerson -e showCard true -e light 0 -e days 7 com.pomp.hskai.qa.test/androidx.test.runner.AndroidJUnitRunner
```

`days 7` bilan «Hammasini tozalash» kartani olmaydi (Android 13+; Android 15+ li Samsung, Tecno, Infinix va Itel'da oladi),
`days 6` bilan oladi. Bosilsa ilova ochiladi va karta ketadi.

## 7. 3-ish: platforma tanlash

| № | Qanday qilinadi | Kutilgan |
|---|---|---|
| 4.1 ★ | Ilova ochilgan, 2-bo'lim | Faqat telefonda. 20 daqiqada ham `SMART TELEGRAM` yo'q |
| 4.2 ★ | `reminder` dan keyin, vaqtidan oldin samolyot rejimi yoqildi | 15 daqiqadan keyin `SMART TELEGRAM`. Internet yoqilsa ham telefonda ikkinchi eslatma **chiqmaydi** |
| 4.3 | Xuddi shu, mahalliy vaqti 23:31–23:50 bo'lgan mintaqada | Telegram 5 daqiqadan keyin |
| 4.4 | `reminder … --unopened` (ilova 8 kun ochilmagan) | Telegram, o'z vaqtida |
| 4.5 | `reminder … --only telegram` (o'quvchi o'zi tanlagan) | Telegram, ilova ishlatilayotgan bo'lsa ham |
| 4.6 | `reminder … --only android`, keyin samolyot rejimi | Telegramga **ketmaydi** |
| 4.7 | Tizim sozlamasida bildirishnomani o'chir, keyin `reminder … --no-phone` | Telegram |
| 4.8 ★ | Serverni `SMART_REMINDER_PLATFORM_CHOICE_PERCENT` siz qayta yoq | Hammasi hozirgidek: Telegram |
| 4.9 | 4.1, soat 1 daqiqa orqada | Telefonda chiqadi, Telegramga ketmaydi |

```bash
adb shell cmd connectivity airplane-mode enable
```

```bash
adb shell cmd connectivity airplane-mode disable
```

`airplane-mode` buyrug'i API 30 dan boshlab bor; eskisida emulyator sozlamasidan yoq.

Emulyatorda qilib bo'lmaydigan to'rttasi faqat 3-bo'limdagi avtomatik testda tekshiriladi: telefon «ko'rsata olmadim»
dedi, ruxsat olib javob bermadi, zaxiradan oldin dars tugadi, ikki server bir vaqtda.

## 8. Mayda tuzatishlar

Sinov muddati, qisqa ruxsat va xabarlarni qo'yib beradigan buyruq (`--state trial`, `short` yoki `messages`):

```bash
.venv/bin/python android/tools/lab/lab_backend.py --signing-secret $LAB/signing.secret account --telegram-id 990000001 --state trial --minutes 4500
```

| № | Qanday qilinadi | Kutilgan |
|---|---|---|
| 5.1 ★ | Yangi hisob, onboardingda vidjet taklifi, tizimning «qo'shish» oynasi | Oynada va'da qilingan Panda. «Hisobni ulang» yozuvi yo'q |
| 5.2 | Hisob ulangan, Profildan vidjet qo'shish | Oynada o'quvchining o'z ko'rinishi |
| 5.3 ★ | `--state trial --minutes 4500`, Profil. API 36, **33 va 28** | «Sinov davri» kartasi va «4 kun qoldi» ko'rinadi. Ilgari Androidda umuman chiqmasdi |
| 5.4 | `--state trial --minutes 300` | «5 soat qoldi» |
| 5.5 | Yangi hisob, onboarding ichida sinovni boshlash | Tasdiq sahifasi chiqadi (ilgari o'tkazib yuborilardi) |
| 5.6 ★ | `--state messages`, Xabarlar. API 33 va 28 | Ikkalasida sana bor, yangisi tepada |
| 5.7 ★ | `--state short --minutes 3`, Profilni och va kut. API 33 va 28 | 3 daqiqada ekran o'zi yangilanadi |
| 5.8 | 5.3, 5.7 va Topshiriqlar sahifasi, soat 20 daqiqa oldinda | Qolgan vaqtlar to'g'ri soatdagidek |

## 9. Haqiqiy telefon

Lab faqat emulyatorga ulanadi. Samsung, Xiaomi yoki Tecno'da hozir 6-bo'limning oxiridagi `showTheCardToAPerson` ni
ko'rsa bo'ladi. Yopiq ilovani 15 daqiqada uyg'otishi va jonli vidjet kechasi reliz chiqib, egasi o'z hisobiga kalit
ochganda tekshiriladi (`SMART_REMINDER_PLATFORM_CHOICE.md`).

## 10. Hisobot

Har qator uchun: raqami, qurilma va Android versiyasi, **o'tdi / xato / ko'rilmadi**, rasm. ★ qatorlar birinchi, video bilan.
Xatoga qo'shib yubor: `--show` natijasi, server jurnalidagi `SMART` qatorlari va

```bash
adb logcat -d | grep -E "SmartStudyQA|FATAL|ANR"
```

Oxirida emulyatorni o'chir, `hsk_android_lab` bazasi va `~/hsk-lab-tls` ni o'zing yaratgan bo'lsang, o'chirib tashla.
