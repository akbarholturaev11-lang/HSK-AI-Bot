# Vazifalar, do'stlar va kunlik rejani emulyatorda sinash: lokal agent uchun vazifa

Branch: `claude/quests-friends-plan-20261222`. U PR 473 (vidjet, ikonka, dars vaqti) ustiga qurilgan, shuning uchun
**hammasi bitta yig'mada** sinaladi. Uchta ish:

1. **Vazifalar:** reja kartasidagi sandiqlar, «Vazifalar» sahifasi (hafta va oy), Kursdagi «Vazifa» tugmasi.
2. **Do'stlar:** reytingdan, kod, QR va havola bilan do'st bo'lish, bloklash, yosh savoli.
3. **Kunlik reja:** o'quvchi tanlagan maqsad rejada o'z o'rnini yo'qotmaydi. Bu qismning **kaliti yo'q**.

Shu paytgacha unit, brauzer va CI emulyator testlari yozilgan; jonli server bilan qurilmada **hali sinalmagan**.

O'qish tartibi: `CLAUDE.md`, `AGENTS.md`, `ANDROID_CONTEXT.md`, `android/README.md` ("Lab"),
`openspec/changes/course-quests-hub/`, `openspec/changes/course-friends/` (yosh qoidasi: `design.md`).

## 0. Chegaralar va muhit

[Vidjet vazifasining](../../smart-reminders/panda-widgets-icons/DEVICE_QA_TASK.md) 0-bo'limi (chegaralar) va
1-bo'limi (emulyator `emulator-5580`) shu yerda ham amal qiladi. Qisqasi:

- faqat o'zing yaratgan emulyator va lokal lab; production, haqiqiy hisob, to'lov, `main`ga push va merge yo'q;
- mahsulot kodini o'zgartirma, xatoni dalil bilan yoz; faqat sinov vositalarini tuzatish mumkin
  (`CourseQuestsScreenTest.kt`, `FriendsScreenTest.kt`, `lab_backend.py`);
- emulyator **soatini** o'zgartirma, vaqt mintaqasini almashtir;
- bajarilmagan narsani "o'tdi" deb yozma.

PR 473 ning o'z vazifasi hali bajarilmagan bo'lsa, ikkalasini shu branchda ketma-ket qil: muhit va lab bitta.

## 1. Avtomatik testlar

```bash
cd android
./gradlew testDirectDebugUnitTest testPlayDebugUnitTest
./gradlew :app:assembleDirectDebug :app:assembleDirectDebugAndroidTest \
  -PPOMP_QA_API_ORIGIN=https://hsk-android-ci.invalid
adb uninstall com.pomp.hskai.qa; adb uninstall com.pomp.hskai.qa.test
adb install -r app/build/outputs/apk/direct/debug/*.apk
adb install -r app/build/outputs/apk/androidTest/direct/debug/*.apk
adb shell am instrument -w -r \
  -e class com.pomp.hskai.feature.course.CourseQuestsScreenTest,com.pomp.hskai.feature.rating.FriendsScreenTest \
  com.pomp.hskai.qa.test/androidx.test.runner.AndroidJUnitRunner
```

Play yig'masida ham bir marta (`assemblePlayDebug`, `assemblePlayDebugAndroidTest`).

Mini App va PWA (repo ildizida, haqiqiy sahifa va soxta server; birinchi marta
`.venv/bin/python -m playwright install chromium webkit`):

```bash
.venv/bin/python -m pytest -q tests/e2e/test_course_quests_web.py tests/e2e/test_course_friends_web.py
PWA_E2E_ENGINE=webkit .venv/bin/python -m pytest -q tests/e2e/test_course_quests_web.py tests/e2e/test_course_friends_web.py
```

## 2. Lab

`android/README.md` "Lab" bo'limidagidek (sertifikat, bo'sh Postgres, QA release build). Server hamma kalit bilan:

```bash
COURSE_QUESTS_ENABLED=true COURSE_FRIENDS_ENABLED=true SMART_REMINDER_ENABLED=true \
ANDROID_DYNAMIC_APP_ICON_ENABLED=true ANDROID_DYNAMIC_APP_ICON_ALLOWED_USERS='*' \
.venv/bin/python android/tools/lab/lab_backend.py --database-url $DB \
  --signing-secret $LAB/signing.secret serve --tls-dir $LAB --hold-file $LAB/hold.txt
```

Lab A (990000001) bilan kir, Course'ni bir marta och. Kun, hafta yoki oy kutmaslik uchun holatlar:

```bash
.venv/bin/python android/tools/lab/lab_backend.py --database-url $DB --signing-secret $LAB/signing.secret \
  quests --telegram-id 990000001 --state week-ready
```

| `--state` | Nima bo'ladi |
|---|---|
| `new-day` | Bugun hali hech narsa qilinmagan, reja qaytadan tuziladi |
| `week-ready` | Hafta maqsadi to'lgan, hafta sandig'i tayyor |
| `month-last` | Oyda 19 ta sandiq ochilgan: keyingisi nishon beradi |
| `yesterday` | Kechagi ochilmagan `all` sandig'i kutib turibdi |
| `full-reserve` | Muzlatish zaxirasi to'la: `all` muzlatish emas, 10 XP beradi |
| `friend-asks` + `--friend-id 990000002` | Lab B Lab A'ni haftalik vazifaga chaqirgan, javob kutilmoqda |
| `friend-full` + `--friend-id 990000002` | Birga boshlangan hafta: maqsad to'lgan, lekin Lab B hali o'qimagan |
| `friend-ready` + `--friend-id 990000002` | Birgalikdagi sandiq tayyor |

Har buyruq avvalgi sandiqlarni o'chiradi, istalgancha takrorlanadi. Buyruqdan keyin Kursni pastga tortib yangila.
`week-ready` ro'yxatga bitta qo'shimcha XP yozadi, shuning uchun seriya va hafta XP'sini u holatda tekshirma.

## 3. Vazifalar

★ belgilanganlari video bilan (`adb shell screenrecord`). Uch tilda (uz/ru/tj), yorug' va qorong'i mavzuda.

| № | Qadam | Kutilgan |
|---|---|---|
| 1 ★ | `new-day` → bitta dars | Kursga qaytganda tugagan qadamda sandiq, kartaning yagona asosiy tugmasi «Sandiqni ochish» |
| 2 ★ | Sandiqni ochish | 5 XP aytiladi, yopilgach tugma keyingi vazifaga olib boradi. Sandiq qaytib chiqmaydi |
| 3 | Rejadagi hamma ochiq vazifani tugatish | Ikkinchi sandiq (`all`): seriya muzlatishi. Qulflangan yoki reklama so'ragan vazifa uni to'smaydi |
| 4 | `full-reserve` → 3-qadam | Muzlatish o'rniga 10 XP |
| 5 | `yesterday` | «Kechagi sandiq» ochiladi, bir marta |
| 6 ★ | Kursdagi «Vazifa» tugmasi → `week-ready` → hafta sandig'i | Tugmada "1". Sahifada Panda bilan hafta maqsadi va «har kuni 20 XP», sandiq 20 XP beradi, oy hisobiga qo'shilmaydi |
| 7 ★ | `month-last` → bitta kunlik sandiq | «Dekabr nishoni!» (joriy oy), oy 20/20 |
| 8 | «Vazifalar» sahifasi | Faqat hafta va oy: bugungi vazifalar va kunlik XP bu yerda yo'q |
| 9 | Kursni surish, 320×568 dp, `font_scale` 1.3 va 2.0 | «Vazifa» tugmasi yo'ldagi Pandani, dars tugunini va yozuvini to'smaydi. Yakun nishoni (2026) uning ostida |
| 10 | Tugmani tez ikki marta bosish; ochilayotganda Back, burish; samolyot rejimi | Bitta mukofot, yiqilish yo'q; tarmoqsiz xato aytiladi, sandiq yo'qolmaydi |
| 11 | 4×2 vidjet turganda, kecha dars bo'lmagan hisobda: `yesterday` → sandiqni ochish → Home | Seriya o'zgarmaydi, vidjetning besh kunlik kalendarida kecha ham, bugun ham "o'qilgan" bo'lib **qolmaydi** |
| 12 | Birinchi kun ekrani (vidjet vazifasi, 5.2) va sandiq bir vaqtda | Ikki oyna ustma-ust chiqmaydi, ikkalasi ham ko'rinadi |

## 3b. Do'st bilan hafta va ertangi 2× XP

Ikkita hisob: Lab A va Lab B, ikkalasi ham Course'ni bir marta ochgan bo'lsin. `friend-*` holatlari ularni do'st qiladi.
`friend-*` uchun haftada kamida bir kun qolgan bo'lishi kerak (yakshanba kuni ishlamaydi).

| № | Qadam | Kutilgan |
|---|---|---|
| 1 ★ | `friend-asks` → A: «Vazifa» | Tugmada "1". Sahifada Panda o'rnida do'st, «Rad etish» va «Qabul qilish» |
| 2 ★ | «Qabul qilish» | «Do'st vazifasi boshlandi!», ikkala odam sandiq yonida. Sahifada ikki ulush, tugmada raqam yo'q. B'da xabar, bosilsa Vazifalar ochiladi |
| 3 | `friend-asks` → «Rad etish»; keyin B'ga kir | A'da Panda qaytadi. B'da hamon «javob kutilmoqda», rad etilgani aytilmaydi |
| 4 | A: «Do'st bilan boshlash» → do'st → «Taklif qilish» → × | Ro'yxatda faqat shu hafta o'qigan do'stlar. Taklif qaytarib olinadi |
| 5 ★ | `friend-full` → «Eslatish» → gap → «Yuborish» | «Maqsad to'ldi!», kim o'qimagani aytiladi, sandiq yopiq. Yuborilgach tugma yo'qoladi, B'ning xabarlarida xitoycha gap |
| 6 ★ | `friend-ready` → «Sandiqni ochish» | 友 sandig'i, ikki odam, +20 XP, bir marta |
| 7 | Do'stlar sozlamasida «Do'st vazifasi» va «Do'stlardan eslatma»; do'stni o'chirish | O'chirilsa birgalikdagi hafta tugaydi, Panda o'z hisobi bilan qaytadi, XP yo'qolmaydi |
| 8 ★ | Bugun dars → yakun; ertasi kuni (yoki vaqt mintaqasi bilan) birinchi dars | Yakunda «Ertaga birinchi dars 2× XP». Ertasi kuni kartadagi dars qadamida «2×», yakunda «2× XP», ikkinchi dars odatdagidek |
| 9 | 320×568 dp, `font_scale` 1.3 va 2.0, uch til, qorong'i mavzu | Uzun ismlar ham sig'adi, tugmalar ekranda |

## 4. Do'stlar

Ikkita hisob kerak: Lab A va Lab B (990000002). Bitta emulyatorda chiqib-kirish yetadi, xotira yetsa ikkinchisini
`-port 5582` bilan yoq. Reytingda ko'rinishi uchun ikkalasida ham shu hafta bittadan dars tugat.

| № | Qadam | Kutilgan |
|---|---|---|
| 1 ★ | A: Reyting → B → «Do'st qo'shish» | Yoshi noma'lum bo'lsa bitta oynada «Tug'ilgan yilingiz?» barabani, bir marta. Barabanga tegilmaguncha tugma ishlamaydi. Keyin so'rov o'zi ketadi, «So'rov yuborildi» |
| 2 ★ | B: Reyting → Do'stlar | Yoshi noma'lum bo'lsa xuddi shu savol o'zi ochiladi. Yopilsa faqat soni ko'rinadi, kimligi emas |
| 3 | B: «Qabul qilish» | Ikkalasida ham do'st: ism, hafta XP, seriya, «Bugun o'qidi» |
| 4 | Do'stlar → «Do'st chaqirish»: QR va kod; B'da «Kod kiritish» | Kod bilan ham do'st bo'ladi. O'z kodi: «Bu sizning kodingiz». Noto'g'ri kod: «Bunday kod yo'q» |
| 5 ★ | Havola: `adb shell am start -a android.intent.action.VIEW -d https://hskai.app/i/<kod> com.pomp.hskai.qa` | Ilova ochiladi va kod egasi ko'rinadi. Ilova yopiq, ochiq va dars ichida ham (dars yo'qolmaydi). PR 473 dan keyin ekran nomi `AppActivity` |
| 6 | Do'stlardan o'chirish; so'rovni rad etish | Narigi tomonga xabar bormaydi |
| 7 ★ | B A'ni bloklaydi → A so'rov va belashuv yuboradi | A'da "yuborildi" ko'rinadi, B'da hech narsa yo'q. Blokdan chiqarilsa ham eskisi paydo bo'lmaydi |
| 8 | Do'stlar sozlamasida o'chirish va yoqish | O'chiqda boshqalarga ko'rinmaydi, ro'yxat saqlanadi |
| 9 | Yoshi kichik hisob (savolda 10 yoshlik yil) | Reytingda boshqa oddiy ism bilan turadi, o'ziga o'z ismi ko'rinadi, reytingdan qo'sha olmaydi, kod bilan bo'ladi |
| 10 | Samolyot rejimi, ikki marta bosish, Back | Xato matni, yiqilish yo'q |

## 5. Kunlik reja

Maqsad ta'siri kunlik daqiqa 10–15 bo'lganda ko'rinadi (darsdan keyin bitta o'rin).

1. `seed-mistakes --telegram-id 990000001`; maqsad «Sayohat» bo'lsin (uning ishi — Voice suhbati).
2. `quests --state new-day` ni uch marta, har safar Kursni yangilab, rejani rasmga ol.
   Kutilgan: darsdan keyingi o'rinda xato mashqi va Voice suhbati kunma-kun almashadi.
3. Kuniga 20 daqiqa va undan ko'p: xato ham, maqsad ham birga. 5 daqiqa: faqat dars.
4. Kun ichida reja o'zgarmaydi: ilovani yopib och, xuddi shu vazifalar.

## 6. Kalit o'chiq va yangilash

1. Serverni `COURSE_QUESTS_ENABLED` va `COURSE_FRIENDS_ENABLED` siz qayta yoq. Kurs, reja kartasi, pastki menyu,
   2026 bloki, Reyting va Profil PR 473 dagidek: «Vazifa» tugmasi, sandiq, do'st tugmasi va yosh savoli yo'q.
2. PR 473 build'idan (`origin/claude/exciting-newton-4mi1dx`) shu build'ga `adb install -r`: hisob, vidjet va ikonka joyida.
3. `adb logcat -d | grep -E "FATAL|ANR"`: ilovaga tegishli xato yo'q.

## 7. Natija

`docs/learning-retention/course-quests/DEVICE_QA_REPORT.md` yoz va shu branchga alohida commit qil: muhit va commit SHA;
1–6-bo'lim jadvali (o'tdi / yiqildi / bajarilmadi va sababi); har xatoga qadamlar, kutilgan, haqiqiy va skrinshot;
eng muhim skrinshotlar (ko'pi bilan 16 ta) `device-qa/` papkasida. Video, xom log va token commit qilinmaydi.
Oxirida alohida xulosa: Vazifalarni yoqish mumkinmi, do'stlarni yoqish mumkinmi, kunlik reja o'zgarishini chiqarish mumkinmi.

Bu yerda tekshirilmaydi: Telegram Mini App va iPhone PWA haqiqiy telefonda (egasi ko'radi), QR'ni kamera bilan ochish va
`assetlinks.json` (production domen kerak), server push'i.
