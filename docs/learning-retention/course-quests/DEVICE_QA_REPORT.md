# Vazifalar, do'stlar va kunlik reja: qurilma sinovi (QORALAMA, tugallanmagan)

**Holat, 2026-12-23:** sinov yarmida to'xtagan. Quyida faqat haqiqatan bajarilganlari "o'tdi" deb yozilgan.

Muhit: Pixel Launcher'li emulyator, Android 16 (API 36), 1280x2560, arm64; `Direct` QA release, `7a9bda5ab`
(PR 481 + PR 473 ning `4088ba732` gacha tuzatishlari); lokal lab server, hamma kalit yoqiq, sinov hisobi Lab A.
Lab serverda QR paketi (`segno`) o'rniga sinov o'rinbosari turgan: QR'ning o'zi tekshirilmagan.

## Avtomatik (birlashgan kod)

| Nima | Natija |
|---|---|
| Server: do'stlar, Vazifalar, bugungi reja, Android API | 232 o'tdi (SQLite) |
| Brauzer, Chromium: Vazifalar 76, do'stlar 44 | o'tdi |
| Brauzer, WebKit; Android unit, `CourseQuestsScreenTest`, `FriendsScreenTest`, Play | **bajarilmadi** |

## Vazifalar

| № | Natija |
|---|---|
| 1, 2 | o'tdi: sandiq tugagan qadamda, 5 XP berdi (jurnalda ham bitta yozuv) |
| 3 | **bajarilmadi** (muzlatish beradigan holat) |
| 4, 5 | o'tdi: kechagi `all` sandig'i, zaxira to'la bo'lgani uchun 10 XP |
| 6 | o'tdi: tugmada "1", 20 XP, oy hisobi 0/20 qoldi |
| 7 | o'tdi: «Dekabr nishoni!», 20/20 |
| 8 | o'tdi: sahifada faqat hafta va oy |
| 9, 10, 11 | **bajarilmadi** (Back sahifadan Kursga to'g'ri qaytadi) |
| 12 | o'tdi: streak ekrani, so'ng sandiq; ustma-ust chiqmadi |

Do'stlar, kunlik reja, kalit o'chiq va yangilash bo'limlari: **bajarilmadi**.

## Topilgan xatolar

1. **Yagona tugma ekrandan chiqib ketgan (jiddiy).** Android 16, kamera o'yig'i bor telefon: sandiq va oy nishoni oynasi
   status-bar balandligicha pastga siljiydi, «Davom etish»ning faqat bir chizig'i ko'rinadi (Back bilan chiqsa bo'ladi).
   `main`dagi vidjet mukofoti oynasida ham shunday, u yerda Back ham ishlamaydi. Rasmlar: `device-qa/`.
   Tuzatish yozilgan (`HskFullScreenDialogWindow`), **qurilmada hali qayta tekshirilmagan**.
2. **Ochilgan sandiq qaytib ko'rinadi (kichik).** Sandiqdan keyingi yangilanish tarmoqsizlikka tushsa, ilova eski keshni
   qaytaradi: «Sandiqni ochish» va eski XP yana chiqadi. Server ikkinchi marta bermaydi. **Tuzatilmagan**
   (`CourseViewModel.refreshCourseMap`, eskirgan javob yangisining o'rnini oladi).
3. **«+5 XP» bir kadr to'liq chiqib, keyin kichrayib sakraydi (kichik).** Yangi sahna bilan almashtirilgan, qurilmada ko'rilmagan.
4. `course-friends.js/css` havolalaridagi versiya fayl mazmuniga mos emas edi; tuzatildi.

## Xulosa

Hali chiqarishga tayyor deb bo'lmaydi: 1-xato qurilmada qayta tekshirilishi, qolgan qadamlar bajarilishi kerak.
