# Animatsiya, ovoz va haptik katalogi

## 1. O'lchangan vaqt chizig'i: seriya 1 → 2 (STREAK_EXTENDED)

**Manba.** `Videos/V01-claim-xp-to-streak-extended-day2.mp4` (19,75 s). Kadrlar 4 fps: `Videos/V01-frames/`, kontakt-varaq `Videos/V01-contact-0-10s.png`. Vaqt «Забрать опыт» bosilgandan keyin taxminan ±0,25 s aniqlikda [KUZ].

| Vaqt (ekran boshidan) | Nima bo'ladi |
|---|---|
| −0,25 s | Natija ekrani yo'qoladi, oq o'tish (bitta kadr) |
| 0,00 s | Seriya ekrani: gap pufagi (matn **darhol to'liq**, harflab yozilmaydi), olov **kulrang**, son «1», hafta qatorida Пн ✓, «ДО ЗАВТРА» tugmasi **darhol ko'rinadi** |
| 0,00–0,75 s | Duo tutun bulutidan «puf» bilan chiqadi (poof-in) |
| ≈0,75 s | Bugungi kun (Вт) doirasi ✓ bilan "sakrab" to'ladi va uchqunlar chiqadi |
| ≈1,25 s | Olov kulrangdan to'q sariqqa **alangalanadi** |
| 1,25–1,75 s | Son odometr kabi aylanadi: 1 → 2 (eski son pastga ketadi, yangisi tepadan keladi, qisqa "soya" iz qoladi) |
| 1,75–2,25 s | Atrofga sariq zarrachalar (konfetti) sochiladi |
| ≈2,75 s | Hammasi joyiga tushadi. Duo qo'lida ✓ belgili qog'oz bilan |
| 3 s → | Idle loop: Duo ko'z qisadi, qog'ozni ko'taradi, kichik harakatlar |

**Xulosa (dizayn uchun):**

- Asosiy tabrik **≈3 soniyada** tugaydi.
- Tugma birinchi kadrdan bosiladigan bo'lib turadi, ya'ni kutish majburiy emas.
- Matn harflab yozilmaydi, ritmni harakat beradi.

## 2. Dars ichidagi vaqtlar (kuzatuv, sekundomersiz)

| Lahza | Davomiylik | Manba |
|---|---|---|
| «N ПОДРЯД» yozuvi | <1,2 s (skrinshotda bor, keyingi daqiqada yo'q) | [KUZ] K10 |
| Kombo energiya ekrani «Браво! +3» | Foydalanuvchi bosguncha turadi; Rive `energy_battery_reward_004.riv` | [KUZ] K26 |
| Javob paneli | O'quvchi «Продолжить» ni bosguncha | [KUZ] |
| Dars yakuni «Конец урока!» → natija | ≈2–3 s, keyin «Забрать опыт» paydo bo'ladi | [KUZ] K37 → K38 |
| Dars yakuni pipeline'i | Server tartibi ≈3,7 s (UI orqada yuklanadi) | [KUZ] logcat |

## 3. APK resurslari (inventar)

Faqat ro'yxat. Fayllar tadqiqot uchun `Evidence/jadx/res` da qoladi va HSK AI'da ishlatilmaydi.

| Tur | Soni | Misollar (dars, seriya, mukofot) |
|---|---|---|
| Rive (`.riv`) | 301 | `duo_streak_se_v21.riv`, `se_streakflame_freeze_v11_0_0.riv`, `se_streakflame_milestone_v001.riv`, `combo_flame.riv`, `combo_effects_02.riv`, `combomidlessonduo_03.riv`, `midlesson_energy_v21.riv`, `energy_battery_reward_004.riv`, `duo_perfect_*_03.riv` (8 ta), `chest_reveal_delight.riv`, `chests_v2_dq_06.riv`, `perfect_streak_cal_update_v29_0_5.riv`, `calendar_streak_coinflip_v16_0_4.riv`, `in_lesson_pb_012.riv` |
| Lottie (`.json`) | 188 + 27 | `session_complete_*_duo.json` (har bir personaj), `session_complete_stats_sparkles.json`, `perfect_session_progress_bar_sparkles.json`, `chest_open_bronze/silver/gold.json`, `daily_quest_xp_boost_shine.json` |
| Ovoz | 528 | `correct_scaling_0_0 … 4_6.m4a` (15 bosqichli ko'tariluvchi to'g'ri javob), `correct_answer_5/10_in_a_row_lightning*.mp3`, `correct_answer_perfect_lesson_lightning.mp3`, `lessoncomplete_perfectlesson_finalaudio.mp3`, `streak_milestone_flame.mp3`, `streak_milestone_odometerrefresh_finalaudio.mp3`, `daily_quest_bar_complete_25/50/75/100_v1.mp3`, `chest_upgrade_*.mp3`, `mid_lesson_energy_*.m4a` |
| Haptik (`.hla`) | 338 | Har bir "katta" lahza uchun 3 qatlam: `*_l1.hla` va `*_l2.hla` (tebranish naqshlari) hamda `*_l3.ogg` (ovoz). Masalan `streak_milestone_v2_l1/l2/l3`, `perfect_lesson_duo_v2_*`, `lightning_perfect_v4_*`, `comborun_interstital_v4/v5_*` |
| Drawable | 13 627 | Vidjet va ikonkalar vidjet agenti katalogida |

**Ritm qoidalari (kod va resurs nomlaridan) [EHT]:**

- Vazifa progressi ovozi chorakka bog'langan: 25/50/75/100% uchun alohida ovozlar.
- Har bir muhim lahzada **ovoz + tebranish + animatsiya** sinxron; buning uchun `.hla` qatlamlari bor.
- Natija ekrani CTA'sini kechiktirish server sozlamasi bilan boshqariladi (`DelaySessionEndCtaConfig.delayLength`).

## 4. HSK AI uchun animatsiya talablari

1. Har bir tabrik ≤3 s, tugma birinchi kadrdan faol (ALR-25 va bizning "kiritishni to'xtatmaslik" qoidasi).
2. Seriya ekrani ketma-ketligi: Panda paydo bo'ladi → bugungi kun ✓ → olov yonadi → son aylanadi → zarrachalar → idle. Bizdagi ALR-16b allaqachon shunga yaqin. Vaqtlarni yuqoridagi jadvalga moslash.
3. To'g'ri javob ovozi 3–5 bosqichda ko'tariladi. Ovozlarni **o'zimiz yaratamiz**.
4. Haptik: web `navigator.vibrate` va Telegram `HapticFeedback`, Android `HapticFeedbackConstants`. Bir lahzaga bitta naqsh.
5. Rive yoki Lottie: Panda Rive rejasi bor (`panda-rive-plan`, ALR-28). Duolingo'da har bir lahzaga alohida Rive state machine ishlatilgan; Pandada ham shunday qilish mumkin.
