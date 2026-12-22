# Tekshiruv jurnali: avval tekshirilmagan bo'lganlar (2026-12-22)

Egasi: "tekshirilmaganlarini tekshirish kerak, tavakkal ish boshlamaymiz". Har bir band: holat va dalil. Ko'rilmagan narsa "tasdiqlangan" deb yozilmaydi.

| # | Band | Holat | Dalil |
|---|---|---|---|
| 1 | Tinglash audiosi (oddiy va sekin) | **Texnik tasdiqlandi** | logcat `tts_play`; `AudioTrack stop(...)`: oddiy 37 566 va 37 968 kadr, sekin 50 112 kadr. 24 kHz da ≈1,58 s va ≈2,09 s (sekin ×1,32). Birinchi chalishda 1 109 ms, keyin 80–82 ms (keshdan). **Odam qulog'i bilan eshitilmadi:** emulyator chiqishi virtual. Egasi eshitsa yopiladi |
| 2 | Mikrofon ruxsati oqimi | **Tasdiqlandi** | K126–K128: pastki varaq «Для этого урока необходимо включить микрофон и функцию распознавания речи!» → «АКТИВИРОВАТЬ» → tizim oynasi (3 variant) → «Only this time» → hubga qaytadi, keyin «Речь» sessiyani ochadi |
| 3 | Nutq mashqi interfeysi | **Tasdiqlandi** | K129–K132: «Повторите за Би», katta tugma «Нажмите и говорите». Bosib turilganda: tizim mikrofon belgisi yashil, tugmada nuqtali to'lqin. Qo'yib yuborilganda oddiy tugmaga qaytadi |
| 4 | Nutqni tanish (klient) | **Qisman** | logcat: PCM 16 kHz mono 16 bit, `sendAudio=false`, `sendTranscripts=true`, `maxAudioLength=20000` ms; qurilmadagi tanuvchi; jimlikda `NO_SPEECH_DETECTED`, kod 7 «No match», `letPass=false`, baholash 851 ms. **Muvaffaqiyatli va noto'g'ri nutq yo'li tekshirilmadi:** emulyator mikrofoni jimlik eshitdi (Mac ovozi `say` orqali yetib bormadi). Buni egasi o'z mikrofonida gapirib sinay oladi |
| 5 | Practice hub'ga kirish | **Aniqlandi** | «…» tab → pastki varaq (Магазин, Буквы, Центр практики) → «Центр практики». uiautomator bu varaqni ko'rmaydi, shu sabab adb bilan topilmagan edi |
| 6 | Do'st vazifasi: turtki | **Oyna ko'rildi, yuborilmadi** | K133: «Напомнить другу», tayyor gap «Пора финишировать!», 4 stiker (mushak, g'ijimlangan mushuk, qarsak, xafa Duo). «Нет, спасибо» bosildi. **Kutish vaqti aniqlanmadi:** matn «yana N soatdan keyin yuborishingiz mumkin», N serverdan |
| 7 | Do'st vazifasi: sovg'a | **Oyna ko'rildi, yuborilmadi** | K135: xabar «Дарю тебе бонусный опыт…», narxi 20 gem, sherikka XP boost. Haqiqiy odamga xabar va gem sarfi bo'lgani uchun yuborilmadi |
| 8 | Oylik vazifa ballari | **Koddan tasdiqlandi, bitta kuzatuv tushuntirilmadi** | `QuestPoints`: kunlik vazifa 1, «do'st qo'sh» 1, do'st/oila vazifasi 5, hamkorlik tadbiri 5, dam olish tadbiri 3, yakka/biznes tadbiri 0 yoki 3, mukofot yo'li 0. Kuzatuv: 9/20 → 10/20 (K49 → K114); kunlik vazifalar allaqachon hisoblangan edi, qo'shimcha +1 manbasi noma'lum |
| 9 | Kunlik vazifalar yarim tunda yangilanishi | **Qisman** | 11:12 da taymer «12 Ч.» (mahalliy yarim tungacha ≈12 s 48 d). Yarim tun o'tishi kuzatilmadi |
| 10 | Seriya va kombo kunlararo o'tishi | **Qisman** | K10 da 50 ketma-ket va vidjet agenti kuzatuvi (16 → 17). Yangi kunda 0 ga tushishi kuzatilmadi |

## Ataylab qilinmaganlar

- Turtki va sovg'a **yuborilmadi**: haqiqiy foydalanuvchiga xabar.
- Sinov, obuna, Super va reklama bosilmadi.
- Soat o'zgartirilmadi (vidjet agentida ANR bergan).

## Emulyator hisobidagi o'zgarishlar (sinov profili)

- Mikrofon ruxsati «faqat shu safar» berildi.
- Egasi ruxsati bilan 350 gem sarflandi (energiyani to'ldirish).
- Bir necha dars o'tildi, vazifalar bajarildi.

## Tuzatishlar (avvalgi hujjatlarga)

- K93–K94 mashqi: **«Введите эти китайские символы»**. Ko'rsatilgan ierogliflar pinyin klaviaturasi bilan yoziladi (maydonda 有空儿 chiqdi). Avval «pinyin yozish» deb yozgandim, bu noto'g'ri edi.
- HSK AI'da qo'lda yozish **kartasi** yo'q, lekin lug'atda yozish vositasi va **1 055 ta belgi uchun chiziq ma'lumoti** allaqachon bor (Mini App `hsk-extra.js` va Android `assets/strokes`). Darsda qalam tugmasi (`writebtn`) shu yozuvchini ochadi. Avval «qo'lda yozish umuman yo'q» deb yozgandim, bu noto'g'ri edi.

## Qo'shimcha tekshiruvlar (koddan)

| Band | Natija |
|---|---|
| Stroke ma'lumoti qamrovi | 1 055 belgi bor; kurs ma'lumotidagi 1 114 ta turli ierogliflarning 94,7% (qo'llanilish bo'yicha 99,4%). Yetishmaydigan 59 tasi orasida 三 二 五 六 四 七 八 九 |
| `HanziWriter` | `hsk-lugat.html` ichida kutubxona bor, `quiz`, `leniency`, `showHintAfterMisses` mavjud. Lug'at sahifasi uni qanday ishlatishi **o'qilmadi** (OpenSpec Stage 0.1) |
