# Vidjet, ikonka va dars vaqtini emulyatorda sinash: lokal agent uchun vazifa

Maqsad: uch ishni bitta PR'da birga sinash.

1. **Vidjet va ikonka:** 2×1 va 4×2 vidjetlar, 9 ta launcher ikonkasi, vidjetdan darsga qaytish.
2. **Dars vaqti (ALR-31):** birinchi kun ekrani ertangi vaqtni taklif qiladi, o'quvchi uni o'zgartira
   oladi, vidjet esa shu vaqtga darhol moslanadi.
3. **Birinchi o'qish kuni:** birinchi dars o'zi ochiladi, Starter 0 esa birinchi kun hisoblanadi (5.6-bo'lim).

Birinchi sinov API 36 da o'tdi va ikkita xato topdi. Ikkalasi tuzatildi, endi **avval shularni qayta
tekshir** (branchni yangilab, APK'ni qayta yig'ib):

| № | Qadam | Kutilgan |
|---|---|---|
| T1 ★ | HSK 1, 3-qism «Takrorlash»ni och, oxirigacha ishla | 14 ta karta: 11 ta dars + 3 ta yakuniy savol. Yakunlansa, 4-qism ochiladi. UZ, RU, TJ da |
| T2 ★ | Ikonka almashadigan holatga o'tkaz (3-bo'lim), uy ekranini videoga ol | Bir lahza bo'sh qolip emas, Panda va "HSK AI — Panda" ko'rinadi, keyin odatdagi karta. Bir lahzalik almashishning o'zi Android qoidasi, uni o'chirib bo'lmaydi |
| T3 | HSK 3.0, HSK 1, 27-qism, juftlash kartasi: 星期日 va 星期天 | Ikkalasining tarjimasi bir xil; qaysi birini bossang ham to'g'ri |
| T4 | Tojikcha, HSK 3.0, HSK 2, 34-qism, 1-bo'limdagi 7-karta: ikki marta «давидан» | Ikkalasi ham to'g'ri, bosilgani yashil bo'ladi |

T3 va T4 da darslarni ochish uchun lab hisobida HSK 3.0 yoqilgan bo'lishi kerak; yoqa olmasang,
"bajarilmadi" deb yoz: bu ikkisi avtomatik testlarda o'tgan.

O'qish tartibi: `CLAUDE.md`, `AGENTS.md`, `ANDROID_CONTEXT.md`, `android/README.md` ("Lab" bo'limi),
[`HOME_PRESENCE_CONTRACT.md`](HOME_PRESENCE_CONTRACT.md) (holatlar jadvali §5, ikonka §10, xavflar §12),
[`openspec/changes/study-time-moment/`](../../../openspec/changes/study-time-moment/) (dars vaqti).

Vaqt kam bo'lsa, tartib shunday: 2-bo'lim va 5.1 (API 36) → 3-bo'limdagi labni ko'tarish → 4-bo'lim 6 va 7 →
5.2–5.4 → 3-bo'limning qolgani → 4-bo'limning qolgani → API 33 va 28.

## 0. Chegaralar

- Faqat o'zing yaratgan emulyator va lokal lab server. Production server, haqiqiy hisob, haqiqiy token,
  to'lov va egasining boshqa AVD'lariga tegma.
- Mahsulot kodini o'zgartirma. Xato topilsa, dalil bilan hisobotga yoz. Faqat sinov vositalarini
  tuzatish mumkin: `HomePresenceLauncherTest.kt`,
  `StreakMomentScreenTest.kt` va `android/tools/lab/lab_backend.py`.
- Emulyator **soatini o'zgartirma**: TLS sertifikati, token va server vaqti bilan farq qilib, kartani
  noto'g'ri "eskirgan" qiladi. O'rniga vaqt mintaqasini almashtir (3-bo'lim).
- `main`ga push, merge, reliz va APK tarqatish yo'q.
- Biror tekshiruv bajarilmasa, "o'tdi" deb yozma: "bajarilmadi" va sababini yoz.

## 1. Tez va barqaror muhit

Alohida port ishlatiladi, shunda egasining emulyatoriga tegilmaydi.

```bash
export ANDROID_SERIAL=emulator-5580
export ANDROID_HOME=${ANDROID_HOME:-$HOME/Library/Android/sdk}   # Linuxda: $HOME/Android/Sdk
export PATH=$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH
ABI=$([ "$(uname -m)" = arm64 ] || [ "$(uname -m)" = aarch64 ] && echo arm64-v8a || echo x86_64)
sdkmanager "system-images;android-36;google_apis;$ABI"
avdmanager create avd -n hsk_presence_36 -d pixel_8 -k "system-images;android-36;google_apis;$ABI"
```

`~/.android/avd/hsk_presence_36.avd/config.ini` ichida: `hw.ramSize=4096`, `hw.cpu.ncore=4`,
`vm.heapSize=512`, `hw.gpu.enabled=yes`, `hw.gpu.mode=host`, `disk.dataPartition.size=8G`.
Kompyuterda 16 GB yoki kam xotira bo'lsa, `hw.ramSize=3072` qil va bir vaqtda bitta emulyator ishlat:
avvalgi o'lchovlarda swap ~10 GB bo'lganda AVD ikki marta qotgan (`ANDROID_CONTEXT.md`).

```bash
emulator -avd hsk_presence_36 -port 5580 -gpu host -memory 4096 -cores 4 \
  -no-boot-anim -noaudio -no-snapshot-save -netdelay none -netspeed full &
adb wait-for-device shell 'while [ "$(getprop sys.boot_completed)" != 1 ]; do sleep 1; done'
for k in window_animation_scale transition_animation_scale animator_duration_scale; do adb shell settings put global $k 0; done
adb shell svc power stayon true
adb shell settings put system screen_off_timeout 1800000
adb shell settings put system accelerometer_rotation 0
adb emu avd snapshot save clean      # keyin tez qaytish: adb emu avd snapshot load clean
```

- Tizim tili **inglizcha** bo'lsin: test launcher dialogidagi "Add to home screen" tugmasini inglizcha
  matni bo'yicha topadi. Ilova tili bunga bog'liq emas.
- Emulyator yuklanayotganda build'larni parallel boshla. Har kichik tuzatishda emulyatorni qayta
  yoqma, `clean` snapshotga qayt.
- `connectedAndroidTest` o'rniga APK'ni bir marta yig'ib, `am instrument` ishlat: ancha tez.
- Ish tugagach faqat o'zingnikini o'chir: `adb -s emulator-5580 emu kill`.

## 2. Avtomatik sinov: 37 ko'rinish × 3 til va 9 ikonka

`HomePresenceLauncherTest` ikkala vidjetni haqiqiy launcherga qo'yadi, har bir holatni haqiqiy
`WidgetStore`ga yozadi, haqiqiy renderer bilan chizadi va launcher ko'rsatgan matnni tekshiradi.
Ikonka uchun esa launcherda doim **bitta** kirish borligini tekshiradi. Uning holat yasash qismi JVM'da
tekshirilgan (37 ko'rinish va 9 ikonka chiqadi), launcher qismi hali biror marta ishga tushirilmagan:
yiqilsa, avval testning o'zini tekshir.

```bash
cd android
./gradlew :app:assembleDirectDebug :app:assembleDirectDebugAndroidTest \
  -PPOMP_QA_API_ORIGIN=https://hsk-android-ci.invalid
adb uninstall com.pomp.hskai.qa; adb uninstall com.pomp.hskai.qa.test
adb install -r app/build/outputs/apk/direct/debug/*.apk
adb install -r app/build/outputs/apk/androidTest/direct/debug/*.apk
adb shell am instrument -w -r -e presenceHost true \
  -e class com.pomp.hskai.widget.HomePresenceLauncherTest \
  com.pomp.hskai.qa.test/androidx.test.runner.AndroidJUnitRunner
adb pull /sdcard/Android/data/com.pomp.hskai.qa/files/home-presence-qa ./presence-qa-36
```

Chiqadigan rasmlar: `looks-uz.png`, `looks-ru.png`, `looks-tg.png` (har birida 37 ko'rinish, 4×2 ustida,
2×1 ostida) va `icon-<nom>-home.png`, `icon-<nom>-drawer.png`. Ularni **ko'zing bilan** ko'r va
[`gallery/`](gallery/) bilan solishtir:

- matn kesilmagan, "…" yo'q, so'z o'rtasidan bo'linmagan, rasm ustiga chiqmagan;
- Panda yuzi, og'zi va qo'lidagi narsa ko'rinadi; pastda bo'sh yoriq yo'q;
- kunlar qatori to'g'ri: o'qilgan, muz, tiklangan, bo'sh, bugun;
- ikonka doira va kvadrat niqobda kesilmagan, kichik o'lchamda ham holati tushunarli.

Keyin xuddi shu testni **API 33** (`android-33;google_apis`) va **API 28** (`android-28;google_apis`) da
qaytar: ikonka almashtirish yo'li API 33 da boshqacha, API 28 da burchak va shrift tushib qolishi kutilgan
(§12). Xotira yetsa, ikkinchi emulyatorni `-port 5582` bilan parallel yoq. API 36 da Play yig'masini ham
bir marta o'tkaz (`assemblePlayDebug`, `assemblePlayDebugAndroidTest`).

## 3. Jonli sinov: server → vidjet → ikonka → dars

Lab'ni `android/README.md` "Lab" bo'limidagidek ko'tar (sertifikat, bo'sh Postgres, QA release build:
`-PPOMP_QA_API_ORIGIN=https://10.0.2.2:8443 -PPOMP_QA_RELEASE=1 -PPOMP_QA_TRUSTED_CA=$LAB/ca.pem`).
Avval 2-bo'limdagi QA debug APK'ni o'chir. O'zgaruvchan ikonka va dars vaqti savoli faqat shu lokal serverda yoqiladi
(`SMART_REMINDER_ENABLED` bo'lmasa, birinchi kun ekrani vaqtni so'ramaydi):

```bash
SMART_REMINDER_ENABLED=true \
ANDROID_DYNAMIC_APP_ICON_ENABLED=true ANDROID_DYNAMIC_APP_ICON_ALLOWED_USERS='*' \
.venv/bin/python android/tools/lab/lab_backend.py --database-url $DB \
  --signing-secret $LAB/signing.secret serve --tls-dir $LAB --hold-file $LAB/hold.txt
```

`approver --serial $ANDROID_SERIAL` bilan Lab A (990000001) hisobiga kir, Course'ni bir marta och,
ikkala vidjetni launcherning **Widgets** ro'yxatidan qo'lda qo'y (nomi, tavsifi va namunasi uch tilda
to'g'rimi, tekshir). Holatni server orqali o'zgartirish:

```bash
.venv/bin/python android/tools/lab/lab_backend.py --database-url $DB --signing-secret $LAB/signing.secret \
  presence --telegram-id 990000001 --state frozen --zone "$(adb shell getprop persist.sys.timezone | tr -d '\r')" --study-time 09:00
```

`--study-time`ga emulyatordagi mahalliy vaqtdan taxminan 10 daqiqa oldingi vaqtni yoz: kechroq bo'lsa,
`kept` va `frozen` keyingi bosqichga o'tib ketadi. Buyruqdan keyin ilovani och (yangi javob olinadi) va Home bos: vidjet va ikonka shu payt yangilanadi.
Serverning shu 9 holatga javobi haqiqiy Postgres bilan tekshirilgan; qurilmadagi natija tekshirilmagan.

| `--state` | Kutilgan karta | Ikonka |
|---|---|---|
| `empty` | "Asoslardan boshlaymiz" | oddiy |
| `kept` | vaqtga qarab: tinch → kutyapti → kech → xavf → oxirgi | oddiy → kutyapti → kech tushdi → xavf |
| `secured` | sariq karta, 5 kun, bugun belgilangan | oddiy |
| `frozen` | muz ichidagi Panda, kecha muz belgisi (dars vaqtining 33% igacha) | muzlatilgan |
| `repairable` | "12 kunni qaytaramizmi?" | tiklash |
| `broken` | "Seriya uzildi. Yangisini boshlaymizmi?" | oddiy |
| `away-week` | uxlayotgan, choyli yoki "Ierogliflar…" | tanaffus 1 |
| `away-month` | soyabonli, eshik taqillatayotgan yoki kitobli | tanaffus 2 |
| `away-season` | durbinli, mo'ralayotgan yoki "Yangidan…" | tanaffus 3 |

**Kun bosqichlari.** Ulush = (hozir − dars vaqti) / (24:00 − dars vaqti); chegaralar 0.33, 0.66, 0.85.
Mahalliy vaqti 22:30 atrofida bo'lgan mintaqani tanla va faqat `--study-time`ni o'zgartir:
22:20 → kutyapti, 21:30 → kech, 19:00 → xavf, 12:00 → oxirgi, 23:30 → tinch.

```bash
adb shell cmd alarm set-timezone Pacific/Kiritimati
```

**Bosqichning o'zi almashishi.** Dars vaqtini chegara 2–3 daqiqadan keyin keladigan qilib qo'y, ilovani
yop va kut: karta hech narsa bosmasdan almashishi kerak (30 s zaxira + tizim kechikishi). T — chegara
daqiqasi, f — ulush:

```bash
python3 -c "T=22*60+33; f=.33; s=(T-f*1440)/(1-f); print('%02d:%02d' % divmod(round(s), 60))"
```

**Yarim tun.** Mahalliy vaqti 23:55 atrofida bo'lgan mintaqada kut: 00:00 dan keyin kechagi son o'rniga
neytral karta, tarmoq bo'lsa 45 daqiqa ichida yangi kun kartasi chiqadi. `adb shell dumpsys jobscheduler`
da bitta davriy, bitta chegara va ko'pi bilan bitta tiklash ishi bo'lsin.

## 4. Qo'lda o'tiladigan yo'llar

Har biri: qadam, kutilgan, haqiqiy natija, skrinshot. ★ belgilanganlari video bilan (`adb shell screenrecord`).

1. ★ Vidjet → sovuq start → dars → natija → Home: karta darhol "bugun o'qildi" holatida. Ikkinchi dars
   seriyani o'zgartirmaydi.
2. ★ Darsda 2–3 karta ishlab, Home: "Darsni davom ettiramizmi?"; bosilsa aynan o'sha karta ochiladi.
3. Dars ochiq turganda vidjetni bosish: o'sha dars, o'sha qadam, ikkinchi nusxa ochilmaydi. Back tugmasi
   ikki marta orqaga olib ketmaydi.
4. Hisobdan chiqish: darhol neytral karta va oddiy ikonka. Lab B bilan kirish: Lab A ma'lumoti hech qachon
   ko'rinmaydi.
5. Samolyot rejimi va server o'chiq: eski son xavf deb ko'rsatilmaydi, ilova yiqilmaydi, tarmoq qaytsa
   tiklanadi.
6. ★ Yangilash: `origin/main`dan QA release yig' (alohida `git worktree`), o'rnat, ikonkani uy ekraniga va
   papkaga qo'y, eski kvadrat vidjetni ham qo'y; keyin PR build'ini `adb install -r` bilan ustiga o'rnat.
   Ikonka o'rnida, papkada va ochiladigan, eski vidjet ishlaydigan bo'lib qolishi shart.
7. ★ Ikonka almashishi: uy ekrani, papka, dock va drawer'da. O'rnidan ko'chsa, yo'qolsa, ikkita bo'lib
   qolsa yoki "recents"dagi vazifa yopilsa, aniq yoz. Ilova ochiq turganda almashmaydi. Themed icons
   yoqilganda doim HSK AI tuguni ko'rinadi.
8. Qayta yuklash (`adb reboot`): vidjetlar va ikonka holati qaytadi.
9. Tilni almashtirish (uz/ru/tj), `font_scale` 1.0/1.3/2.0, katta display size, qorong'i mavzu,
   5×5 launcher to'ri: matn kesilmaydi.
10. Bildirishnoma bosish, `pomp-hsk-ai-qa://` havolasi va oddiy ikonkadan ochish ishlaydi
    (haqiqiy ekran nomi `MainActivity`dan `AppActivity`ga o'zgargan).
11. Vidjetlarni o'chirish: fon ishlari to'xtaydi. Yana qo'yish: ishlaydi.
12. ★ Eslatma va vidjet birga (server push'i lokal lab'da bo'lmasa, "bajarilmadi" deb yoz):
    eslatma kelganda vidjet ham yangilanadi; dars tugagach eslatma pardadan yo'qoladi; dars ochiq turganda
    eslatmani bosish o'sha darsni qoldiradi; `frozen` holatda eslatma seriya haqida gapiradi.
13. `adb logcat -d | grep -E "FATAL|ANR|RemoteViews|AppWidget"`: ilovaga tegishli xato yo'q.
    Kontent tavsiflari (TalkBack) `uiautomator dump`da bor.

## 5. Dars vaqti (ALR-31)

Kutilgan xulq: birinchi seriya kunidagi ekranning o'z tugmasi ertangi vaqtni aytadi. Vaqt — hozirgina
tugagan darsning mahalliy vaqti, 10 daqiqagacha pastga yaxlitlangan. Bosish uni **yumshoq** saqlaydi,
"Boshqa vaqt" orqali tanlangani **qat'iy** turadi. Vaqti ma'lum o'quvchidan so'ralmaydi.

**5.1 Avtomatik.** Shu paytgacha faqat kompilyatsiya qilingan; `Direct` yig'mada, 2-bo'limdagi APK'lar bilan:

```bash
adb shell am instrument -w -r \
  -e class com.pomp.hskai.feature.moments.StreakMomentScreenTest \
  com.pomp.hskai.qa.test/androidx.test.runner.AndroidJUnitRunner
```

**5.2 Birinchi kun holatiga qaytarish** (3-bo'lim labi, istalgancha takrorlanadi; shu kunning ko'rsatilgan
ekrani ham unutiladi):

```bash
.venv/bin/python android/tools/lab/lab_backend.py --database-url $DB --signing-secret $LAB/signing.secret \
  presence --telegram-id 990000001 --state empty --zone "$(adb shell getprop persist.sys.timezone | tr -d '\r')" --study-time none
```

Keyin ilovani och va bitta darsni oxirigacha ishla. `--state broken --study-time none` esa uzilgandan
keyingi birinchi kunni beradi: ekran u yerda ham so'raydi.

**5.3 Jonli yo'llar.** ★ belgilanganlari video bilan.

| № | Qadam | Kutilgan |
|---|---|---|
| 1 ★ | Birinchi dars → seriyani surib yoqish | Tugmada "Ertaga SS:DD da!", ustida kichik "Boshqa vaqt". Yoqilguncha ikkalasi ham ko'rinmaydi |
| 2 ★ | 4×2 vidjet turgan holda tugmani bosib, Home | Ekran yopiladi. Vidjet soatlik yangilanishni kutmaydi, bir necha soniyada "bugun o'qildi" holatida |
| 3 | Profil → Sozlamalar | "Dars vaqti" qatori o'qish guruhida, "Kunlik maqsad"dan oldin; yonida 2-qadamda saqlangan vaqt |
| 4 ★ | 5.2 ni qaytar → "Boshqa vaqt" → "Ertalab" → "Shu vaqtda!" | Tugma "Ertaga 08:00 da!" ga o'zgaradi. Uni bosish vaqtni ikkinchi marta yubormaydi |
| 5 | O'sha oynada "Boshqa vaqt…" | Tizim soati 24 soatlik. Streak ekranida qorong'i, Sozlamalarda yorug' mavzuda; raqamlar o'qiladi |
| 6 | "Panda o'zi topsin" | Oyna yopiladi, tugma "Ertagacha!" bo'ladi. Sozlamalarda vaqt topilmagan bo'lsa "Panda topadi" |
| 7 ★ | Vaqt va vidjet: `presence --state kept`, keyin Sozlamalarda vaqtni hozirdan 10 daqiqa **oldinga** qo'y, Home; so'ng 1 soat **keyinga** qo'y, Home | Birinchisida karta "kutyapti", ikkinchisida "tinch" holatga darhol o'tadi. Server jurnalida har saqlashdan (`POST …/preferences/study`) keyin bitta `GET …/course/map` |
| 8 | Vaqt ma'lum (`--study-time 09:00`) holatda `broken` → dars | Tugma oddiy "Ertagacha!", "Boshqa vaqt" yo'q |
| 9 | Yarim tundan keyin: mahalliy vaqti 00:00–04:00 bo'lgan mintaqada 5.2 → dars | Tugmada vaqt yo'q ("Ertagacha!"), "Boshqa vaqt" bor, hech narsa saqlanmaydi |
| 10 | Yangi hisobda seriya maqsadi tanlanmagan bo'lsa | Vaqt tugmasidan keyin maqsad ekrani avvalgidek ochiladi |
| 11 | Samolyot rejimi: tugma, keyin Sozlamalardagi oyna | Tugma ekranni yopadi, ilova yiqilmaydi. Oyna ochiq qoladi va xatoni aytadi, vaqt "saqlandi" deb ko'rsatilmaydi |
| 12 | "Shu vaqtda!" ni tez ikki marta bosish, saqlash paytida Back, ekranni burish | Bitta so'rov, yiqilish yo'q |
| 13 | Vidjet yo'q va serverda ikonka o'chiq (`ANDROID_DYNAMIC_APP_ICON_*`siz) holda Sozlamalarda vaqtni saqlash | Ortiqcha `GET …/course/map` yo'q |
| 14 | Eski ilovadan yangilash (4-bo'lim, 6) dan keyin 1- va 3-qadam | Bir xil ishlaydi |

**5.4 Ko'rinish.** Uch tilda streak ekrani va oynani rasmga ol. Kichik telefon (320×568 dp):

```bash
adb shell wm size 640x1136
adb shell wm density 320
```

Tugma, uning ustidagi "Boshqa vaqt" va olov birga, surmasdan ko'rinadi; tugma matni bitta qatorda; olov
raqamni yopmaydi; hafta qatori kesilmaydi. Keyin `font_scale` 1.3 va 2.0 bilan ham ko'r. Oxirida:

```bash
adb shell wm size reset
adb shell wm density reset
```

Bu yerda tekshirilmaydi: Telegram Mini App va iPhone PWA (ularning avtomatik testlari CI'da yuradi,
haqiqiy telefonda egasi ko'radi) va server push eslatmasining o'zi (lab'da push yo'q).

**5.5 X-xatolardan keyingi qayta sinov** (hisobotdagi raqamlar, har biriga o'tdi / yiqildi):

| № | Nima tuzatildi | Qanday sinaladi | Kutilgan |
|---|---|---|---|
| X-1 | Telefon soati serverdan 10 daqiqagacha orqada bo'lsa ham karta ishlaydi | Avto-soatni o'chir, soatni 5 daqiqa orqaga qo'y, ilovani och; keyin 15 daqiqa orqaga | 5 daqiqada: seriya va holat ikonkasi ko'rinadi. 15 daqiqada: "Yangilab olamizmi?" |
| X-2 | 4×2 kartada kunlar va Panda kenglikni bo'lishadi, 2×1 da balandlikni. Shrift fayllari qat'iy qalinlikda | API 28 odatiy launcher; API 36 da 5×5 to'r, 480 va 540 dpi, shrift 2.0; uch til | Bugungi kun va matn Panda ortida emas, so'z o'rtasidan bo'linmagan, API 28 da harflar qalin |
| X-4 | Birinchi kun ekrani kichik telefonda siqilmaydi | 320×568 dp, shrift 1.0, 1.3, 2.0, uch til | Doiralar dumaloq, "kun ketma-ket!" va hafta to'liq; 2.0 da yuqori qismi suriladi |
| X-7 | To'liq ekranli oynalar tizim chizig'i ostiga tushmaydi | 1080×2400, API 35+: yangi panda ochilgan ekran; bosh ekrandan ochilgan seriya, hafta/oy xulosasi, yil yakuni | Pastki tugma to'liq ko'rinadi, tepada kulrang chiziq yo'q |

X-3, X-5 va X-6 o'zgartirilmadi. Avtomatik: `WidgetLookUnlockScreenTest`, `StreakMomentScreenTest`, `HomePresenceLauncherTest`.

**5.6 Birinchi o'qish kuni** (PR 482 shu branchga qo'shildi; yangi, hali hech narsa ko'rmagan lab hisobi bilan):

| № | Qadam | Kutilgan |
|---|---|---|
| B1 ★ | Onboarding, daraja "0 dan" | «Ajoyib! Birinchi darsingizga kirishamiz!» sahifasi yo'q. Starter 0 o'zi ochiladi |
| B2 ★ | Starter 0 ni oxirigacha ishla | 1-kun seriya ekrani chiqadi, birinchi dars uning ortida hali ochilmagan. «Yuqoriga suring» olovning ostida, ekran tubida emas |
| B3 ★ | 4×2 vidjet turgan holda: surib yoq → "Ertaga SS:DD da!" | Vidjet bir necha soniyada "bugun o'qildi". Birinchi dars o'zi ochiladi. Sozlamalar → "Dars vaqti"da shu vaqt turadi |
| B4 | Yangi hisobda B2 → "Boshqa vaqt" → "Ertalab" → "Shu vaqtda!" | Tugma "Ertaga 08:00 da!" ga o'zgaradi, server jurnalida bitta `mode: fixed` |
| B5 | B3 dan keyin birinchi darsni tugat | Seriya ekrani qayta chiqmaydi, kun ikki marta sanalmaydi |
| B6 | Yangi hisob, daraja "0 dan" emas (HSK 2 yoki HSK 3.0) | Server tanlagan dars o'zi ochiladi. Uning oxirida 1-kun ekrani, undan keyin reklama ham, vidjet taklifi ham yo'q |
| B7 | Starter 0 ning oxirgi kartasida samolyot rejimi → "Qayta saqlash" (tarmoq bilan) | Seriya ekrani bir marta chiqadi |

## 6. Natija

`docs/smart-reminders/panda-widgets-icons/DEVICE_QA_REPORT.md` yoz va PR branchiga alohida commit qil:

- muhit: AVD, API, launcher versiyasi, ABI, commit SHA;
- 2-, 3-, 4- va 5-bo'lim jadvali: o'tdi / yiqildi / bajarilmadi;
- har xato: qadamlar, kutilgan, haqiqiy, skrinshot nomi, logcat parchasi, og'irligi;
- 3 ta til jadvali va eng muhim skrinshotlar (ko'pi bilan 16 ta) `device-qa/` papkasida; video va xom
  loglar commit qilinmaydi, faqat yo'li yoziladi. Hisob ma'lumoti va token rasmga tushmasin;
- oxirida bitta xulosa: vidjetlarni chiqarish mumkinmi, dars vaqtini chiqarish mumkinmi, o'zgaruvchan
  ikonkani yoqish mumkinmi, nima to'sadi.

Emulyator Samsung va Xiaomi launcherlarini almashtirmaydi: OpenSpec 5.3 vazifasi shu ikki telefon
sinalmaguncha ochiq qoladi.
