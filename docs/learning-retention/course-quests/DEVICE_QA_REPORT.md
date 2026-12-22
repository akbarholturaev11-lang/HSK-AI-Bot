# Vazifalar, do'stlar va kunlik reja: emulyator sinovi hisoboti

Sana: 2026-12-23. Vazifa: [`DEVICE_QA_TASK.md`](DEVICE_QA_TASK.md). PR 481. Vidjet, ikonka va dars vaqti
[alohida hisobotda](../../smart-reminders/panda-widgets-icons/DEVICE_QA_REPORT.md).

## Xulosa

| Savol | Javob |
|---|---|
| Vazifalarni yoqish mumkinmi? | **Ha**, egasi haqiqiy telefonda ko'rgandan keyin. 1- va 2-xato tuzatildi va qurilmada qayta tekshirildi |
| Do'stlarni yoqish mumkinmi? | **Ha**, xuddi shu shart bilan va PR 472 dan keyin. Belashuv va QR qismi shu yerda ko'rilmadi |
| Kunlik reja o'zgarishini chiqarish mumkinmi? | **Ha.** Kaliti yo'q: merge bo'lishi bilan hammada ishlaydi |

Bu emulyator natijasi, haqiqiy telefon emas.

## Muhit

- AVD: Android 16 (API 36), Pixel Launcher, kamera o'yig'i bor, 1080×2400 (420 dpi); bir qismi 1280×2560 (320 dpi).
- Birinchi o'tish: `7a9bda5ab` (PR 481 + PR 473 ning `4088ba732` gacha), `Direct` QA release.
- Ikkinchi o'tish: shu branchning ovoz-effekt va tuzatishlardan keyingi holati, `Direct` QA release va debug.
- Lokal lab server, bo'sh Postgres, sun'iy hisoblar 990000001–990000003; vaqtinchalik imzo kaliti. Emulyator soatiga tegilmagan.
- Kompyuterda `segno` paketi yo'q edi, o'rnida sinov o'rinbosari turdi: **QR'ning o'zi bu yerda tekshirilmagan** (CI'da haqiqiy paket).
- Lab A, B va C ga kirish muddati bazada berildi: bepul limit darslarni to'xtatib qo'yardi.

## Topilgan xatolar

1. **Yagona tugma ekrandan chiqib ketgan (yuqori) — tuzatildi.** Kamera o'yig'i bor telefonda sandiq va oy nishoni oynasi
   status-bar balandligicha pastga siljirdi, «Davom etish»ning bir chizig'i ko'rinardi, faqat Back bilan chiqilardi.
   PR 473 dagi `FullScreenDialogInsets` shu oynaga ham qo'llandi; endi har bir butun ekranli oyna uchun test bor.
   Rasm: [01](device-qa/01-tugma-ekrandan-tashqarida.jpg) (oldin), [02](device-qa/02-sandiq-ochilishi.jpg) (keyin).
2. **Ochilgan sandiq qaytib ko'rinadi (o'rta) — tuzatildi.** Sandiqdan keyin tarmoq uzilsa, ilova eski keshni ko'rsatardi:
   «Sandiqni ochish» va eski XP. Server ikkinchi marta bermasdi. Endi ekrandagi yangi holat qoladi (unit test va qurilmada).
3. **Oyna ochiq turganda telefon yonbosh burilsa, oyna tik o'lchamida qoladi (past) — ochiq.** Tugma ko'rinmaydi, lekin Back
   ishlaydi, qayta burilsa joyiga qaytadi, sandiq yo'qolmaydi. Bitta urinish yordam bermadi va olib tashlandi.
4. **Shrift 2.0 da «Vazifa» yozuvi va chiziq ustidagi son kesilardi (past) — tuzatildi.**
5. **`course-friends.js/css` havolasidagi versiya fayl mazmuniga mos emas edi (past) — tuzatildi.** Eski nusxa keshda qolishi mumkin edi.

Kuzatuv (xato emas): o'quvchi «Gapirish»ni urg'u qilib tanlagan bo'lsa, 10 daqiqalik rejada bo'sh o'rin har kuni suhbatniki,
xato mashqi navbatga chiqmaydi. O'zgarishdan oldin ham shunday edi.

## Avtomatik

| Nima | Natija |
|---|---|
| Android unit testlari, `Direct` | 1025 / 1025 |
| Emulyator, `Direct`: `CourseQuestsScreenTest` 6, `FriendsScreenTest` 9 (animatsiya o'chiq va yoniq) | o'tdi |
| Emulyator: streak ekrani va vidjet mukofoti | 8 / 8 |
| Server: do'stlar, Vazifalar, bugungi reja, Android API | 232 / 232 |
| Emulyator: qo'shni ekranlar (Kurs, HSK 3.0, o'tish testi, Reyting, limit oynasi) | 28 / 28 |
| Brauzer: Vazifalar 88 va do'stlar 44, Chromium va WebKit | o'tdi. WebKit'da bitta test yuklama ostida bir marta yiqildi (2026 nishoni kechikdi), takrorda 15 / 15 |
| Brauzer: dars vaqti 18, Chromium | o'tdi |
| Play yig'masi emulyatorda | **bajarilmadi**, CI'da yuradi |

## Vazifalar

| № | Natija |
|---|---|
| 1 | o'tdi: darsdan qaytganda sandiq tugagan qadamga tushadi, asosiy tugma «Sandiqni ochish» |
| 2 | o'tdi: +5 XP, sandiq qaytmaydi, tugma keyingi vazifaga olib boradi |
| 3 | qisman: `all` sandig'i kechagi sandiq orqali ochildi, seriya muzlatishi berdi. Rejadagi hamma vazifani qo'lda tugatish **bajarilmadi** (suhbat uchun AI kaliti kerak) |
| 4 | o'tdi: zaxira to'la bo'lganda 10 XP |
| 5 | o'tdi: «Kechagi sandiq», bir marta |
| 6 | o'tdi: tugmada "1", 20 XP, oy hisobiga qo'shilmadi |
| 7 | o'tdi: «Dekabr nishoni!», 20/20 |
| 8 | o'tdi: sahifada faqat hafta va oy |
| 9 | o'tdi: 320×568 dp, shrift 1.0, 1.3, 2.0; «Vazifa» hech narsani to'smaydi. Qorong'i ko'rinish ham joyida ([10](device-qa/10-qorongi.jpg)) |
| 10 | o'tdi: ikki marta bosishda bitta so'rov, javobgacha Back ishlamaydi, burishda yiqilish yo'q, samolyot rejimida xato aytiladi va sandiq qoladi |
| 11 | **bajarilmadi**: vidjet qo'yilmadi. Sandiq kunni "o'qilgan" qilmasligi server testida bor |
| 12 | o'tdi: streak ekrani, keyin sandiq; ustma-ust chiqmadi |

Uch til: o'zbekcha to'liq, ruscha va tojikcha asosiy ekranlar ([03](device-qa/03-ruscha.jpg), [04](device-qa/04-tojikcha.jpg)).

## Do'stlar

Lab A qurilmada, Lab B va C ilovaning o'z API'si orqali.

| № | Natija |
|---|---|
| 1 | o'tdi: yosh bir marta so'raladi, g'ildirak aylanmaguncha tugma o'chiq, keyin so'rov o'zi ketadi |
| 2 | o'tdi: kutayotgan odam bo'lsa savol o'zi ochiladi, yopilsa faqat soni ko'rinadi |
| 3 | o'tdi: ism, hafta XP, seriya, «Bugun o'qidi» |
| 4 | o'tdi: kod bilan do'st bo'ldi; o'z kodi va noto'g'ri kod to'g'ri aytiladi. QR **tekshirilmadi** |
| 5 | o'tdi: havola ilova yopiq, ochiq va dars ichida ishlaydi; darsga qaytganda o'sha karta (3/14) |
| 6 | o'tdi: o'chirish va rad etishda narigi tomonda xabar yo'q |
| 7 | so'rov o'tdi: bloklangan odamda «yuborildi», B'da yo'q, blokdan chiqarilgach ham paydo bo'lmadi. Belashuv **bajarilmadi**: lab hisobida savol yetarli emas (bloksiz ham shu javob) |
| 8 | o'tdi: o'chiq paytda so'rov yetib bormaydi, ro'yxat saqlanadi |
| 9 | o'tdi: 10 yoshli hisob boshqalarga boshqa ism bilan, o'ziga o'z ismi bilan; reytingdan qo'sha olmaydi |
| 10 | o'tdi: tarmoqsiz «Bajarilmadi. Qayta urinib ko'ring», yiqilish yo'q |

## Kunlik reja

| Holat | Reja |
|---|---|
| «Sayohat», 10 daqiqa, ketma-ket kunlar | dars + ieroglif mashqi → dars + suhbat → dars + ieroglif mashqi → dars + suhbat |
| Kun ichida qayta so'rash | o'zgarmadi |
| 20 daqiqa | dars, ieroglif mashqi, suhbat |
| 5 daqiqa | faqat dars |

## Kalit o'chiq va yangilash

- Ikkala kalitsiz server: «Vazifa», sandiq, do'st tugmasi, yosh savoli yo'q ([09](device-qa/09-kalitlar-ochiq.jpg)).
- PR 473 yig'masi ustidan `adb install -r`: hisob va til joyida, Vazifalar darhol ochildi. Uy ekranidagi vidjet va ikonka
  bilan yangilash bu yerda **bajarilmadi** (PR 473 hisobotida `main` ustidan sinalgan).
- Logcat: ilovada `FATAL` va ANR yo'q.

## Ovoz va harakat

Shu branchga keyin qo'shilgan, brauzerda va emulyatorda ko'rildi. Tovush va tebranish chalinganini tizim jurnali tasdiqladi;
**quloq bilan eshitilmagan**: egasi telefonda eshitib ko'rishi kerak.

| Lahza | Ko'rildi |
|---|---|
| Sandiq: taqillash, jimlik, qopqoq, tangalar, sanaladigan XP | web va Android |
| Muzlatish, oy nishoni, «Vazifa» tugmasidagi +1, qadamga tushadigan sandiq | web va Android |
| Hafta va oy chizig'i | web va Android |
| Dars vaqti (PR 473): tanlash, saqlash | web va Android |
| Do'stlar: so'rov, ikki avatar uchrashuvi, g'ildirak, noto'g'ri kod | web va Android |
