# Personaj holatlari va Panda uchun vizual topshiriq

**Qoida.** Duo faqat **mo'ljal** sifatida ishlatiladi. Panda — HSK AI'ning yagona personaji (#434 front-view modeli, ALR-28). Uning anatomiyasi boshqa: dumaloq quloqlar, ko'z atrofidagi qora dog'lar, qisqa panjalar, qanot yo'q. Shuning uchun har bir poza **ma'nosi bo'yicha** qayta yaratiladi, shakli ko'chirilmaydi. Duolingo rasmlari HSK AI fayllariga qo'shilmaydi.

## Kuzatilgan holatlar va Panda topshirig'i

| ID | Lahza | Duo (kuzatuv) | His | Panda pozasi (topshiriq) | Harakat |
|---|---|---|---|---|---|
| CE1 | Dars o'rtasi, coach (K15) | Ekranning chap chetidan qiyshayib mo'ralaydi, ko'zlari katta, o'quvchiga qaraydi | Qiziqish, "men shu yerdaman" | Panda chap chetdan tanasining 40% i bilan chiqadi; boshi 15° yon tomonga; ko'zlar o'quvchiga; bir panja ko'tarilgan (salom) | 0,3 s ichida chetdan sirpanib chiqadi, 1 marta bosh irg'aydi, keyin idle nafas |
| CE2 | Kombo mukofoti (K26) | Qanotlar yon tomonga, qat'iy qaragan ko'zlar, oyoqlari bilan chaqmoq chiqarib batareyani zaryadlaydi | Kuch, g'ayrat | Panda ikki panjasini mushtlab yuqoriga ko'taradi, ko'zlari qisilgan, tabassum; oyoq ostida mukofot belgisi (bizda XP yulduzi, energiya emas) | Sakrash → qo'nish → mukofot belgisi "puls" |
| CE3 | «Конец урока!» (K37) | Qanotlarini yuzi oldida bukib turibdi, ko'zlari yaltiroq va katta, oyoqlari chayqalmoqda | Hayajon, "voy!" | Panda ikki panjasini yonog'iga bosadi, ko'zlarida yorug' nuqtalar, yonoqlar pushti; tanasi yengil ilgari egilgan | Yuqoridan tushib qo'nadi, 2 marta "sakrab" xursandlik |
| CE4 | Natija (K38) | CE3 holati, kichikroq | Mamnunlik | CE3 ning kichik varianti; natija kartalari ustida | Idle: ko'z qisish |
| CE5 | Seriya uzaytirildi (K39, V01) | Olov oldida qog'oz va ✓ ushlab, bir qoshini ko'targan, ishonchli jilmaygan | "Bajarildi", ishonch | Panda olov yonida, bir panjasida ✓ belgili kartochka (kun belgisi), ikkinchisi beliga; bir ko'zi qisilgan jilmayish | Tutundan emas, **olovdan chiqib** keladi (o'z uslubimiz); ✓ ni ko'rsatadi |
| CE6 | Darsdan chiqish (K58) | Ko'zlarida yosh, tumshug'i pastga, qanotlari osilgan | Xafalik, "ketma" | Panda o'tirgan, quloqlari pastga, ko'zlarida yosh tomchisi, bir panjasi bilan bambuk novdasini quchoqlagan | Sekin bosh egadi; "Davom etish" bosilsa darhol tabassum |
| CE7 | Sandiq va mukofot (K42–K45) | Personaj yo'q, faqat sandiq | Kutish, sirli | Panda sandiq yonida, ikki panjasi bilan qopqoqni ochishga tayyor | Sandiq tebranadi, keyin ochiladi |
| CE8 | Ertangi mukofot (K45) | Qulfli iksir shishasi | Intiqlik | Panda soatga qarab turibdi, ko'zlarida "ertaga" uchqunlari | Soat strelkasi aylanadi |
| CE9 | Yo'l tugunlari va bo'sh sahifa | Turli personajlar bo'limda | Hamroh | Yo'lda Panda bitta, poza bo'limga qarab almashadi | — |

## Koddan olingan poza ro'yxati (mo'ljal uchun)

**`SessionCompleteCharacterAnimation`** [KOD]: `BUFF`, `EPIC`, `OBSESSED`, `SLINGSHOT`, `LFG`, `EAGLEEYE`, `BLADER`, `SQUAWK`, `JAW_DROP`, `EDDY_HAIR`, `MLADY`, `LOVEY_DOVEY`, `SWOON`, `STARREY_EYED`, `TINY_FACE`, `HEART_THROB`, `FOAM_FINGER`, `CHEFS_KISS`, `PARTY_BUTT`, `FIREBALL`, `FIX_DUO_ICON`, `NEW_WORD`, `RECORD_LIGHTNING`, `DIZZY`, `ZEN`. Bular dars natijasida tasodifiy yoki natijaga qarab tanlanadi.

**Xatosiz dars pozalari** [RES] `duo_perfect_*`: `buff`, `chefs_kiss`, `eddy_hair`, `epic`, `jaw_drop`, `lfg`, `mlady`, `starry_eyed`.

**Panda uchun minimal to'plam (taklif):**

| Holat | Qachon |
|---|---|
| Xursand (`celebrate`) | Natija |
| Hayratda (`wow`) | Xatosiz dars |
| Kuchli (`strong`) | Kombo |
| Ishonchli (`proud`) | Seriya |
| Qiziquvchan (`peek`) | Dars o'rtasi |
| Xafa (`sad`) | Chiqish |
| Mehribon (`kind`) | Birinchi xato |
| Kutayotgan (`waiting`) | Ertangi mukofot |

Har birining idle loop'i ham bo'ladi. Bizdagi mavjud Panda rejasi (ALR-28, Rive) shu nomlarni state sifatida olishi mumkin.

**Tasodiflik.** Duolingo'da natijada personaj harakati tasodifiy tanlanadi, shuning uchun har dars yangi ko'rinadi. Panda uchun har bir holatga 2–3 variant tavsiya qilinadi.
